"""Bit-level predictions for the proposed discriminating hardware experiment (W1 family)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from g8model import *
from g8model import _round_int
import check_claims_lib as L

TWO = Fr(2)


def hexd(x):
    return float(x).hex()


rows = []
cases = [(256, N, D) for N in (12, 16, 20) for D in sorted({0, 8, 24, 52, *L.boundaries(256, N)})]
cases += [(131073, 20, D) for D in (15, 17, 18, 24, 34)]
cases += [(262144, 20, D) for D in (15, 17, 18, 24, 35)]
print('mode      K       N   D   s(row)  t0  t1   C^(i,0)                    rho(i,0)        FAITH CW2 CWG   C^(i,1)')
minmargin = Fr(1)
for K, N, D in cases:
    a = L.astar(D)
    for fast in (True, False):
        if fast:
            sh = L.w1_row_shift_fast(K, D, N)
            svals = {v[0] for v in sh.values()}
            minmargin = min([minmargin] + [min(v[1], v[2]) for v in sh.values()])
            assert len(svals) == 1, ('order-dependent shift', K, N, D, svals)
            s = svals.pop()
            t0 = fast_shift([Fr(1)], N, 'exact_ru')[0]
            # column of K ones: vecnrm = K exactly
            v = Fr(K)
            e = ilog2(v); vf = f32(v / TWO ** e, 'RU')
            mu0 = f32(LOG2P[N] - Fr(e, 2), 'RD'); mu1 = f32(log2f_model(vf) / 2 + U2_FAST, 'RU')
            t1 = floor_with_margin(f32(mu0 - mu1, 'RD'))[0]
        else:
            s, t0, ms, amax = L.w1_shifts_accu(K, D, N)
            minmargin = min(minmargin, ms['below'], ms['above'])
            ufp = extraction_max_ufp(K)
            ah1, aha = ceil_bound(Fr(1), ufp), ceil_bound(a, ufp)
            bmax1 = ah1 * ah1 * (K - 1) + aha * ah1
            t1 = ufp + accu_cor(bmax1, N)[0]
        M = M_of(N)
        X0 = quantize(a, s) * 2 ** t0
        X1 = (K - 1) * 2 ** (s + t1) + quantize(a, s) * 2 ** t1
        assert abs(X0) <= M // 2 and abs(X1) <= M // 2
        c0 = rescale(int_to_double_rn(X0), -(s + t0))
        c1 = rescale(int_to_double_rn(X1), -(s + t1))
        r0 = contracts(a, a, c0, K)
        mode = 'fast' if fast else 'accurate'
        f = lambda b: 'ok ' if b else 'VIO'
        print(f'{mode:9s} {K:6d} {N:3d} {D:3d}  {s:5d} {t0:4d} {t1:3d}   {hexd(c0):26s} {float(r0["rho"]):<14.6g}  {f(r0["FAITH"])}  {f(r0["CW2"])} {f(r0["CWG"])}   {hexd(c1)}')
print('a* = (2^53-1) 2^(-D-52); C(i,0) = a*, C(i,1) = (K-1) + a*; stored int16 shift = -s (sftA), -t (sftB)')
print('min floor margin of every predicted shift:', float(minmargin))
