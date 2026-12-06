"""Native FP64 (CPU binary64, RN, recursive order) witnesses inside D_S for FAITH and CW2,
and a subnormal intermediate inside D_S (gradual underflow needed by Proposition N)."""
from fractions import Fraction as Fr
import math
u = Fr(1, 2**53)
# FAITH witness: row [1, x, -1], x = 2^-52 (1 + 2^-52): spread 52; column of ones
x = math.ldexp(1 + 2**-52, -52)
a = [1.0, x, -1.0]
acc = 0.0
for v in a: acc = acc + v
C = sum(Fr(v) for v in a); S = sum(abs(Fr(v)) for v in a)
print('FAITH witness: C exact representable:', float(C) == C, ' native:', acc.hex(), ' exact:', float(C).hex(),
      ' rho=', float(abs(C - Fr(acc)) / (u * S)))
# CW2 witness: row [1, y, ..., y] (K terms), y = 1.5 * 2^-52 (exponent -52, spread 52)
for K in (256, 4096):
    y = 1.5 * 2**-52
    acc = 0.0
    for l in range(K):
        acc = math.fma(1.0 if l == 0 else y, 1.0, acc)
    C = 1 + (K - 1) * Fr(y); S = C
    rho = abs(C - Fr(acc)) / (u * S)
    print(f'CW2 witness K={K}: rho = {float(rho):.4f}  (CW2 needs <= 2; CWG threshold ~{K})')
# subnormal intermediate inside D_S (spread 0, |entries| >= 2^-480)
a1 = math.ldexp(1 + 2**-52, -480); b1 = a1
a2 = -math.ldexp(1 + 2**-51, -480); b2 = math.ldexp(1.0, -480)
p = a2 * b2
r = math.fma(a1, b1, p)
print('subnormal partial sum: fma result', r.hex(), ' exact', float(Fr(a1)*Fr(b1) + Fr(a2)*Fr(b2)).hex(),
      ' subnormal:', 0 < abs(r) < 2**-1022)
print('max S in D_S: K*2^960 with K=2^18+1 ->', math.log2((2**18 + 1)) + 960, '< 1024')
