// Project Atlas X1 — Track C: persistent residues (C2) vs per-step reconstruction (C1). SPEC.md §3, §5.
// Uses only the Q1-qualified hipblasGemmStridedBatchedEx i8->i32 TN path (batched over residue channels), K = n <= 16384 (no-wrap).
// Modes:  verify  -> one exact-output execution per arm, files for the independent verifier (SPEC §8)
//         pilot   -> verify + paired C2/C1 timing per accounting + energy (normal build)
//         phase   -> instrumented build only: C1 phase split (reconstruction+conversion share), never an end-to-end result
#include "xcore.hpp"

static const char* kVersion = "atlas_c 1.0.1";

// ---------------------------------------------------------------- kernels (element logic lives in xcore.hpp)
__global__ void k_to_res(const int8_t* in, int8_t* out, size_t n2, Basis B) {          // int8 -> c channels of centred residues
    size_t e = blockIdx.x * (size_t)blockDim.x + threadIdx.x; if (e >= n2) return;
    int v = in[e];
    for (int i = 0; i < B.c; ++i) out[(size_t)i * n2 + e] = res_of_i64(v, B.m[i]);
}
__global__ void k_reduce(const int32_t* in, int8_t* out, size_t n2, Basis B) {         // C2 step: exact centred re-reduction
    size_t e = blockIdx.x * (size_t)blockDim.x + threadIdx.x; if (e >= n2) return;
    for (int i = 0; i < B.c; ++i) out[(size_t)i * n2 + e] = res_of_i64(in[(size_t)i * n2 + e], B.m[i]);
}
__global__ void k_decode(const int32_t* in, U192* out, size_t n2, Basis B) {           // final decode (both arms)
    size_t e = blockIdx.x * (size_t)blockDim.x + threadIdx.x; if (e >= n2) return;
    int r[20]; for (int i = 0; i < B.c; ++i) r[i] = res_of_i64(in[(size_t)i * n2 + e], B.m[i]);
    out[e] = decode_garner(r, B);
}
// C1 step: decode to the exact integer in the interval, MATERIALISE it, and re-convert the materialised integer to residues
__global__ void k_c1_step(const int32_t* in, U192* mat, int8_t* out, size_t n2, Basis B) {
    size_t e = blockIdx.x * (size_t)blockDim.x + threadIdx.x; if (e >= n2) return;
    int r[20]; for (int i = 0; i < B.c; ++i) r[i] = res_of_i64(in[(size_t)i * n2 + e], B.m[i]);
    U192 v = decode_garner(r, B); mat[e] = v;
    for (int i = 0; i < B.c; ++i) out[(size_t)i * n2 + e] = res_of_i192(v, i, B);
}
static inline dim3 grid_for(size_t n) { return dim3((unsigned)((n + 255) / 256)); }

