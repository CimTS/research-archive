// Project Atlas X1 shared core (SPEC.md). Host+device element arithmetic, identity runner, timing harness, hardware monitor.
// Element functions are __host__ __device__ so that they are unit-tested on the CPU against exact references.
#pragma once
#include <hip/hip_runtime.h>
#include <hipblas/hipblas.h>
#include "atlas_core.hpp"
#include <atomic>
#include <chrono>
#include <thread>
#include <mutex>
#include <algorithm>
#include <cmath>
#include <sys/stat.h>
using namespace atlas;

#define HD __host__ __device__ inline

// ------------------------------------------------------------------ SPEC §1 generator
HD uint64_t x_mix(uint64_t x) { x ^= x >> 30; x *= 0xBF58476D1CE4E5B9ull; x ^= x >> 27; x *= 0x94D049BB133111EBull; x ^= x >> 31; return x; }
HD uint64_t x_raw(uint64_t seed, uint64_t stream, uint64_t i, uint64_t j) { return x_mix(seed * 0x9E3779B97F4A7C15ull + (stream << 48) + (i << 24) + j); }
HD int64_t x_uni(uint64_t seed, uint64_t stream, uint64_t i, uint64_t j, int64_t lo, int64_t hi) {
    uint64_t r = (uint64_t)(hi - lo) + 1ull;               // 1 .. 2^32
    uint64_t u = x_raw(seed, stream, i, j) >> 32;
    return lo + (int64_t)((u * r) >> 32);
}

// ------------------------------------------------------------------ SPEC §2 basis
static const int kModuli[20] = {256, 255, 253, 251, 247, 241, 239, 233, 229, 227, 223, 217, 211, 199, 197, 193, 191, 181, 179, 173};
struct U192 { uint64_t l[3]; };                            // two's complement int192 when interpreted signed
struct Basis {
    int c; int m[20];
    int inv[20][20];      // inv[i][j] = m_j^{-1} mod m_i (j < i)
    int p64[20];          // 2^64 mod m_i
    int p128[20];         // 2^128 mod m_i
    U192 P, halfP;        // P_c and P_c/2
};
HD int pmod_i(long long a, int m) { long long r = a % m; return (int)(r < 0 ? r + m : r); }
HD int8_t centre(int r, int m) {                           // r in [0, m) -> centred residue (SPEC §2)
    if (m == 256) return (int8_t)(r >= 128 ? r - 256 : r);
    int h = (m - 1) / 2; return (int8_t)(r > h ? r - m : r);
}
HD void u192_mul_small_add(U192& v, uint32_t mul, uint32_t add) {   // v = v*mul + add (unsigned, no overflow by construction)
    uint64_t carry = add;
    for (int t = 0; t < 3; ++t) {
#ifdef __HIP_DEVICE_COMPILE__
        uint64_t lo = v.l[t] * (uint64_t)mul; uint64_t hi = __umul64hi(v.l[t], (uint64_t)mul);
#else
        unsigned __int128 p = (unsigned __int128)v.l[t] * mul; uint64_t lo = (uint64_t)p; uint64_t hi = (uint64_t)(p >> 64);
#endif
        uint64_t s = lo + carry; carry = hi + (s < lo ? 1 : 0); v.l[t] = s;
    }
}
HD bool u192_ge(const U192& a, const U192& b) { for (int t = 2; t >= 0; --t) { if (a.l[t] != b.l[t]) return a.l[t] > b.l[t]; } return true; }
HD void u192_sub(U192& a, const U192& b) { uint64_t br = 0; for (int t = 0; t < 3; ++t) { uint64_t x = a.l[t] - b.l[t]; uint64_t b1 = a.l[t] < b.l[t]; uint64_t y = x - br; uint64_t b2 = x < br; a.l[t] = y; br = b1 | b2; } }

