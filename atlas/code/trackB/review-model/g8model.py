"""Independent bit-exact CPU model of GEMMul8 (pinned d8d39012), INT8 backend,
real FP64 GEMM, alpha=1, beta=0, cold operands (no skip_scal), no memory-saving
blocking.  Written from the source, not from the Track B protocol scripts.

Values are exact rationals (fractions.Fraction) or exact integers.  The only
non-exact ingredient is log2 (the device __log2f intrinsic), which is modelled as the
correctly rounded binary32 log2 and whose effect is bounded separately by the
floor margins that the model reports.

Source anchors (paths below src/oz2/ unless stated):
  moduli            common/table.hpp:17-36
  log2P             common/table.hpp:288-315
  fast shift        scaling/fast/calc_sft.hpp:10-22 ; sum of squares RU: scaling/fast/find_max.hpp:34-52,
                    common/template_math.hpp:61,271-293
  accu pre-shift    scaling/accu/calc_sft.hpp:20-33 (extraction_max_ufp), 114-133 (pre = ufp - ilogb(amax))
  accu bounds       scaling/accu/store.hpp:13-17 (ceil(|a| 2^pre) as int8)
  accu bound GEMM   core/scaling.hpp:20-46 (C_hi = A_hi^T B_hi, int32)
  accu shift        scaling/accu/calc_sft.hpp:54-62 (calc_sft), 299-317 (row), 342-359 (col)
  quantisation      scaling/general/roundup.hpp:6-34,66-94,126-130,144-195 (truncate toward zero)
  residue GEMM      common/matmult.hpp (call_gemm_tn, K-blocking above 2^17 with mod reduction)
  CRT               undo_scaling/final_reduction.hpp:97-126, undo_scaling/crt_tree.hpp:199-238
                    (exact residue, centred: positive iff r <= floor(M/2); RN-even with sticky)
  rescale           undo_scaling/rescale.hpp:9-22, undo_scaling/undo_scaling.hpp:151-153
"""
from fractions import Fraction as Fr
from decimal import Decimal, getcontext
import math
from functools import lru_cache

getcontext().prec = 80

MODULI = [256, 255, 253, 251, 247, 241, 239, 233, 229, 227,
          223, 217, 211, 199, 197, 193, 191, 181, 179, 173]

# float32 hex literals from common/table.hpp:297-315 (INT8 real)
LOG2P_HEX = {
    2: '0x1.dfd18e0000000p+2', 3: '0x1.6fa3360000000p+3', 4: '0x1.ef2ea60000000p+3',
    5: '0x1.372d940000000p+4', 6: '0x1.767b2e0000000p+4', 7: '0x1.b5b0280000000p+4',
    8: '0x1.f49a020000000p+4', 9: '0x1.19a8580000000p+5', 10: '0x1.38f6bc0000000p+5',
    11: '0x1.582ada0000000p+5', 12: '0x1.7736ae0000000p+5', 13: '0x1.9619160000000p+5',
    14: '0x1.b4a4fe0000000p+5', 15: '0x1.d321f80000000p+5', 16: '0x1.f180a60000000p+5',
    17: '0x1.07e7f80000000p+6', 18: '0x1.16e7e20000000p+6', 19: '0x1.25df9a0000000p+6',
    20: '0x1.34be220000000p+6'}
LOG2P = {n: Fr(float.fromhex(h)) for n, h in LOG2P_HEX.items()}

MH4U_RU = Fr(float.fromhex('-0x1.0000060000000p-1'))   # scaling/accu/calc_sft.hpp:54
U2_FAST = Fr(1, 2**23)                                  # scaling/fast/calc_sft.hpp:10
U = Fr(1, 2**53)


def M_of(N):
    m = 1
    for p in MODULI[:N]:
        m *= p
    return m


# ---------------------------------------------------------------- rounding
def ilog2(x):
    """floor(log2 |x|) for exact nonzero rational x."""
    x = abs(Fr(x))
    e = x.numerator.bit_length() - x.denominator.bit_length()
    p = Fr(2) ** e
    if p > x:
        e -= 1
    elif p * 2 <= x:
        e += 1
    return e


def _round_int(q, mode):
    """round rational q to an integer by mode."""
    fl = q.numerator // q.denominator
    if mode == 'RD':
        return fl
    if mode == 'RU':
        return fl if fl == q else fl + 1
    if mode == 'RZ':
        return fl if q >= 0 or fl == q else fl + 1
    if mode == 'RN':
        r = q - fl
        if r > Fr(1, 2):
            return fl + 1
        if r < Fr(1, 2):
            return fl
        return fl if fl % 2 == 0 else fl + 1
    raise ValueError(mode)