// ---------------------------------------------------------------- host-side class generators (SPEC §3.1-3.3), math orientation
struct Mat8 { int n; std::vector<int8_t> a; int8_t& at(int i, int j) { return a[(size_t)i * n + j]; } int8_t at(int i, int j) const { return a[(size_t)i * n + j]; } };
static Mat8 gen_X(int n, bool w_class) {
    Mat8 X{n, std::vector<int8_t>((size_t)n * n)};
    for (int i = 0; i < n; ++i) for (int j = 0; j < n; ++j) X.at(i, j) = w_class ? (int8_t)-128 : (int8_t)x_uni(1, 1, i, j, -128, 127);
    return X;
}
static std::vector<Mat8> gen_TL(int n, int k) {
    int m = n / 2; std::vector<Mat8> F(k + 1);
    for (int j = 1; j <= k; ++j) {
        Mat8 M{n, std::vector<int8_t>((size_t)n * n, 0)}; for (int i = 0; i < n; ++i) M.at(i, i) = 1;
        for (int a = 0; a < m; ++a) for (int b = 0; b < m; ++b) {
            int8_t v = (int8_t)x_uni(1, 1000 + j, a, b, -127, 127);
            if (j % 2) M.at(a, m + b) = v; else M.at(m + a, b) = v;       // T(E): top-right block; L(F): bottom-left block
        }
        F[j] = M;
    }
    std::vector<Mat8> seq;                                                // M_1..M_k, M_k^-1..M_1^-1 (inverse = negate the block)
    for (int j = 1; j <= k; ++j) seq.push_back(F[j]);
    for (int j = k; j >= 1; --j) { Mat8 I = F[j]; for (int i = 0; i < n; ++i) for (int l = 0; l < n; ++l) if (i != l) I.at(i, l) = (int8_t)-I.at(i, l); seq.push_back(I); }
    return seq;
}
static std::vector<Mat8> gen_W(int n, int d) { std::vector<Mat8> s; for (int j = 0; j < d; ++j) s.push_back(Mat8{n, std::vector<int8_t>((size_t)n * n, (int8_t)-128)}); return s; }
static std::vector<Mat8> gen_G(int n, int d) {
    std::vector<Mat8> s;
    for (int j = 1; j <= d; ++j) {
        std::vector<int> sig(n); for (int i = 0; i < n; ++i) sig[i] = i;
        for (int t = n - 1; t >= 1; --t) std::swap(sig[t], sig[(int)x_uni(1, 2000 + j, t, 0, 0, t)]);
        Mat8 M{n, std::vector<int8_t>((size_t)n * n)};
        for (int i = 0; i < n; ++i) for (int l = 0; l < n; ++l) M.at(i, l) = (int8_t)x_uni(1, 3000 + j, i, l, -1, 1);
        for (int i = 0; i < n; ++i) { int u = (int)x_uni(1, 2100 + j, i, 0, 64, 126); int sg = x_uni(1, 2200 + j, i, 0, 0, 1) == 1 ? 1 : -1; M.at(i, sig[i]) = (int8_t)(M.at(i, sig[i]) + sg * u); }
        s.push_back(M);
    }
    return s;
}
// SPEC §3.3 planner: exact B and minimum admitted c. B <= 128 * (126 + 16384)^8 < 2^120, so unsigned 128-bit arithmetic is exact here
// (d <= 8 is enforced for class G); P_c above 2^127 is compared as "larger than any representable B".
typedef unsigned __int128 u128;
static int plan_c_min(const Mat8& X, const std::vector<Mat8>& ops, u128* Bout) {
    int n = X.n; u128 maxX = 0, rowX = 0;
    for (int i = 0; i < n; ++i) { long long rs = 0; for (int j = 0; j < n; ++j) { int v = std::abs((int)X.at(i, j)); rs += v; if ((u128)v > maxX) maxX = v; } if ((u128)rs > rowX) rowX = rs; }
    u128 p1 = 1, pinf = 1;
    for (auto& M : ops) { long long c1 = 0, ci = 0;
        for (int l = 0; l < n; ++l) { long long s = 0; for (int i = 0; i < n; ++i) s += std::abs((int)M.at(i, l)); c1 = std::max(c1, s); }
        for (int i = 0; i < n; ++i) { long long s = 0; for (int l = 0; l < n; ++l) s += std::abs((int)M.at(i, l)); ci = std::max(ci, s); }
        p1 *= (u128)c1; pinf *= (u128)ci; }
    u128 B = std::min(maxX * p1, rowX * pinf); if (Bout) *Bout = B;
    u128 P = 1; bool big = false;
    for (int c = 1; c <= 20; ++c) {
        if (!big) { if (P > (((u128)1 << 127) / 256)) big = true; else P *= (u128)kModuli[c - 1]; }
        if (c >= 8 && (big || B <= P / 2 - 1)) return c;
    }
    return -1;
}
static std::string big_log2(u128 v) { if (v == 0) return "-inf"; int bits = 0; while (v > ((u128)1 << 60)) { v >>= 1; ++bits; } return fmtd(std::log2((double)(uint64_t)v) + bits); }

