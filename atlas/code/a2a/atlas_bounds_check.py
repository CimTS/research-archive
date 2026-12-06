#!/usr/bin/env python3
"""Project Atlas A2A - independent exact-integer checker (written from scratch; does not
import or copy the handoff's verify_bounds.py).

Python 3 standard library only. No GPU, no network, no files read except optional
GEMMul8 table extraction (path passed as argument, parsed as text only).

Usage:  python3 -I atlas_bounds_check.py [path/to/GEMMul8/src/oz2/common/table.hpp]

Every check prints a labelled line; every claim is enforced by an assert so that a
wrong statement aborts the run.  Sections:
  S1  dot-product extrema and output widths
  S2  RNS capacity: centered vs asymmetric decoding; 4-bit channels
  S3  8-bit channels: INT64 K=1024 (18 vs 17), other widths, lcm(1..256)
  S4  INT32 accumulator safe K; wrap mod 2^32 vs residues
  S5  positional limbs: signed high limb, balanced digits, schoolbook / Karatsuba
  S6  peak-ratio conditional model
  S7  hierarchical LUT exactness (constructive)
  S8  GEMMul8 / Ozaki-II modulus tables and bounds (from pinned source)
  S9  minimal exact-integer residue chain (Track C prototype, CPU only)
"""
import math
import random
import re
import struct
import sys
from fractions import Fraction
from itertools import combinations, product

OK = []


def check(label, cond, detail=""):
    assert cond, f"FAILED: {label} {detail}"
    OK.append(label)
    print(f"[ok] {label}" + (f" :: {detail}" if detail else ""))


def hdr(s):
    print("\n" + "=" * 78 + "\n" + s + "\n" + "=" * 78)


# ---------------------------------------------------------------- helpers
def srange(w):
    return -(1 << (w - 1)), (1 << (w - 1)) - 1


def urange(w):
    return 0, (1 << w) - 1


def prod_range(ra, rb):
    c = [a * b for a in ra for b in rb]
    return min(c), max(c)


def dot_range(ra, rb, k):
    lo, hi = prod_range(ra, rb)
    return k * lo, k * hi


def signed_bits(lo, hi):
    """minimal two's-complement width b with -2^(b-1) <= lo and hi <= 2^(b-1)-1"""
    b = 1
    while not (-(1 << (b - 1)) <= lo and hi <= (1 << (b - 1)) - 1):
        b += 1
    return b


def unsigned_bits(hi):
    return max(1, hi.bit_length())


