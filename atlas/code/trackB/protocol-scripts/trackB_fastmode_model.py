#!/usr/bin/env python3
"""Track B feasibility: tiny exact model of GEMMul8 fast-mode scaling (stdlib only, CPU only, a few seconds).

Usage: python3 -I trackB_fastmode_model.py > trackB_fastmode_model.out

THIS IS A MODEL, NOT GEMMul8.  It follows the pinned source's fast-mode rule:
  shift s_i = floor(log2P - 0.5*log2(||A(i,:)||_2^2))      (src/oz2/scaling/fast/calc_sft.hpp:13-21)
  A' = trunc(2^s_i * A(i,:))  (round toward zero)          (src/oz2/scaling/general/roundup.hpp:6-14)
  log2P = round-down(log2(prod(moduli)-1)/2 - 0.5)          (src/oz2/common/table.hpp:288, 297-316)
  X = A'B' exactly (CRT with M = prod(moduli) > 2|X|), C_hat = RN(2^(-s_i-t_j) X).
Idealizations: the squared norm is exact (the device sums with round-up FMAs and a float log2, which can
move a shift by one at a boundary); the CRT reconstruction and the final scaling are modelled as one
correct rounding (the device uses pseudo-double-double arithmetic).  Accurate mode is NOT modelled.

Checks:
  M1  log2P table values and the no-overflow condition P^2 <= (M-1)/2 for N = 12..20.
  M2  explicit 1x2 . 2x1 input with rho = 2^53 for every N = 12..20 (no finite a-priori tau over the
      finite-FP64 contract domain in fast mode).
  M3  outer power-of-two row/column scaling leaves C_hat/C (and rho) unchanged in the model; inner
      (k-direction) scaling does not.
  M4  rigorous per-entry truncation bound vs observed rho on tiny seeded inputs (tightness), several K.
"""
import math
import random
import resource
import struct
import time
from fractions import Fraction

t0 = time.process_time()
U = Fraction(1, 2 ** 53)

MODULI = [256, 255, 253, 251, 247, 241, 239, 233, 229, 227, 223, 217, 211, 199, 197, 193, 191, 181, 179, 173]
LOG2P_HEX = {12: "0x1.7736ae0000000p+5", 13: "0x1.9619160000000p+5", 14: "0x1.b4a4fe0000000p+5",
             15: "0x1.d321f80000000p+5", 16: "0x1.f180a60000000p+5", 17: "0x1.07e7f80000000p+6",
             18: "0x1.16e7e20000000p+6", 19: "0x1.25df9a0000000p+6", 20: "0x1.34be220000000p+6"}
LOG2P = {n: float.fromhex(v) for n, v in LOG2P_HEX.items()}


def split(x):
    """x = m * 2^e exactly, m an int (0 -> (0, 0))."""
    if x == 0.0:
        return 0, 0
    n, d = x.as_integer_ratio()
    return n, -(d.bit_length() - 1)


def exact_dot(xs, ys):
    terms = []
    for x, y in zip(xs, ys):
        mx, ex = split(x)
        my, ey = split(y)
        if mx and my:
            terms.append((mx * my, ex + ey))
    if not terms:
        return Fraction(0)
    emin = min(e for _, e in terms)
    s = sum(m << (e - emin) for m, e in terms)
    return Fraction(s) * (Fraction(2) ** emin)


def shift(vec, n_mod):
    nrm2 = sum(Fraction(v) ** 2 for v in vec)
    if nrm2 == 0:
        return 0
    return math.floor(LOG2P[n_mod] - 0.5 * math.log2(float(nrm2)))


def trunc_scaled(x, s):
    """trunc(x * 2^s) as an int, exactly."""
    q = Fraction(x) * (Fraction(2) ** s)
    return int(q)                      # Fraction.__int__ truncates toward zero


def fast_model(A, B, n_mod):
    """A: list of rows (m x k), B: list of columns (n columns, each length k)."""
    sA = [shift(r, n_mod) for r in A]
    sB = [shift(c, n_mod) for c in B]
    Ai = [[trunc_scaled(x, s) for x in r] for r, s in zip(A, sA)]
    Bi = [[trunc_scaled(x, s) for x in c] for c, s in zip(B, sB)]
    M = math.prod(MODULI[:n_mod])
    out = []
    for i, r in enumerate(Ai):
        row = []
        for j, c in enumerate(Bi):
            X = sum(a * b for a, b in zip(r, c))
            assert 2 * abs(X) < M, "CRT range violated in model"
            row.append(float(Fraction(X) * Fraction(2) ** (-sA[i] - sB[j])))   # one correct rounding
        out.append(row)
    return out, sA, sB


def rho_and_bound(A, B, n_mod):
    Ch, sA, sB = fast_model(A, B, n_mod)
    worst_obs, worst_bound, worst_ratio_tight = Fraction(0), Fraction(0), None
    viol = 0
    for i, r in enumerate(A):
        for j, c in enumerate(B):
            C = exact_dot(r, c)
            W = exact_dot([abs(x) for x in r], [abs(y) for y in c])
            if W == 0:
                continue
            err = abs(Fraction(Ch[i][j]) - C)
            ua, ub = Fraction(2) ** (-sA[i]), Fraction(2) ** (-sB[j])
            T = Fraction(0)
            for x, y in zip(r, c):
                ax, ay = abs(Fraction(x)), abs(Fraction(y))
                at, bt = min(ua, ax), min(ub, ay)      # |alpha| 2^-s < 2^-s and <= |a|
                T += at * ay + ax * bt + at * bt
            bound = T + U * (abs(C) + T)               # truncation + one final rounding (normal range)
            if err > bound:
                viol += 1
            rho, rb = err / (W * U), bound / (W * U)
            worst_obs = max(worst_obs, rho)
            worst_bound = max(worst_bound, rb)
    return worst_obs, worst_bound, viol


