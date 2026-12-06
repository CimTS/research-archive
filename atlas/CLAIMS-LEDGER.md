# Evidence-to-claim ledger

Each substantive public conclusion is listed with the artifact that supports it, the way it can be checked, and its evidence class.

**Paths** are relative to `atlas/`.

**How to check:**
- **R** = reproduced by `code/reproduce_cpu.sh`.
- **V** = verifiable by reading the cited artifact.
- **X** = the underlying original device outputs are public: `evidence/raw-subset/`, re-verified by `code/verify_raw_subset.sh`.
- **P** = rests on a private record not in this archive (stated as such).

**Classes:**
- **EST** = established principle or prior work;
- **ORIG** = original contribution;
- **PHYS** = independently verified physical result (exactness);
- **MEAS** = physical measurement decided by frozen code written by the builder, recomputed by a second implementation by the builder (not independent);
- **ANA** = analytical, not confirmed on hardware;
- **NX** = not executed;
- **NEG** = negative or inconclusive.

## Platform

| # | Claim | Supporting artifact | Check | Class |
|---|---|---|---|---|
| L1 | INT8→INT32, FP64 and FP32 BLAS paths qualified on gfx1201: 12/12 path × setting pairs, no flags | `evidence/q1/eval/decisions.json`; `evidence/q1/eval/q1/*.jsonl`; `code/evaluator/atlas_pilot_evaluator_v2.py` | V | MEAS |
| L2 | For the qualification test shapes with hipBLASLt selected, INT8 calls ran WMMA `v_wmma_i32_16x16x16_iu8` kernels (runtime-recorded submission and static code content). Not recorded for the Track C GEMMs. | `evidence/q1/dispatch/summary.json`, `static-table.json`; `protocol/PROTOCOL-AMENDMENT-5.md` | V | MEAS |
| L3 | INT32 accumulation wraps on every path and setting, so only the no-wrap K limits are used | `evidence/q1/eval/decisions.json` (OBSERVED-WRAP); `MATH.md` §2 | V | MEAS |
| L4 | Earlier qualification rounds (q1-v2, q1-v3) were numerically consistent with q1-v4 | `evidence/q1-history/`; `protocol/PROTOCOL-AMENDMENT-4.md`, `-5.md` | V | MEAS |

## Mathematics

| # | Claim | Supporting artifact | Check | Class |
|---|---|---|---|---|
| M1 | Residue arithmetic with INT8 moduli and CRT reconstruction | arXiv:2504.08009; GEMMul8 | — | EST |
| M2 | No-wrap K limits 131,071 / 132,104 / 133,144 | `MATH.md` §2; `evidence/a2a/atlas_bounds_check.out` | V (re-run by hand) | ORIG (derivation) |
| M3 | TL certificates: c = 8 → k = 8, d = 16; c = 20 → k = 17, d = 34 | `evidence/verifier-precomputed/tl_certificate_*.json`; `protocol/X1-SPEC-RULINGS-1.md` | R | ORIG |
| M4 | G admission: c_min = 8 / 11 / 8 / 13 | `evidence/verifier-precomputed/g_plan.json` | R | ORIG |
| M5 | W control: Y₄ = −2⁷⁵ lies outside I; its representative is −2,846,940,137,119,785,728 | `evidence/verifier-precomputed/w_expected_n1024_c8_d4.json` | R | ORIG |
| M6 | Final-result equivalence ≠ equivalence of materialized intermediates | `MATH.md` §3.3; `evidence/c-p2/verify/TL-c20-C1.json` (5,775,804 entries outside I, DRE PASS) | V | ORIG |
| M7 | Corrections to the preliminary analysis and to external papers | `MATH.md` §6; `protocol/A2A-report.md`, `protocol/A2A-ADDENDUM-1.md`; `evidence/a2a/*.out` | V; the paper statements are P (paper texts not included) | ORIG |

## Track C (persistent residues)

