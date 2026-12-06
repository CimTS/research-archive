// Project Atlas X1 — Track B counterexample validation (owner authorization OWNER-TRACKB-WITNESS-AUTHORIZATION.md).
// Exactly the frozen 26 calls of trackB-witness/WITNESS-FREEZE.json: W1(D) witnesses (N, D, mode) and one positive-control input in
// both modes, all at m = n = k = 256, op N/N, alpha = 1, beta = 0 (C pre-zeroed), memory saving OFF, workA = workB = nullptr,
// all skip flags false. After each call: C (column-major binary64), and the stored shift vectors read back from the workspace
// (read-only; layout per pinned src/oz2/core/oz2_core.hpp:84-96 with INT8 backend, no skip: sftA = W + k_pad*m_pad*N bytes,
// B_lo = sftA + 2*m_pad bytes, sftB = B_lo + k_pad*n*N bytes, W = 256-byte aligned work).
#include "xcore.hpp"
#include "gemmul8.hpp"
static const char* kVersion = "atlas_bw 1.0.0";
static const int S = 256;

struct Call { std::string id; std::string kind; int N; int D; bool fast; };
static std::vector<Call> frozen_calls() {
    std::vector<Call> v;
    auto add = [&](int N, int D) { for (bool f : {true, false}) v.push_back({"W1-N" + std::to_string(N) + "-D" + std::to_string(D) + (f ? "-fast" : "-accu"), "W1", N, D, f}); };
    for (int D : {21, 22, 23, 29, 30}) add(20, D);
    for (int D : {6, 7, 8, 14, 15}) add(16, D);
    for (int D : {0, 52}) add(12, D);
    for (bool f : {true, false}) v.push_back({std::string("PC-N20-") + (f ? "fast" : "accu"), "PC", 20, -1, f});
    return v;
}
// column-major: A[i + l*S], B[l + j*S]
static void make_inputs(const Call& c, std::vector<double>& A, std::vector<double>& B) {
    A.assign((size_t)S * S, 0.0); B.assign((size_t)S * S, 0.0);
    if (c.kind == "W1") {
        double astar = std::ldexp(9007199254740991.0, -c.D - 52);                  // (2^53 - 1) 2^(-D-52)
        for (int i = 0; i < S; ++i) for (int l = 0; l < S; ++l) A[i + (size_t)l * S] = l < S - 1 ? 1.0 : astar;
        for (int l = 0; l < S; ++l) for (int j = 0; j < S; ++j) B[l + (size_t)j * S] = j == 0 ? (l == S - 1 ? 1.0 : 0.0) : 1.0;
    } else {   // positive control: sign * (2^52 + f) * 2^(e - 52), e in [-10, 10] (row/column spread <= 20), f a full 52-bit fraction
        auto val = [](uint64_t sf1, uint64_t sf2, uint64_t se, uint64_t ss, int r, int q) {
            int64_t f = x_uni(1, sf1, r, q, 0, (1 << 26) - 1) * (int64_t)(1 << 26) + x_uni(1, sf2, r, q, 0, (1 << 26) - 1);
            int e = (int)x_uni(1, se, r, q, -10, 10); double s = x_uni(1, ss, r, q, 0, 1) == 1 ? -1.0 : 1.0;
            return s * std::ldexp((double)((1ll << 52) + f), e - 52); };
        for (int i = 0; i < S; ++i) for (int l = 0; l < S; ++l) A[i + (size_t)l * S] = val(4000, 4003, 4001, 4002, i, l);
        for (int l = 0; l < S; ++l) for (int j = 0; j < S; ++j) B[l + (size_t)j * S] = val(4010, 4013, 4011, 4012, l, j);
    }
}

