# Project Atlas — Track B computational-feasibility report (Q1C §3–§4)

| Field | Value |
|---|---|
| Date | 2026-12-05 (host local time; ledger timestamps in UTC) |
| Authority | `Q1C/OWNER-Q1C-AUTHORIZATION.md` §3–§4 ("owner §3", "owner §4"). The experiment executes `Q1/trackB/TRACKB-FEASIBILITY-PROPOSAL.md` ("the proposal", "Prop §n"). |
| Scope | Small, single-threaded CPU experiment only. No GPU, no device query, no network, no installs. Full Track B calibration is **not** started and remains unauthorized. |
| Files | Everything is in `Q1C/trackB/`. All paths here are relative to the Atlas directory. No file outside `Q1C/trackB/` was created or modified. |
| CPU used | **173 CPU-s (2.9 CPU-min)** in total, including builds, development runs, the gate and all measurements (`out/cpu_accounting.txt`). Planned about 4 CPU-min; hard ceiling 60 CPU-min. |

Labels: **[MEAS]** measured here with CPU time; **[AN]** analytical; **[EX]** exact count; **[ASSUMED]** not measured, with its effect on the total stated in §8.4.

---

## 0. Summary

| Question | Answer |
|---|---|
| Is the compiled reference exact? | **Yes.** It was compared bit for bit with the existing exact `Fraction` implementation (`A2A/scripts/calibrate_reference_cost.py`, `exact_dot`, executed verbatim from the hash-checked file). **0 mismatches in 60,916 compared values** (RN(C), RN(\|A\|\|B\|), RN(C − Ĉ), ⌈log₂ρ⌉, ulp distance) over **1,775 cases**: 292 constructed edge cases and 1,483 samples from all 9 input classes at K = 1 to 262,144. A reversed-order recomputation of every case also agreed. **All 9 deliberately wrong references were caught** (§3). |
| Exact reference throughput | **3.6–4.6 ns per multiply-add** [MEAS] for C and (\|A\|\|B\|) together, on all 9 classes and K = 256 to 262,144. The worst single measurement was 4.81 ns. The Python `Fraction` reference on this host runs at 347–530 ns per multiply-add, so the compiled one is about 75–115× faster. |
| Contention on the shared host | κ = 1.005–1.086 per block (median 1.027) [MEAS]. The 1-minute load average was 6.8–7.7 against a gate of 12. Every block passed on its first attempt. |
| Scaling | Linear in K: t(131072)/t(1024) = 0.94–1.01 for every class. The only deviation is a fixed per-dot cost of about 0.2 µs, which raises the per-MAC rate at K = 256 by about 20%. Cost does not grow with exponent spread (0 to 1,200 bits: 3.78–4.02 ns). The end-to-end kernels match the rate model within 0.92–1.13× (G2 PASS). |
| Reuse | The exact reference depends only on (A, B) and the entry set, not on mode or N. One reference per (shape, class, seed) therefore serves all 18 (mode, N) cells exactly. The frozen evaluator accepts this unchanged (re-checked: EV L921–935). Nothing else is reused, and no τ or other empirical result is transferred (§6). |
| Projected CPU, calibration + evaluation | **Central 2.95 CPU-h; conservative P_hi = 3.41 CPU-h** (b = 4 boundary entries per n, e_ev = 1 evaluation seed). Of P_hi, 2.0 CPU-h is the **ASSUMED** harness CPU during the GPU calls (H_gpu), which cannot be measured without a GPU. The measured reference, generation and comparison part is 0.94 (central) to 1.41 (conservative) CPU-h. Across b ∈ {0…64} and e_ev ∈ {1…8}, P_hi stays between 3.3 and 8.8 CPU-h. With every open item set pessimistically at once, the total is 29 CPU-h (§8.4). |
| Compared with the unoptimized figures | 560–730 CPU-h (A2 §5.2) becomes 587–896 CPU-h at this host's measured Python rate. The full unoptimized method is 875–2,373 CPU-h (proposal), or ≥ 1,674–2,555 CPU-h at measured rates before input generation. The optimized method needs about 0.1–0.6% of that. |
| Decision (Prop §9) | G1, G2 and G3 PASS. **P_hi = 3.41 < 25 CPU-h**, so the archive condition (≥ 100) is not met by a factor of about 29, and even the stacked stress bound is about 3.4× below it. **Recommendation: do not archive Track B on cost grounds.** A Track B execution proposal may follow, still requiring authorization, with a CPU budget of P_hi. §9 suggests a budget form that keeps H_gpu explicit. |
| Separate scientific finding | A **pooled** fast-mode τ (A2 §5.4) would be vacuous (τ ≈ 2⁵³–2⁵⁵), because the wide-exponent class drives ρ to total loss. This is a contract-design issue, not a cost issue, and nothing here resolves it by pooling (§10). |

---

## 1. What was done, and the conditions

