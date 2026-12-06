# Errata to frozen documents

The documents in `protocol/` are copies of documents frozen, with SHA-256 hashes, before the work they govern. Their content is not corrected; four are sanitized derivatives, changed only to remove private details (`manifests/protocol-verbatim.txt`). Errors found later are recorded here.

| # | Document and location | As frozen | Correct statement | Effect |
|---|---|---|---|---|
| E1 | `protocol/PROTOCOL-AMENDMENT-6.md` §3, positive control | "inside the review's proven correctly rounded region (spread ≤ σ − 52 = 21)" | σ(20, 256) = 72 (`evidence/trackB/review-outputs/out_check_bitspan.txt`, line 1), so σ − 52 = **20**. The review's own text gives "≤ 20 at N = 20" (`protocol/TRACKB-INDEPENDENT-REVIEW.md` §6). | None. The control uses spread ≤ 20, which is inside the region either way. |
| E2 | `protocol/TRACKB-INDEPENDENT-REVIEW.md` §7 table, row N = 12, D = 52 | ρ = 2⁵³/(1 + 2⁻⁵³) | The frozen witness file computes this ρ exactly from the stated output +0 (`evidence/trackB/witness/WITNESS-FREEZE.json`, by `code/trackB/witness-tools/contracts.py`), giving 2⁵³. `TRACK-B.md` uses that value. | None on any verdict: all three contracts are violated under either value. |
| E3 | `protocol/X1-SPEC.md` §5 | "Bonferroni ranks of Amendment 1 §4.1" | The frozen evaluator v2 and the online program both used the Amendment 2 §4.2 ranks {16: 2, 24: 5, 32: 7, 48: 13, 64: 20, 96: 33, 128: 46}, which supersede Amendment 1's. | None. All decisions were computed with the Amendment 2 ranks, and the recomputation in `code/x1/scripts/recompute_cp1_timing.py` uses them too. |
| E4 | `evidence/c-p1/runs/G-n4096-d2-c8/run/q1style.jsonl`, amortized timing record | `ratio_median = "0"`, `ci = "0..0"` | A cosmetic defect in the program's online record for NON-CONVERGED-AUTOCORRELATION cells. The frozen recomputation gives a median of 0.6361 and CI [0.6359, 0.6363]. | None. The status agrees, and the cell is excluded from performance conclusions. |
