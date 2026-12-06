#!/usr/bin/env python3
"""Track B feasibility: CPU cost model (arithmetic only, stdlib only, no timing, no I/O except stdout).

Usage: python3 -I trackB_cost_model.py > trackB_cost_model.out

Part A reproduces the Amendment 2 section 5.2 planning number (6.1e12 exact multiply-adds,
560-730 CPU-hours) from its stated formula.  Part B lists work that formula leaves out.
Part C recomputes the work under the optimized methodology of the proposal (one exact reference
per (shape, class, seed), shared by all 18 (mode, N) records; compiled reference and generator).
Part D projects CPU-hours under ASSUMED throughputs (every rate here is an assumption until the
feasibility experiment measures it), and prints the break-even rates for the 100 CPU-hour threshold.
"""
import resource
import time

t0 = time.process_time()

MODES, NS, CLASSES, SEEDS = 2, 9, 9, 8          # A2 section 5.2: modes, N = 12..20, 9 classes, >= 8 seeds
CELLS_MN = MODES * NS                             # 18 (mode, N) combinations
SQUARE = (256, 512, 1024, 4096, 8192, 16384)
KBLOCK = (131072, 131073, 262144)                 # m = n = 32
S_UNIFORM = 4096
PY_RATE = (0.33e-6, 0.43e-6)                      # s per exact multiply-add, research host, Python Fraction (P L183)


def w_square(n, boundary_per_n=0):
    """Exact multiply-adds for one reference of an n x n x n record (A2 section 5.2 formula)."""
    if n <= 1024:
        return n ** 3                              # exhaustive-exact
    return (S_UNIFORM + 8 * n + boundary_per_n * n) * n   # 4096 uniform + 4 rows + 4 cols (+ boundary entries)


def w_kblock(k):
    return 32 * 32 * k


def entries_checked(n):
    return n * n if n <= 1024 else S_UNIFORM + 8 * n


def gen_entries_square(n):
    # exhaustive: all of A and B; sampled: full rows need all of B, full columns need all of A
    return 2 * n * n


def gen_entries_kblock(k):
    return 2 * 32 * k


def per_pair_work(boundary_per_n=0):
    mac = sum(w_square(n, boundary_per_n) for n in SQUARE) + sum(w_kblock(k) for k in KBLOCK)
    gen = sum(gen_entries_square(n) for n in SQUARE) + sum(gen_entries_kblock(k) for k in KBLOCK)
    chk = sum(entries_checked(n) for n in SQUARE) + 32 * 32 * len(KBLOCK)
    return mac, gen, chk


def h(x):
    return x / 3600.0


print("=" * 78)
print("PART A  Amendment 2 section 5.2 planning number, recomputed from its formula")
print("=" * 78)
rec_per_shape = MODES * NS * CLASSES * SEEDS
print(f"calibration records per shape = 2 x 9 x 9 x 8 = {rec_per_shape}")
tot = 0
for n in SQUARE:
    w = w_square(n)
    tot += rec_per_shape * w
    print(f"  n = {n:5d}: {w:.4e} MAC/record  x {rec_per_shape} = {rec_per_shape * w:.4e}")
for k in KBLOCK:
    w = w_kblock(k)
    tot += rec_per_shape * w
    print(f"  32x32x{k}: {w:.4e} MAC/record  x {rec_per_shape} = {rec_per_shape * w:.4e}")
print(f"total = {tot:.4e} exact MAC")
print(f"CPU-hours at {PY_RATE[0]*1e6:.2f}-{PY_RATE[1]*1e6:.2f} us/MAC = {h(tot*PY_RATE[0]):.0f}-{h(tot*PY_RATE[1]):.0f}"
      "   (A2 says about 6.1e12 and 560-730: reproduced)")
share16k = rec_per_shape * w_square(16384) / tot
share1k = rec_per_shape * w_square(1024) / tot
print(f"share of n = 16384: {share16k:.1%};  n = 1024: {share1k:.1%}")
A_TOTAL = tot

