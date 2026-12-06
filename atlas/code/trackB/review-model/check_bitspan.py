"""Hypothesis H-B (separate from the frozen contract): bit-span <= sigma(N,K) => C^ = RN(C)."""
import sys, os, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from g8model import *
random.seed(11)
TWO = Fr(2)
SIG = {(20, 256): 72, (18, 256): 64, (16, 256): 57, (14, 256): 49, (12, 256): 41}

def rand_p(prec, emax, spread):
    m = random.randrange(2**(prec - 1), 2**prec)
    e = random.randint(emax - spread, emax)
    return (1 if random.random() < .5 else -1) * Fr(m, 2**(prec - 1)) * TWO ** e

def bitspan(vec):
    nz = [x for x in vec if x != 0]
    if not nz: return 0
    emax = max(ilog2(x) for x in nz)
    def nu(x):
        x = abs(x); k = 0
        # exponent of least significant set bit
        num, den = x.numerator, x.denominator
        e = -(den.bit_length() - 1)
        while num % 2 == 0: num //= 2; e += 1
        return e
    return emax - min(nu(x) for x in nz)

tot = bad = 0
for (N, K), sig in SIG.items():
    for prec, label in ((24, 'fp32-origin'), (8, 'bf16-origin'), (53, 'full fp64')):
        spread = sig - (prec - 1)
        if spread < 0:
            continue
        for trial in range(2):
            emA, emB = random.choice([-400, 0, 400]), random.choice([-400, 0, 400])
            A = [[rand_p(prec, emA, spread) if random.random() > .1 else Fr(0) for _ in range(K)] for _ in range(2)]
            B = [[rand_p(prec, emB, spread) if random.random() > .1 else Fr(0) for _ in range(2)] for _ in range(K)]
            assert max(bitspan(r) for r in A) <= sig
            assert max(bitspan([B[l][j] for l in range(K)]) for j in range(2)) <= sig
            for fast in (True, False):
                Ch, _ = gemm(A, B, N, fast)
                for i in range(2):
                    for j in range(2):
                        C, S = reference(A, B, i, j)
                        tot += 1
                        if Ch[i][j] != f64(C, 'RN'):
                            bad += 1
                            print('MISMATCH', N, K, label, fast)
        print(f'N={N} K={K} sigma={sig} {label}: spread {spread} tested')
# integer-valued data: |x| < 2^(sigma+1) is the bit-span bound; FP64 needs |x| < 2^53
for N in (16, 20):
    K = 256
    A = [[Fr(random.randint(-(2**52), 2**52)) for _ in range(K)] for _ in range(2)]
    B = [[Fr(random.randint(-(2**52), 2**52)) for _ in range(2)] for _ in range(K)]
    for fast in (True, False):
        Ch, _ = gemm(A, B, N, fast)
        for i in range(2):
            for j in range(2):
                C, S = reference(A, B, i, j); tot += 1
                bad += Ch[i][j] != f64(C, 'RN')
print(f'entries {tot}, not RN(C): {bad}')