// Decode (SPEC §2): residues r_i (centred) -> V in [-P/2, P/2-1], via mixed radix (Garner) digits in [0, m_i)
HD U192 decode_garner(const int* r, const Basis& B) {
    int d[20];
    for (int i = 0; i < B.c; ++i) {
        int t = pmod_i(r[i], B.m[i]);
        for (int j = 0; j < i; ++j) t = pmod_i((long long)(t - d[j]) * B.inv[i][j], B.m[i]);
        d[i] = t;
    }
    U192 v = {{0, 0, 0}};
    for (int i = B.c - 1; i >= 0; --i) u192_mul_small_add(v, (uint32_t)B.m[i], (uint32_t)d[i]);   // Horner: v = v*m_i + d_i
    if (u192_ge(v, B.halfP)) u192_sub(v, B.P);
    return v;
}
// Re-conversion (SPEC §3 C1): centred residue of a signed int192 mod m
HD int8_t res_of_i192(const U192& v, int i, const Basis& B) {
    int m = B.m[i];
    long long r0 = (long long)(v.l[0] % (uint64_t)m);
    long long r1 = (long long)(v.l[1] % (uint64_t)m);
    long long r2 = pmod_i((long long)((int64_t)v.l[2] % (int64_t)m), m);
    long long s = (r0 + r1 * B.p64[i] % m + r2 * B.p128[i] % m) % m;
    return centre((int)s, m);
}
HD int8_t res_of_i64(long long x, int m) { return centre(pmod_i(x, m), m); }

inline Basis make_basis(int c) {
    Basis B; std::memset(&B, 0, sizeof B); B.c = c;
    for (int i = 0; i < c; ++i) B.m[i] = kModuli[i];
    auto inv_mod = [](long long a, long long m) { long long g = m, x = 0, x1 = 1, aa = ((a % m) + m) % m; long long mm = m;
        while (aa) { long long q = g / aa; long long t = g - q * aa; g = aa; aa = t; t = x - q * x1; x = x1; x1 = t; } (void)mm; return ((x % m) + m) % m; };
    for (int i = 0; i < c; ++i) for (int j = 0; j < i; ++j) B.inv[i][j] = (int)inv_mod(B.m[j], B.m[i]);
    for (int i = 0; i < c; ++i) {
        unsigned __int128 t = ((unsigned __int128)1 << 64) % (unsigned __int128)B.m[i]; B.p64[i] = (int)t;
        B.p128[i] = (int)(((long long)B.p64[i] * B.p64[i]) % B.m[i]);
    }
    U192 P = {{1, 0, 0}}; for (int i = 0; i < c; ++i) u192_mul_small_add(P, (uint32_t)B.m[i], 0); B.P = P;
    B.halfP = P; uint64_t carry = 0; for (int t = 2; t >= 0; --t) { uint64_t cur = B.halfP.l[t]; B.halfP.l[t] = (cur >> 1) | (carry << 63); carry = cur & 1; }
    return B;
}
inline double basis_log2_halfP(const Basis& B) { double s = -1; for (int i = 0; i < B.c; ++i) s += std::log2((double)B.m[i]); return s; }

// ------------------------------------------------------------------ host utilities
inline void die(const std::string& m, int code = 3) { std::fprintf(stderr, "atlas_x: %s\n", m.c_str()); std::exit(code); }
#define HIPCHK(x) do { hipError_t e_ = (x); if (e_ != hipSuccess) die(std::string("HIP error ") + hipGetErrorString(e_) + " at " #x); } while (0)
#define BLASCHK(x) do { hipblasStatus_t s_ = (x); if (s_ != HIPBLAS_STATUS_SUCCESS) die(std::string("hipBLAS status ") + std::to_string((int)s_) + " at " #x); } while (0)
inline double mono_s() { return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(); }
inline long long real_ns() { return std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::system_clock::now().time_since_epoch()).count(); }
inline void sleep_ms_fn(int ms) { std::this_thread::sleep_for(std::chrono::milliseconds(ms)); }
inline bool write_file(const std::string& p, const void* d, size_t n) { FILE* f = std::fopen(p.c_str(), "wbx"); if (!f) return false; bool ok = std::fwrite(d, 1, n, f) == n; return std::fclose(f) == 0 && ok; }
inline std::string fmtd(double x) { char b[40]; std::snprintf(b, sizeof b, "%.17g", x); return b; }

