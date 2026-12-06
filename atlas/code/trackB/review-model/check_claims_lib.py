"""Independent re-derivation of the Track B analytic claims with the g8model."""
import sys, os, random, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from g8model import *
from g8model import _round_int

NS = list(range(12, 21))
KS = [256, 512, 1024, 4096, 8192, 16384, 131072, 131073, 262144]
TWO = Fr(2)


def astar(D):
    return Fr(2**53 - 1, 2**52) * TWO ** (-D)


# ------------------------------------------------------------------ W1 (compressed, exact)
def w1_row_shift_fast(K, D, N):
    """row = [1]*(K-1) + [a*]; several RU accumulation orders; returns set of shifts."""
    a = astar(D)
    cands = set()
    # a* last
    v = f64(a * a + (K - 1), 'RU')
    cands.add(v)
    # a* first: RU(a*^2) then K-1 RU additions of 1, jumping over exact stretches
    w = f64(a * a, 'RU')
    left = K - 1
    while left > 0:
        E = ilog2(w) + 1                       # w in [2^(E-1), 2^E)
        n_exact = (TWO ** E - w).__ceil__() - 1   # additions that stay below 2^E (exact)
        n_exact = max(0, min(n_exact, left))
        w += n_exact
        left -= n_exact
        if left:
            w = f64(w + 1, 'RU')
            left -= 1
    cands.add(w)
    cands.add(f64(a * a + (K - 1), 'RU'))   # RU(exact)
    shifts = {}
    for v in cands:
        # emulate fast_shift on a precomputed vecnrm
        e = ilog2(v)
        vf = f32(v / TWO ** e, 'RU')
        mu0 = f32(LOG2P[N] - Fr(e, 2), 'RD')
        mu1 = f32(log2f_model(vf) / 2 + U2_FAST, 'RU')
        val = f32(mu0 - mu1, 'RD')
        shifts[v] = floor_with_margin(val)
    return shifts


def w1_shifts_accu(K, D, N):
    a = astar(D)
    ufp = extraction_max_ufp(K)
    pre = ufp - 0                      # row max exponent 0 (entries 1, or a* in [1,2) at D=0)
    ah1 = ceil_bound(Fr(1), pre)
    aha = ceil_bound(a, pre)
    bh1 = ceil_bound(Fr(1), ufp)       # every B column has max 1 -> pre_B = ufp
    amax_row = ah1 * bh1 * (K - 1) + aha * bh1     # columns j >= 1
    amax_row = max(amax_row, aha * bh1)            # column 0
    bmax_col0 = aha * bh1
    cs, ms = accu_cor(amax_row, N)
    ct, mt = accu_cor(bmax_col0, N)
    return pre + cs, ufp + ct, ms, amax_row


def w1_entry(K, D, N, s, t0):
    a = astar(D)
    X = quantize(a, s) * quantize(Fr(1), t0)
    M = M_of(N)
    assert abs(X) <= M // 2, 'W1 entry would wrap'
    Ch = rescale(int_to_double_rn(crt_centered(X, N)), -(s + t0))
    return contracts(a, a, Ch, K), s


def w1_fast(K, D, N):
    sh = w1_row_shift_fast(K, D, N)
    s_vals = {v[0] for v in sh.values()}
    # column 0 of B: single 1 -> vecnrm = 1
    t0, _ = fast_shift([Fr(1)], N, 'exact_ru')
    res = [w1_entry(K, D, N, s, t0) for s in sorted(s_vals)]
    minmargin = min(min(v[1], v[2]) for v in sh.values())
    return res, minmargin


def w1_accu(K, D, N):
    s, t0, ms, amax = w1_shifts_accu(K, D, N)
    return [w1_entry(K, D, N, s, t0)], min(ms['below'], ms['above'])




def boundaries(K, N):
    """W1 D_fail values (fast mode) for FAITH, CW2, CWG and the last exact D."""
    out = set()
    prev = None
    for D in range(0, 53):
        res, _ = w1_fast(K, D, N)
        r = res[0][0]
        key = (r['FAITH'], r['CW2'], r['CWG'])
        if prev is not None and key != prev:
            out.add(D); out.add(D - 1)
        prev = key
    return out
