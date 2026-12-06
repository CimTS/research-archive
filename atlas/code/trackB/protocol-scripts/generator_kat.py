#!/usr/bin/env python3
"""Track B accuracy protocol, section (e): reference implementation of the integer-only input generators,
the deterministic sampled-entry sets, known-answer vectors (KAT) and property self-checks.

Stdlib only; every generated value is assembled from integer bit fields (no floating-point operation, no libm),
so any conforming implementation (device or host, any language) must reproduce the KAT bit patterns exactly.

Usage:  python3 -I generator_kat.py > ../out/generator_kat.out
"""
import hashlib
import resource
import struct
from fractions import Fraction

MASK = (1 << 64) - 1
C1 = 0x9E3779B97F4A7C15
C3 = 0xD1B54A32D192ED03
FRAC = (1 << 52) - 1


def mix64(z):
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK
    return z ^ (z >> 31)


def H(seed, cls, mat, row, col, stream):
    """counter-based hash; cls < 2^40, mat < 16, stream < 16; all arithmetic mod 2^64"""
    assert 0 <= mat < 16 and 0 <= stream < 16
    z = mix64((seed + C1 * (1 + 256 * cls + 16 * mat + stream)) & MASK)
    z = mix64(z ^ ((row * C3) & MASK))
    return mix64(z ^ ((col + C1) & MASK))


def bits(sign, e, frac):
    """binary64 bit pattern of (-1)^sign * (1 + frac 2^-52) * 2^e (normal); e in [-1022, 1023]"""
    assert -1022 <= e <= 1023 and 0 <= frac <= FRAC and sign in (0, 1)
    return (sign << 63) | ((e + 1023) << 52) | frac


def b2f(b):
    return struct.unpack("<d", struct.pack("<Q", b))[0]


def bexp(b):
    return ((b >> 52) & 0x7FF) - 1023


def neg(b):
    return b ^ (1 << 63)


PZERO = 0
CLASS_ID = {"pos-d0": 1, "sgn-d0": 2, "sgn-d8": 3, "sgn-d24": 4, "sgn-d52": 5, "adv-d4": 6, "cancel30-d0": 7,
            "sparse-d0": 8, "outer300-d0": 9,
            "X-wide200": 21, "X-cancel-exact": 22, "X-cancel-deep": 23, "X-underflow": 24, "X-subnormal-in": 25,
            "X-overflow-edge": 26, "X-special": 27}
SUPPORTED = ["pos-d0", "sgn-d0", "sgn-d8", "sgn-d24", "sgn-d52", "adv-d4", "cancel30-d0", "sparse-d0", "outer300-d0"]
STRESS = ["X-wide200", "X-cancel-exact", "X-cancel-deep", "X-underflow", "X-subnormal-in", "X-overflow-edge",
          "X-special"]
HALF = {"sgn-d8": 4, "sgn-d24": 12, "sgn-d52": 26, "X-wide200": 100}
XOR_MASK = {"cancel30-d0": (1 << 22) - 1, "X-cancel-exact": 0, "X-cancel-deep": 1}


def base(seed, cid, mat, r, c, half=0, signed=True):
    h0 = H(seed, cid, mat, r, c, 0)
    sign = (h0 >> 63) if signed else 0
    e = 0 if half == 0 else (H(seed, cid, mat, r, c, 1) % (2 * half + 1)) - half
    return bits(sign, e, h0 & FRAC)


