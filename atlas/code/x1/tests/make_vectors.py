"""Exact test vectors (Python big integers) for the X1 element arithmetic. Usage: python3 -I make_vectors.py out.txt"""
import random, sys
M = [256, 255, 253, 251, 247, 241, 239, 233, 229, 227, 223, 217, 211, 199, 197, 193, 191, 181, 179, 173]
MASK = (1 << 64) - 1
def mix(x):
    x ^= x >> 30; x = (x * 0xBF58476D1CE4E5B9) & MASK; x ^= x >> 27; x = (x * 0x94D049BB133111EB) & MASK; x ^= x >> 31; return x
def raw(seed, stream, i, j): return mix((seed * 0x9E3779B97F4A7C15 + (stream << 48) + (i << 24) + j) & MASK)
def uni(seed, stream, i, j, lo, hi): return lo + (((raw(seed, stream, i, j) >> 32) * (hi - lo + 1)) >> 32)
def centre(v, m):
    r = v % m
    if m == 256: return r - 256 if r >= 128 else r
    return r - m if r > (m - 1) // 2 else r
def limbs(v):
    u = v % (1 << 192); return [(u >> (64 * t)) & MASK for t in range(3)]
rng = random.Random(20261206)
out = []
for args in [(1, 0, 0, 0), (1, 1, 0, 1), (7, 3, 100, 200), (1, 2000, 4095, 0)]:
    out.append("RAW %d %d %d %d %d" % (*args, raw(*args)))
for args in [(1, 1, 5, 7, -128, 127), (1, 11, 3, 4, -32768, 32767), (1, 12, 9, 9, -2**31, 2**31 - 1), (1, 2000, 17, 0, 0, 17), (1, 3000, 5, 6, -1, 1)]:
    out.append("UNI %d %d %d %d %d %d %d" % (*args, uni(*args)))
for c in (6, 8, 10, 12, 13, 16, 20):
    P = 1
    for m in M[:c]: P *= m
    vals = [-(P // 2), P // 2 - 1, 0, -1, 1] + [rng.randrange(-(P // 2), P // 2) for _ in range(200)]
    for v in vals:
        res = [centre(v, m) for m in M[:c]]
        out.append("DEC %d %s %s" % (c, " ".join(map(str, res)), " ".join(map(str, limbs(v)))))
    for _ in range(100):   # residues of arbitrary int192 values (C1 re-conversion)
        v = rng.randrange(-(1 << 191), 1 << 191)
        out.append("RES %d %s %s" % (c, " ".join(map(str, limbs(v))), " ".join(str(centre(v, m)) for m in M[:c])))
for _ in range(500):
    v = rng.randrange(-2**31, 2**31); m = rng.choice(M); out.append("R64 %d %d %d" % (v, m, centre(v, m)))
open(sys.argv[1], "w").write("\n".join(out) + "\n")
print(len(out), "vectors")
