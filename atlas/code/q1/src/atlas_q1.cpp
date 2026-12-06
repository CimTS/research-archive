// Project Atlas Q1 qualification harness. Host code only: hipBLAS library calls, no custom GPU kernels.
// Order of operations: environment + sysfs identity checks (no HIP) -> HIP identity checks (no allocation) -> work.
// Usage (see Q1P/FROZEN-Q1-MANIFEST.json for the exact frozen launch commands):
//   atlas_q1 --expect-pci <gpu-pci> --expect-power-cap-uw 210000000 --backend-setting {unset|0|1} --out FILE
//            [--sysfs-root /sys] [--busy-max 5] [--vram-max-bytes N] [--allow-unverified-exclusivity] [--seed N]
//   atlas_q1 --print-suite      (prints the frozen suite description; makes no HIP or library call)
#include <hip/hip_runtime_api.h>
#include <hipblas/hipblas.h>
#include <rocprofiler-sdk-roctx/roctx.h>
#include <unistd.h>
#include <chrono>
#include <thread>
#include "atlas_core.hpp"

using namespace atlas;

static const char* kVersion = "atlas_q1 1.0.0";

struct Args {
    std::string pci, out, backend, sysfs = "/sys"; long long cap = -1; int busy_max = 5; long long vram_max = 512ll << 20;
    bool allow_unverified = false, print_suite = false; uint64_t seed = 20261205ull;
};
static int usage(const char* m) { std::fprintf(stderr, "atlas_q1: %s\n", m); return 4; }

static Json suite_json(uint64_t seed) {
    Json s = Json::obj(); s["version"] = Json(kVersion); s["seed"] = Json((unsigned long long)seed);
    for (int strided = 0; strided < 2; ++strided) {
        Json arr = Json::arr();
        for (auto& c : int_suite(strided)) {
            Json j = Json::obj(); j["id"] = Json(c.id); j["class"] = Json(cls_name(c.cls)); j["unsupported_doc"] = Json(c.unsup_doc); j["core"] = Json(c.core);
            j["m"] = Json(c.m); j["n"] = Json(c.n); j["k"] = Json(c.k); j["lda"] = Json(c.lda()); j["ldb"] = Json(c.ldb()); j["ldc"] = Json(c.ldc());
            j["batch"] = Json(c.batch); j["strideA"] = Json(c.strideA()); j["strideB"] = Json(c.strideB()); j["strideC"] = Json(c.strideC());
            j["gen"] = Json((int)c.gen); j["a"] = Json(c.a_val); j["b"] = Json(c.b_val); j["carry_a"] = Json(c.carry_a); j["carry_b"] = Json(c.carry_b); j["offset"] = Json(c.offset);
            j["alias_of"] = Json(c.alias_of); j["doc"] = Json(c.doc); arr.push(j);
        }
        s[strided ? "int_strided" : "int_single"] = arr;
    }
    for (int f32 = 0; f32 < 2; ++f32) { Json fa = Json::arr();
    for (auto& c : fp_suite(f32)) { Json j = Json::obj(); j["id"] = Json(c.id); j["class"] = Json(cls_name(c.cls)); j["core"] = Json(c.core); j["m"] = Json(c.m); j["n"] = Json(c.n); j["k"] = Json(c.k);
        j["lda"] = Json(fp_lda(c)); j["ldb"] = Json(fp_ldb(c)); j["ldc"] = Json(fp_ldc(c)); j["transA"] = Json(c.transA); j["kind"] = Json(c.kind); fa.push(j); }
    s[f32 ? "fp32" : "fp64"] = fa; }
    Json ic = Json::arr(); for (auto& x : int_required_core()) ic.push(Json(x)); s["int_required_core"] = ic;
    Json fc = Json::arr(); for (auto& x : fp_required_core()) fc.push(Json(x)); s["fp_required_core"] = fc;
    s["contract_fp"] = Json("F*: |C-ref| <= gamma_K*(|A||B|) + 2^-53|ref| + 16(2K+2)2^-106(|A||B|) (x(1+2^-50)), u=2^-53 (FP64), 2^-24 (FP32); FX*: exact equality with the int64 reference (all partial sums exactly representable); alpha=1 beta=0; NaN/Inf fails");
    s["contract_int"] = Json("exact equality with int64 reference from logical matrices; C padding, gaps and guard zones unchanged; inputs unchanged");
    return s;
}