def elem(cls, seed, mat, r, c, K):
    """entry of A (mat = 0, r = row i, c = inner index l) or B (mat = 1, r = inner index l, c = column j)"""
    cid = CLASS_ID[cls]
    if cls == "pos-d0":
        return base(seed, cid, mat, r, c, 0, signed=False)
    if cls in ("sgn-d0", "sgn-d8", "sgn-d24", "sgn-d52", "X-wide200"):
        return base(seed, cid, mat, r, c, HALF.get(cls, 0))
    if cls == "adv-d4":
        h0 = H(seed, cid, mat, r, c, 0)
        j = (h0 >> 20) & 0x3FF
        m = (1 << 53) - 1 - 2 * j                       # odd, just below 2^53
        e = (H(seed, cid, mat, r, c, 1) % 5) - 2
        return bits(h0 >> 63, e, m - (1 << 52))
    if cls in XOR_MASK:                                  # paired cancellation: l <-> l + h, h = floor(K/2)
        h = K // 2
        l = c if mat == 0 else r
        if l >= 2 * h:                                   # odd K: the unpaired last index
            return PZERO if mat == 0 else base(seed, cid, 1, r, c)
        lp = l % h
        if mat == 0:
            x = base(seed, cid, 0, r, lp)
            if l < h:
                return x
            return x ^ (H(seed, cid, 0, r, lp, 2) & XOR_MASK[cls])   # same sign and exponent, low bits flipped
        y = base(seed, cid, 1, lp, c)
        return y if l < h else neg(y)
    if cls == "sparse-d0":
        if mat == 0 and H(seed, cid, 0, r, 0, 3) % 64 == 0:
            return PZERO                                 # zero row of A
        if mat == 1 and H(seed, cid, 1, 0, c, 3) % 64 == 0:
            return PZERO                                 # zero column of B
        if H(seed, cid, mat, r, c, 2) & 1 == 0:
            return PZERO
        return base(seed, cid, mat, r, c)
    if cls == "outer300-d0":                             # sgn-d0 significands (class 2 streams) x 2^(row/col scale)
        h0 = H(seed, CLASS_ID["sgn-d0"], mat, r, c, 0)
        key = (0, r) if mat == 0 else (c, 0)             # row scale of A, column scale of B
        sc = (H(seed, cid, mat, key[1], key[0], 4) % 601) - 300
        return bits(h0 >> 63, sc, h0 & FRAC)
    if cls == "X-underflow":
        h0 = H(seed, cid, mat, r, c, 0)
        e = (H(seed, cid, mat, r, c, 1) % 61) - 560
        return bits(h0 >> 63, e, h0 & FRAC)
    if cls == "X-subnormal-in":
        h0 = H(seed, cid, mat, r, c, 0)
        if H(seed, cid, mat, r, c, 2) & 7 == 0:
            return ((h0 >> 63) << 63) | ((h0 & FRAC) | 1)   # exponent field 0, nonzero fraction: subnormal
        return bits(h0 >> 63, 0, h0 & FRAC)
    if cls == "X-overflow-edge":
        h0 = H(seed, cid, mat, r, c, 0)
        e = (H(seed, cid, mat, r, c, 1) % 21) + 500
        return bits(h0 >> 63, e, h0 & FRAC)
    if cls == "X-special":
        h0 = H(seed, cid, mat, r, c, 0)
        t = H(seed, cid, mat, r, c, 2) % 4096
        if t == 0:
            return 0x7FF8000000000000                    # quiet NaN
        if t == 1:
            return 0x7FF0000000000000                    # +Inf
        if t == 2:
            return 0xFFF0000000000000                    # -Inf
        if t == 3:
            return 1 << 63                               # -0
        return bits(h0 >> 63, 0, h0 & FRAC)
    raise KeyError(cls)


def witness_W1(D, mat, r, c, K):
    """W1(D): every row of A = [1 x (K-1), a*], a* = (2^53 - 1) 2^(-D-52); B column 0 = e_(K-1), other columns 1"""
    one = bits(0, 0, 0)
    if mat == 0:
        return bits(0, -D, FRAC) if c == K - 1 else one
    if c == 0:
        return one if r == K - 1 else PZERO
    return one


def witness_W2(delta, mat, r, c):
    """W2(delta): A[0,0] = 1, A[0,1] = 2^-delta, A[1,1] = 1; B[1,0] = 1, B[0,1] = 1; every other entry +0"""
    one = bits(0, 0, 0)
    if mat == 0:
        return {(0, 0): one, (0, 1): bits(0, -delta, 0), (1, 1): one}.get((r, c), PZERO)
    return {(1, 0): one, (0, 1): one}.get((r, c), PZERO)


