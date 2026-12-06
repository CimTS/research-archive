"""Sanity tests of the independent model (run: python3 -I test_model.py from this dir via path)."""
import random, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from g8model import *

random.seed(20261205)
fails = 0


def check(cond, msg):
    global fails
    if not cond:
        fails += 1
        print('FAIL', msg)


# T1: log2P table equals RD_float(log2(M-1)/2 - 1/2) (table.hpp:288 comment)
for N in range(2, 21):
    v = dec_to_fr(log2_exact_dec(M_of(N) - 1)) / 2 - Fr(1, 2)
    check(f32(v, 'RD') == LOG2P[N], f'log2P N={N}')
    # CRT headroom: 2^(2 log2P) <= (M-1)/2
    check(Fr(2) ** int(2 * LOG2P[N]) <= Fr(M_of(N) - 1, 2), f'headroom N={N}')
print('T1 log2P table and headroom: checked N=2..20')

# T2: rounding helper sanity
check(f64(Fr(1) + Fr(1, 2**53), 'RN') == 1, 'tie to even down')
check(f64(Fr(1) + Fr(3, 2**53), 'RN') == 1 + Fr(2, 2**52), 'tie to even up')
check(f64(Fr(1, 2**1075), 'RN') == 0, 'subnormal tie to zero')
check(f64(Fr(3, 2**1076), 'RN') == Fr(1, 2**1074), 'subnormal round up')
check(ilog2(Fr(1)) == 0 and ilog2(Fr(2) - Fr(1, 2**52)) == 0 and ilog2(Fr(1, 3)) == -2, 'ilog2')
print('T2 rounding helpers: ok')


def rand_double(e_lo, e_hi, zero_p=0.0):
    if random.random() < zero_p:
        return Fr(0)
    m = random.randrange(2**52, 2**53)
    e = random.randint(e_lo, e_hi)
    return (1 if random.random() < .5 else -1) * Fr(m, 2**52) * Fr(2) ** e


# T3: small integer inputs -> exact (no truncation possible for N=20), both modes
for trial in range(20):
    m, k, n = 3, 16, 3
    A = [[Fr(random.randint(-3, 3)) for _ in range(k)] for _ in range(m)]
    B = [[Fr(random.randint(-3, 3)) for _ in range(n)] for _ in range(k)]
    for fast in (True, False):
        Ch, info = gemm(A, B, 20, fast)
        for i in range(m):
            for j in range(n):
                C, S = reference(A, B, i, j)
                check(Ch[i][j] == C, f'T3 exact small ints fast={fast}')
        check(info['wraps'] == 0, 'T3 no wrap')
print('T3 small-integer inputs exact (N=20, both modes): checked 20 x 2')

# T4: random spread-limited data: CRT never wraps, bound <= (M-1)/2 (both modes),
#     and the Lemma-A bound rho <= |C|/S + (1+u)(q_i + q'_j) holds
worst = Fr(0)
for trial in range(60):
    N = random.choice([12, 14, 16, 18, 20])
    D = random.choice([0, 4, 8, 24, 52])
    m, k, n = 3, random.choice([16, 64]), 3
    A = [[rand_double(-D // 2, D - D // 2, 0.2) for _ in range(k)] for _ in range(m)]
    B = [[rand_double(-D // 2, D - D // 2, 0.2) for _ in range(n)] for _ in range(k)]
    for fast in (True, False):
        Ch, info = gemm(A, B, N, fast)
        check(info['wraps'] == 0, 'T4 wrap')
        check(info['crt_margin'] <= 1, 'T4 CRT bound')
        worst = max(worst, info['crt_margin'])
        for i in range(m):
            emin_i = min((ilog2(a) for a in A[i] if a != 0), default=None)
            qi = 0 if emin_i is None else max(0, 2 ** (53 - info['s'][i] - emin_i) - 2)
            for j in range(n):
                col = [B[l][j] for l in range(k)]
                emin_j = min((ilog2(b) for b in col if b != 0), default=None)
                qj = 0 if emin_j is None else max(0, 2 ** (53 - info['t'][j] - emin_j) - 2)
                C, S = reference(A, B, i, j)
                r = contracts(C, S, Ch[i][j], k)
                if S > 0:
                    check(r['rho'] <= abs(C) / S + (1 + U) * (qi + qj), 'T4 Lemma A bound')
                    if qi == 0 and qj == 0:
                        check(r['RN'], 'T4 q=0 -> RN(C)')
                else:
                    check(Ch[i][j] == 0, 'T4 zero')
print(f'T4 random D_S-like inputs (60 x 2 modes): CRT never wrapped; max sum|A\'B\'|/((M-1)/2) = {float(worst):.3g}')

# T5: CRT wrap arithmetic: force a product beyond floor(M/2)
N = 12
M = M_of(N)
X = M // 2 + 1
check(crt_centered(X, N) == X - M, 'T5 wrap negative')
check(crt_centered(M // 2, N) == M // 2, 'T5 top positive')
check(crt_centered(-(M // 2 - 1), N) == -(M // 2 - 1), 'T5 bottom negative')
print('T5 CRT centring convention: ok')

print('FAILURES:', fails)
sys.exit(1 if fails else 0)
