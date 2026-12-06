#!/usr/bin/env python3
"""Track B accuracy protocol: small exact checks of the analytic statements of section (c) and of the
upward-rounded max_ratio rule of section (e).  Stdlib only, exact rational arithmetic, deterministic.

Usage:  python3 -I verify_analytic.py > ../out/verify_analytic.out

V1  Theorem 1 (any per-row/per-column power-of-two scaling, any rounding to an integer, symmetric CRT mod M):
    on W2(delta) = A [[1, 2^-delta],[0, 1]], B [[0, 1],[1, 0]], min over all shifts of
    max(relerr_00, relerr_01) >= 1/2 (rho >= 2^52) iff 2^delta > floor(M/2); below the threshold some shifts
    make both entries exact.  Brute force over shifts in a range that covers every useful shift.
V2  Lemma A (per-entry bound for truncation + exact integer product + one RN), on random small instances with
    the GEMMul8 fast-mode shift rule modelled exactly:  rho_ij <= |C|/S + (1+u)(q_i + q'_j),
    q_i = max(0, 2^(53 - s_i - e_min(i)) - 2).  Also checks C^ = RN(C) whenever q_i = q'_j = 0.
V3  Witness W1(D): rho_W = (2^L - 1) 2^53 / (2^53 - 1) with L = 52 + D - s (0 < L <= 53), = 2^53 when L > 53.
V4  max_ratio written as RU(rho) in binary64:  ceil_log2(float(repr(RU(rho)))) (the frozen evaluator's frexp
    rule) equals the exact ceil(log2 rho); the same with RN(rho) does not always.
"""
import math
import random
import resource
import struct
from fractions import Fraction

U = Fraction(1, 2 ** 53)


# ------------------------------------------------------------------ binary64 helpers (exact)
def rn64(x):
    """round a Fraction to nearest binary64 (ties to even), normal and subnormal range; returns Fraction."""
    if x == 0:
        return Fraction(0)
    s = -1 if x < 0 else 1
    a = abs(x)
    e = a.numerator.bit_length() - a.denominator.bit_length()
    if Fraction(2) ** e > a:
        e -= 1
    e = max(e, -1022)
    q = e - 52                                 # lsb exponent
    scaled = a / (Fraction(2) ** q)
    n = scaled.numerator // scaled.denominator
    r = scaled - n
    if r > Fraction(1, 2) or (r == Fraction(1, 2) and n % 2 == 1):
        n += 1
    return s * Fraction(n) * Fraction(2) ** q


