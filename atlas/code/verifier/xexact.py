#!/usr/bin/env python3
"""Project Atlas X1 -- independent verifier: exact big-integer matrix arithmetic.

Representation ("canonical limb stack", CLS)
--------------------------------------------
An integer array V of shape S is stored as one int64 numpy array `a` of shape (T+1,)+S:
    V = sum_{t<T} a[t] * 2^(16 t)  +  a[T] * 2^(16 T)
with every limb a[t] (t < T) in [0, 2^16) and the sign word a[T] in {0, -1}.
This is 16T-bit two's complement with an explicit sign word, so for a fixed T the
representation of every integer in [-2^(16T), 2^(16T)) is unique. `normalize` produces
it from any limb accumulation; `trim` drops limbs that are pure sign extension;
`extend` adds them back. Two CLS values are equal iff they are identical after
extension to a common T.

Exactness of the matrix products (the proof the verifier relies on)
-------------------------------------------------------------------
All products are formed limb by limb with IEEE-754 binary64 matrix products (BLAS
dgemm via numpy.matmul). For a product of limb matrices L (|entries| <= 2^16 - 1;
sign words have |entries| <= 1) and an integer matrix M with |entries| <= Mmax, over
an inner dimension K, every exact partial sum of products is an integer with
    |partial sum| <= sum_k |L[i,k]| |M[k,j]| <= (2^16 - 1) * Mmax * K.
`_assert_exact` checks at run time that this bound is <= 2^53 before every product.
Every integer of magnitude <= 2^53 is exactly representable in binary64, and an IEEE
operation (add, multiply or fused multiply-add) whose exact result is representable
returns that result unchanged. Hence by induction over the evaluation order -- any
order, any blocking, with or without FMA -- every intermediate value is the exact
integer, and the result is exact. (This assumes the BLAS evaluates a sum of the n
products, as the reference/netlib, OpenBLAS and BLIS dgemm do; no Strassen-type
algorithm is used by them. selftest.py also checks dgemm against numpy's exact int64
matmul at the bound.)
Bounds used here (all < 2^53 = 9.0e15):
  * chain step  Y_{j-1} * M_j : limb (2^16-1) * |M| <= 128 * K <= 8192  -> < 2^36
  * Track A     A * B (both split into 16-bit limbs): (2^16-1)^2 * K <= 8192 -> < 2^45
  * Freivalds   F^ * r, r < 2^32 split into limbs: (2^16-1)^2 * K            -> < 2^45
Products are converted back to int64 exactly (they are integers < 2^53) and limb
accumulations stay far below 2^62 (asserted), so the carry propagation in
`normalize` (int64 floor shifts and masks) is exact as well.
"""
import os

os.environ["OPENBLAS_NUM_THREADS"] = "4"
os.environ["OMP_NUM_THREADS"] = "4"

import numpy as np

LB = 16
BASE = 1 << LB
LMASK = BASE - 1
TWO53 = 1 << 53
ACC_LIMIT = 1 << 62


def _assert_exact(maxA, maxB, K):
    bound = int(maxA) * int(maxB) * int(K)
    if bound > TWO53:
        raise AssertionError("float64 exactness bound violated: %d*%d*%d > 2^53" % (maxA, maxB, K))


# ---------------------------------------------------------------- construction
def normalize(acc):
    """acc: int64 array (K,)+S representing sum acc[t]*2^(16t) with |acc| < 2^62.
    Returns the canonical, trimmed CLS."""
    acc = np.asarray(acc, dtype=np.int64)
    if acc.shape[0] == 0:
        raise ValueError("empty accumulation")
    amax = int(np.abs(acc).max()) if acc.size else 0
    if amax >= ACC_LIMIT:
        raise AssertionError("limb accumulation too large for exact carry propagation")
    out = []
    carry = np.zeros(acc.shape[1:], dtype=np.int64)
    for t in range(acc.shape[0]):
        s = acc[t] + carry                  # |s| < 2^62 + 2^47: no int64 overflow
        out.append(s & LMASK)               # s mod 2^16 (two's complement & == floor mod)
        carry = s >> LB                     # floor(s / 2^16)
    while np.any((carry != 0) & (carry != -1)):
        s = carry
        out.append(s & LMASK)
        carry = s >> LB
    out.append(carry)                        # sign word in {0, -1}
    return trim(np.stack(out))


def trim(a):
    """Drop top limbs that equal the sign extension (value unchanged)."""
    T = a.shape[0] - 1
    sign = a[T]
    ext = sign & LMASK
    while T > 1 and np.array_equal(a[T - 1], ext):
        T -= 1
    if T == a.shape[0] - 1:
        return a
    return np.concatenate([a[:T], a[-1:]], axis=0)


