# Project Atlas — Protocol Amendment 6: Track B review corrections and counterexample validation

**Status:** written before any GEMMul8 accuracy call on the device. It amends `Q1D/trackB/TRACKB-ACCURACY-PROTOCOL.md` (sha256 `87968602…ef16`), which is not modified.
**Basis:**
- the independent review `X1/trackB-review/TRACKB-INDEPENDENT-REVIEW.md` (sha256 `7aadd1e4…bc30`), accepted provisionally by the owner;
- the owner instruction `OWNER-TRACKB-WITNESS-AUTHORIZATION.md` (sha256 `d885d57f…78a4`).

Section numbers in brackets refer to the protocol; "R-n" refers to row n of the review's §2 verdict table.

## 1. Corrections incorporated

| # | Correction | Source | Effect on verdicts |
|---|---|---|---|
| C1 | **Accurate mode, documented limits.** GEMMul8 documents INT8 accurate mode (fastmode = false) only for an inner dimension ≤ 2¹⁷ (`include/gemm.hpp:98-99` at the pinned revision; the same note is in the built header). The cells K = 131073 and K = 262144 in accurate mode, 2 shapes × 9 N = 18 cells, are labelled **UNDOCUMENTED**. Their analytic predictions stand, since the review found no overflow and exact K-blocking, but they are **not comparison-eligible** until the device confirms them. They are not part of this validation. | R-9(a), review §4.1 | None |
| C2 | **Memory saving pinned off.** Memory saving changes the algorithm (blocked workspace) and voids Lemma A. Every Track B call must set `gemmul8::set_memory_saving(handle, false)` and assert `get_memory_saving(handle) == false` before and after the call. The pinned library build has no environment-variable reads in `src/`: no `getenv` (checked). Hook mode is not built or used, so `GEMMUL8_MEMORY_SAVING` cannot apply. If it is ever used, it must be unset. | R-9(b), review §4.2 | None |
| C3 | **Proposition N (native FP64) assumptions [§1.3].** Proposition N holds under three added assumptions: (a) FP64 **gradual underflow** (no flush-to-zero, no denormals-are-zero), since subnormal partial sums do occur in D_S; (b) **β = 0 does not read C**; (c) the vendor DGEMM uses **no emulated or fast-matrix algorithm** internally. Any later native-FP64 comparison must carry dispatch evidence (B1) for (a)–(c), and the device's FP64 denormal mode must be recorded once. If flushing is in effect, the provable native bound becomes ρ ≤ T_G + K·2⁻⁹. | R-15, review §3 | Native CWG claim becomes conditional on (a)–(c) |
| C4 | **Native FAITH/CW2 counterexample [§1.3].** The cited [1, 2⁻⁶⁰, −1] has spread 60, outside D_S. It is replaced with in-domain examples, run in recursive order with binary64: [1, 2⁻⁵²(1+2⁻⁵²), −1]·ones returns 2⁻⁵² (FAITH violated). [1, 1.5·2⁻⁵², …] as K terms in an fma chain gives ρ = K − 1 (CW2 violated; still ≤ T_G). | R-16 | None (conclusion unchanged and now in-domain) |
| C5 | **FAITH fails earlier than stated.** W1 violates FAITH directly one spread value before CW2: D_fail(FAITH) = D_fail(CW2) − 1 for N ≥ 15. FAITH no longer "fails wherever CW2 fails"; it is proven directly. | R-11 | Stronger negative |
| C6 | **σ floor slack.** The 2⁻¹⁶ float-slack argument for the σ lower bound is replaced: fast-mode rounding can lose up to 2⁻¹⁴ at extreme magnitudes. σ is unchanged, because every floor margin is ≥ 0.0805 in all 81 cells. | R-3 | None |
| C7 | **Theorem 1 rounding [§3.5].** "Round to nearest" means **ties to even**. The theorem is proven for truncation, floor and RN-even, and **not** for ties-away or upward rounding. | R-12 | None |
| C8 | **Unstated implementation assumptions, now stated.** (a) Lemma A assumes exact residue and CRT kernels. (b) The modulus-256 residue GEMM relies on INT32 wrap-around and is never K-blocked. (c) The CRT path for very large outputs (n = 16384) is separate from the grouped path used for every other shape. (d) The result is normal. The validation below exercises (a) and (b) at K = 256. (c) is not exercised. | review §4.4 | None |
| C9 | **Finding C, stronger.** Inside D_S, W1(52) loses every digit for N ≤ 14. At N = 12, K = 256 the output is +0 for C ≈ 2⁻⁵¹. | R-13 | Stronger negative |

