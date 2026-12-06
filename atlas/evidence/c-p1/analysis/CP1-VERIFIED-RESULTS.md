> **Archive note (added for publication, 2026-12-06; the text below is the unchanged internal record).** Where this record and `REPORT.md` differ, `REPORT.md` governs. Corrections:
> 1. **Entry counts.** "Entries per arm" counts the verifier's exact recomputation, not entries compared against device output. Compared counts are in `REPORT.md` §5.2. At n = 4096 the exhaustive check covers the final outputs (16,777,216 per arm) and C1 intermediates only on 16 seeded rows. C2 is compared on its final output only.
> 2. **"Timing and the power question."** The statement that the ratios are valid because both arms ran under the same regime is **withdrawn**. Paired timing reduces but does not remove sensitivity to power and clock management (`REPORT.md` §5.3, `METHODOLOGY.md` §3.5).
> 3. **The excluded cell.** The (4096, 2, 8) amortized cell is excluded from performance conclusions. Statements that use its value (for example "0.636–0.646" or "both accountings") are descriptive only.
> 4. **Three-way agreement.** The "independent" implementation was written by the builder (`AI-ASSISTANCE.md`). For the non-converged cell, the online record agrees in status only (`ERRATA.md` E4).
> 5. **Paths.** Paths of the form `X1/...` and `OWNER-...` refer to the private project layout. The corresponding archive files are under `evidence/` and `code/`. Owner ruling documents are not published.

# Project Atlas X1: C-P1 completed points, CPU-only verification and analysis

**Basis:** owner power ruling 1 (`X1/OWNER-X1-POWER-RULING-1.md`). Everything here was done on the research host's CPU, in the GPU-less sandbox, from data already collected. No GPU work was issued.
**Session:** `atlas-x1-cp1-20261206a`, build x1-v2 (`atlas_c` 1.0.1, sha256 `72f8dbc0…`). The per-run `SHA256SUMS` re-verified after the copy-off.
**Energy:** not used anywhere in this document. All X1 energy figures stay PROVISIONAL (`ENERGY-PROVISIONAL.txt`).

## 1. Status of the eight C-P1 points

| Point (n, d, c) | c role | Status |
|---|---|---|
| 1024, 2, 8 | minimum admitted | **Completed and verified** |
| 1024, 2, 20 | c = 20 | **Completed and verified** |
| 1024, 8, 11 | minimum admitted | **Completed and verified** |
| 1024, 8, 20 | c = 20 | **Completed and verified** |
| 4096, 2, 8 | minimum admitted | **Completed and verified** (amortized timing: NON-CONVERGED-AUTOCORRELATION, §3) |
| 4096, 2, 20 | c = 20 | **VOID: interrupted block.** Terminated with SIGTERM at 05:21:16Z, exit 143, under the power instruction. Preserved unchanged. It has no timing record and is **not** a C-P1 point. It needs a full rerun. |
| 4096, 8, 13 | minimum admitted | Not run (suspended) |
| 4096, 8, 20 | c = 20 | Not run (suspended) |

The 8 PHASE runs (instrumented build, C1 reconstruction-plus-conversion share) have not been run either. They are suspended.

## 2. Exactness: independent verifier (`verifier/verify_c.py`)

| Point | Arm | Method | Entries compared | Max bit length | FRE | MIE | DRE | Verdict |
|---|---|---|---|---|---|---|---|---|
| 1024, 2, 8 | C1 / C2 | exhaustive-exact | 2,097,152 each | 22 | PASS | PASS / N/A | PASS / N/A | PASS / PASS |
| 1024, 2, 20 | C1 / C2 | exhaustive-exact | 2,097,152 each | 22 | PASS | PASS / N/A | PASS / N/A | PASS / PASS |
| 1024, 8, 11 | C1 / C2 | exhaustive-exact | 8,388,608 each | 63 | PASS | PASS / N/A | PASS / N/A | PASS / PASS |
| 1024, 8, 20 | C1 / C2 | exhaustive-exact | 8,388,608 each | 63 | PASS | PASS / N/A | PASS / N/A | PASS / PASS |
| 4096, 2, 8 | C1 / C2 | freivalds+rows (SPEC default) | 2 vectors + R16 rows | 22 | PASS | PASS / N/A | PASS / N/A | PASS / PASS |
| 4096, 2, 8 | C1 / C2 | **exhaustive-exact** (extra) | 33,554,432 each | 23 | PASS | PASS / N/A | PASS / N/A | PASS / PASS |