def nlimbs(a):
    return a.shape[0] - 1


def extend(a, T):
    """Return the CLS with exactly T limbs (T >= current)."""
    T0 = nlimbs(a)
    if T == T0:
        return a
    if T < T0:
        raise ValueError("cannot shrink")
    ext = np.broadcast_to(a[-1] & LMASK, a.shape[1:])
    parts = [a[:T0]] + [ext[None]] * (T - T0) + [a[-1:]]
    return np.concatenate(parts, axis=0)


def from_int64(x):
    x = np.asarray(x, dtype=np.int64)
    return normalize(x[None])


def from_words(words, signed_top=True):
    """words: uint64 array (...,W) little-endian words of a W*64-bit two's complement
    integer (top word signed). Returns CLS."""
    words = np.asarray(words)
    if words.dtype != np.uint64:
        words = words.view(np.uint64) if words.dtype.itemsize == 8 else words.astype(np.uint64)
    W = words.shape[-1]
    limbs = []
    for w in range(W):
        wd = words[..., w]
        for q in range(4):
            limbs.append(((wd >> np.uint64(16 * q)) & np.uint64(LMASK)).astype(np.int64))
    top = words[..., W - 1] >> np.uint64(63)
    sign = -(top.astype(np.int64)) if signed_top else np.zeros(words.shape[:-1], np.int64)
    limbs.append(sign)
    return trim(np.stack(limbs))


def read_i192(path, count=None, offset_entries=0):
    """Read int192 entries (3 x uint64 little-endian per entry) -> uint64 array (N,3)."""
    dt = np.dtype("<u8")
    with open(path, "rb") as f:
        f.seek(offset_entries * 24)
        buf = np.fromfile(f, dtype=dt, count=-1 if count is None else 3 * count)
    if count is not None and buf.size != 3 * count:
        raise ValueError("short read")
    return buf.reshape(-1, 3)


def to_words(a, W):
    """CLS -> uint64 array (..., W), W*64-bit two's complement. Raises if it does not fit."""
    T = 4 * W
    if nlimbs(a) > T:
        raise OverflowError("value does not fit in %d bits" % (64 * W))
    e = extend(a, T)
    topbit = e[T - 1] >> 15
    if np.any(topbit != -e[T]):
        raise OverflowError("value does not fit in %d bits" % (64 * W))
    out = np.zeros(a.shape[1:] + (W,), dtype=np.uint64)
    for w in range(W):
        acc = np.zeros(a.shape[1:], dtype=np.uint64)
        for q in range(4):
            acc |= e[4 * w + q].astype(np.uint64) << np.uint64(16 * q)
        out[..., w] = acc
    return out


def const(v, ndim=0):
    """Python int -> CLS of shape (T+1,) + (1,)*ndim (broadcastable)."""
    v = int(v)
    limbs = []
    x = v
    while True:
        limbs.append(x & LMASK)
        x >>= LB
        if x in (0, -1) and ((limbs[-1] >> 15) & 1) == (1 if x == -1 else 0):
            break
    limbs.append(x)
    arr = np.array(limbs, dtype=np.int64).reshape((len(limbs),) + (1,) * ndim)
    return arr


def to_int(a, idx):
    """Exact Python int of entry idx (tuple) of CLS a."""
    T = nlimbs(a)
    v = 0
    for t in range(T):
        v += int(a[(t,) + tuple(idx)]) << (LB * t)
    v += int(a[(T,) + tuple(idx)]) << (LB * T)
    return v