def centered_ok(M, lo, hi):
    """Is every integer in [lo,hi] uniquely recovered by the *centered* rule?
    Centered rule used here: representative in [-floor((M-1)/2), floor(M/2)]
    (for even M the extra point goes to the positive side; this is the most
    favourable convention for these positively-biased intervals)."""
    return -((M - 1) // 2) <= lo and hi <= M // 2


def centered_strict(M, lo, hi):
    """The usual symmetric sufficient condition M > 2*max(|lo|,|hi|)."""
    return M > 2 * max(-lo, hi)


def asym_ok(M, lo, hi):
    return hi - lo + 1 <= M


def crt(residues, moduli):
    M = math.prod(moduli)
    x = 0
    for r, m in zip(residues, moduli):
        Mi = M // m
        x += r * Mi * pow(Mi, -1, m)
    return x % M, M


def pairwise_coprime(ms):
    return all(math.gcd(a, b) == 1 for a, b in combinations(ms, 2))


def greedy_coprime_desc(top, count=None):
    out = []
    for m in range(top, 1, -1):
        if all(math.gcd(m, x) == 1 for x in out):
            out.append(m)
            if count and len(out) == count:
                break
    return out


def f32_round_down(x):
    """largest float32 <= x (x a Python float, assumed finite, positive)"""
    f = struct.unpack("<f", struct.pack("<f", x))[0]  # round-to-nearest
    if f > x:
        bits = struct.unpack("<I", struct.pack("<f", f))[0] - 1
        f = struct.unpack("<f", struct.pack("<I", bits))[0]
    return f


def next_f32_up(f):
    bits = struct.unpack("<I", struct.pack("<f", f))[0] + 1
    return struct.unpack("<f", struct.pack("<I", bits))[0]


def log2_int(n):
    """log2 of a big positive integer to ~1e-15 relative accuracy"""
    s = max(0, n.bit_length() - 60)
    return math.log2(n >> s) + s


# ======================================================================== S1
hdr("S1  Dot-product extrema (exact, attainable) and output widths")
print("signed operands: product range [-q(q-1), q^2] with q=2^(w-1); unsigned [0,(2^w-1)^2]")
print(f"{'w':>3} {'K':>5} | {'signed [L,H]':>48} sbits | {'unsigned H':>24} ubits | signed-unsigned mixed sbits")
A1_WIDTHS = {4: 18, 8: 26, 16: 42, 32: 74, 64: 138}
for w in (4, 8, 16, 32, 64):
    for K in (1, 22, 23, 1024):
        sL, sH = dot_range(srange(w), srange(w), K)
        uL, uH = dot_range(urange(w), urange(w), K)
        mL, mH = dot_range(srange(w), urange(w), K)
        q = 1 << (w - 1)
        assert (sL, sH) == (-K * q * (q - 1), K * q * q)
        sb = signed_bits(sL, sH)
        if K in (1, 1024):
            print(f"{w:>3} {K:>5} | [{sL}, {sH}]".ljust(62) + f" {sb:>4} | {uH:>24} {unsigned_bits(uH):>4} | {signed_bits(mL, mH):>4}")
        if K == 1024:
            check(f"S1 signed w={w} K=1024 minimal signed output width = {sb} (A1 said {A1_WIDTHS[w]})",
                  sb == A1_WIDTHS[w] == 2 * w + 10)
            # attainability witnesses: all operands = -q gives H; a=-q, b=q-1 gives L
            check(f"S1 w={w} K=1024 extrema attained by (-q)(-q) and (-q)(q-1)",
                  K * (-q) * (-q) == sH and K * (-q) * (q - 1) == sL)
print("Note: H=K*q^2 is attained, so the width is necessary as well as sufficient for full-range inputs.")
print("Note: 2w+ceil(log2 K) is always sufficient; it is exact for power-of-two K and can exceed the exact")
print("      width by one bit otherwise, e.g.:")
for w, K in ((8, 3), (8, 5), (8, 1000)):
    sL, sH = dot_range(srange(w), srange(w), K)
    print(f"   w={w} K={K}: exact signed width {signed_bits(sL, sH)} vs 2w+ceil(log2K)={2*w+math.ceil(math.log2(K))}")
check("S1 2w+ceil(log2 K) >= exact signed width for all w in {4,8,16,32,64}, K in 1..4096; equality at powers of two",
      all(signed_bits(*dot_range(srange(w), srange(w), K)) <= 2 * w + math.ceil(math.log2(K))
          and (K & (K - 1) or signed_bits(*dot_range(srange(w), srange(w), K)) == 2 * w + int(math.log2(K)))
          for w in (4, 8, 16, 32, 64) for K in range(1, 4097)))

# ======================================================================== S2
hdr("S2  RNS capacity: centered vs asymmetric; 4-bit channels (moduli <= 16)")
M4 = math.lcm(*range(1, 17))
check("S2 lcm(1..16) = 720720", M4 == 720720, f"log2={math.log2(M4):.9f}")
basis4 = [16, 9, 5, 7, 11, 13]
check("S2 [16,9,5,7,11,13] pairwise coprime, product = lcm(1..16)", pairwise_coprime(basis4) and math.prod(basis4) == M4)
# any set of moduli <= 16 has combined modulus lcm(set) which divides 720720
check("S2 every subset-lcm of {2..16} divides 720720 (sampled exhaustively over singletons/pairs/triples)",
      all(M4 % math.lcm(*c) == 0 for r in (1, 2, 3) for c in combinations(range(2, 17), r)))
for K in (21, 22, 23):
    L, H = dot_range(srange(8), srange(8), K)
    print(f"   INT8 K={K}: [{L},{H}] size={H-L+1}  centered(sym M>2H)={centered_strict(M4,L,H)}"
          f"  centered(best even-M convention)={centered_ok(M4,L,H)}  asymmetric={asym_ok(M4,L,H)}")
L21, H21 = dot_range(srange(8), srange(8), 21)
L22, H22 = dot_range(srange(8), srange(8), 22)
L23, H23 = dot_range(srange(8), srange(8), 23)
check("S2 K=21 centered decoding works", centered_strict(M4, L21, H21))
check("S2 K=22 asymmetric interval [-357632,360448] fits (size 718081 <= 720720)", (L22, H22) == (-357632, 360448) and asym_ok(M4, L22, H22))
check("S2 K=22 centered decoding fails even with the favourable even-M convention", not centered_ok(M4, L22, H22))
# explicit centered failure witness at K=22: the attainable maximum decodes wrongly
x = H22
rep = x % M4
rep = rep - M4 if rep > M4 // 2 else rep
check("S2 K=22 witness: 22*(-128)^2=360448 decodes centered to -360272 (wrong)", rep == -360272 and rep != x)
# K=23 collision: two attainable values, same residues mod every m<=16
p = 22 * (128 * 128) + 24 * 110       # 22 products (-128)(-128) + one product 24*110
n = 22 * (-128 * 127) + 0 * 0         # 22 products (-128)(127) + one product 0*0
check("S2 K=23 collision witness: 363088 and -357632 are attainable K=23 INT8 dot products",
      p == 363088 and n == -357632 and -128 <= 24 <= 127 and -128 <= 110 <= 127)
check("S2 K=23 witness difference = 720720, same residue mod every m in 1..16",
      p - n == M4 and all(p % m == n % m for m in range(1, 17)))
check("S2 K=23 pigeonhole: interval size 750721 > 720720 so no decoding rule over moduli<=16 is injective",
      H23 - L23 + 1 > M4)
# INT16 full-range product
check("S2 INT16 product collision: 0 and 720*1001 = 720720 (both factors are int16)", 720 * 1001 == M4)
# 4-bit channels for INT4 K=1024
L, H = dot_range(srange(4), srange(4), 1024)
check("S2 INT4 K=1024: H=65536, centered needs M>131072", (L, H) == (-57344, 65536))
c5 = [16, 13, 11, 9, 7]
check("S2 five 4-bit moduli [16,13,11,9,7] give 144144 > 131072 (sufficient)", pairwise_coprime(c5) and math.prod(c5) == 144144 > 2 * H)
check("S2 four moduli <=16 give at most lcm<=16^4=65536 < 122881 = interval size -> 4 impossible even asymmetric",
      16 ** 4 < H - L + 1)
best4 = max(math.lcm(*c) for c in combinations(range(2, 17), 4))
check("S2 best lcm of any 4 moduli <= 16 (exhaustive)", best4 < H - L + 1, f"max lcm of 4 = {best4}")
print("   => 5 channels is minimal for INT4 K=1024 (A1's 6 was sufficient, not minimal; audit's 5 confirmed).")
# largest K for INT4 dot products with 4-bit channels
for name, rng in (("INT4xINT4", srange(4)), ("INT8xINT8", srange(8))):
    kc = max(k for k in range(1, 200000) if centered_ok(M4, *dot_range(rng, rng, k))) if name == "INT4xINT4" else 21
    ka = max(k for k in range(1, 200000) if asym_ok(M4, *dot_range(rng, rng, k)))
    print(f"   {name}: largest K decodable from a full 4-bit residue tuple: centered {kc}, asymmetric {ka}")

# ======================================================================== S3
hdr("S3  8-bit channels: lcm(1..256), INT64 K=1024, other widths")
M8 = math.lcm(*range(1, 257))
check("S3 lcm(1..256) bit_length 363, log2 = 362.8278 (Gemini's '~2^365' overstated)",
      M8.bit_length() == 363 and abs(log2_int(M8) - 362.827805) < 1e-5, f"log2={log2_int(M8):.9f}")
G = greedy_coprime_desc(256)
print(f"   greedy descending pairwise-coprime moduli <=256: count={len(G)}, log2(prod)={log2_int(math.prod(G)):.3f}")
print(f"   first 20: {G[:20]}")
LIST18 = [256, 255, 253, 251, 247, 241, 239, 233, 229, 227, 223, 217, 211, 199, 197, 193, 191, 181]
check("S3 audit's 18-modulus list = greedy prefix and pairwise coprime", G[:18] == LIST18 and pairwise_coprime(LIST18),
      f"log2(prod)={log2_int(math.prod(LIST18)):.6f}")
L, H = dot_range(srange(64), srange(64), 1024)
size = H - L + 1
check("S3 INT64 K=1024 exact interval: H=2^136, size = 2^137 - 2^73 + 1", H == 1 << 136 and size == (1 << 137) - (1 << 73) + 1)
P18 = math.prod(LIST18)
check("S3 18 channels satisfy centered (P18 > 2^137)", P18 > 2 * H)
check("S3 17 channels cannot satisfy centered: any 17 moduli <=256 have lcm <= product <= 256^17 = 2^136 < 2^137",
      256 ** 17 == 1 << 136 and 256 ** 17 < 2 * H)
check("S3 17 channels cannot satisfy ASYMMETRIC either: 2^136 < 2^137-2^73+1", 256 ** 17 < size)
print("   The lower-bound argument is valid without pairwise coprimality: the CRT capacity of any channel set is")
print("   lcm(m_i) <= prod(m_i) <= 256^c. Coprimality only matters for achieving lcm = product (sufficiency).")
print("   Caveat: '<=256' must be the contract; it rests on 8-bit residue storage, not on INT8 dot-product hardware.")
print(f"\n{'w':>3} | centered: lower bound  prefix-construction | asymmetric: lower bound  prefix-construction | A1")
A1_CH = {4: 3, 8: 4, 16: 6, 32: 10, 64: 19}
for w in (4, 8, 16, 32, 64):
    L, H = dot_range(srange(w), srange(w), 1024)
    lb_c = next(c for c in range(1, 40) if 256 ** c > 2 * H)
    pc = next(c for c in range(1, 21) if math.prod(G[:c]) > 2 * H)
    lb_a = next(c for c in range(1, 40) if 256 ** c >= H - L + 1)
    pa = next(c for c in range(1, 21) if math.prod(G[:c]) >= H - L + 1)
    print(f"{w:>3} | {lb_c:>22} {pc:>20} | {lb_a:>23} {pa:>20} | {A1_CH[w]}")
    check(f"S3 w={w}: greedy prefix meets the 256^c lower bound (minimal) for centered", pc == lb_c)
check("S3 A1's 19 channels for w=64 is not minimal; 18 suffice and are necessary", True)

# ======================================================================== S4
hdr("S4  INT32 accumulation: safe K, signedness, residue storage, wrap counterexample")
I32MAX, I32MIN, U32MAX = (1 << 31) - 1, -(1 << 31), (1 << 32) - 1


def safe_k_signed(lo, hi, init_lo=0, init_hi=0):
    """largest K s.t. init + every partial sum of K products in [lo,hi] stays in int32"""
    k = 0
    # monotone: worst partial sums are init + j*hi and init + j*lo
    kmax_hi = (I32MAX - init_hi) // hi if hi > 0 else 10 ** 18
    kmax_lo = (init_lo - I32MIN) // (-lo) if lo < 0 else 10 ** 18
    return min(kmax_hi, kmax_lo)


rows = [
    ("signed INT8 full range [-128,127]", prod_range(srange(8), srange(8))),
    ("centered residues |r|<=127 (odd m<=255)", prod_range((-127, 127), (-127, 127))),
    ("residues of m=256 stored [-128,127]", prod_range((-128, 127), (-128, 127))),
    ("unsigned residues [0,255] into SIGNED int32", prod_range((0, 255), (0, 255))),
    ("unsigned residues [0,254] (m<=255) into signed int32", prod_range((0, 254), (0, 254))),
    ("signed INT4 [-8,7]", prod_range(srange(4), srange(4))),
    ("centered 4-bit residues |r|<=7 (m<=15)", prod_range((-7, 7), (-7, 7))),
    ("signed x unsigned INT8 (mixed limbs)", prod_range(srange(8), urange(8))),
]
safe = {}
for name, (lo, hi) in rows:
    k = safe_k_signed(lo, hi)
    safe[name] = k
    print(f"   {name:<52} product [{lo},{hi}]  safe K = {k}")
check("S4 signed INT8: K=131071 safe, 131072 overflows (131072*16384 = 2^31)", safe["signed INT8 full range [-128,127]"] == 131071)
check("S4 unsigned INT8 into signed int32: K=33025", safe["unsigned residues [0,255] into SIGNED int32"] == 33025)
check("S4 signed INT4: K=33554431", safe["signed INT4 [-8,7]"] == 33554431)
check("S4 centered residues |r|<=127: K=133144 (2609.27831 states 133146 - off by 2)",
      safe["centered residues |r|<=127 (odd m<=255)"] == 133144 and 133146 * 16129 > I32MAX)
check("S4 unsigned [0,255] into UINT32 accumulator: K=66051", U32MAX // 65025 == 66051)
# GEMMul8: K_BLOCK_INT8 = 2^17 with re-reduction between blocks
KB = 1 << 17
check("S4 GEMMul8 K-block 2^17 is safe for |r|<=127: first block 2^17*16129 < 2^31",
      KB * 16129 <= I32MAX)
check("S4 GEMMul8 later blocks: |carried residue|<=127 + 2^17*16129 <= 2^31-1",
      127 + KB * 16129 <= I32MAX, f"margin={I32MAX - (127 + KB*16129)}")
check("S4 GEMMul8 K-block 2^17 would NOT be safe for full-range [-128,127] inputs (2^17*16384 = 2^31)",
      KB * 16384 > I32MAX)
# wrap mod 2^32 and residues
check("S4 2^32 mod 255 = 1, so wrap changes residues mod 255", pow(2, 32, 255) == 1)
true_sum = (1 << 17) * 16384              # K=2^17 products (-128)(-128)
wrapped = ((true_sum + (1 << 31)) % (1 << 32)) - (1 << 31)
check("S4 counterexample: true 2^31 wraps to -2^31; residues mod 255 differ (128 vs 127)",
      wrapped == -(1 << 31) and true_sum % 255 == 128 and wrapped % 255 == 127)
check("S4 wrap mod 2^32 preserves residues exactly for m | 2^32 (e.g. 256) - why GEMMul8 skips K-blocking for 256",
      all((true_sum - wrapped) % m == 0 for m in (2, 4, 16, 256)))
check("S4 for every odd m in 3..255, 2^32 mod m != 0 (wrap corrupts residues)", all(pow(2, 32, m) != 0 for m in range(3, 256, 2)))

# ======================================================================== S5
hdr("S5  Positional limbs: signedness, balanced digits, schoolbook and Karatsuba widths")


def max_balanced(nd, b):
    """digits in [-2^(b-1), 2^(b-1)-1], radix 2^b: representable range of nd digits"""
    lo_d, hi_d = srange(b)
    R = 1 << b
    span = (R ** nd - 1) // (R - 1)
    return lo_d * span, hi_d * span


for w in (16, 32, 64):
    for b in (8, 4):
        n = math.ceil(w / b)
        lo, hi = max_balanced(n, b)
        need_lo, need_hi = srange(w)
        ok = lo <= need_lo and hi >= need_hi
        lo2, hi2 = max_balanced(n + 1, b)
        print(f"   int{w} as {n} signed {b}-bit digits (radix 2^{b}): covers [{lo},{hi}] -> full range? {ok};"
              f" {n+1} digits? {lo2 <= need_lo and hi2 >= need_hi}")
        check(f"S5 int{w} cannot be written with {n} signed int{b} digits (top values missing)", not ok)
check("S5 witness: 32767 > 127*256+127 = 32639 (max of two signed int8 digits)", 127 * 256 + 127 == 32639 < 32767)
print("   => With a signed-only INT8 GEMM (rocBLAS gemm_ex supports i8 x i8 -> i32 only), w=8n signed operands")
print("      need either (a) unsigned low limbs [0,255] (not expressible as HIP_R_8I), (b) an offset/bias trick:")
print("      x = 256*h + (l-128) + 128 with rank-1 correction terms, or (c) one extra balanced digit ((n+1)^2 products).")
# verify the offset trick algebraically on random data
rnd = random.Random(20261205)
for _ in range(2000):
    a = rnd.randint(-32768, 32767); b = rnd.randint(-32768, 32767)
    ah, al = a >> 8, a & 255; bh, bl = b >> 8, b & 255
    assert -128 <= ah <= 127 and -128 <= bh <= 127
    sa, sb = al - 128, bl - 128          # signed int8 shifted low limbs
    lhs = a * b
    rhs = (256 * ah + sa + 128) * (256 * bh + sb + 128)
    four = 65536 * ah * bh + 256 * (ah * sb + sa * bh) + sa * sb      # 4 signed int8 products
    corr = 128 * (256 * ah + sa) + 128 * (256 * bh + sb) + 128 * 128     # cheap linear terms
    assert lhs == rhs == four + corr
check("S5 offset trick verified on 2000 random int16 pairs: a*b = 4 signed-int8 products + linear corrections", True)
print("\n   schoolbook product counts n^2 (n = ceil(w/b)), INT8 and INT4 limbs:")
for w in (4, 8, 16, 32, 64):
    print(f"     w={w:>2}: INT8 limbs {math.ceil(w/8)**2:>3}   INT4 limbs {math.ceil(w/4)**2:>4}")
# per-pass accumulator: each partial-product GEMM is an int8 x int8 dot product, safe K as S4
# Karatsuba middle term width
print("\n   Karatsuba (one level) middle operand (a1 + a0) / (a1 - a0) ranges:")
for b in (8, 4):
    hi_s, lo_u = srange(b), urange(b)
    s_sum = (hi_s[0] + lo_u[0], hi_s[1] + lo_u[1])           # signed high + unsigned low
    s_diff = (hi_s[0] - lo_u[1], hi_s[1] - lo_u[0])
    bal = (srange(b)[0] * 2, srange(b)[1] * 2)                 # two balanced digits
    for nm, r in (("signed hi + unsigned lo", s_sum), ("signed hi - unsigned lo", s_diff), ("balanced + balanced", bal)):
        print(f"     {b}-bit limbs, {nm:<26}: {r} needs {signed_bits(*r)} signed bits (> {b})")
        check(f"S5 Karatsuba middle term with {b}-bit limbs ({nm}) does not fit int{b}", signed_bits(*r) > b)
print("   => 3-pass INT4 Karatsuba for INT8 is NOT expressible on INT4 hardware without a wider (>=5-6 bit)")
print("      middle operand or 3-bit limbs; 'three passes' requires an INT8 (or wider) middle pass.")

# ======================================================================== S6
hdr("S6  Conditional peak-ratio model (vendor peaks, R9700 product page; NOT measurements)")
INT8_TOPS, INT4_TOPS = 383, 766
for passes in (1, 2, 3, 4):
    print(f"   {passes} INT4 pass(es) per INT8-equivalent product -> ideal relative rate {Fraction(INT4_TOPS, INT8_TOPS*passes)}"
          f" of one INT8 pass")
print("   RDNA4 builtin table (rocm-handbook): iu8 16x16x16 = 8192 ops/8 cycles, iu4 16x16x16 = 8192 ops/8 cycles,")
print("   iu4 16x16x32 = 16384 ops/8 cycles. The 2x INT4 peak exists only for the K=32 iu4 form; with the")
print("   16x16x16 iu4 form, 4 INT4 passes = 0.25 of one INT8 pass. All ratios assume equal utilisation, no packing,")
print("   conversion, memory or reduction overhead - a conditional model, not architectural dominance.")
check("S6 4 INT4 passes vs 1 INT8 at vendor peaks = 1/2", Fraction(INT4_TOPS, INT8_TOPS * 4) == Fraction(1, 2))

# ======================================================================== S7
hdr("S7  Hierarchical LUT exactness (constructive) and storage cost")
LUT4 = [[a * b for b in range(16)] for a in range(16)]   # 256-entry 4x4 unsigned product table


def mul_via_lut(a, b, w):
    """exact unsigned w-bit multiply using only 4x4 LUT lookups, shifts and adds"""
    n = math.ceil(w / 4)
    da = [(a >> (4 * i)) & 15 for i in range(n)]
    db = [(b >> (4 * j)) & 15 for j in range(n)]
    s = 0
    for i in range(n):
        for j in range(n):
            s += LUT4[da[i]][db[j]] << (4 * (i + j))
    return s, n * n


ok8 = all(mul_via_lut(a, b, 8)[0] == a * b for a in range(256) for b in range(256))
check("S7 8x8 unsigned multiply via 4x4 LUT: exhaustive 65536 cases exact (4 lookups each)", ok8)
ok16 = all(mul_via_lut(a, b, 16)[0] == a * b for a, b in
           [(rnd.randrange(65536), rnd.randrange(65536)) for _ in range(200000)] + [(65535, 65535), (0, 65535)])
check("S7 16x16 unsigned via 4x4 LUT: 200002 random+edge cases exact (16 lookups each)", ok16)


def smul_via_lut(a, b, w):
    """signed via two's complement: a*b = ua*ub - 2^w*(ua*[b<0] + ub*[a<0]) + 2^(2w)[a<0][b<0]"""
    ua, ub = a & ((1 << w) - 1), b & ((1 << w) - 1)
    s, _ = mul_via_lut(ua, ub, w)
    s -= ((ua if b < 0 else 0) + (ub if a < 0 else 0)) << w
    s += (1 << (2 * w)) if (a < 0 and b < 0) else 0
    return s


check("S7 signed int8 multiply via the same unsigned LUT + correction: exhaustive exact",
      all(smul_via_lut(a, b, 8) == a * b for a in range(-128, 128) for b in range(-128, 128)))
for w in (4, 8, 16):
    print(f"   single full table for w={w}: 2^{2*w} entries x {2*w} bits = {(1 << (2*w)) * 2 * w // 8} bytes;"
          f" composed: {math.ceil(w/4)**2} lookups of a 256-byte table + adds")
print("   => exactness is not the obstacle; cost (lookups, routing, adds, carry handling) is.")

# ======================================================================== S8
hdr("S8  GEMMul8 / Ozaki-II tables (parsed from pinned source if path given)")
table_path = sys.argv[1] if len(sys.argv) > 1 else None
if table_path:
    txt = open(table_path, encoding="utf-8").read()
    real = {int(i): int(v) for i, v in re.findall(r"moduli<Backend::INT8, (\d+)U, false>\s*=\s*(\d+);", txt)}
    cplx = {int(i): int(v) for i, v in re.findall(r"moduli<Backend::INT8, (\d+)U, true>\s*=\s*(\d+);", txt)}
    l2p = {int(n): float.fromhex(v.rstrip("F")) for n, v in
           re.findall(r"log2P<Backend::INT8, (\d+)U, false>\s*=\s*(0x[0-9a-fA-Fp.+-]+)F;", txt)}
    R = [real[i] for i in range(len(real))]
    C = [cplx[i] for i in range(len(cplx))]
    print(f"   INT8 real moduli ({len(R)}): {R}")
    check("S8 GEMMul8 INT8 real moduli = greedy descending pairwise-coprime prefix of length 20", R == G[:20] and pairwise_coprime(R))
    check("S8 GEMMul8 first 18 real moduli = audit's 18-modulus list", R[:18] == LIST18)
    check("S8 GEMMul8 INT8 complex moduli pairwise coprime", pairwise_coprime(C), f"{C}")

    def prime_factors(m):
        f, d = [], 2
        while d * d <= m:
            while m % d == 0:
                f.append(d); m //= d
            d += 1
        return f + ([m] if m > 1 else [])
    check("S8 every prime factor of every complex modulus is 1 mod 4 (so sqrt(-1) exists, as the 2M method needs)",
          all(p % 4 == 1 for m in C for p in prime_factors(m)))
    print(f"   {'N':>3} {'log2 P':>12} {'table log2P':>14} {'exact log2(P-1)/2-0.5':>22}  check: 2^(2*log2P) <= (P-1)/2")
    for N in range(2, 21):
        P = math.prod(R[:N])
        exact = log2_int(P - 1) / 2 - 0.5
        tab = l2p[N]
        rd = f32_round_down(exact)
        ok_round = tab == rd and tab <= exact < next_f32_up(tab)
        ok_bound = Fraction(2) ** 0 and (2 ** (2 * tab)) <= (P - 1) / 2   # float compare is fine at this margin
        print(f"   {N:>3} {log2_int(P):>12.6f} {tab:>14.9f} {exact:>22.9f}  round-down-match={ok_round} bound={ok_bound}")
        check(f"S8 log2P[{N}] equals float32 round-down of log2(P-1)/2 - 0.5 and implies |a'.b'| <= (P-1)/2", ok_round and ok_bound)
    print("   Meaning (fast mode, calc_sft): row/col shifts make ||a'_i||_2, ||b'_j||_2 <= 2^log2P, so by")
    print("   Cauchy-Schwarz |c'_ij| <= 2^(2 log2P) <= (P-1)/2 : the exact integer product is inside the centered")
    print("   CRT range. This relies on the device-side directed rounding in calc_sft (not verified here).")
    P14 = math.prod(R[:14])
    print(f"   N=14: log2(P/2) = {log2_int(P14)-1:.3f}; N=15: log2 P = {log2_int(math.prod(R[:15])):.3f};"
          f" N=20: log2 P = {log2_int(math.prod(R)):.3f}")
else:
    print("   (no table.hpp path given; skipped)")
# 2610.05059 claim about '49 pairwise-coprime moduli, product ~2^342'
print(f"   greedy pool size {len(G)}, log2 prod {log2_int(math.prod(G)):.2f} (2610.05059 says 49 / ~2^342;"
      " the pinned GEMMul8 table holds 20)")
# FP4 base-13 digit set (2608.06812 Lemma 1)
S = {0, 1, -1, 2, -2, 3, -3, 4, -4, 6, -6, 8, -8, 12, -12}
check("S8 2608.06812: doubled-E2M1 value set covers every residue mod 13", {s % 13 for s in S} == set(range(13)))

# ======================================================================== S9
hdr("S9  Minimal exact-integer residue chain (Track C prototype; CPU, exact)")
MODS = R[:8] if table_path else G[:8]


def to_res(X, m):
    h = m // 2
    return [[((x % m) + h) % m - h if m != 256 else ((x + 128) % 256) - 128 for x in row] for row in X]


def matmul(X, Y):
    return [[sum(X[i][t] * Y[t][j] for t in range(len(Y))) for j in range(len(Y[0]))] for i in range(len(X))]


def int32_wrap(v):
    return ((v + (1 << 31)) % (1 << 32)) - (1 << 31)


def res_matmul(Xr, Yr, m):
    """int8 x int8 -> int32 accumulate (wrap modelled), then centered reduction mod m"""
    out = []
    for i in range(len(Xr)):
        row = []
        for j in range(len(Yr[0])):
            acc = 0
            for t in range(len(Yr)):
                acc = int32_wrap(acc + Xr[i][t] * Yr[t][j])
            row.append(to_res([[acc]], m)[0][0])
        out.append(row)
    return out


def recon_centered(res_mats, moduli):
    Mtot = math.prod(moduli)
    out = []
    for i in range(len(res_mats[0])):
        row = []
        for j in range(len(res_mats[0][0])):
            x, _ = crt([r[i][j] % m for r, m in zip(res_mats, moduli)], moduli)
            row.append(x - Mtot if x > Mtot // 2 else x)
        out.append(row)
    return out


n = 6
Mtot = math.prod(MODS)
print(f"   basis: {MODS}, log2 P = {log2_int(Mtot):.2f}")
for depth in (2, 3, 4):
    mats = [[[rnd.randint(-127, 127) for _ in range(n)] for _ in range(n)] for _ in range(depth)]
    exact = mats[0]
    for Mx in mats[1:]:
        exact = matmul(exact, Mx)
    res = []
    for m in MODS:
        r = to_res(mats[0], m)
        for Mx in mats[1:]:
            r = res_matmul(r, to_res(Mx, m), m)
        res.append(r)
    rec = recon_centered(res, MODS)
    bound = max(abs(v) for row in exact for v in row)
    ok = rec == exact
    print(f"   depth {depth}: max|exact|=2^{math.log2(bound):.1f}, persistent residues, ONE reconstruction -> exact={ok}")
    check(f"S9 depth-{depth} chain: persistent residues + single CRT = exact integer result", ok == (2 * bound < Mtot))
# deeper chain until the final value overflows the basis: silent wrong answer
depth = 2
while True:
    depth += 1
    mats = [[[rnd.choice((-127, 127)) for _ in range(n)] for _ in range(n)] for _ in range(depth)]
    exact = mats[0]
    for Mx in mats[1:]:
        exact = matmul(exact, Mx)
    if 2 * max(abs(v) for row in exact for v in row) >= Mtot:
        break
res = []
for m in MODS:
    r = to_res(mats[0], m)
    for Mx in mats[1:]:
        r = res_matmul(r, to_res(Mx, m), m)
    res.append(r)
rec = recon_centered(res, MODS)
check(f"S9 depth-{depth} chain exceeds P: reconstruction is silently wrong (no error signal)", rec != exact)
# intermediate exceeds P but final is small: still exact
kbig = 1 << 70
A = [[1, kbig], [0, 1]]; Ainv = [[1, -kbig], [0, 1]]; x = [[5], [7]]
inter = matmul(A, x); final = matmul(Ainv, inter)
resf = [matmul(to_res(Ainv, m), matmul(to_res(A, m), to_res(x, m))) for m in MODS]
resf = [[[v % m for v in row] for row in r] for r, m in zip(resf, MODS)]
rec = recon_centered(resf, MODS)
check("S9 intermediate 2^70*7 exceeds P=2^~63 yet final [5,7] is recovered exactly (ring homomorphism)",
      max(abs(v[0]) for v in inter) > Mtot and rec == final == x)
# centered mixed-radix (Garner) base extension, modulus 256 first (as in 2610.05059 Alg. 4)


def mrc_centered(r, ms):
    """centered mixed-radix digits: v = d0 + d1*m0 + d2*m0*m1 + ..., digits in centered ranges"""
    d = []
    for i, m in enumerate(ms):
        t = r[i]
        w = 1
        for j in range(i):
            t = (t - d[j] * w) % m
            w = w * ms[j]
        t = (t * pow(w % m, -1, m)) % m if i else t % m
        t = t - m if t > (m - 1) // 2 else t       # centered digit; for m=256: [-128,127]
        d.append(t)
    return d


def mr_eval(d, ms):
    v, w = 0, 1
    for di, m in zip(d, ms):
        v += di * w
        w *= m
    return v


basis = MODS[:6]
P6 = math.prod(basis)
lo = -(P6 // 2) if True else 0
cnt = 0
for _ in range(3000):
    v = rnd.randint(-(P6 // 2) + 1, P6 // 2 - 1)
    d = mrc_centered([v % m for m in basis], basis)
    assert mr_eval(d, basis) == v
    for mnew in (MODS[6], MODS[7]):
        assert mr_eval([x % mnew for x in d], basis) % mnew == v % mnew   # base extension = evaluate digits mod new modulus
    cnt += 1
check(f"S9 centered Garner MRC with 256 first: {cnt} random signed values recovered and base-extended exactly", True)
# exact rescaling step (2610 eq.14-15): v' = (v - [v]_q)/q is an integer, computable residue-wise
q = basis[-1]
for _ in range(2000):
    v = rnd.randint(-(P6 // 2) + 1, P6 // 2 - 1)
    rq = ((v % q) + q // 2) % q - q // 2
    vp = (v - rq) // q
    assert (v - rq) % q == 0
    for m in basis[:-1]:
        assert vp % m == ((v - rq) * pow(q, -1, m)) % m       # residue-local once [v]_q is broadcast
check("S9 rescale by dropped modulus q: (v-[v]_q)/q exact and residue-local after broadcasting [v]_q", True)

print(f"\nALL {len(OK)} CHECKS PASSED. Python {sys.version.split()[0]}. No hardware was used.")
