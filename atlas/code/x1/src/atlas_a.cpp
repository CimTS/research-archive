// Project Atlas X1 — Track A: exact wide-integer GEMM (SPEC.md §4, §5). C = A*B exactly for int16 (w=16) or int32 (w=32) inputs.
//  A0: FP64 GEMM on integer data (qualified hipblasDgemm NN); w=32 splits into int16 halves, one stacked FP64 GEMM [Ahi;Alo]*[Bhi Blo].
//  A1: positional signed-INT8 limbs with the offset correction (A2A option (b)); one stacked i8 GEMM (qualified hipblasGemmEx TN).
//  A2: modular, c centred residue channels (qualified hipblasGemmStridedBatchedEx TN) + exact CRT decode.
// Every INT8 GEMM has K = n <= 8192 with |operand| <= 128: |partial sum| <= 2^27 (no-wrap limits). FP64 partial sums <= 2^45 (exact).
#include "xcore.hpp"
static const char* kVersion = "atlas_a 1.0.1";
typedef __int128 i128;

__global__ void k_i_to_d(const int32_t* in, double* out, size_t cnt) { size_t e = blockIdx.x * (size_t)blockDim.x + threadIdx.x; if (e < cnt) out[e] = (double)in[e]; }
__global__ void k_d_to_i64(const double* in, int64_t* out, size_t cnt) { size_t e = blockIdx.x * (size_t)blockDim.x + threadIdx.x; if (e < cnt) out[e] = (int64_t)in[e]; }
// w=32 split: hi = floor(x / 2^16), lo = x - 2^16 hi in [0, 2^16).  Ast = [Ahi; Alo] (2n x n, row-major); Bst = [Bhi Blo] (n x 2n, row-major)
__global__ void k_split_A(const int32_t* A, double* Ast, int n) { size_t e = blockIdx.x * (size_t)blockDim.x + threadIdx.x; size_t n2 = (size_t)n * n; if (e >= n2) return;
    int32_t x = A[e]; int32_t hi = x >> 16; int32_t lo = x - (hi << 16); Ast[e] = hi; Ast[n2 + e] = lo; }
__global__ void k_split_B(const int32_t* B, double* Bst, int n) { size_t e = blockIdx.x * (size_t)blockDim.x + threadIdx.x; size_t n2 = (size_t)n * n; if (e >= n2) return;
    size_t l = e / n, j = e % n; int32_t x = B[e]; int32_t hi = x >> 16; int32_t lo = x - (hi << 16); Bst[l * 2 * n + j] = hi; Bst[l * 2 * n + n + j] = lo; }
__global__ void k_recombine32(const double* Cst, i128* out, int n) {        // C = hh*2^32 + (hl + lh)*2^16 + ll, Cst row-major 2n x 2n
    size_t e = blockIdx.x * (size_t)blockDim.x + threadIdx.x; size_t n2 = (size_t)n * n; if (e >= n2) return; size_t i = e / n, j = e % n, w2 = 2 * (size_t)n;
    i128 hh = (int64_t)Cst[i * w2 + j], hl = (int64_t)Cst[i * w2 + n + j], lh = (int64_t)Cst[(n + i) * w2 + j], ll = (int64_t)Cst[(n + i) * w2 + n + j];
    out[e] = hh * ((i128)1 << 32) + (hl + lh) * ((i128)1 << 16) + ll; }
// A1 limbs: T limbs; s_t = ((x >> 8t) & 255) - 128 for t < T-1, s_{T-1} = x >> 8(T-1) (signed); x = sum 256^t s_t + K, K = 128 * sum_{t<T-1} 256^t
__device__ inline int8_t limb(int32_t x, int t, int T) { return t == T - 1 ? (int8_t)(x >> (8 * t)) : (int8_t)(((x >> (8 * t)) & 255) - 128); }
__global__ void k_limbs_A(const int32_t* A, int8_t* Ast, int n, int T) {    // Ast row-major (T n x n): block t = S_t(A)
    size_t e = blockIdx.x * (size_t)blockDim.x + threadIdx.x; size_t n2 = (size_t)n * n; if (e >= n2) return;
    for (int t = 0; t < T; ++t) Ast[t * n2 + e] = limb(A[e], t, T); }