def rnd(x, prec, mode, emin=None):
    """Round exact x to a binary format with `prec` significand bits.
    emin: minimum normal exponent (subnormal grid 2^(emin-prec+1)); None = unbounded."""
    x = Fr(x)
    if x == 0:
        return Fr(0)
    e = ilog2(x)
    if emin is not None and e < emin:
        e = emin
    ulp = Fr(2) ** (e - prec + 1)
    return _round_int(x / ulp, mode) * ulp


def f32(x, mode):
    return rnd(x, 24, mode, emin=-126)


def f64(x, mode):
    return rnd(x, 53, mode, emin=-1022)


def log2_exact_dec(x):
    x = Fr(x)
    return Decimal(x.numerator).ln() / Decimal(2).ln() - Decimal(x.denominator).ln() / Decimal(2).ln()


def dec_to_fr(d):
    return Fr(d)  # Decimal -> exact Fraction of the decimal value


@lru_cache(maxsize=None)
def log2f_model(x):
    """__log2f modelled as correctly rounded binary32 log2."""
    return f32(dec_to_fr(log2_exact_dec(x)), 'RN')


def floor_with_margin(v):
    f = v.numerator // v.denominator
    return f, (v - f), (f + 1 - v)   # floor, distance above floor, distance to next


# ---------------------------------------------------------------- fast mode
def fast_shift(vec, N, order='seq'):
    """vec: list of exact doubles (Fractions).  Returns (s, info).
    calc_sft (fast/calc_sft.hpp:13-22) on vecnrm = RU-accumulated sum of squares."""
    if order == 'exact_ru':  # tightest possible RU result: RU(exact sum)
        ssum = f64(sum(a * a for a in vec), 'RU')
    else:                    # one sequential RU fma chain
        ssum = Fr(0)
        for a in vec:
            if a != 0:
                ssum = f64(a * a + ssum, 'RU')
    if ssum == 0:
        return 0, {'vecnrm': ssum}
    e = ilog2(ssum)                                   # Tilogb
    vf = f32(ssum / Fr(2) ** e, 'RU')                 # float_ru(scalbn(vecnrm,-e))
    exponent2 = Fr(e, 2)                              # exact in float
    log2P = LOG2P[N]
    mu0 = f32(log2P - exponent2, 'RD')                # __fsub_rd
    l = log2f_model(vf)
    mu1 = f32(l * Fr(1, 2) + U2_FAST, 'RU')           # __fadd_ru(log2f*0.5, 2^-23)
    val = f32(mu0 - mu1, 'RD')                        # __fsub_rd
    s, below, above = floor_with_margin(val)
    # margin of the ideal real quantity log2P - 0.5*log2(vecnrm) to the integer grid
    ideal = Fr(log2P) - dec_to_fr(log2_exact_dec(ssum)) / 2
    return s, {'vecnrm': ssum, 'val': val, 'ideal': ideal,
               'ideal_floor': floor_with_margin(ideal)[0],
               'ideal_frac': floor_with_margin(ideal)[1]}


# ---------------------------------------------------------------- accurate mode
def clz32(k):
    return 32 - int(k).bit_length()


def extraction_max_ufp(k):
    """scaling/accu/calc_sft.hpp:20-33, INT8 real."""
    ufp = max(0, clz32(k) - 1) // 2 - 1
    return min(5, ufp)


def accu_pre(vec, k):
    amax = max((abs(a) for a in vec), default=Fr(0))
    il = 0 if amax == 0 else ilog2(amax)               # Tilogb(0) = 0
    return extraction_max_ufp(k) - il


def ceil_bound(a, pre):
    q = abs(a) * Fr(2) ** pre
    c = _round_int(q, 'RU')
    assert c <= 127, ('int8 bound overflow', c)
    return c


def accu_cor(amax_int, N):
    """calc_sft<INT8>(int32 amax): accu/calc_sft.hpp:56-62."""
    if amax_int == 0:
        return 0, None
    af = f32(Fr(amax_int), 'RU')                       # __int2float_ru
    l = log2f_model(af)
    val = f32(MH4U_RU * l + LOG2P[N], 'RD')            # __fmaf_rd
    c, below, above = floor_with_margin(val)
    return c, {'val': val, 'below': below, 'above': above}