def f2(x):
    return "0" if x == 0 else f"2^{math.log2(float(x)):+.2f}"


print("M1  log2P and the CRT no-overflow condition (P^2 <= (M-1)/2)")
for n_mod in range(12, 21):
    M = math.prod(MODULI[:n_mod])
    lp = LOG2P[n_mod]
    ok = 2 * lp <= math.log2(M - 1) - 1 + 1e-12
    print(f"  N={n_mod:2d}: log2 M = {math.log2(M):7.3f}  log2P = {lp:.4f}  P*u = 2^{lp-53:+.2f}  ok={ok}")
    assert ok

print()
print("M2  explicit input with total loss in fast mode: a = [1, 2^-80], b = [2^-80, 1]^T (K = 2)")
for n_mod in range(12, 21):
    A = [[1.0, 2.0 ** -80]]
    B = [[2.0 ** -80, 1.0]]
    Ch, sA, sB = fast_model(A, B, n_mod)
    C = exact_dot(A[0], B[0])
    W = exact_dot([1.0, 2.0 ** -80], [2.0 ** -80, 1.0])
    rho = abs(Fraction(Ch[0][0]) - C) / (W * U)
    print(f"  N={n_mod:2d}: shifts ({sA[0]}, {sB[0]})  C_hat = {Ch[0][0]!r}  C = 2^-79  rho = {f2(rho)}")
    assert Ch[0][0] == 0.0 and rho == 2 ** 53

print()
print("M3  power-of-two scaling invariance in the model")
rnd = random.Random(20261205)
K = 64
A = [[rnd.gauss(0, 1) for _ in range(K)] for _ in range(3)]
B = [[rnd.gauss(0, 1) for _ in range(K)] for _ in range(3)]
for n_mod in (12, 16):
    Ch, _, _ = fast_model(A, B, n_mod)
    dr = [rnd.randint(-300, 300) for _ in range(3)]
    dc = [rnd.randint(-300, 300) for _ in range(3)]
    A2 = [[math.ldexp(x, d) for x in r] for r, d in zip(A, dr)]
    B2 = [[math.ldexp(y, d) for y in c] for c, d in zip(B, dc)]
    Ch2, _, _ = fast_model(A2, B2, n_mod)
    outer_ok = all(Ch2[i][j] == math.ldexp(Ch[i][j], dr[i] + dc[j]) for i in range(3) for j in range(3))
    o1, _, _ = rho_and_bound(A, B, n_mod)
    o2, _, _ = rho_and_bound(A2, B2, n_mod)
    dk = [rnd.choice((-40, 0, 40)) for _ in range(K)]       # inner scaling a_ik*2^dk, b_kj*2^-dk: C unchanged
    A3 = [[math.ldexp(x, d) for x, d in zip(r, dk)] for r in A]
    B3 = [[math.ldexp(y, -d) for y, d in zip(c, dk)] for c in B]
    o3, _, _ = rho_and_bound(A3, B3, n_mod)
    print(f"  N={n_mod}: outer row/col scaling 2^[-300,300]: C_hat scales exactly: {outer_ok}; "
          f"max rho {f2(o1)} -> {f2(o2)}; inner k-scaling 2^+-40 (same exact C): max rho -> {f2(o3)}")
    assert outer_ok and o1 == o2

print()
print("M4  observed max rho vs rigorous per-entry bound (model), 3 x K x 3 outputs, seeded")
print("    class        N   K     max rho obs   max rho bound   bound/obs   violations")


def gen(cls, rnd, K):
    if cls == "normal":
        return rnd.gauss(0, 1)
    if cls == "nonneg":
        return rnd.random()
    if cls == "below-pow2":                 # adversarial truncation: largest double below a power of two
        return math.ldexp(struct.unpack("<d", struct.pack("<q", 0x3FEFFFFFFFFFFFFF))[0], rnd.randint(-4, 4))
    if cls == "phi4":
        return (rnd.random() - 0.5) * math.exp(4 * rnd.gauss(0, 1))
    raise ValueError(cls)


for cls in ("normal", "nonneg", "below-pow2", "phi4"):
    for n_mod in (12, 16):
        for K in (256, 1024, 4096):
            rnd = random.Random(f"{cls}-{n_mod}-{K}")
            A = [[gen(cls, rnd, K) for _ in range(K)] for _ in range(3)]
            B = [[gen(cls, rnd, K) for _ in range(K)] for _ in range(3)]
            o, b, v = rho_and_bound(A, B, n_mod)
            ratio = float(b / o) if o else float("inf")
            print(f"    {cls:11s} {n_mod:2d} {K:5d}   {float(o):12.4g}   {float(b):12.4g}   {ratio:9.3g}   {v}")
            assert v == 0

ru = resource.getrusage(resource.RUSAGE_SELF)
print()
print(f"self CPU time: process_time {time.process_time()-t0:.2f} s; rusage user {ru.ru_utime:.2f} s sys {ru.ru_stime:.2f} s")