__global__ void k_limbs_Bt(const int32_t* B, int8_t* Bt, int n, int T) {    // Bt = B_st as column-major (n x T n): Bt[(u n + j) n + l] = S_u(B[l][j])
    size_t e = blockIdx.x * (size_t)blockDim.x + threadIdx.x; size_t n2 = (size_t)n * n; if (e >= n2) return; size_t l = e / n, j = e % n;
    for (int u = 0; u < T; ++u) Bt[((size_t)u * n + j) * n + l] = limb(B[e], u, T); }
__global__ void k_rowsum(const int32_t* A, int64_t* rs, int n) { size_t i = blockIdx.x * (size_t)blockDim.x + threadIdx.x; if (i >= (size_t)n) return; int64_t s = 0; for (int l = 0; l < n; ++l) s += A[i * n + l]; rs[i] = s; }
__global__ void k_colsum(const int32_t* B, int64_t* cs, int n) { size_t j = blockIdx.x * (size_t)blockDim.x + threadIdx.x; if (j >= (size_t)n) return; int64_t s = 0; for (int l = 0; l < n; ++l) s += B[(size_t)l * n + j]; cs[j] = s; }
// C = sum_{t,u} 256^{t+u} G_tu + K (rs_A - nK) + K (cs_B - nK) + K^2 n,  G from the stacked product (row-major T n x T n)
__global__ void k_combine_limbs(const int32_t* G, const int64_t* rsA, const int64_t* csB, i128* out128, int64_t* out64, int n, int T, long long K) {
    size_t e = blockIdx.x * (size_t)blockDim.x + threadIdx.x; size_t n2 = (size_t)n * n; if (e >= n2) return; size_t i = e / n, j = e % n, W = (size_t)T * n;
    i128 s = 0;
    for (int t = 0; t < T; ++t) for (int u = 0; u < T; ++u) s += (i128)G[((size_t)t * n + i) * W + (size_t)u * n + j] * ((i128)1 << (8 * (t + u)));
    s += (i128)K * (rsA[i] - (int64_t)n * K) + (i128)K * (csB[j] - (int64_t)n * K) + (i128)K * K * n;
    if (out128) out128[e] = s; else out64[e] = (int64_t)s; }
// A2 residues: A_res row-major per channel; Bt_res column-major per channel (Bt[ch][j n + l] = res(B[l][j]))
__global__ void k_res_A(const int32_t* A, int8_t* Ar, size_t n2, Basis B) { size_t e = blockIdx.x * (size_t)blockDim.x + threadIdx.x; if (e >= n2) return;
    for (int i = 0; i < B.c; ++i) Ar[(size_t)i * n2 + e] = res_of_i64(A[e], B.m[i]); }
__global__ void k_res_Bt(const int32_t* Bm, int8_t* Br, int n, Basis B) { size_t e = blockIdx.x * (size_t)blockDim.x + threadIdx.x; size_t n2 = (size_t)n * n; if (e >= n2) return;
    size_t l = e / n, j = e % n; for (int i = 0; i < B.c; ++i) Br[(size_t)i * n2 + j * n + l] = res_of_i64(Bm[e], B.m[i]); }
__global__ void k_crt(const int32_t* C, i128* out128, int64_t* out64, size_t n2, Basis B) {
    size_t e = blockIdx.x * (size_t)blockDim.x + threadIdx.x; if (e >= n2) return;
    int r[20]; for (int i = 0; i < B.c; ++i) r[i] = res_of_i64(C[(size_t)i * n2 + e], B.m[i]);
    U192 v = decode_garner(r, B);                                             // value fits in 128 (w=32) / 64 (w=16) bits by the choice of c
    if (out128) out128[e] = (i128)(((unsigned __int128)v.l[1] << 64) | v.l[0]); else out64[e] = (int64_t)v.l[0]; }
static inline dim3 G1(size_t n) { return dim3((unsigned)((n + 255) / 256)); }