1. **Shared host.** Every command ran under `nice -n 10` inside the bubblewrap sandbox: read-only root, private `/tmp`, a fresh minimal `/dev` with no GPU device node (`/dev/kfd` and `/dev/dri` were verified absent inside), no network, a private PID namespace, and only `Q1C/trackB` writable. GPU-selection environment variables were empty, and the binary refuses to start if one names a device. The only command run outside the sandbox was the compiler (`g++`), which was also niced and CPU-accounted.
2. **Concurrent workload.** The other project's workers were running throughout: 1-minute load average 6.8–7.7 on 16 logical CPUs, and 8,178 involuntary context switches across the measured commands. The load gate (≤ 0.75 × 16 = 12, polled every 30 s) never had to wait.
3. **Single-threaded throughout.** No OpenMP, no BLAS, no threads. No other process was touched.
4. **Rates use CPU time only.** Timed regions use the thread CPU clock. Accounting uses `getrusage(RUSAGE_CHILDREN)` user+sys deltas, recorded from inside the sandbox; the sandbox's PID-namespace init does not pass rusage up, and this was found and fixed during development (§12).
5. **Contention canary.** A 0.25 s integer canary ran before and after every block (32 canaries).
6. **Artifacts hashed first.** All artifacts were hashed before the first measurement (`out/prerun_hashes.txt`). Two scripts changed after the run, as stated in §12.

## 2. The compiled exact reference (required output 1)

**Source.** `src/exactref.hpp` (kernel, rounding, generators) and `src/trackb_ref.cpp` (driver: gate, dump, canary, benchmarks, end-to-end kernels). Standard library and libm only.

**K-SA design [AN]:**
- Each double is unpacked to m·2^e with integer m < 2⁵³ (branch-free; subnormals and ±0 included).
- Each product is computed with one 64×64→128-bit multiply.
- The 106-bit product is added at bit offset e + 2148 into 136 digits of 32 bits, each held in a signed 64-bit word: 5 digit updates per term, carries deferred. That leaves 2³¹ terms of headroom; K ≤ 2¹⁸ + 1 here.
- The accumulator spans 2⁻²¹⁴⁸ (the smallest product LSB) to above 2²⁰⁶⁷ (K × the largest product), so intermediate overflow or underflow is impossible.
- (\|A\|\|B\|) is a second accumulator fed with the unsigned digits of the same products, so there is one unpack and multiply per term.
- Two interleaved accumulator pairs break store-forwarding chains.

**Results per checked entry, all exact:**
- **RN(C).** One carry normalization to sign and magnitude, then one correct rounding: ties to even, gradual underflow, overflow to ±∞ at the exact midpoint threshold, +0 for an exact zero, −0 for a negative value that rounds to zero.
- **RN(\|A\|\|B\|).** Rounded the same way.
- **C − Ĉ.** −Ĉ is added as one more term to a copy of the accumulator, which gives the exact sign and RN(C − Ĉ).
- **⌈log₂ρ⌉** with ρ = \|C − Ĉ\| / ((\|A\|\|B\|)·2⁻⁵³). This is decided by an exact big-integer comparison: only two candidate values are possible, and one shifted comparison selects between them.
- **Ulp distance** between Ĉ and RN(C).

| Item | Value |
|---|---|
| Compiler | system g++ (GCC) 16.2.1 |
| Flags | `-std=c++17 -O3 -march=x86-64-v3 -ffp-contract=off -fno-fast-math -Wall -Wextra` |
| Linked | libstdc++, libm, libgcc_s, libc only (`ldd` in `out/build.log`); no GPU runtime |
| `src/exactref.hpp` | `e31ef91e902f1987341540cfc83bccb1d055296f01cb91b03b99b470115fcfab` |
| `src/trackb_ref.cpp` | `246267cdd60ceb12cf298f185ed87f6f07f717696a0c2677da2f8a997386a497` |
| `build/trackb_ref` | `4c04b99b7c60aeb814676c5455242f2d2b6a0203068010b660caf276eba0f896` |

**Certified fast variant (K-D2, Dot2 with fallback): not implemented.** The exact kernel is already about 60× below the decision boundary (4.81 ns worst against the 290 ns break-even of Prop §7), so the optional speed-up was not worth its added verification burden. The `dd` negative control (§3) shows that Dot2 *without* fallback is not exact (8,682 mismatches).

## 3. Independent verification (required output 2; Prop G1)

Script: `scripts/verify_gate.py` → `out/gate.txt`, `out/gate_summary.json`.

**The independent side.**
- The existing exact implementation is `exact_dot` of `A2A/scripts/calibrate_reference_cost.py` (sha256 `a60196db…6a65`, checked at run time).
- Its source is taken unmodified from the file with `ast` and executed verbatim. The file itself is not imported, because its top level runs a timing loop.
- On top of it, the script uses Python `Fraction` and `int` arithmetic only: correct rounding by CPython's int true division, the exact difference C − Fraction(Ĉ), and ⌈log₂ρ⌉ by exact rational comparison with powers of two.
- 14 **known-answer** checks first confirm the Fraction side itself: overflow midpoint, subnormal ties, ties to even, a 2⁻²¹⁴⁸ sticky bit, full-span cancellation, and signed zero.

**(a) Constructed edge cases, 292 cases:**