// ------------------------------------------------------------------ identity (same rules and record fields as the Q1 harness)
struct IdArgs { std::string pci, out_dir, backend = "unset"; long long cap = 210000000; int busy_max = 5; long long vram_max = 512ll << 20; };
// Returns the identity record; rejects (exit 2) before any allocation if the device is not the allocated, idle, exclusive card.
inline Json run_identity(const IdArgs& a, Recorder& rec, const std::string& program) {
    IdentityExpect e; e.pci = norm_pci(a.pci); e.power_cap_uw = a.cap; e.busy_max = a.busy_max; e.vram_max = a.vram_max;
    IdentityObs o; const char* rv = std::getenv("ROCR_VISIBLE_DEVICES"); o.rocr_visible = rv ? rv : "";
    const char* be = std::getenv("ROCBLAS_USE_HIPBLASLT"); o.backend_env = backend_env_value(be); o.backend_arg = a.backend;
    sysfs_observe("/sys", e, o, (long long)getpid(), 10, 100, sleep_ms_fn);
    std::vector<std::string> reasons = identity_pre_hip(o, e);
    if (reasons.empty()) {
        o.hip_called = true; int cnt = -1; if (hipGetDeviceCount(&cnt) != hipSuccess) cnt = -1; o.hip_count = cnt;
        char bus[64] = {0}; if (hipDeviceGetPCIBusId(bus, sizeof bus, 0) == hipSuccess) o.hip_pci = bus;
        int dev = -1; o.by_pci_status = (int)hipDeviceGetByPCIBusId(&dev, e.pci.c_str()); o.by_pci_dev = dev;
        hipDeviceProp_t prop; std::memset(&prop, 0, sizeof prop); if (hipGetDeviceProperties(&prop, 0) == hipSuccess) o.arch = prop.gcnArchName;
        hipUUID u; if (hipDeviceGetUuid(&u, 0) == hipSuccess) { char hx[40]; for (int i = 0; i < 16; ++i) std::snprintf(hx + 2 * i, 3, "%02x", (unsigned char)u.bytes[i]); o.uuid = std::string(hx, 32); }
        reasons = identity_post_hip(o, e);
    }
    Json id = Json::obj(); id["kind"] = Json("identity"); id["program"] = Json(program); id["ok"] = Json(reasons.empty());
    Json ra = Json::arr(); for (auto& s : reasons) ra.push(Json(s)); id["reasons"] = ra;
    id["expected_pci"] = Json(e.pci); id["hip_pci"] = Json(o.hip_pci); id["uuid"] = Json(o.uuid); id["gcn_arch"] = Json(o.arch);
    id["power_cap_uw"] = Json(o.power_cap_uw); id["backend_setting"] = Json(a.backend); id["rocr_visible_devices"] = Json(o.rocr_visible);
    id["hip_device_count"] = Json(o.hip_count); id["other_procs_on_gpu"] = Json(o.other_procs_on_gpu); id["busy_max_seen"] = Json(o.busy_max_seen);
    id["vram_used"] = Json(o.vram_used); id["kfd_uuid"] = Json(o.kfd_uuid); id["binary_sha256"] = Json(sha256_file("/proc/self/exe"));
    id["loaded_libraries"] = loaded_library_hashes();
    rec.write(id);
    if (!reasons.empty()) { for (auto& s : reasons) std::fprintf(stderr, "atlas_x: identity rejected: %s\n", s.c_str()); rec.close(); std::exit(2); }
    return id;
}
// exclusivity re-check (before every timing schedule and at the end): another process on the card or a changed cap invalidates
inline bool exclusive_now(const IdArgs& a, Json* detail) {
    IdentityExpect e; e.pci = norm_pci(a.pci); e.power_cap_uw = a.cap; IdentityObs o;
    sysfs_observe("/sys", e, o, (long long)getpid(), 1, 0, nullptr);
    if (detail) { (*detail)["other_procs_on_gpu"] = Json(o.other_procs_on_gpu); (*detail)["power_cap_uw"] = Json(o.power_cap_uw); }
    return o.other_procs_on_gpu == 0 && o.power_cap_uw == a.cap;
}