struct TrackA {
    int w, n; size_t n2; hipblasHandle_t h; int32_t *A, *Bm; size_t bytes = 0; Basis Bs;
    double *dA = nullptr, *dB = nullptr, *dC = nullptr;   // A0
    int8_t *L_A = nullptr, *L_B = nullptr; int32_t* L_G = nullptr; int64_t *rs = nullptr, *cs = nullptr;   // A1
    int8_t *R_A = nullptr, *R_B = nullptr; int32_t* R_C = nullptr;   // A2
    i128* out128 = nullptr; int64_t* out64 = nullptr;
    template <class T> T* dalloc(size_t cnt) { T* p = nullptr; HIPCHK(hipMalloc(&p, cnt * sizeof(T))); bytes += cnt * sizeof(T); return p; }
    int T() const { return w / 8; }
    void init(int w_, int n_, int c) {
        w = w_; n = n_; n2 = (size_t)n * n; Bs = make_basis(c);
        std::vector<int32_t> ha(n2), hb(n2); long long lo = -(1ll << (w - 1)), hi = (1ll << (w - 1)) - 1;
        for (int i = 0; i < n; ++i) for (int l = 0; l < n; ++l) ha[(size_t)i * n + l] = (int32_t)x_uni(1, 11, i, l, lo, hi);
        for (int l = 0; l < n; ++l) for (int j = 0; j < n; ++j) hb[(size_t)l * n + j] = (int32_t)x_uni(1, 12, l, j, lo, hi);
        A = dalloc<int32_t>(n2); Bm = dalloc<int32_t>(n2); HIPCHK(hipMemcpy(A, ha.data(), n2 * 4, hipMemcpyHostToDevice)); HIPCHK(hipMemcpy(Bm, hb.data(), n2 * 4, hipMemcpyHostToDevice));
        size_t f = w == 32 ? 2 : 1;
        dA = dalloc<double>(f * n2); dB = dalloc<double>(f * n2); dC = dalloc<double>(f * f * n2);
        L_A = dalloc<int8_t>(T() * n2); L_B = dalloc<int8_t>(T() * n2); L_G = dalloc<int32_t>((size_t)T() * T() * n2); rs = dalloc<int64_t>(n); cs = dalloc<int64_t>(n);
        R_A = dalloc<int8_t>(c * n2); R_B = dalloc<int8_t>(c * n2); R_C = dalloc<int32_t>(c * n2);
        if (w == 32) out128 = dalloc<i128>(n2); else out64 = dalloc<int64_t>(n2);
    }
    void a0() {
        const double one = 1, zero = 0;
        if (w == 16) {   // C^T = B^T A^T column-major  ==  C row-major
            k_i_to_d<<<G1(n2), 256>>>(A, dA, n2); k_i_to_d<<<G1(n2), 256>>>(Bm, dB, n2);
            BLASCHK(hipblasDgemm(h, HIPBLAS_OP_N, HIPBLAS_OP_N, n, n, n, &one, dB, n, dA, n, &zero, dC, n));
            k_d_to_i64<<<G1(n2), 256>>>(dC, out64, n2);
        } else {         // Cst (2n x 2n row-major) = Ast Bst :  column-major  Cst^T = Bst^T Ast^T, Bst^T has ld 2n, Ast^T has ld n
            k_split_A<<<G1(n2), 256>>>(A, dA, n); k_split_B<<<G1(n2), 256>>>(Bm, dB, n);
            BLASCHK(hipblasDgemm(h, HIPBLAS_OP_N, HIPBLAS_OP_N, 2 * n, 2 * n, n, &one, dB, 2 * n, dA, n, &zero, dC, 2 * n));
            k_recombine32<<<G1(n2), 256>>>(dC, out128, n);
        }
        HIPCHK(hipDeviceSynchronize());
    }
    void a1() {
        int t = T(); long long K = 0; for (int q = 0; q < t - 1; ++q) K += 128ll << (8 * q);
        k_limbs_A<<<G1(n2), 256>>>(A, L_A, n, t); k_limbs_Bt<<<G1(n2), 256>>>(Bm, L_B, n, t);
        k_rowsum<<<G1(n), 256>>>(A, rs, n); k_colsum<<<G1(n), 256>>>(Bm, cs, n);
        const int32_t one = 1, zero = 0;   // C (T n x T n) column-major = Bst^T Ast^T  -> row-major Ast Bst
        BLASCHK(hipblasGemmEx(h, HIPBLAS_OP_T, HIPBLAS_OP_N, t * n, t * n, n, &one, L_B, HIP_R_8I, n, L_A, HIP_R_8I, n, &zero, L_G, HIP_R_32I, t * n,
                              HIPBLAS_COMPUTE_32I, HIPBLAS_GEMM_DEFAULT));
        k_combine_limbs<<<G1(n2), 256>>>(L_G, rs, cs, out128, out64, n, t, K);
        HIPCHK(hipDeviceSynchronize());
    }
    void a2() {
        k_res_A<<<G1(n2), 256>>>(A, R_A, n2, Bs); k_res_Bt<<<G1(n2), 256>>>(Bm, R_B, n, Bs);
        const int32_t one = 1, zero = 0; long long s = (long long)n2;
        BLASCHK(hipblasGemmStridedBatchedEx(h, HIPBLAS_OP_T, HIPBLAS_OP_N, n, n, n, &one, R_B, HIP_R_8I, n, s, R_A, HIP_R_8I, n, s, &zero, R_C, HIP_R_32I, n, s,
                                            Bs.c, HIPBLAS_COMPUTE_32I, HIPBLAS_GEMM_DEFAULT));
        k_crt<<<G1(n2), 256>>>(R_C, out128, out64, n2, Bs);
        HIPCHK(hipDeviceSynchronize());
    }
    void run(const std::string& cand) { if (cand == "A0") a0(); else if (cand == "A1") a1(); else a2(); }
    std::vector<char> fetch() { size_t b = n2 * (w == 32 ? 16 : 8); std::vector<char> v(b); HIPCHK(hipMemcpy(v.data(), w == 32 ? (void*)out128 : (void*)out64, b, hipMemcpyDeviceToHost)); return v; }
};