| Category | Cases | What it covers |
|---|---|---|
| zero | 6 | exact cancellation to zero: ±2^±1000 pairs, DBL_MAX·DBL_MAX − DBL_MAX·DBL_MAX, 2⁻²¹⁴⁸ pairs, a 128-term mirrored vector |
| signed-zero | 6 | −0 inputs; −2⁻²¹⁴⁸ (rounds to −0); Ĉ = −0 |
| spread | 6 | exact sums needing 1,001 bits; a 2²⁰⁰⁰ intermediate cancelling to 3; DBL_MAX² − DBL_MAX² + 2⁻²¹⁴⁸ (the full accumulator span); a product above 2²⁰⁴⁶ |
| overflow | 6 | DBL_MAX·2 → ∞; DBL_MAX + ½ulp exactly (tie → ∞); just below the tie → DBL_MAX; −∞ |
| subnormal | 8 | 2⁻¹⁰⁷⁵ tie → 0; 1.5·2⁻¹⁰⁷⁴ and 2.5·2⁻¹⁰⁷⁴ ties; 2⁻¹⁰²² − 2⁻¹⁰⁷⁵ tie → 2⁻¹⁰²²; just below it → the largest subnormal; subnormal outputs from products near 2⁻¹⁰⁴⁰ |
| tie | 256 | 200 single-product exact ties (odd 27-bit × odd 28-bit significands, scaled into the normal, high and subnormal ranges), 50 two-term ties, ±(1 + 2⁻⁵³) with and without a 2⁻²¹⁴⁸ sticky bit |
| K1 | 4 | single-term cases (also 16 per class in (b)) |

**(b) Class samples, 1,483 cases.**
- All 9 classes at K = 1, 2, 3, 17, 256, 1000, 4096 and 131073: 161 cases per class.
- Wide-exponent at inner spreads of 600 and 1,200 bits.
- One normal-class and one constructed case at K = 262,144.

In total 2,562,826 terms and 19,122 device-output values Ĉ were checked. The Ĉ values were RN(C), ±1 ulp, ±0, −RN(C), relative 2⁻³⁰ errors, a 20-bit-truncated RN(C), the naive double sum, and constants.

**Result: 0 mismatches in 60,916 compared values; 0 order-reversal mismatches.**

**Negative controls** (deliberately wrong compiled references, same cases). A control is caught if it has at least 1 mismatch.

| Control | Mismatching values | Caught? | Caught in |
|---|---|---|---|
| naive double accumulation | 33,645 | yes | all categories |
| Dot2 / double-double, no fallback | 8,682 | yes | all categories |
| exact, but RN(C) one ulp high on 1 case in 37 | 567 | yes | class samples, ties, zero |
| exact accumulation, truncating rounding | 17,492 | yes | all except zero |
| ties away from zero | 2,237 | yes | ties, subnormal, 6 classes |
| flush subnormal results to zero | 4,322 | yes | subnormal-output class, subnormal, signed-zero, ties, spread, zero, K1 |
| ignore sticky bits (wrong tie detection) | 8,113 | yes | all except zero |
| ⌈log₂ρ⌉ one too high on 1 case in 37 | 514 | yes | 11 categories |
| ρ computed in binary64 from RN(C − Ĉ)/RN(\|A\|\|B\|) | 1,237 | yes | 18 categories |

The last control is also a **finding for the harness**:
- The frozen evaluator judges `ceil_log2(max_ratio)` on a binary64 string.
- A ρ computed in floating point from rounded quantities gave a different ⌈log₂ρ⌉ in 1,237 of 19,122 comparisons. That set is enriched for outputs near the boundary, so the rate is not representative.
- **Recommendation for the harness:** compute ⌈log₂ρ⌉ exactly, as this kernel does, and write `max_ratio` **rounded upward** (RU). ⌈log₂(RU(ρ))⌉ = ⌈log₂ρ⌉ always, because powers of two are representable and RU is monotone. The evaluator then decides exactly without being changed.

## 4. Measurements (required output 3)

Raw data:
- `out/measurements.jsonl`: every command with argv, load average before and after, user+sys CPU, context switches, mean core frequency and the binary's JSON.
- `out/measure_log.txt`, `out/analysis.txt`, `out/analysis.json`.
- Driver: `scripts/run_feasibility.py`. Analysis: `scripts/analyze.py`.

### 4.1 Contention

| Block | κ | Block | κ |
|---|---|---|---|
| E2 phi0.5 / phi1 / phi2 / phi4 | 1.031 / 1.026 / 1.010 / 1.028 | E2s spread | 1.086 |
| E2 normal / cancellation / wide | 1.018 / 1.007 / 1.017 | E3 generator | 1.033 |
| E2 adversarial / subnormal | 1.017 / 1.074 | E4 n=16384 / aux | 1.031 / 1.019 |
| E5 exhaustive / K-blocking | 1.014 / 1.045 | E6 Fraction | 1.047 |

- κ = slower canary of the block divided by the fastest canary of the session (0.2361 s).
- Median κ 1.027, maximum 1.086. No block exceeded 1.5, so none was repeated. G3 (κ_max ≤ 3): **PASS**.
- Mean scaling frequency across all cores was 2.5–5.2 GHz at command start; κ captures its effect on the measured core.

### 4.2 E2 — exact dot product, production kernel (C and \|A\|\|B\|), ns per multiply-add [MEAS]

Median of 5 repetitions of at least 0.2 s each, worst repetition in brackets.

