#!/usr/bin/env python3
"""Track B accuracy protocol, section (c): a-priori thresholds for GEMMul8 (INT8 backend, real, pinned revision).

Stdlib only, deterministic, no input files.  Usage:  python3 -I analytic_thresholds.py > ../out/analytic_thresholds.out

Constants are copied from the pinned GEMMul8 source (src/oz2/common/table.hpp):
  moduli<INT8, idx, real>  (lines 17-36) and  log2P<INT8, N, real>  (lines 293-311, hex float literals).

Quantities (protocol section c; D = exponent spread of a row of A or a column of B, an integer):
  sigma(N,K)  = floor(log2P_N - 0.5*log2(K) - 1 - 2^-16)      lower bound on s_i + e_max(i), both modes
  sW(N,K)     = floor(log2P_N - 0.5*log2(K-1))               upper bound on the witness-row shift, both modes
  exact regime:   D <= sigma - 52          =>  C^ = RN(C) for every entry (meets F, U2 and G)
  upper bound:    rho <= 1 + 2(1+u) * max(0, 2^(53 - sigma + D) - 2)
  witness bound:  rho_W >= min(2^L - 1, 2^53), L = 52 + D - sW   (witness W1(D) of the protocol)
  Theorem 1:      for any shifts, max(rho_00, rho_01) >= 2^52 on witness W2(delta) when 2^delta > (M_N - 1)/2
Contracts:  U2: rho <= 2;  G: rho <= K/(1 - K u), u = 2^-53.  F (faithful) is implied by the exact regime only.
"""
import math
import resource
from fractions import Fraction

MODULI = [256, 255, 253, 251, 247, 241, 239, 233, 229, 227, 223, 217, 211, 199, 197, 193, 191, 181, 179, 173]
LOG2P_HEX = {12: "0x1.7736ae0000000p+5", 13: "0x1.9619160000000p+5", 14: "0x1.b4a4fe0000000p+5",
             15: "0x1.d321f80000000p+5", 16: "0x1.f180a60000000p+5", 17: "0x1.07e7f80000000p+6",
             18: "0x1.16e7e20000000p+6", 19: "0x1.25df9a0000000p+6", 20: "0x1.34be220000000p+6"}
KS = [256, 512, 1024, 4096, 8192, 16384, 131072, 131073, 262144]
U = Fraction(1, 2 ** 53)


def floor_checked(x, what):
    f = math.floor(x)
    if min(x - f, f + 1 - x) < 1e-6:
        raise SystemExit(f"floor of {what} = {x!r} is within 1e-6 of an integer: decide with exact arithmetic")
    return f


def M_of(N):
    m = 1
    for p in MODULI[:N]:
        m *= p
    return m


def T_G(K):
    return Fraction(K) / (1 - K * U)


def rho_upper(N, K, D, sigma):
    q = max(0, 2 ** (53 - sigma + D) - 2)
    return 1 + 2 * (1 + U) * q


def rho_witness(N, K, D, sW):
    L = 52 + D - sW
    if L <= 0:
        return Fraction(0)           # witness entry exact: no information
    return Fraction(min(2 ** L - 1, 2 ** 53))


def thresholds(N, K, T):
    """largest D with proven MEET (upper bound <= T) and smallest D with proven FAIL (witness > T), D in 0..200"""
    l2p = float.fromhex(LOG2P_HEX[N])
    sigma = floor_checked(l2p - 0.5 * math.log2(K) - 1 - 2 ** -16, f"sigma(N={N},K={K})")
    sW = floor_checked(l2p - 0.5 * math.log2(K - 1), f"sW(N={N},K={K})")
    meet = [D for D in range(0, 201) if rho_upper(N, K, D, sigma) <= T]
    fail = [D for D in range(0, 201) if rho_witness(N, K, D, sW) > T]
    d_meet = max(meet) if meet else None
    d_fail = min(fail) if fail else None
    # sanity: the two sets must be separated (a proven MEET can never coexist with a proven FAIL)
    if d_meet is not None and d_fail is not None and d_meet >= d_fail:
        raise SystemExit(f"inconsistent bounds N={N} K={K} T={T}: meet<= {d_meet}, fail>= {d_fail}")
    return sigma, sW, d_meet, d_fail


