# Track B — Accuracy contracts of FP64 emulation with GEMMul8: analytical findings and counterexamples

**Evidence class:** ANALYTICAL, NOT CONFIRMED ON HARDWARE.
**Subject:** GEMMul8, the Ozaki Scheme II implementation by RIKEN R-CCS (<https://github.com/RIKEN-RCCS/GEMMul8>, MIT licence), pinned at revision `d8d390125964c7f1c60d5f1e0e5d9656e5614852` (`d8d39012`).
**Scope:** the default FP64 GEMM path, INT8 backend, α = 1, β = 0, cold operands (no operand reuse), memory saving off, 12–20 moduli, fast and accurate mode.

## Status in brief

| Statement | Status |
|---|---|
| On the broad domain D_S (exponent spread ≤ 52), no GEMMul8 configuration meets FAITH, CW2 or CWG | **PROVEN analytically**; confirmed by an independent bit-exact CPU model of the pinned source, in both modes |
| Review of the analysis | By a **separate AI agent instance**, accepted provisionally by the project owner. **This is not external academic peer review.** |
| Device confirmation | **NOT CONFIRMED ON HARDWARE.** The 26 frozen witness calls were authorized but **never executed**, because the experimental campaign was suspended. |
| Calibration campaign or larger Track B grid | **Not run**, by the project owner's decision |
| Accurate mode at K > 2¹⁷ | Outside GEMMul8's documented limits; excluded from comparisons (C1) |
| H-B (correctly rounded results on restricted domains) | Separate hypothesis, **assessed, not tested** |

Sources in this package:
- Feasibility proposal and report: `protocol/TRACKB-FEASIBILITY-PROPOSAL.md`, `protocol/TRACKB-FEASIBILITY-REPORT.md`. These cover cost, the exact reference, and the observation that a pooled fast-mode tolerance would be vacuous.
- Accuracy protocol, containing the analytic negative finding: `protocol/TRACKB-ACCURACY-PROTOCOL.md` (proposed, never frozen; cited below as "protocol §n").
- Independent review: `protocol/TRACKB-INDEPENDENT-REVIEW.md` ("review §n", "R-n" = row n of its §2 table).
- Corrections and the witness authorization: `protocol/PROTOCOL-AMENDMENT-6.md` ("A6").
- Frozen predictions: `evidence/trackB/witness/WITNESS-FREEZE.json` ("freeze").
- Code: `code/trackB/review-model/` (reviewer's model), `code/trackB/witness-tools/`, `code/trackB/protocol-scripts/`.

GEMMul8 file references below are paths at the pinned revision, relative to `src/oz2/` unless they start with `src/`, `include/` or `README.md`.

---

## 1. Question and contracts

**Question.** Over a broad, a-priori FP64 input domain, does GEMMul8 give a componentwise accuracy guarantee at least as strong as the one native FP64 provably gives?

**Error measure** (protocol §1.1):
- u = 2⁻⁵³.
- C = AB exactly; S = |A||B| exactly (Sᵢⱼ = Σₗ |aᵢₗ bₗⱼ|); Ĉ is the returned binary64 result.
- **ρᵢⱼ = |Cᵢⱼ − Ĉᵢⱼ| / (u·Sᵢⱼ)**, computed exactly. It is componentwise, not normwise: a normwise measure averages away total loss in small entries, and that is exactly how the failures below occur.

**Contracts** (protocol §1.2). Every threshold is fixed analytically; none is calibrated.

| Contract | Requirement on every entry with Sᵢⱼ > 0 |
|---|---|
| **FAITH** (faithful) | Ĉᵢⱼ ∈ {RD(Cᵢⱼ), RU(Cᵢⱼ)}; if Cᵢⱼ is representable, Ĉᵢⱼ = Cᵢⱼ |
| **CW2** (componentwise, unit level) | ρᵢⱼ ≤ 2 |
| **CWG** (componentwise γ_K, the native-FP64-equivalent bound) | ρᵢⱼ ≤ K/(1 − Ku) = γ_K/u, with K the inner dimension |

If Sᵢⱼ = 0, every contract requires Ĉᵢⱼ = ±0. A nonfinite output violates every contract.

**Supported domain D_S** (protocol §2.1):
- **D1:** α = 1, β = 0.
- **D2:** one of 9 shapes: n×n×n for n ∈ {256, 512, 1024, 4096, 8192, 16384}, or 32×32×k for k ∈ {131072, 131073, 262144}.
- **D3:** every entry is +0 or normal, with 2⁻⁴⁸⁰ ≤ |x| < 2⁴⁸⁰.
- **D4:** in every row of A and every column of B, the binary exponents of the nonzero entries span at most **52** (the binary64 significand width).

D4 is a property of binary64 alone, not chosen with GEMMul8 in mind. Pre-registered strata D_S(d) restrict the spread to d ∈ {0, 4, 8, 24, 52}.

**Native FP64 needs stated assumptions (A6 C3, R-15).** Proposition N (protocol §1.3) shows that any classical evaluation with round-to-nearest gives |Ĉ − C| ≤ γ_K·S on D_S, i.e. native FP64 meets CWG. The review found that this needs three assumptions the protocol had not stated:
- (a) FP64 **gradual underflow**, with no flush-to-zero and no denormals-are-zero. Subnormal partial sums do occur in D_S: the review exhibits an fma whose exact result is 2⁻¹⁰⁶⁴ (`out_check_native.txt`).
- (b) β = 0 does not read C.
- (c) The vendor DGEMM uses no emulated or fast-matrix algorithm internally.

If flushing is in effect, the provable native bound weakens to ρ ≤ T_G + K·2⁻⁹, with T_G = K/(1 − Ku). Any native comparison must therefore carry dispatch evidence for (a)–(c) and a record of the device's FP64 denormal mode. **No native FP64 accuracy measurement was made in Track B.**

Native FP64 does not provably meet FAITH or CW2. A6 C4 replaces the protocol's out-of-domain example with in-domain ones, evaluated in recursive order on CPU binary64:
- [1, 2⁻⁵²(1 + 2⁻⁵²), −1]·ones returns 2⁻⁵², which violates FAITH.
- K terms [1, 1.5·2⁻⁵², …] in an fma chain give ρ = K − 1, which violates CW2 but stays within T_G.

## 2. What GEMMul8 computes (Lemma A)

The derivation is from the pinned source (protocol §3.1); the review re-derived it line by line (review §1).
- **Scaling.** Row i of A gets an integer shift sᵢ, column j of B a shift tⱼ. The operands are quantised **toward zero**: A′ = trunc(2^sᵢ·a), B′ = trunc(2^tⱼ·b) (`scaling/general/roundup.hpp:6-34, 66-94, 126-195`).
- **Fast-mode shift:** from an upward-rounded sum of squares (`scaling/fast/find_max.hpp:34-52`, `scaling/fast/calc_sft.hpp:10-22`).
- **Accurate-mode shift:** from an INT8 product of upward-rounded bounds (`scaling/accu/calc_sft.hpp:20-62, 299-317`).
- **Residue products and reconstruction.** INT8 × INT8 → INT32 residue products. The CRT reconstructs the integer exactly as a multiword integer, which is then rounded **once** to binary64, RN-even with a sticky bit (`undo_scaling/final_reduction.hpp:97-126`, `undo_scaling/crt_tree.hpp:199-238`).
- **Rescale.** The result is rescaled exactly by an exponent change (`undo_scaling/rescale.hpp:9-22`).

**Lemma A** (both modes; confirmed in review R-1, R-2):

  Ĉᵢⱼ = RN( 2^−(sᵢ+tⱼ) · Σₗ trunc(2^sᵢ aᵢₗ) · trunc(2^tⱼ bₗⱼ) ).

It assumes four things (A6 C8):
- exact residue and CRT kernels;
- the modulus-256 plane wrapping modulo 2³²;
- memory saving off;
- a normal result.

Both modes satisfy sᵢ ≥ σ(N, K) − e_max(i) with σ(N, K) = ⌊log2P_N − ½log₂K − 1 − 2⁻¹⁶⌋. The review confirmed σ in all 81 (N, K) cells. It also replaced the 2⁻¹⁶ slack argument with floor margins ≥ 0.0805 (A6 C6). For example, σ(20, 256) = 72. When every spread is ≤ σ − 52, truncation is exact and **Ĉ = RN(C)** (protocol §3.2, Proposition E). This is the exact regime: N = 20 at K = 256 allows spread ≤ 20, and N ≤ 14 has no exact regime at any K.

## 3. The broad-domain negative finding

**Finding (A6 §2; protocol §3.6, Finding A; R-9).** On D_S, **no GEMMul8 configuration meets FAITH, CW2 or CWG**: N = 12–20, fast or accurate mode, at every protocol shape. An explicit witness inside D_S violates each contract **directly**; no failure is inferred from another.

### 3.1 The witness family W1(D)

The frozen harness definition (freeze field `input`; `code/x1/src/atlas_bw.cpp`, `make_inputs`), at m = n = k = 256:
- a\* = (2⁵³ − 1)·2^(−D−52), i.e. the largest binary64 value with exponent −D.
- **A:** every entry is 1, except the last column: A[i][255] = a\* for every row i.
- **B:** column 0 is e_last, i.e. B[255][0] = 1 and every other entry of column 0 is +0. Every other column of B is all ones.
- Exact result: C(i, 0) = S(i, 0) = a\*, and C(i, j ≥ 1) = S(i, j ≥ 1) = 255 + a\*.

Each row of A has exponent spread exactly D, and each column of B has spread 0. Every entry is 1, a\* or +0, so W1(D) ∈ D_S(D) (R-6). The general form, with K − 1 in place of 255, works at every protocol shape.

**Closed form** (protocol §3.4; R-6). Both modes give s ≤ s_W = ⌊log2P_N − ½log₂(K − 1)⌋, and column 0 of B is represented exactly. The entry (i, 0) is therefore a\* with its L = 52 + D − s low significand bits (all ones) truncated:

  ρ_W = (2^L − 1)·2⁵³/(2⁵³ − 1) for 0 < L ≤ 53, ρ_W = 0 for L ≤ 0, and ρ_W = 2⁵³ for L > 53 (the output is +0).

Because C = a\* is representable, FAITH demands Ĉ = C exactly. W1 therefore violates FAITH as soon as L ≥ 1, CW2 once L ≥ 2 (ρ ≈ 3), and CWG once 2^L − 1 > T_G.

### 3.2 Smallest violating spread, all configurations

D_fail is the smallest spread at which W1 violates the contract. The values come from the reviewer's model sweep over D = 0…52 (`evidence/trackB/review-outputs/out_check_claims.txt`, "W1(D) sweep"). The two modes give identical tables, and violation is monotone in D. Format: FAITH / CW2 / CWG.

| N | K = 256 | K = 16384 | K = 131072 | K = 262144 |
|---|---|---|---|---|
| 12 | 0 / 0 / 0 | 0 / 0 / 2 | 0 / 0 / 4 | 0 / 0 / 4 |
| 14 | 0 / 0 / 7 | 0 / 0 / 10 | 0 / 0 / 12 | 0 / 0 / 12 |
| 15 | 3 / 4 / 11 | 0 / 1 / 14 | 0 / 0 / 15 | 0 / 0 / 16 |
| 16 | 7 / 8 / 15 | 4 / 5 / 18 | 2 / 3 / 19 | 2 / 3 / 20 |
| 18 | 14 / 15 / 22 | 11 / 12 / 25 | 10 / 11 / 27 | 9 / 10 / 27 |
| 20 | 22 / 23 / 30 | 19 / 20 / 33 | 17 / 18 / 34 | 17 / 18 / 35 |

- **Every value is ≤ 35 < 52**, so every configuration fails every contract inside D_S. The largest D_fail is 22 for FAITH, 23 for CW2 and 35 for CWG.
- Restricted to the accurate-mode shapes within the documented limit (C1, §5), the largest CWG value is 34 (K = 131072), so the finding does not depend on the undocumented cells.
- The full N = 12–20 × 9-shape table is in the cited output. The CW2 and CWG columns match the protocol's D_fail tables in all 162 cells (R-7, R-8; `evidence/trackB/protocol-outputs/analytic_thresholds.out`).
- **C5 (A6; R-11): FAITH fails one spread value before CW2.** D_fail(FAITH) = D_fail(CW2) − 1 for N ≥ 15 (for N ≤ 14 both are 0). The protocol had said only that FAITH "fails wherever CW2 fails"; it is now proven directly.

### 3.3 Frozen predictions for the authorized witness calls

These are the 12 W1 inputs at 256³ in the freeze. The predicted outputs are bit-identical across all rows i. Stored shifts are the values GEMMul8 keeps in its workspace, i.e. −s and −t. Fast and accurate mode differ **only** in sftB[0], the shift of column 0 of B. That column is a single 1, represented exactly either way, so the outputs are identical.

| N | D | stored sftA (all i) | sftB[0] fast / accu | sftB[j ≥ 1] | predicted Ĉ(i,0) | ρ(i,0) | violated | predicted Ĉ(i, j ≥ 1) |
|---|---|---|---|---|---|---|---|---|
| 20 | 21 | −73 | −77 / −79 | −73 | `0x1.fffffffffffffp-21` (= C) | 0 | none | `0x1.fe00002000000p+7` |
| 20 | 22 | −73 | −77 / −79 | −73 | `0x1.ffffffffffffep-22` | 1 | FAITH | `0x1.fe00001000000p+7` |
| 20 | 23 | −73 | −77 / −79 | −73 | `0x1.ffffffffffffcp-23` | 3 | FAITH, CW2 | `0x1.fe00000800000p+7` |
| 20 | 29 | −73 | −77 / −79 | −73 | `0x1.fffffffffff00p-29` | 255 | FAITH, CW2 | `0x1.fe00000020000p+7` |
| 20 | 30 | −73 | −77 / −79 | −73 | `0x1.ffffffffffe00p-30` | 511 | FAITH, CW2, CWG | `0x1.fe00000010000p+7` |
| 16 | 6 | −58 | −62 / −64 | −58 | `0x1.fffffffffffffp-6` (= C) | 0 | none | `0x1.fe10000000000p+7` |
| 16 | 7 | −58 | −62 / −64 | −58 | `0x1.ffffffffffffep-7` | 1 | FAITH | `0x1.fe08000000000p+7` |
| 16 | 8 | −58 | −62 / −64 | −58 | `0x1.ffffffffffffcp-8` | 3 | FAITH, CW2 | `0x1.fe04000000000p+7` |
| 16 | 14 | −58 | −62 / −64 | −58 | `0x1.fffffffffff00p-14` | 255 | FAITH, CW2 | `0x1.fe00100000000p+7` |
| 16 | 15 | −58 | −62 / −64 | −58 | `0x1.ffffffffffe00p-15` | 511 | FAITH, CW2, CWG | `0x1.fe00080000000p+7` |
| 12 | 0 | −42 | −46 / −46 | −42 | `0x1.ffffffffffc00p+0` | 1023 | FAITH, CW2, CWG | `0x1.00ffffffffffcp+8` |
| 12 | 52 | −42 | −46 / −49 | −42 | `0x0.0p+0` (+0) | 2⁵³ | FAITH, CW2, CWG | `0x1.fe00000000000p+7` |

- ρ values are rounded. The exact rationals are in the freeze, for example 27021597764222976/9007199254740991 for ρ = 3. At K = 256, T_G = 256/(1 − 256u) ≈ 256.0000000000073, so ρ = 255 meets CWG and ρ = 511 does not.
- Each pair (N, D) is frozen once per mode, giving 24 W1 calls. In the "violated" column, entries (i, 0) supply every listed violation. For N = 12, D = 0 the entries (i, j ≥ 1) also violate FAITH and CW2 (ρ ≈ 7.96).
- Sources: freeze `calls[*].predicted` and `expected_contracts_*`; the same values appear in `evidence/trackB/review-outputs/out_predict_hw.txt` and in review §7.

**C9 (A6; R-13): total loss inside D_S.**
- W1(52) loses every digit for N ≤ 14 (L > 53).
- At N = 12, K = 256 the true value is C = a\* = (2⁵³ − 1)·2⁻¹⁰⁴ ≈ 2⁻⁵¹, and the predicted output is **+0**, so ρ = 2⁵³.
- Even at spread 0, N = 12 loses 10 bits (row N = 12, D = 0).

**Beyond D_S** (protocol §3.5, Theorem 1; R-12, R-13; context only):
- **Any shift rule.** For every Ozaki-II-style scheme with per-row and per-column shifts, truncation, floor or round-to-nearest-even quantisation, and a centred CRT, an input with spread δ ≥ 94…155 (N = 12…20) loses every digit of one entry, whatever the shifts. This is not claimed for upward rounding (A6 C7).
- **GEMMul8's own shift rule.** Total loss happens much earlier: the review's W2 family fails CW2 from δ = 47 (N = 12) and δ = 78 (N = 20).

## 4. H-B: a separate hypothesis (proven, assessed, not tested)

H-B is **not** a relaxation of D_S or of any contract (review §6; A6 §4).

**Definition.**
- For nonzero x = (odd integer)·2^ν(x), the bit span of row i of A is β_A(i) = e_max(i) − min_l ν(aᵢₗ). The bit span β_B(j) of column j of B is defined the same way.
- D_B(N, K) is the set of inputs that satisfy D1–D3 and have every row and column bit span ≤ σ(N, K). **D4 is not required.**

**Claim.** On D_B(N, K), both modes return Ĉ = RN(C) for every normal C (faithful if C is subnormal). The output is correctly rounded, which is stronger than native FP64's guarantee.

**Proof sketch.** sᵢ + ν(aᵢₗ) ≥ σ − β_A(i) ≥ 0, so every scaled entry is an integer and truncation is exact. Lemma A then gives Ĉ = RN(C).

**Model check.** 224 entries at N ∈ {12, 14, 16, 18, 20}, K = 256, both modes, magnitudes up to 2^±400, 10% zeros. All 224 equal RN(C) (`evidence/trackB/review-outputs/out_check_bitspan.txt`).

**Reach.** The domain contains:
- full-precision FP64 data up to spread σ − 52 (20 at N = 20, K = 256);
- FP32-origin data up to σ − 23 (49);
- BF16-origin data up to σ − 7 (65);
- integer-valued matrices with |x| < 2^(σ+1).

Whether any of these matters in practice is a workload question. H-B was **assessed, not tested**: no experiment was designed for it.

**The positive control is not an H-B experiment.** It exercises the proven correctly-rounded region of Proposition E with general full-precision data. Its definition, from the freeze and `code/trackB/witness-tools/wcommon.py`, at N = 20, K = 256:
- Each entry is s·(2⁵² + f)·2^(e−52), with f a full 52-bit fraction and e ∈ [−10, 10], drawn from the project's integer counter-based generator (`code/verifier/gen.py`).
- Every row and column therefore has exponent spread ≤ 20, every entry is normal, and the full 256 × 256 result is predicted to be **RN(C)**.
- The expected output file is `evidence/trackB/witness/evidence/pc_expected.f64` (sha256 `3d37afdd…0ba4`). It was computed by two independent exact methods; `pc_exact_C_S.txt` holds the exact C and S.

A6 §3 and the freeze text describe this region as "spread ≤ σ − 52 = 21". Since σ(20, 256) = 72, the bound is 20 (protocol §3.2 table; `out_check_bitspan.txt`). The control's spread of ≤ 20 lies inside under either reading.

## 5. Evidence status

- **PROVEN ANALYTICALLY.** The protocol §3 derivations hold, as corrected by A6 C1–C9. No correction reverses a verdict; C5 and C9 strengthen the negative finding.
- **Confirmed by an independent bit-exact model** of the pinned source, in both modes. The model (`code/trackB/review-model/g8model.py`) was written from the source before the protocol author's scripts were opened. It uses exact integer and rational arithmetic, models every directed float rounding, and treats the binary32 log₂ as correctly rounded. Every predicted shift has a floor margin ≥ 0.095 against an intrinsic error of order 2⁻²².
  - It reproduces all 162 D_fail and 162 D_meet cells, all 81 σ and s_W values, and the closed form; the compressed W1 computation matched the full model in 24 cases.
  - No REFUTED or UNPROVEN item was found (review §2).
- **Reviewed by an independent AI agent instance** (review, dated 2026-12-05) and accepted provisionally by the project owner. **This is not external academic peer review** (see `LIMITATIONS.md` on AI-based verification).
- **NOT CONFIRMED ON HARDWARE.**
  - The 26 witness calls were authorized and frozen on 2026-12-06 at 03:42:53Z (freeze `frozen_at`), and the harness exists (`code/x1/src/atlas_bw.cpp`).
  - They were **never executed**, because the experimental campaign was suspended. The package contains no device output for Track B.
  - Whether the device implements the analysed algorithm bit for bit is therefore **open**.
- **No calibration campaign** (29 + 29 seeds or otherwise) and **no larger Track B grid** was run, by the project owner's decision (A6 §2, §5). Under that decision, a demonstrated counterexample suffices to reject a universal guarantee.
- **C1, documented limits.** GEMMul8 documents INT8 accurate mode only for an inner dimension ≤ 2¹⁷ (`include/gemm.hpp:98-99`). Accurate mode at K = 131073 and K = 262144 (2 shapes × 9 N = 18 cells) is labelled **UNDOCUMENTED**. Its analytic predictions stand, since the review found no overflow and exact K-blocking. These cells are nonetheless not comparison-eligible and are excluded from the negative finding's support.
- **Other corrections.**
  - **C2:** memory saving pinned off (it changes the algorithm and voids Lemma A).
  - **C6:** σ floor margins ≥ 0.0805 replace the 2⁻¹⁶ slack argument.
  - **C7:** Theorem 1 is proven for truncation, floor and RN with ties to even.
  - **C8:** implementation assumptions are now stated. The non-grouped CRT path, used only for very large outputs, is not exercised by W1.
- **Native FP64 comparison:** conditional on C3 (a)–(c); not measured.

## 6. Interpretation

- **This is a counterexample to a universal accuracy guarantee on a broad domain. It is not evidence that GEMMul8 is generally inaccurate.**
  - W1 isolates one small entry of a wide-range row in its own output entry (S = |a\*|), which dense data rarely does (review §4 item 8).
  - Native FP64 itself reaches ρ = K − 1 on in-domain inputs (C4).
  - "Does not meet CWG" means that no guarantee as strong as native FP64's worst-case bound holds on D_S. It does not compare typical-case accuracy, which this project did not measure.
- **This project tested a contract stronger than any we found claimed by the authors.**
  - The pinned README presents its recommended moduli counts as "practical starting points, not accuracy guarantees" (`README.md:85-99`).
  - The published accurate-mode error bound re-checked in protocol §3.8 (Uchino, Ozaki and Imamura, arXiv:2602.02549, Theorem 2) is scaled by row and column sums, not by (|A||B|)ᵢⱼ. It assumes k ≤ 2¹⁷ and no zero rows or columns. That bound was read from the HTML version; a verbatim check against the PDF is still open, and no verdict depends on it.
  - We do not assert any further claim on the authors' behalf.
- **Complementary to the authors' work.** The same analysis gives proven positive results:
  - correct rounding in the exact regime (Proposition E) and on D_B (H-B), which is stronger than native FP64's guarantee;
  - proven CWG on narrower strata, for example spread ≤ 26 at N = 20, K = 256 (`analytic_thresholds.out`, D_meet).

  These delimit where a componentwise guarantee holds and where it provably cannot, which may help users choose N and mode for wide-range data.
- **Prior work.** Ozaki Scheme II itself (K. Ozaki, Y. Uchino, T. Imamura, arXiv:2504.08009) and the scaling methods GEMMul8 uses are prior work. The README attributes fast mode to Kawakami and Takahashi (arXiv:2606.29129) and accurate mode to Uchino et al. (doi:10.1145/3731599.3767539). Nothing here is claimed as a contribution to those methods.

## 7. Reproducing the analysis on CPU

All commands run from the package root. They use the Python standard library only, single-threaded, with no GPU and no network.
- `exact_pc.py` needs Python ≥ 3.13 (`math.fma`). The commands were checked with 3.14.
- `-I` isolates the interpreter; `-B` keeps it from writing bytecode caches into the package.

```sh
OUT=$(mktemp -d)
M=code/trackB/review-model; R=evidence/trackB/review-outputs
for s in test_model predict_hw check_bitspan check_native check_claims; do
  python3 -I -B $M/$s.py > $OUT/out_$s.txt && diff $OUT/out_$s.txt $R/out_$s.txt
done
P=code/trackB/protocol-scripts; PO=evidence/trackB/protocol-outputs
for s in analytic_thresholds verify_analytic generator_kat trackB_fastmode_model trackB_cost_model; do
  python3 -I -B $P/$s.py > $OUT/$s.out && diff $OUT/$s.out $PO/$s.out
done
```

**Expected result.**
- `test_model`, `predict_hw`, `check_bitspan` and `check_native` reproduce byte for byte.
- The other scripts differ only in their final CPU-time line.
- `check_claims.py` takes about 10 CPU-s; the rest take about 1–3 CPU-s each.
- `cost_projection.py` is not runnable from this package: it reads a feasibility-stage `analysis.json` that is not included.

**The freeze predictions.** `out_predict_hw.txt`, regenerated above, is the source of every predicted bit and shift in the freeze. Three further checks:

```sh
# 1. Regenerate the 26 witness inputs independently and compare with the frozen hashes (expect 26 of 26)
python3 -I -B - code/trackB/witness-tools evidence/trackB/witness/evidence/harness-input-hashes.txt <<'EOF'
import sys; sys.path.insert(0, sys.argv[1])
from wcommon import calls, inputs, colmajor_bytes, sha
exp = {l.split()[0]: tuple(l.split()[1:3]) for l in open(sys.argv[2])}
n = sum((sha(colmajor_bytes(A)), sha(colmajor_bytes(B))) == exp[c["id"]] for c in calls() for A, B, *_ in [inputs(c)])
print("inputs matching the frozen hashes:", n, "of", len(calls()))
EOF
# 2. Recompute every W1 contract verdict and exact rho from the frozen predicted bits (expect 0)
python3 -I -B - code/trackB/witness-tools evidence/trackB/witness/WITNESS-FREEZE.json <<'EOF'
import sys, json
sys.path.insert(0, sys.argv[1])
from fractions import Fraction as Fr
from contracts import evaluate
fz = json.load(open(sys.argv[2])); bad = 0
for c in (c for c in fz["calls"] if c["class"] == "W1"):
    a = Fr(2**53 - 1, 2**(c["D"] + 52)); p = c["predicted"]
    v0 = evaluate(float.fromhex(p["C_i0_hex"]), a, a, 256)
    v1 = evaluate(float.fromhex(p["C_ij_hex(j>=1)"]), 255 + a, 255 + a, 256)
    viol = [k for k in ("FAITH", "CW2", "CWG") if not (v0[k] and v1[k])]
    bad += viol != c["expected_violation"] or v0["rho"] != Fr(c["expected_contracts_col0"]["rho"])
print("W1 calls with a verdict mismatch:", bad)
EOF
# 3. Regenerate the positive-control reference (about 6 CPU-s); expect sha256 3d37afdd...0ba4 and no cmp output
python3 -I -B code/trackB/witness-tools/exact_pc.py $OUT/pc_expected.f64 $OUT/pc_exact_C_S.txt
cmp $OUT/pc_expected.f64 evidence/trackB/witness/evidence/pc_expected.f64
cmp $OUT/pc_exact_C_S.txt evidence/trackB/witness/evidence/pc_exact_C_S.txt
```

`make_freeze.py` is included for provenance only. It expects the original working layout (the review folder and the project owner's authorization document) and is not runnable as packaged. Checks 1–3 above cover what it computed.

## 8. Pending device validation (authorized, not executed)

**Program and settings.**
- `atlas_bw --mode witness` (`code/x1/src/atlas_bw.cpp`, through `code/x1/launcher/atlas-x1-run.sh`).
- Each call is `gemmul8::gemm<double>` with op N/N, m = n = k = 256, α = 1, β = 0, C pre-zeroed, `workA` = `workB` = nullptr, and every skip flag false.
- Memory saving is set off, and `get_memory_saving` is asserted false before and after each call (C2).

**Calls (A6 §3):**

| Calls | Input | N | D |
|---|---|---|---|
| 10 | W1(D), fast and accurate | 20 | 21, 22, 23, 29, 30 |
| 10 | W1(D), fast and accurate | 16 | 6, 7, 8, 14, 15 |
| 4 | W1(D), fast and accurate | 12 | 0, 52 |
| 2 | positive control, fast and accurate | 20 | spread ≤ 20 |

The review's optional K-blocked set (32×32×131073 and 32×32×262144) is **not** part of the authorization.

**Recorded per call:**
- C as column-major binary64;
- the stored shift vectors sftA and sftB, read back from the workspace after the call. This is read-only; the layout follows `core/oz2_core.hpp:84-96`.
- a JSON record with the input hashes and the memory-saving state.

GPU time is well under one second in total; wall time is dominated by harness setup.

**Decision rule** (review §7, frozen in A6 §3 and the freeze):
- **MATCH:** every output bit and every stored shift equals the prediction. The device then implements the analysed algorithm on this path.
- **SHIFT-OFF-BY-ONE-CONSISTENT:** a shift differs by ±1, but the outputs follow the closed form with the observed shift. The analysis is then right, and the constants move by one spread value.
- **DISCREPANCY:** anything else. It is investigated before any comparison.

**Classification of every deviation** (freeze `classification`):
- **mathematical-contract-violation:** the device output equals the prediction, and the prediction violates the contract.
- **implementation-defect:** the device output differs from the bit-exact model of the pinned source, with outputs that are consistent, finite and deterministic.
- **unexpected-hardware-behaviour:** nonfinite outputs, rows that should be identical but differ, workspace or runtime errors, or identity or exclusivity faults.

Contract verdicts are recomputed exactly from the **observed** outputs, independently of the predictions. For the positive control this uses the exact C and S in `pc_exact_C_S.txt`.

**Closure rule.** If all 26 calls are MATCH, the original broad-domain Track B accuracy hypothesis is closed as a documented negative result. Otherwise the deviation is reported and investigated before any disposition.

**Comparison tool:** `code/trackB/witness-tools/compare.py <freeze.json> <run dir> <out.json>`.
- It reads `pc_expected.f64` and `pc_exact_C_S.txt` from the `evidence/` subdirectory next to the freeze file (`evidence/trackB/witness/evidence/`, the layout in this package).
- It labels a uniform ±1 change of sftA as "SHIFT-OFF-BY-ONE (closed-form check required)". That closed-form check is then done by hand against §3.1.
- A later replication would repeat the 26 calls once to confirm bit-exact determinism.