| # | Claim | Supporting artifact | Check | Class |
|---|---|---|---|---|
| C1 | TL c = 8 and c = 20, both arms: FRE/MIE/DRE PASS; 34,603,008 intermediate entries (C1) plus 1,048,576 final entries per arm compared at c = 20, 0 mismatches; peak 191 bits | `evidence/c-p2/verify/TL-*.json` and `.log` | X for the final outputs; V for the intermediates (raw intermediates P) | PHYS |
| C2 | W negative control: both arms silently return the representative; the verifier flags every entry; the value equals the expected representative | `evidence/c-p2/verify/W-c8-*.json` | X (complete) | PHYS |
| C3 | E-C1 = TRUE (frozen evaluator source executed verbatim) | `evidence/c-p2/eval/E-C1-frozen.json`; `code/x1/scripts/eval_ec1_only.py` | R | PHYS |
| C4 | The first C-P2 attempt was refused at the identity check before any device access, a builder defect fixed in 1.0.1 | `evidence/c-p2-refused-attempt/`; `evidence/c-p2/freeze.json` (note) | V | — (process) |
| C5 | Five C-P1 points exact in both arms; C1 and C2 finals byte-identical | `evidence/c-p1/verify/*.json`; `run/q1style.jsonl` (`final_sha256`) | X for the (1024, 8, 20) final outputs; V otherwise (raw outputs P) | PHYS |
| C6 | n = 4096, d = 2, c = 8: final outputs exhaustively exact (16,777,216 entries per arm); C1 intermediates on 16 seeded rows (65,536 entries) | `evidence/c-p1/verify/G-n4096-d2-c8-*-exhaustive.json` | V | PHYS |
| C7 | Timing ratios and CIs for 10 cells; frozen = independent = online | `evidence/c-p1/analysis/timing-recompute.json`; `evidence/c-p1/runs/*/run/q1style.jsonl` | R | MEAS (pilot) |
| C8 | Maximum observed speedup ≈ 4.5× (4.54×, CI 4.53–4.55) at n = 1024, d = 8, c = 20, amortized, against the implemented C1 baseline | as C7 | R | MEAS (pilot) |
| C9 | Speedup grows with chain length (≈ 1.8–2.0× at d = 2; 3.7–4.5× at d = 8, n = 1024) | as C7 | R | MEAS (pilot) |
| C10 | The (4096, 2, 8) amortized cell is NON-CONVERGED-AUTOCORRELATION and is excluded | as C7 | R | — |
| C11 | The C1 baseline is untuned (one thread per entry, Garner decoding, 192-bit materialization) and does a superset of C2's per-step work, so C2 is faster by construction | `code/x1/src/atlas_c.cpp` (`k_c1_step`), `code/x1/src/xcore.hpp` | V | — (scope) |
| C12 | G-n4096-d2-c20 is VOID: SIGTERM, exit 143, no timing record | `evidence/c-p1/runs/G-n4096-d2-c20/{exit_status,run/q1style.jsonl}`; `evidence/c-p1/driver.log` | V | — |
| C13 | E-C2 is not reachable (missing points and PHASE runs) | `code/evaluator/atlas_pilot_evaluator_v2.py` (`evaluate_c`) | V | NX |

## Track A and Track B

| # | Claim | Supporting artifact | Check | Class |
|---|---|---|---|---|
| A1 | Track A implemented and verifier ready, not executed | `code/x1/src/atlas_a.cpp`; `code/verifier/verify_a.py`; absence of Track A runs in `evidence/` | V | NX |
| B1 | On D_S (spread ≤ 52), no GEMMul8 configuration meets FAITH, CW2 or CWG; W1(D) witnesses | `TRACK-B.md`; `protocol/TRACKB-ACCURACY-PROTOCOL.md`; `protocol/TRACKB-INDEPENDENT-REVIEW.md`; `evidence/trackB/review-outputs/` | R (model predictions) | ANA, NEG |
| B2 | N = 12, K = 256, D = 52: output +0 for C ≈ 2⁻⁵¹ (model prediction) | `evidence/trackB/witness/WITNESS-FREEZE.json` | R | ANA |
| B3 | H-B: a correctly rounded region on restricted domains | `protocol/TRACKB-INDEPENDENT-REVIEW.md` §6; `out_check_bitspan.txt` | V | ANA |
| B4 | The 26 witness calls were frozen but not executed | `evidence/trackB/witness/WITNESS-FREEZE.json`; no witness run in `evidence/` | V | NX |

## Power, energy and resources

| # | Claim | Supporting artifact | Check | Class |
|---|---|---|---|---|
| P1 | Isolated samples up to 384 W (completed runs) and 454 W (void run) under a 210 W cap, one 316 W sample at n = 1024; 30–60 s means ≤ 213.7 W; load means 209.4–209.9 W | `evidence/power/power-analysis.json`; `evidence/c-p1/runs/*/sysfs-samples.csv` | R | NEG (inconclusive) |
| P2 | The reading is the firmware's socket-power field; it is not board power | `evidence/power/PUBLIC-SOURCES-RDNA4-PPT.md` (kernel source citations) | V (external sources) | EST |
| P3 | The value refreshes within about 4 ms (idle); averaging over 1 s or more is contradicted | `evidence/power/passive-observation/burst.csv`; `evidence/power/window-bound.json` | R (window bound); V (burst) | ORIG |
| P4 | Real-vs-artefact undetermined; investigation closed INCONCLUSIVE; energy PROVISIONAL | `evidence/power/POWER-ASSESSMENT.md`, `DIAGNOSTIC-METHOD-PROPOSAL.md`; `evidence/*/ENERGY-PROVISIONAL.txt`; closure decision P | V / P | NEG |
| P5 | The 210 W cap was set as a thermal-protection measure | the project owner's statement (P) | P | — |
| R1 | GPU program wall time 6,616 s (6,614 s of runs plus a 2 s refused attempt); allocation windows | `RESOURCES.md`; `evidence/**/start.txt`, `end.txt`; allocation logs (P) | V / P | — |

## Process and attribution

| # | Claim | Supporting artifact | Check | Class |
|---|---|---|---|---|
| G1 | Decisions and code were frozen before execution | `evidence/c-p1/freeze.json`, `evidence/c-p2/freeze.json` (hashes of the SPEC, evaluator, verifier and binaries) | V | — |
| G2 | The verifier was written from the SPEC alone, by a separate AI agent instance | `protocol/VERIFIER.md` §1; `AI-ASSISTANCE.md` (project attestation) | P (attestation) | — |
| G3 | AI roles as listed | `AI-ASSISTANCE.md` (project attestation) | P | — |
