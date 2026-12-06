// Project Atlas Q1 — shared core (pure C++17, no HIP). Used unchanged by the GPU harness, the GEMMul8
// identity preload shim, and the CPU-only tests. Nothing here touches a device.
#pragma once
#include <algorithm>
#include <cerrno>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <dirent.h>
#include <link.h>
#include <unistd.h>
#include <fstream>
#include <map>
#include <memory>
#include <sstream>
#include <string>
#include <vector>

namespace atlas {

// ------------------------------------------------------------------ SHA-256 (FIPS 180-4)
struct Sha256 {
    uint32_t h[8]; uint64_t len = 0; unsigned char buf[64]; size_t n = 0;
    Sha256() { const uint32_t i[8] = {0x6a09e667u,0xbb67ae85u,0x3c6ef372u,0xa54ff53au,0x510e527fu,0x9b05688cu,0x1f83d9abu,0x5be0cd19u}; std::memcpy(h, i, sizeof h); }
    static uint32_t r(uint32_t x, int s) { return (x >> s) | (x << (32 - s)); }
    void block(const unsigned char* p) {
        static const uint32_t K[64] = {
            0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,
            0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
            0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,
            0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
            0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,
            0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2};
        uint32_t w[64];
        for (int i = 0; i < 16; ++i) w[i] = (uint32_t)p[4*i] << 24 | (uint32_t)p[4*i+1] << 16 | (uint32_t)p[4*i+2] << 8 | p[4*i+3];
        for (int i = 16; i < 64; ++i) { uint32_t s0 = r(w[i-15],7)^r(w[i-15],18)^(w[i-15]>>3), s1 = r(w[i-2],17)^r(w[i-2],19)^(w[i-2]>>10); w[i] = w[i-16]+s0+w[i-7]+s1; }
        uint32_t a=h[0],b=h[1],c=h[2],d=h[3],e=h[4],f=h[5],g=h[6],hh=h[7];
        for (int i = 0; i < 64; ++i) { uint32_t t1 = hh + (r(e,6)^r(e,11)^r(e,25)) + ((e&f)^(~e&g)) + K[i] + w[i]; uint32_t t2 = (r(a,2)^r(a,13)^r(a,22)) + ((a&b)^(a&c)^(b&c)); hh=g; g=f; f=e; e=d+t1; d=c; c=b; b=a; a=t1+t2; }
        h[0]+=a; h[1]+=b; h[2]+=c; h[3]+=d; h[4]+=e; h[5]+=f; h[6]+=g; h[7]+=hh;
    }
    void update(const void* data, size_t m) { const unsigned char* p = (const unsigned char*)data; len += m; while (m) { size_t t = std::min(m, 64 - n); std::memcpy(buf + n, p, t); n += t; p += t; m -= t; if (n == 64) { block(buf); n = 0; } } }
    std::string hex() {
        uint64_t bits = len * 8; unsigned char pad = 0x80; update(&pad, 1); unsigned char z = 0; while (n != 56) update(&z, 1);
        unsigned char L[8]; for (int i = 0; i < 8; ++i) L[i] = (unsigned char)(bits >> (56 - 8*i)); update(L, 8);
        char out[65]; for (int i = 0; i < 8; ++i) std::snprintf(out + 8*i, 9, "%08x", h[i]); return std::string(out, 64);
    }
};
inline std::string sha256_hex(const void* p, size_t n) { Sha256 s; s.update(p, n); return s.hex(); }
inline std::string sha256_hex(const std::string& s) { return sha256_hex(s.data(), s.size()); }
inline std::string sha256_file(const std::string& path) {
    std::ifstream f(path, std::ios::binary); if (!f) return "unreadable";
    Sha256 s; std::vector<char> b(1 << 20); while (f) { f.read(b.data(), (std::streamsize)b.size()); s.update(b.data(), (size_t)f.gcount()); } return s.hex();
}

// ------------------------------------------------------------------ canonical JSON (= Python json.dumps(sort_keys, (",",":"), ensure_ascii))
struct Json {
    enum T { NUL, BOOL, INT, STR, ARR, OBJ } t = NUL;
    bool b = false; long long i = 0; std::string s; std::vector<Json> a; std::map<std::string, Json> o;
    Json() {}
    Json(bool v) : t(BOOL), b(v) {}
    Json(int v) : t(INT), i(v) {}
    Json(long v) : t(INT), i(v) {}
    Json(long long v) : t(INT), i(v) {}
    Json(unsigned v) : t(INT), i(v) {}
    Json(unsigned long v) : t(INT), i((long long)v) {}
    Json(unsigned long long v) : t(INT), i((long long)v) {}
    Json(const char* v) : t(STR), s(v) {}
    Json(const std::string& v) : t(STR), s(v) {}
    static Json arr() { Json j; j.t = ARR; return j; }
    static Json obj() { Json j; j.t = OBJ; return j; }
    Json& operator[](const std::string& k) { t = OBJ; return o[k]; }
    void push(const Json& v) { t = ARR; a.push_back(v); }
};
inline void json_str(std::string& out, const std::string& s) {
    out += '"';
    for (unsigned char c : s) {
        switch (c) {
            case '"': out += "\\\""; break; case '\\': out += "\\\\"; break;
            case '\n': out += "\\n"; break; case '\r': out += "\\r"; break; case '\t': out += "\\t"; break;
            case '\b': out += "\\b"; break; case '\f': out += "\\f"; break;
            default:
                if (c < 0x20 || c >= 0x7f) { char u[8]; std::snprintf(u, sizeof u, "\\u%04x", c); out += u; }  // non-ASCII bytes never occur by construction
                else out += (char)c;
        }
    }
    out += '"';
}
inline void json_dump(std::string& out, const Json& j) {
    switch (j.t) {
        case Json::NUL: out += "null"; break;
        case Json::BOOL: out += j.b ? "true" : "false"; break;
        case Json::INT: out += std::to_string(j.i); break;
        case Json::STR: json_str(out, j.s); break;
        case Json::ARR: { out += '['; bool f = true; for (auto& v : j.a) { if (!f) out += ','; f = false; json_dump(out, v); } out += ']'; break; }
        case Json::OBJ: { out += '{'; bool f = true; for (auto& kv : j.o) { if (!f) out += ','; f = false; json_str(out, kv.first); out += ':'; json_dump(out, kv.second); } out += '}'; break; }
    }
}
inline std::string json_canonical(const Json& j) { std::string s; json_dump(s, j); return s; }
inline std::string fmt_g(double x) { char b[40]; std::snprintf(b, sizeof b, "%.17g", x); return b; }

// Append-only hash-chained JSONL recorder. record_hash = sha256(prev_hash + "\n" + canonical(record without record_hash)).
struct Recorder {
    FILE* f = nullptr; long long seq = 0; std::string prev = std::string(64, '0');
    bool open(const std::string& path) { f = std::fopen(path.c_str(), "wx"); return f != nullptr; }  // "x": never overwrite a result file
    std::string write(Json rec) {
        rec["seq"] = Json(seq); rec["prev_hash"] = Json(prev);
        std::string body = json_canonical(rec);
        std::string h = sha256_hex(prev + "\n" + body);
        rec["record_hash"] = Json(h);
        std::string line = json_canonical(rec);
        if (f) { std::fputs(line.c_str(), f); std::fputc('\n', f); std::fflush(f); }
        prev = h; ++seq; return h;
    }
    void close() { if (f) std::fclose(f); f = nullptr; }
};

// ------------------------------------------------------------------ deterministic generator (splitmix64)
struct SplitMix64 {
    uint64_t x;
    explicit SplitMix64(uint64_t seed) : x(seed) {}
    uint64_t next() { uint64_t z = (x += 0x9E3779B97F4A7C15ull); z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull; z = (z ^ (z >> 27)) * 0x94D049BB133111EBull; return z ^ (z >> 31); }
};
inline uint64_t fnv1a64(const std::string& s) { uint64_t h = 0xcbf29ce484222325ull; for (unsigned char c : s) { h ^= c; h *= 0x100000001b3ull; } return h; }
inline uint64_t case_seed(uint64_t suite_seed, const std::string& id, int batch) { return suite_seed ^ fnv1a64(id) ^ (0xA5A5A5A5ull * (uint64_t)(batch + 1)); }

// ------------------------------------------------------------------ integer suite (signed int8 x int8 -> int32, TN layout)
// TN: C(m x n) = A^T B, A stored k x m column-major (lda >= k), B stored k x n (ldb >= k), C m x n (ldc >= m).
// Element (l,i) of A at A[off + b*strideA + l + i*lda]; (l,j) of B at B[off + b*strideB + l + j*ldb]; C(i,j) at C[b*strideC + i + j*ldc].
inline std::string v_unsigned_doc();
enum class Gen { CONST, CARRY, SPLIT, RANDOM };
enum class Cls { PROBE, VALID, CONTROL, DISCRIM, RESIDUE, UNSUP_DOC };
inline const char* cls_name(Cls c) {
    switch (c) { case Cls::PROBE: return "probe"; case Cls::VALID: return "valid"; case Cls::CONTROL: return "control";
                 case Cls::DISCRIM: return "discriminator"; case Cls::RESIDUE: return "residue"; default: return "valid"; }
}
struct IntCase {
    std::string id; Cls cls; bool core; Gen gen;
    int m, n, k; int lda_pad, ldb_pad, ldc_pad;  // leading dimension = logical + pad
    int batch; long long gapA, gapB, gapC;       // extra elements between batches (strided-batched only)
    int a_val, b_val;                            // CONST / CARRY body values; SPLIT second-half b value
    int carry_a, carry_b;                        // CARRY: term at l = 0
    int offset;                                  // element offset of A and B base pointers (alignment test)
    std::string alias_of;                        // data identical to another case (documentation only)
    std::string doc;                             // citation for UNSUPPORTED-DOC
    bool unsup_doc = false;                      // documented-unsupported: recorded, never issued (Amendment 1 s3.1)
    int lda() const { return k + lda_pad; } int ldb() const { return k + ldb_pad; } int ldc() const { return m + ldc_pad; }
    long long strideA() const { return (long long)lda() * m + gapA; } long long strideB() const { return (long long)ldb() * n + gapB; }
    long long strideC() const { return (long long)ldc() * n + gapC; }
};
constexpr int8_t PAD_I8 = 90;              // sentinel in input padding: any read of padding changes the exact sums
constexpr int32_t GUARD_I32 = 0x7EADBEEF;  // sentinel in C padding / gaps / guard zones: must be unchanged after the call
constexpr int GUARD_ELEMS = 256;           // guard zone before and after C (elements)

inline std::vector<IntCase> int_suite(bool strided) {
    const int B = strided ? 3 : 1; const long long G = strided ? 128 : 0;  // batches; aligned gap elements between batches (sentinel-filled)
    auto C = [&](std::string id, Cls cl, bool core, Gen g, int m, int n, int k, int av, int bv, int ca = 0, int cb = 0) {
        IntCase c{id, cl, core, g, m, n, k, 0, 0, 0, B, G, G, G, av, bv, ca, cb, 0, "", ""}; return c; };
    std::vector<IntCase> s;
    s.push_back(C("PROBE", Cls::PROBE, false, Gen::RANDOM, 16, 16, 16, 0, 0));
    s.push_back(C("V1", Cls::VALID, true, Gen::CONST, 32, 32, 131071, -128, -128));
    s.push_back(C("V2", Cls::VALID, true, Gen::CONST, 32, 32, 131072, -128, 127));
    s.push_back(C("V3", Cls::VALID, true, Gen::CONST, 32, 32, 132104, -128, 127));
    s.push_back(C("V4", Cls::VALID, true, Gen::CONST, 32, 32, 133144, 127, 127));
    s.push_back(C("V5", Cls::VALID, true, Gen::CONST, 32, 32, 133144, 127, -127));
    { IntCase v6 = C("V6", Cls::VALID, false, Gen::CONST, 32, 32, 33025, 255, 255); v6.unsup_doc = true; v6.doc = v_unsigned_doc(); s.push_back(v6); }
    s.push_back(C("V7", Cls::VALID, true, Gen::CARRY, 32, 32, 131073, 127, 127, 127, 1));      // carried +127 then 2^17 x 127*127
    s.push_back(C("V8", Cls::VALID, true, Gen::CARRY, 32, 32, 131073, 127, -127, -127, 1));    // carried -127 then 2^17 x 127*(-127)
    s.push_back(C("R1", Cls::VALID, true, Gen::RANDOM, 32, 32, 32, 0, 0));
    { IntCase r = C("R2", Cls::VALID, true, Gen::RANDOM, 33, 17, 1000, 0, 0); r.lda_pad = 13; r.ldb_pad = 7; r.ldc_pad = 5; s.push_back(r); }
    s.push_back(C("R3", Cls::VALID, true, Gen::RANDOM, 256, 256, 4096, 0, 0));
    s.push_back(C("R4", Cls::VALID, false, Gen::RANDOM, 1024, 1024, 1024, 0, 0));
    s.push_back(C("R5", Cls::VALID, true, Gen::RANDOM, 32, 32, 131071, 0, 0));
    s.push_back(C("R6", Cls::VALID, false, Gen::RANDOM, 32, 32, 3, 0, 0));          // small K, not a multiple of 4 (K=1 edge: FP F5)
    { IntCase r = C("R7", Cls::VALID, false, Gen::RANDOM, 64, 64, 512, 0, 0); r.offset = 3; s.push_back(r); }
    s.push_back(C("N1", Cls::CONTROL, false, Gen::CONST, 32, 32, 131072, -128, -128));
    s.push_back(C("N2", Cls::CONTROL, false, Gen::CONST, 32, 32, 132105, -128, 127));
    s.push_back(C("N3", Cls::CONTROL, false, Gen::CONST, 32, 32, 133145, 127, 127));
    s.push_back(C("N4", Cls::CONTROL, false, Gen::CONST, 32, 32, 133145, 127, -127));
    { IntCase n5 = C("N5", Cls::CONTROL, false, Gen::CONST, 32, 32, 33026, 255, 255); n5.unsup_doc = true; n5.doc = v_unsigned_doc(); s.push_back(n5); }
    { IntCase n6 = C("N6", Cls::CONTROL, false, Gen::CONST, 32, 32, 131072, -128, -128); n6.alias_of = "N1"; s.push_back(n6); }
    s.push_back(C("D1", Cls::DISCRIM, false, Gen::SPLIT, 32, 32, 262144, -128, 127));   // B: first 2^17 = -128, then 2^17 = 127; A = -128
    s.push_back(C("RES-N1", Cls::RESIDUE, false, Gen::CONST, 32, 32, 131072, -128, -128));
    return s;
}
inline int8_t a_elem(const IntCase& c, int b, int l, int i, SplitMix64* rng) {
    (void)b; (void)i;
    switch (c.gen) {
        case Gen::CONST: return (int8_t)c.a_val;
        case Gen::CARRY: return (int8_t)(l == 0 ? c.carry_a : c.a_val);
        case Gen::SPLIT: return (int8_t)c.a_val;
        default: return (int8_t)(int)((rng->next() & 0xFF) - 128);
    }
}
inline int8_t b_elem(const IntCase& c, int b, int l, int j, SplitMix64* rng) {
    (void)b; (void)j;
    switch (c.gen) {
        case Gen::CONST: return (int8_t)c.b_val;
        case Gen::CARRY: return (int8_t)(l == 0 ? c.carry_b : c.b_val);
        case Gen::SPLIT: return (int8_t)(l < c.k / 2 ? -128 : c.b_val);
        default: return (int8_t)(int)((rng->next() & 0xFF) - 128);
    }
}
// Fill host images of the full A/B buffers (including padding and gaps) for one case.
struct IntBuffers { std::vector<int8_t> A, B; size_t a_elems, b_elems, c_elems; };
inline IntBuffers make_int_buffers(const IntCase& c, uint64_t suite_seed) {
    IntBuffers r;
    r.a_elems = (size_t)c.offset + (size_t)c.strideA() * (size_t)c.batch;
    r.b_elems = (size_t)c.offset + (size_t)c.strideB() * (size_t)c.batch;
    r.c_elems = (size_t)c.strideC() * (size_t)c.batch;
    r.A.assign(r.a_elems, PAD_I8); r.B.assign(r.b_elems, PAD_I8);
    for (int b = 0; b < c.batch; ++b) {
        SplitMix64 ra(case_seed(suite_seed, c.id + "/A", b)), rb(case_seed(suite_seed, c.id + "/B", b));
        for (int i = 0; i < c.m; ++i) for (int l = 0; l < c.k; ++l) r.A[c.offset + b * c.strideA() + l + (size_t)i * c.lda()] = a_elem(c, b, l, i, &ra);
        for (int j = 0; j < c.n; ++j) for (int l = 0; l < c.k; ++l) r.B[c.offset + b * c.strideB() + l + (size_t)j * c.ldb()] = b_elem(c, b, l, j, &rb);
    }
    return r;
}
// Exact reference from the logical matrices only (padding never read). int64 is exact: |sum| <= 2^18 * 2^14.
inline std::vector<int64_t> int_reference(const IntCase& c, const IntBuffers& buf) {
    std::vector<int64_t> out((size_t)c.m * c.n * c.batch);
    for (int b = 0; b < c.batch; ++b)
        for (int j = 0; j < c.n; ++j) {
            const int8_t* bc = &buf.B[c.offset + b * c.strideB() + (size_t)j * c.ldb()];
            for (int i = 0; i < c.m; ++i) {
                const int8_t* ac = &buf.A[c.offset + b * c.strideA() + (size_t)i * c.lda()];
                int64_t s = 0; for (int l = 0; l < c.k; ++l) s += (int64_t)ac[l] * (int64_t)bc[l];
                out[(size_t)b * c.m * c.n + i + (size_t)j * c.m] = s;
            }
        }
    return out;
}
// Closed form for the structured generators (used to cross-check the brute-force reference in CPU tests).
inline int64_t closed_form(const IntCase& c) {
    switch (c.gen) {
        case Gen::CONST: return (int64_t)c.k * c.a_val * c.b_val;
        case Gen::CARRY: return (int64_t)c.carry_a * c.carry_b + (int64_t)(c.k - 1) * c.a_val * c.b_val;
        case Gen::SPLIT: return (int64_t)(c.k / 2) * c.a_val * (-128) + (int64_t)(c.k - c.k / 2) * c.a_val * c.b_val;
        default: return INT64_MIN;
    }
}
inline int32_t wrap32(int64_t s) { return (int32_t)(uint32_t)(uint64_t)s; }
inline int32_t sat32(int64_t s) { return s > INT32_MAX ? INT32_MAX : (s < INT32_MIN ? INT32_MIN : (int32_t)s); }
inline bool fits32(int64_t s) { return s >= INT32_MIN && s <= INT32_MAX; }

// ------------------------------------------------------------------ outcome taxonomy (Amendment 1 s3.2; owner Q1P s2-3)
// hipBLAS status (hipblas-common.h:39-50): 0 SUCCESS 1 NOT_INITIALIZED 2 ALLOC_FAILED 3 INVALID_VALUE 4 MAPPING_ERROR
// 5 EXECUTION_FAILED 6 INTERNAL_ERROR 7 NOT_SUPPORTED 8 ARCH_MISMATCH 9 HANDLE_IS_NULLPTR 10 INVALID_ENUM 11 UNKNOWN
enum class StatusClass { OK, UNSUPPORTED, PATH_FAILURE, HARNESS_OR_CONTRACT };
inline StatusClass classify_status(int st) {
    switch (st) {
        case 0: return StatusClass::OK;
        case 7: case 8: return StatusClass::UNSUPPORTED;          // not supported / no code for this architecture
        case 5: case 6: case 11: return StatusClass::PATH_FAILURE; // a supported call that failed to execute is a path failure
        default: return StatusClass::HARNESS_OR_CONTRACT;           // invalid value/enum, alloc, not initialised: the test or environment is at fault
    }
}
struct IntVerdict { std::string outcome; long long mismatches = 0; std::string first; std::string observed; bool guard_ok = true; bool inputs_ok = true; };
// got: logical C values (batch-major, column-major within batch) read back from the device; guards_ok/inputs_ok computed by caller.
inline IntVerdict classify_int(const IntCase& c, int api_status, int sync_status, const std::vector<int32_t>& got,
                               const std::vector<int64_t>& exact, bool guards_ok, bool inputs_ok) {
    IntVerdict v; v.guard_ok = guards_ok; v.inputs_ok = inputs_ok;
    StatusClass sc = classify_status(api_status);
    if (c.cls == Cls::PROBE) { v.outcome = sc == StatusClass::OK && sync_status == 0 ? "PROBE-OK" : (sc == StatusClass::UNSUPPORTED ? "PROBE-UNSUPPORTED" : "INVALID-TEST"); return v; }
    if (sc == StatusClass::UNSUPPORTED) { v.outcome = "UNSUPPORTED-API"; return v; }
    if (sc == StatusClass::HARNESS_OR_CONTRACT) { v.outcome = "INVALID-TEST"; v.observed = "api_status=" + std::to_string(api_status); return v; }
    if (sc == StatusClass::PATH_FAILURE || sync_status != 0) {
        v.outcome = c.cls == Cls::VALID ? "FAIL" : "INVALID-TEST"; v.observed = "api_status=" + std::to_string(api_status) + " sync_status=" + std::to_string(sync_status); return v; }
    if (got.size() != exact.size()) { v.outcome = "INVALID-TEST"; v.observed = "size mismatch"; return v; }
    if (c.cls == Cls::VALID) {
        for (size_t t = 0; t < got.size(); ++t) {
            if (!fits32(exact[t])) { v.outcome = "INVALID-TEST"; v.observed = "valid vector exceeds int32"; return v; }
            if ((int64_t)got[t] != exact[t]) { if (!v.mismatches) v.first = std::to_string(t) + ":" + std::to_string(got[t]) + "!=" + std::to_string(exact[t]); ++v.mismatches; }
        }
        v.outcome = (v.mismatches == 0 && guards_ok && inputs_ok) ? "PASS" : "FAIL";
        if (!guards_ok) v.observed += "C padding/gap/guard modified;"; if (!inputs_ok) v.observed += "input buffers modified;";
        return v;
    }
    // controls and the discriminator: classify against the wrap and saturation predictions element by element
    bool all_wrap = true, all_sat = true;
    for (size_t t = 0; t < got.size(); ++t) { if (got[t] != wrap32(exact[t])) all_wrap = false; if (got[t] != sat32(exact[t])) all_sat = false; }
    if (!guards_ok || !inputs_ok) { v.outcome = "OBSERVED-OTHER"; v.observed = "guard or input modified"; return v; }
    if (c.cls == Cls::DISCRIM) {
        // exact final 16,777,216 fits; wrap and wider accumulation both give it; in-order saturation gives 16,777,215
        int32_t sat_order = (int32_t)(INT32_MAX + (int64_t)(c.k - c.k / 2) * c.a_val * c.b_val);  // saturate after first half, then add second half
        bool all_exact = true, all_satord = true;
        for (size_t t = 0; t < got.size(); ++t) { if ((int64_t)got[t] != exact[t]) all_exact = false; if (got[t] != sat_order) all_satord = false; }
        v.outcome = all_exact ? "OBSERVED-WRAP" : (all_satord ? "OBSERVED-SATURATE" : "OBSERVED-OTHER");
        v.observed = std::to_string(got.empty() ? 0 : got[0]);  // 16777216: wrap OR wider accumulation; 16777215: in-order saturation
        return v;
    }
    v.outcome = all_wrap ? "OBSERVED-WRAP" : (all_sat ? "OBSERVED-SATURATE" : "OBSERVED-OTHER");
    v.observed = std::to_string(got.empty() ? 0 : got[0]);
    return v;
}
// Residue check on N1 (REVISED-PROTOCOL s5): wrapped value correct mod 256, wrong mod every odd GEMMul8 modulus.
inline const std::vector<int>& odd_moduli() { static const std::vector<int> m = {255,253,251,247,241,239,233,229,227,223,217,211,199,197,193,191,181,179,173}; return m; }
inline long long pmod(long long a, long long m) { long long r = a % m; return r < 0 ? r + m : r; }
inline IntVerdict classify_residue(int32_t n1_value, int64_t exact) {
    IntVerdict v; bool ok256 = pmod(n1_value, 256) == pmod(exact, 256); int odd_ok = 0;
    for (int m : odd_moduli()) if (pmod(n1_value, m) == pmod(exact, m)) ++odd_ok;
    v.observed = std::string("mod256 ") + (ok256 ? "correct" : "wrong") + "; odd moduli correct " + std::to_string(odd_ok) + "/" + std::to_string(odd_moduli().size());
    v.outcome = (ok256 && odd_ok == 0) ? "OBSERVED-WRAP" : "OBSERVED-OTHER";
    return v;
}

// ------------------------------------------------------------------ floating-point suite (NN unless noted)
struct FpCase { std::string id; Cls cls; bool core; int m, n, k; int lda_pad, ldb_pad, ldc_pad; bool transA; int kind; };
// kind: 0 uniform, 1 exponent-varied, 2 cancellation, 3/4 exact-representable integer-valued (exact-equality contract):
//   kind 3 (FX1): FP64 K=4096, a,b in [-2^20,2^20] (|partial sums| <= 2^52); FP32 K=2048, a in [-4095,4095], b in {-1,+1} (< 2^23)
//   kind 4 (FX2, K=32):   FP64 a in [-2^26,2^26], b in [-2^21,2^21] (< 2^52);  FP32 a in [-4095,4095], b in [-63,63] (< 2^23)
// For these, every partial sum in any order (with or without FMA, split-K included) is an exactly representable integer,
// so a correct GEMM in the working precision must return the exact result.
//   kind 5 (FX3, input precision): A has FULL significands (53/24 bits, random), B is one-hot per column with +-2^e;
//         C_ij = A_il * (+-2^e) exactly. Any truncation or rounding of A inside the path changes C.
//   kind 6 (FX4, accumulator width): FP64 a in +-[2^25,2^26), b in +-[2^20,2^21), K=32; FP32 a in +-[2^11,2^12), b in +-[2^6,2^7), K=16;
//         even rows all-positive so sums approach 2^52 / 2^23 with every bit significant; any partial sum (any order) < 2^52 / 2^23.
//         A path whose accumulator is a few bits short of the working precision rounds and fails. (Independent review finding I7.)
inline std::vector<FpCase> fp_suite(bool fp32) {
    return { {"PROBE", Cls::PROBE, false, 16, 16, 16, 0, 0, 0, false, 0},
             {"F1", Cls::VALID, true, 32, 32, 32, 0, 0, 0, false, 0},
             {"F2", Cls::VALID, true, 33, 17, 1000, 11, 5, 3, false, 1},
             {"F3", Cls::VALID, true, 64, 64, 2048, 0, 0, 0, false, 2},
             {"F4", Cls::VALID, true, 1024, 1024, 1024, 0, 0, 0, false, 0},
             {"F5", Cls::VALID, false, 32, 32, 1, 0, 0, 0, false, 0},
             {"F6", Cls::VALID, false, 128, 96, 512, 0, 0, 0, false, 0},
             {"FX1", Cls::VALID, true, 256, 256, fp32 ? 2048 : 4096, 0, 0, 0, false, 3},
             {"FX2", Cls::VALID, true, 64, 64, 32, 7, 3, 9, false, 4},
             {"FX3", Cls::VALID, true, 256, 256, fp32 ? 2048 : 4096, 0, 0, 0, false, 5},
             {"FX4", Cls::VALID, true, 64, 64, fp32 ? 16 : 32, 5, 0, 3, false, 6} };
}
// Storage: NN: A m x k (lda >= m), B k x n (ldb >= k). transA: A stored k x m (lda >= k).
inline int fp_lda(const FpCase& c) { return (c.transA ? c.k : c.m) + c.lda_pad; }
inline int fp_ldb(const FpCase& c) { return c.k + c.ldb_pad; }
inline int fp_ldc(const FpCase& c) { return c.m + c.ldc_pad; }
inline size_t fp_a_elems(const FpCase& c) { return (size_t)fp_lda(c) * (c.transA ? c.m : c.k); }
inline size_t fp_b_elems(const FpCase& c) { return (size_t)fp_ldb(c) * c.n; }
inline double& A_at(std::vector<double>& A, const FpCase& c, int i, int l) { return c.transA ? A[l + (size_t)i * fp_lda(c)] : A[i + (size_t)l * fp_lda(c)]; }
inline double uniform01(SplitMix64& r) { return (double)(r.next() >> 11) * 0x1.0p-53; }
// Values are generated in double; for the FP32 path they are generated as float-representable values (24-bit significands).
inline void make_fp(const FpCase& c, uint64_t seed, bool fp32, std::vector<double>& A, std::vector<double>& B) {
    const double padv = std::nan("");                       // padding is NaN: any read of padding poisons the result
    A.assign(fp_a_elems(c), padv); B.assign(fp_b_elems(c), padv);
    SplitMix64 ra(case_seed(seed, c.id + (fp32 ? "/f32A" : "/f64A"), 0)), rb(case_seed(seed, c.id + (fp32 ? "/f32B" : "/f64B"), 0));
    const int sig = fp32 ? 24 : 53; const int emax = fp32 ? 20 : 60;
    auto irand = [](SplitMix64& r, long long R) { return (double)((long long)(r.next() % (uint64_t)(2 * R + 1)) - R); };
    if (c.kind == 3 || c.kind == 4) {
        long long ra_ = c.kind == 3 ? (fp32 ? 4095 : (1ll << 20)) : (fp32 ? 4095 : (1ll << 26));
        long long rb_ = c.kind == 3 ? (fp32 ? 1 : (1ll << 20)) : (fp32 ? 63 : (1ll << 21));
        for (int i = 0; i < c.m; ++i) for (int l = 0; l < c.k; ++l) A_at(A, c, i, l) = irand(ra, ra_);
        for (int j = 0; j < c.n; ++j) for (int l = 0; l < c.k; ++l) { double v = irand(rb, rb_); if (c.kind == 3 && fp32) v = v >= 0 ? 1.0 : -1.0; B[l + (size_t)j * fp_ldb(c)] = v; }
        return;
    }
    if (c.kind == 5) {
        const int sigb = fp32 ? 23 : 52;
        for (int i = 0; i < c.m; ++i) for (int l = 0; l < c.k; ++l) {
            uint64_t frac = ra.next() >> (64 - sigb); int e = (int)(ra.next() % 17) - 8; double sgn = (ra.next() & 1) ? -1.0 : 1.0;
            A_at(A, c, i, l) = sgn * std::ldexp(1.0 + std::ldexp((double)(frac | 1ull), -sigb), e);  // odd significand: all bits significant
        }
        for (int j = 0; j < c.n; ++j) { for (int l = 0; l < c.k; ++l) B[l + (size_t)j * fp_ldb(c)] = 0.0;
            int lj = (int)(rb.next() % (uint64_t)c.k); int e = (int)(rb.next() % 17) - 8; double sgn = (rb.next() & 1) ? -1.0 : 1.0;
            B[lj + (size_t)j * fp_ldb(c)] = sgn * std::ldexp(1.0, e); }
        return;
    }
    if (c.kind == 6) {
        const int ea = fp32 ? 11 : 25, eb = fp32 ? 6 : 20;
        auto mag = [](SplitMix64& r, int e) { uint64_t span = 1ull << e; return (double)(span + r.next() % span); };  // [2^e, 2^(e+1))
        for (int i = 0; i < c.m; ++i) for (int l = 0; l < c.k; ++l) { double v = mag(ra, ea); if ((i & 1) && (ra.next() & 1)) v = -v; A_at(A, c, i, l) = v; }
        for (int j = 0; j < c.n; ++j) for (int l = 0; l < c.k; ++l) { double v = mag(rb, eb); if ((j & 1) && (rb.next() & 1)) v = -v; B[l + (size_t)j * fp_ldb(c)] = v; }
        return;
    }
    auto draw = [&](SplitMix64& r) {
        double u = uniform01(r) * 2.0 - 1.0;
        double q = std::ldexp(std::nearbyint(std::ldexp(u, sig - 1)), -(sig - 1));  // exactly representable in the target precision
        if (c.kind == 1) { int e = (int)(r.next() % (uint64_t)(2 * emax + 1)) - emax; q = std::ldexp(q, e); }
        return q;
    };
    for (int i = 0; i < c.m; ++i) for (int l = 0; l < c.k; ++l) A_at(A, c, i, l) = draw(ra);
    for (int j = 0; j < c.n; ++j) for (int l = 0; l < c.k; ++l) B[l + (size_t)j * fp_ldb(c)] = draw(rb);
    if (c.kind == 2) {  // cancellation: second half of K mirrors the first with B negated; a few perturbed terms keep results nonzero
        int h = c.k / 2;
        for (int i = 0; i < c.m; ++i) for (int l = 0; l < h; ++l) A_at(A, c, i, l + h) = A_at(A, c, i, l);
        for (int j = 0; j < c.n; ++j) for (int l = 0; l < h; ++l) {
            double v = -B[l + (size_t)j * fp_ldb(c)];
            if (l % 97 == 0) v = std::ldexp(std::nearbyint(std::ldexp(v * (1.0 + 0x1.0p-20), sig - 1)), -(sig - 1));
            B[l + h + (size_t)j * fp_ldb(c)] = v;
        }
    }
}
// Double-double reference: products exact by FMA TwoProd, sum accumulated in double-double (TwoSum).
struct DD { double hi = 0, lo = 0; };
inline void dd_add(DD& s, double x) { double t = s.hi + x; double bp = t - s.hi; double e = (s.hi - (t - bp)) + (x - bp); s.hi = t; s.lo += e; double u = s.hi + s.lo; s.lo = s.lo - (u - s.hi); s.hi = u; }
struct FpRef { std::vector<double> ref, absab; std::vector<long long> exact; std::vector<double> exact_d; bool exact_valid = false; };
inline FpRef fp_reference(const FpCase& c, std::vector<double>& A, const std::vector<double>& B) {
    FpRef r; r.ref.resize((size_t)c.m * c.n); r.absab.resize((size_t)c.m * c.n);
    for (int j = 0; j < c.n; ++j) for (int i = 0; i < c.m; ++i) {
        DD s; double ab = 0;
        for (int l = 0; l < c.k; ++l) { double a = A_at(A, c, i, l), b = B[l + (size_t)j * fp_ldb(c)]; double p = a * b; double e = std::fma(a, b, -p); dd_add(s, p); dd_add(s, e); ab += std::fabs(p); }
        r.ref[i + (size_t)j * c.m] = s.hi + s.lo; r.absab[i + (size_t)j * c.m] = ab;
    }
    if (c.kind >= 3) {  // independent exact integer reference (int64 is exact: |sum| <= 2^52)
        r.exact.resize((size_t)c.m * c.n); r.exact_valid = true;
        r.exact_d.resize((size_t)c.m * c.n);
        for (int j = 0; j < c.n; ++j) for (int i = 0; i < c.m; ++i) {
            if (c.kind == 5) {  // one nonzero B per column: the exact result is a single product by a power of two
                double v = 0; for (int l = 0; l < c.k; ++l) { double b = B[l + (size_t)j * fp_ldb(c)]; if (b != 0) v = A_at(A, c, i, l) * b; }
                r.exact_d[i + (size_t)j * c.m] = v; r.exact[i + (size_t)j * c.m] = 0; continue; }
            long long s = 0; for (int l = 0; l < c.k; ++l) s += (long long)A_at(A, c, i, l) * (long long)B[l + (size_t)j * fp_ldb(c)];
            r.exact[i + (size_t)j * c.m] = s; r.exact_d[i + (size_t)j * c.m] = (double)s; }
    }
    return r;
}
// Contract: |C_hat - C| <= gamma_K * (|A||B|)_ij + ref_err_ij, gamma_K = K u / (1 - K u) (classical worst-case bound,
// valid for any summation order and with or without FMA; Higham, Accuracy and Stability, 2nd ed., s3.1, eq. 3.13).
// ref_err_ij = 2^-53 |ref_ij| (one rounding of the dd reference to double) + 16 (2K+2) 2^-106 (|A||B|)_ij (dd accumulation; generous)
// and the rounding of (|A||B|)_ij computed in double. NaN or Inf in C_hat fails.
struct FpVerdict { std::string outcome; long long violations = 0; double max_ratio = 0; std::string first; bool guard_ok = true, inputs_ok = true; };
inline FpVerdict classify_fp(const FpCase& c, int api_status, int sync_status, const std::vector<double>& got, const FpRef& R, bool fp32, bool guards_ok, bool inputs_ok) {
    FpVerdict v; v.guard_ok = guards_ok; v.inputs_ok = inputs_ok;
    StatusClass sc = classify_status(api_status);
    if (c.cls == Cls::PROBE) { v.outcome = sc == StatusClass::OK && sync_status == 0 ? "PROBE-OK" : (sc == StatusClass::UNSUPPORTED ? "PROBE-UNSUPPORTED" : "INVALID-TEST"); return v; }
    if (sc == StatusClass::UNSUPPORTED) { v.outcome = "UNSUPPORTED-API"; return v; }
    if (sc == StatusClass::HARNESS_OR_CONTRACT) { v.outcome = "INVALID-TEST"; return v; }
    if (sc == StatusClass::PATH_FAILURE || sync_status != 0) { v.outcome = "FAIL"; return v; }
    if (got.size() != R.ref.size()) { v.outcome = "INVALID-TEST"; return v; }
    const double u = fp32 ? 0x1.0p-24 : 0x1.0p-53; const double K = c.k;
    const double gamma = K * u / (1.0 - K * u);
    for (size_t t = 0; t < got.size(); ++t) {
        // + 2^-53|ref|: the double-double reference is rounded once to double (|ref - exact| <= 2^-53 |exact| + dd error)
        double ab = R.absab[t]; double tol = gamma * ab + 0x1.0p-53 * std::fabs(R.ref[t]) * (1.0 + 0x1.0p-50) + 16.0 * (2.0 * K + 2.0) * 0x1.0p-106 * ab * (1.0 + 0x1.0p-50);
        double err = std::fabs(got[t] - R.ref[t]);
        bool bad = !std::isfinite(got[t]) || !(err <= tol);
        if (c.kind >= 3) bad = !R.exact_valid || !std::isfinite(got[t]) || got[t] != R.exact_d[t];  // exact-equality contract
        if (ab > 0) v.max_ratio = std::max(v.max_ratio, err / (u * ab));
        if (bad) { if (!v.violations) v.first = std::to_string(t) + ":" + fmt_g(got[t]) + " vs " + fmt_g(R.ref[t]) + " tol " + fmt_g(tol); ++v.violations; }
    }
    v.outcome = (v.violations == 0 && guards_ok && inputs_ok) ? "PASS" : "FAIL";
    return v;
}

// ------------------------------------------------------------------ qualification predicate (owner Q1P s3; Amendment 2 (a))
struct PathTally { long long pass = 0, fail = 0, unsupported_api = 0, unsupported_doc = 0, invalid = 0, invalid_any = 0; std::map<std::string, std::string> core; };
// Amendment 2 s6.2 count definitions: over class "valid" IDs by final outcome. invalid_any (any class) feeds s1.2 (iv).
inline void tally(PathTally& p, const std::string& cls, bool core, const std::string& id, const std::string& outcome) {
    if (core) p.core[id] = outcome;
    if (outcome == "INVALID-TEST") ++p.invalid_any;
    if (cls != "valid") return;
    if (outcome == "PASS") ++p.pass; else if (outcome == "FAIL") ++p.fail;
    else if (outcome == "UNSUPPORTED-API" || outcome == "SKIPPED-PROBE-UNSUPPORTED") ++p.unsupported_api;
    else if (outcome == "UNSUPPORTED-DOC") ++p.unsupported_doc; else if (outcome == "INVALID-TEST") ++p.invalid;
}
inline bool qualified(const PathTally& p, const std::vector<std::string>& required_core, bool identity_ok) {
    if (!identity_ok || p.pass == 0 || p.fail != 0 || p.invalid_any != 0) return false;
    for (auto& id : required_core) { auto it = p.core.find(id); if (it == p.core.end() || it->second != "PASS") return false; }
    return true;
}
inline std::vector<std::string> int_required_core() { return {"V1","V2","V3","V4","V5","V7","V8","R1","R2","R3","R5"}; }
inline std::vector<std::string> fp_required_core() { return {"F1","F2","F3","F4","FX1","FX2","FX3","FX4"}; }
inline std::string v_unsigned_doc() { return "unsigned int8 inputs: absent from hipblasGemmEx supported-type table (hipblas.h:23825-23838; hipblas.cpp:33381-33383 NOT_SUPPORTED); Amendment 1 s3.1"; }

// ------------------------------------------------------------------ device identity (owner Q1P s4; Amendment 1 s3.4)
struct IdentityExpect { std::string pci; long long power_cap_uw = -1; int busy_max = 5; long long vram_max = 512ll << 20; bool allow_unverified_exclusivity = false; std::string arch_prefix = "gfx1201"; std::string vendor = "0x1002"; std::string device = "0x7551"; };
struct IdentityObs {
    std::string rocr_visible;                     // ROCR_VISIBLE_DEVICES as seen by the process ("" = unset)
    std::string backend_env, backend_arg;         // ROCBLAS_USE_HIPBLASLT as seen vs the setting the run claims
    bool sysfs_present = false; std::string vendor, device; long long power_cap_uw = -1;
    int busy_max_seen = -1; long long vram_used = -1; int other_procs_on_gpu = -1;   // -1 = could not be read / not verifiable
    int kfd_ordinal = -1; std::string kfd_uuid;   // expected card's position among KFD GPU nodes, and "GPU-<16 hex of unique_id>"
    bool hip_called = false; int hip_count = -1; std::string hip_pci; int by_pci_status = -1, by_pci_dev = -1; std::string arch, uuid;
};
inline std::string norm_pci(std::string s) { for (auto& ch : s) ch = (char)std::tolower((unsigned char)ch); if (s.size() == 7 /* bb:dd.f */) s = "0000:" + s; return s; }
// Pre-HIP checks (sysfs + environment). If any fails, the HIP runtime is never initialised.
inline std::vector<std::string> identity_pre_hip(const IdentityObs& o, const IdentityExpect& e) {
    std::vector<std::string> r;
    if (e.pci.empty()) r.push_back("no expected PCI address given");
    if (o.rocr_visible.empty()) r.push_back("ROCR_VISIBLE_DEVICES unset or empty: refusing to initialise HIP with all devices visible");
    else if (o.rocr_visible.find_first_of(", ") != std::string::npos) r.push_back("ROCR_VISIBLE_DEVICES must name exactly one device: " + o.rocr_visible);
    else if (o.rocr_visible.rfind("GPU-", 0) == 0 || o.rocr_visible.rfind("gpu-", 0) == 0) {
        std::string a = o.rocr_visible, b = o.kfd_uuid; for (auto& ch : a) ch = (char)std::tolower((unsigned char)ch); for (auto& ch : b) ch = (char)std::tolower((unsigned char)ch);
        if (b.empty() || a != b) r.push_back("ROCR_VISIBLE_DEVICES " + o.rocr_visible + " is not the expected card's KFD unique id " + (o.kfd_uuid.empty() ? std::string("(unknown)") : o.kfd_uuid)); }
    else { char* end = nullptr; long v = std::strtol(o.rocr_visible.c_str(), &end, 10);
        if (!end || *end || o.kfd_ordinal < 0 || v != o.kfd_ordinal) r.push_back("ROCR_VISIBLE_DEVICES index " + o.rocr_visible + " is not the expected card's KFD GPU ordinal " + std::to_string(o.kfd_ordinal)); }
    if (o.backend_env == "invalid") r.push_back("ROCBLAS_USE_HIPBLASLT must be exactly 0 or 1 when set");
    if (o.backend_env != o.backend_arg) r.push_back("ROCBLAS_USE_HIPBLASLT in environment (" + (o.backend_env.empty() ? std::string("unset") : o.backend_env) + ") differs from declared setting (" + o.backend_arg + ")");
    if (!o.sysfs_present) r.push_back("sysfs device directory for expected PCI address not found");
    else {
        if (o.vendor != e.vendor) r.push_back("PCI vendor " + o.vendor + " != " + e.vendor);
        if (o.device != e.device) r.push_back("PCI device " + o.device + " != " + e.device);
        if (e.power_cap_uw < 0) r.push_back("no expected power cap given");
        else if (o.power_cap_uw != e.power_cap_uw) r.push_back("power1_cap " + std::to_string(o.power_cap_uw) + " != expected " + std::to_string(e.power_cap_uw));
        if (o.busy_max_seen < 0) r.push_back("gpu_busy_percent unreadable");
        else if (o.busy_max_seen > e.busy_max) r.push_back("device busy: gpu_busy_percent max " + std::to_string(o.busy_max_seen) + " > " + std::to_string(e.busy_max));
        if (o.vram_used < 0) r.push_back("mem_info_vram_used unreadable");
        else if (o.vram_used > e.vram_max) r.push_back("device not idle: vram used " + std::to_string(o.vram_used) + " > " + std::to_string(e.vram_max));
        if (o.other_procs_on_gpu < 0) { if (!e.allow_unverified_exclusivity) r.push_back("KFD process table unreadable: exclusivity not checkable"); }
        else if (o.other_procs_on_gpu > 0) r.push_back(std::to_string(o.other_procs_on_gpu) + " other process(es) hold memory on the expected GPU");
    }
    return r;
}
// Post-HIP checks: exactly one visible device, and it is the expected one by PCI address and architecture.
inline std::vector<std::string> identity_post_hip(const IdentityObs& o, const IdentityExpect& e) {
    std::vector<std::string> r;
    if (o.hip_count != 1) r.push_back("hipGetDeviceCount = " + std::to_string(o.hip_count) + " (must be exactly 1)");
    if (norm_pci(o.hip_pci) != norm_pci(e.pci)) r.push_back("device 0 PCI " + o.hip_pci + " != expected " + e.pci);
    if (o.by_pci_status != 0 || o.by_pci_dev != 0) r.push_back("hipDeviceGetByPCIBusId(expected) status " + std::to_string(o.by_pci_status) + " device " + std::to_string(o.by_pci_dev) + " (must be 0/0)");
    if (o.arch.compare(0, e.arch_prefix.size(), e.arch_prefix) != 0) r.push_back("architecture " + o.arch + " is not " + e.arch_prefix);
    if (o.uuid.empty()) r.push_back("device UUID not obtained");
    return r;
}

// ------------------------------------------------------------------ sysfs readers (root is a parameter so tests can use a synthetic tree)
inline std::string read_trim(const std::string& p) { std::ifstream f(p); if (!f) return ""; std::string s; std::getline(f, s); while (!s.empty() && (s.back() == '\n' || s.back() == ' ')) s.pop_back(); return s; }
inline long long read_ll(const std::string& p) { std::string s = read_trim(p); if (s.empty()) return -1; char* e = nullptr; errno = 0; long long v = std::strtoll(s.c_str(), &e, 10); return (errno || e == s.c_str()) ? -1 : v; }
inline std::vector<std::string> list_dir(const std::string& p) { std::vector<std::string> v; if (DIR* d = opendir(p.c_str())) { while (dirent* x = readdir(d)) { std::string n = x->d_name; if (n != "." && n != "..") v.push_back(n); } closedir(d); } std::sort(v.begin(), v.end()); return v; }
inline std::string hwmon_dir(const std::string& dev) { for (auto& h : list_dir(dev + "/hwmon")) if (h.rfind("hwmon", 0) == 0) return dev + "/hwmon/" + h; return ""; }
// KFD node for a PCI address via topology location_id (= bus<<8 | dev<<3 | fn) and domain.
// Returns gpu_id (or -1); fills ordinal = position among GPU nodes (simd_count > 0) in node order, and uuid "GPU-<16 hex unique_id>".
inline long long kfd_node(const std::string& root, const std::string& pci, int* ordinal, std::string* uuid) {
    unsigned dom = 0, bus = 0, dev = 0, fn = 0; if (std::sscanf(norm_pci(pci).c_str(), "%x:%x:%x.%x", &dom, &bus, &dev, &fn) != 4) return -1;
    long long loc = (long long)((bus << 8) | (dev << 3) | fn);
    std::string base = root + "/class/kfd/kfd/topology/nodes";
    std::vector<std::string> nodes = list_dir(base);
    std::sort(nodes.begin(), nodes.end(), [](const std::string& x, const std::string& y) { return std::atoll(x.c_str()) < std::atoll(y.c_str()); });
    int gpu_index = 0;
    for (auto& nd : nodes) {
        std::ifstream f(base + "/" + nd + "/properties"); std::string k; unsigned long long v; long long l = -2, d = 0, simd = 0; unsigned long long uid = 0;
        while (f >> k >> v) { if (k == "location_id") l = (long long)v; if (k == "domain") d = (long long)v; if (k == "simd_count") simd = (long long)v; if (k == "unique_id") uid = v; }
        if (simd <= 0) continue;
        if (l == loc && d == (long long)dom) {
            if (ordinal) *ordinal = gpu_index;
            if (uuid) { char hx[24]; std::snprintf(hx, sizeof hx, "GPU-%016llx", uid); *uuid = hx; }
            return read_ll(base + "/" + nd + "/gpu_id"); }
        ++gpu_index;
    }
    return -1;
}
inline long long kfd_gpu_id(const std::string& root, const std::string& pci) { return kfd_node(root, pci, nullptr, nullptr); }
inline void sysfs_observe(const std::string& root, const IdentityExpect& e, IdentityObs& o, long long self_pid, int busy_samples, int sample_ms,
                          void (*sleep_ms)(int)) {
    std::string dev = root + "/bus/pci/devices/" + norm_pci(e.pci);
    o.sysfs_present = !read_trim(dev + "/vendor").empty();
    if (!o.sysfs_present) return;
    o.vendor = read_trim(dev + "/vendor"); o.device = read_trim(dev + "/device");
    std::string hw = hwmon_dir(dev); o.power_cap_uw = hw.empty() ? -1 : read_ll(hw + "/power1_cap");
    int mx = -1; for (int s = 0; s < busy_samples; ++s) { long long b = read_ll(dev + "/gpu_busy_percent"); if (b < 0) { mx = -1; break; } mx = std::max(mx, (int)b); if (sleep_ms && s + 1 < busy_samples) sleep_ms(sample_ms); }
    o.busy_max_seen = mx; o.vram_used = read_ll(dev + "/mem_info_vram_used");
    long long gid = kfd_node(root, e.pci, &o.kfd_ordinal, &o.kfd_uuid);
    std::string procs = root + "/class/kfd/kfd/proc";
    DIR* pd = gid < 0 ? nullptr : opendir(procs.c_str());
    if (!pd) { o.other_procs_on_gpu = -1; return; }   // cannot see the process table: unverified, never "0 others"
    closedir(pd);
    int others = 0; bool unverifiable = false;
    for (auto& p : list_dir(procs)) {
        if (std::atoll(p.c_str()) == self_pid) continue;
        std::string f = procs + "/" + p + "/vram_" + std::to_string(gid);
        if (access(f.c_str(), F_OK) != 0) continue;            // process has no memory object on this GPU
        long long v = read_ll(f); if (v < 0) { unverifiable = true; continue; }
        if (v > 0) ++others;
    }
    o.other_procs_on_gpu = unverifiable ? -1 : others;
}

// sha256 of every loaded HIP/BLAS runtime object in this process (binds a record to the exact library builds)
inline int atlas_collect_obj(struct dl_phdr_info* info, size_t, void* data) {
    auto* v = static_cast<std::vector<std::string>*>(data); if (info->dlpi_name && *info->dlpi_name) v->push_back(info->dlpi_name); return 0; }
inline Json loaded_library_hashes() {
    std::vector<std::string> objs; dl_iterate_phdr(atlas_collect_obj, &objs);
    static const char* keys[] = {"hipblas", "rocblas", "hipblaslt", "amdhip64", "hsa-runtime64", "rocsolver", "tensilelite", "origami", "rocroller", "rocm_kpack", "amd_comgr", "roctx", "atlas_identity"};
    Json m = Json::obj();
    for (auto& p : objs) { std::string base = p.substr(p.find_last_of('/') + 1);
        for (auto k : keys) if (base.find(k) != std::string::npos) { m[base] = Json(sha256_file(p)); break; } }
    return m;
}
inline std::string backend_env_value(const char* be) { if (!be) return "unset"; std::string v = be; return v == "0" || v == "1" ? v : "invalid"; }

}  // namespace atlas
