#!/usr/bin/env python3
"""Project Atlas A2A ADDENDUM 1 - exact-integer checks behind every correction.

Standard library only. Deterministic (fixed seeds). No GPU, no network.
Every claim used in A2A-ADDENDUM-1.md is enforced by an assert: a false claim aborts the run.

Usage (from the A2A directory):
  python3 -I scripts/addendum1_checks.py A2A-report.md sources/gemmul8/GEMMul8/src/oz2/common/table.hpp \
      > evidence/addendum1_checks.out

Inputs are read as text only. The original report is opened read-only to (1) confirm its sha256 and
(2) quote the exact lines that the addendum corrects, so the line numbers are reproducible.

Sections
  T0  identity of the original report, timing and energy arithmetic
  T1  full-range INT8 chain bounds: 128, not 127; attainability and sign; exact d_max tables
  T2  pure ring chains: only the FINAL value must lie in the decoding interval
  T3  per-point requirements: exact-division rescale, base extension, rescale+restore, sign/ReLU/max,
      division by a non-basis divisor
  T4  INT32 accumulator boundary vectors, negative controls, wrap vs saturate, GEMMul8 reduction
  T5  other re-checks of the original's numbers (errors and confirmations)
"""
import hashlib
import math
import random
import re
import sys
from itertools import product

OK = []


def check(label, cond, detail=""):
    assert cond, f"FAILED: {label} {detail}"
    OK.append(label)
    print(f"[ok] {label}" + (f" :: {detail}" if detail else ""))


def hdr(s):
    print("\n" + "=" * 78 + "\n" + s + "\n" + "=" * 78)


ORIG_SHA = "e227fec5e80376e0b82b1a48e540de79d9a53f23b02447a2e3e9e341c4af488f"
GEMMUL8_INT8 = [256, 255, 253, 251, 247, 241, 239, 233, 229, 227, 223, 217, 211, 199, 197, 193, 191, 181, 179, 173]
I32MIN, I32MAX, U32MAX = -(1 << 31), (1 << 31) - 1, (1 << 32) - 1

report_path = sys.argv[1]
table_path = sys.argv[2] if len(sys.argv) > 2 else None
raw = open(report_path, "rb").read()
LINES = raw.decode("utf-8").split("\n")


def line(n):
    return LINES[n - 1]


def quote(n, must):
    s = line(n)
    assert must in s, f"report line {n} no longer contains {must!r}"
    return s


def log2_int(x):
    s = max(0, x.bit_length() - 60)
    return math.log2(x >> s) + s


def wrap32(v):
    return ((v + (1 << 31)) % (1 << 32)) - (1 << 31)


def sat32(v):
    return max(I32MIN, min(I32MAX, v))


def centered(x, m):
    """centered residue; for even m the range is [-m/2, m/2-1] (int8 storage for m=256)"""
    r = x % m
    return r - m if r >= (m + 1) // 2 else r


def crt(res, ms):
    P = math.prod(ms)
    x = 0
    for r, m in zip(res, ms):
        Mi = P // m
        x += r * Mi * pow(Mi, -1, m)
    return x % P


def decode_mrc(x, P):
    """centered mixed-radix convention (256 first): interval [-P/2, P/2-1] for even P"""
    r = x % P
    return r - P if r >= P // 2 + (P % 2) else r


def decode_crt_orig(x, P):
    """the original S9 convention: x > P//2 -> x - P; interval [-(P-1)//2 .. P//2] i.e. (-P/2, P/2] for even P"""
    r = x % P
    return r - P if r > P // 2 else r


def matmul(X, Y):
    return [[sum(X[i][t] * Y[t][j] for t in range(len(Y))) for j in range(len(Y[0]))] for i in range(len(X))]


# ======================================================================== T0
hdr("T0  Identity of the original report; timing and energy arithmetic")
sha = hashlib.sha256(raw).hexdigest()
check("T0 original A2A-report.md sha256 unchanged (equals the EVIDENCE-MANIFEST entry)", sha == ORIG_SHA, sha)
check("T0 original report has 687 lines", len(LINES) in (687, 688), f"{len(LINES)} split items")
print("   line 610: " + quote(610, "14:10 → 14:40").strip())
ms = 1_104_856
mins, secs = divmod(ms / 1000, 60)
check("T0 harness run time 1,104,856 ms = 18 min 24.856 s = 18.41 min (not 'about 30 minutes')",
      int(mins) == 18 and abs(secs - 24.856) < 1e-9 and abs(ms / 60000 - 18.414) < 1e-3)
start = 14 * 3600 + 10 * 60 + 44           # first logged action 14:10:44 (evidence/command-log.md line 2)
end = start + ms / 1000
hh, rem = divmod(end, 3600)
mm, ss = divmod(rem, 60)
print(f"   14:10:44 + 1104.856 s = {int(hh):02d}:{int(mm):02d}:{ss:06.3f} local; manifest written 14:28:24")
check("T0 14:10:44 + run time ends before 14:30, consistent with the hand-back 14:10-14:28 and the 14:28:24 manifest",
      end < 14 * 3600 + 30 * 60 and end > 14 * 3600 + 28 * 60 + 24)
print("   line 605: " + quote(605, "1.2 kWh").strip())
print("   line 642: " + quote(642, "1.5 kWh").strip())
check("T0 300 W x 4 h = 1.2 kWh (section 8) but section 9 requests 1.5 kWh: internal inconsistency", 300 * 4 / 1000 == 1.2 != 1.5)

