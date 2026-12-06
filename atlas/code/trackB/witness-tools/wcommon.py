"""Track B witness common code: inputs regenerated independently of the device harness (SPEC §1 generator via verifier/gen.py)."""
import hashlib, math, os, struct, sys
from fractions import Fraction as Fr
HERE = os.path.dirname(os.path.abspath(__file__)); X1 = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(X1, "verifier")); import gen  # noqa: E402
S = 256
W1_CALLS = [(20, D) for D in (21, 22, 23, 29, 30)] + [(16, D) for D in (6, 7, 8, 14, 15)] + [(12, D) for D in (0, 52)]
def calls():
    out = []
    for N, D in W1_CALLS:
        for fast in (True, False):
            out.append({"id": f"W1-N{N}-D{D}-{'fast' if fast else 'accu'}", "class": "W1", "N": N, "D": D, "mode": "fast" if fast else "accurate"})
    for fast in (True, False):
        out.append({"id": f"PC-N20-{'fast' if fast else 'accu'}", "class": "PC", "N": 20, "D": None, "mode": "fast" if fast else "accurate"})
    return out
def astar(D): return math.ldexp(float(2**53 - 1), -D - 52)
def pc_val(sf1, sf2, se, ss, r, q):
    f = gen.uni_s(1, sf1, r, q, 0, 2**26 - 1) * 2**26 + gen.uni_s(1, sf2, r, q, 0, 2**26 - 1)
    e = gen.uni_s(1, se, r, q, -10, 10); s = -1 if gen.uni_s(1, ss, r, q, 0, 1) == 1 else 1
    return s, 2**52 + f, e - 52          # value = s * mant * 2^exp2 (exact)
def inputs(c):
    """Row-major python lists A[i][l], B[l][j] of floats (and exact triples for PC)."""
    if c["class"] == "W1":
        a = astar(c["D"]); A = [[1.0] * (S - 1) + [a] for _ in range(S)]
        B = [[(1.0 if l == S - 1 else 0.0) if j == 0 else 1.0 for j in range(S)] for l in range(S)]
        return A, B, None, None
    At = [[pc_val(4000, 4003, 4001, 4002, i, l) for l in range(S)] for i in range(S)]
    Bt = [[pc_val(4010, 4013, 4011, 4012, l, j) for j in range(S)] for l in range(S)]
    A = [[s * math.ldexp(float(m), e) for (s, m, e) in row] for row in At]
    B = [[s * math.ldexp(float(m), e) for (s, m, e) in row] for row in Bt]
    for row, trow in zip(A, At):
        for x, (s, m, e) in zip(row, trow): assert Fr(x) == s * Fr(m) * Fr(2) ** e   # exact
    return A, B, At, Bt
def colmajor_bytes(M):  # M row-major list of lists; column-major binary64 LE bytes
    n = len(M); return b"".join(struct.pack("<%dd" % n, *[M[r][c] for r in range(n)]) for c in range(len(M[0])))
def sha(b): return hashlib.sha256(b).hexdigest()
def ufloat_bits(x): return struct.unpack("<Q", struct.pack("<d", x))[0]