## 2. The broad-domain negative finding

The finding is **PROVEN analytically** on D_S and confirmed by an independent bit-exact model of the pinned source in both modes. On D_S, no GEMMul8 configuration (N = 12–20, fast or accurate, every protocol shape) meets FAITH, CW2 or CWG. W1(D) violates all three directly inside D_S. This is a counterexample to a **universal** guarantee. It is not evidence of general inaccuracy.

The device validation (§3) tests whether the device implements the analysed algorithm on the W1 path. Under the owner's instruction, a demonstrated counterexample suffices to reject the universal guarantee. **No calibration (29 + 29 seeds or otherwise) and no larger Track B grid is run.**

## 3. Counterexample validation (the authorized 26 calls)

- **Calls:** W1(D) at 256³ for N = 20, D ∈ {21, 22, 23, 29, 30}; N = 16, D ∈ {6, 7, 8, 14, 15}; N = 12, D ∈ {0, 52}. Each runs in fast and accurate mode (24 calls). Two positive-control calls (one input, N = 20, both modes) use full 52-bit-fraction entries with row and column exponent spread ≤ 20. That is inside the review's proven correctly rounded region (spread ≤ σ − 52 = 21), so the prediction is RN(C) in every entry.
- **Inputs, predictions and contracts:** these are frozen in `WITNESS-FREEZE.json` before execution:
  - every input's sha256 (the harness inputs are checked against an independent regeneration);
  - predicted output bits for every entry class;
  - predicted stored shifts;
  - exact expected ρ and contract verdicts;
  - expected violations.
- **Reference:** the reviewer's model and outputs are preserved byte-for-byte in `reference-model/`, which verifies against the review's own SHA256SUMS. Re-running `predict_hw.py` from the preserved copy reproduces the recorded predictions byte-for-byte.
- **Decision rule:** the review's §7 rule.
  - **MATCH:** every bit and shift is equal.
  - **SHIFT-OFF-BY-ONE-CONSISTENT:** a shift differs by ±1, but the outputs follow the closed form with the observed shift.
  - **DISCREPANCY:** any other difference.
- **Classification of every deviation:** each is classified as a mathematical contract violation, an implementation defect, or unexpected hardware behaviour, by the definitions frozen in `WITNESS-FREEZE.json`. Contract verdicts are recomputed exactly from the **observed** outputs, independently of the predictions.
- **Closure rule:** if every call is MATCH, the device confirms the analysis. The original broad-domain Track B accuracy hypothesis is then **closed as a documented negative result**. Otherwise the deviation is reported and investigated before any disposition.

## 4. H-B, a separate hypothesis (not a relaxation)

H-B: on D_B(N, K), the inputs that satisfy D1–D3 with every row and column bit span ≤ σ(N, K) (D4 not required), both modes return exactly RN(C). It is proven in the review, §6, and checked on 224 model entries. H-B is preserved under its own label for correctly rounded computation over restricted input domains: FP32-origin, BF16-origin and integer data. It is **assessed, not tested**, in X1. The positive control in §3 exercises the proven correctly rounded region; it is not an H-B experiment.

## 5. Seed count

This amendment changes nothing about the seed count. The review notes that 29 suffices for the protocol's 0.90-quantile, 95% criterion (1 − 0.9²⁹ = 0.953). By the owner's instruction, no calibration is run.
