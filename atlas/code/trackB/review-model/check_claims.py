"""Independent re-derivation of the Track B analytic claims with the g8model."""
import sys, os, random, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from g8model import *
from g8model import _round_int

t0 = time.process_time()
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


print('== W1 cross-check of compressed W1 against full gemm() model (K=256, m=2, n=3) ==')
for N in (12, 16, 20):
    for D in (0, 8, 24, 52):
        K = 256
        a = astar(D)
        A = [[Fr(1)] * (K - 1) + [a] for _ in range(2)]
        B = [[Fr(1) if (j > 0 or l == K - 1) else Fr(0) for j in range(3)] for l in range(K)]
        for fast in (True, False):
            Ch, info = gemm(A, B, N, fast)
            r_full = contracts(a, a, Ch[0][0], K)
            r_c = (w1_fast(K, D, N) if fast else w1_accu(K, D, N))[0][0][0]
            assert r_full['rho'] == r_c['rho'], (N, D, fast)
print('   compressed == full model in all 24 cases')

# ------------------------------------------------------------------ W1 sweep
print('\n== W1(D) sweep: smallest D in 0..52 at which W1 violates each contract; monotone check ==')
print('   cell = FAITH/CW2/CWG D_fail ; s (row shift) at D=52 ; min floor margin of the row shift')
table = {}
lowmargin = []
for fast in (True, False):
    mode = 'fast' if fast else 'accurate'
    print(f'-- mode {mode}')
    print('  N ' + ''.join(f'{K:>16}' for K in KS))
    for N in NS:
        line = f' {N:2d} '
        for K in KS:
            first = {'FAITH': None, 'CW2': None, 'CWG': None}
            viol = {c: [] for c in first}
            mm = Fr(1)
            for D in range(0, 53):
                res, margin = (w1_fast if fast else w1_accu)(K, D, N)
                mm = min(mm, margin)
                for c in first:
                    v = all(not r[c] for r, s in res)        # violated for every candidate order
                    viol[c].append(v)
                    if v and first[c] is None:
                        first[c] = D
            for c in first:
                d = first[c]
                if d is not None:
                    assert all(viol[c][d:]), ('non-monotone', mode, N, K, c)
            table[(mode, N, K)] = first
            if mm < Fr(1, 2**16):
                lowmargin.append((mode, N, K, float(mm)))
            f = lambda x: '-' if x is None else str(x)
            line += f'{f(first["FAITH"]):>6}/{f(first["CW2"]):>3}/{f(first["CWG"]):>3}  '
        print(line)
print('   W1 shift floor margins below 2^-16 (decision could depend on __log2f error):', lowmargin or 'none')

# ------------------------------------------------------------------ sigma (lower bound on s + e_max)
print('\n== sigma(N,K): exact model minimum of s + e_max over rows with <= K nonzeros ==')


def sigma_fast_exact(N, K, emax):
    # worst case vecnrm = K * 2^(2 emax + 2)  (RU partial sums never exceed it)
    v = Fr(K) * TWO ** (2 * emax + 2)
    e = ilog2(v)
    vf = f32(v / TWO ** e, 'RU')
    mu0 = f32(LOG2P[N] - Fr(e, 2), 'RD')
    mu1 = f32(log2f_model(vf) / 2 + U2_FAST, 'RU')
    val = f32(mu0 - mu1, 'RD')
    return floor_with_margin(val)[0] + emax, val


def sigma_accu_exact(N, K):
    ufp = extraction_max_ufp(K)
    amax = K * (2 ** (ufp + 1)) ** 2
    c, m = accu_cor(amax, N)
    return ufp + c, m


def sigma_protocol(N, K):
    v = LOG2P[N] - dec_to_fr(log2_exact_dec(K)) / 2 - 1 - Fr(1, 2**16)
    return v.numerator // v.denominator