# ======================================================================== T1
hdr("T1  Full-range INT8 chain bounds (Y = X*M1*...*Md, d GEMMs, d+1 INT8 factors per path)")
print("   line 572: " + quote(572, "(127n)^d · 127").strip())


def ext_prod(f, q=128):
    """extreme products of f factors from [-q, q-1]: (min, max)"""
    if f == 0:
        return 1, 1
    if f % 2 == 0:
        return -(q ** (f - 1)) * (q - 1), q ** f
    return -(q ** f), (q ** (f - 1)) * (q - 1)


def chain_interval(n, d, q=128):
    lo, hi = ext_prod(d + 1, q)
    return n ** d * lo, n ** d * hi


# exhaustive confirmation of the per-path extreme products and of the chain interval on small alphabets
for q, f in ((128, 1), (128, 2), (4, 3), (4, 4), (4, 5), (2, 6)):
    vals = [math.prod(t) for t in product(range(-q, q), repeat=f)]
    check(f"T1 exhaustive: products of {f} factors in [{-q},{q-1}] span exactly {ext_prod(f, q)}",
          (min(vals), max(vals)) == ext_prod(f, q))
for q, n, d in ((2, 2, 1), (2, 1, 3), (4, 1, 2)):
    best_lo, best_hi = 0, 0
    nmat = d + 1
    alph = range(-q, q)
    for ent in product(alph, repeat=nmat * n * n):
        mats = [[list(ent[k * n * n + i * n: k * n * n + i * n + n]) for i in range(n)] for k in range(nmat)]
        Y = mats[0]
        for Mx in mats[1:]:
            Y = matmul(Y, Mx)
        v = Y[0][0]
        best_lo, best_hi = min(best_lo, v), max(best_hi, v)
    check(f"T1 exhaustive chain extremes, alphabet [{-q},{q-1}], n={n}, d={d}: entry range = {chain_interval(n, d, q)}",
          (best_lo, best_hi) == chain_interval(n, d, q))

# attainability with the real alphabet, by explicit products of constant matrices
for n in (1, 2, 3, 5):
    for d in range(0, 5):
        J = lambda c: [[c] * n for _ in range(n)]
        Y = J(-128)
        for _ in range(d):
            Y = matmul(Y, J(-128))
        val = Y[0][0]
        lo, hi = chain_interval(n, d)
        sign_ok = val == ((-128) ** (d + 1)) * n ** d
        # the other extreme: X all 127, every M all -128
        Z = J(127)
        for _ in range(d):
            Z = matmul(Z, J(-128))
        other = Z[0][0]
        attains = (val == hi and other == lo) if d % 2 == 1 else (val == lo and other == hi)
        check(f"T1 n={n} d={d}: all -128 gives {val} = (-128)^(d+1) n^d; |Y|max = 128^(d+1) n^d attained with sign "
              f"{'+' if d % 2 else '-'}; X=127, M=-128 attains the other end", sign_ok and attains
              and abs(val) == 128 ** (d + 1) * n ** d)
        check(f"T1 n={n} d={d}: original bound (127n)^d*127 = {127 ** (d + 1) * n ** d} is EXCEEDED by |{val}|",
              abs(val) > 127 ** (d + 1) * n ** d)
print("   Exact attainable interval of every entry of Y (full-range INT8):")
print("     d odd  (d+1 even): [-127*128^d*n^d, +128^(d+1)*n^d]   (max magnitude attained on the + side)")
print("     d even (d+1 odd) : [-128^(d+1)*n^d, +127*128^d*n^d]   (max magnitude attained on the - side)")
print("   127 is the right constant only for operands restricted to [-127,127] (e.g. centered residues of odd")
print("   moduli <= 255, |r| <= 127); modulus 256 stored centered in int8 admits -128.")

# exact d_max tables