// ------------------------------------------------------------------ hardware monitor (10 Hz, sysfs read-only): energy + unsafe-condition stop
struct Monitor {
    std::string dev, hw; std::atomic<bool> stop{false}, unsafe{false}; std::string unsafe_reason; std::thread th; std::mutex mu;
    std::vector<std::pair<double, long long>> pw;         // (monotonic s, power_average uW)
    long long cap_expected;
    void start(const std::string& pci, long long cap) {
        dev = "/sys/bus/pci/devices/" + norm_pci(pci); hw = hwmon_dir(dev); cap_expected = cap;
        th = std::thread([this] {
            while (!stop.load()) {
                long long p = read_ll(hw + "/power1_average"); double t = mono_s();
                { std::lock_guard<std::mutex> g(mu); if (p >= 0) pw.push_back({t, p}); }
                long long cap = read_ll(hw + "/power1_cap");
                if (cap != cap_expected) { std::lock_guard<std::mutex> g(mu); unsafe_reason = "power1_cap changed: " + std::to_string(cap); unsafe = true; }
                for (int k = 1; k <= 3; ++k) {
                    long long ti = read_ll(hw + "/temp" + std::to_string(k) + "_input"), tc = read_ll(hw + "/temp" + std::to_string(k) + "_crit");
                    if (ti > 0 && tc > 0 && ti >= tc - 10000) { std::lock_guard<std::mutex> g(mu); unsafe_reason = "temp" + std::to_string(k) + " within 10 C of critical"; unsafe = true; }
                }
                std::this_thread::sleep_for(std::chrono::milliseconds(100));
            }
        });
    }
    void halt() { stop = true; if (th.joinable()) th.join(); }
    // trapezoidal energy (J) over [t0, t1] and sample count
    double energy(double t0, double t1, int* count) {
        std::lock_guard<std::mutex> g(mu); double e = 0; int c = 0;
        for (size_t i = 1; i < pw.size(); ++i) {
            double a = std::max(t0, pw[i - 1].first), b = std::min(t1, pw[i].first);
            if (b > a) { e += (b - a) * 0.5 * (pw[i - 1].second + pw[i].second) * 1e-6; }
            if (pw[i].first >= t0 && pw[i].first <= t1) ++c;
        }
        if (count) *count = c; return e;
    }
    double median_power(double t0, double t1) { std::lock_guard<std::mutex> g(mu); std::vector<double> v; for (auto& x : pw) if (x.first >= t0 && x.first <= t1) v.push_back(x.second * 1e-6);
        if (v.empty()) return NAN; std::sort(v.begin(), v.end()); size_t n = v.size(); return n % 2 ? v[n / 2] : 0.5 * (v[n / 2 - 1] + v[n / 2]); }
    std::string reason() { std::lock_guard<std::mutex> g(mu); return unsafe_reason; }
};