// ---------------------------------------------------------------- device state and chain units
struct Chain {
    int n, d; Basis B; size_t n2; hipblasHandle_t h; hipStream_t st;
    int8_t *X, *ops_raw, *ops_res, *Z, *scratch; int32_t* C; U192* V;
    size_t bytes = 0;
    template <class T> T* dalloc(size_t cnt) { T* p = nullptr; HIPCHK(hipMalloc(&p, cnt * sizeof(T))); bytes += cnt * sizeof(T); return p; }
    void init(int n_, int d_, const Basis& B_, const Mat8& Xh, const std::vector<Mat8>& ops) {
        n = n_; d = d_; B = B_; n2 = (size_t)n * n;
        X = dalloc<int8_t>(n2); ops_raw = dalloc<int8_t>(n2 * d); ops_res = dalloc<int8_t>(n2 * d * B.c); Z = dalloc<int8_t>(n2 * B.c);
        scratch = dalloc<int8_t>(n2 * B.c); C = dalloc<int32_t>(n2 * B.c); V = dalloc<U192>(n2);
        HIPCHK(hipMemcpy(X, Xh.a.data(), n2, hipMemcpyHostToDevice));   // row-major Y orientation (SPEC §0)
        std::vector<int8_t> cm(n2);
        for (int j = 0; j < d; ++j) {                                    // operators stored column-major: TN computes M^T Z = (Y M)^T
            for (int i = 0; i < n; ++i) for (int l = 0; l < n; ++l) cm[(size_t)l * n + i] = ops[j].at(i, l);
            HIPCHK(hipMemcpy(ops_raw + n2 * j, cm.data(), n2, hipMemcpyHostToDevice));
        }
        for (int j = 0; j < d; ++j) k_to_res<<<grid_for(n2), 256>>>(ops_raw + n2 * j, ops_res + n2 * B.c * j, n2, B);   // pre-conversion (amortized)
        HIPCHK(hipDeviceSynchronize());
    }
    void gemm(const int8_t* opres) {
        const int32_t one = 1, zero = 0; long long s = (long long)n2;
        BLASCHK(hipblasGemmStridedBatchedEx(h, HIPBLAS_OP_T, HIPBLAS_OP_N, n, n, n, &one, opres, HIP_R_8I, n, s, Z, HIP_R_8I, n, s, &zero, C, HIP_R_32I, n, s,
                                            B.c, HIPBLAS_COMPUTE_32I, HIPBLAS_GEMM_DEFAULT));
    }
    // One timed unit (SPEC §5). save(j) is called after step j in verify mode only (copies the materialised V_j).
    template <class SaveFn> void run(bool c1, bool cold, SaveFn save, std::vector<hipEvent_t>* ev = nullptr) {
        auto mark = [&](int tag) { if (ev) { hipEvent_t e; HIPCHK(hipEventCreate(&e)); HIPCHK(hipEventRecord(e, 0)); ev->push_back(e); (void)tag; } };
        mark(0);
        k_to_res<<<grid_for(n2), 256>>>(X, Z, n2, B);
        mark(1);
        for (int j = 0; j < d; ++j) {
            const int8_t* opres = ops_res + n2 * B.c * j;
            if (cold) { k_to_res<<<grid_for(n2), 256>>>(ops_raw + n2 * j, scratch, n2, B); opres = scratch; }
            mark(2);
            gemm(opres);
            mark(3);
            if (j + 1 < d) {
                if (c1) { k_c1_step<<<grid_for(n2), 256>>>(C, V, Z, n2, B); save(j + 1); }
                else k_reduce<<<grid_for(n2), 256>>>(C, Z, n2, B);
            } else k_decode<<<grid_for(n2), 256>>>(C, V, n2, B);
            mark(4);
        }
        HIPCHK(hipDeviceSynchronize());
    }
};