# ---------------------------------------------------------------- full model
def quantize(a, s):
    """trunc(2^s a) toward zero (roundup.hpp)."""
    return _round_int(Fr(a) * Fr(2) ** s, 'RZ')


def crt_centered(X, N):
    M = M_of(N)
    r = X % M
    if r > M // 2:           # crt_tree.hpp:231-238, positive iff floor(M/2) >= r
        r -= M
    return r


def int_to_double_rn(r):
    return f64(Fr(r), 'RN')   # magnitude_to_double: RN-even with sticky (exact for |r| < 2^1024)


def rescale(y, sft):
    """rescale.hpp:9-22: exact exponent change in the normal range; subnormal
    target -> second RN rounding (normal * 2^-54); new_e >= 2047 -> inf."""
    if y == 0:
        return y
    z = y * Fr(2) ** sft
    if abs(z) >= Fr(2) ** 1024:
        return float('inf') if z > 0 else float('-inf')
    if abs(z) >= Fr(2) ** -1022:
        return z
    return rnd(z, 53, 'RN', emin=-1022)   # RN to multiple of 2^-1074


def gemm(A, B, N, fast=True, sum_order='seq'):
    """A: m x k list of rows, B: k x n list of rows; exact doubles as Fractions.
    Returns (Chat, info)."""
    m, k, n = len(A), len(A[0]), len(B[0])
    cols = [[B[l][j] for l in range(k)] for j in range(n)]
    if fast:
        s = [fast_shift(A[i], N, sum_order)[0] for i in range(m)]
        t = [fast_shift(cols[j], N, sum_order)[0] for j in range(n)]
    else:
        pa = [accu_pre(A[i], k) for i in range(m)]
        pb = [accu_pre(cols[j], k) for j in range(n)]
        Ah = [[ceil_bound(A[i][l], pa[i]) for l in range(k)] for i in range(m)]
        Bh = [[ceil_bound(cols[j][l], pb[j]) for l in range(k)] for j in range(n)]
        Cbar = [[sum(Ah[i][l] * Bh[j][l] for l in range(k)) for j in range(n)] for i in range(m)]
        for row in Cbar:
            for v in row:
                assert v < 2**31, 'int32 overflow in bound GEMM'
        s = [pa[i] + accu_cor(max(Cbar[i]), N)[0] for i in range(m)]
        t = [pb[j] + accu_cor(max(Cbar[i][j] for i in range(m)), N)[0] for j in range(n)]
    Aq = [[quantize(A[i][l], s[i]) for l in range(k)] for i in range(m)]
    Bq = [[quantize(cols[j][l], t[j]) for l in range(k)] for j in range(n)]
    M = M_of(N)
    C = [[None] * n for _ in range(m)]
    wraps = 0
    maxabs = 0
    for i in range(m):
        for j in range(n):
            X = sum(Aq[i][l] * Bq[j][l] for l in range(k))
            bound = sum(abs(Aq[i][l] * Bq[j][l]) for l in range(k))
            maxabs = max(maxabs, bound)
            r = crt_centered(X, N)
            if r != X:
                wraps += 1
            C[i][j] = rescale(int_to_double_rn(r), -(s[i] + t[j]))
    return C, {'s': s, 't': t, 'wraps': wraps, 'crt_margin': Fr(maxabs, (M - 1) // 2)}


# ---------------------------------------------------------------- reference and contracts
def reference(A, B, i, j):
    k = len(A[0])
    C = sum(A[i][l] * B[l][j] for l in range(k))
    S = sum(abs(A[i][l] * B[l][j]) for l in range(k))
    return C, S


def contracts(C, S, Ch, K):
    """Exact FAITH / CW2 / CWG decision for one entry (protocol §1.2)."""
    if isinstance(Ch, float):
        return {'rho': None, 'FAITH': False, 'CW2': False, 'CWG': False}
    if S == 0:
        ok = (Ch == 0)
        return {'rho': Fr(0) if ok else None, 'FAITH': ok, 'CW2': ok, 'CWG': ok}
    rho = abs(C - Ch) / (U * S)
    faith = Ch in (f64(C, 'RD'), f64(C, 'RU'))
    cwg_thr = Fr(K) / (1 - K * U)
    return {'rho': rho, 'FAITH': faith, 'CW2': rho <= 2, 'CWG': rho <= cwg_thr,
            'RN': Ch == f64(C, 'RN')}