// ------------------------------------------------------------------ timing statistics (Amendment 1 §4, Amendment 2 §4; mirrors evaluator v2)
static const int kLooks[7] = {16, 24, 32, 48, 64, 96, 128};
static const int kRanks[7] = {2, 5, 7, 13, 20, 33, 46};   // Bonferroni alpha/(7 looks x 4 schedules)
inline double lag1(const std::vector<double>& x) {
    double m = 0; for (double v : x) m += v; m /= x.size(); double den = 0; for (double v : x) den += (v - m) * (v - m);
    if (den == 0) return 0; double num = 0; for (size_t i = 0; i + 1 < x.size(); ++i) num += (x[i] - m) * (x[i + 1] - m); return num / den;
}
inline double median_of(std::vector<double> v) { std::sort(v.begin(), v.end()); size_t n = v.size(); return n % 2 ? v[n / 2] : 0.5 * (v[n / 2 - 1] + v[n / 2]); }
struct PairResult { Json timing; double median = 0, lo = 0, hi = 0; std::string status; std::vector<double> a_unit_s, b_unit_s; };
// Run ABBA-paired blocks of unit A (denominator) and unit B (numerator); block statistic = median of per-cycle mean(B)/mean(A).
template <class FA, class FB, class HB>
PairResult paired_blocks(const std::string& num, const std::string& den, const std::string& accounting, int n, FA unitA, FB unitB, HB heartbeat,
                         Monitor* mon) {
    PairResult R; Json t = Json::obj(); t["numerator"] = Json(num); t["denominator"] = Json(den); t["accounting"] = Json(accounting);
    t["n"] = Json(n); t["B_initial"] = Json(50); Json scheds = Json::arr();
    double target = n >= 2048 ? 0.01 : 0.02;
    // warm-up (REVISED-PROTOCOL §4.4): >= 5 units each and >= 1 s, until the median of the last 5 is within 2% of the 5 before
    auto warm = [&](auto& unit) { std::vector<double> v; double t0 = mono_s();
        while (true) { v.push_back(unit()); heartbeat();
            if ((int)v.size() >= 10 && mono_s() - t0 >= 1.0) { std::vector<double> a(v.end() - 5, v.end()), b(v.end() - 10, v.end() - 5);
                if (std::fabs(median_of(a) - median_of(b)) <= 0.02 * median_of(b)) break; }
            if (v.size() > 500) break; } };
    warm(unitA); warm(unitB);
    for (int s = 0; s < 4; ++s) {
        int B = 50 << s; std::vector<double> bs; bool done = false;
        for (int blk = 0; !done; ++blk) {
            if (mon && mon->unsafe) die("unsafe hardware condition: " + mon->unsafe_reason, 6);
            std::vector<double> ratios; bool baab = blk % 2 == 1;
            for (int cyc = 0; cyc < B; ++cyc) {
                double a1, b1, b2, a2;
                if (!baab) { a1 = unitA(); b1 = unitB(); b2 = unitB(); a2 = unitA(); }
                else { b1 = unitB(); a1 = unitA(); a2 = unitA(); b2 = unitB(); }
                R.a_unit_s.push_back(a1); R.a_unit_s.push_back(a2); R.b_unit_s.push_back(b1); R.b_unit_s.push_back(b2);
                ratios.push_back(((b1 + b2) / 2) / ((a1 + a2) / 2)); heartbeat();
            }
            bs.push_back(median_of(ratios));
            int nb = (int)bs.size();
            if (nb == 16) {
                double r1 = lag1(bs);
                if (std::fabs(r1) > 0.2) {
                    if (s < 3) break;                                    // restart with doubled B
                    R.status = "NON-CONVERGED-AUTOCORRELATION"; done = true;
                }
            }
            for (int L = 0; L < 7 && !done; ++L) if (nb == kLooks[L] && !(nb == 16 && std::fabs(lag1(bs)) > 0.2)) {
                std::vector<double> srt = bs; std::sort(srt.begin(), srt.end()); int j = kRanks[L];
                double lo = srt[j - 1], hi = srt[nb - j], med = median_of(bs);
                if ((hi - lo) / 2 <= target * med || L == 6) { R.status = (hi - lo) / 2 <= target * med ? "CONVERGED" : "NON-CONVERGED-CHECKPOINT";
                    R.lo = lo; R.hi = hi; R.median = med; done = true; }
            }
            if (done) break;
        }
        Json sc = Json::obj(); sc["B"] = Json(B); Json arr = Json::arr(); for (double v : bs) arr.push(Json(fmtd(v))); sc["block_stats"] = arr; scheds.push(sc);
        if (done) break;
    }
    t["schedules"] = scheds; R.timing = t; return R;
}
// Energy per unit (REVISED-PROTOCOL §4.3; Amendment 1 §4.1: energy looks 8,12,16,24 windows, ranks 1,2,3,6; 5% target).
// One energy block = idle >= 60 s, then the windows of each arm in turn, then idle >= 60 s. P_idle = median of the idle samples.
template <class FU, class HB>
Json energy_windows(FU unit, HB heartbeat, Monitor& mon, double p_idle, double window_s = 10.0) {
    static const int looks[4] = {8, 12, 16, 24}, ranks[4] = {1, 2, 3, 6};
    std::vector<double> per_unit; Json wins = Json::arr(); std::string status = "NON-CONVERGED-CHECKPOINT"; double lo = 0, hi = 0, med = 0; int look_used = 0;
    for (int w = 0; w < 24; ++w) {
        if (mon.unsafe) die("unsafe hardware condition: " + mon.reason(), 6);
        double t0 = mono_s(); long units = 0; while (mono_s() - t0 < window_s) { unit(); ++units; heartbeat(); } double t1 = mono_s();
        int cnt = 0; double eg = mon.energy(t0, t1, &cnt);
        Json wj = Json::obj(); wj["t_s"] = Json(fmtd(t1 - t0)); wj["units"] = Json((long long)units); wj["e_gross_j"] = Json(fmtd(eg)); wj["sensor_samples"] = Json(cnt);
        wj["mean_power_w"] = Json(fmtd(eg / (t1 - t0))); wins.push(wj); per_unit.push_back((eg - p_idle * (t1 - t0)) / units);
        for (int L = 0; L < 4; ++L) if ((int)per_unit.size() == looks[L]) {
            std::vector<double> q = per_unit; std::sort(q.begin(), q.end()); int j = ranks[L]; lo = q[j - 1]; hi = q[q.size() - j]; med = median_of(per_unit); look_used = looks[L];
            if ((hi - lo) / 2 <= 0.05 * std::fabs(med)) status = "CONVERGED";
        }
        if (status == "CONVERGED") break;
    }
    Json e = Json::obj(); e["status"] = Json(status); e["j_per_unit_median"] = Json(fmtd(med)); e["ci_lo"] = Json(fmtd(lo)); e["ci_hi"] = Json(fmtd(hi));
    e["windows"] = wins; e["look_windows"] = Json(look_used);
    return e;
}
template <class FA, class FB, class HB>
Json energy_block(const std::string& nameA, FA unitA, const std::string& nameB, FB unitB, HB heartbeat, Monitor& mon) {
    auto idle = [&](double secs) { double t0 = mono_s(); while (mono_s() - t0 < secs) { std::this_thread::sleep_for(std::chrono::milliseconds(500)); heartbeat(); } return mon.median_power(t0, mono_s()); };
    double p0 = idle(60.0);
    Json ea = energy_windows(unitA, heartbeat, mon, p0), eb = energy_windows(unitB, heartbeat, mon, p0);
    double p1 = idle(60.0); double drift = std::fabs(p1 - p0) / p0;
    Json e = Json::obj(); e[nameA] = ea; e[nameB] = eb; e["p_idle_before_w"] = Json(fmtd(p0)); e["p_idle_after_w"] = Json(fmtd(p1));
    e["idle_drift_fraction"] = Json(fmtd(drift)); e["net_energy_valid"] = Json(drift <= 0.10);
    e["sensor"] = Json("hwmon power1_average of the allocated card: sensor-reported GPU power, not wall power; at the 210 W cap");
    e["method"] = Json("E_net/unit = (trapezoid integral of P - P_idle_before*T)/units per >=10 s window; median over windows; distribution-free CI at energy looks 8/12/16/24 (Bonferroni alpha/4)");
    return e;
}
// heartbeat file (stall protection): monotonic time and unit count, rewritten in place
struct Heartbeat { std::string path; long long units = 0; double last = 0;
    void beat() { ++units; double t = mono_s(); if (t - last < 0.5) return; last = t; FILE* f = std::fopen(path.c_str(), "w"); if (f) { std::fprintf(f, "%lld %.3f\n", units, t); std::fclose(f); } } };
