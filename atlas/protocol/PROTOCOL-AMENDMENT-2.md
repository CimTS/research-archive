# Project Atlas — Protocol Amendment 2 (amends `Q0B/PROTOCOL-AMENDMENT-1.md` and `Q0/REVISED-PROTOCOL.md`)

| Field | Value |
|---|---|
| Date | 2026-12-05 |
| Status | Plan only. **No GPU execution is authorized by this document.** It was prepared without any GPU, device query, remote access, network or installation. |
| Amends | `Q0B/PROTOCOL-AMENDMENT-1.md`, sha256 `eeaa8b9e164536fb99e24b1361e78bc2e3094bd8c579a35b314d405aa3d7bca1`, cited as "A1 L*n*"; `Q0/REVISED-PROTOCOL.md`, sha256 `52c7f751e75d9ff6e994912d2d1456a1fbce464144fe821208be0fd8989b8c6f`, cited as "P L*n*". Neither is modified. |
| Authority | `Q1P/OWNER-Q1P-AUTHORIZATION.md` (verbatim owner text), sha256 `178c01948f6e850c1ec9a9eb6d3f805c68b8d04b2d9672fbf5b5d6af4f0735a8`, cited as "owner L*n*". The owner accepted Amendment 1 subject to qualifications (owner L7); its §3 (L37–45) and §5 (L59–67) are implemented here. |
| Builds on | `A2A/A2A-ADDENDUM-1.md` ("Add. L*n*"), `A2A/A2A-report.md` ("A2A L*n*"), the pinned GEMMul8 sources under `A2A/sources/gemmul8/GEMMul8` ("G *file:line*"), and the lead's CPU-test output `Q1P/evidence/cpu_unit_tests.out` ("lead CPU-test finding"). |
| Precedence | Where this amendment differs from Amendment 1 or REVISED-PROTOCOL, this amendment governs. Everything else is unchanged. |
| Scope | No experiment or track is added (owner L67). Section 5 changes *where* the already-required τ calibration samples, not what Track B evaluates. |

| Key | Script → output | Content | Checks |
|---|---|---|---|
| [R…] | `Q1P/scripts/amend2_restarts.py` → `Q1P/evidence/amend2_restarts.out` | Restart false-trigger rate, choice of R_max, per-look ranks, exact family-wise coverage, AR(1) simulation of the whole procedure with restarts, energy schedule | 12 pass |
| [T…], [Q1.…], [F.…] | `Q1P/evaluator/test_atlas_pilot_evaluator.py` → `Q1P/evidence/evaluator_tests.out` | CPU-only tests of the frozen evaluator on synthetic inputs | 103 pass, 68 of them negative controls |

Both are standard library only, run with `python3 -I`, deterministic, and two runs of each gave byte-identical output. All paths are relative to the Atlas directory.

---

## 0. Summary

| § | Change | Replaces / amends |
|---|---|---|
| 1 | Qualification predicate: nonempty PASS set, every REQUIRED-CORE vector PASS, zero FAIL, zero INVALID-TEST pending, identity OK and hash chain verified; all-unsupported is never qualification | A1 §3.2 "Gate" (L300–303); the first half of E-Q1 (A1 L462); P L211 |
| 2 | Mathematically safe (no-wrap) INT32 limits for the initial Tracks A and C; wrap-consistent observations are L-claims only | The second half of E-Q1 (A1 L462); the last sentence of A1 §3.3 (L318); the "unless" clauses of P L205 and P L289 for the initial experiments |
| 3 | A track failure that a standalone reproduction does not reproduce is INCONCLUSIVE, not attributed to track code | A1 §1.3 last bullet (L64) |
| 4 | R_max = 3 restarts; Bonferroni α/28 over all looks of all schedules; new ranks; energy cannot restart | A1 §4.1 ranks (L380) and §4.2 independence check (L412–414) |
| 5 | τ calibration covers every (mode, N, shape, input class) of the B2 evaluation, on disjoint seeds and matrices, frozen and hashed before evaluation; τ rule pre-registered | P L333; B-P B2 (A1 L456); E-B2 (A1 L468) |
| 6 | The pilot-expansion evaluator, its input schemas and refusal rules; its sha256 is frozen here | A1 §5 "Freezing procedure" (L439–445), item (iii) |
| 7 | Change table | — |
| 8 | Integrity, reproduction, what is not verified, notes for the harness | — |

---

## 1. Qualification predicate (replaces A1 §3.2 "Gate", L300–303, and the qualification half of E-Q1, A1 L462)

Owner L39: "A path must produce a nonempty set of successful, applicable correctness tests covering its intended use before it can be qualified." Owner L41: "An all-unsupported outcome is not qualification."

**The problem.** A1's gate, "qualified iff every supported valid vector PASSES" (A1 L301), is vacuously true when no vector is supported: a path whose probe returns not-supported, or whose every vector is UNSUPPORTED-API, has no supported valid vector and therefore no failing one. It also lets a path qualify while vectors that its intended use needs (for example the full-range K limits) are unsupported.

### 1.1 Definitions

- A **path** is (interface, operand types, layout, backend setting `ROCBLAS_USE_HIPBLASLT`), bound to the binary and suite hashes in the process's identity record. The four Q1 paths are `hipblasGemmEx.i8i32.TN`, `hipblasGemmStridedBatchedEx.i8i32.TN`, `hipblasDgemm.NN` and `hipblasSgemm.NN`; each is evaluated separately for each backend setting `unset`, `0`, `1`.
- The **final outcome** of a test ID is the outcome of its last record. Only INVALID-TEST may be followed by a re-run of the same ID (A1 L297: "the corrected vector is re-run with the original record kept"). A re-run after PASS, FAIL or any other outcome is a protocol violation and the evaluator refuses the file [Q1.15].
- **Test IDs and classes.**
  - Integer paths: PROBE (probe); V1–V8, R1–R7 (valid; V6 is always UNSUPPORTED-DOC, A1 L273); N1–N6 (control; N5 always UNSUPPORTED-DOC); D1 (discriminator); RES-N1 (residue).
  - FP paths: PROBE (probe); F1–F6, FX1, FX2 (valid).