sig = {}
issues = []
print('  N  K       sigma_prot  sigma_fast(min over e_max in [-480,479])  argmin e_max  sigma_accu  frac(log2P-0.5log2K)')
for N in NS:
    for K in KS:
        sp = sigma_protocol(N, K)
        fmin, arg = None, None
        for emax in range(-480, 480):
            s_, _ = sigma_fast_exact(N, K, emax)
            if fmin is None or s_ < fmin:
                fmin, arg = s_, emax
        sa, _ = sigma_accu_exact(N, K)
        fr = LOG2P[N] - dec_to_fr(log2_exact_dec(K)) / 2
        fr = fr - (fr.numerator // fr.denominator)
        sig[(N, K)] = (sp, fmin, sa)
        flag = '' if (fmin >= sp and sa >= sp) else '   <-- protocol sigma too large'
        if flag:
            issues.append((N, K, sp, fmin, sa))
        print(f' {N:2d} {K:7d}  {sp:6d}      {fmin:6d}                                {arg:6d}      {sa:6d}      {float(fr):.6f}{flag}')
print('   sigma issues:', issues or 'none')

# ------------------------------------------------------------------ D_meet from §3.3 bound with model sigma
print('\n== D_meet (largest D with proven MEET by the Lemma A / §3.3 bound) using min(sigma_fast, sigma_accu) ==')


def dmeet(sigma, thr):
    best = None
    for D in range(0, 53):
        q = max(0, 2 ** (53 - sigma + D) - 2)
        rho_ub = 1 + 2 * (1 + U) * q
        if rho_ub <= thr:
            best = D
        else:
            break
    return best


for cname in ('CW2', 'CWG'):
    print(f'-- {cname}: cell = D_meet/D_fail(W1, worst of the two modes)')
    print('  N ' + ''.join(f'{K:>10}' for K in KS))
    for N in NS:
        line = f' {N:2d} '
        for K in KS:
            sp, sf, sa = sig[(N, K)]
            thr = 2 if cname == 'CW2' else Fr(K) / (1 - K * U)
            dm_f, dm_a = dmeet(sf, thr), dmeet(sa, thr)
            dmv = [x for x in (dm_f, dm_a)]
            dm = None if None in dmv else min(dmv)
            dfs = [table[(m, N, K)][cname] for m in ('fast', 'accurate')]
            df = max(dfs) if None not in dfs else None
            f = lambda x: '-' if x is None else str(x)
            line += f'{f(dm):>5}/{f(df):<4}'
        print(line)
print('   exact regime (q=0 => C^=RN(C)):  D <= sigma-52 :')
for N in NS:
    print(f'   N={N:2d} ' + ' '.join(f'{K}:{(min(sig[(N,K)][1:]) - 52) if min(sig[(N,K)][1:]) >= 52 else "none"}' for K in KS))

# ------------------------------------------------------------------ Theorem 1
print('\n== Theorem 1 thresholds and brute force over shifts ==')
for N in NS:
    M = M_of(N)
    dmin = (M // 2).bit_length()      # smallest delta with 2^delta > floor(M/2)
    print(f'   N={N}: delta_min = {dmin}')


def w2_brute(M, delta, rmode, srange):
    """min over shifts of max(rho00, rho01) for W2(delta) under modulus M."""
    best = None
    for s0 in srange:
        for t0 in srange:
            for t1 in srange:
                def R(x):
                    return _round_int(x, rmode)
                a00, a01 = R(TWO ** s0), R(TWO ** (s0 - delta))
                b10, b01 = R(TWO ** t0), R(TWO ** t1)
                def cen(X):
                    r = X % M
                    return r - M if r > M // 2 else r
                c00 = Fr(cen(a01 * b10)) / TWO ** (s0 + t0)
                c01 = Fr(cen(a00 * b01)) / TWO ** (s0 + t1)
                rho = max(abs(c00 - TWO ** -delta) / (U * TWO ** -delta), abs(c01 - 1) / U)
                if best is None or rho < best:
                    best = rho
    return best


for M in (105, 1001, 256 * 255, 256 * 255 * 253):
    dmin = (M // 2).bit_length()
    for rmode in ('RZ', 'RD', 'RN', 'RU'):
        out = []
        for delta in (dmin - 1, dmin, dmin + 1):
            b = w2_brute(M, delta, rmode, range(-3, dmin + 6))
            out.append(f'delta={delta}: min max-rho = {"2^%d" % ilog2(b) if b > 0 else 0}')
        print(f'   M={M} {rmode}: ' + '; '.join(out))

# GEMMul8 itself on W2: where does it start failing (both modes, N=12 and 20)?
print('   GEMMul8 model on W2(delta): smallest delta with max(rho00,rho01) > 2 (both modes):')
for N in (12, 20):
    for fast in (True, False):
        first = None
        for delta in range(1, 80):
            A = [[Fr(1), TWO ** -delta], [Fr(0), Fr(1)]]
            B = [[Fr(0), Fr(1)], [Fr(1), Fr(0)]]
            Ch, _ = gemm(A, B, N, fast)
            r00 = contracts(TWO ** -delta, TWO ** -delta, Ch[0][0], 2)
            r01 = contracts(Fr(1), Fr(1), Ch[0][1], 2)
            if not (r00['CW2'] and r01['CW2']):
                first = delta
                break
        print(f'     N={N} {"fast" if fast else "accurate"}: first CW2 failure at delta={first}')

# ------------------------------------------------------------------ Prop E (positive claim), random tests
print('\n== Prop E: random inputs at spread D = sigma-52 (largest exact-regime spread), incl. extreme magnitudes ==')
random.seed(7)


def rd(emax, D):
    m = random.randrange(2**52, 2**53)
    e = random.randint(emax - D, emax)
    return (1 if random.random() < .5 else -1) * Fr(m, 2**52) * TWO ** e


bad = 0
cnt = 0
for N, K in ((20, 256), (18, 256), (16, 256)):
    smin = min(sig[(N, K)][1:])
    D = smin - 52
    for trial in range(4):
        emA = random.choice([-470, -300, 0, 300, 470])
        emB = random.choice([-470, 0, 470])
        A = [[rd(emA, D) for _ in range(K)] for _ in range(2)]
        B = [[rd(emB, D) for _ in range(2)] for _ in range(K)]
        for fast in (True, False):
            Ch, _ = gemm(A, B, N, fast)
            for i in range(2):
                for j in range(2):
                    C, S = reference(A, B, i, j)
                    r = contracts(C, S, Ch[i][j], K)
                    cnt += 1
                    if not r['RN']:
                        bad += 1
print(f'   {cnt} entries checked; not equal to RN(C): {bad}')

print(f'\nCPU (process) seconds: {time.process_time() - t0:.1f}')