| Class | K=256 | K=1024 | K=16384 | K=131072 | K=262144 |
|---|---|---|---|---|---|
| phi0.5 | 4.50 [4.60] | 3.87 [3.89] | 3.73 [3.79] | 3.71 [3.74] | 3.71 [3.72] |
| phi1 | 4.46 [4.55] | 3.87 [3.94] | 3.68 [3.69] | 3.62 [3.66] | 3.61 [3.63] |
| phi2 | 4.59 [4.81] | 3.95 [4.06] | 3.80 [3.84] | 3.70 [3.72] | 3.75 [3.78] |
| phi4 | 4.42 [4.55] | 3.87 [4.00] | 3.67 [3.75] | 3.67 [3.68] | 3.69 [3.73] |
| normal | 4.44 [4.46] | 3.83 [3.91] | 3.66 [3.73] | 3.63 [3.65] | 3.62 [3.69] |
| cancellation | 4.48 [4.59] | 3.83 [3.90] | 3.67 [3.69] | 3.59 [3.65] | 3.67 [3.69] |
| wide-exponent | 4.43 [4.67] | 3.80 [4.04] | 3.60 [3.74] | 3.58 [3.62] | 3.61 [3.62] |
| adversarial-truncation | 4.47 [4.58] | 3.93 [3.95] | 3.74 [3.79] | 3.71 [3.76] | 3.67 [3.69] |
| subnormal-output | 4.54 [4.60] | 3.93 [3.99] | 3.71 [3.78] | 3.96 [4.03] | 3.75 [3.95] |

- **t_mac** by the proposal's rule (class mean of the per-class maximum over K of the medians) is **4.48 ns**. The worst single measurement is **4.81 ns**.
- **c_w** (dual accumulator over single) is 1.07–1.18, median 1.13; the single-accumulator median is 3.27 ns. The proposal assumed 1.10–2.00. Projections use the dual kernel directly, so c_w is already included.

### 4.3 E3 — generator [MEAS]

| Class | ns per entry (median [max]) |
|---|---|
| phi0.5 / phi1 / phi2 / phi4 | 24.96 [25.03] / 24.66 [24.90] / 24.50 [24.64] / 24.77 [25.13] |
| normal | 21.10 [21.78] |
| cancellation | 3.04 [3.13] |
| wide-exponent | 10.67 [10.84] |
| adversarial-truncation | 10.32 [10.40] |
| subnormal-output | 5.73 [5.95] |

The class mean is 16.6 ns and the worst is 25.1 ns. The proposal assumed 2–20 ns.
- The generator is counter-based: three splitmix64 finalizers over (seed, matrix, row, column, stream), so any row or column can be regenerated.
- The φ and normal classes use libm `exp`, `log`, `cos` and `sqrt` (Box–Muller), and that is where their cost goes.
- The class definitions are my instantiation of the prose in P L348–354; see §8.4, item 5.

### 4.4 E4/E5 — end-to-end kernels [MEAS]

Each run includes generation, the exact C and (\|A\|\|B\|) for every checked entry, and 18 simulated device outputs per entry (RN(C) moved by −9…+8 ulps), each with exact RN(C − Ĉ), exact ⌈log₂ρ⌉ and ulp distance.

**Sampled scheme for n > 1024** (instantiation of P L335–340), about 4096 + 12n entries:
- 4 full rows and 4 full columns;
- 4,096 uniform entries;
- in one 256-row block row: rows r₀ and r₀ + 255 across all columns, and every column with j mod 256 ∈ {0, 255} across all 256 rows. This gives about 4n boundary entries (b = 4).

The kernel streams B columns against the held A rows, and then A rows against the 4 held B columns.

| Run (CPU s, measured) | Classes × reps | Measured / model |
|---|---|---|
| sampled n = 16384, 1,024 of the columns and rows (2.05·10⁸ MAC, 4.2·10⁷ generated entries) | 9 classes, 15 runs: 0.995–1.880 s | 0.974–1.111 |
| sampled n = 4096, complete (2.18·10⁸ MAC) | normal, wide | 0.919–0.993 |
| sampled n = 8192, 1,024 columns | normal | 1.003 |
| exhaustive 256³, complete | 9 classes, 13 runs: 0.207–0.228 s | 1.009–1.103 |
| exhaustive 1024³, 64 rows | 9 classes, 13 runs: 0.403–0.452 s | 1.010–1.131 |
| exhaustive 512³, 128 rows | 3 classes × 2 | 1.002–1.059 |
| K-blocking 32×32×131073 / 131072 / 262144, complete | 3 / 1 / 1 classes | 0.973–1.066 |

**Comparison cost.** From paired runs with 0 simulated outputs, t_cmp = 74–144 ns per (entry, output) comparison, median 110 ns. The proposal assumed 20–200 ns.

**Model.** The model is MAC·t_mac(class, K) + generated·t_gen(class) + comparisons·t_cmp. Measured over model is 0.92–1.13 (median 1.03). G2 model check: **PASS**. The conservative projection multiplies by the worst ratio, m_err = 1.131.

### 4.5 E6 — the existing Python Fraction reference on this host [MEAS]

| Exponents | K = 256 | K = 4096 |
|---|---|---|
| narrow [−1, 1] | 347 ns/MAC (max 358) | 361 (363) |
| wide 2^±300 | 518 (530) | 492 (503) |

- 5 repetitions of 0.5 M multiply-adds each, CPU time.
- The unmodified original script, which reports wall time, printed 0.363 / 0.392 / 0.490 / 0.504 µs on this host, against 0.33–0.43 µs on the research host.
- **This host is 5–23% slower for the Python reference.** P L183 required this recalibration.

## 5. Scaling (required output 4)