def fmt(x):
    return "none" if x is None else str(x)


def main():
    print("GEMMul8 INT8 real, pinned revision: moduli product and log2P")
    print(" N   log2(M_N)    log2P_N (table.hpp)   2*log2P+1 (check ~ log2 M)   Theorem-1 delta_min = floor(log2((M-1)/2))+1")
    for N in range(12, 21):
        M = M_of(N)
        l2p = float.fromhex(LOG2P_HEX[N])
        dmin = ((M - 1) // 2).bit_length()          # smallest delta with 2^delta > (M-1)/2
        assert 2 ** dmin > (M - 1) // 2 and 2 ** (dmin - 1) <= (M - 1) // 2
        # P^2 <= (M-1)/2 check (CRT exactness of fast-mode scaling, Cauchy-Schwarz)
        assert 2 * l2p <= math.log2(M - 1) - 1 + 1e-12
        print(f"{N:2d}   {math.log2(M):9.4f}    {l2p:9.5f}             {2 * l2p + 1:9.4f}                    {dmin}")
    print()
    for name, Tfun in (("U2 (rho <= 2)", lambda K: Fraction(2)), ("G (rho <= K/(1-Ku))", T_G)):
        print(f"Contract {name}: per (N, K): sigma, sW, D_meet = largest exponent spread with PROVEN MEET, "
              f"D_fail = smallest spread with PROVEN FAIL (witness W1).  Spreads strictly between are OPEN.")
        print("  N  " + "".join(f"{K:>16d}" for K in KS))
        for N in range(12, 21):
            row = []
            for K in KS:
                sigma, sW, dm, df = thresholds(N, K, Tfun(K))
                row.append(f"{fmt(dm):>5s}/{fmt(df):<5s}[{sigma},{sW}]")
            print(f" {N:2d}  " + "".join(f"{c:>16s}" for c in row))
        print("  cell = D_meet/D_fail[sigma,sW]")
        print()
    print("Exact regime (C^ = RN(C), meets F, U2 and G):  D <= sigma - 52")
    print("  N  " + "".join(f"{K:>9d}" for K in KS))
    for N in range(12, 21):
        cells = []
        for K in KS:
            sigma = thresholds(N, K, Fraction(2))[0]
            cells.append(str(sigma - 52) if sigma - 52 >= 0 else "none")
        print(f" {N:2d}  " + "".join(f"{c:>9s}" for c in cells))
    print()
    print("Supported-domain strata of the protocol (D <= 0, 8, 24, 52): status per (N, K) for U2 and G")
    print("  M = PROVEN MEET for every input of the stratum; F = PROVEN FAIL (witness W1 lies in the stratum); "
          "O = OPEN (empirical)")
    for name, Tfun in (("U2", lambda K: Fraction(2)), ("G", T_G)):
        for d in (0, 8, 24, 52):
            print(f"  {name} D<={d:2d}: ", end="")
            out = []
            for N in range(12, 21):
                s = ""
                for K in KS:
                    _, _, dm, df = thresholds(N, K, Tfun(K))
                    if dm is not None and d <= dm:
                        s += "M"
                    elif df is not None and d >= df:
                        s += "F"
                    else:
                        s += "O"
                out.append(f"N{N}:{s}")
            print(" ".join(out))
    print("  (letters in K order: " + ",".join(str(k) for k in KS) + ")")
    ru = resource.getrusage(resource.RUSAGE_SELF)
    print(f"\nCPU: user {ru.ru_utime:.3f} s, sys {ru.ru_stime:.3f} s")


if __name__ == "__main__":
    main()
