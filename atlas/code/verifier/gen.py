#!/usr/bin/env python3
"""Project Atlas X1 -- independent verifier: counter-based generator (SPEC section 1)
and the input generators for Track C classes TL, W, G (SPEC 3.1-3.4) and Track A (SPEC 4).

Written from SPEC.md alone. Two implementations of the section 1 generator are kept:
  * scalar  -- plain Python integers, a literal transcription of the SPEC formulas;
  * vector  -- numpy uint64 arrays (wrapping arithmetic mod 2^64).
`python3 -I gen.py` checks that both agree on the known-answer vectors and on random
index sets, and writes out/kat.json (known-answer values plus digests of the inputs).

All integer matrices returned here are numpy int64 arrays in the mathematical
orientation: entry [i, j] is row i, column j (0-based).
"""
import os
import sys

os.environ["OPENBLAS_NUM_THREADS"] = "4"
os.environ["OMP_NUM_THREADS"] = "4"

import hashlib
import json

import numpy as np

MASK64 = (1 << 64) - 1
K_MIX1 = 0xBF58476D1CE4E5B9
K_MIX2 = 0x94D049BB133111EB
K_GOLD = 0x9E3779B97F4A7C15

# SPEC section 2 basis (first c of these)
MODULI = [256, 255, 253, 251, 247, 241, 239, 233, 229, 227,
          223, 217, 211, 199, 197, 193, 191, 181, 179, 173]


def P_of(c):
    """P_c = product of the first c moduli (exact Python int)."""
    if not (1 <= c <= len(MODULI)):
        raise ValueError("c out of range: %r" % (c,))
    p = 1
    for m in MODULI[:c]:
        p *= m
    return p


# ---------------------------------------------------------------- scalar generator
def mix_s(x):
    x &= MASK64
    x ^= x >> 30
    x = (x * K_MIX1) & MASK64
    x ^= x >> 27
    x = (x * K_MIX2) & MASK64
    x ^= x >> 31
    return x


def _check_idx(stream, i, j):
    if not (0 <= stream < (1 << 16)):
        raise ValueError("stream out of range")
    if not (0 <= i < (1 << 24)) or not (0 <= j < (1 << 24)):
        raise ValueError("index out of range")


def raw_s(seed, stream, i, j):
    _check_idx(stream, i, j)
    return mix_s(seed * K_GOLD + (stream << 48) + (i << 24) + j)


def uni_s(seed, stream, i, j, lo, hi):
    span = hi - lo + 1
    if not (1 <= span <= (1 << 32)):
        raise ValueError("bad UNI range")
    return lo + (((raw_s(seed, stream, i, j) >> 32) * span) >> 32)


# ---------------------------------------------------------------- vector generator
_U = np.uint64


def mix_v(x):
    x = np.asarray(x, dtype=np.uint64).copy()
    with np.errstate(over="ignore"):
        x ^= x >> _U(30)
        x *= _U(K_MIX1)
        x ^= x >> _U(27)
        x *= _U(K_MIX2)
        x ^= x >> _U(31)
    return x


def raw_v(seed, stream, I, J):
    """I, J: broadcastable non-negative integer arrays (< 2^24)."""
    I = np.asarray(I, dtype=np.int64)
    J = np.asarray(J, dtype=np.int64)
    if not (0 <= stream < (1 << 16)):
        raise ValueError("stream out of range")
    if I.size and (I.min() < 0 or I.max() >= (1 << 24)):
        raise ValueError("i out of range")
    if J.size and (J.min() < 0 or J.max() >= (1 << 24)):
        raise ValueError("j out of range")
    base = (seed * K_GOLD + (stream << 48)) & MASK64
    with np.errstate(over="ignore"):
        x = _U(base) + ((I.astype(np.uint64) << _U(24)) + J.astype(np.uint64))
    return mix_v(x)


def uni_v(seed, stream, I, J, lo, hi):
    """Vector UNI. lo is a Python int; hi is a Python int or an int64 array
    broadcastable with I, J (used by Fisher-Yates, where hi = t varies)."""
    r = raw_v(seed, stream, I, J) >> _U(32)          # < 2^32
    if isinstance(hi, (int, np.integer)):
        span = int(hi) - lo + 1
        if not (1 <= span <= (1 << 32)):
            raise ValueError("bad UNI range")
        q = (r * _U(span)) >> _U(32)                  # r*span < 2^32 * 2^32 = 2^64: no wrap
    else:
        span = np.asarray(hi, dtype=np.int64) - lo + 1
        if span.min() < 1 or span.max() > (1 << 32):
            raise ValueError("bad UNI range")
        q = (r * span.astype(np.uint64)) >> _U(32)
    return q.astype(np.int64) + np.int64(lo)


def gen_matrix(stream, rows, ncols, lo, hi, seed=1):
    """Entries UNI(seed, stream, i, j, lo, hi) for i in `rows` (array), j < ncols."""
    rows = np.asarray(rows, dtype=np.int64)
    return uni_v(seed, stream, rows[:, None], np.arange(ncols, dtype=np.int64)[None, :], lo, hi)