int main(int argc, char** argv) {
    std::string outdir; IdArgs ida; bool list = false;
    for (int i = 1; i < argc; ++i) {
        std::string s = argv[i]; auto v = [&]() -> std::string { if (i + 1 >= argc) die("missing value for " + s, 4); return argv[++i]; };
        if (s == "--out-dir") outdir = v(); else if (s == "--expect-pci") ida.pci = v(); else if (s == "--backend-setting") ida.backend = v();
        else if (s == "--list") list = true; else if (s == "--mode") { if (v() != "witness") die("--mode witness only", 4); }
        else die("unknown argument " + s, 4);
    }
    auto calls = frozen_calls();
    if (list) {   // no HIP call on this path: the input hashes the device run will use
        for (auto& c : calls) { std::vector<double> A, B; make_inputs(c, A, B);
            std::printf("%s %s %s\n", c.id.c_str(), sha256_hex(A.data(), A.size() * 8).c_str(), sha256_hex(B.data(), B.size() * 8).c_str()); }
        return 0;
    }
    if (mkdir(outdir.c_str(), 0755) != 0) die("cannot create --out-dir (must not exist)", 4);
    Recorder rec; if (!rec.open(outdir + "/q1style.jsonl")) die("cannot create record", 4);
    run_identity(ida, rec, kVersion);
    Heartbeat hb{outdir + "/heartbeat"}; hb.beat();
    HIPCHK(hipSetDevice(0));
    hipblasHandle_t h; BLASCHK(hipblasCreate(&h));
    gemmul8::set_memory_saving(h, false);
    bool ms0 = gemmul8::get_memory_saving(h); if (ms0) die("memory saving is on after set_memory_saving(false)", 8);
    double *dA, *dB, *dC; HIPCHK(hipMalloc(&dA, (size_t)S * S * 8)); HIPCHK(hipMalloc(&dB, (size_t)S * S * 8)); HIPCHK(hipMalloc(&dC, (size_t)S * S * 8));
    const double one = 1.0, zero = 0.0;
    Json cfg = Json::obj(); cfg["kind"] = Json("config"); cfg["version"] = Json(kVersion); cfg["gemmul8_version"] = Json(std::string(GEMMUL8_VERSION_STRING));
    cfg["memory_saving"] = Json(ms0); cfg["calls"] = Json((int)calls.size()); rec.write(cfg);
    for (auto& c : calls) {
        std::vector<double> A, B; make_inputs(c, A, B);
        HIPCHK(hipMemcpy(dA, A.data(), A.size() * 8, hipMemcpyHostToDevice)); HIPCHK(hipMemcpy(dB, B.data(), B.size() * 8, hipMemcpyHostToDevice));
        HIPCHK(hipMemset(dC, 0, (size_t)S * S * 8));
        std::vector<double> ws = gemmul8::gemm<double>(h, HIPBLAS_OP_N, HIPBLAS_OP_N, S, S, S, &one, dA, S, dB, S, &zero, dC, S, c.N, c.fast, nullptr);
        size_t wbytes = (size_t)ws[0]; void* work = nullptr; HIPCHK(hipMalloc(&work, wbytes + 512)); HIPCHK(hipMemset(work, 0, wbytes + 512));
        std::vector<double> t = gemmul8::gemm<double>(h, HIPBLAS_OP_N, HIPBLAS_OP_N, S, S, S, &one, dA, S, dB, S, &zero, dC, S, c.N, c.fast, work);
        HIPCHK(hipDeviceSynchronize());
        std::vector<double> C((size_t)S * S); HIPCHK(hipMemcpy(C.data(), dC, C.size() * 8, hipMemcpyDeviceToHost));
        uintptr_t W = ((uintptr_t)work + 255) & ~(uintptr_t)255; size_t pad = 256;
        uintptr_t pA = W + pad * pad * c.N, pBlo = pA + 2 * pad, pB = pBlo + pad * S * c.N;
        if (pB + 2 * pad > (uintptr_t)work + wbytes + 512) die("shift readback outside the workspace");
        std::vector<int16_t> sA(pad), sB(pad);
        HIPCHK(hipMemcpy(sA.data(), (void*)pA, pad * 2, hipMemcpyDeviceToHost)); HIPCHK(hipMemcpy(sB.data(), (void*)pB, pad * 2, hipMemcpyDeviceToHost));
        std::string d = outdir + "/" + c.id; if (mkdir(d.c_str(), 0755) != 0) die("mkdir " + d);
        if (!write_file(d + "/C.f64", C.data(), C.size() * 8) || !write_file(d + "/sftA.i16", sA.data(), pad * 2) || !write_file(d + "/sftB.i16", sB.data(), pad * 2)) die("write");
        Json r = Json::obj(); r["kind"] = Json("witness-call"); r["id"] = Json(c.id); r["class"] = Json(c.kind); r["N"] = Json(c.N); r["D"] = Json(c.D);
        r["mode"] = Json(c.fast ? "fast" : "accurate"); r["workspace_bytes"] = Json((long long)wbytes);
        r["A_sha256"] = Json(sha256_hex(A.data(), A.size() * 8)); r["B_sha256"] = Json(sha256_hex(B.data(), B.size() * 8)); r["C_sha256"] = Json(sha256_hex(C.data(), C.size() * 8));
        Json tt = Json::arr(); for (double x : t) tt.push(Json(fmtd(x))); r["phase_times_s"] = tt;
        r["memory_saving_after"] = Json(gemmul8::get_memory_saving(h)); rec.write(r);
        HIPCHK(hipFree(work)); hb.beat();
    }
    gemmul8::clear_config(h); BLASCHK(hipblasDestroy(h));
    Json ex = Json::obj(); bool exok = exclusive_now(ida, &ex);
    Json sm = Json::obj(); sm["kind"] = Json("summary"); sm["post_run_exclusive_and_cap_ok"] = Json(exok); sm["post_run"] = ex; rec.write(sm); rec.close();
    return exok ? 0 : 7;
}