def from_pyints(vals):
    """1-D list of Python ints -> CLS of shape (T+1, len)."""
    vals = [int(v) for v in vals]
    mx = max((abs(v) for v in vals), default=0)
    T = max(1, (mx.bit_length() + 1 + LB - 1) // LB + 1)
    out = np.zeros((T + 1, len(vals)), dtype=np.int64)
    for i, v in enumerate(vals):
        for t in range(T):
            out[t, i] = (v >> (LB * t)) & LMASK
        out[T, i] = -1 if v < 0 else 0
    return trim(out)


# ---------------------------------------------------------------- arithmetic
def _common(a, b):
    T = max(nlimbs(a), nlimbs(b))
    return extend(a, T), extend(b, T)


def add(a, b):
    a2, b2 = _common(a, b)
    return normalize(a2 + b2)      # entries: limbs < 2^17, sign words >= -2: exact


def neg(a):
    return normalize(-a)


def sub(a, b):
    return add(a, neg(b))


def equal(a, b):
    """Entrywise equality (bool array of the value shape)."""
    a2, b2 = _common(a, b)
    return np.all(a2 == b2, axis=0)


def is_negative(a):
    return a[-1] == -1


def in_interval(a, lo, hi):
    """lo <= V <= hi, for Python ints lo <= hi."""
    nd = a.ndim - 1
    z1 = add(a, const(-lo, nd))           # V - lo >= 0
    z2 = add(a, const(-(hi + 1), nd))     # V - hi - 1 < 0
    return (~is_negative(z1)) & is_negative(z2)


def mod_small(a, m):
    """V mod m in [0, m) (int64 array), for 2 <= m < 2^15."""
    T = nlimbs(a)
    r = np.zeros(a.shape[1:], dtype=np.int64)
    for t in range(T + 1):
        w = pow(2, LB * t, m)
        r = (r + a[t] * w) % m          # |a[t]*w| < 2^16 * 2^15: exact
    return r


def bitlen_max(a):
    """max over entries of bit_length(|V|) (an exact upper/lower description of size)."""
    flat = a.reshape(a.shape[0], -1)
    if flat.shape[1] == 0:
        return 0
    T = nlimbs(a)
    neg_mask = flat[T] == -1
    mag = normalize(np.where(neg_mask[None], -flat, flat))   # |V|
    T2 = nlimbs(mag)
    for t in range(T2 - 1, -1, -1):
        mx = int(mag[t].max())
        if mx:
            return LB * t + mx.bit_length()
    return 0


def max_abs(a):
    """Exact max |V| over entries, as a Python int."""
    flat = a.reshape(a.shape[0], -1)
    if flat.shape[1] == 0:
        return 0
    T = nlimbs(a)
    neg_mask = flat[T] == -1
    mag = normalize(np.where(neg_mask[None], -flat, flat))
    # lexicographic max from the top limb
    cand = np.arange(mag.shape[1])
    for t in range(nlimbs(mag) - 1, -1, -1):
        col = mag[t, cand]
        cand = cand[col == col.max()]
    return to_int(mag, (int(cand[0]),))


# ---------------------------------------------------------------- products
def matmul_small(a, M, Mmax=None):
    """V (CLS, value shape (r, K)) times integer matrix M (K, c), |M| <= Mmax.
    M may be given as float64 (exact small integers)."""
    K = M.shape[0]
    if Mmax is None:
        Mmax = int(np.abs(M).max())
    _assert_exact(LMASK, Mmax, K)
    Mf = M if M.dtype == np.float64 else M.astype(np.float64)
    T1, r = a.shape[0], a.shape[1]
    prod = a.reshape(T1 * r, K).astype(np.float64) @ Mf
    acc = prod.astype(np.int64).reshape(T1, r, Mf.shape[1])
    return normalize(acc)


def matmul_left_small(M, a, Mmax=None):
    """Integer matrix M (r, K) times V (CLS, value shape (K, c))."""
    K = M.shape[1]
    if Mmax is None:
        Mmax = int(np.abs(M).max())
    _assert_exact(Mmax, LMASK, K)
    Mf = M if M.dtype == np.float64 else M.astype(np.float64)
    prod = np.matmul(Mf, a.astype(np.float64))
    return normalize(prod.astype(np.int64))


def matmul_big(a, b, acc=None):
    """V_a (CLS, (r, K)) times V_b (CLS, (K, c)), both big. If acc (int64 limb
    accumulation (Ta+Tb+1, r, c)) is given, the products are added to it and the raw
    accumulation is returned (for blocking over K); otherwise the normalized CLS."""
    K = a.shape[2]
    if b.shape[1] != K:
        raise ValueError("shape mismatch")
    _assert_exact(LMASK, LMASK, K)
    Ta, Tb = a.shape[0], b.shape[0]
    shape = (Ta + Tb - 1, a.shape[1], b.shape[2])
    raw = acc is not None
    if acc is None:
        acc = np.zeros(shape, dtype=np.int64)
    elif acc.shape[0] < shape[0]:
        acc = np.concatenate([acc, np.zeros((shape[0] - acc.shape[0],) + shape[1:], np.int64)])
    af = a.astype(np.float64)
    bf = b.astype(np.float64)
    for s in range(Ta):
        for t in range(Tb):
            acc[s + t] += (af[s] @ bf[t]).astype(np.int64)
    if int(np.abs(acc).max()) >= ACC_LIMIT >> 1:
        raise AssertionError("accumulation bound")
    return acc if raw else normalize(acc)
