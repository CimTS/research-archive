"""Exact reference for the positive control: C = A B exactly; RN(C) by two independent methods (big-integer division, which CPython
rounds correctly to nearest-even, and fsum over fma-exact two-products); S = |A||B| exactly. Writes pc_expected.f64 (column-major)."""
import math, struct, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wcommon import *
c = [x for x in calls() if x["class"] == "PC"][0]
A, B, At, Bt = inputs(c)
E0 = -124                                       # every product is an integer multiple of 2^-124 (exponents >= -62 each)
Ai = [[s * m << (e - E0 // 2) for (s, m, e) in row] for row in At]   # a * 2^62 as exact integers
Bi = [[s * m << (e - E0 // 2) for (s, m, e) in row] for row in Bt]
Bcol = [[Bi[l][j] for l in range(S)] for j in range(S)]
RN1, RN2, Sx, Cx = {}, {}, {}, {}
for i in range(S):
    ai = Ai[i]; af = A[i]
    for j in range(S):
        bj = Bcol[j]; num = sum(x * y for x, y in zip(ai, bj)); den = 1 << (-E0)
        Cx[(i, j)] = num; Sx[(i, j)] = sum(abs(x * y) for x, y in zip(ai, bj))
        RN1[(i, j)] = num / den                                    # correctly rounded (CPython int true division)
        terms = []
        for l in range(S):
            p = af[l] * B[l][j]; terms += [p, math.fma(af[l], B[l][j], -p)]
        RN2[(i, j)] = math.fsum(terms)                             # correctly rounded sum of the exact products
    if i % 64 == 63: print("row", i + 1, flush=True)
mism = sum(1 for k in RN1 if struct.pack("<d", RN1[k]) != struct.pack("<d", RN2[k]))
print("RN method agreement mismatches:", mism)
assert mism == 0
out = b"".join(struct.pack("<%dd" % S, *[RN1[(i, j)] for i in range(S)]) for j in range(S))
open(sys.argv[1], "wb").write(out)
# exact S and C as text for the comparison (scale 2^-124)
with open(sys.argv[2], "w") as f:
    for j in range(S):
        for i in range(S): f.write("%d %d\n" % (Cx[(i, j)], Sx[(i, j)]))
print("pc_expected sha256", sha(out))