def ru64(x):
    """round a positive Fraction upward to binary64 (normal range)."""
    a = x
    e = a.numerator.bit_length() - a.denominator.bit_length()
    if Fraction(2) ** e > a:
        e -= 1
    q = e - 52
    scaled = a / (Fraction(2) ** q)
    n = -((-scaled.numerator) // scaled.denominator)
    return Fraction(n) * Fraction(2) ** q


def ceil_log2_exact(x):
    """smallest integer e with 2^e >= x, x > 0 Fraction"""
    e = x.numerator.bit_length() - x.denominator.bit_length()
    while Fraction(2) ** e < x:
        e += 1
    while Fraction(2) ** (e - 1) >= x:
        e -= 1
    return e


def ceil_log2_evaluator(xf):
    """the frozen evaluator's ceil_log2 (Q1P/evaluator/atlas_pilot_evaluator_v2.py, def ceil_log2)"""
    m, e = math.frexp(xf)
    return e - 1 if m == 0.5 else e


def to_float(fr):
    f = float(fr)
    assert Fraction(f) == fr
    return f


# ------------------------------------------------------------------ V1
def centered(x, M):
    a = x % M
    return a if a <= M // 2 else a - M


def rounders():
    def trunc(fr):
        return fr.numerator // fr.denominator if fr >= 0 else -((-fr.numerator) // fr.denominator)

    def floor_(fr):
        return fr.numerator // fr.denominator

    def ceil_(fr):
        return -((-fr.numerator) // fr.denominator)

    def rne(fr):
        n = fr.numerator // fr.denominator
        r = fr - n
        if r > Fraction(1, 2) or (r == Fraction(1, 2) and n % 2 == 1):
            n += 1
        return n
    return {"trunc": trunc, "floor": floor_, "ceil": ceil_, "rne": rne}


def v1():
    print("V1  Theorem 1 brute force (W2(delta), symmetric CRT as in crt_tree.hpp centered_double)")
    R = rounders()
    ok = True
    for M in (105, 1001, 65280, 65280 * 253):       # 3*5*7, 7*11*13, 256*255, 256*255*253 (first GEMMul8 moduli)
        thr = (M // 2).bit_length()                  # smallest delta with 2^delta > floor(M/2)
        lm = M.bit_length()
        for delta in range(1, thr + 3):
            eps = Fraction(1, 2 ** delta)
            worst_by_rounding = {}
            for name, rd in R.items():
                best = None
                for s0 in range(-3, delta + lm + 4):
                    a00, a01 = rd(Fraction(2) ** s0), rd(eps * Fraction(2) ** s0)
                    e00 = e01 = None
                    for t in range(-3, lm + 4):
                        b = rd(Fraction(2) ** t)               # B entries 1 -> R(2^t); B entries 0 -> 0
                        # entry (0,0) = a00*B00 + a01*B10 = a00*0 + a01*b ; entry (0,1) = a00*b + a01*0
                        c00 = Fraction(centered(a01 * b, M)) / Fraction(2) ** (s0 + t)
                        c01 = Fraction(centered(a00 * b, M)) / Fraction(2) ** (s0 + t)
                        r00 = abs(c00 - eps) / eps
                        r01 = abs(c01 - 1)
                        e00 = r00 if e00 is None else min(e00, r00)
                        e01 = r01 if e01 is None else min(e01, r01)
                    val = max(e00, e01)
                    best = val if best is None else min(best, val)
                worst_by_rounding[name] = best
            # the theorem is claimed for roundings that send [0, 1/2) to 0 (trunc = GEMMul8, floor, rne);
            # upward rounding keeps a 1 for any tiny entry and can exploit modular wrap-around: reported only
            loses = all(v >= Fraction(1, 2) for k, v in worst_by_rounding.items() if k != "ceil")
            exact = all(v == 0 for v in worst_by_rounding.values())
            expect_loss = 2 ** delta > M // 2
            if expect_loss and not loses:
                ok = False
            if not expect_loss and not exact:
                ok = False
            if delta in (thr - 1, thr):
                print(f"   M={M:>10d} delta={delta:3d}: 2^delta > floor(M/2): {expect_loss}; "
                      f"min over shifts of max rel. error: "
                      + ", ".join(f"{k} {float(v):.3g}" for k, v in worst_by_rounding.items()))
    print(f"   V1 {'PASS' if ok else 'FAIL'}: for trunc, floor and rne, loss (rel. error >= 1/2, rho >= 2^52) exactly "
          f"when 2^delta > floor(M/2); otherwise exact for some shifts (all four roundings).  Upward rounding (ceil) "
          f"is NOT covered: its minima above show wrap-around coincidences can defeat this witness.")
    return ok


# ------------------------------------------------------------------ fast-mode model
def ilogb(fr):
    a = abs(fr)
    e = a.numerator.bit_length() - a.denominator.bit_length()
    if Fraction(2) ** e > a:
        e -= 1
    return e


def fast_shift(vec, log2P):
    """model of fast/calc_sft.hpp: s = floor(log2P - 0.5 log2 ||vec||_2^2) (the device's directed roundings can
    only lower s, by at most one, near an integer; the model ignores that)."""
    nrm = sum(x * x for x in vec)
    if nrm == 0:
        return 0
    return math.floor(log2P - 0.5 * math.log2(float(nrm)))


def trunc_scale(x, s):
    y = x * Fraction(2) ** s
    n = y.numerator // y.denominator if y >= 0 else -((-y.numerator) // y.denominator)
    return n


def gemmul8_model(A, B, log2P):
    m, k, n = len(A), len(A[0]), len(B[0])
    sA = [fast_shift(A[i], log2P) for i in range(m)]
    sB = [fast_shift([B[l][j] for l in range(k)], log2P) for j in range(n)]
    Ai = [[trunc_scale(A[i][l], sA[i]) for l in range(k)] for i in range(m)]
    Bi = [[trunc_scale(B[l][j], sB[j]) for j in range(n)] for l in range(k)]
    out = [[rn64(Fraction(sum(Ai[i][l] * Bi[l][j] for l in range(k))) / Fraction(2) ** (sA[i] + sB[j]))
            for j in range(n)] for i in range(m)]
    return out, sA, sB


def rand_entry(rng, spread, zero_p):
    if rng.random() < zero_p:
        return Fraction(0)
    m = (1 << 52) | rng.getrandbits(52)
    e = rng.randint(-(spread // 2), spread - spread // 2) if spread else 0
    s = -1 if rng.getrandbits(1) else 1
    return s * Fraction(m) * Fraction(2) ** (e - 52)


def q_of(vec, s):
    nz = [x for x in vec if x != 0]
    if not nz:
        return 0
    emin = min(ilogb(x) for x in nz)
    return max(0, 2 ** (53 - s - emin) - 2)


def v2():
    print("V2  Lemma A on random instances (fast-mode shift model; exact arithmetic)")
    rng = random.Random(20261205)
    ok = True
    n_ent = n_exact = worst = 0
    worst_ratio = Fraction(0)
    for log2P in (20.5, 46.90170, 62.18782, 77.18568):
        for K in (16, 64):
            for spread in (0, 8, 24):
                for zero_p in (0.0, 0.3):
                    for rep in range(3):
                        A = [[rand_entry(rng, spread, zero_p) for _ in range(K)] for _ in range(4)]
                        B = [[rand_entry(rng, spread, zero_p) for _ in range(4)] for _ in range(K)]
                        Ch, sA, sB = gemmul8_model(A, B, log2P)
                        for i in range(4):
                            for j in range(4):
                                C = sum(A[i][l] * B[l][j] for l in range(K))
                                S = sum(abs(A[i][l] * B[l][j]) for l in range(K))
                                if S == 0:
                                    if Ch[i][j] != 0:
                                        ok = False
                                    continue
                                n_ent += 1
                                rho = abs(C - Ch[i][j]) / (U * S)
                                qi = q_of(A[i], sA[i])
                                qj = q_of([B[l][j] for l in range(K)], sB[j])
                                bound = abs(C) / S + (1 + U) * (qi + qj)
                                if rho > bound:
                                    ok = False
                                if bound > 0:
                                    worst_ratio = max(worst_ratio, rho / bound)
                                if qi == 0 and qj == 0:
                                    n_exact += 1
                                    if Ch[i][j] != rn64(C):
                                        ok = False
    print(f"   {n_ent} entries with S > 0; {n_exact} in the exact regime (q = 0), all equal to RN(C): "
          f"{'yes' if ok else 'NO'}; max rho/bound = {float(worst_ratio):.4f}")
    print(f"   V2 {'PASS' if ok else 'FAIL'}")
    return ok


def v3():
    print("V3  Witness W1(D): one row [1 x (K-1), a*], a* = (2^53 - 1) 2^(-D-52); B column e_k0")
    ok = True
    for log2P in (46.90170, 62.18782, 77.18568):
        for K in (16, 256):
            for D in (0, 1, 5, 8, 12, 20, 24, 30, 40, 52):
                astar = Fraction(2 ** 53 - 1) * Fraction(2) ** (-D - 52)
                row = [Fraction(1)] * (K - 1) + [astar]
                col = [Fraction(0)] * (K - 1) + [Fraction(1)]
                Ch, sA, sB = gemmul8_model([row], [[c] for c in col], log2P)
                C = astar
                rho = abs(C - Ch[0][0]) / (U * C)
                s = sA[0]
                L = 52 + D - s
                if L <= 0:
                    pred = Fraction(0)
                elif L <= 53:
                    pred = Fraction(2 ** L - 1) * 2 ** 53 / (2 ** 53 - 1)
                else:
                    pred = Fraction(2 ** 53)
                sw_bound = math.floor(log2P - 0.5 * math.log2(K - 1))
                if rho != pred or s > sw_bound:
                    ok = False
                    print(f"   MISMATCH log2P={log2P} K={K} D={D}: s={s} (bound {sw_bound}) rho={float(rho)} "
                          f"pred={float(pred)}")
    print(f"   V3 {'PASS' if ok else 'FAIL'}: rho_W matches (2^L - 1) 2^53/(2^53 - 1), L = 52 + D - s, and "
          f"s <= floor(log2P - 0.5 log2(K - 1)) in every case")
    return ok


def v4():
    print("V4  max_ratio rounding: evaluator ceil_log2 on repr(RU(rho)) vs exact ceil(log2 rho)")
    rng = random.Random(7)
    bad_ru = bad_rn = 0
    total = 0
    for _ in range(20000):
        e = rng.randint(-60, 60)
        # rho just above / at / below a power of two, and generic
        kind = rng.randint(0, 3)
        if kind == 0:
            rho = Fraction(2) ** e * (1 + Fraction(1, 2 ** rng.randint(53, 120)))
        elif kind == 1:
            rho = Fraction(2) ** e
        elif kind == 2:
            rho = Fraction(2) ** e * (1 - Fraction(1, 2 ** rng.randint(54, 120)))
        else:
            rho = Fraction(rng.getrandbits(90) + 1, rng.getrandbits(70) + 1)
        exact = ceil_log2_exact(rho)
        ru = to_float(ru64(rho))
        rn = to_float(rn64(rho))
        if ceil_log2_evaluator(float(repr(ru))) != exact:
            bad_ru += 1
        if ceil_log2_evaluator(float(repr(rn))) != exact:
            bad_rn += 1
        total += 1
    ok = bad_ru == 0 and bad_rn > 0
    print(f"   {total} values: RU mismatches {bad_ru}; RN mismatches {bad_rn} (RN is not safe, RU is)")
    print(f"   V4 {'PASS' if ok else 'FAIL'}")
    return ok


def main():
    res = [v1(), v2(), v3(), v4()]
    ru = resource.getrusage(resource.RUSAGE_SELF)
    print(f"\nALL {'PASS' if all(res) else 'FAIL'}")
    print(f"CPU: user {ru.ru_utime:.3f} s, sys {ru.ru_stime:.3f} s")


if __name__ == "__main__":
    main()