// ------------------------------------------------------------------ device helpers
// Classification uses hipDeviceSynchronize only; the sticky last error is cleared before each call and recorded separately.
static void clear_last_error() { (void)hipGetLastError(); }
static int sync_status(int* last_error) { hipError_t e = hipDeviceSynchronize(); *last_error = (int)hipGetLastError(); return (int)e; }
template <class T> struct DevBuf {
    T* p = nullptr; size_t n = 0; hipError_t err = hipSuccess;
    explicit DevBuf(size_t count) : n(count) { err = hipMalloc((void**)&p, std::max<size_t>(1, n) * sizeof(T)); }
    ~DevBuf() { if (p) (void)hipFree(p); }
    bool up(const std::vector<T>& h) { return hipMemcpy(p, h.data(), n * sizeof(T), hipMemcpyHostToDevice) == hipSuccess; }
    bool down(std::vector<T>& h) { h.resize(n); return hipMemcpy(h.data(), p, n * sizeof(T), hipMemcpyDeviceToHost) == hipSuccess; }
};
static std::string sha_vec(const void* p, size_t bytes) { return sha256_hex(p, bytes); }

struct Ctx { Recorder* rec; std::string backend; hipblasHandle_t h; uint64_t seed; std::map<std::string, PathTally> tallies; };

static Json base_record(const std::string& path, const std::string& backend, const std::string& id, const std::string& cls, bool core) {
    Json r = Json::obj(); r["kind"] = Json("test"); r["path"] = Json(path); r["backend_setting"] = Json(backend);
    r["test_id"] = Json(id); r["class"] = Json(cls); r["required_core"] = Json(core); r["observed"] = Json(); return r;
}
static void emit(Ctx& x, Json r) {
    tally(x.tallies[r["path"].s], r["class"].s, r["required_core"].b, r["test_id"].s, r["outcome"].s);
    x.rec->write(r);
}