print()
print("=" * 78)
print("PART B  Work the 560-730 figure leaves out (same unoptimized method)")
print("=" * 78)
# (1) evaluation grid: P 8.2 square grid 2 x 9 x 6 x 9 = 972 records (1 evaluation seed each, the minimum),
#     plus the K-blocking evaluation of A2 5.5: 2 x 9 x 3 x 9 = 486 records.
ev_sq = MODES * NS * CLASSES * sum(w_square(n) for n in SQUARE)
ev_kb = MODES * NS * CLASSES * sum(w_kblock(k) for k in KBLOCK)
print(f"(1) evaluation grid, 1 seed per point: {ev_sq + ev_kb:.4e} MAC = "
      f"{h((ev_sq+ev_kb)*PY_RATE[0]):.0f}-{h((ev_sq+ev_kb)*PY_RATE[1]):.0f} CPU-h")
# (2) the denominator (|A||B|)_ij of rho on every checked entry: one more K-term exact dot per entry
print(f"(2) (|A||B|)_ij for rho, if computed with the same exact method: up to x2 on all of the above")
# (3) input regeneration in Python (counter-based generator; A2 does not cost it)
gen_cal = rec_per_shape * (sum(gen_entries_square(n) for n in SQUARE) + sum(gen_entries_kblock(k) for k in KBLOCK))
for tg in (0.3e-6, 1.0e-6):
    print(f"(3) Python input regeneration, {gen_cal:.3e} entries at {tg*1e6:.1f} us (ASSUMED): {h(gen_cal*tg):.0f} CPU-h")
# (4) boundary entries (P 8.2: padding/tile boundaries in one block row), not in the A2 formula
b_extra = rec_per_shape * sum(w_square(n, 4) - w_square(n) for n in SQUARE if n > 1024)
print(f"(4) boundary entries, ASSUMED ~4n entries per sampled record: {b_extra:.3e} MAC = "
      f"{h(b_extra*PY_RATE[0]):.0f}-{h(b_extra*PY_RATE[1]):.0f} CPU-h")
lo_full = (A_TOTAL + ev_sq + ev_kb + b_extra) * PY_RATE[0] + gen_cal * 0.3e-6
hi_full = 2 * (A_TOTAL + ev_sq + ev_kb + b_extra) * PY_RATE[1] + gen_cal * 1.0e-6 * 1.125
print(f"=> unoptimized method, all of it: about {h(lo_full):.0f}-{h(hi_full):.0f} CPU-h (not 560-730)")

print()
print("=" * 78)
print("PART C  Optimized methodology: work counts (exact, no throughput assumptions)")
print("=" * 78)
for bpn in (0, 4):
    mac, gen, chk = per_pair_work(bpn)
    print(f"boundary entries per n = {bpn}: per (class, seed) matrix family over all 9 shapes:"
          f" {mac:.4e} MAC, {gen:.4e} generated entries, {chk:.4e} checked entries per record set")
mac0, gen0, chk0 = per_pair_work(4)
PAIRS_CAL = CLASSES * SEEDS            # 72 matrix families, each used by all 18 (mode, N) cells
PAIRS_EV = CLASSES * 1                 # 9 evaluation families (1 evaluation seed per (shape, class))
PAIRS = PAIRS_CAL + PAIRS_EV
MAC_OPT = PAIRS * mac0
GEN_OPT = PAIRS * gen0
CMP_OPT = PAIRS * CELLS_MN * chk0      # each checked entry compared against 18 outputs
print(f"families: calibration {PAIRS_CAL}, evaluation {PAIRS_EV}; total {PAIRS}")
print(f"optimized exact MAC total  = {MAC_OPT:.4e}  (reduction x{(A_TOTAL+ev_sq+ev_kb+b_extra)/MAC_OPT:.1f}"
      f" against Part A + B(1) + B(4))")