**In K.** Per class, time per dot = α + β·K, least squares over K = 256 … 262,144 [MEAS]:
- β = 3.60–3.78 ns per MAC.
- The relative residuals are at most 2.2% at K ≥ 16384 for 8 classes; the subnormal-output class is the exception, with up to 7%, caused by its K = 131072 point (3.96 ns, about 6% above its neighbours; reproduced across all 5 repetitions).
- At K = 256 the per-MAC rate is about 20% higher in every class. This is the fixed per-dot cost of about 0.2 µs: clearing 4 accumulators of 1 KB each, two carry normalizations and two roundings.
- Unweighted least squares spreads that fixed cost poorly over K values that span 1,000×, so some fits have a negative α and large relative residuals at K = 256 and 1024. These residuals do **not** enter the projection, which uses the measured rate at each shape's own K (between two measured K values, the larger rate).
- G2 criterion: t(131072)/t(1024) = 0.935–1.007 for every class. **Linear holds.**

**In exponent spread** (wide-exponent class, K = 4096; inner spread in bits, with outer scaling of ±300 kept):

| Spread (bits) | 0 | 80 | 300 | 600 | 1,200 |
|---|---|---|---|---|---|
| ns/MAC | 4.02 | 3.80 | 3.79 | 3.78 | 3.79 |

The slope is −0.11 ns per 1,000 bits, with residuals of +3.4% or less. Cost is **independent of exponent spread**, as expected for a branch-free fixed-width accumulator. Zero spread is about 6% slower, plausibly because consecutive terms then hit the same digits.

## 6. Reuse analysis (required output 5, first part)

**What the reference is a function of [AN].**
- Per checked entry (i, j), the reference quantities are C_ij exactly (which gives RN(C_ij) and, with Ĉ, C − Ĉ) and (\|A\|\|B\|)_ij.
- Both depend only on row i of A and column j of B, which are functions of (generator version, class, seed, shape, element index).
- The entry set is a function of (shape, seed) only, fixed before any output is seen (R2).
- **Mode and N are not inputs to any reference quantity.**

**The contract.** It is \|Ĉ_ij − C_ij\| ≤ τ(mode, N, shape)·u·(\|A\|\|B\|)_ij. τ and Ĉ differ per cell; C and (\|A\|\|B\|) do not. Reusing the reference therefore reuses a mathematical value, not an accuracy result.

| Pair of configurations | Identical inputs? | Identical reference? | Reuse |
|---|---|---|---|
| The 18 (mode, N) cells at fixed (shape, class, seed), calibration | yes, by design (R1) | **yes, exactly** | **yes**: one reference per family, compared against 18 outputs |
| The same, evaluation (evaluation seeds) | yes | **yes** | **yes** |
| Repeated runs of one configuration (restarts, the three backend settings, timing repeats, B3 builds) on the same family | yes | yes | yes, only if the matrix hashes are equal |
| Calibration vs evaluation | **no**: disjoint seed ranges and matrix hashes are required (A2 §5.3; the evaluator refuses overlap) | no | **forbidden** |
| Different shapes | no | no | no. Prefix nesting (Prop R6) would be exact for index-based generators, but the cancellation class depends on k/2, and the saving is ≤ 0.03 CPU-h, so it is not used |
| 32×32×131072 vs 131073 vs 262144 | prefix-related only | no | no (same argument as R6; saving ≤ 0.03 CPU-h) |
| Different classes or seeds | no | no | no |
| α ≠ 1 or β ≠ 0 runs | out of contract (A2A L431) | different C | no |

- **Not transferred:** τ, ρ_max, coverage or any pass/fail result. Every (mode, N, shape) cell still gets its own ≥ 8 seeds per class and its own ρ from its own outputs.
- **What sharing changes:** the 18 cells see common inputs, so their ρ values are positively correlated (paired comparisons). The sample positions are also shared, so a missed isolated failure is missed in all 18 cells; that should be stated with every n > 1024 result.
- **The frozen evaluator accepts this as is**, re-checked in `Q1P/evaluator/atlas_pilot_evaluator.py`:
  - L921–926 keys duplicates by (cell, class, seed);
  - L928–935 counts seeds per (cell, class);
  - L897–904 refuses seed or matrix overlap only between calibration and evaluation.

  A one-sentence amendment should still state the design so the session log can bind the family hashes (Prop §11.1).

## 7. Caching and storage (required output 5, second part)

The numbers below were computed, not materialized.

**Cached record.** A certified per-entry record is RN(C), RN(C − RN(C)), RN(\|A\|\|B\|) and one flag byte, 25 B in all. A decision is certain when its margin exceeds the record's ≈ 2⁻¹⁰⁶ relative uncertainty; otherwise it falls back to recomputation. This record format is a design [AN], not implemented or verified here. An exact C as a variable-length integer needs up to 527 B (4,215 bits).

| Shape | Checked entries per family | Cache per family | Recompute CPU per family (central) |
|---|---|---|---|
| 256³ exhaustive | 65,536 | 1.56 MiB | 0.08 s |
| 512³ exhaustive | 262,144 | 6.25 MiB | 0.61 s |
| 1024³ exhaustive | 1,048,576 | 25.00 MiB | 4.20 s |
| 4096³ sampled (b = 4) | 53,248 | 1.27 MiB | 1.70 s |
| 8192³ sampled | 102,400 | 2.44 MiB | 6.08 s |
| 16384³ sampled | 200,704 | 4.79 MiB | 22.28 s |
| 32×32×{131072, 131073, 262144} | 1,024 each | 0.02 MiB each | 0.63 / 0.64 / 1.27 s |
| **per family** | 1.74 M | **41.4 MiB** | **37.5 s** |
| **all 81 families** | | **3.27 GiB** | **0.84 CPU-h** |