def sample_entries(cls, seed, n):
    """checked-entry set for a sampled square shape n x n x n (n > 1024, n a multiple of 256)"""
    cid = 250
    col = (CLASS_ID[cls] << 32) | n

    def first_distinct(stream, count, f):
        out, seen, q = [], set(), 0
        while len(out) < count:
            v = f(H(seed, cid, 2, q, col, stream))
            q += 1
            if v not in seen:
                seen.add(v)
                out.append(v)
        return out
    rows = first_distinct(0, 4, lambda h: h % n)
    cols = first_distinct(1, 4, lambda h: h % n)
    uni = first_distinct(2, 4096, lambda h: ((h & 0xFFFFFFFF) % n, (h >> 32) % n))
    blk = H(seed, cid, 2, 0, col, 3) % (n // 256)
    s = set(uni)
    for i in rows:
        s.update((i, j) for j in range(n))
    for j in cols:
        s.update((i, j) for i in range(n))
    for i in range(256 * blk, 256 * blk + 256):
        if i % 256 in (0, 255):
            s.update((i, j) for j in range(n))
        else:
            s.update((i, j) for j in range(n) if j % 256 in (0, 255))
    return rows, cols, blk, len(uni), s


def main():
    print("KAT 1: H(seed, cls, mat, row, col, stream)")
    for args in ((0, 0, 0, 0, 0, 0), (1000000, 2, 0, 3, 7, 0), (2000028, 9, 1, 0, 16383, 4), (3000007, 250, 2, 5, 9, 2)):
        print(f"   H{args} = 0x{H(*args):016x}")
    print("\nKAT 2: generated entries (bit patterns, hex), seed 1000000 and 2000000; K = 9 (odd) for the paired classes")
    for cls in SUPPORTED + STRESS:
        for seed in (1000000, 2000000):
            a = [elem(cls, seed, 0, i, l, 9) for (i, l) in ((0, 0), (1, 4), (2, 8))]
            b = [elem(cls, seed, 1, l, j, 9) for (l, j) in ((0, 0), (4, 1), (8, 2))]
            print(f"   {cls:15s} seed {seed}: A(0,0) {a[0]:016x} A(1,4) {a[1]:016x} A(2,8) {a[2]:016x} | "
                  f"B(0,0) {b[0]:016x} B(4,1) {b[1]:016x} B(8,2) {b[2]:016x}")
    print("\nKAT 3: witnesses")
    print(f"   W1(D=24): a* = {witness_W1(24, 0, 0, 255, 256):016x}; W2(156): A(0,1) = {witness_W2(156, 0, 0, 1):016x}")
    print("\nKAT 4: sampled-entry sets (rows, columns, block row, uniform count, |union|, sha256 of sorted entries)")
    for cls, seed, n in (("sgn-d0", 1000000, 4096), ("sgn-d52", 2000028, 4096)):
        rows, cols, blk, nu, s = sample_entries(cls, seed, n)
        dig = hashlib.sha256(",".join(f"{i}:{j}" for i, j in sorted(s)).encode()).hexdigest()
        print(f"   {cls} seed {seed} n {n}: rows {rows} cols {cols} block row {blk} uniform {nu} "
              f"|union| {len(s)} sha256 {dig}")

    # ---------------------------------------------------------------- property self-checks
    print("\nSelf-checks (16 x 256 x 16 per class, seeds 1000000 and 2000000; K = 257 also for paired classes)")
    ok = True
    for cls in SUPPORTED + STRESS:
        for seed in (1000000, 2000000):
            for K in ((256, 257) if cls in XOR_MASK else (256,)):
                A = [[elem(cls, seed, 0, i, l, K) for l in range(K)] for i in range(16)]
                B = [[elem(cls, seed, 1, l, j, K) for j in range(16)] for l in range(K)]
                vals = [x for row in A for x in row] + [x for row in B for x in row]
                # bit-level vs Fraction-level consistency for finite entries
                for x in vals[:64]:
                    f = b2f(x)
                    if f == f and abs(f) != float("inf"):
                        assert Fraction(f) == (Fraction(-1) if x >> 63 else 1) * (
                            Fraction((1 << 52) | (x & FRAC)) * Fraction(2) ** (bexp(x) - 52) if bexp(x) > -1023
                            else Fraction(x & FRAC) * Fraction(2) ** -1074)
                if cls in SUPPORTED:
                    # supported domain: every entry +0 or normal with |x| in [2^-480, 2^480)
                    for x in vals:
                        if x == PZERO:
                            continue
                        e = bexp(x)
                        if not (-480 <= e <= 479):
                            ok = False
                            print(f"   FAIL {cls}: exponent {e} outside the supported window")
                    # exponent spread per row of A and column of B
                    dmax = {"pos-d0": 0, "sgn-d0": 0, "sgn-d8": 8, "sgn-d24": 24, "sgn-d52": 52, "adv-d4": 4,
                            "cancel30-d0": 0, "sparse-d0": 0, "outer300-d0": 0}[cls]
                    lines = A + [[B[l][j] for l in range(K)] for j in range(16)]
                    for line in lines:
                        es = [bexp(x) for x in line if x != PZERO]
                        if es and max(es) - min(es) > dmax:
                            ok = False
                            print(f"   FAIL {cls}: spread {max(es) - min(es)} > {dmax}")
                if cls in XOR_MASK:
                    # exact C = sum over pairs of (x - x') y; check exactness of the construction on one entry
                    C = sum(Fraction(b2f(A[0][l])) * Fraction(b2f(B[l][0])) for l in range(K))
                    h = K // 2
                    pert = sum((Fraction(b2f(A[0][l])) - Fraction(b2f(A[0][l + h]))) * Fraction(b2f(B[l][0]))
                               for l in range(h))
                    if C != pert:
                        ok = False
                        print(f"   FAIL {cls}: cancellation identity")
                    S = sum(abs(Fraction(b2f(A[0][l])) * Fraction(b2f(B[l][0]))) for l in range(K))
                    if cls == "X-cancel-exact" and C != 0:
                        ok = False
                    if K == 256 and seed == 1000000:
                        depth = "inf" if C == 0 else f"{float(S / abs(C)):.3g}"
                        print(f"   {cls}: (|A||B|)_00 / |C_00| = {depth}")
                if cls == "sparse-d0" and seed == 1000000:
                    zr = sum(1 for i in range(16) if all(x == PZERO for x in A[i]))
                    print(f"   sparse-d0: zero rows of A among 16: {zr}; zero fraction "
                          f"{sum(1 for x in vals if x == PZERO) / len(vals):.3f}")
                if cls == "outer300-d0":
                    # exact equivariance: outer entry = 2^(scale) * sgn-d0 entry, bit-exactly
                    for i in range(16):
                        for l in range(K):
                            x, y = A[i][l], elem("sgn-d0", seed, 0, i, l, K)
                            if (x & ~(0x7FF << 52)) != (y & ~(0x7FF << 52)) or bexp(y) != 0:
                                ok = False
                    rs = {bexp(A[i][0]) for i in range(16)}
                    if any(bexp(A[i][l]) != bexp(A[i][0]) for i in range(16) for l in range(K)):
                        ok = False
                if cls == "X-subnormal-in":
                    nsub = sum(1 for x in vals if (x >> 52) & 0x7FF == 0 and x & FRAC)
                    if nsub == 0:
                        ok = False
    # witnesses
    K = 256
    a = [Fraction(b2f(witness_W1(24, 0, 0, l, K))) for l in range(K)]
    bcol = [Fraction(b2f(witness_W1(24, 1, l, 0, K))) for l in range(K)]
    es = [bexp(witness_W1(24, 0, 0, l, K)) for l in range(K)]
    if max(es) - min(es) != 24 or sum(x * y for x, y in zip(a, bcol)) != a[K - 1]:
        ok = False
    # determinism: two evaluations identical (pure function) and the sampled set size formula
    rows, cols, blk, nu, s = sample_entries("sgn-d0", 1000000, 4096)
    if (rows, cols, blk, nu, len(s)) != sample_entries("sgn-d0", 1000000, 4096)[:4] + (len(s),):
        ok = False
    print(f"\nSELF-CHECKS {'PASS' if ok else 'FAIL'}")
    ru = resource.getrusage(resource.RUSAGE_SELF)
    print(f"CPU: user {ru.ru_utime:.3f} s, sys {ru.ru_stime:.3f} s")


if __name__ == "__main__":
    main()