- Every check has 0 mismatches. Every configuration check passed (ADMITTED-F).
- At n = 4096, the full exhaustive check was run as well as the SPEC default, since it costs about 30 s of CPU.
- Further consistency checks:
  - At every point, the C1 and C2 final outputs are byte-identical.
  - Each final output matches the hash the program recorded online.
  - The C2 output re-hashed after each timing block is unchanged.
- The **interrupted block** (4096, 2, 20) also wrote its exactness outputs before it was stopped. They pass freivalds+rows in both arms. This is recorded for completeness only; the block remains void as an experimental point.
- **E-C1 is formally TRUE.** It was computed by the frozen evaluator v2 (sha256 `621d946a…`). The source of `evaluate_c`, lines 632–669, ran verbatim through `scripts/eval_ec1_only.py`. Output: `results/atlas-x1-cp2-20261206b/eval-cp2/E-C1-frozen.json`. Its inputs are the C-P2 verifier verdicts: all TL PASS, and W flagged.

## 3. Timing: the frozen statistical decisions recomputed

`scripts/recompute_cp1_timing.py` (output `analysis/timing-recompute.json`) computes each decision three ways:
- **(a) Frozen:** the frozen evaluator's own `eval_timing()`, called unmodified on the recorded block statistics.
- **(b) Independent:** a separate implementation written for this check, using exact binomial median CIs and a Bonferroni correction over 7 looks × 4 schedules.
- **(c) Online:** the decision the program recorded during the run.

Ratio = time(C2) / time(C1), where time is the whole-chain unit time. Below 1 means persistent residues are faster.

| Point | Accounting | Frozen status | Median | 95 % family CI | Stop | Schedules | (a) = (b) = (c)? |
|---|---|---|---|---|---|---|---|
| 1024, 2, 8 | amortized | CONVERGED | 0.5290 | [0.5283, 0.5295] | look 16 | 2 | yes |
| 1024, 2, 8 | cold-operand | CONVERGED | 0.5473 | [0.5466, 0.5478] | look 16 | 1 | yes |
| 1024, 2, 20 | amortized | CONVERGED | 0.5126 | [0.5122, 0.5134] | look 16 | 2 | yes |
| 1024, 2, 20 | cold-operand | CONVERGED | 0.5239 | [0.5235, 0.5241] | look 16 | 4 | yes |
| 1024, 8, 11 | amortized | CONVERGED | 0.2483 | [0.2480, 0.2487] | look 16 | 2 | yes |
| 1024, 8, 11 | cold-operand | CONVERGED | 0.2686 | [0.2685, 0.2690] | look 16 | 3 | yes |
| 1024, 8, 20 | amortized | CONVERGED | 0.2205 | [0.2200, 0.2207] | look 16 | 1 | yes |
| 1024, 8, 20 | cold-operand | CONVERGED | 0.2359 | [0.2357, 0.2360] | look 16 | 2 | yes |
| 4096, 2, 8 | amortized | **NON-CONVERGED-AUTOCORRELATION** | 0.6361 | [0.6359, 0.6363] | look 16 | 4 (R_max) | yes |
| 4096, 2, 8 | cold-operand | CONVERGED | 0.6461 | [0.6455, 0.6465] | look 16 | 2 | yes |