// ---------------------------------------------------------------- main
int main(int argc, char** argv) {
    std::string mode, cls, outdir, arms = "C2,C1"; int n = 0, d = 0, c = 0, k = 0; bool energy = false; IdArgs ida;
    for (int i = 1; i < argc; ++i) {
        std::string s = argv[i]; auto v = [&]() -> std::string { if (i + 1 >= argc) die("missing value for " + s, 4); return argv[++i]; };
        if (s == "--mode") mode = v(); else if (s == "--class") cls = v(); else if (s == "--out-dir") outdir = v();
        else if (s == "--n") n = std::atoi(v().c_str()); else if (s == "--d") d = std::atoi(v().c_str()); else if (s == "--c") c = std::atoi(v().c_str());
        else if (s == "--k") k = std::atoi(v().c_str()); else if (s == "--arms") arms = v(); else if (s == "--energy") energy = true;
        else if (s == "--expect-pci") ida.pci = v(); else if (s == "--backend-setting") ida.backend = v();
        else if (s == "--plan-only") mode = "plan";
        else die("unknown argument " + s, 4);
    }
    if (cls != "TL" && cls != "W" && cls != "G") die("--class TL|W|G required", 4);
    if (n <= 0 || n > 16384 || n % 2) die("--n must be even, <= 16384 (no-wrap K limit, SPEC §2)", 4);
    if (cls == "TL") { if (k <= 0) die("--k (certified) required for TL", 4); d = 2 * k; }
    if (cls == "G" && (d < 1 || d > 8)) die("class G: 1 <= d <= 8 (planner arithmetic bound)", 4);
    Mat8 X = gen_X(n, cls == "W");
    if (cls == "TL") { X.at(0, 0) = -128; for (int j = 0; j < n; ++j) X.at(n - 1, j) = -128; }
    std::vector<Mat8> ops = cls == "TL" ? gen_TL(n, k) : cls == "W" ? gen_W(n, d) : gen_G(n, d);
    u128 Bbound = 0; int cmin = cls == "G" ? plan_c_min(X, ops, &Bbound) : -1;
    if (mode == "plan") { std::printf("{\"class\":\"%s\",\"n\":%d,\"d\":%d,\"B_log2\":\"%s\",\"c_min\":%d}\n", cls.c_str(), n, d, big_log2(Bbound).c_str(), cmin); return 0; }
    if (c < 1 || c > 20) die("--c 1..20 required", 4);
    if (mode != "verify" && mode != "pilot" && mode != "phase") die("--mode verify|pilot|phase", 4);
#ifdef ATLAS_INSTRUMENTED
    if (mode != "phase") die("instrumented build: only --mode phase is allowed (never an end-to-end result)", 4);
#else
    if (mode == "phase") die("--mode phase requires the instrumented build", 4);
#endif
    if (mkdir(outdir.c_str(), 0755) != 0) die("cannot create --out-dir (must not exist): " + outdir, 4);
    Recorder rec; if (!rec.open(outdir + "/q1style.jsonl")) die("cannot create record", 4);
    Json id = run_identity(ida, rec, kVersion);
    Heartbeat hb{outdir + "/heartbeat"};
    Monitor mon; mon.start(ida.pci, ida.cap);
    HIPCHK(hipSetDevice(0));
    Basis B = make_basis(c);
    // memory plan (REVISED-PROTOCOL §3.5): <= 80 % of 34,208,743,424 B and free >= plan + 1 GiB
    size_t n2 = (size_t)n * n; size_t plan = n2 * (1 + d + (size_t)d * c + 2 * c) + n2 * c * 4 + n2 * 24;
    size_t fr = 0, tot = 0; HIPCHK(hipMemGetInfo(&fr, &tot));
    Json cfg = Json::obj(); cfg["kind"] = Json("config"); cfg["class"] = Json(cls); cfg["n"] = Json(n); cfg["d"] = Json(d); cfg["c"] = Json(c); cfg["k"] = Json(k);
    cfg["log2_halfP"] = Json(fmtd(basis_log2_halfP(B))); cfg["planned_device_bytes"] = Json((long long)plan); cfg["free_before"] = Json((long long)fr);
    if (cls == "G") { cfg["planner_B_log2"] = Json(big_log2(Bbound)); cfg["planner_c_min"] = Json(cmin); cfg["admission"] = Json(c >= cmin ? "ADMITTED-F" : "NOT-ADMITTED"); }
    cfg["version"] = Json(kVersion);
#ifdef ATLAS_INSTRUMENTED
    cfg["build"] = Json("instrumented");
#else
    cfg["build"] = Json("normal");
#endif
    rec.write(cfg);
    if (plan > 27366994739ull || fr < plan + (1ull << 30)) die("memory plan exceeds the 80 % budget or free memory", 5);
    if (cls == "G" && c < cmin) die("configuration not admitted (c < c_min)", 4);

    Chain ch; BLASCHK(hipblasCreate(&ch.h)); ch.init(n, d, B, X, ops);
    std::vector<std::string> armv; { std::string a = arms; size_t p; while ((p = a.find(',')) != std::string::npos) { armv.push_back(a.substr(0, p)); a = a.substr(p + 1); } armv.push_back(a); }
    auto rowsR16 = [&]() { std::vector<int> r; for (int t = 0; t < 16; ++t) r.push_back((int)x_uni(1, 8, t, 0, 0, n - 1)); return r; };

#ifdef ATLAS_INSTRUMENTED
    // phase split of C1 (SPEC §5): events between phases; share = (conversion + per-step reconstruction/reconversion + final decode) / total
    Json ph = Json::obj();
    for (bool cold : {false, true}) {
        std::vector<double> shares, totals;
        for (int u = 0; u < 40; ++u) {
            std::vector<hipEvent_t> ev; ch.run(true, cold, [](int) {}, &ev); float total = 0, gemm = 0, x;
            HIPCHK(hipEventElapsedTime(&total, ev.front(), ev.back()));
            // events: 0 start,1 after X conv, then per step: 2 after op conv (cold) / marker, 3 after gemm, 4 after step kernel
            for (int j = 0; j < d; ++j) { HIPCHK(hipEventElapsedTime(&x, ev[2 + 3 * j], ev[3 + 3 * j])); gemm += x; }
            if (u >= 10) { shares.push_back((total - gemm) / total); totals.push_back(total); }
            for (auto e : ev) (void)hipEventDestroy(e); hb.beat();
        }
        Json o = Json::obj(); o["c1_recon_conv_share_median"] = Json(fmtd(median_of(shares))); o["units"] = Json((int)shares.size()); o["c1_total_ms_median"] = Json(fmtd(median_of(totals)));
        o["definition"] = Json("1 - (sum of residue-GEMM intervals)/(chain interval); includes X conversion, operator conversion (cold only), per-step decode+materialise+reconvert, final decode");
        ph[cold ? "cold-operand" : "amortized"] = o;
    }
    Json pr = Json::obj(); pr["kind"] = Json("phase-split"); pr["result"] = ph; rec.write(pr);
#else
    // verified executions (SPEC §3, §8)
    for (auto& arm : armv) {
        bool c1 = arm == "C1"; std::string rd = outdir + "/verify-" + arm; if (mkdir(rd.c_str(), 0755) != 0) die("mkdir " + rd);
        std::vector<int> R16 = rowsR16(); std::vector<U192> host(n2);
        auto save = [&](int j) {
            if (!c1 || j >= d) return;
            HIPCHK(hipDeviceSynchronize()); HIPCHK(hipMemcpy(host.data(), ch.V, n2 * sizeof(U192), hipMemcpyDeviceToHost));
            if (n <= 1024) { if (!write_file(rd + "/step_" + std::to_string(j) + ".i192", host.data(), n2 * sizeof(U192))) die("write step"); }
            else { std::vector<U192> rows; for (int r : R16) rows.insert(rows.end(), host.begin() + (size_t)r * n, host.begin() + (size_t)(r + 1) * n);
                   if (!write_file(rd + "/steprows_" + std::to_string(j) + ".i192", rows.data(), rows.size() * sizeof(U192))) die("write steprows"); }
        };
        ch.run(c1, false, save);
        HIPCHK(hipMemcpy(host.data(), ch.V, n2 * sizeof(U192), hipMemcpyDeviceToHost));
        if (!write_file(rd + "/final.i192", host.data(), n2 * sizeof(U192))) die("write final");
        std::string rows; for (int r : R16) rows += std::to_string(r) + "\n"; write_file(rd + "/rows.txt", rows.data(), rows.size());
        Json p = Json::obj(); p["track"] = Json("C"); p["class"] = Json(cls); p["n"] = Json(n); p["d"] = Json(d); p["c"] = Json(c); p["arm"] = Json(arm); p["seed"] = Json(1);
        if (cls == "TL") p["k"] = Json(k);
        std::string ps = json_canonical(p) + "\n"; write_file(rd + "/params.json", ps.data(), ps.size());
        Json vr = Json::obj(); vr["kind"] = Json("verified-execution"); vr["arm"] = Json(arm); vr["final_sha256"] = Json(sha256_hex(host.data(), n2 * sizeof(U192))); rec.write(vr);
        hb.beat();
    }
    if (mode == "pilot") {
        Json ex = Json::obj(); if (!exclusive_now(ida, &ex)) die("exclusivity lost before timing: " + json_canonical(ex), 7);
        std::vector<U192> chk(n2);
        for (bool cold : {false, true}) {
            std::string acc = cold ? "cold-operand" : "amortized";
            auto unit = [&](bool c1) { double t0 = mono_s(); ch.run(c1, cold, [](int) {}); return mono_s() - t0; };
            PairResult pr = paired_blocks("C2", "C1", acc, n, [&] { return unit(true); }, [&] { return unit(false); }, [&] { hb.beat(); }, &mon);
            // the timed computation must still produce the verified result
            HIPCHK(hipMemcpy(chk.data(), ch.V, n2 * sizeof(U192), hipMemcpyDeviceToHost));
            Json r = Json::obj(); r["kind"] = Json("timing"); r["accounting"] = Json(acc); r["TIMING"] = pr.timing; r["status_online"] = Json(pr.status);
            r["ratio_median"] = Json(fmtd(pr.median)); r["ci"] = Json(fmtd(pr.lo) + ".." + fmtd(pr.hi));
            r["C1_unit_s_median"] = Json(fmtd(median_of(pr.a_unit_s))); r["C2_unit_s_median"] = Json(fmtd(median_of(pr.b_unit_s)));
            r["units_each"] = Json((long long)pr.a_unit_s.size()); r["final_after_timing_sha256"] = Json(sha256_hex(chk.data(), n2 * sizeof(U192)));
            rec.write(r);
            if (energy) {
                Json e = energy_block("C1", [&] { ch.run(true, cold, [](int) {}); }, "C2", [&] { ch.run(false, cold, [](int) {}); }, [&] { hb.beat(); }, mon);
                Json er = Json::obj(); er["kind"] = Json("energy"); er["accounting"] = Json(acc); er["result"] = e; rec.write(er);
            }
            if (!exclusive_now(ida, &ex)) die("exclusivity lost during timing: " + json_canonical(ex), 7);
        }
    }
#endif
    size_t fr2 = 0; HIPCHK(hipMemGetInfo(&fr2, &tot));
    Json ex = Json::obj(); bool exok = exclusive_now(ida, &ex); mon.halt();
    Json sm = Json::obj(); sm["kind"] = Json("summary"); sm["device_bytes_allocated"] = Json((long long)ch.bytes); sm["free_after"] = Json((long long)fr2);
    sm["post_run_exclusive_and_cap_ok"] = Json(exok); sm["post_run"] = ex; sm["unsafe_condition"] = Json(mon.unsafe.load());
    rec.write(sm); rec.close();
    return exok ? 0 : 7;
}