**Conclusions:**
- **Streaming (Prop R3) needs no cache.** Each reference is computed once and compared against all 18 outputs of its family in the same pass. Peak memory is about 151 MB of device outputs at n = 1024, plus 34 MB of held rows at n = 16384.
- **Recomputation is the better fallback.** Reading a cached family is cheaper in CPU (about 0.05 s against 37.5 s). But a full cache (3.27 GiB) exceeds the 2.52 GB disk margin of P §9 on the target host, while recomputing *all* families costs only 0.84 CPU-h.
- **When to cache.** Only if a session break forces the 18 outputs of a family to be judged in different sessions. Then cache just the affected families (≤ 41 MiB each), keyed by the sha256 of A and B, the entry-set rule and the reference binary's hash.

## 8. CPU-hour projection (required output 6)

### 8.1 Method

**Work.**
- F = 72 calibration families (9 classes × 8 seeds) + 9·e_ev evaluation families. Each family covers all 9 shapes, and each checked entry is compared against 18 (mode, N) outputs.
- Per family [EX]:
  - exhaustive shapes: n³ MAC, 2n² generated entries, n² entries;
  - sampled shapes: (4096 + 8n + b·n)·n MAC, 2n² + 4,360n generated entries (the uniform entries regenerate their A row);
  - K-blocking: 1,024·k MAC, 64k generated entries, 1,024 entries.

**Rates [MEAS].**
- t_mac(class, K) from E2 at the shape's K; between two measured K values, the larger.
- t_gen(class) from E3.
- t_cmp from E4/E5.

**Two estimates.**
- **Central:** class mean of the medians × κ_median (1.027).
- **Conservative (P_hi):** worst class, worst repetition, worst generator, worst t_cmp, × κ_max (1.086) × m_err (1.131).

**Both add:**
- × 1.01 for the 1% permuted-order production recheck (Prop §5);
- H_gpu = 2.0 CPU-h **[ASSUMED]** (Prop §9 default).

### 8.2 Result (b = 4, e_ev = 1, F = 81)

| Shape | Central CPU-h | Conservative CPU-h |
|---|---|---|
| 256³ exhaustive | 0.005 | 0.006 |
| 512³ exhaustive | 0.025 | 0.030 |
| 1024³ exhaustive | 0.141 | 0.160 |
| 4096³ sampled | 0.041 | 0.052 |
| 8192³ sampled | 0.141 | 0.179 |
| 16384³ sampled | 0.510 | 0.639 |
| 32×32×131072 / 131073 / 262144 | 0.014 / 0.014 / 0.029 | 0.017 / 0.017 / 0.033 |
| Reference + generation + comparison | **0.94** | **1.39** |
| × 1.01 recheck + H_gpu 2.0 [ASSUMED] | **2.95** | **P_hi = 3.41** |

The proposal's assumed central figure (0.97 CPU-h before contention) is confirmed: 0.94 measured.

### 8.3 The open protocol items, as functions

Conservative reference term [MEAS]:

**R(b, e_ev) = (72 + 9·e_ev)/81 × (1.233 + 0.0399·b) CPU-h**, then P_hi = 1.01·R + H_gpu.

P_hi / central (CPU-h):

| b \ e_ev | 1 | 2 | 4 | 8 |
|---|---|---|---|---|
| 0 | 3.25 / 2.83 | 3.38 / 2.92 | 3.66 / 3.10 | 4.21 / 3.47 |
| **4 (values used)** | **3.41 / 2.95** | 3.56 / 3.06 | 3.88 / 3.27 | 4.50 / 3.70 |
| 8 | 3.57 / 3.08 | 3.74 / 3.20 | 4.09 / 3.44 | 4.79 / 3.92 |
| 16 | 3.89 / 3.34 | 4.10 / 3.49 | 4.52 / 3.79 | 5.36 / 4.38 |
| 64 | 5.82 / 4.88 | 6.25 / 5.20 | 7.10 / 5.84 | 8.80 / 7.12 |

- **Values used: b = 4, e_ev = 1**, as in the proposal.
- **Reading b.** b = 4 is the 256-wide padding/tile reading of P L338–339. A tile width w gives b ≈ 1024/w, so b = 64 corresponds to 16-wide tiles.
- **The cancellation block** ("every entry of the cancellation block", P L339) is not defined as an index set. In this instantiation it is any extra entry set and costs n MAC per entry: each additional n entries per sampled shape is equivalent to b + 1.

### 8.4 Remaining assumptions and their effect