// ------------------------------------------------------------------ integer paths
static void run_int_path(Ctx& x, bool strided) {
    const std::string path = strided ? "hipblasGemmStridedBatchedEx.i8i32.TN" : "hipblasGemmEx.i8i32.TN";
    bool probe_unsupported = false; int32_t n1_value = 0; int64_t n1_exact = 0; bool n1_ok = false; int n1_status = -1; std::string n1_outcome = "(not run)";
    for (const IntCase& c : int_suite(strided)) {
        Json r = base_record(path, x.backend, c.id, cls_name(c.cls), c.core);
        r["m"] = Json(c.m); r["n"] = Json(c.n); r["k"] = Json(c.k); r["lda"] = Json(c.lda()); r["ldb"] = Json(c.ldb()); r["ldc"] = Json(c.ldc());
        r["batch"] = Json(c.batch); r["strideA"] = Json(c.strideA()); r["strideB"] = Json(c.strideB()); r["strideC"] = Json(c.strideC()); r["offset"] = Json(c.offset);
        r["alias_of"] = Json(c.alias_of); r["api_status"] = Json(-1); r["sync_status"] = Json(-1);
        if (c.unsup_doc) { r["outcome"] = Json("UNSUPPORTED-DOC"); r["observed"] = Json(c.doc); emit(x, r); continue; }
        if (probe_unsupported && c.cls != Cls::PROBE) { r["outcome"] = Json("SKIPPED-PROBE-UNSUPPORTED"); emit(x, r); continue; }
        if (c.cls == Cls::RESIDUE) {
            if (!n1_ok) {  // N1 gave no observation: mirror its outcome (never OBSERVED-* without a successful call)
                bool keep = n1_outcome == "UNSUPPORTED-API" || n1_outcome == "INVALID-TEST" || n1_outcome == "SKIPPED-PROBE-UNSUPPORTED";
                r["outcome"] = Json(keep ? n1_outcome : std::string("INVALID-TEST")); r["observed"] = Json("N1 produced no value (N1 outcome " + n1_outcome + ")");
                r["api_status"] = Json(n1_status); r["derived_from"] = Json("N1"); }
            else { IntVerdict v = classify_residue(n1_value, n1_exact); r["outcome"] = Json(v.outcome); r["observed"] = Json(v.observed);
                   r["api_status"] = Json(n1_status); r["sync_status"] = Json(0); r["derived_from"] = Json("N1"); }
            emit(x, r); continue;
        }

        IntBuffers hb = make_int_buffers(c, x.seed);
        std::vector<int64_t> exact = int_reference(c, hb);
        r["input_sha256"] = Json(sha_vec(hb.A.data(), hb.A.size()) + ":" + sha_vec(hb.B.data(), hb.B.size()));
        r["expected_sha256"] = Json(sha_vec(exact.data(), exact.size() * sizeof(int64_t)));
        const size_t cfull = hb.c_elems + 2 * GUARD_ELEMS;
        DevBuf<int8_t> dA(hb.a_elems), dB(hb.b_elems); DevBuf<int32_t> dC(cfull);
        std::vector<int32_t> cinit(cfull, GUARD_I32);
        if (dA.err || dB.err || dC.err || !dA.up(hb.A) || !dB.up(hb.B) || !dC.up(cinit)) {
            r["outcome"] = Json("INVALID-TEST"); r["observed"] = Json("device allocation or upload failed"); emit(x, r); continue; }
        const int32_t alpha = 1, beta = 0;
        const std::string label = "atlas:" + path + ":" + c.id + ":" + x.backend;
        clear_last_error();
        roctxRangePushA(label.c_str());
        hipblasStatus_t st;
        if (!strided)
            st = hipblasGemmEx(x.h, HIPBLAS_OP_T, HIPBLAS_OP_N, c.m, c.n, c.k, &alpha, dA.p + c.offset, HIP_R_8I, c.lda(),
                               dB.p + c.offset, HIP_R_8I, c.ldb(), &beta, dC.p + GUARD_ELEMS, HIP_R_32I, c.ldc(), HIPBLAS_COMPUTE_32I, HIPBLAS_GEMM_DEFAULT);
        else
            st = hipblasGemmStridedBatchedEx(x.h, HIPBLAS_OP_T, HIPBLAS_OP_N, c.m, c.n, c.k, &alpha, dA.p + c.offset, HIP_R_8I, c.lda(), c.strideA(),
                               dB.p + c.offset, HIP_R_8I, c.ldb(), c.strideB(), &beta, dC.p + GUARD_ELEMS, HIP_R_32I, c.ldc(), c.strideC(),
                               c.batch, HIPBLAS_COMPUTE_32I, HIPBLAS_GEMM_DEFAULT);
        int last_err = 0; int ss = sync_status(&last_err);
        roctxRangePop();
        r["api_status"] = Json((int)st); r["sync_status"] = Json(ss); r["last_error_after"] = Json(last_err); r["roctx_label"] = Json(label);
        std::vector<int32_t> cout; std::vector<int8_t> aout, bout;
        bool rd = dC.down(cout) && dA.down(aout) && dB.down(bout);
        // logical C in reference order: batch-major, then column-major (index b*m*n + i + j*m)
        std::vector<int32_t> got_ordered; bool guards = true;
        if (rd) {
            std::vector<char> logical(cfull, 0);
            for (int b = 0; b < c.batch; ++b) for (int j = 0; j < c.n; ++j) for (int i = 0; i < c.m; ++i) {
                size_t pos = GUARD_ELEMS + (size_t)b * c.strideC() + i + (size_t)j * c.ldc(); logical[pos] = 1; got_ordered.push_back(cout[pos]); }
            for (size_t t = 0; t < cfull; ++t) if (!logical[t] && cout[t] != GUARD_I32) { guards = false; break; }
        }
        bool inputs_ok = rd && aout == hb.A && bout == hb.B;
        IntVerdict v = rd ? classify_int(c, (int)st, ss, got_ordered, exact, guards, inputs_ok)
                          : IntVerdict{"INVALID-TEST", 0, "", "readback failed", true, true};
        if (c.cls == Cls::PROBE && v.outcome == "PROBE-UNSUPPORTED") probe_unsupported = true;
        if (c.id == "N1" && rd && st == HIPBLAS_STATUS_SUCCESS && ss == 0 && !got_ordered.empty()) { n1_value = got_ordered[0]; n1_exact = exact[0]; n1_ok = true; n1_status = (int)st; }
        if (c.id == "N1") { n1_outcome = v.outcome; n1_status = (int)st; }
        r["outcome"] = Json(v.outcome); r["mismatches"] = Json(v.mismatches); r["first_mismatch"] = Json(v.first);
        r["guard_ok"] = Json(v.guard_ok); r["inputs_ok"] = Json(v.inputs_ok);
        if (!v.observed.empty()) r["observed"] = Json(v.observed);
        r["output_sha256"] = Json(sha_vec(got_ordered.data(), got_ordered.size() * sizeof(int32_t)));
        emit(x, r);
    }
}

