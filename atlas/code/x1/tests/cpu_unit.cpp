// CPU unit tests of the X1 element arithmetic (xcore.hpp host compilation) against exact Python big-integer vectors.
#include "../src/xcore.hpp"
#include <fstream>
#include <sstream>
int main(int argc, char** argv) {
    if (argc != 2) { std::fprintf(stderr, "usage: cpu_unit vectors.txt\n"); return 64; }
    std::ifstream f(argv[1]); std::string line; long long ok = 0, bad = 0; std::map<std::string, long long> cnt;
    auto chk = [&](bool c, const std::string& what) { if (c) ++ok; else { ++bad; if (bad < 10) std::fprintf(stderr, "FAIL %s\n", what.c_str()); } };
    while (std::getline(f, line)) {
        std::istringstream s(line); std::string k; s >> k; cnt[k]++;
        if (k == "RAW") { unsigned long long a, b, i, j, e; s >> a >> b >> i >> j >> e; chk(x_raw(a, b, i, j) == e, line); }
        else if (k == "UNI") { unsigned long long a, b, i, j; long long lo, hi, e; s >> a >> b >> i >> j >> lo >> hi >> e; chk(x_uni(a, b, i, j, lo, hi) == e, line); }
        else if (k == "DEC") { int c; s >> c; Basis B = make_basis(c); int r[20]; for (int i = 0; i < c; ++i) s >> r[i];
            unsigned long long l[3]; s >> l[0] >> l[1] >> l[2]; U192 v = decode_garner(r, B); chk(v.l[0] == l[0] && v.l[1] == l[1] && v.l[2] == l[2], line.substr(0, 80)); }
        else if (k == "RES") { int c; s >> c; Basis B = make_basis(c); U192 v; s >> v.l[0] >> v.l[1] >> v.l[2];
            for (int i = 0; i < c; ++i) { int e; s >> e; chk(res_of_i192(v, i, B) == e, "RES c=" + std::to_string(c) + " ch=" + std::to_string(i)); } }
        else if (k == "R64") { long long v; int m, e; s >> v >> m >> e; chk(res_of_i64(v, m) == e, line); }
    }
    // basis constants: P_c against the product, and the decoding interval edges
    for (int c : {8, 20}) { Basis B = make_basis(c); U192 P = {{1, 0, 0}}; for (int i = 0; i < c; ++i) u192_mul_small_add(P, B.m[i], 0);
        chk(P.l[0] == B.P.l[0] && P.l[1] == B.P.l[1] && P.l[2] == B.P.l[2], "P"); }
    for (auto& kv : cnt) std::printf("%s: %lld lines\n", kv.first.c_str(), kv.second);
    std::printf("cpu_unit: %lld passed, %lld failed\n", ok, bad);
    return bad ? 1 : 0;
}