# ---------------------------------------------------------------- seeded rows
def R16(n):
    return [uni_s(1, 8, t, 0, 0, n - 1) for t in range(16)]


def R4(n):
    return [uni_s(1, 9, t, 0, 0, n - 1) for t in range(4)]


def freivalds_vector(v, n):
    """SPEC 4: entries UNI(1, 13+v, l, 0, 0, 2^32-1), v in {0, 1}. Also used for
    Track C (the SPEC names no Track C vector; see VERIFIER.md)."""
    return uni_v(1, 13 + v, np.arange(n, dtype=np.int64), 0, 0, (1 << 32) - 1)


# ---------------------------------------------------------------- Track C: X
def dense_X_rows(rows, n):
    """X[i][j] = UNI(1, 1, i, j, -128, 127) (class G and the TL base)."""
    return gen_matrix(1, rows, n, -128, 127)


def tl_X_rows(rows, n):
    """TL X: dense X, then X[0][0] = -128 and X[n-1][j] = -128."""
    rows = np.asarray(rows, dtype=np.int64)
    X = dense_X_rows(rows, n)
    X[rows == 0, 0] = -128
    X[rows == n - 1, :] = -128
    return X


# ---------------------------------------------------------------- Track C: TL
def tl_block(j, m):
    """E_j (odd j) or F_j (even j): UNI(1, 1000+j, a, b, -127, 127), a, b < m."""
    return gen_matrix(1000 + j, np.arange(m), m, -127, 127)


def tl_operator(j, n, inverse=False, block=None):
    """M_j = T(E_j) = [[I, E],[0, I]] for odd j, L(F_j) = [[I, 0],[F, I]] for even j.
    inverse=True gives T(-E) / L(-F)."""
    m = n // 2
    blk = tl_block(j, m) if block is None else block
    if inverse:
        blk = -blk
    M = np.eye(n, dtype=np.int64)
    if j % 2 == 1:
        M[:m, m:] = blk
    else:
        M[m:, :m] = blk
    return M


def tl_sequence(k):
    """Operator sequence of the TL chain: list of (j, inverse) for steps 1..2k."""
    return [(j, False) for j in range(1, k + 1)] + [(j, True) for j in range(k, 0, -1)]


# ---------------------------------------------------------------- Track C: W
def w_X_rows(rows, n):
    return np.full((len(rows), n), -128, dtype=np.int64)


def w_operator(n):
    return np.full((n, n), -128, dtype=np.int64)


# ---------------------------------------------------------------- Track C: G
def g_sigma(j, n):
    """Fisher-Yates: start from identity; for t = n-1 down to 1 swap positions t and
    UNI(1, 2000+j, t, 0, 0, t)."""
    t = np.arange(n, dtype=np.int64)
    targets = uni_v(1, 2000 + j, t, 0, 0, np.maximum(t, 0))   # targets[t] for t >= 1
    perm = list(range(n))
    tg = targets.tolist()
    for tt in range(n - 1, 0, -1):
        s = tg[tt]
        perm[tt], perm[s] = perm[s], perm[tt]
    return np.array(perm, dtype=np.int64)


def g_D(j, n):
    i = np.arange(n, dtype=np.int64)
    u = uni_v(1, 2100 + j, i, 0, 64, 126)
    s = np.where(uni_v(1, 2200 + j, i, 0, 0, 1) == 1, 1, -1)
    return s * u


def g_E(j, n):
    return gen_matrix(3000 + j, np.arange(n), n, -1, 1)


def g_operator(j, n):
    """M_j[i][l] = E_j[i][l] + (D_j[i] if l == sigma_j[i] else 0)."""
    M = g_E(j, n)
    sig = g_sigma(j, n)
    M[np.arange(n), sig] += g_D(j, n)
    return M


# ---------------------------------------------------------------- Track A
def trackA_A_rows(w, rows, n):
    return gen_matrix(11, rows, n, -(1 << (w - 1)), (1 << (w - 1)) - 1)


def trackA_B_rows(w, rows, n):
    return gen_matrix(12, rows, n, -(1 << (w - 1)), (1 << (w - 1)) - 1)


# ---------------------------------------------------------------- digests
def sha256_le(arr, dtype):
    a = np.ascontiguousarray(np.asarray(arr).astype(np.dtype(dtype).newbyteorder("<")))
    return hashlib.sha256(a.tobytes()).hexdigest()