- **All 10 decisions agree across the three computations:** status, interval endpoints, median and stopping look. The independent Bonferroni ranks equal the frozen ranks: {16: 2, 24: 5, 32: 7, 48: 13, 64: 20, 96: 33, 128: 46}.
- **The (4096, 2, 8) amortized decision stands as frozen.**
  - |r₁| > 0.2 in all four schedules: +0.42, −0.25, −0.56 and −0.36.
  - So the frozen status is NON-CONVERGED-AUTOCORRELATION. The frozen evaluator raises this as a flag, not a refusal, and its interval comes from the first 16 blocks of the last schedule.
  - For context only, not as a decision: all 64 recorded block statistics lie in [0.6348, 0.6368], and the schedule medians are 0.6359–0.6361. The non-convergence comes from the r₁ rule on an extremely low-variance series, not from scatter in the ratio.
  - The online record's `ratio_median = 0` for this cell is the known cosmetic defect. The frozen recomputation supplies the value, 0.6361.
- **Every completed point has its upper bound U below 1 in both accountings.** The highest U is 0.6465.

**Descriptive timing (medians of the unit times; not a decision):**

| Point | C1, ms per chain | C2, ms per chain | Saving, ms per chain | Saving per step, ms |
|---|---|---|---|---|
| 1024, 2, 8 | 1.81 | 0.96 | 0.85 | 0.43 |
| 1024, 2, 20 | 7.15 | 3.67 | 3.48 | 1.74 |
| 1024, 8, 11 | 12.70 | 3.15 | 9.54 | 1.19 |
| 1024, 8, 20 | 30.74 | 6.76 | 23.99 | 3.00 |
| 4096, 2, 8 | 36.77 | 23.36 | 13.41 | 6.70 |

All times are amortized; cold-operand times are within 0.1 ms of the same saving.

- **Chain length helps C2.** At n = 1024, going from d = 2 to d = 8 lowers the ratio from about 0.52 to about 0.22–0.25.
- **Larger c helps C2 slightly.** The ratio is lower at c = 20 than at minimum c.
- **n = 4096, d = 2 shows the smallest advantage, 0.636–0.646.** This is consistent with GEMM time growing as n³ while the per-step decode and reconversion grows as n²·c.
- This descriptive reading is not a pre-registered decision.

**Timing and the power question.**
- Timing comes from the host monotonic clock with device synchronisation, and the ratio is paired ABBA. Neither depends on the power sensor's accuracy.
- If the firmware enforced the cap by changing clocks, both arms ran under the same regime, interleaved within each cycle.
- The ratios are therefore valid as measured at the configured cap. Energy is the only quantity that depends on the sensor.

## 4. E-C2: what can and cannot be said

- **A formal E-C2 decision is not reachable now.**
  - The frozen evaluator refuses with missing input until all four (n, d) pairs are present with both c roles.
  - Each point also needs its C1 reconstruction-plus-conversion share from a PHASE run.
  - Three points and all 8 PHASE runs are outstanding.
- **Provisional reading of the frozen logic, not a decision.** In the frozen code:
  - BLOCKED-EXACTNESS takes precedence when any point fails exactness.
  - Otherwise, branch (a), "the full P §6.3 grid for C2 vs C1", is selected if **any** point has U < 1.
  - Five completed points already have U < 1.
  - So once the inputs are complete, the outstanding points could change the outcome only through an exactness FAIL or a refusal for malformed input. Their timing and shares cannot change it.
- Because of the authorization structure, branch (a) would still need a new owner authorization: no full grid has been authorized.

## 5. Files

- `X1/results/atlas-x1-cp1-20261206a/verify/`: verifier JSON and log per (point, arm), `run_verify.sh`, `SHA256SUMS`.
- `X1/results/atlas-x1-cp1-20261206a/analysis/timing-recompute.json`: frozen, independent and online decisions.
- `X1/scripts/recompute_cp1_timing.py` and `X1/scripts/eval_ec1_only.py`.