- **REQUIRED-CORE sets** (the vectors that represent the paths' intended use):
  - integer paths: **V1, V2, V3, V4, V5, V7, V8, R1, R2, R3, R5** — the in-range accumulator limits (Add. L191–200), random full-range data at a small, a padded, a large-K and the near-limit K = 131071 shape;
  - FP paths: **F1, F2, F3, F4, FX1, FX2**.
- **Why FX1 and FX2 are core.** The classical γ_K·(|A||B|) contract alone is too loose to detect reduced precision: a GEMM computing with 11-bit significands passes it at K = 2048 in FP32 (lead CPU-test finding, `Q1P/evidence/cpu_unit_tests.out` L2). FX1/FX2 use integer-valued inputs for which every partial sum is exactly representable for any summation order, with or without FMA — FP64: |a|, |b| ≤ 2^20, K = 4096, so |partial sums| ≤ 2^40·2^12 = 2^52; FP32: 12-bit a with b = ±1 at K = 2048, and 12-bit a with 6-bit b at K = 32, so partial sums < 2^23 — and their contract is **exact equality**. They therefore detect reduced-precision arithmetic that the γ_K contract cannot.

### 1.2 The predicate

A path is **QUALIFIED** iff all of the following hold:

| # | Condition |
|---|---|
| (i) | Its set of PASS outcomes is **nonempty**. |
| (ii) | **Every REQUIRED-CORE vector's final outcome is PASS.** An UNSUPPORTED-API or SKIPPED-PROBE-UNSUPPORTED final outcome on any required-core vector means **NOT QUALIFIED: unsupported for intended use**. |
| (iii) | **Zero FAIL** among valid-class vectors, core or not. |
| (iv) | **Zero INVALID-TEST pending**, in any class of that path (the suite must be complete). |
| (v) | The process's **identity record is present and OK and the hash chain verifies** (§6.2). Otherwise the evaluator refuses the whole file; no path in it is evaluated. |
| (vi) | The harness's own summary for the path **agrees** with the evaluator's recomputation. A disagreement is flagged and the path is NOT QUALIFIED until the harness is diagnosed. (This is stricter than "flag"; it ensures that a harness bug cannot qualify a path.) |

Further rules:
- **All-unsupported is never qualification** (owner L41): it fails (i) and (ii) [Q1.09, Q1.10].
- **Controls, discriminators, residue checks and probes never count as PASS.** Their allowed outcomes are OBSERVED-WRAP/-SATURATE/-OTHER (or PROBE-OK/PROBE-UNSUPPORTED for the probe), UNSUPPORTED-*, INVALID-TEST or SKIPPED-PROBE-UNSUPPORTED. A PASS on any of them is a schema violation and the file is refused [Q1.16, Q1.17].
- A PASS, PROBE-OK or OBSERVED-* outcome with a non-zero `api_status` is refused [Q1.18]: a call that returned an error cannot pass.
- If the probe is PROBE-UNSUPPORTED, every other vector except V6/N5 must be SKIPPED-PROBE-UNSUPPORTED (A1 L287: "no vector is run on it"); if it is PROBE-OK, none may be [Q1.22].
- **Non-core restrictions.** A non-core valid vector whose final outcome is UNSUPPORTED-API (for example R4 1024³, R6 small-K or R7 misaligned base) does not prevent qualification, but it is listed as a restriction; tracks may use the path only for the operand types, layouts and shapes that were supported and passed (A1 L302) [Q1.12].
- Pass rates remain PASS/(PASS+FAIL) over valid vectors (A1 L303).

Consumers are unchanged (A1 §1.2, §1.4): a qualification is consumed per (path, backend setting) by whichever configurations call it.

---

## 2. Safe INT32 limits for the initial Tracks A and C (amends A1 §3.3 and E-Q1; P L205, L289)

Owner L43: "Retain mathematically safe INT32 accumulation limits for the initial Tracks A and C experiments. Observations consistent with wrapping are useful findings but do not establish universal overflow guarantees across different shapes, solutions or backend implementations."

**Deleted for the initial experiments:**
- the clause of E-Q1 "Extended K on p ⇔ D1 = 16,777,216 **and** N1–N4 and N6 equal their wrap predictions, under every backend setting used" and its consequence "K limits follow" (A1 L462);
- the last sentence of A1 §3.3: "Extended K beyond the no-wrap limits (P L205) is allowed on a path only if, for every backend setting it runs under, D1 = 16,777,216 **and** N1–N6 match the wrap prediction on that path" (A1 L318);
- for the same experiments, the exceptions "unless Q1 has positively established wrap for that exact path" (P L205) and "unless wrap is established" (P L289).

**Rule.** Every K used by the initial Track A and Track C experiments (pilots C-P1–C-P3 and A-P, and the grids of P §6.3 and §7.2 as amended) obeys the no-wrap limits of Add. L191–200, whose partial sums are monotone (Add. L208): K ≤ 131,071 for full-range (−128)(−128) products (V1), K ≤ 132,104 for (−128)(127) (V3), and K ≤ 133,144 for centred |r| ≤ 127 operands (V4/V5). The largest K in either grid is 16,384 (P L251, L295), so **no grid point is removed** by this rule; it only withdraws the licence to go beyond the limits.

**What wrap-consistent observations are.** They are reported only as **L-claims** (A1 L309): "call X (build, backend setting, solution) returned …", scoped to that call, library build, backend setting and recorded solution (Add. L210). They never license K beyond the no-wrap limits in the initial A and C experiments, whatever D1 and N1–N6 show. The evaluator reports them under `observations_L_claims_only` and always reports the no-wrap limits as the K limits [Q1.04].

**Later relaxation** (any use of K beyond the no-wrap limits, in any track) requires a new hashed amendment and the owner's approval.

---

## 3. Failure attribution (amends A1 §1.3, L57–64)

Owner L45: "Treat failure attribution as inconclusive when a standalone reproduction does not reproduce a track failure. Do not automatically attribute the failure to track-specific code."

A1 L64 ("If the call does not reproduce the error, the fault is attributed to the track's own code") is **replaced** by the following. The first three bullets of A1 §1.3 (invalidate the configuration, exclude the variant within the track, re-run the failing GEMM's exact operands as a standalone Q1 vector) are unchanged.

| Standalone Q1-style reproduction of the failing call | Attribution recorded | Consequence |
|---|---|---|
| Reproduces the error | **LIBRARY PATH** (a Q1 fact) | The path is disqualified for every configuration that uses it (A1 L63, unchanged). |
| Does **not** reproduce the error | **INCONCLUSIVE** — not attributed to track-specific code, not to the library | The variant stays excluded within its track (A1 L61) until resolved. The path keeps its Q1 qualification for other configurations, but every result that uses the path carries the open INCONCLUSIVE record (configuration, operands' generator indices, backend setting, solution name) until it is resolved. |

**Evidence that resolves an INCONCLUSIVE attribution** (any one row suffices; each is recorded with its hashes):

| Evidence | Resolves to |
|---|---|
| **Call-boundary capture** inside the failing track process: the exact operands and the output of the library call are copied out at the call boundary in the same run that fails. If the captured output differs from the exact product of the captured operands, the library call produced the error under in-process conditions. | LIBRARY PATH, with the in-process conditions recorded (and the standalone non-reproduction noted as a condition dependence). |
| The same capture shows the library output **equal** to the exact product of its captured inputs, while the track's final output is wrong. | TRACK CODE (the error is before or after the library call). |
| A standalone reproduction under **matched conditions** reproduces the error: the same leading dimensions, strides, batch layout, base-pointer alignment and offsets, handle and workspace settings, stream, the preceding sequence of calls in the track step, the backend setting and the recorded solution name. | LIBRARY PATH under those conditions. |
| Repeated in-process runs of the failing step show the error is intermittent; this localises nothing by itself. | Stays INCONCLUSIVE; recorded as non-deterministic. |

Without one of the first three rows the attribution remains INCONCLUSIVE in every report.

---

## 4. Adaptive block-size restarts (amends A1 §4.1–4.2)

Owner L63: "Account for statistical error across any adaptive block-size restarts, not merely within a single stopping schedule."

### 4.1 The problem [R0, R1, R2]

A1 computes its ranks (3..14, …, 49..80, A1 L380) for **one** schedule of 7 looks at α/7 [R0.1–R0.2]. The r₁ rule (A1 L412–414) can restart that schedule with doubled B, and each restart adds 7 more looks. If the α/7 ranks are re-used in every schedule, the exact family-wise coverage of 4 schedules is 0.975593⁴ = **0.9059 < 0.95** [R2.5].

The rule fires often even when blocks are independent. With 16 i.i.d. Gaussian block statistics, P(|r₁| > 0.2) = **0.4096** (200,000 replicates, s.e. 0.0011) [R1.1], because the sampling s.d. of r₁ at 16 blocks is about 0.25. Restarts must therefore be planned for, not treated as rare.

### 4.2 Amended rule (pre-registered)

- **R_max = 3** restarts, i.e. **at most 4 schedules** per point, with B = 50, 100, 200, 400.
  - Choice criterion, stated before the computation: the smallest R_max for which the probability that every schedule triggers (exhaustion) is ≤ 5% under i.i.d. blocks. With p = 0.4096 that probability is 0.4096, 0.168, 0.0687, **0.0281**, 0.0115 for R_max = 0…4, so R_max = 3 [R1.2]. R_max = 2 would leave 6.9% of points with *independent* blocks non-converged by exhaustion.
- **Family:** all 7 looks of all R_max + 1 = 4 schedules that could be run, **28 looks**. **Bonferroni α/28 = 0.001786 per look.**
- **Ranks** (exact binomial, largest j with 2·P(Bin(b, ½) ≤ j−1) ≤ α/28; CI = [x_(j), x_(b+1−j)]) [R2]:

| Look b | 16 | 24 | 32 | 48 | 64 | 96 | 128 |
|---|---|---|---|---|---|---|---|
| Amended ranks (α/28) | 2..15 | 5..20 | 7..26 | 13..36 | 20..45 | 33..64 | 46..83 |
| Per-look level | 0.999481 | 0.998456 | 0.999465 | 0.999283 | 0.998437 | 0.998576 | 0.999004 |
| A1 ranks (α/7), withdrawn | 3..14 | 6..19 | 9..24 | 15..34 | 21..44 | 35..62 | 49..80 |

- **Exact coverage for i.i.d. blocks:** one schedule's 7 looks 0.994754; all 28 looks of 4 independent schedules **0.994754⁴ = 0.979180** [R2.3]; the Bonferroni guarantee from the per-look levels is ≥ 0.970807 [R2.4]. The CI reported at the stopping point is one of these 28 intervals, whatever data-dependent path (restarts, stopping look) led to it, so its miss probability is at most the family's.
- **Procedure per point**, in this order:
  1. In schedule s (B = 50·2^s), collect 16 blocks and compute r₁ of the block statistics (lag-1 sample autocorrelation, mean-centred; r₁ = 0 if all 16 are equal).
  2. If |r₁| > 0.2 and s < 3: stop this schedule at 16 blocks (no further blocks are recorded in it) and restart on new blocks with 2B. Earlier blocks are reported, not pooled (A1 L414).
  3. If |r₁| > 0.2 and s = 3: stop. The point is **NON-CONVERGED-AUTOCORRELATION**; its 16-block interval (ranks 2..15) is reported with that label, and the P L167–169 diagnostics apply.
  4. Otherwise stop at the first look b ∈ {16, 24, 32, 48, 64, 96, 128} where the half-width (x_(b+1−j) − x_(j))/2 ≤ the target × the median of the first b block statistics (target 1% for n ≥ 2048, 2% otherwise, P L162). A point not converged at 128 is **NON-CONVERGED-CHECKPOINT** with the 128-block interval (A1 L382).
  - A restart that the rule did not require, a required restart that is missing, more than 4 schedules, or a B other than 50·2^s are protocol violations; the evaluator refuses them [T.04–T.08, T.11].
- **What the interval estimates.** It covers the median of the block-statistic distribution for the B of the stopping schedule. For a symmetric per-call distribution this is the per-call median for every B; otherwise it may differ slightly between B values. This is stated with every interval (A1 §4.3 wording rule, unchanged).

### 4.3 Simulation of the whole procedure with restarts [R3]

Gaussian AR(1) noise, true median 1.0, block statistic = median of B samples, 400 runs per cell, fixed seeds, target 1%. "NO-ACCOUNTING" uses the α/7 ranks in every schedule on the same sample stream.

| CV | φ | Amended: coverage at stop | No accounting: coverage | Amended: converged / NC-128 / NC-autocorrelation | Mean schedules |
|---|---|---|---|---|---|
| 2% | 0.0 | 1.000 | 1.000 | 0.965 / 0.000 / 0.035 | 1.75 |
| 2% | 0.3 | 0.998 | 0.998 | 0.980 / 0.000 / 0.020 | 1.62 |
| 2% | 0.6 | 0.998 | 0.995 | 0.978 / 0.000 / 0.022 | 1.68 |
| 2% | 0.9 | 1.000 | 0.993 | 0.983 / 0.000 / 0.018 | 1.58 |
| 10% | 0.0 | 1.000 | 1.000 | 0.970 / 0.003 / 0.028 | 1.56 |
| 10% | 0.3 | 1.000 | 0.985 | 0.948 / 0.035 / 0.018 | 1.67 |
| 10% | 0.6 | 0.998 | 0.998 | 0.557 / 0.407 / 0.035 | 1.71 |
| 10% | 0.9 | 0.998 | 0.990 | 0.045 / 0.935 / 0.020 | 1.53 |

**Nominal vs simulated, honestly:**
- Nominal family-wise coverage is 0.95 (exact i.i.d. value 0.9792). Simulated coverage at the stopping point is **0.998–1.000** in every cell, above nominal; the procedure is conservative, as A1's was (A1 L405). The Monte Carlo s.e. near 0.95 is about 0.011, so cells cannot be distinguished from each other at this precision; the exact computation [R2] is the evidence that the accounting matters (0.979 vs 0.906), not the simulation.
- **Costs of the accounting:** wider intervals mean more non-convergence at high noise — at CV 10%, φ = 0.6 the checkpoint is reached in 40.7% of points versus 16.5% without accounting, and at φ = 0.9 in 93.5% versus 88.5%.
- **The restart rule responds mostly to noise.** With B = 50 the block medians are already nearly independent under AR(1) (A1 L392–395 reports mean block r₁ of −0.039 to 0.058), and the observed exhaustion rate (1.8–3.5%) is close to the i.i.d. prediction (2.8%). The threshold 0.2 is A1's and is not changed here; a different threshold would need a new amendment.
- The model is Gaussian AR(1) only (A1 L547). Heavier tails, regime shifts or longer memory are not covered.

### 4.4 Energy schedule: no restart

A1 defines the r₁ check only "at the 16-block look" of the timing block schedule (A1 L412); the energy rule (A1 L383) has looks at 8, 12, 16 and 24 windows and no restart. **Energy windows never restart.** Their r₁ is reported as a diagnostic only. Their family is therefore the 4 looks at α/4, with ranks 1..8, 2..11, 3..14, 6..19 and exact coverage 0.982083, unchanged [R0.3, R4.1]. A restart rule for energy would need a new amendment.

---

## 5. Floating-point accuracy-threshold (τ) calibration (amends P L333, A1 B-P B2 L456, E-B2 L468)

Owner L65: "Ensure the floating-point accuracy-threshold calibration covers every intended configuration and remains separate from its evaluation data."

### 5.1 Why the n ≤ 512 pilot cannot represent the evaluation

P L333 freezes τ "per (mode, N) from a pilot run at n ≤ 512", while the B2 evaluation runs n ∈ {256, 512, 1024, 4096, 8192, 16384} (P L356), N ∈ {12, …, 20}, and the K-blocking check at K ∈ {131072, 131073, 262144} (P L208, moved to B2 by A1 L85). A1's B-P lists only N ∈ {12, 14, 16, 20} (A1 L456). Calibration at n ≤ 512 is **not** representative of larger K, for two source-level reasons:
1. **Scaling depends on K.** In fast mode the per-row shift is ⌊log2 P − ½·log2(‖row‖₂²)⌋ (G `src/oz2/scaling/fast/calc_sft.hpp:13–21`), where ‖row‖₂² is a sum of squares over the K entries (G `src/oz2/scaling/fast/find_max.hpp:48`). For rows of comparable entries this falls by about ½·log2 K bits as K grows, so fewer significand bits of each input are retained (inputs are truncated after scaling, A2A L279) and the error relative to (|A||B|)·u grows with K. Accurate mode sets its shift from a computed bound on the product (G `src/oz2/scaling/accu/find_max.hpp:942–943`), which also depends on K; its K-dependence is not derived here.
2. **A different code path at K > 2^17.** INT8 K-blocking is enabled for every non-256 modulus when k > K_BLOCK_INT8 = 2^17 (G `src/oz2/core/matmult.hpp:24, 39–41`). No n ≤ 512 run exercises it.

Interpolation between N values or extrapolation in K is therefore not used. **Every configuration the evaluation uses gets its own calibration points.**

### 5.2 Calibration design

| Axis | Calibrated values (all combinations) |
|---|---|
| Mode | fast, accurate |
| N | 12, 13, …, 20 (every N of P L356, not only 12, 14, 16, 20) |
| Shape (m × n × k) | Square n × n × n for n ∈ {256, 512, 1024, 4096, 8192, 16384} (P L356); K-blocking shapes 32 × 32 × {131072, 131073, 262144} (P L208, "small m and n", fixed here at m = n = 32) |
| Input class | the classes of P L348–354, keyed `phi0.5`, `phi1`, `phi2`, `phi4` (φ-scaled, A2A L447), `normal`, `cancellation`, `wide-exponent`, `adversarial-truncation`, `subnormal-output` |
| Seeds | ≥ **8** distinct calibration seeds per (mode, N, shape, class) |
| α, β | α = 1, β = 0 only (P L331). The separate α/β runs are outside the contract (A2A L431) and are reported descriptively, with no τ-based pass or fail. |
| Special values | out of contract (P L355); no τ |
| Verification | exhaustive-exact for n ≤ 1024 and for the K-blocking shapes (P L335, L208); for n > 1024 the P L335–340 sampled scheme (≥ 4096 entries plus the full rows, columns, boundary and cancellation entries) |

That is 2 × 9 × 9 × 9 = 1,458 (cell, class) pairs and at least 11,664 calibration records, plus the K-blocking evaluation of §5.5 (486 cells).

**Sampled cells (n > 1024).** The calibration maximum at n > 1024 is a maximum over sampled entries, so it can underestimate the maximum over all entries, exactly as the evaluation can miss isolated violations (P L341). This is stated with every τ at n > 1024.

**Planning cost (not a limit, owner L108).** Using the exact-reference rate of 0.33–0.43 µs per multiply-add (P L183) and the per-record work n³ (exhaustive), about (4096 + 8n)·n (sampled) and 32·32·k (K-blocking), the calibration needs about 6.1·10¹² multiply-adds: **about 560–730 CPU-hours**, or 70–90 hours on the 8 threads P L98 allows, most of it at n = 16384. This is the dominant CPU cost of B2 and must be recalibrated on the target host (P L183).

### 5.3 Separation from evaluation data

- **Seed ranges** (counter-based generator of P L183):
  - calibration seeds **1,000,000 – 1,999,999**;
  - evaluation seeds **2,000,000 – 2,999,999**.
- **Different generated matrices.** Every record carries the sha256 of its generated A and B. No evaluation matrix hash may equal any calibration matrix hash.
- **Freezing order.** The τ table is computed from calibration records only (`--emit-tau-table`, §6.1, which refuses if any evaluation record is present), its sha256 is logged in the session log, and only then is any evaluation output produced. Every record carries a session-log sequence number `seq`: all calibration records precede the freeze record, all evaluation records follow it, and every evaluation record names the frozen table's hash.
- **Mechanical checks** (the evaluator refuses on any failure): seed overlap [T.44]; a seed outside its range [T.46]; a shared matrix hash [T.45]; an evaluation record before the freeze ("τ evaluated before frozen") [T.47]; a calibration record after the freeze [T.48]; a frozen hash that differs from the table recomputed from the calibration records [T.49]; an evaluation record that names another table [T.55]; a (cell, class) with fewer than 8 calibration seeds [T.50–T.52]; sampled verification where exhaustive-exact is required [T.54].

### 5.4 How τ is computed (pre-registered)

For each calibration record, ρ = max over its checked entries with (|A||B|)_ij > 0 of |Ĉ_ij − C_ij| / ((|A||B|)_ij·u), u = 2^−53 (P L332, L344). Entries with (|A||B|)_ij = 0 and Ĉ_ij ≠ C_ij are counted separately; no finite τ admits them, so they are reported as findings in calibration and as violations in evaluation.

For each cell (mode, N, shape), pooling all input classes and seeds:

> ρ_max = max ρ;  **log2 τ = max(0, ⌈log2(4 · ρ_max)⌉)**, i.e. **τ = ρ_max × safety factor 4, rounded up to a power of two**, and τ = 1 if ρ_max = 0.

The table also records ρ_max per input class (descriptive). It is serialized as canonical JSON (sorted keys, separators "," ":", ASCII; floating-point values as `repr` strings), and its sha256 is the frozen hash. An evaluation record **violates** the contract iff ρ > τ of its cell, or it has an error where (|A||B|)_ij = 0 [T.43].

- **Why per shape and not per (mode, N) only.** §5.1 shows that the attainable accuracy depends on K, so one τ per (mode, N) would be set by the largest K and would be loose at small n. P L333's "per (mode, N)" becomes per (mode, N, shape).
- **Why pooled over classes.** The contract is a property of the method at a configuration, not of an input distribution (P L332). Pooling makes the wide-exponent class, the known fast-mode weakness (A2A L450), set τ for fast mode; the per-class maxima keep that visible.
- **Why factor 4 and a power of two.** The calibration maximum is a sample maximum: with s exchangeable calibration seeds, a new seed exceeds their maximum with probability up to 1/(s+1). The factor 4 (two bits) gives headroom beyond the sampled tail; rounding up to a power of two removes any tuning freedom below one bit. There is no distribution-free guarantee that evaluation stays below τ; a violation is an accuracy finding, not a protocol failure (P L74).

### 5.5 E-B2 as amended

E-B2: τ per (mode, N, shape) from the calibration of §5.2–5.4, frozen and hashed before any evaluation output. The K-blocking check (P L208, A1 L85) is the pilot's B2 evaluation: every (mode, N, K-blocking shape, class) has at least one evaluation record on evaluation seeds, judged against the frozen τ. Consequence: the P §8.2 grid runs as written, each record judged against its cell's τ.

---

## 6. Pilot evaluator freezing (amends A1 §5 "Freezing procedure", L439–445)

Owner L61: "Implement and hash the pilot-expansion evaluator before observing physical results."

### 6.1 The frozen evaluator

| Item | Value |
|---|---|
| Evaluator | `Q1P/evaluator/atlas_pilot_evaluator.py` |
| **Evaluator sha256** | **`ec919437894c56100d97a2b181671bf5c527024d88e8b89a9cb17b0799f9c411`** |
| Tests | `Q1P/evaluator/test_atlas_pilot_evaluator.py`, sha256 `dcb081b2259b48cac0608d8cfb87aa10c8f68039db08067869a5e20928025bb1` |
| Test output | `Q1P/evidence/evaluator_tests.out`, sha256 `b7acaaea5896b6c72d1a1ad73ddc4ad46ffb627f5eb9aba2cb381186bfdd45f4` (103 checks pass, 68 negative controls) |
| Restart script | `Q1P/scripts/amend2_restarts.py`, sha256 `b34cff5425402067da9a2be9290a7a1c3e82714e993c22bb9537dd68eeddbe14` → `Q1P/evidence/amend2_restarts.out`, sha256 `767a1bcd475efa64b788fba89be7a8516f0e745ea14e138cb3c5a99a31721edc` |
| Amendment sha256 | in `Q1P/PROTOCOL-AMENDMENT-2.sha256` (a file cannot contain its own hash) |

**Procedure:**
1. **Before any physical result is observed** (before the first Q1-P launch), the session log records (i) this amendment's sha256 from `PROTOCOL-AMENDMENT-2.sha256`, (ii) the evaluator sha256 above, and (iii) Amendment 1's sha256. The same two Amendment 2 values are written to `freeze.json` in the pilot-results directory (§6.2). The evaluator refuses to run if its own sha256 differs from `freeze.json` [F.01] or if `freeze.json` is missing [F.02]; with `--amendment PATH` it also checks the amendment's hash [F.03].
2. The predicates and the evaluator may not be edited after any pilot result has been seen, except by a new hashed amendment that states why and lists the results already seen (A1 L444, unchanged).
3. τ is frozen with `python3 -I Q1P/evaluator/atlas_pilot_evaluator.py DIR --emit-tau-table` on calibration records only (§5.3); the printed `tau_table_sha256` is logged before any B2 evaluation output.
4. Decisions are produced with `python3 -I Q1P/evaluator/atlas_pilot_evaluator.py DIR [--predicates …] --out decisions.json`. Exit status: 0 evaluated without flags; 3 evaluated with flags (decisions written); 2 refused (message `REFUSED[code]: …` on standard error, nothing written); 64 usage. The output is deterministic (sorted keys, ASCII, no timestamps) [Q1.05, T.60]. Predicates may be evaluated separately as each track's pilot completes (tracks are independent, A1 §1.6); a requested predicate whose input is missing is refused [T.62].

### 6.2 Input schemas

All inputs are ASCII JSON. **Every floating-point value is a JSON string** (e.g. `"1.25e-16"`); a JSON number with a fraction or exponent anywhere, a NaN/Infinity constant, or a duplicate key is a schema violation. Unknown keys are ignored unless stated.

**`DIR/freeze.json`:** `{"schema":"atlas.freeze.v1","amendment2_sha256":<hex>,"evaluator_sha256":<hex>}`.

**`DIR/q1/*.jsonl` (E-Q1): the harness's FIXED record format**, exactly three files, one per backend setting.
- One JSON object per line, canonical: `json.dumps(obj, sort_keys=True, separators=(",",":"), ensure_ascii=True)`; a line that is not byte-identical to its canonical form is refused [Q1.30]. Integers are JSON integers; floating-point values appear only as strings [Q1.31]; booleans `true`/`false`.
- Every record has `kind`, `seq` (0, 1, 2, … consecutive), `prev_hash` (64 hex; 64 zeros for seq 0) and `record_hash` = sha256(`prev_hash` + "\n" + canonical(record without `record_hash`)), lowercase hex, UTF-8. Any edit, deletion or reordering breaks the chain and is refused [Q1.26–Q1.28].
- seq 0, kind `identity`: `ok` (bool), `reasons` (array of strings, empty if ok), `expected_pci`, `hip_pci`, `uuid`, `gcn_arch`, `power_cap_uw` (int), `backend_setting` (`"unset"|"0"|"1"`), `binary_sha256`, `suite_sha256`; other fields ignored. Refused if missing or missing a field [Q1.35, Q1.36]; if `ok` is not true or `reasons` is non-empty [Q1.32]; and, as independent checks, if `hip_pci` ≠ `expected_pci` [Q1.33], `gcn_arch` is not gfx1201, `power_cap_uw` ≠ 210,000,000 (A1 §3.5) [Q1.34], or the three processes differ in PCI address, UUID, architecture, binary or suite hash [Q1.37].
- kind `test` (all records between identity and summary): `path` (one of the four paths), `backend_setting` (must equal the identity's), `test_id`, `class` (`probe|valid|control|discriminator|residue`, must match the ID's class in §1.1), `required_core` (must equal membership in the §1.2 core sets, else refused [Q1.20]), `outcome` (one of PASS, FAIL, UNSUPPORTED-API, UNSUPPORTED-DOC, INVALID-TEST, OBSERVED-WRAP, OBSERVED-SATURATE, OBSERVED-OTHER, PROBE-OK, PROBE-UNSUPPORTED, SKIPPED-PROBE-UNSUPPORTED), `api_status` (int), `observed` (string or null); others ignored. Every test ID of every path must be present [Q1.21].
- Last record, kind `summary`: `paths` maps each of the four paths to `{"qualified", "pass", "fail", "unsupported_api", "unsupported_doc", "invalid"}`. **Count definitions** (over class `valid` test IDs, by final outcome): `pass` = #PASS; `fail` = #FAIL; `unsupported_api` = #(UNSUPPORTED-API or SKIPPED-PROBE-UNSUPPORTED); `unsupported_doc` = #UNSUPPORTED-DOC; `invalid` = #INVALID-TEST. `qualified` is the harness's own application of §1.2 (i)–(iv). Any disagreement with the evaluator's recomputation is flagged and the path is not qualified [Q1.23, Q1.24, Q1.29].
- For N1–N4, N6 and D1, if `observed` is a single decimal integer, the evaluator checks that the OBSERVED-* classification matches the predictions of Add. L192–202 and flags a mismatch [Q1.25]; otherwise the classification is reported as not checkable.

**`DIR/c_pilot.json` (E-C1–E-C3), `DIR/a_pilot.json` (E-A), `DIR/b_pilot.json` (E-B1–E-B3):** the exact field lists are in the evaluator's docstring, which is part of the frozen file. In outline:
- A **TIMING** object is one paired ratio: `numerator`, `denominator`, `accounting` (`cold-operand|amortized|end-to-end`), `n`, `B_initial` (= 50) and `schedules`, a list of `{"B", "block_stats":[…]}` in time order, one entry per schedule of §4.2. The evaluator computes r₁, checks the restart decisions, finds the stopping look and returns Lo, U, the median, the half-width and a status [T.01–T.11].
- **C:** `c_p1.points` (n, d, c, `c_role`, exactness of C1 and C2, TIMING C2/C1 per accounting, C1's instrumented reconstruction-plus-conversion share per accounting); `c_p2` (TL entries with FRE, and MIE/DRE for C1; the W CERTIFIED-NEGATIVE with `flagged`); `c_p3` (exactness, TIMING C3/C1 per accounting).
- **A:** 8 points (w, candidate, n, seed 1, full-range uniform, exactness of A0 and the candidate, TIMING candidate/A0, accounting `end-to-end`).
- **B:** `b1.records` (call, setting, size, determinable, backend label, solution name); `b2.calibration`, `b2.tau_freeze` {`seq`, `tau_table_sha256`}, `b2.evaluation` (each record: `seq`, mode, N, m, n, k, `input_class`, α, β, seed, A and B sha256, verification, entries checked, `max_ratio` = ρ, `zero_den_nonzero_err`; evaluation records also `tau_table_sha256`); `b3.points` (mode, N ∈ {14, 20}, n ∈ {1024, 8192}, GEMM-phase share).

### 6.3 Refusals

The evaluator exits 2 without writing decisions on: a broken hash chain; a missing identity record; an identity that is not OK or not consistent; any schema violation; calibration/evaluation seed or matrix overlap; τ evaluated before it was frozen (or a frozen hash that does not match); a missing predicate input (file, test ID, pilot point, schedule block, calibration coverage); an evaluator hash that differs from `freeze.json`.

### 6.4 Predicates as evaluated (A1 §5 table, with §1–§5 applied)

| ID | Mechanical definition | Notes |
|---|---|---|
| **E-Q1** | §1.2 for each (path, setting). K limits: the no-wrap limits of §2 for every path. | Replaces A1 L462. |
| **E-C1** | FRE = PASS for C1 and C2 at both TL points (c = 8, 20), MIE = DRE = PASS for C1 at both, and the W negative control flagged [T.18, T.21–T.23]. | As A1 L463. |
| **E-C2** | Points are the C-P1 configurations (n, d, c) with n ∈ {1024, 4096}, d ∈ {2, 8}, c ∈ {minimum admitted, 20}; when the minimum admitted c is 20 the two coincide. u = max over both accountings of U. (a) u < 1 at ≥ 1 point; (b) u ≥ 1 at all points **and** C1's share < the half-width (U − Lo)/2 in **both** accountings at all points; (c) otherwise [T.24–T.27]. | **Clarification:** A1 L464 says "all 4 points", but C-P1 (A1 L452) has 2 × 2 × 2 = 8 configurations; "all points" means all 8 (stricter for the rejection branch b). A1 does not say which accounting's half-width; both are required. |
| **E-C3** | U(T(C3)/T(C1)) < 1 in both accountings [T.29–T.30]. | As A1 L465. |
| **E-A** | Per (w, A_i): (a) U < 1 at some pilot n; (b) Lo > 1 at both; (c) otherwise [T.12–T.15]. | As A1 L466. |
| **E-B1** | Per (call, setting): for each pair of adjacent pilot sizes (1000, 1024, 4096, 4100) whose (backend label, solution name) differ, **or either is undeterminable**, the P §8.1 sizes strictly between them are added; between identical pairs they are "not run: redundant"; sizes outside the pilot range (8192, 16384) run per P §8.1 [T.32–T.34]. | An undeterminable entry never establishes redundancy. |
| **E-B2** | §5.5 [T.40–T.58]. | Replaces A1 L468. |
| **E-B3** | Per (mode, N): "above 0.5" means share > 0.5 (P L361: "first exceeds 50%"). Opposite sides → add n ∈ {2048, 4096}; both ≤ 0.5 → add 16384; both > 0.5 → add 512 [T.35–T.36]. | Both modes are required. |

Common rules: every interval is the §4.2 interval at the stopping point; a non-converged status is flagged and reported with the decision. An **exactness failure** at any point used by E-C2, E-C3 or E-A blocks that predicate's branches for the affected variant (BLOCKED-EXACTNESS / EXCLUDED-EXACTNESS), because a configuration that fails exactness has no reportable timing (P L69–70) and is diagnosed per §3 [T.16, T.28]. If E-C1 is false, E-C2 and E-C3 are computed but marked NOT APPLIED (A1 L463) [T.21].

---

## 7. Change table

| Location | Change | Owner item | Evidence |
|---|---|---|---|
| A1 §3.2 Gate (L300–303); E-Q1 first half (A1 L462); P L211 | Qualification predicate (i)–(vi); REQUIRED-CORE sets; controls and probes never PASS (§1) | L39, L41 | [Q1.01–Q1.38] |
| §1.1 FP core set | FX1, FX2 added as exact-equality core vectors | L31, L39 | lead CPU-test finding (`cpu_unit_tests.out` L2); [Q1.12b, Q1.12c] |
| E-Q1 second half (A1 L462); A1 §3.3 last sentence (L318); P L205, L289 "unless" clauses | Deleted for the initial A and C experiments; no-wrap limits retained; observations are L-claims only (§2) | L43 | P L251, L295; Add. L191–208; [Q1.04] |
| A1 §1.3 last bullet (L64) | Non-reproduced failure → INCONCLUSIVE; resolving evidence listed (§3) | L45 | — |
| A1 §4.1 ranks (L380) | R_max = 3; α/28 per look; ranks 2..15 … 46..83 (§4.2) | L63 | [R1, R2] |
| A1 §4.2 independence check (L412–414) | Order of r₁ check and stop; exhaustion → NON-CONVERGED-AUTOCORRELATION; protocol violations refused (§4.2) | L63 | [R3]; [T.03–T.11] |
| A1 §4.1 energy (L383) | Energy cannot restart; α/4 unchanged (§4.4) | L63 | [R0.3, R4.1] |
| P L333; A1 B-P B2 (L456) | τ calibration over every mode, N 12–20, every evaluation shape incl. K-blocking, every input class, ≥ 8 seeds (§5.1–5.2) | L65 | G calc_sft.hpp, find_max.hpp, matmult.hpp; [T.50–T.52] |
| P L333 | Disjoint seed ranges and matrices; freeze before evaluation; mechanical checks (§5.3) | L65 | [T.44–T.49, T.53–T.58] |
| P L333; E-B2 (A1 L468) | τ = 2^⌈log2(4·ρ_max)⌉ per (mode, N, shape) (§5.4–5.5) | L65 | [T.40–T.43] |
| A1 §5 Freezing (L439–445) | Evaluator, schemas, refusals, hashes (§6) | L61 | [F.01–F.03]; §6.1 |
| E-C2 (A1 L464) | "4 points" read as the 8 C-P1 configurations; half-width in both accountings (§6.4) | L61 | [T.24–T.27] |
| E-B1, E-B3 (A1 L467, L469) | Undeterminable never redundant; "> 0.5" boundary (§6.4) | L61 | [T.32–T.36] |

---

## 8. Integrity, reproduction and limits

**Protected files, sha256 before and after this work** (read only; only new files were created):

| File | Before | After |
|---|---|---|
| `Q1P/OWNER-Q1P-AUTHORIZATION.md` | `178c01948f6e850c1ec9a9eb6d3f805c68b8d04b2d9672fbf5b5d6af4f0735a8` | identical |
| `Q0B/PROTOCOL-AMENDMENT-1.md` | `eeaa8b9e164536fb99e24b1361e78bc2e3094bd8c579a35b314d405aa3d7bca1` | identical |
| `Q0/REVISED-PROTOCOL.md` | `52c7f751e75d9ff6e994912d2d1456a1fbce464144fe821208be0fd8989b8c6f` | identical |
| `A2A/A2A-ADDENDUM-1.md` | `4115bcf974bb869f257646d8a0be3cd03ca7a555e65a817d9c260d4300de33ee` | identical |
| `Q0B/scripts/protocol_amend1_stats.py` | `8ff5044a64bf8c79a8147427cefafbe35e29ee806a912eed38fc985496a1b223` | identical |
| `Q0B/scripts/protocol_amend1_cancellation.py` | `4d6d356e53adc306cf899beccf1391d40f771adc453b18857ea0dc9952227e55` | identical |
| `Q0B/scripts/protocol_amend1_citations.py` | `ff674b276f5c2c322b18cc8650b6c25ee467780f9bd678d8ad976e91f6f73b24` | identical |
| `Q0B/scripts/protocol_amend1_refcost.py` | `bf830ce5da8149925ace53d005e76624aac022bce08e244c0b240281cbe81c2a` | identical |
| `Q1P/evidence/cpu_unit_tests.out` (lead's file, cited) | `03340bfc0e55c8cb1f1ec063dd6a9a50cd5f2c29553fe444a655a6affe491ab9` | read only |

New files: this amendment and its `.sha256`; `Q1P/scripts/amend2_restarts.py`; `Q1P/evaluator/atlas_pilot_evaluator.py`; `Q1P/evaluator/test_atlas_pilot_evaluator.py`; `Q1P/evidence/amend2_restarts.out`; `Q1P/evidence/evaluator_tests.out`. The statistical helpers (exact binomial ranks, random-walk coverage, r₁) were copied from `Q0B/scripts/protocol_amend1_stats.py`, which was not edited.

**Reproduction** (from the Atlas directory; CPU only):

```sh
python3 -I Q1P/scripts/amend2_restarts.py > Q1P/evidence/amend2_restarts.out          # about 8 s
python3 -I Q1P/evaluator/test_atlas_pilot_evaluator.py > Q1P/evidence/evaluator_tests.out   # about 6 s
sha256sum Q1P/evaluator/atlas_pilot_evaluator.py      # must equal §6.1
(cd Q1P && sha256sum -c PROTOCOL-AMENDMENT-2.sha256)
```

**Limits: what is not verified**
- **No hardware and no harness output were used.** The evaluator was tested only on synthetic inputs written by its own test file. It has not read a record produced by the C++ harness.
- **Ordering is self-reported.** The evaluator can check the hash chain of Q1 records and the `seq` order of B2 records, but it cannot prove that the freeze log entry preceded the observation of results in wall-clock time; that rests on the session log (§6.1).
- **C, A and B pilot files are summaries**, not hash-chained records. Their block statistics, shares and ρ values are trusted as produced by the track programs; their sha256 values are recorded in the decisions.
- **Statistics:** the exact coverage assumes i.i.d. continuous block statistics; the simulation is Gaussian AR(1) only; the r₁ false-trigger rate was simulated for Gaussian blocks (r₁ is not distribution-free).
- **τ:** there is no distribution-free guarantee that evaluation stays below τ (§5.4). Calibration at n > 1024 uses sampled entries. The accurate-mode K-dependence is not derived (§5.1). The calibration cost in §5.2 is a planning estimate from the research-host rate.
- **FX vectors:** their exact-representability bounds are restated from the lead's message and checked arithmetically here (2^20·2^20·2^12 = 2^52; 2^12·2^11 = 2^23; 2^12·2^6·2^5 = 2^23); the vectors themselves are the harness's.

**Notes for the harness (the fixed format is used unchanged):**
- The summary count semantics were not defined by the format; §6.2 defines them. If the harness counts differently (for example, superseded INVALID-TEST records), every path will be flagged and left unqualified until the two agree.
- The format has no explicit library-build hash. Qualification is bound to `binary_sha256` and `suite_sha256`; if the BLAS libraries are separate shared objects, their hashes should be added to the identity record (an "other" field the evaluator currently ignores) or bound by the Q1 execution manifest.
- `observed` has no fixed format; wrap/saturate consistency is checked only when it is a single decimal integer.