def kat_values():
    kat = [
        ("RAW(1, 0, 0, 0)", lambda f: f["raw"](1, 0, 0, 0)),
        ("RAW(1, 1, 0, 1)", lambda f: f["raw"](1, 1, 0, 1)),
        ("UNI(1, 1, 5, 7, -128, 127)", lambda f: f["uni"](1, 1, 5, 7, -128, 127)),
        ("UNI(1, 11, 3, 4, -32768, 32767)", lambda f: f["uni"](1, 11, 3, 4, -32768, 32767)),
        ("UNI(1, 12, 9, 9, -2^31, 2^31-1)", lambda f: f["uni"](1, 12, 9, 9, -(1 << 31), (1 << 31) - 1)),
    ]
    scal = {"raw": raw_s, "uni": uni_s}
    vec = {"raw": lambda s, st, i, j: int(raw_v(s, st, np.array([i]), np.array([j]))[0]),
           "uni": lambda s, st, i, j, lo, hi: int(uni_v(s, st, np.array([i]), np.array([j]), lo, hi)[0])}
    out = []
    for name, f in kat:
        a, b = f(scal), f(vec)
        if a != b:
            raise AssertionError("scalar/vector disagree on %s: %d vs %d" % (name, a, b))
        out.append({"expr": name, "value": a, "hex": hex(a & MASK64) if name.startswith("RAW") else None})
    return out


def scalar_vector_crosscheck(trials=4000):
    """Compare scalar and vector generators on pseudo-random (stream, i, j, range) tuples."""
    rng = np.random.default_rng(12345)
    streams = rng.integers(0, 1 << 16, trials)
    I = rng.integers(0, 1 << 24, trials)
    J = rng.integers(0, 1 << 24, trials)
    bad = 0
    for st in (0, 1, 8, 9, 11, 12, 13, 14, 1001, 2003, 3008, 65535):
        rv = raw_v(1, st, I, J)
        for t in range(0, trials, 97):
            if int(rv[t]) != raw_s(1, st, int(I[t]), int(J[t])):
                bad += 1
    for (lo, hi) in ((-128, 127), (-127, 127), (-1, 1), (64, 126), (0, 1), (0, 4095),
                     (-(1 << 31), (1 << 31) - 1), (0, (1 << 32) - 1), (-32768, 32767)):
        uv = uni_v(1, int(streams[0]), I, J, lo, hi)
        if uv.min() < lo or uv.max() > hi:
            bad += 1
        for t in range(0, trials, 61):
            if int(uv[t]) != uni_s(1, int(streams[0]), int(I[t]), int(J[t]), lo, hi):
                bad += 1
    # variable-hi path (Fisher-Yates)
    t = np.arange(1, 3000, dtype=np.int64)
    uv = uni_v(1, 2005, t, 0, 0, t)
    for q in range(0, len(t), 37):
        if int(uv[q]) != uni_s(1, 2005, int(t[q]), 0, 0, int(t[q])):
            bad += 1
    return bad


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    outdir = os.path.join(here, "out")
    os.makedirs(outdir, exist_ok=True)
    kat = kat_values()
    bad = scalar_vector_crosscheck()
    if bad:
        print("scalar/vector generator disagreement: %d" % bad)
        sys.exit(1)
    digests = {}
    for n in (1024, 4096):
        digests["G_X_n%d_int8" % n] = sha256_le(dense_X_rows(np.arange(n), n), "i1")
        digests["R16_n%d" % n] = R16(n)
    digests["TL_X_n1024_int8"] = sha256_le(tl_X_rows(np.arange(1024), 1024), "i1")
    digests["R4_n1024"] = R4(1024)
    for j in (1, 2):
        digests["TL_block_j%d_m512_int8" % j] = sha256_le(tl_block(j, 512), "i1")
    for n in (1024,):
        for j in (1, 2, 8):
            digests["G_M%d_n%d_int8" % (j, n)] = sha256_le(g_operator(j, n), "i1")
            digests["G_sigma%d_n%d_first8" % (j, n)] = g_sigma(j, n)[:8].tolist()
    for w in (16, 32):
        dt = "i2" if w == 16 else "i4"
        digests["A_w%d_n1024_%s" % (w, "int16" if w == 16 else "int32")] = sha256_le(trackA_A_rows(w, np.arange(1024), 1024), dt)
        digests["B_w%d_n1024_%s" % (w, "int16" if w == 16 else "int32")] = sha256_le(trackA_B_rows(w, np.arange(1024), 1024), dt)
    for v in (0, 1):
        r = freivalds_vector(v, 1024)
        digests["freivalds_v%d_n1024_first4" % v] = [int(x) for x in r[:4]]
    rec = {
        "schema": "atlas.x1.verifier.kat.v1",
        "spec_section": "SPEC 1",
        "kat": kat,
        "scalar_vector_crosscheck_disagreements": bad,
        "input_digests_note": "sha256 of the generated matrix, row-major, little-endian, element type as named "
                              "(int8 for Track C operands, int16/int32 for Track A). Optional cross-check for the builder.",
        "input_digests": digests,
        "moduli": MODULI,
    }
    with open(os.path.join(outdir, "kat.json"), "w") as f:
        json.dump(rec, f, indent=1)
    for k in kat:
        print("%-36s = %d%s" % (k["expr"], k["value"], ("  (" + k["hex"] + ")") if k["hex"] else ""))
    print("wrote", os.path.join(outdir, "kat.json"))


if __name__ == "__main__":
    main()