// ------------------------------------------------------------------ floating-point paths
template <class T> static void run_fp_path(Ctx& x) {
    const bool fp32 = sizeof(T) == 4;
    const std::string path = fp32 ? "hipblasSgemm.NN" : "hipblasDgemm.NN";
    bool probe_unsupported = false;
    for (const FpCase& c : fp_suite(fp32)) {
        Json r = base_record(path, x.backend, c.id, cls_name(c.cls), c.core);
        r["m"] = Json(c.m); r["n"] = Json(c.n); r["k"] = Json(c.k); r["lda"] = Json(fp_lda(c)); r["ldb"] = Json(fp_ldb(c)); r["ldc"] = Json(fp_ldc(c));
        r["layout"] = Json(c.transA ? "TN" : "NN"); r["api_status"] = Json(-1); r["sync_status"] = Json(-1);
        if (probe_unsupported && c.cls != Cls::PROBE) { r["outcome"] = Json("SKIPPED-PROBE-UNSUPPORTED"); emit(x, r); continue; }
        std::vector<double> A, B; make_fp(c, x.seed, fp32, A, B);
        FpRef R = fp_reference(c, A, B);
        std::vector<T> hA(A.begin(), A.end()), hB(B.begin(), B.end());
        r["input_sha256"] = Json(sha_vec(hA.data(), hA.size() * sizeof(T)) + ":" + sha_vec(hB.data(), hB.size() * sizeof(T)));
        r["expected_sha256"] = Json(sha_vec(R.ref.data(), R.ref.size() * sizeof(double)));
        const size_t clog = (size_t)fp_ldc(c) * c.n, cfull = clog + 2 * GUARD_ELEMS;
        T guard; if constexpr (sizeof(T) == 4) { uint32_t g = 0x7fa5beefu; std::memcpy(&guard, &g, 4); } else { uint64_t g = 0x7ff4deadbeef0000ull; std::memcpy(&guard, &g, 8); }
        std::vector<T> cinit(cfull, guard);
        DevBuf<T> dA(hA.size()), dB(hB.size()), dC(cfull);
        if (dA.err || dB.err || dC.err || !dA.up(hA) || !dB.up(hB) || !dC.up(cinit)) { r["outcome"] = Json("INVALID-TEST"); r["observed"] = Json("device allocation or upload failed"); emit(x, r); continue; }
        const T alpha = 1, beta = 0;
        const std::string label = "atlas:" + path + ":" + c.id + ":" + x.backend;
        clear_last_error();
        roctxRangePushA(label.c_str());
        hipblasStatus_t st;
        hipblasOperation_t ta = c.transA ? HIPBLAS_OP_T : HIPBLAS_OP_N;
        if (fp32) st = hipblasSgemm(x.h, ta, HIPBLAS_OP_N, c.m, c.n, c.k, (const float*)&alpha, (const float*)dA.p, fp_lda(c), (const float*)dB.p, fp_ldb(c), (const float*)&beta, (float*)(dC.p + GUARD_ELEMS), fp_ldc(c));
        else st = hipblasDgemm(x.h, ta, HIPBLAS_OP_N, c.m, c.n, c.k, (const double*)&alpha, (const double*)dA.p, fp_lda(c), (const double*)dB.p, fp_ldb(c), (const double*)&beta, (double*)(dC.p + GUARD_ELEMS), fp_ldc(c));
        int last_err = 0; int ss = sync_status(&last_err);
        roctxRangePop();
        r["api_status"] = Json((int)st); r["sync_status"] = Json(ss); r["last_error_after"] = Json(last_err); r["roctx_label"] = Json(label);
        std::vector<T> cout, aout, bout; bool rd = dC.down(cout) && dA.down(aout) && dB.down(bout);
        std::vector<double> got; bool guards = true;
        if (rd) {
            std::vector<char> logical(cfull, 0);
            for (int j = 0; j < c.n; ++j) for (int i = 0; i < c.m; ++i) { size_t p = GUARD_ELEMS + i + (size_t)j * fp_ldc(c); logical[p] = 1; got.push_back((double)cout[p]); }
            for (size_t t = 0; t < cfull; ++t) if (!logical[t] && std::memcmp(&cout[t], &guard, sizeof(T)) != 0) { guards = false; break; }
        }
        bool inputs_ok = rd && std::memcmp(aout.data(), hA.data(), hA.size() * sizeof(T)) == 0 && std::memcmp(bout.data(), hB.data(), hB.size() * sizeof(T)) == 0;
        FpVerdict v = rd ? classify_fp(c, (int)st, ss, got, R, fp32, guards, inputs_ok) : [] { FpVerdict f; f.outcome = "INVALID-TEST"; return f; }();
        if (c.cls == Cls::PROBE && v.outcome == "PROBE-UNSUPPORTED") probe_unsupported = true;
        r["outcome"] = Json(v.outcome); r["violations"] = Json(v.violations); r["first_violation"] = Json(v.first);
        r["max_err_over_u_absab"] = Json(fmt_g(v.max_ratio)); r["guard_ok"] = Json(v.guard_ok); r["inputs_ok"] = Json(v.inputs_ok);
        r["output_sha256"] = Json(sha_vec(got.data(), got.size() * sizeof(double)));
        emit(x, r);
    }
}