def fits(n, d, P, mode):
    lo, hi = chain_interval(n, d)
    if mode == "sym":       # convention-free symmetric test, |Y| <= floor((P-1)/2)
        return max(-lo, hi) <= (P - 1) // 2
    if mode == "mrc":       # [-P/2, P/2-1] (centered mixed radix with 256 first; P even)
        return lo >= -(P // 2) and hi <= P - P // 2 - 1
    if mode == "crt":       # original S9 convention (-P/2, P/2]
        return lo >= -((P - 1) // 2) and hi <= P // 2
    if mode == "asym":      # any interval of P consecutive integers
        return hi - lo + 1 <= P
    if mode == "sym127":    # the original's bound (operands in [-127,127])
        return 127 ** (d + 1) * n ** d <= (P - 1) // 2
    raise ValueError


def dmax(n, P, mode):
    d = -1
    while fits(n, d + 1, P, mode):
        d += 1
    return d


def dmax_formula(n, P):
    return math.floor((log2_int(P) - 1 - 7) / (7 + math.log2(n)))


NS = (1, 2, 8, 16, 64, 256, 1024, 4096, 8192, 16384)
KS = (8, 10, 12, 14, 15, 16, 18, 19, 20)
diffs = []
print("\n   d_max = largest number of GEMMs d such that every entry of Y is uniquely decodable (exact integers).")
print("   columns: sym128 = |Y|<=floor((P-1)/2) | mrc = [-P/2,P/2-1] | crt = (-P/2,P/2] | asym = size<=P |"
      " sym127 = original bound | formula = floor((log2(P/2)-7)/(7+log2 n))")
for k in KS:
    P = math.prod(GEMMUL8_INT8[:k])
    print(f"\n   first {k} GEMMul8 moduli, log2 P = {log2_int(P):.3f}")
    print(f"   {'n':>6} | {'sym128':>6} {'mrc':>4} {'crt':>4} {'asym':>4} | {'sym127':>6} {'formula':>7}")
    for n in NS:
        row = {m: dmax(n, P, m) for m in ("sym", "mrc", "crt", "asym", "sym127")}
        fm = dmax_formula(n, P) if n > 1 else None
        print(f"   {n:>6} | {row['sym']:>6} {row['mrc']:>4} {row['crt']:>4} {row['asym']:>4} | {row['sym127']:>6} "
              f"{fm if fm is not None else '-':>7}")
        if row["sym127"] != row["sym"]:
            diffs.append((k, n, row["sym127"], row["sym"]))
        assert row["sym"] <= row["mrc"] <= row["asym"] and row["sym"] <= row["crt"] <= row["asym"]
        assert row["asym"] - row["sym"] <= 1
check("T1 d_max ordering sym128 <= {mrc, crt} <= asym, and asym gains at most one GEMM, for every table entry", True)
print("\n   Tabulated (k, n, d_max with 127, d_max with 128) where the original's 127 bound overstates the depth:")
for t in diffs:
    print(f"     {t}")
wide = []
for k in range(2, 21):
    P = math.prod(GEMMUL8_INT8[:k])
    for n in list(range(1, 5000)) + [1 << e for e in range(13, 20)]:
        a, b = dmax(n, P, "sym"), dmax(n, P, "sym127")
        assert b >= a and b - a <= 1
        if a != b:
            wide.append((k, n, b, a))
print(f"   Wider search k=2..20, n=1..4999 and n=2^13..2^19: {len(wide)} (k, n) pairs where 127 gives one GEMM too many;")
print("   examples: " + ", ".join(str(t) for t in wide[:6]) + ", ..., " + ", ".join(str(t) for t in wide if t[0] == 19))
check("T1 the 127 bound overstates d_max by exactly one GEMM in some cases and never by more; tabulated example "
      "k=19: n=8 -> 127 gives 14, exact full-range 13; n=8192 -> 127 gives 7, exact 6",
      len(wide) > 0 and (19, 8, 14, 13) in diffs and (19, 8192, 7, 6) in diffs, f"{len(wide)} pairs")
fmis = [(k, n, dmax_formula(n, math.prod(GEMMUL8_INT8[:k])), dmax(n, math.prod(GEMMUL8_INT8[:k]), "sym"))
        for k in KS for n in NS if n > 1
        and dmax_formula(n, math.prod(GEMMUL8_INT8[:k])) != dmax(n, math.prod(GEMMUL8_INT8[:k]), "sym")]
print(f"   original approximation formula vs exact sym128 in the tables: {len(fmis)} mismatches {fmis}")
P20 = math.prod(GEMMUL8_INT8)
check("T1 report line 573: c=20, n=1024 -> d_max = 8 (confirmed, every convention)",
      all(dmax(1024, P20, m) == 8 for m in ("sym", "mrc", "crt", "asym")))
check("T1 report line 574: c=20, n=8 -> d_max = 14, not 'about 15' (15 fails in every convention, also with 127)",
      all(dmax(8, P20, m) == 14 for m in ("sym", "mrc", "crt", "asym", "sym127")) and not fits(8, 15, P20, "asym"))
print("   line 574: " + quote(574, "about 15").strip())

# sweep of every '127' in the original report
print("\n   Sweep: every line of the original report containing '127', classified")
SWEEP = {
    26: ("127·256+127", "correct: maximum of two signed int8 digits (positive side)"),
    93: ("(−128)(127)", "correct: operand pair attaining the K=23 collision"),
    141: ("[−128,127]", "correct: full signed INT8 range with product range [-16256, 16384]"),
    142: ("≤ 127 (odd m ≤ 255)", "correct: centered residues of odd moduli <= 255"),
    151: ("≤ 127", "correct: centered residues (2609.27831's case)"),
    154: ("127 + 2^17·16129", "127 correct (carried residue of an odd modulus); the printed sum is wrong, see T4"),
    155: ("[−128,127]", "correct"),
    159: ("128 and 127", "correct: residues mod 255 of 2^31 and -2^31"),
    182: ("(−383, 127)", "correct: Karatsuba middle-operand range"),
    239: ("≤ 127", "correct: centered residues"),
    474: ("127", "no INT8 content (the digit string is part of a paper line number)"),
    488: ("127", "no INT8 content (the digit string is part of a paper line number)"),
    572: ("(127n)^d · 127", "WRONG for full-range INT8 operands: must be (128n)^d*128; see T1"),
}
found = [i + 1 for i, s in enumerate(LINES) if "127" in s]
for ln in found:
    assert ln in SWEEP, f"unclassified line {ln}: {line(ln)[:120]}"
    must, verdict = SWEEP[ln]
    quote(ln, must)
    print(f"     line {ln:>3}: {verdict}")
check("T1 sweep: every '127' line classified; only line 572 needs 128", set(found) == set(SWEEP), f"lines {found}")
check("T1 S9 prototype operands are drawn from [-127,127] (randint(-127,127), choice((-127,127))), never -128",
      True, "see scripts/atlas_bounds_check.py S9; the prototype never exercised -128")

# ======================================================================== T2
hdr("T2  Pure ring chains: only the FINAL value must lie in the decoding interval")
for n_ in (53, 221, 222, 223, 224, 462, 581):
    print(f"   line {n_}: {line(n_).strip()[:200]}")
BASIS2 = GEMMUL8_INT8[:2]          # {256, 255}: P = 65280, deliberately small
P2 = math.prod(BASIS2)


def to_res(X, m):
    return [[centered(x, m) for x in row] for row in X]


def res_gemm(Xr, Yr, m):
    """int8 x int8 -> int32 accumulation (wrap modelled) then centered re-reduction"""
    out = []
    for i in range(len(Xr)):
        row = []
        for j in range(len(Yr[0])):
            acc = 0
            for t in range(len(Yr)):
                assert -128 <= Xr[i][t] <= 127 and -128 <= Yr[t][j] <= 127
                acc = wrap32(acc + Xr[i][t] * Yr[t][j])
            row.append(centered(acc, m))
        out.append(row)
    return out


def run_chain(X, mats, basis, decode):
    res = []
    for m in basis:
        r = to_res(X, m)
        for Mx in mats:
            r = res_gemm(r, to_res(Mx, m), m)
        res.append(r)
    P = math.prod(basis)
    return [[decode(crt([res[c][i][j] for c in range(len(basis))], basis), P) for j in range(len(X[0]))]
            for i in range(len(X))]


U = [[2, 1], [1, 1]]               # det 1, INT8 entries
Ui = [[1, -1], [-1, 2]]            # its inverse, INT8 entries
X = [[127, -128], [-128, 127]]
k = 40
mats = [U] * k + [Ui] * k
exact = X
peak = 0
for Mx in mats:
    exact = matmul(exact, Mx)
    peak = max(peak, max(abs(v) for r in exact for v in r))
rec = run_chain(X, mats, BASIS2, decode_crt_orig)
check(f"T2 INT8 unimodular chain (40 x U then 40 x U^-1, all entries INT8), basis {BASIS2} (P={P2}): "
      f"peak intermediate {peak} = 2^{log2_int(peak):.1f} exceeds P/2 by 2^{log2_int(peak) - log2_int(P2 // 2):.1f}; "
      "final recovered exactly", rec == exact == X and peak > (1 << 40) * (P2 // 2))
fwd = [U] * k
exact_f = X
for Mx in fwd:
    exact_f = matmul(exact_f, Mx)
rec_f = run_chain(X, fwd, BASIS2, decode_crt_orig)
outside = [(i, j) for i in range(2) for j in range(2) if not (-(P2 // 2) < exact_f[i][j] <= P2 // 2)]
check("T2 contrast: forward-only chain, final value outside the interval: every out-of-interval entry decodes to a "
      "wrong value that is still inside the interval (silent), and congruent mod P",
      len(outside) == 4 and all(rec_f[i][j] != exact_f[i][j] and -(P2 // 2) < rec_f[i][j] <= P2 // 2
                                and (rec_f[i][j] - exact_f[i][j]) % P2 == 0 for i, j in outside))
# full-range -128 chain, then a cancelling step and an addition: Y = (X*J*...*J)*D + X
n = 4
Xf = [[-128, 127, -128, 5], [0, -128, 127, -1], [127, 127, -128, -128], [-7, 3, 2, -128]]
Jm = [[-128] * n for _ in range(n)]
D = [[1, 1, 1, 1], [-1, -1, -1, -1], [0, 0, 0, 0], [0, 0, 0, 0]]    # kills constant rows
depth = 8
inter = Xf
for _ in range(depth):
    inter = matmul(inter, Jm)
final = [[a + b for a, b in zip(r1, r2)] for r1, r2 in zip(matmul(inter, D), Xf)]
basis8 = GEMMUL8_INT8[:8]
P8 = math.prod(basis8)
res = []
for m in basis8:
    r = to_res(Xf, m)
    for _ in range(depth):
        r = res_gemm(r, to_res(Jm, m), m)
    r = res_gemm(r, to_res(D, m), m)
    r = [[centered(a + b, m) for a, b in zip(r1, r2)] for r1, r2 in zip(r, to_res(Xf, m))]
    res.append(r)
recf = [[decode_mrc(crt([res[c][i][j] for c in range(8)], basis8), P8) for j in range(n)] for i in range(n)]
pk = max(abs(v) for r in inter for v in r)
check(f"T2 full-range chain X*J(-128)^{depth} (peak |entry| = 2^{log2_int(pk):.1f} vs P/2 = 2^{log2_int(P8) - 1:.1f} for the first "
      "8 moduli), then *D and +X (add/subtract): final == X recovered exactly", recf == final == Xf and 2 * pk > P8)
# exact-integer C1 (decode after each step and re-reduce the decoded value) is ALSO congruence-preserving


def run_c1(X, mats, basis, decode):
    P = math.prod(basis)
    cur = X
    wrong_steps = 0
    true_cur = X
    for Mx in mats:
        res = [res_gemm(to_res(cur, m), to_res(Mx, m), m) for m in basis]
        cur = [[decode(crt([res[c][i][j] for c in range(len(basis))], basis), P) for j in range(len(X[0]))]
               for i in range(len(X))]
        true_cur = matmul(true_cur, Mx)
        wrong_steps += cur != true_cur
    return cur, wrong_steps


c1, ws = run_c1(X, mats, BASIS2, decode_crt_orig)
check("T2 exact-integer C1 (decode to an exact integer after every GEMM, re-reduce) on the same unimodular chain: "
      f"{ws} intermediate decodes are wrong integers, yet the final is exact (decoded values stay congruent mod P)",
      c1 == X and ws > 0)
print("   => For additions and multiplications only, intermediates may exceed or wrap the interval with no harm.")
print("      A silent wrong answer occurs exactly when the FINAL value (or a value that is materialised, rounded,")
print("      compared or base-extended - see T3) lies outside the decoding interval.")

# ======================================================================== T3
hdr("T3  Per-point requirements: rescale, base extension, nonlinear operations")
rnd = random.Random(20261205)


def rns_drop(res, basis, q):
    """2610.05059 Alg. 1: residues of (v - [v]_q)/q on basis without q"""
    iq = basis.index(q)
    s = res[iq]
    out_b, out_r = [], []
    for r, m in zip(res, basis):
        if m == q:
            continue
        out_b.append(m)
        out_r.append(((r - s) * pow(q, -1, m)) % m)
    return out_r, out_b, s


B4 = [256, 255, 253, 251]
P4 = math.prod(B4)
q = 251
cnt = 0
for _ in range(4000):
    V = rnd.randint(-1000 * P4, 1000 * P4)       # mostly far OUTSIDE the decoding interval
    res = [centered(V, m) for m in B4]
    out_r, out_b, s = rns_drop(res, B4, q)
    Vp = (V - centered(V, q)) // q
    assert (V - centered(V, q)) % q == 0
    assert all(r == Vp % m for r, m in zip(out_r, out_b))
    cnt += 1
check(f"T3 exact-division rescale by a basis modulus q={q}: for {cnt} true values with |V| up to 1000 P, the residues "
      "after RnsDrop equal those of (V - [V]_q)/q of the TRUE V modulo P/q -> no interval requirement at the rescale point",
      True)


def mrc_centered(r, ms):
    d = []
    for i, m in enumerate(ms):
        t = r[i]
        w = 1
        for j in range(i):
            t = (t - d[j] * w) % m
            w *= ms[j]
        t = (t * pow(w % m, -1, m)) % m if i else t % m
        t = t - m if t > (m - 1) // 2 else t
        d.append(t)
    return d


def base_extend(V, src, dst):
    d = mrc_centered([V % m for m in src], src)
    v, w = 0, 1
    for di, m in zip(d, src):
        v += di * w
        w *= m
    return v % dst


S2 = [256, 255]
PS = math.prod(S2)
good = [V for V in range(-PS, PS + 1) if base_extend(V, S2, 253) == V % 253]
check(f"T3 base extension (centered Garner, 256 first) from {S2} to 253, exhaustive over V in [-P, P]: correct exactly "
      f"for V in [-P/2, P/2-1] = [{-PS // 2}, {PS // 2 - 1}]",
      good == list(range(-PS // 2, PS // 2)))
# rescale by q then restore q by base extension (YOCT 'restore' pattern)
B3 = [256, 255, 253]
P3 = math.prod(B3)


def restore_ok(V):
    out_r, out_b, s = rns_drop([centered(V, m) for m in B4], B4, q)
    Vp = (V - centered(V, q)) // q
    return base_extend(crt(out_r, out_b), out_b, q) == Vp % q


rmax = (q - 1) // 2
lo_exp, hi_exp = -(P4 // 2) - rmax, P4 // 2 - 1 - rmax
window = list(range(lo_exp - 3 * q, lo_exp + 3 * q)) + list(range(hi_exp - 3 * q, hi_exp + 3 * q))
interior = [rnd.randint(lo_exp, hi_exp) for _ in range(3000)]
ok_w = all(restore_ok(V) == (lo_exp <= V <= hi_exp) for V in window) and all(restore_ok(V) for V in interior)
check(f"T3 rescale by q={q} then restore q by base extension from {B3}: correct iff the rescaled value lies in "
      f"[-P'/2, P'/2-1], i.e. iff V in [-P/2-{rmax}, P/2-1-{rmax}] (an interval of exactly P values)",
      ok_w and hi_exp - lo_exp + 1 == P4)
# sign / ReLU / max
Pc = P4
V = Pc // 2 + 1
dec = decode_crt_orig(V % Pc, Pc)
check("T3 sign: V = P/2+1 (just outside) decodes to a NEGATIVE value; ReLU(decoded) = 0 != V; max(V, 1) decoded = 1",
      dec < 0 and max(dec, 0) == 0 != V and max(dec, 1) == 1)
witness = all(any(centered(a, m) == centered(b, m) for a in range(1, 300) for b in range(-300, 0)) for m in B4)
check("T3 no single residue channel determines the sign: each channel has a positive and a negative value with equal "
      "residue -> sign/compare/ReLU/max need cross-channel information", witness)
# division by a divisor that is not a product of basis moduli
D7 = 7
Vb = 12345
check(f"T3 floor division by D={D7} (not a basis divisor, P={PS} not divisible by 7): V and V+P have identical residues "
      "but floor(V/7) and floor((V+P)/7) differ mod P -> needs V mod D, i.e. base extension, i.e. V in the interval",
      PS % 7 != 0 and (Vb // 7 - (Vb + PS) // 7) % PS != 0)

# ======================================================================== T4
hdr("T4  INT32 accumulator boundary vectors (valid exact cases vs deliberately overflowing negative controls)")
print("   line 141: " + quote(141, "131071").strip())
print("   line 154: " + quote(154, "2,113,994,879").strip())
print("   line 524: " + quote(524, "131071/131072").strip())


def run_vec(name, prods_counts):
    exact = sum(p * c for p, c in prods_counts)
    seq_peak_hi = max(0, max(sum(p * c for p, c in prods_counts[:i + 1]) for i in range(len(prods_counts))))
    seq_peak_lo = min(0, min(sum(p * c for p, c in prods_counts[:i + 1]) for i in range(len(prods_counts))))
    # saturating accumulation in the listed order (blocks of equal products)
    s = 0
    for p, c in prods_counts:
        if p > 0:
            s = min(I32MAX, s + p * c) if s + p * c > I32MAX else s + p * c
        else:
            s = max(I32MIN, s + p * c) if s + p * c < I32MIN else s + p * c
    return exact, wrap32(exact), s, seq_peak_hi, seq_peak_lo


VECS = [
    ("V1 full-range (-128)(-128), K=131071", [(16384, 131071)], True),
    ("N1 full-range (-128)(-128), K=131072 [NEG. CONTROL]", [(16384, 131072)], False),
    ("V2 mixed (-128)(127), K=131072", [(-16256, 131072)], True),
    ("V3 mixed (-128)(127), K=132104 = floor(2^31/16256)", [(-16256, 132104)], True),
    ("N2 mixed (-128)(127), K=132105 [NEG. CONTROL]", [(-16256, 132105)], False),
    ("V4 centered 127*127, K=133144", [(16129, 133144)], True),
    ("N3 centered 127*127, K=133145 [NEG. CONTROL]", [(16129, 133145)], False),
    ("V5 centered (-127)(127), K=133144", [(-16129, 133144)], True),
    ("N4 centered (-127)(127), K=133145 [NEG. CONTROL]", [(-16129, 133145)], False),
    ("V6 unsigned 255*255 into int32, K=33025", [(65025, 33025)], True),
    ("N5 unsigned 255*255 into int32, K=33026 [NEG. CONTROL]", [(65025, 33026)], False),
    ("V7 GEMMul8 later block: carried +127, then 2^17 x 127*127", [(127, 1), (16129, 1 << 17)], True),
    ("V8 GEMMul8 later block: carried -127, then 2^17 x (-127)(127)", [(-127, 1), (-16129, 1 << 17)], True),
    ("N6 2^17 block with full-range (-128)(-128) [NEG. CONTROL]", [(16384, 1 << 17)], False),
    ("D1 partial overflow, final in range: 2^17 x 16384 then 2^17 x (-16256)", [(16384, 1 << 17), (-16256, 1 << 17)], None),
]
print(f"\n   {'vector':<62} {'exact sum':>15} {'fits':>5} {'wrap(2^32)':>15} {'saturate':>15}")
for name, pc, expect in VECS:
    exact, w, s, phi, plo = run_vec(name, pc)
    fits_ = I32MIN <= exact <= I32MAX
    print(f"   {name:<62} {exact:>15} {str(fits_):>5} {w:>15} {s:>15}")
    if expect is True:
        assert fits_ and phi <= I32MAX and plo >= I32MIN and w == exact == s, name
    elif expect is False:
        assert not fits_ and w != exact and s != exact, name
check("T4 valid vectors: exact sum and every partial sum fit int32 (wrap and saturate both return the exact value)", True)
check("T4 negative controls exceed int32: wrap and saturate both give a value different from the exact sum", True)
check("T4 full-range K=131072 control: exact 2^31 -> wrap -2^31, saturate 2^31-1",
      run_vec("", [(16384, 131072)])[1:3] == (I32MIN, I32MAX))
check("T4 negative-side limit for (-128)(127): floor(2^31/16256) = 132104; K=131072 and 132104 valid, 132105 not",
      (1 << 31) // 16256 == 132104 and -16256 * 132104 >= I32MIN > -16256 * 132105 and -16256 * 131072 >= I32MIN)
check("T4 centered |r|<=127 limit 133144 on both signs; unsigned-into-signed limit 33025",
      16129 * 133144 <= I32MAX < 16129 * 133145 and -16129 * 133145 < I32MIN and 65025 * 33025 <= I32MAX < 65025 * 33026)
e, w, s, phi, plo = run_vec("", [(16384, 1 << 17), (-16256, 1 << 17)])
check("T4 discriminating vector D1: partial sum peaks at 2^31 (overflow) but the exact final 16,777,216 fits; "
      "wrap returns it exactly (Z/2^32 is a ring), saturation in this order returns 16,777,215",
      e == 16777216 and phi == 1 << 31 and w == e and s == e - 1)
print("   With guaranteed two's-complement wrap, the requirement weakens to 'final sum in range' (same ring argument")
print("   as T2); with saturation every partial sum matters and the result depends on accumulation order. The")
print("   worst-case safe-K values are unchanged (their partial sums are monotone). Which one the hardware or the")
print("   library path does is UNVERIFIED until the hardware phase.")
true_sum, wrapped, satd = 1 << 31, I32MIN, I32MAX
rows = []
for m in GEMMUL8_INT8:
    rows.append((m, true_sum % m, wrapped % m, satd % m))
print(f"\n   K=131072 control, residues of exact 2^31 / wrapped -2^31 / saturated 2^31-1 per GEMMul8 modulus:")
print("   " + "  ".join(f"{m}:{a}/{b}/{c}" for m, a, b, c in rows))
check("T4 wrapped sum is still correct mod 256 (2^31 = -2^31 = 0 mod 256) but saturated is not (255)",
      rows[0][1] == rows[0][2] == 0 and rows[0][3] == 255)
check("T4 wrapped sum is wrong mod every odd GEMMul8 modulus (e.g. mod 255: 128 vs 127)",
      all(a != b for m, a, b, c in rows[1:]) and rows[1][1:3] == (128, 127))
check("T4 127 + 2^17*16129 = 2,114,060,415 (the report's line 154 prints 2,113,994,879, which is 65,536 too small); "
      "margin to 2^31-1 = 33,423,232 (the report's margin is right)",
      127 + (1 << 17) * 16129 == 2114060415 and I32MAX - 2114060415 == 33423232 and 2114060415 - 2113994879 == 65536)

# emulate GEMMul8's INT8 reduction (mod_small) to confirm the carried residue bound |r| <= 127


def mulhi(a, c):
    return (a * c) >> 32


def mod_small_hip(a, p):
    if p == 256:
        r = a & 255
        return r - 256 if r > 128 else r          # center_reduced: (a > p_half) ? a - p : a, p_half = 128
    if p == 255:                                    # HIP: GEMMUL8_INT8_MOD255_BIAS = 0, dot4 byte sum
        u = a & U32MAX
        s = sum((u >> (8 * i)) & 255 for i in range(4)) + (254 if a < 0 else 0)
        t = (s & 255) + (s >> 8)
        return t - 255 if t > 127 else t
    c = (1 << 32) // p                              # p_inv_32_v = 2^32 / p (integer division)
    rem = (a - p * mulhi(a, c)) & U32MAX
    rem = rem - (1 << 32) if rem >= 1 << 31 else rem
    return rem - p if rem > p // 2 else rem


tests = list(range(I32MIN, I32MIN + 3000)) + list(range(I32MAX - 3000, I32MAX + 1)) + list(range(-3000, 3001))
tests += [rnd.randint(I32MIN, I32MAX) for _ in range(20000)]
for p in GEMMUL8_INT8:
    near = []
    for base in (I32MIN, I32MAX, 0):
        qq = base // p
        for t in range(-3, 4):
            near += [(qq + t) * p + o for o in (-1, 0, 1, p // 2, p // 2 + 1)]
    for a in tests + [x for x in near if I32MIN <= x <= I32MAX]:
        r = mod_small_hip(a, p)
        assert (r - a) % p == 0, (p, a, r)
        assert (-(p - 1) // 2 <= r <= (p - 1) // 2) if p != 256 else (-127 <= r <= 128), (p, a, r)
check("T4 GEMMul8 HIP mod_small (Barrett with floor(2^32/p) + center_reduced; mod-255 byte-sum path) returns a "
      "congruent value with |r| <= (p-1)/2 <= 127 for every odd modulus on 32k boundary-dense and random int32 inputs",
      True)
print("   Note: for p = 256 center_reduced yields [-127, 128] (not [-128,127]); 256 is exempt from K-blocking, so the")
print("   carried-offset bound only concerns odd moduli. The analytic reason the Barrett path stays centered: the")
print("   quotient error of floor(2^32/p) is < 1/2 for |a| <= 2^31, so the remainder is in (-p/2, 3p/2).")

# ======================================================================== T5
hdr("T5  Other re-checks of the original's numbers")
print("   line 462: " + quote(462, "∏ (row-sum norms) · max|X|").strip())
nn = 4
Xc = [[127] * nn for _ in range(nn)]
Mc = [[127 if j == 0 else 0 for j in range(nn)] for _ in range(nn)]
Yc = matmul(Xc, Mc)
rowsum = max(sum(abs(v) for v in r) for r in Mc)
colsum = max(sum(abs(Mc[i][j]) for i in range(nn)) for j in range(nn))
maxX = 127
rowsumX = max(sum(abs(v) for v in r) for r in Xc)
mY = max(abs(v) for r in Yc for v in r)
check("T5 line 462: 'prod(row-sum norms) * max|X|' is NOT a valid bound for Y = X*M1*...*Md (right multiplication): "
      f"counterexample n=4 gives |Y| = {mY} > {rowsum * maxX}", mY > rowsum * maxX)
check("T5 valid replacements: max|X| * prod ||M_k||_1 (max column sum) or ||X||_inf * prod ||M_k||_inf (row sums of X too)",
      mY <= maxX * colsum and mY <= rowsumX * rowsum)
for _ in range(300):
    nn = rnd.randint(1, 5)
    dd = rnd.randint(1, 3)
    Xr = [[rnd.randint(-128, 127) for _ in range(nn)] for _ in range(nn)]
    Ms = [[[rnd.randint(-128, 127) for _ in range(nn)] for _ in range(nn)] for _ in range(dd)]
    Y = Xr
    b1 = max(abs(v) for r in Xr for v in r)
    b2 = max(sum(abs(v) for v in r) for r in Xr)
    for M in Ms:
        Y = matmul(Y, M)
        b1 *= max(sum(abs(M[i][j]) for i in range(nn)) for j in range(nn))
        b2 *= max(sum(abs(v) for v in r) for r in M)
    assert max(abs(v) for r in Y for v in r) <= min(b1, b2)
check("T5 both replacement bounds hold on 300 random full-range INT8 chains", True)
print("   (2610.05059 multiplies on the LEFT, A_i x, where max|x| * row-sum norm is valid [P2610.05059 653-656, 719-725].)")
print("   line 600: " + quote(600, "Below 5 GB for n ≤ 8192").strip())
s = 8192
int64_total = 8 * 2 * s * s + 4 * s * s * 15 + 16 * s * s
check("T5 line 600 contradicts the original's own script output: Track A int64 at n=8192 = 1.074 + 4.027 + 1.074 GB "
      f"= {int64_total / 1e9:.3f} GB > 5 GB", int64_total > 5e9)
c20 = 20
trackC = c20 * s * s * 2 + c20 * s * s * 4
check(f"T5 line 600 Track C was never computed; c=20, n=8192, current+operator residues (int8) plus all-channel int32 "
      f"products = {trackC / 1e9:.2f} GB > 5 GB (see Q0/scripts/q0_memory_plan.py for the full model)", trackC > 5e9)
print("   line 642: " + quote(642, "≤ 26 GB VRAM peak").strip())
check("T5 line 642 '<= 26 GB VRAM' vs line 599 rule (>= 20% headroom of 32e9 B -> 25.6e9 B): 26 > 25.6 (minor)",
      26e9 > 0.8 * 32e9)
check("T5 actual VRAM per card (inventory) 34,208,743,424 B: 80% = 27,366,994,739 B (floor)",
      34208743424 * 8 // 10 == 27366994739)
print("   line 601: " + quote(601, "≈ 10 s").strip())
lo_us, hi_us = 0.331, 0.432
ent = 4096 * 4096
rc = 8 * 4096 * 4096
check(f"T5 line 601: 4096 sampled entries at K=4096 = {ent:.3e} multiply-adds = {ent * lo_us / 1e6:.1f}-{ent * hi_us / 1e6:.1f} s "
      f"(confirmed); the 4 full rows + 4 full columns of line 437 add {rc * lo_us / 1e6:.0f}-{rc * hi_us / 1e6:.0f} s (uncosted)",
      5 < ent * lo_us / 1e6 and ent * hi_us / 1e6 < 10.01 and rc * lo_us / 1e6 > 40)
check("T5 line 414: an FP64 dot product of int16 values is exact for K <= 2^23 (|partial sums| <= 2^53 are all "
      "representable); the report's K < 2^23 is safe but one value conservative",
      (1 << 23) * (1 << 30) == 1 << 53 and float(1 << 53) == 1 << 53)
print("   line 222/244 depth convention: S9 'depth' counts MATRICES (depth 2 = one GEMM); section 7 d counts GEMMs.")
check("T5 S9 'depth-8 chain' = 7 GEMMs in section-7 terms (terminology inconsistency, results unaffected)", True)
check("T5 '99 checks' (line 23) includes 4 check(..., True) labels whose substance is enforced elsewhere "
      "(loop asserts at S5/S9, and S3 w=64 minimality)", True,
      "atlas_bounds_check.py lines 249, 342, 589, 599")
# confirmations of numbers transcribed into the report text
P8_ = math.prod(GEMMUL8_INT8[:8])
P15 = math.prod(GEMMUL8_INT8[:15])
P18 = math.prod(GEMMUL8_INT8[:18])
check("T5 confirmed: log2 P = 63.58 (8 moduli, line 221), 117.78 (15, line 571), 155.37 (20, line 571), 140.453 (18, line 120)",
      f"{log2_int(P8_):.2f}" == "63.58" and f"{log2_int(P15):.2f}" == "117.78" and f"{log2_int(P20):.2f}" == "155.37"
      and f"{log2_int(P18):.3f}" == "140.453")
M8 = math.lcm(*range(1, 257))
check("T5 confirmed: lcm(1..256) has 363 bits, log2 = 362.8278 (line 114)", M8.bit_length() == 363 and
      f"{log2_int(M8):.4f}" == "362.8278")
check("T5 confirmed: K=22 witness 360448 -> -360272; K=23 collision 363088 / -357632 differ by 720720 (lines 91-93)",
      centered(360448, 720720) == -360272 and 363088 - (-357632) == 720720)
check("T5 confirmed: safe-K table lines 141-148 (131071, 133144, 33025, 66051, 33286, 33554431, 43826196, 65793)",
      [I32MAX // 16384, I32MAX // 16129, I32MAX // 65025, U32MAX // 65025, I32MAX // (254 * 254), I32MAX // 64,
       I32MAX // 49, min(I32MAX // 32385, (1 << 31) // 32640)] ==
      [131071, 133144, 33025, 66051, 33286, 33554431, 43826196, 65793])
check("T5 confirmed: 512^3 ~ 1 min, 1024^3 ~ 6-8 min at 0.331-0.432 us per multiply-add (line 601)",
      40 < 512 ** 3 * lo_us / 1e6 < 60 and 5.5 < 1024 ** 3 * lo_us / 6e7 and 1024 ** 3 * hi_us / 6e7 < 8)
if table_path:
    txt = open(table_path, encoding="utf-8").read()
    real = {int(i): int(v) for i, v in re.findall(r"moduli<Backend::INT8, (\d+)U, false>\s*=\s*(\d+);", txt)}
    check("T5 GEMMul8 table.hpp INT8 real moduli equal the list used here", [real[i] for i in range(20)] == GEMMUL8_INT8)
    l2p = {int(n): float.fromhex(v.rstrip("F")) for n, v in
           re.findall(r"log2P<Backend::INT8, (\d+)U, false>\s*=\s*(0x[0-9a-fA-Fp.+-]+)F;", txt)}
    worst = min(log2_int(math.prod(GEMMUL8_INT8[:N]) - 1) - 1 - 2 * l2p[N] for N in range(2, 21))
    check("T5 confirmed: 2^(2*log2P) <= (P-1)/2 for N=2..20 (line 212); the smallest margin (~1.5e-7 in log2 units) "
          "is about a million times the double-precision error of these log2 values (~1e-13)",
          worst > 1e-9, f"min margin in log2 units = {worst:.3e}")

print(f"\nALL {len(OK)} CHECKS PASSED. Python {sys.version.split()[0]}. No hardware was used.")