| # | Assumption | Value used | Effect on P_hi |
|---|---|---|---|
| 1 | **H_gpu**: harness CPU during the 13,122 GPU calls [ASSUMED; needs a GPU to measure] | 2.0 CPU-h | Additive, 1:1. It is 59% of P_hi. Reaching 25 CPU-h needs H_gpu ≥ 23.6 h; reaching 100 needs ≥ 98 h. Measure it as harness rusage per call in the first authorized GPU session. |
| 2 | Boundary-entry count b (P L338–339 undefined) | 4 | +0.040 CPU-h per unit of b (§8.3) |
| 3 | Evaluation seeds e_ev (P §8.2 does not fix it) | 1 | +0.155 CPU-h per extra seed per (shape, class) |
| 4 | Contention in production | measured κ ≤ 1.086 | At the G3 limit κ = 3, the reference term grows ×2.76 and P_hi = 5.9 |
| 5 | Class generators are my instantiation of the prose class definitions; libm transcendental functions are not bit-reproducible between device and host libraries | 3–25 ns/entry | Generation is about 1/3 of the reference term. A 4× slower bit-reproducible generator for the 5 libm classes adds ≤ 1 CPU-h. **Protocol note:** P L183 requires the device and reference generators to be identical, so φ and normal need a fixed, non-libm transcendental implementation (or an integer-only construction). |
| 6 | Device outputs simulated (RN(C) ± ulps), not GEMMul8 | — | None expected: the exact path does the same work for any Ĉ (there is no data-dependent fallback) |
| 7 | sha256 of A and B per record (A2 §5.3), hashed once per family on the CPU [ASSUMED 1.5 GB/s] | 478 GB in total | +0.1–0.3 CPU-h |
| 8 | Up to 8 threads in production (P L98): memory-bandwidth interference not measured (single thread only was authorized) | — | Small expected: the per-entry working set is ≤ 2 KB of accumulators plus 128 KB rows (L2). Even ×2 on the reference term gives P_hi ≈ 4.8. CPU-hours do not grow with thread count otherwise. |
| 9 | Session and harness overheads (JSON records, logging, process start-up) not measured | — | Small |
| 10 | Model error | m_err = 1.131 applied | Already included |
| 11 | Gate re-run per session (§3) | about 5 CPU-s per session | Negligible |

**Stress bound** (every open item pessimistic at once; not the decision quantity):

| Item | Value |
|---|---|
| b | 64 |
| e_ev | 8 |
| κ | 3 (the G3 limit) |
| m_err | 1.131 |
| H_gpu | 10 CPU-h |
| hashing | 0.3 CPU-h |
| **Total** | **29 CPU-h** |

### 8.5 Comparison with the unoptimized figures

| Method | CPU-h |
|---|---|
| A2 §5.2 (6.088·10¹² MAC, Python), research-host rate | 558–727 (A2: "560–730") |
| Same, at **this host's measured Python rate** (347–530 ns) | **587–896** |
| Full unoptimized: + evaluation grid + boundary entries, ×2 for (\|A\|\|B\|), before Python input generation | **≥ 1,674–2,555** (proposal: 875–2,373 including generation at assumed rates) |
| Reuse only (Python reference, dual accumulation, MAC only) | 95–146: reuse alone is not enough |
| Compiled only (no reuse across (mode, N): 18× the reference work) | 19–27: compiled arithmetic alone is not enough for the < 25 band |
| **Both (this methodology)** | **central 2.95, P_hi 3.41**, about 0.1–0.6% of the unoptimized method |

## 9. Decision rule (required output 7, first part)

| Predicate | Result |
|---|---|
| G1 reference exactness | **PASS**: 0 / 60,916 mismatches; 9 / 9 negative controls caught |
| G2 scaling validity | **PASS**: linear in K (ratio 0.935–1.007); end-to-end vs model 0.92–1.13 |
| G3 contention | **PASS**: κ_max = 1.086 ≤ 3 |
| P_hi (b = 4, e_ev = 1, H_gpu = 2 [ASSUMED]) | **3.41 CPU-h** |

1. **What the rule gives.** P_hi < 25, so a Track B execution proposal may follow. It still needs authorization and uses P_hi as its CPU budget, with a stop at 1.5 × P_hi as a budget stop, not a correctness relaxation.
2. **What it means for archival.** The measured methodology does **not** credibly require hundreds of CPU-hours. P_hi is about 29× below the 100 CPU-h archive threshold, and even the stacked stress bound (29 CPU-h) is about 3.4× below it.
3. **Which estimate the decision rests on.** It rests on measured rates. Their uncertainty is bounded by repetitions, the worst class, contention and model error. It does not rest on an optimistic estimate, and conversely no loose upper estimate was used to argue infeasibility.
4. **Recommendation: do not archive Track B on computational grounds.** If execution is proposed, I suggest stating the budget as "≤ 1.5 CPU-h of verification CPU + measured H_gpu", because H_gpu is the one term this experiment could not measure.
   - Alternatively, use P_hi = 3.41 CPU-h with the H_gpu assumption stated.
5. **Prerequisites before any calibration:**
   - exact index sets for the boundary entries and the cancellation block;
   - e_ev;
   - bit-reproducible generators;
   - the RU `max_ratio` rule of §3;
   - the shared-family sentence of §6.
6. **What this does not change.** The GPU time for the 13,122 GEMMul8 calls is budgeted separately (P §3.5).

## 10. The pooled-τ finding, separately from cost (required output 7, second part)

This section restates the proposal's §2.3–§2.4. Nothing here measured GEMMul8, and nothing here changes the contract.