static void sleep_ms(int ms) { std::this_thread::sleep_for(std::chrono::milliseconds(ms)); }

int main(int argc, char** argv) {
    Args a;
    for (int i = 1; i < argc; ++i) {
        std::string s = argv[i]; auto need = [&](void) -> std::string { if (i + 1 >= argc) { std::exit(usage(("missing value for " + s).c_str())); } return argv[++i]; };
        if (s == "--expect-pci") a.pci = norm_pci(need()); else if (s == "--expect-power-cap-uw") a.cap = std::atoll(need().c_str());
        else if (s == "--backend-setting") a.backend = need(); else if (s == "--out") a.out = need();
#ifdef ATLAS_TEST_BUILD
        else if (s == "--sysfs-root") a.sysfs = need();   // CPU-test build only: synthetic sysfs trees
#endif
        else if (s == "--busy-max") a.busy_max = std::atoi(need().c_str()); else if (s == "--vram-max-bytes") a.vram_max = std::atoll(need().c_str());
        else if (s == "--allow-unverified-exclusivity") a.allow_unverified = true; else if (s == "--seed") a.seed = std::strtoull(need().c_str(), nullptr, 0);
        else if (s == "--print-suite") a.print_suite = true; else return usage(("unknown argument " + s).c_str());
    }
    if (a.print_suite) { std::puts(json_canonical(suite_json(a.seed)).c_str()); return 0; }  // no HIP or library call on this path
    if (a.out.empty() || (a.backend != "unset" && a.backend != "0" && a.backend != "1")) return usage("--out and --backend-setting {unset|0|1} are required");
    Recorder rec; if (!rec.open(a.out)) return usage("cannot create output file (it must not already exist)");

    // ---- identity, phase 1: environment and sysfs only (no HIP call yet)
    IdentityExpect e; e.pci = a.pci; e.power_cap_uw = a.cap; e.busy_max = a.busy_max; e.vram_max = a.vram_max; e.allow_unverified_exclusivity = a.allow_unverified;
    IdentityObs o;
    const char* rv = std::getenv("ROCR_VISIBLE_DEVICES"); o.rocr_visible = rv ? rv : "";
    const char* be = std::getenv("ROCBLAS_USE_HIPBLASLT"); o.backend_env = backend_env_value(be); o.backend_arg = a.backend;
    sysfs_observe(a.sysfs, e, o, (long long)getpid(), 10, 100, sleep_ms);
    std::vector<std::string> reasons = identity_pre_hip(o, e);
    // ---- identity, phase 2: HIP queries (initialises the runtime; allocates nothing)
    if (reasons.empty()) {
        o.hip_called = true;
        int cnt = -1; if (hipGetDeviceCount(&cnt) != hipSuccess) cnt = -1; o.hip_count = cnt;
        char bus[64] = {0}; if (hipDeviceGetPCIBusId(bus, sizeof bus, 0) == hipSuccess) o.hip_pci = bus;
        int dev = -1; o.by_pci_status = (int)hipDeviceGetByPCIBusId(&dev, e.pci.c_str()); o.by_pci_dev = dev;
        hipDeviceProp_t prop; std::memset(&prop, 0, sizeof prop); if (hipGetDeviceProperties(&prop, 0) == hipSuccess) o.arch = prop.gcnArchName;
        hipUUID u; if (hipDeviceGetUuid(&u, 0) == hipSuccess) { char hx[40]; for (int i = 0; i < 16; ++i) std::snprintf(hx + 2*i, 3, "%02x", (unsigned char)u.bytes[i]); o.uuid = std::string(hx, 32); }
        reasons = identity_post_hip(o, e);
    }
    Json id = Json::obj(); id["kind"] = Json("identity"); id["ok"] = Json(reasons.empty()); Json ra = Json::arr(); for (auto& s : reasons) ra.push(Json(s)); id["reasons"] = ra;
    id["expected_pci"] = Json(e.pci); id["hip_pci"] = Json(o.hip_pci); id["uuid"] = Json(o.uuid); id["gcn_arch"] = Json(o.arch);
    id["power_cap_uw"] = Json(o.power_cap_uw); id["expected_power_cap_uw"] = Json(e.power_cap_uw); id["backend_setting"] = Json(a.backend); id["rocblas_use_hipblaslt_env"] = Json(be ? be : "(unset)");
    id["rocr_visible_devices"] = Json(o.rocr_visible); id["hip_device_count"] = Json(o.hip_count); id["by_pci_status"] = Json(o.by_pci_status); id["by_pci_device"] = Json(o.by_pci_dev);
    id["busy_max_seen"] = Json(o.busy_max_seen); id["vram_used"] = Json(o.vram_used); id["other_procs_on_gpu"] = Json(o.other_procs_on_gpu); id["hip_initialised"] = Json(o.hip_called);
    id["vendor"] = Json(o.vendor); id["device"] = Json(o.device); id["binary_sha256"] = Json(sha256_file("/proc/self/exe"));
    id["suite_sha256"] = Json(sha256_hex(json_canonical(suite_json(a.seed)))); id["harness_version"] = Json(kVersion); id["seed"] = Json((unsigned long long)a.seed);
    id["loaded_libraries"] = loaded_library_hashes();
    id["sysfs_root"] = Json(a.sysfs); id["busy_max"] = Json(a.busy_max); id["vram_max_bytes"] = Json(a.vram_max);
    id["allow_unverified_exclusivity"] = Json(a.allow_unverified); id["kfd_ordinal"] = Json(o.kfd_ordinal); id["kfd_uuid"] = Json(o.kfd_uuid);
#ifdef ATLAS_TEST_BUILD
    id["build_variant"] = Json("cpu-test (stub libraries; --sysfs-root enabled)");
#else
    id["build_variant"] = Json("deploy");
#endif
    int rtv = 0; if (o.hip_called && hipRuntimeGetVersion(&rtv) == hipSuccess) id["hip_runtime_version"] = Json(rtv);
    rec.write(id);
    if (!reasons.empty()) {
        for (auto& s : reasons) std::fprintf(stderr, "atlas_q1: identity rejected: %s\n", s.c_str());
        Json sm = Json::obj(); sm["kind"] = Json("summary"); sm["paths"] = Json::obj(); sm["identity_ok"] = Json(false); rec.write(sm); rec.close(); return 2;
    }
    roctxMarkA("atlas:identity-ok");
    if (hipSetDevice(0) != hipSuccess) { std::fprintf(stderr, "atlas_q1: hipSetDevice failed\n"); return 3; }
    Ctx x{&rec, a.backend, nullptr, a.seed, {}};
    if (hipblasCreate(&x.h) != HIPBLAS_STATUS_SUCCESS) { std::fprintf(stderr, "atlas_q1: hipblasCreate failed\n"); Json sm = Json::obj(); sm["kind"] = Json("summary"); sm["paths"] = Json::obj(); sm["identity_ok"] = Json(true); sm["error"] = Json("hipblasCreate failed"); rec.write(sm); return 3; }
    run_int_path(x, false); run_int_path(x, true); run_fp_path<double>(x); run_fp_path<float>(x);
    hipblasDestroy(x.h);
    Json sm = Json::obj(); sm["kind"] = Json("summary"); sm["identity_ok"] = Json(true); Json ps = Json::obj();
    for (auto& kv : x.tallies) {
        bool isint = kv.first.find("i8i32") != std::string::npos;
        Json p = Json::obj(); p["qualified"] = Json(qualified(kv.second, isint ? int_required_core() : fp_required_core(), true));
        p["pass"] = Json(kv.second.pass); p["fail"] = Json(kv.second.fail); p["unsupported_api"] = Json(kv.second.unsupported_api);
        p["unsupported_doc"] = Json(kv.second.unsupported_doc); p["invalid"] = Json(kv.second.invalid); ps[kv.first] = p;
    }
    IdentityObs post; post.rocr_visible = o.rocr_visible; sysfs_observe(a.sysfs, e, post, (long long)getpid(), 1, 0, nullptr);
    Json pr = Json::obj(); pr["other_procs_on_gpu"] = Json(post.other_procs_on_gpu); pr["power_cap_uw"] = Json(post.power_cap_uw);
    pr["vram_used"] = Json(post.vram_used); pr["busy"] = Json(post.busy_max_seen);
    pr["exclusive_ok"] = Json(post.other_procs_on_gpu == 0 || (a.allow_unverified && post.other_procs_on_gpu < 0)); pr["cap_unchanged"] = Json(post.power_cap_uw == e.power_cap_uw);
    sm["post_run"] = pr;
    if (!(post.other_procs_on_gpu == 0 || (a.allow_unverified && post.other_procs_on_gpu < 0)) || post.power_cap_uw != e.power_cap_uw)
        std::fprintf(stderr, "atlas_q1: POST-RUN CHECK FAILED (exclusivity or power cap changed during the run): the session is invalid\n");
    sm["paths"] = ps; rec.write(sm); rec.close();
    return 0;
}
