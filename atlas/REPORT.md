# Project Atlas — Persistent Residue Arithmetic on RDNA4: Partial Experimental Validation

**Technical research report**
**Disposition:** PARTIAL — EXPERIMENTAL CAMPAIGN SUSPENDED
**Dates:** 2026-12-05 to 2026-12-06.
**Hardware:** one AMD Radeon AI PRO R9700 (RDNA4, gfx1201, 32 GB), power cap 210 W.
**Software:** pinned ROCm 10.2 user-space stack.

Every substantive statement below is traced to an artifact in [`CLAIMS-LEDGER.md`](CLAIMS-LEDGER.md). Section labels follow the evidence classes in §2.

## 1. Context and attribution

Emulating higher-precision matrix arithmetic with **integer modular (residue) arithmetic on low-precision matrix engines** is established prior work. This project builds on it and does not claim it:

- **Ozaki Scheme II** (K. Ozaki, Y. Uchino, T. Imamura, arXiv:2504.08009): FP64 matrix multiplication emulated through INT8 products over a set of moduli, with Chinese-remainder reconstruction.
- **GEMMul8** (RIKEN R-CCS, <https://github.com/RIKEN-RCCS/GEMMul8>, MIT licence): the reference GPU implementation of Ozaki Scheme II, including a HIP back end. Revision `d8d39012` was pinned and inspected.
- **"You Only Convert Twice: Ozaki Scheme II for Chained Tensor Mode Products"** (X. Ren, arXiv:2610.05059): keeps operands in residue form across a chain of products, converting once at entry and reconstructing once at exit, with rescaling and base extension. It is evaluated on NVIDIA hardware, and no public code was found.
- Related measurements by the same research community: arXiv:2603.10634, which benchmarks GEMMul8 on an RDNA4 consumer GPU; arXiv:2512.08321; arXiv:2608.06812; arXiv:2609.27831. See [`ATTRIBUTION.md`](ATTRIBUTION.md).

**This project's contribution is complementary and narrow:**
1. An **exact-integer** test of the persistent-residue idea: chained INT8 matrix products whose exact results are known, so correctness is decided bit for bit and not by an error tolerance.
2. Exactness controls with certified positive and negative cases.
3. Paired timing of persistent residues against an implemented per-step reconstruction baseline on an RDNA4 GPU.
4. An analytical examination of the accuracy contracts of FP64 emulation with GEMMul8 (Track B).

No floating-point residue chain, rescaling or base extension (the subject of arXiv:2610.05059) was implemented here.

## 2. Evidence classes used in this report

| Class | Meaning in this report |
|---|---|
| **ESTABLISHED PRINCIPLE** | Standard mathematics (residue number systems, the Chinese remainder theorem, IEEE-754 facts) or published prior work. Not a contribution of this project. |
| **ORIGINAL CONTRIBUTION** | Experimental design, code, certificates and analyses produced in this project. |
| **INDEPENDENTLY VERIFIED PHYSICAL RESULT** | Measured on the GPU and checked by verification code written separately from the code that produced it (§3.4). In this archive this applies to the **exactness** results only. |
| **PHYSICAL MEASUREMENT, BUILDER-CHECKED** | Measured on the GPU and decided by pre-registered, frozen decision code. That code, and a second implementation used to recompute its decisions, were written by the builder, not independently. This applies to the platform qualification and the timing results. |
| **ANALYTICAL, NOT CONFIRMED ON HARDWARE** | Derived analytically and checked by a CPU model, but not yet observed on the device. |
| **NOT EXECUTED** | Designed and frozen, but not run. |
| **NEGATIVE / INCONCLUSIVE** | A result against a hypothesis, or a question left open. |

## 3. Design

### 3.1 Tracks

- **Track A, exact integer GEMM.** Wider-integer products (16- and 32-bit inputs) computed exactly by three methods:
  - **A0:** FP64 GEMM on split operands;
  - **A1:** positional signed-INT8 limbs;
  - **A2:** modular INT8 residues.
- **Track B, FP64 emulation accuracy.** Do the outputs of GEMMul8 satisfy componentwise accuracy contracts (faithful rounding, a 2-ulp bound, the classical FP64 bound) over a broad input domain?
- **Track C, persistent residues (the priority track).** A chain Y_j = Y_{j−1}·M_j of d INT8 matrix products, computed in residue form with c INT8 moduli. Two arms:
  - **C1, per-operation reconstruction baseline:** after every product, decode each entry (Garner mixed-radix) to the unique representative in the interval I = [−P_c/2, P_c/2 − 1], **materialize** it as a 192-bit integer in device memory, and reconvert it to residues for the next product.
  - **C2, persistent residues:** after every product, re-reduce each channel modulo its own modulus. Decode **once**, after the last product.

  Both arms use the same INT8→INT32 batched GEMM library call (`hipblasGemmStridedBatchedEx`, one batch per modulus), the same input-conversion kernel and the same final-decode kernel. Between products they differ:
  - C2 runs `k_reduce`: one modular reduction per channel and entry.
  - C1 runs `k_c1_step`: decode, materialize and reconvert.

  Per step, C1 does a superset of C2's work. **So C2 is faster by construction, and the experiment measures the size of the gap, not its direction.**

### 3.2 Input classes for Track C (`protocol/X1-SPEC.md` §3; derivations in [`MATH.md`](MATH.md))

- **TL (certified cancellation chain, positive control).** Operators are block-triangular, and their inverses appear later in the chain. Intermediate values grow beyond I and then cancel back. The final result is in I and is certified in advance.
- **W (certified negative control).** The final true value lies outside I by construction. A correct system must return the representative modulo P_c, which is not the true value, and the verifier must flag it.
- **G (bounded growth, economics).** Seeded random INT8 operators. Admission requires a proven bound B = max|X|·∏‖M_k‖₁ ≤ P_c/2 − 1, so every intermediate and final value lies in I.

### 3.3 Timing and energy

Full protocol: [`METHODOLOGY.md`](METHODOLOGY.md); frozen code: `code/evaluator/atlas_pilot_evaluator_v2.py`.

- **Timed unit:** one whole chain. **Amortized:** operator residues are pre-converted. **Cold-operand:** operator conversion is inside the unit.
- **Pairing:** ABBA/BAAB cycles. The block statistic is the median of B cycle ratios, with B = 50 initially and doubled at each autocorrelation restart.
- **Stopping:** pre-registered looks at 16–128 blocks with Bonferroni-corrected distribution-free median intervals. A lag-1 autocorrelation rule (|r₁| > 0.2) restarts with doubled block size, at most 3 times.
- **Precision targets:** CI half-width ≤ 2 % of the median at n < 2048, ≤ 1 % at n ≥ 2048.
- **Energy:** recorded from the GPU's on-board power telemetry. It is **PROVISIONAL** (§5.6).

### 3.4 Verification

- **Independent verifier.** It was written by a separate AI agent instance from the specification alone, without access to the builder's code (`code/verifier/`, `protocol/VERIFIER.md`).
- **How it checks.** It regenerates every input from the counter-based generator and computes the exact chain in unbounded-width integer arithmetic. It then compares, per entry:
  - **FRE:** the final result is exactly equal;
  - **MIE:** C1's materialized intermediate equals the true value wherever the true value lies in I;
  - **DRE:** every C1 materialized intermediate is the correct representative, both in I and congruent modulo every modulus.
- **Methods.**
  - At n = 1024: the final output is checked exhaustively in both arms, and every C1 intermediate step exhaustively.
  - At n = 4096: Freivalds checks of the final output with two seeded vectors, plus 16 seeded rows (R16) checked exhaustively. The device wrote C1 intermediates for R16 only, so MIE and DRE at n = 4096 cover those rows.
  - This report adds a full exhaustive check of the n = 4096, d = 2, c = 8 **final outputs**.
- **Statistical decisions** were frozen before the runs in evaluator v2. They were recomputed afterwards from the recorded block statistics by the frozen code and by a second implementation (`code/x1/scripts/recompute_cp1_timing.py`). Both were written by the builder, so this is a consistency check, not independent verification.
- **Public raw outputs.** A losslessly compressed subset of the original device outputs (`evidence/raw-subset/`, about 12 MB) lets outside readers re-run the verifier on:
  - the final outputs at the strongest speedup point;
  - both certified cancellation chains;
  - the complete negative control.

  Everything else rests on the archived verifier outputs (`evidence/raw-subset/README.md`).
- **This is AI-based independent verification, not external academic peer review.** See [`AI-ASSISTANCE.md`](AI-ASSISTANCE.md) and [`REVIEW.md`](REVIEW.md).

## 4. Platform qualification (Q1): PHYSICAL MEASUREMENT, BUILDER-CHECKED

Before any track ran, the BLAS paths used were qualified on the device. Evidence: `evidence/q1/`; frozen evaluator v2: 12/12 path × setting pairs qualified, no flags.

| Path | Result |
|---|---|
| `hipblasGemmEx` and `hipblasGemmStridedBatchedEx`, INT8→INT32, TN | Qualified. With hipBLASLt selected, runtime-recorded dispatch shows WMMA `v_wmma_i32_16x16x16_iu8` kernels; with the rocBLAS path, generic kernels. |
| `hipblasDgemm` NN, `hipblasSgemm` NN | Qualified (VALU FMA kernels). |
| INT32 accumulation | **OBSERVED-WRAP** on every path. Tracks A and C therefore use only the proven no-wrap K limits (131,071 / 132,104 / 133,144). |

- These were diagnostic runs and are not performance results.
- The WMMA dispatch evidence covers the qualification test shapes under the settings that select hipBLASLt. Kernel dispatch was **not** recorded for the Track C GEMMs (n = 1024 and 4096, batched over c moduli).
- The harness and the evaluator were written by the builder. Dispatch evidence is runtime-recorded submission plus static code content; hardware-traced execution was not obtained.

## 5. Results

### 5.1 Track C exactness controls (C-P2): INDEPENDENTLY VERIFIED PHYSICAL RESULT

Session `evidence/c-p2/`, n = 1024.

| Run | Admission | Steps | Device entries compared (intermediate + final) | Intermediate entries outside I | Max bit length | FRE | MIE | DRE | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| TL c = 8, C1 | certified (k = 8, d = 16) | 16 | 15,728,640 + 1,048,576 | 4,187,122 | 95 | PASS | PASS (11,541,518 applicable) | PASS | PASS |
| TL c = 8, C2 | same | 16 | final only: 1,048,576 | — | 95 | PASS | N/A | N/A | PASS |
| TL c = 20, C1 | certified (k = 17, d = 34) | 34 | 34,603,008 + 1,048,576 | 5,775,804 | 191 | PASS | PASS (28,827,204 applicable) | PASS | PASS |
| TL c = 20, C2 | same | 34 | final only: 1,048,576 | — | 191 | PASS | N/A | N/A | PASS |
| **W c = 8 (negative control)**, C1 and C2 | CERTIFIED-NEGATIVE (d = 4) | 4 | C1: 3,145,728 + 1,048,576; C2: 1,048,576 | final entirely outside I | 76 | flagged on all 1,048,576 entries, as required | — | — | PASS (control behaved as required) |

- **Final-result equivalence is not intermediate equivalence.**
  - In TL, intermediate true values reach 191 bits, against log₂(P/2) ≈ 154.4 at c = 20. At those steps the C1 baseline **materializes values that are not the true intermediate values**: 5,775,804 entries at c = 20. It materializes their unique representatives in I, as DRE confirms.
  - The C2 arm materializes no intermediates.
  - Both arms nevertheless return the **exact final result**, because the final value lies in I and both arms are congruent to the true chain modulo P_c.
  - So the two arms are equivalent in their **final results only**, not in their materialized intermediate values.
- **The negative control behaves as designed.** The residue method itself cannot detect an out-of-range result: both arms silently return the representative modulo P_c. The verifier flags it. When the true final value lies outside I, both arms return the representative modulo P_c, which equals the precomputed value −2,846,940,137,119,785,728. The verifier flags every entry as not the true value.
- **Frozen decision E-C1 = TRUE.** Computed by `code/x1/scripts/eval_ec1_only.py`. It runs the frozen evaluator's E-C1 source (lines 632–669) verbatim in the frozen module's namespace, plus the frozen function's own two-line epilogue (`evidence/c-p2/eval/E-C1-frozen.json`).

### 5.2 Track C pilot (C-P1), exactness: INDEPENDENTLY VERIFIED PHYSICAL RESULT

Evidence: `evidence/c-p1/verify/`. Five of the eight pre-registered (n, d, c) points were completed.

| Point (n, d, c) | Method | Device entries compared, C1 (intermediate + final) / C2 (final) | Max bit length | FRE / MIE / DRE | Verdict, C1 and C2 |
|---|---|---|---|---|---|
| 1024, 2, 8 | exhaustive | 1,048,576 + 1,048,576 / 1,048,576 | 22 | PASS | PASS |
| 1024, 2, 20 | exhaustive | 1,048,576 + 1,048,576 / 1,048,576 | 22 | PASS | PASS |
| 1024, 8, 11 | exhaustive | 7,340,032 + 1,048,576 / 1,048,576 | 63 | PASS | PASS |
| 1024, 8, 20 | exhaustive | 7,340,032 + 1,048,576 / 1,048,576 | 63 | PASS | PASS |
| 4096, 2, 8 | freivalds+rows, **plus** exhaustive final | 65,536 (R16 rows) + 16,777,216 / 16,777,216 | 23 | PASS | PASS |

- Every check found 0 mismatches.
- At every point the C1 and C2 final outputs are byte-identical, and their hashes match the hashes recorded online.
- G-class values stay inside I by admission, so here the materialized intermediates of C1 are also the true values.

### 5.3 Track C pilot (C-P1), timing: PHYSICAL MEASUREMENT, BUILDER-CHECKED (pilot scope)

The ratio is time(C2)/time(C1) for one whole chain; a value below 1 means persistent residues are faster. Intervals are the frozen family-wise 95 % distribution-free intervals. The frozen evaluator and a second implementation agree on every decision; both were written by the builder. The program's online record agrees in status everywhere, and in value for the 9 converged cells (`evidence/c-p1/analysis/timing-recompute.json`).

| Point (n, d, c) | Accounting | Status (frozen rule) | Ratio C2/C1 [95 % CI] | Speedup over the C1 baseline |
|---|---|---|---|---|
| 1024, 2, 8 | amortized | CONVERGED | 0.5290 [0.5283, 0.5295] | 1.89× |
| 1024, 2, 8 | cold-operand | CONVERGED | 0.5473 [0.5466, 0.5478] | 1.83× |
| 1024, 2, 20 | amortized | CONVERGED | 0.5126 [0.5122, 0.5134] | 1.95× |
| 1024, 2, 20 | cold-operand | CONVERGED | 0.5239 [0.5235, 0.5241] | 1.91× |
| 1024, 8, 11 | amortized | CONVERGED | 0.2483 [0.2480, 0.2487] | 4.03× |
| 1024, 8, 11 | cold-operand | CONVERGED | 0.2686 [0.2685, 0.2690] | 3.72× |
| **1024, 8, 20** | **amortized** | **CONVERGED** | **0.2205 [0.2200, 0.2207]** | **4.54× [4.53, 4.55]** |
| 1024, 8, 20 | cold-operand | CONVERGED | 0.2359 [0.2357, 0.2360] | 4.24× |
| 4096, 2, 8 | cold-operand | CONVERGED | 0.6461 [0.6455, 0.6465] | 1.55× |
| *4096, 2, 8* | *amortized* | ***NON-CONVERGED-AUTOCORRELATION*** | *0.6361 [0.6359, 0.6363], reported only* | ***excluded*** |

**How to read the intervals:**
- Each interval is a distribution-free interval for the median block statistic. It assumes independent, identically distributed blocks.
- Its 95 % level is family-wise **within a cell**, across the 7 pre-registered looks and up to 4 schedules (α/28 per look). It is **not** simultaneous across cells.
- Every cell stopped at the first look, which uses 16 blocks.
- The final block size B (cycles per block) was 50 in 2 cells, 100 in 5, 200 in 1 and 400 in 2. The |r₁| > 0.2 restart rule fired in 14 of the 23 schedules run.
- Per-cell values are in `evidence/c-p1/analysis/timing-recompute.json`.

**Supported performance statement.** On this GPU, at this power cap, in a single session with seed 1, the persistent-residue arm (C2) was faster than the **implemented per-operation reconstruction and reconversion baseline (C1)** at every converged point:
- the **maximum observed speedup was about 4.5×**, at n = 1024, d = 8, c = 20, amortized;
- the speedup grows with chain length d: about 1.8–2.0× at d = 2, and 3.7–4.5× at d = 8, both at n = 1024;
- it is smallest at n = 4096, d = 2: 1.55×, cold-operand.

**Scope of the comparison: what the baseline is, and is not.**
- **C1 is this project's own implementation.** It uses one GPU thread per matrix entry: Garner decoding to a 192-bit integer, a write of that 192-bit value to device memory, then reconversion. It was written to be a correct "reconstruct after every operation" pipeline, **not** a tuned one. Cost factors in its design:
  - **Decoding:** Garner decoding performs about c(c−1)/2 64-bit modulo operations per entry with run-time moduli, 190 at c = 20.
  - **Reconversion:** about 3 more 64-bit modulo operations per channel. C2's re-reduction needs 1.
  - **Materialization:** the 24-byte materialized value is written to memory but never read inside the timed unit.
  - **Kernel arguments:** the moduli table, about 1.7 KB, is passed by value to every kernel.
  - It always materializes 192 bits, whatever width is needed.
  - Its decode cost grows with c.
  - A more optimized reconstruction or a narrower materialization would shrink the gap.
  - The share of C1 time spent on reconstruction and conversion was to be measured by the instrumented PHASE runs, which were **not executed** (§6).
- The speedup therefore measures **work avoided relative to this baseline**. It is **not** a comparison with:
  - native wider-integer or FP64 arithmetic;
  - conventional high-precision libraries;
  - any other accelerator;
  - the published implementations of Ozaki Scheme II or of arXiv:2610.05059.

  No claim of superiority over conventional high-precision arithmetic, and no claim of general-purpose acceleration, is made.
- **Excluded cell.** The amortized cell at n = 4096, d = 2, c = 8 did not meet the frozen stopping rule: |r₁| > 0.2 in all four permitted schedules. It is reported, but it is **not** used for any performance conclusion.
- **Paired timing is not immune to power-related variability.**
  - The device ran under firmware power management at a 210 W cap, with clocks varying during the runs, and the power telemetry is unresolved (§5.6).
  - ABBA pairing and interleaving reduce the effect of slow drift on the ratio, but **do not remove** sensitivity to power or clock behaviour that interacts differently with the two arms' workloads. For example, C1 adds memory-heavy decode phases between GEMMs that C2 does not have.
- **No replication.** Results come from one session, one device and one seed. No second session, no cold-process timing and no second device were run. No statistical replication is claimed.

**Descriptive context (not a decision).** Median time per chain (amortized, except where marked):

| Point | C1 (ms) | C2 (ms) |
|---|---|---|
| 1024, 2, 8 | 1.81 | 0.96 |
| 1024, 8, 20 | 30.74 | 6.755 |
| 4096, 2, 8, cold-operand (the amortized cell is excluded) | 37.68 | 24.31 |

### 5.4 The interrupted block: VOID

- Point (4096, 2, 20) was terminated with SIGTERM (exit status 143) after 837 s, on the project owner's instruction to investigate power telemetry.
- Its exactness outputs had been written and pass verification (Freivalds plus rows). It has **no timing record** and is **not a completed point**.
- It is preserved in `evidence/c-p1/runs/G-n4096-d2-c20/`.

### 5.5 Frozen decision E-C2: NOT REACHABLE

E-C2 requires all eight C-P1 points and the C1 phase shares from PHASE runs. Three points and all eight PHASE runs are outstanding, so the frozen evaluator refuses for missing input. No E-C2 decision is reported.

### 5.6 Power telemetry and energy: INCONCLUSIVE, energy PROVISIONAL

Evidence: `evidence/power/`.

**What the on-board telemetry showed:**
- The only power reading available is `power1_average` in hwmon. On RDNA4 it reports firmware **socket** power, not total board power.
- During the n = 4096 runs, isolated single samples (taken every 0.12 s) reached 384 W in the completed run and 454 W in the void run, under the 210 W cap.
- One sample at n = 1024 reached 316 W.
- Load means were 209.4–209.9 W; 30–60 s rolling means were at most 213.7 W.

**Read-only analysis:**
- The reported value refreshes about every 4 ms (measured at idle), so each sample is a short-window snapshot.
- If the value were averaged over 1 s or more, the readings next to each spike would require physically implausible power (`evidence/power/window-bound.json`).

**Not established:**
- whether the short-window excursions are real electrical draw or telemetry artefacts;
- their true electrical duration;
- the board-level power.

**Status and consequences:**
- The project owner closed the investigation as **INCONCLUSIVE**. These findings are **limitations, not established hardware defects**.
- The 210 W cap was set as a thermal-protection measure. It is **not** a verified instantaneous board-power ceiling.
- **All energy figures in the evidence are PROVISIONAL. No energy-saving claim is made.**

### 5.7 Track A (exact integer GEMM): NOT EXECUTED

- The implementation (`code/x1/src/atlas_a.cpp`), its CPU unit tests and the independent verifier (`code/verifier/verify_a.py`) exist.
- No Track A run was made on the device. The four pre-registered configurations are listed in [`OUTSTANDING.md`](OUTSTANDING.md).

### 5.8 Track B (FP64 emulation accuracy): ANALYTICAL, NOT CONFIRMED ON HARDWARE

- **NEGATIVE finding, proven analytically.** On the protocol's broad input domain (row and column exponent spread ≤ 52), no GEMMul8 configuration examined (12–20 moduli, fast or accurate mode, every protocol shape) satisfies faithful rounding, the 2-ulp componentwise bound, or the classical FP64 componentwise bound.
  - An explicit witness family W1(D) violates all three.
  - At 12 moduli, K = 256, the witness returns +0 for a true value of about 2⁻⁵¹.
- **How it was checked:** confirmed by an independent bit-exact CPU model of the pinned source, and reviewed by a separate AI agent instance.
- **Not run:** the 26 authorized device witness calls. This is a counterexample to a **universal** accuracy guarantee on a broad domain, not evidence of general inaccuracy.
- A separate, proven **correctly-rounded region** on restricted domains (hypothesis H-B) is preserved, assessed but not tested.
- Details are in [`TRACK-B.md`](TRACK-B.md).

## 6. Not executed

| Item | Status |
|---|---|
| C-P1 points (4096, 2, 20) rerun, (4096, 8, 13), (4096, 8, 20) | Not executed |
| 8 instrumented PHASE runs (C1 reconstruction and conversion share) | Not executed |
| Track A pilot, 4 configurations | Not executed |
| Track B: 26 device witness calls | Not executed |
| C-P3 (floating-point-style contract with rescaling) | Not authorized: its contract has not been independently established |
| Full grids, replication sessions, cold-process timing | Out of scope for this campaign |

Exact configurations and the minimum work per track: [`OUTSTANDING.md`](OUTSTANDING.md).

## 7. Conclusions within scope

1. **Exactness of persistent residues (Track C):**
   - In every completed configuration, keeping INT8 residues across a chain of up to 34 matrix products and decoding once returned the **exact** final integer result on the device.
   - This includes certified chains whose intermediate values exceed the residue range, up to 191 bits against an interval of about 154.4 bits.
   - The verifier flagged the certified negative control. The residue method itself returns the congruent value without any signal.
   - These are independently verified physical results for the tested configurations.
2. **Cost of per-step reconstruction (Track C):**
   - Against this project's implemented per-step reconstruction-and-reconversion baseline, persistent residues were 1.55× to about 4.5× faster at every converged pilot point. The advantage grows with chain length.
   - This is a single-session pilot result about avoided work relative to that baseline, and nothing broader.
3. **Accuracy contracts of FP64 emulation (Track B):** a broad-domain universal-guarantee hypothesis is refuted analytically and by a model. Device confirmation is outstanding.
4. **Not established:** Track A results, any energy result, replication, and the cause of the power-telemetry excursions.

**Disposition: PARTIAL — EXPERIMENTAL CAMPAIGN SUSPENDED.** Limitations: [`LIMITATIONS.md`](LIMITATIONS.md). Computational expenditure: [`RESOURCES.md`](RESOURCES.md). Reproduction: [`REPRODUCE.md`](REPRODUCE.md).