1. **No finite a-priori τ in fast mode** [AN + MOD, proposal M2].
   - For a = [1, 2⁻⁸⁰] and b = [2⁻⁸⁰, 1]ᵀ, fast mode truncates the small terms to zero, so Ĉ = 0 against C = 2⁻⁷⁹ = (\|A\|\|B\|).
   - That is ρ = 2⁵³ for every N = 12–20.
   - Any τ < 2⁵³ is therefore violated by some input in the contract domain. The calibrated τ is a property of the input-class distribution, not of the method (A2 §5.4 already says there is "no distribution-free guarantee").
2. **Pooling makes the fast-mode τ vacuous** [MOD, proposal M3].
   - Inner (k-direction) exponent dispersion of ±40 bits already drives ρ to about 2⁵² in the model.
   - The wide-exponent class ("mixed magnitudes within a row") contains exactly that.
   - So τ = max(0, ⌈log₂(4ρ_max)⌉) pooled over classes gives τ ≈ 2⁵³–2⁵⁵ for every fast-mode (N, shape) cell.
   - A contract that admits total loss of significance **cannot discriminate numerical quality**: every N would pass, and N would no longer be ranked. This is the failure the owner's instruction excludes.
3. **Consequence for contract design** (owner decision; **not** resolved here, and **not** by pooling):
   - The per-class ρ maxima that A2 §5.4 already records are where the discriminating information lies.
   - Options that keep the contract meaningful, for the owner to choose between:
     - per-(cell, class) τ, possibly with the wide-exponent class judged separately as a documented weakness;
     - a contract domain that states which input classes it covers;
     - adding the calibration-free analytic per-entry bound check of Prop §2.4.1 as an implementation test.
   - **The choice does not affect cost.** Every option uses the same records and references, so the projection of §8 holds for all of them (the per-class τ is computed from records that are already produced).
4. **Accurate mode.** Whether it also loses all digits on such inputs is open; the proposal names a one-call GPU probe, which is not authorized. The K-blocking shapes (k > 2¹⁷) are outside the published accurate-mode theorem.

## 11. What could not be done, and limits

- **H_gpu could not be measured**: no GPU use was authorized. It dominates P_hi (§8.4, item 1).
- **K-D2 (certified Dot2 with fallback) was not implemented** (§2); not needed.
- **No GEMMul8 outputs were used.** Device outputs were simulated, which does not affect cost (§8.4, item 6).
- **The class generators and the sampled-entry scheme are my instantiations** of prose definitions (P L335–354). The counts follow the protocol formulas; the protocol still has to fix exact index sets and generators.
- **Single-thread rates only.** Multi-thread interference was not measured (it was not authorized), which is §8.4 item 8.
- **The 25 B certified cache record is a design**, not implemented or verified. Its storage figures are computed.
- **The contention factor is a snapshot** at load 6.8–7.7. G3 allows up to κ = 3, which §8.4 covers.
- **Python rates are from CPython 3.14.10 on this host.** The research-host figures are cited from `A2A/evidence/calibrate_reference_cost.out`.

## 12. Integrity

**CPU accounting.** `out/cpu_ledger.tsv` has one line per command, and `out/cpu_accounting.txt` gives the total.
- **Total: 173 CPU-s.** Builds 4.25 s; development and smoke runs 2.78 s; gate 10.68 s (three runs; the first stopped at start on a Python overflow-sign bug in the test script); measurements 155.10 s; analysis 0.11 s.
- **Correction line.** The first smoke run was under-counted because the sandbox's PID-namespace init does not pass rusage up. It is corrected with a 0.9 s upper-estimate line, and the wrapper was fixed before every later run.
- **Not ledgered.** File inspection and editing commands, estimated < 5 CPU-s in total.

**Hashes.**
- Before measuring: `out/prerun_hashes.txt`.
- All final artifacts: `SHA256SUMS`.
- This report: `TRACKB-FEASIBILITY-REPORT.sha256`.

**Changes after the measurement run.**
- `scripts/analyze.py` gained the stress-bound section (analysis only).
- `scripts/run_feasibility.py` now writes Atlas-relative paths. One absolute path in the raw `out/measurements.jsonl` (the E6 original-script argv) was redacted to `<Atlas>/…` for the same reason.
- No measured value changed.

**Files read, not modified:**
- `Q1C/OWNER-Q1C-AUTHORIZATION.md`
- `Q1/trackB/TRACKB-FEASIBILITY-PROPOSAL.md` and its scripts and outputs
- `Q1P/PROTOCOL-AMENDMENT-2.md` §5
- `Q0/REVISED-PROTOCOL.md` §4.5, §8, §9
- `Q0B/PROTOCOL-AMENDMENT-1.md` §5
- `Q1P/evaluator/atlas_pilot_evaluator.py` (sha256 `ec919437…c411`)
- `A2A/scripts/calibrate_reference_cost.py` (`a60196db…6a65`, executed verbatim and run unmodified)
- `Q1P/src/atlas_core.hpp`

Nothing under the SDK, stage or build trees was run.

**Reproduction** (from `Q1C/trackB`; each command niced, sandboxed and accounted):

```sh
python3 -I scripts/acct.py build --no-sandbox -- sh scripts/build.sh
python3 -I scripts/acct.py E1-gate -- python3 -I scripts/verify_gate.py > out/gate.txt
python3 -I scripts/acct.py E2-E6-measure -- python3 -I scripts/run_feasibility.py > out/measure_log.txt
python3 -I scripts/acct.py analyze -- python3 -I scripts/analyze.py > out/analysis.txt
sha256sum -c SHA256SUMS
```