print(f"optimized generated entries = {GEN_OPT:.4e}")
print(f"entry comparisons (18 outputs per reference entry) = {CMP_OPT:.4e}")
print("reuse factor from sharing references across (mode, N): exactly 18 (reference does not depend on mode or N)")

print()
print("=" * 78)
print("PART D  CPU-hour projection under ASSUMED rates (to be replaced by measured rates)")
print("=" * 78)
SCEN = {
    #            t_mac   c_w   t_gen   t_cmp
    "optimistic":  (2e-9, 1.10, 2e-9, 20e-9),
    "central":     (5e-9, 1.25, 5e-9, 50e-9),
    "pessimistic": (20e-9, 2.00, 20e-9, 200e-9),
    "python-ref":  (0.43e-6, 2.00, 1.0e-6, 1.0e-6),
}
print("t_mac: s per exact multiply-add of the reference; c_w: factor for the (|A||B|) denominator;")
print("t_gen: s per generated input entry; t_cmp: s per (entry, output) comparison.  ALL ASSUMED.")
print("contention factor applied separately: x1 (idle host) and x2 (shared host, SMT sibling busy) ASSUMED")
for name, (tm, cw, tg, tc) in SCEN.items():
    cpu = MAC_OPT * tm * cw + GEN_OPT * tg + CMP_OPT * tc
    print(f"  {name:11s}: ref {h(MAC_OPT*tm*cw):8.2f} h + gen {h(GEN_OPT*tg):6.2f} h + cmp {h(CMP_OPT*tc):5.2f} h"
          f" = {h(cpu):8.2f} CPU-h  (x2 contention: {h(2*cpu):8.2f})")
# break-even: what t_mac would make the optimized total reach 100 CPU-hours (central other terms, x2 contention)?
for X in (100.0,):
    rest = GEN_OPT * 5e-9 + CMP_OPT * 50e-9
    tm_be = (X * 3600 / 2 - rest) / (MAC_OPT * 1.25)
    print(f"break-even t_mac for {X:.0f} CPU-h (central c_w, t_gen, t_cmp; x2 contention): {tm_be*1e9:.0f} ns per exact MAC")
    tm_be1 = (X * 3600 - rest) / (MAC_OPT * 1.25)
    print(f"break-even t_mac for {X:.0f} CPU-h (no contention factor): {tm_be1*1e9:.0f} ns per exact MAC")

print()
print("=" * 78)
print("PART E  Feasibility experiment CPU budget (planned; ASSUMED rates only size the counts)")
print("=" * 78)
plan = [
    ("E0 build (cc -O2, one file)", 10),
    ("E1 correctness gate vs Python Fraction reference", 30),
    ("E2 exact dot throughput: 9 classes x 3 K x 5 reps x >= 0.5 s, two kernels", 2 * 9 * 3 * 5 * 0.5),
    ("E3 generator throughput: 9 classes x 5 reps x 0.2 s", 9 * 5 * 0.2),
    ("E4 fused sampled-row kernel: n = 16384, 1024 columns, 3 classes x 3 reps", 3 * 3 * 2.0),
    ("E5 exhaustive n = 256 and K-block 32x32x131073: 3 classes x 3 reps", 3 * 3 * 1.5),
    ("E6 Python Fraction reference re-measured on this host (P L183): 2 classes x 2 K x 5 reps", 2 * 2 * 5 * 1.0),
    ("canary loop before/after every block (~40 x 0.25 s)", 40 * 0.25),
]
s = 0
for name, sec in plan:
    s += sec
    print(f"  {sec:6.0f} s  {name}")
print(f"  total planned about {s:.0f} CPU-s = {s/60:.1f} CPU-min; hard cap 30 CPU-min (abort rule)")

ru = resource.getrusage(resource.RUSAGE_SELF)
print()
print(f"self CPU time: process_time {time.process_time()-t0:.3f} s; rusage user {ru.ru_utime:.3f} s sys {ru.ru_stime:.3f} s")