int main(int argc, char** argv) {
    std::string mode, outdir; int w = 0, n = 0; bool energy = false; IdArgs ida;
    for (int i = 1; i < argc; ++i) {
        std::string s = argv[i]; auto v = [&]() -> std::string { if (i + 1 >= argc) die("missing value for " + s, 4); return argv[++i]; };
        if (s == "--mode") mode = v(); else if (s == "--out-dir") outdir = v(); else if (s == "--w") w = std::atoi(v().c_str()); else if (s == "--n") n = std::atoi(v().c_str());
        else if (s == "--energy") energy = true; else if (s == "--expect-pci") ida.pci = v(); else if (s == "--backend-setting") ida.backend = v();
        else die("unknown argument " + s, 4);
    }
    if ((w != 16 && w != 32) || n <= 0 || n > 8192) die("--w 16|32 and --n <= 8192 required (A-P sizes)", 4);
    if (mode != "verify" && mode != "pilot") die("--mode verify|pilot", 4);
    int c = w == 16 ? 6 : 10;   // SPEC §4: minimum c with n 2^(2w-2) <= P_c/2 - 1 at n <= 8192
    if (mkdir(outdir.c_str(), 0755) != 0) die("cannot create --out-dir (must not exist)", 4);
    Recorder rec; if (!rec.open(outdir + "/q1style.jsonl")) die("cannot create record", 4);
    run_identity(ida, rec, kVersion);
    Heartbeat hb{outdir + "/heartbeat"}; Monitor mon; mon.start(ida.pci, ida.cap);
    HIPCHK(hipSetDevice(0));
    size_t n2 = (size_t)n * n, f = w == 32 ? 2 : 1, T = w / 8;
    size_t plan = n2 * 8 + 8 * (f * n2 * 2 + f * f * n2) + T * n2 * 2 + T * T * n2 * 4 + c * n2 * 6 + n2 * (w == 32 ? 16 : 8);
    size_t fr = 0, tot = 0; HIPCHK(hipMemGetInfo(&fr, &tot));
    Json cfg = Json::obj(); cfg["kind"] = Json("config"); cfg["w"] = Json(w); cfg["n"] = Json(n); cfg["c_A2"] = Json(c); cfg["limbs_A1"] = Json((int)T);
    cfg["planned_device_bytes"] = Json((long long)plan); cfg["free_before"] = Json((long long)fr); cfg["version"] = Json(kVersion); cfg["build"] = Json("normal"); rec.write(cfg);
    if (plan > 27366994739ull || fr < plan + (1ull << 30)) die("memory plan exceeds the 80 % budget or free memory", 5);
    TrackA ta; BLASCHK(hipblasCreate(&ta.h)); ta.init(w, n, c);
    for (std::string cand : {"A0", "A1", "A2"}) {
        std::string rd = outdir + "/verify-" + cand; if (mkdir(rd.c_str(), 0755) != 0) die("mkdir");
        ta.run(cand); auto out = ta.fetch();
        if (!write_file(rd + (w == 32 ? "/C.i128" : "/C.i64"), out.data(), out.size())) die("write output");
        Json p = Json::obj(); p["track"] = Json("A"); p["w"] = Json(w); p["n"] = Json(n); p["candidate"] = Json(cand); p["seed"] = Json(1); if (cand == "A2") p["c"] = Json(c);
        std::string ps = json_canonical(p) + "\n"; write_file(rd + "/params.json", ps.data(), ps.size());
        Json vr = Json::obj(); vr["kind"] = Json("verified-execution"); vr["candidate"] = Json(cand); vr["output_sha256"] = Json(sha256_hex(out.data(), out.size())); rec.write(vr); hb.beat();
    }
    if (mode == "pilot") {
        Json ex = Json::obj(); if (!exclusive_now(ida, &ex)) die("exclusivity lost before timing: " + json_canonical(ex), 7);
        auto unit = [&](const char* cand) { double t0 = mono_s(); ta.run(cand); return mono_s() - t0; };
        for (std::string cand : {"A1", "A2"}) {
            PairResult pr = paired_blocks(cand, "A0", "end-to-end", n, [&] { return unit("A0"); }, [&] { return unit(cand.c_str()); }, [&] { hb.beat(); }, &mon);
            auto out = ta.fetch();
            Json r = Json::obj(); r["kind"] = Json("timing"); r["candidate"] = Json(cand); r["TIMING"] = pr.timing; r["status_online"] = Json(pr.status);
            r["ratio_median"] = Json(fmtd(pr.median)); r["ci"] = Json(fmtd(pr.lo) + ".." + fmtd(pr.hi)); r["A0_unit_s_median"] = Json(fmtd(median_of(pr.a_unit_s)));
            r[cand + "_unit_s_median"] = Json(fmtd(median_of(pr.b_unit_s))); r["units_each"] = Json((long long)pr.a_unit_s.size());
            r["output_after_timing_sha256"] = Json(sha256_hex(out.data(), out.size())); rec.write(r);
            if (energy) { Json e = energy_block("A0", [&] { ta.run("A0"); }, cand, [&] { ta.run(cand); }, [&] { hb.beat(); }, mon);
                Json er = Json::obj(); er["kind"] = Json("energy"); er["candidate"] = Json(cand); er["result"] = e; rec.write(er); }
            if (!exclusive_now(ida, &ex)) die("exclusivity lost during timing: " + json_canonical(ex), 7);
        }
    }
    size_t fr2 = 0; HIPCHK(hipMemGetInfo(&fr2, &tot)); Json ex = Json::obj(); bool exok = exclusive_now(ida, &ex); mon.halt();
    Json sm = Json::obj(); sm["kind"] = Json("summary"); sm["device_bytes_allocated"] = Json((long long)ta.bytes); sm["free_after"] = Json((long long)fr2);
    sm["post_run_exclusive_and_cap_ok"] = Json(exok); sm["post_run"] = ex; sm["unsafe_condition"] = Json(mon.unsafe.load()); rec.write(sm); rec.close();
    return exok ? 0 : 7;
}
