# Project Atlas — Track B accuracy protocol (proposed final; not frozen)

| Field | Value |
|---|---|
| Date | 2026-12-05 (host local time) |
| Status | **Proposed, freezable.** It authorizes nothing. No calibration, evaluation, GPU use or evaluator change follows from it without owner authorization (owner §4: "No substantial calibration workload is authorized yet"). |
| Authority | `Q1D/OWNER-Q1D-AUTHORIZATION.md` §3 and §4 (sha256 `18082f90…663f`), cited "owner §3", "owner §4". |
| Replaces, once frozen | The B2 accuracy design of `Q1P/PROTOCOL-AMENDMENT-2.md` §5 ("A2 §5", `83a73d4c…c968`), which amends `Q0/REVISED-PROTOCOL.md` §8.2 ("P §8.2", `52c7f751…8c6f`) and `Q0B/PROTOCOL-AMENDMENT-1.md` §5 ("A1", `eeaa8b9e…7bca1`). B1 and B3 are unchanged. |
| Builds on | `Q1C/trackB/TRACKB-FEASIBILITY-REPORT.md` ("Q1C", `6978e74a…ec69`) and its compiled exact reference; `Q1/trackB/TRACKB-FEASIBILITY-PROPOSAL.md` ("Prop", `83236437…fd96`); the frozen evaluator `Q1P/evaluator/atlas_pilot_evaluator_v2.py` ("EV2", `621d946a…f05b`); the pinned GEMMul8 sources at commit `d8d39012…4852` under `A2A/sources/gemmul8/GEMMul8/` ("G *file:line*", paths below `src/oz2/`). None was modified. |
| New files | All under `Q1D/trackB/`: this file and its `.sha256`; `scripts/analytic_thresholds.py`, `scripts/verify_analytic.py`, `scripts/generator_kat.py`, `scripts/cost_projection.py`; their outputs in `out/`; `SHA256SUMS`. Paths in this document are relative to the Atlas directory. |
| CPU used | About 11 CPU-s in total for all scripts, every one single-threaded under `nice -n 10` (§10). No GPU, no device query, no network use other than reading one public paper (§3.8). |

Labels: **[PROVED]** derived in this document from cited source lines, with its assumptions stated; **[CHECKED]** an exact small-instance check passed (script named); **[UNVERIFIED]** stated but not yet independently checked (it is listed in §3.9 and §9); **[MEASURED]** / **[ASSUMED]** / **[EXACT]** as in Q1.

---

## 0. Summary

| Item | Proposal |
|---|---|
| Contracts (§1) | Three, all **componentwise** and all with **fixed analytic thresholds**: **FAITH** (FP64-faithful: Ĉᵢⱼ is one of the two binary64 neighbours of Cᵢⱼ); **CW2** (FP64-componentwise unit level: ρᵢⱼ ≤ 2); **CWG** (FP64-componentwise γ_K, the native-FP64-equivalent guarantee: ρᵢⱼ ≤ γ_K/u = K/(1 − Ku)). Here ρᵢⱼ = \|Cᵢⱼ − Ĉᵢⱼ\| / (u·(\|A\|\|B\|)ᵢⱼ), u = 2⁻⁵³. **No threshold is calibrated.** |
| Native FP64 (§1.3) | **Proved** to meet CWG on the whole supported domain. Not provably FAITH or CW2; those are measured like any other configuration. |
| Supported domain D_S (§2) | α = 1, β = 0; the 9 pre-registered shapes (K ≤ 262,144); every entry +0 or normal with 2⁻⁴⁸⁰ ≤ \|x\| < 2⁴⁸⁰; within each row of A and each column of B the binary exponents of the nonzero entries span at most **52** (the binary64 significand width). Strata D ≤ 0, 4, 8, 24, 52 are pre-registered. Stress classes lie outside D_S, or are flagged exploratory, and never set, relax or support a supported-domain result. |
| Analytic result 1 (§3.1–3.4) [PROVED, CHECKED] | At the pinned revision **both GEMMul8 modes compute Ĉ = RN(exact product of the truncated scaled operands)**: the CRT integer is reconstructed exactly and rounded once. From this: an exact-result regime (Ĉ = RN(C) when the exponent spread is small enough for N and K), an upper bound on ρ, and an explicit witness input W1(D) whose error is computed in closed form. Thresholds are tabulated for every (N, K, contract). |
| **Negative finding A** (§3.6) [PROVED] | On D_S, **no GEMMul8 configuration (either mode, any N = 12–20, any shape) meets CW2 or CWG**, and therefore none meets FAITH: the witness W1(D) lies in D_S and violates each contract for D ≥ 23 (CW2) and D ≥ 35 (CWG) at worst. Native FP64 meets CWG on all of D_S. |
| **Negative finding B** (§3.6) [PROVED] | Even with exponent spread 0 (unit-exponent data), N ≤ 14 fails CW2 at every K, and N = 12 fails CWG for K ≤ 1024 (OPEN at 4096–16384). |
| **Negative finding C** (§3.5) [PROVED, CHECKED] | Outside D_S, an input with spread ≥ ⌊log₂(M_N/2)⌋+1 = 94…155 bits (N = 12…20) loses every digit of one output entry (ρ ≥ 2⁵²) for **every possible choice of shifts** in any Ozaki-II-structured scheme that truncates (or rounds to nearest). No shift rule can repair it. |
| Positive finding (§3.2) [PROVED] | GEMMul8 returns **correctly rounded** results (meets all three contracts, which is more than native FP64 guarantees) when the spread is at most σ(N, K) − 52: for N = 20 that is D ≤ 15…20, for N = 16 D ≤ 0…5, and never for N ≤ 14. |
| Empirical part (§4) | Only where the analysis is OPEN, and only to **select** configurations and to **predict**, never to set a threshold. Cells are (class × configuration × shape), with configuration = native, or (mode, N). Nothing is pooled. τ̂ = 2^⌈log₂(2·ρ̂)⌉ from 29 calibration seeds (ρ̂ is a 95% upper confidence bound on the 0.90 quantile); 29 disjoint evaluation seeds. If τ̂ exceeds a contract threshold, that is a negative finding for the cell, never a reason to relax the contract. |
| Determinism (§5) | Integer-only counter-based generators with known-answer vectors; exact index sets for full rows and columns, uniform samples, tile boundaries and cancellation pairs; fixed seed lists; ⌈log₂ρ⌉ decided exactly by the reference and also recorded as an integer; `max_ratio` written rounded upward [CHECKED: 0 mismatches against the frozen evaluator's rule, while round-to-nearest gave 4,983 in 20,000]. |
| Cost (§8) | P_hi = **10.08 CPU-h at measured rates + 15.64 CPU-h assumed = 25.7 CPU-h**. The assumed part is almost entirely the harness CPU during 98,477 GPU calls (Q1C's per-call assumption). The Q1C figure of 3.41 CPU-h splits as 1.41 measured + 2.00 assumed. |
| Owner decisions (§9) | Three: the statistical strength (29 or 59 seeds), whether the harness exports GEMMul8's shift vectors, and authorization of evaluator v3 and the reference extension. |

---

## 1. (a) Numerical contracts

### 1.1 Notation and the error measure

- u = 2⁻⁵³. K = the inner dimension k of the shape. Sᵢⱼ = (\|A\|\|B\|)ᵢⱼ = Σₗ \|aᵢₗbₗⱼ\| (exact). Cᵢⱼ = Σₗ aᵢₗbₗⱼ (exact). Ĉᵢⱼ is the returned binary64 value.
- **ρᵢⱼ = \|Cᵢⱼ − Ĉᵢⱼ\| / (u·Sᵢⱼ)** for Sᵢⱼ > 0, computed exactly (§6).
- RN, RD, RU: rounding to nearest-even, downward and upward in binary64 with gradual underflow and overflow to ±∞.
- e(x) = ⌊log₂\|x\|⌋ for a normal x. The **exponent spread** of a vector is D = max e(x) − min e(x) over its nonzero entries (0 for at most one nonzero entry). The spread of an input (A, B) is the maximum over the rows of A and the columns of B.

**Componentwise, not normwise.** All contracts are componentwise in ρ, for three reasons:
1. ρ is the measure in which the classical native FP64 bound is stated (§1.3), so "as good as native FP64" can be a contract with an analytic threshold.
2. ρ is invariant under power-of-two row scaling of A and column scaling of B, and it is not inflated by cancellation in C: its denominator is S, not \|C\|.
3. A normwise measure (for example ‖Ĉ − C‖_F/‖C‖_F) averages away total loss in small entries, which is exactly how GEMMul8 fails (§3). A normwise contract would accept total loss of significance in those entries.

Normwise relative error, componentwise relative error \|Ĉ − C\|/\|C\| and the ulp distance to RN(C) stay as **descriptive** metrics (P §8.2). They never decide a contract.

### 1.2 The contracts

Each contract is a predicate on every checked entry (§5.3) of every record. A record meets a contract iff all its checked entries do.

| Name | Requirement on each checked entry with Sᵢⱼ > 0 | Threshold T_X | What a pass means |
|---|---|---|---|
| **FAITH**: FP64-faithful | Ĉᵢⱼ ∈ {RD(Cᵢⱼ), RU(Cᵢⱼ)}; if Cᵢⱼ is representable, Ĉᵢⱼ = Cᵢⱼ | none (a grid condition) | The best accuracy short of correct rounding. It is cancellation-sensitive: it is relative to \|C\|. |
| **CW2**: FP64-componentwise unit level | ρᵢⱼ ≤ 2 | 2 | The accuracy that every faithful result has on the S scale. If C is normal, faithful implies \|Ĉ − C\| < ulp(C) ≤ 2u\|C\| ≤ 2u·S, so ρ < 2. RN(C) has ρ ≤ 1. Cancellation-insensitive. |
| **CWG**: FP64-componentwise γ_K, the native-FP64-equivalent guarantee | ρᵢⱼ ≤ γ_K/u = K/(1 − Ku) | K/(1 − Ku) | The guarantee that native FP64 provably gives (§1.3). A GEMMul8 configuration that meets CWG is at least as accurate as native FP64's worst case, entry by entry. |

Common rules for all three contracts:
- **Zero denominator.** If Sᵢⱼ = 0, then Cᵢⱼ = 0 exactly, and every contract requires Ĉᵢⱼ ∈ {+0, −0}. Anything else is a violation of every contract (§5.7).
- **Nonfinite output.** NaN or ±∞ in the supported domain violates every contract (§5.8).
- **Exact decision.** Each decision is exact (§5.6, §6). Every threshold is fixed here, before any GEMMul8 accuracy data exist; Q1C used only simulated outputs. **No threshold depends on a measurement.**

Correct rounding (Ĉ = RN(C)) is reported as a descriptive count (ulp distance 0), not as a contract.

### 1.3 What native FP64 provably meets [PROVED]

**Proposition N.** Let native FP64 compute each Ĉᵢⱼ by any classical evaluation of the K products: any order or blocking of the additions, with or without fused multiply-add, each operation correctly rounded (RN), and no fast-matrix-multiplication algorithm. Then on the supported domain D_S (§2), \|Ĉᵢⱼ − Cᵢⱼ\| ≤ γ_K·Sᵢⱼ, so **native FP64 meets CWG**.

*Proof.*
1. In D_S every nonzero product has \|aᵢₗbₗⱼ\| ≥ 2⁻⁹⁶⁰ (normal), and every partial sum is at most (1 + γ_K)·S < 2⁹⁸² (no overflow).
2. Every operation therefore returns (exact result)·(1 + δ) with \|δ\| ≤ u, or is exact. The underflow case is exact: a sum or fused multiply-add whose exact result is below 2⁻¹⁰²² is a multiple of 2⁻¹⁰⁷⁴. In D_S every product is a multiple of 2⁻¹⁰⁶⁴, and every binary64 number is a multiple of 2⁻¹⁰⁷⁴, so such a result is representable.
3. Each product term passes through at most K such factors (one multiplication or fused multiply-add, plus at most K − 1 additions on its path), so Ĉ = Σₗ aᵢₗbₗⱼ·θₗ with \|θₗ − 1\| ≤ (1 + u)^K − 1 ≤ Ku/(1 − Ku) = γ_K (the last inequality holds for Ku < 1).
4. Hence \|Ĉ − C\| ≤ γ_K·Σ\|aᵢₗbₗⱼ\|. ∎

Assumptions to confirm: the native path is classical with RN. B1 records the instruction class, which is FP64 fused multiply-add per P §8.1.

**FAITH and CW2 are not provable for native FP64.** The bound allows errors of order Ku·S, far above ulp(C) under cancellation or for large K. For any fixed summation order a counterexample exists; for example, in recursive order [1, 2⁻⁶⁰, −1]·[1, 1, 1]ᵀ returns 0 instead of 2⁻⁶⁰. Native FP64 is therefore calibrated and evaluated for FAITH and CW2 exactly like a GEMMul8 configuration (§4).

### 1.4 Comparisons

- Performance may be compared only between configurations that have an established status (§7.4) **for the same contract, the same class (or stratum) and the same shape**.
- Every comparison is labelled with (contract, class or stratum, shape) and with the status of each side: MEETS-PROVEN or MEETS-EMPIRICAL.
- A configuration that fails a contract appears in that contract's comparisons only as "fails", never with a speed figure.

---

## 2. (b) Supported domain, strata and stress classes

### 2.1 Supported domain D_S (inputs only)

| Condition | Definition | Why (fixed a priori, independent of GEMMul8) |
|---|---|---|
| D1 | α = 1, β = 0 (P L331) | The contract concerns AB. α/β runs remain descriptive (A2 §5.2). |
| D2 | Shape ∈ {n×n×n: n ∈ {256, 512, 1024, 4096, 8192, 16384}} ∪ {32×32×k: k ∈ {131072, 131073, 262144}} (A2 §5.2), so K ≤ 2¹⁸ + 1 | Ku ≤ 2⁻³⁴ (γ_K is well defined); exact-reference headroom of 2³¹ terms (Q1C §2) |
| D3 | Every entry is +0 or a normal binary64 number with 2⁻⁴⁸⁰ ≤ \|x\| < 2⁴⁸⁰. No −0, no subnormal, no NaN, no ±∞. | Products ≥ 2⁻⁹⁶⁰ are normal, so there is no underflow in any product and Proposition N holds without an absolute term. S < 2⁹⁸²: no overflow in native partial sums. Squares are normal and K·(2⁴⁸⁰)² < 2⁹⁷⁹, so fast-mode norm sums neither under- nor overflow. At least 40 bits of margin remain at each end. |
| D4 | Exponent spread ≤ **d_S = 52** in every row of A and every column of B | 52 is the binary64 significand width: no nonzero entry lies wholly below the rounding level of its row's (or column's) largest entry. It is a property of binary64 alone. The analysis (§3.6) shows GEMMul8 fails inside this bound, so the bound was not tailored to GEMMul8. |

Outer power-of-two scaling of rows of A and columns of B is unrestricted inside D3: ρ is invariant under it, and D4 does not measure it. Zero rows and zero columns are allowed (§5.7).

**Strata.** The pre-registered strata are D_S(d) = D_S ∩ {spread ≤ d} for d ∈ {0, 4, 8, 24, 52}; D_S(52) = D_S. Analytic verdicts are stated per stratum (§3.6). Each supported class's support lies in the stratum named by its suffix.

### 2.2 Supported classes (all generators are integer-only, §5.2)

| Key | Support | Spread | Purpose; mapping from A2 §5.2 |
|---|---|---|---|
| `pos-d0` | +m·2⁻⁵², m uniform in [2⁵², 2⁵³) (values in [1, 2)) | 0 | No cancellation: C = S. FAITH is meaningful. (New.) |
| `sgn-d0` | ±[1, 2), random sign | 0 | Random-sign cancellation at spread 0 |
| `sgn-d8` | ±m·2^(e−52), e uniform in {−4, …, 4} | ≤ 8 | Stratum 8; replaces φ = 0.5–2 |
| `sgn-d24` | e uniform in {−12, …, 12} | ≤ 24 | Stratum 24; replaces φ = 4 and normal |
| `sgn-d52` | e uniform in {−26, …, 26} | ≤ 52 | The D_S bound; replaces the inner part of "wide-exponent" |
| `adv-d4` | m = 2⁵³ − 1 − 2j (odd, just below a power of two), e in {−2, …, 2} | ≤ 4 | Maximal truncation error per entry; replaces "adversarial-truncation" |
| `cancel30-d0` | paired cancellation (§5.4): A = [Y, Y′], B = [X; −X], Y′ = Y with its 22 low fraction bits flipped at random | 0 | Structured cancellation, S/\|C\| ≈ 2³⁸ at K = 256; replaces "cancellation" |
| `sparse-d0` | `sgn-d0` with each entry zero with probability ½, each row of A and each column of B zero with probability 1/64 | 0 | Zero rows and columns, zero denominators (§5.7) |
| `outer300-d0` | the `sgn-d0` significands and signs at the same seed, times 2^rᵢ per row of A and 2^cⱼ per column of B, rᵢ, cⱼ uniform in {−300, …, 300} | 0 | Outer scaling: the "row and column scalings spanning 2^±300" part of "wide-exponent". Gives an exact equivariance check (§7.5). |

The φ-scaled and normal classes of A2 are dropped from the supported domain for two reasons:
- Their generators used transcendental functions from the math library (Q1C §8.4 item 5), which are not bit-reproducible.
- Their (rand − 0.5)·exp(φ·randn) form (local copy of 2504.08009 under `A2A/sources/`, paper.txt L585–589) has an unbounded exponent spread, which mixes strata.

The integer strata cover the same spread range with an explicit support.

### 2.3 Stress classes (exploratory; outside D_S or flagged)

| Key | Construction | Outside D_S because |
|---|---|---|
| `X-wide200` | e uniform in {−100, …, 100} | D4 (spread ≤ 200). Covers the region of Theorem 1. |
| `X-cancel-exact` | `cancel30` with Y′ = Y, so C = 0 exactly with S > 0 | Inside D1–D4, but flagged exploratory: extreme cancellation (owner §3) |
| `X-cancel-deep` | `cancel30` with 1 low bit flipped (S/\|C\| ≈ 2⁵⁹ at K = 256) | Same as above |
| `X-underflow` | e uniform in {−560, …, −500}; products below 2⁻¹⁰⁰⁰ underflow | D3 |
| `X-subnormal-in` | `sgn-d0` with 1/8 of the entries subnormal | D3 |
| `X-overflow-edge` | e in {500, …, 520}; S and C may exceed the binary64 range | D3 |
| `X-special` | `sgn-d0` with NaN, +∞, −∞ and −0 injected (each with probability 1/4096); n = 256 only | D3. Documentation against IEEE expectations only (P §8.2). |

**Rules for stress classes.**
- They are reported with the same exact metrics (ρ, the contract violation counts, ulp distance, nonfinite counts). Outside D_S each count is labelled "outside the contract domain".
- They are **never** used for calibration, prediction, selection, thresholds or eligibility, and they never support a supported-domain claim.
- A violation on an input that satisfies D1–D4 (`X-cancel-*`) is nevertheless a valid counterexample. It is reported as a witness against any "meets on D_S" statement. Such statements are already analytically excluded for GEMMul8 (§3.6) and analytically established for native CWG, so a native violation there would be an implementation fault.

### 2.4 Deterministic witness inputs

These are not random; one family each, at every shape:
- **W1(D)** for D ∈ {0, 8, 24, 52}, inside D_S(D), §3.4.
- **W2(156)**, outside D_S, §3.5.

They confirm on the device the analytic negative findings and the exact-regime predictions.

---

## 3. (c) The analytic part

Everything in §3.1 is read from the pinned source. The derivations cover the default GEMM path with cold operands, i.e. `skip_scalA = skip_scalB = false`. The reuse path passes a `fixed_delta` (G core/scaling.hpp:310) and is a B3 economics question; its outputs are outside this protocol unless they are evaluated separately.

### 3.1 What GEMMul8 computes, both modes [PROVED from source]

1. **Scaling.** Row i of A gets an integer shift sᵢ and column j of B an integer shift tⱼ. Then A′ᵢₗ = trunc(2^sᵢ·aᵢₗ) and B′ₗⱼ = trunc(2^tⱼ·bₗⱼ), rounding toward zero (G scaling/general/roundup.hpp:6–34, 66–94, 126–130).
2. **Shift rules.**
   - **Fast:** s = ⌊log2P − ½log₂(Σₗ aᵢₗ²)⌋, with the sum of squares rounded upward and every float step rounded so as to lower s (scaling/fast/calc_sft.hpp:13–22; find_max.hpp:48).
   - **Accurate:** a pre-shift 5 − e_max(i) (scaling/accu/calc_sft.hpp:20–33, 114–133) makes the upward-rounded INT8 bounds ⌈\|a\|·2^pre⌉ ≤ 64 (accu/store.hpp:15–17). The INT8 product of the bounds gives amax_i = maxⱼ C̄ᵢⱼ, and s = pre + ⌊log2P − ½(1 + 4·2⁻²⁴)log₂amax⌋ (calc_sft.hpp:56–62, 299–317).
   - log2P = RD(log₂(M − 1)/2 − ½) in float, where M = ∏ of the first N moduli (common/table.hpp:17–36, 286–311).
3. **Integer product and CRT.** A′B′ is formed exactly in residues (INT8 products, INT32 accumulation, K-blocked above k = 2¹⁷: core/matmult.hpp:24, 39–41). It is reconstructed **as an exact multiword integer** (undo_scaling/final_reduction.hpp:119), centered in [−(M − 1 − ⌊M/2⌋), ⌊M/2⌋] and converted to binary64 by **round-to-nearest-even with a sticky bit** (crt_tree.hpp:200–238). The result is then scaled by 2^−(sᵢ+tⱼ) by an exponent change, which is exact in the normal range (rescale.hpp:9–22).
4. **CRT exactness.** It holds by construction:
   - Fast mode: Σₗ\|A′ᵢₗB′ₗⱼ\| ≤ ‖A′ᵢ‖₂‖B′ⱼ‖₂ ≤ P² ≤ (M − 1)/2 (Cauchy–Schwarz and the definition of log2P; checked for N = 12–20 in `out/analytic_thresholds.out`).
   - Accurate mode: the INT8 bound product bounds Σ\|A′\|\|B′\|; the same argument applies with C̄ in place of the norms.

**Lemma A.** Assume the CRT is exact (item 4) and the result lies in the normal range. Then, for both modes,

  **Ĉᵢⱼ = RN(Ĉ′ᵢⱼ), Ĉ′ᵢⱼ = 2^−(sᵢ+tⱼ)·Σₗ trunc(2^sᵢ aᵢₗ)·trunc(2^tⱼ bₗⱼ)  (exactly).**

Consequently, with qᵢ = max(0, 2^(53 − sᵢ − e_min(i)) − 2) for row i of A (0 for a zero row) and q′ⱼ the same for column j of B:

  **ρᵢⱼ ≤ \|Cᵢⱼ\|/Sᵢⱼ + (1 + u)(qᵢ + q′ⱼ)  (+ 2⁻⁶⁰ if Ĉ′ᵢⱼ is subnormal).**

*Proof.*
1. Write âᵢₗ = 2^−sᵢ trunc(2^sᵢ aᵢₗ). The discarded part is a multiple of lsb(aᵢₗ) = 2^(e(aᵢₗ) − 52) strictly below 2^−sᵢ, so \|aᵢₗ − âᵢₗ\| ≤ max(0, 2^−sᵢ − lsb) ≤ u·qᵢ·\|aᵢₗ\|, and \|âᵢₗ\| ≤ \|aᵢₗ\|. The same holds for b.
2. Then \|ab − âb̂\| ≤ \|a − â\|·\|b\| + \|a\|·\|b − b̂\|, and summing over l gives \|Ĉ′ − C\| ≤ u(qᵢ + q′ⱼ)·S.
3. Finally \|Ĉ − Ĉ′\| ≤ u\|Ĉ′\| ≤ u(\|C\| + \|Ĉ′ − C\|).
4. On the subnormal-output path (rescale.hpp:20–21) the extra absolute error is below 2⁻¹⁰⁷⁴, while in D_S u·S ≥ 2⁻¹⁰¹³. ∎

[CHECKED] `verify_analytic.py` V2: 2,304 entries with exact arithmetic on a model of the fast-mode shift rule, 4 values of log2P, K ∈ {16, 64}, spreads {0, 8, 24}, with and without zeros.
- The bound held in every case; the maximum ratio of ρ to the bound was 0.993.
- Every entry with q = 0 equalled RN(C) exactly.

### 3.2 Exact-result regime [PROVED]

Two lower bounds on the shift hold for any row (or column) with at most K nonzeros and largest exponent e_max:
- Fast mode: Σa² < K·2^(2e_max+2).
- Accurate mode: amax ≤ K·64² = K·2¹².

From the rules of §3.1, both modes then satisfy

  **sᵢ ≥ σ(N, K) − e_max(i), σ(N, K) = ⌊log2P_N − ½log₂K − 1 − 2⁻¹⁶⌋,**

where 2⁻¹⁶ covers the float rounding of the logarithms [UNVERIFIED constant, §3.9].

**Proposition E.** If every row of A and column of B has spread D ≤ σ(N, K) − 52, then q = 0 throughout and **Ĉ = RN(C)** for every normal C (faithful if C is subnormal). The configuration then meets FAITH, CW2 and CWG on that stratum, which is better than native FP64's guarantee.

Tabulated (`out/analytic_thresholds.out`, "Exact regime"):

| N | K = 256 | 1024 | 16384 | 262144 |
|---|---|---|---|---|
| 12–14 | none | none | none | none |
| 15 | D ≤ 1 | ≤ 0 | none | none |
| 16 | ≤ 5 | ≤ 4 | ≤ 2 | ≤ 0 |
| 18 | ≤ 12 | ≤ 11 | ≤ 9 | ≤ 7 |
| 20 | ≤ 20 | ≤ 19 | ≤ 17 | ≤ 15 |

### 3.3 Upper bound outside the exact regime [PROVED]

From Lemma A and §3.2, for every input of stratum D_S(D):

  **ρᵢⱼ ≤ 1 + 2(1 + u)·max(0, 2^(53 − σ(N,K) + D) − 2).**

This gives a **sufficient** condition for CW2 and CWG on a whole stratum.

### 3.4 Witness W1(D) inside D_S(D) [PROVED, CHECKED]

**Construction.**
- Every row of A = [1, …, 1, a\*], with a\* = (2⁵³ − 1)·2^(−D−52) in column K − 1.
- Column 0 of B = e_(K−1) (a single 1, zeros elsewhere); every other column of B = all ones.

The spread is D, and W1(D) ∈ D_S(D).

**Shift bound.** In both modes, s ≤ s_W := ⌊log2P_N − ½log₂(K − 1)⌋:
- Fast mode: Σa² ≥ K − 1.
- Accurate mode: the column of ones gives amax ≥ 1024(K − 1).

Column 0 of B is represented exactly.

**Result.** Entry (i, 0) has C = S = a\*, and Ĉ = a\* with its L = 52 + D − s low significand bits (all ones) removed. Therefore

  **ρ_W = (2^L − 1)·2⁵³/(2⁵³ − 1) ≥ 2^L − 1 for 0 < L ≤ 53, and ρ_W = 2⁵³ for L > 53, with L ≥ 52 + D − s_W.**

A contract with threshold T is therefore **provably violated** on D_S(D) when 2^(52 + D − s_W) − 1 > T.

[CHECKED] `verify_analytic.py` V3: 60 cases (3 values of log2P, K ∈ {16, 256}, D from 0 to 52). The closed form held exactly on the fast-mode model, and s ≤ s_W in every case.

### 3.5 Theorem 1: no shift rule can repair a large spread [PROVED, CHECKED]

**Theorem 1.** Let W2(δ) be: A[0,0] = 1, A[0,1] = 2^−δ, A[1,1] = 1; B[1,0] = B[0,1] = 1; every other entry 0. Consider any scheme that
- picks arbitrary integer shifts sᵢ, tⱼ,
- rounds 2^sᵢ·a and 2^tⱼ·b to integers toward zero, downward or to nearest, and
- recovers the integer product by symmetric CRT modulo M.

If 2^δ > ⌊M/2⌋, then max(ρ₀₀, ρ₀₁) ≥ 2⁵².

*Proof.*
1. Ĉ₀₀ = A′₀₁B′₁₀·2^−(s₀+t₀) lies on the grid 2^−s₀·ℤ, or equals 0. It is within less than ε = 2^−δ of C₀₀ = ε only if s₀ ≥ δ.
2. Then A′₀₀ = 2^s₀ ≥ 2^δ. Entry (0,1) needs B′₀₁ = 2^t₁ with t₁ ≥ 0, so the integer A′₀₀B′₀₁ ≥ 2^δ > ⌊M/2⌋.
3. The centered residue is then wrong, and \|Ĉ₀₁ − 1\| ≥ ½. ∎

For N = 12…20 the threshold is δ ≥ 94, 102, 110, 117, 125, 132, 140, 147, 155: always outside D_S.

[CHECKED] `verify_analytic.py` V1, brute force over every useful shift for M ∈ {105, 1001, 256·255, 256·255·253}:
- Loss occurs exactly at the threshold for truncation, floor and round-to-nearest.
- Below the threshold, some shifts give exact results.
- **Limit found by the check:** with *upward* rounding the scheme can sometimes recover this particular witness through modular wrap-around (the factor 256 in M makes 2^t mod M small), so the theorem is **not** claimed for upward rounding. GEMMul8 truncates (§3.1), so the limit does not affect it.

### 3.6 Verdicts per (mode, N, K, contract, stratum)

Both modes share the bounds of §3.2–§3.4 (same σ and s_W), so the verdicts below hold for **fast and accurate mode alike**. Where the modes differ, the difference is in real data whose rows are not uniform (accurate mode's shift follows the actual product bound, not the row norm). That difference is what the empirical part measures.

**D_meet / D_fail** (largest spread with PROVEN MEET / smallest spread with PROVEN FAIL; spreads in between are OPEN), from `out/analytic_thresholds.out`:

| N | CW2, K = 256 | CW2, 16384 | CW2, 262144 | CWG, K = 256 | CWG, 16384 | CWG, 262144 |
|---|---|---|---|---|---|---|
| 12 | –/0 | –/0 | –/0 | –/0 | –/2 | 0/4 |
| 13 | –/0 | –/0 | –/0 | –/3 | 2/6 | 4/8 |
| 14 | –/0 | –/0 | –/0 | 3/7 | 6/10 | 8/12 |
| 15 | 1/4 | –/1 | –/0 | 7/11 | 10/14 | 12/16 |
| 16 | 5/8 | 2/5 | 0/3 | 11/15 | 14/18 | 16/20 |
| 17 | 8/11 | 5/8 | 3/6 | 14/18 | 17/21 | 19/23 |
| 18 | 12/15 | 9/12 | 7/10 | 18/22 | 21/25 | 23/27 |
| 19 | 16/19 | 13/16 | 11/14 | 22/26 | 25/29 | 27/31 |
| 20 | 20/23 | 17/20 | 15/18 | 26/30 | 29/33 | 31/35 |

FAITH: MEET only in the exact regime (§3.2). It FAILS wherever CW2 fails, because the W1 entry is normal, and a faithful result there would have ρ < 2.

**Findings.**
- **A. D_S itself (spread ≤ 52):** every configuration of both modes at every N and shape is **PROVEN FAIL** for CW2, CWG and FAITH. The largest D_fail is 23 for CW2 and 35 for CWG. Native FP64 is PROVEN MEET for CWG on D_S (§1.3). **GEMMul8 does not provide the native-FP64-equivalent guarantee on the FP64 supported domain. This is a limitation of the method, reported as a negative finding; the contract is not weakened.**
- **B. Stratum 0 (unit exponents):** CW2 is PROVEN FAIL for N ≤ 14 at every K, and PROVEN MEET for N ≥ 16 at every K. CWG is PROVEN FAIL for N = 12 at K ≤ 1024 (and OPEN at 4096–16384), and PROVEN MEET for N ≥ 14. The other strata are tabulated in `out/analytic_thresholds.out`.
- **C. Outside D_S:** Theorem 1 (§3.5) holds for every shift rule.
- **Class level.** A class inherits PROVEN MEET from the stratum that contains its support (for example, `sgn-d0` at N = 16 for CW2). A class gets FAILS only from an observed exact violation (§7.3): W1 is a stratum witness, not a draw of any class.

### 3.7 Can the analysis replace calibration?

Partly:
- Where a stratum is PROVEN MEET or PROVEN FAIL, no calibration is needed for that (contract, stratum, mode, N, K). The records are still produced, because inputs are shared (§6.2), and they test the proof.
- The OPEN bands are narrow (2–3 spread values per (N, K)).
- Class-level questions (does the configuration meet the contract on typical inputs of class c?) are distributional and remain empirical (§4).

### 3.8 The published accurate-mode bound, re-checked

Source: Uchino, Ozaki and Imamura, *Error Analysis of Matrix Multiplication Emulation Using Ozaki-II Scheme*, preprint 2602.02549 v1 (30 Jan 2026), §4, Theorem 2. It was read on 2026-12-05 from the public HTML version through a text-extraction tool, which reproduced the equations but not a long verbatim passage.

- **Eq. (21):** \|AB − C_b\| ≤ t\|A\|v(2^β′)ᵀ + t·2^α′vᵀ\|B\| + (kE + R_b) ∘ t²·2^α′(2^β′)ᵀ.
- **Simplified form (26):** the last term becomes (k + r_b)t²·2^α′(2^β′)ᵀ.
- **Definitions:** t = 1/√(2⁵(P − 1)), with the paper's **P = ∏p_ℓ (this document's M)**; v the all-ones k-vector; α′ = α + ½e′ and β′ = β + ½f′ from the row and column maxima and the INT8 bound matrix C̄; ρ_paper = Σ⌊p_ℓ/2⌋; r_64 = (1 + 3u)·2^(1+⌈log₂ρ_paper⌉)(N + 2)u²ρ_paper·P + (3/2)u·P.
- **Stated assumptions:** pairwise coprime moduli p_ℓ ≤ 256, 2 ≤ N ≤ 49, **k ≤ 2¹⁷**, no zero row of A or zero column of B, truncation, the paper's Algorithm 1. The paper analyses the accurate mode only.

**Re-check result.**
1. Prop §2.2's transcription agrees with the text read.
2. The bound is scaled by row and column sums (\|A\|v, vᵀ\|B\|), so it bounds ρ only on inputs with bounded spread and no zero rows or columns. On the protocol's strata it gives the same order as §3.3.
3. **It does not describe the pinned code's reconstruction.** The paper's Algorithm 1 has a reconstruction remainder R_b with an O(u·P) term. The pinned revision reconstructs the CRT integer exactly and rounds once (§3.1), so its reconstruction error is one rounding relative to the value.
4. It excludes the three K-blocking shapes (k > 2¹⁷) and the `sparse-d0` class (zero rows and columns).

**Therefore the protocol relies on the source-derived Lemma A for both modes, and cites Theorem 2 only as corroboration.** A verbatim check against the PDF remains an open item (§9). It does not affect any verdict, because no verdict uses Theorem 2.

The Ozaki-II paper itself (local copy of 2504.08009) describes the fast variant as bounding (\|A\|\|B\|)ᵢⱼ by Cauchy–Schwarz and the accurate variant by INT8 bound products (paper.txt L602–648; CRT condition (14), L371–372). That agrees with §3.1.

### 3.9 Verification register

| Statement | Status |
|---|---|
| Lemma A structure (exact CRT integer, one RN, exact rescale) | [PROVED] from the cited source lines; [CHECKED] on a model (V2). Confirmed on the device by E-B-IMPL and the W records (§7). |
| Theorem 1 | [PROVED]; [CHECKED] (V1) for truncation, floor and round-to-nearest; not claimed for upward rounding |
| W1 closed form | [PROVED]; [CHECKED] on the fast-mode model (V3). For accurate mode, by the source argument of §3.4 only: [UNVERIFIED] until the W records run. |
| σ(N, K): the 2⁻¹⁶ float slack, and accurate-mode bounds ≤ 64 | [UNVERIFIED] constants. Device float log₂ error is assumed ≤ 2⁻²⁰; the `floor` margins were checked ≥ 10⁻⁶ in `analytic_thresholds.py`. A violated assumption moves a threshold by at most one; E-B-IMPL and the W records detect it. |
| CRT exactness in accurate mode (the bound product really bounds Σ\|A′\|\|B′\|) | [PROVED] in outline from the upward-rounded bounds; line-by-line [UNVERIFIED] |
| Proposition N (native) | [PROVED]; the classical-algorithm assumption is checked by B1 dispatch evidence |

---

## 4. (d) Empirical calibration, only where needed

### 4.1 Cells and what calibration is for

- **Cell** = (supported class, configuration, shape), with configuration ∈ {native} ∪ {fast, accurate} × {12, …, 20}. That is 9 classes × 19 configurations × 9 shapes = 1,539 cells.
- **Nothing is pooled:** not across classes, modes, N or shapes, and stress data never enter.
- Calibration has exactly two uses:
  1. a **prediction** PRED_X(cell) of whether the cell meets contract X;
  2. the **selection** N\*_X of the GEMMul8 configuration to be compared under X.
- Calibration never sets or changes a threshold. Verdicts come from the evaluation records (§7.3) or from proofs (§3).

### 4.2 Seeds (calibration and evaluation disjoint)

| Set | Seeds | Per (class, shape) |
|---|---|---|
| Calibration | 1,000,000 + j, j = 0…28 | exactly 29 |
| Evaluation | 2,000,000 + j, j = 0…28 | exactly 29 |
| Stress | 3,000,000 + j, j = 0…7 | exactly 8 |
| Witness | none (deterministic; seed field 0) | 1 family each |

- Seeds are shared across classes. Independence comes from the class key in the hash (§5.1).
- Every record carries the sha256 of A and B. No hash may occur in two sets (A2 §5.3, retained).

### 4.3 The τ rule (pre-registered)

**Per record.** ρ_rec = max ρᵢⱼ over its checked entries with Sᵢⱼ > 0, and λ_rec = ⌈log₂ρ_rec⌉ (exact integer, §5.6).

**Per cell, from its 29 calibration records only:**

  **ρ̂ = max over records of ρ_rec;  τ̂ = 2^(1 + λ̂) = 2^⌈log₂(2·ρ̂)⌉, with λ̂ = max λ_rec;  τ̂ = 0 if ρ̂ = 0.**

- **Statistical meaning.** The 29 seeds give exchangeable per-record maxima, so P(ρ̂ < q₀.₉₀) ≤ 0.9²⁹ = 0.047. ρ̂ is therefore a **95% upper confidence bound on the 0.90 quantile** of the per-record maximum.
  - At n > 1024 this is the maximum over the sampled entries (§5.3), stated with every such result (A2 §5.2).
  - Owner decision O1 may choose (0.95, 0.95) instead, which needs 59 seeds (§8).
- **Safety factor F = 2, justified a priori.**
  - The tightest contract is CW2 with T = 2, and a correctly rounded result can have ρ arbitrarily close to 1 (\|RN(C) − C\| ≤ u\|C\| ≤ uS, with equality approached). So F > 2 would make CW2 unpredictable even for a correctly rounded method: a design error, not a property of the method.
  - F = 2 is the largest power of two without that defect. It gives one bit of margin for every contract, and rounding τ̂ up to a power of two adds up to another bit.
  - F was chosen before any GEMMul8 accuracy data existed.
  - It replaces A2's factor 4, which was applied to a *pass threshold*. Here τ̂ is never a pass threshold.

**Prediction.**

  **PRED_X(cell) = (no violating entry of X in any calibration record) ∧ (X = FAITH, or τ̂ ≤ T_X(K)).**

For CWG, τ̂ ≤ K/(1 − Ku) is decided exactly in integers: 2^(1+λ̂)·(2⁵³ − K) ≤ K·2⁵³.

**If τ̂ exceeds T_X**, PRED_X is false. That is reported as a **negative finding for the cell** ("the attained level τ̂ exceeds contract X"), with τ̂ as the attained level. The contract is not relaxed, no alternative threshold is computed, and the cell can never be MEETS-EMPIRICAL for X (§7.3).

### 4.4 Selection

For each contract X, class c, mode m and shape:

  N\*_X = min{N : the stratum of c is PROVEN MEET for (m, N, K) in §3.6, or PRED_X((c, (m, N), shape))}, or "none".

- The smallest N is chosen because fewer moduli are cheaper; that is a property of the method, not of the data.
- The choice uses calibration data only, so evaluation is a held-out test of the selected configuration.
- Native has no N, so only its PRED is computed.

### 4.5 Freeze points

**F0, methodology freeze, before any calibration GPU output.** The session log records:
- this protocol's sha256;
- the hashes of evaluator v3 and its tests (§7.6);
- the hash of the reference binary and its extended gate output (§6.3);
- the generator implementations' hashes, with known-answer vectors 1–4 of `out/generator_kat.out` reproduced bit-exactly on host and device;
- the analytic table's sha256 (`out/analytic_thresholds.out`);
- the harness hash.

The predicates and the evaluator may not change after F0 except by a hashed amendment that lists every result already seen (A1 L444, retained).

**F1, calibration freeze, after the last calibration record and before any evaluation, stress or witness output.**
- `--emit-cal-table` on calibration records only (it refuses if any other record is present) gives the table {τ̂, PRED, N\*} for every cell.
- Its sha256 is logged. Every later record names it. Evaluator refusals as in A2 §5.3 apply, extended to the stress and witness sets.

---

## 5. (e) Deterministic specification

The normative reference implementation is `Q1D/trackB/scripts/generator_kat.py`. Its known-answer vectors (`out/generator_kat.out`, KAT 1–4) are part of the freeze. Every value is assembled from integer bit fields: **no floating-point operation and no math-library function is used**.

### 5.1 Counter-based hash

All arithmetic is mod 2⁶⁴; mix64 is the Q1C finalizer (Q1C `src/exactref.hpp`, `mix64`).

  H(seed, cls, mat, row, col, stream) = mix64( mix64( mix64(seed + C₁·(1 + 256·cls + 16·mat + stream)) ⊕ (row·C₃) ) ⊕ (col + C₁) )

with C₁ = 0x9E3779B97F4A7C15 and C₃ = 0xD1B54A32D192ED03. Here mat = 0 for A (row = i, col = l), mat = 1 for B (row = l, col = j) and mat = 2 for the sampler; stream < 16.

Class ids:

| Class | Id | Class | Id |
|---|---|---|---|
| `pos-d0` | 1 | `outer300-d0` | 9 |
| `sgn-d0` | 2 | `X-wide200` | 21 |
| `sgn-d8` | 3 | `X-cancel-exact` | 22 |
| `sgn-d24` | 4 | `X-cancel-deep` | 23 |
| `sgn-d52` | 5 | `X-underflow` | 24 |
| `adv-d4` | 6 | `X-subnormal-in` | 25 |
| `cancel30-d0` | 7 | `X-overflow-edge` | 26 |
| `sparse-d0` | 8 | `X-special` | 27 |
| | | sampler | 250 |

### 5.2 Entry generators

**Base entry.**
- h₀ = H(…, stream 0). Sign = h₀ ≫ 63; fraction = h₀ & (2⁵² − 1).
- Exponent: e = (H(…, stream 1) mod (2h + 1)) − h, for half-width h ∈ {0, 4, 12, 26, 100}.
- Bits = sign≪63 \| (e + 1023)≪52 \| fraction.

Class-specific rules (exact definitions in the script's `elem`):
- `adv-d4`: fraction = 2⁵² − 1 − 2·((h₀ ≫ 20) & 0x3FF); e = (H(…, 1) mod 5) − 2.
- `outer300-d0`: the sign and fraction of `sgn-d0` (class 2 streams) at the same seed. The exponent is rᵢ = (H(seed, 9, 0, i, 0, 4) mod 601) − 300 for row i of A, and cⱼ = (H(seed, 9, 1, j, 0, 4) mod 601) − 300 for column j of B. So A_outer = diag(2^r)·A_sgn and B_outer = B_sgn·diag(2^c) **bit-exactly** [CHECKED].
- `sparse-d0`:
  - Row i of A is +0 if H(seed, 8, 0, i, 0, 3) mod 64 = 0.
  - Column j of B is +0 if H(seed, 8, 1, 0, j, 3) mod 64 = 0.
  - Otherwise an entry is +0 if H(…, 2) is even, and else the base entry.
- The `X-*` classes follow the table of §2.3; the exact constants are in the script.

[CHECKED] `generator_kat.py`, 16 × 256 × 16 per class at two seeds:
- every supported entry is in the window of D3;
- every row and column spread is within its class bound;
- the bit patterns agree with the rational values;
- the outer-scaling identity holds bit-exactly;
- the cancellation identity of §5.4 holds exactly;
- the subnormal and zero patterns occur.

### 5.3 Checked-entry sets

**Exhaustive shapes** (n ≤ 1024 and the three 32 × 32 × k shapes): every entry.

**Sampled shapes** (n ∈ {4096, 8192, 16384}; every n is a multiple of 256). All draws use hᵩ = H(seed, 250, 2, q, (classid ≪ 32) \| n, stream), q = 0, 1, 2, …, keeping the first distinct values:
- **4 full rows:** i = h mod n (stream 0).
- **4 full columns:** j = h mod n (stream 1).
- **4,096 uniform entries:** (i, j) = ((h & 0xFFFFFFFF) mod n, (h ≫ 32) mod n) (stream 2).
- **Boundary set:** block row ℓ = H(seed, 250, 2, 0, (classid ≪ 32) \| n, 3) mod (n/256). Every (i, j) with 256ℓ ≤ i < 256ℓ + 256 and (i mod 256 ∈ {0, 255} or j mod 256 ∈ {0, 255}). That is 2n + 254·(2n/256) entries, i.e. b = 3.984 per n [EXACT].
  - It covers PAD_SIZE = 256 and the 32-wide scaling tiles at their 256-boundaries (G common/common.hpp:17–18).
  - For these n the padding is empty; the padding path is exercised by the exhaustively verified 32 × 32 × k shapes (m and n padded 32 → 256; k = 131073 padded to 131328).
- **Checked set** = the union. `entries_checked` is its size; for example 53,151 for `sgn-d0`, seed 1,000,000, n = 4096 (KAT 4, with the sha256 of the sorted set).

The set is a function of (class, seed, shape) only and is fixed before any output exists. It is the same for all 19 configurations, which share the family (§6.2).

### 5.4 Cancellation indices

Let h = ⌊K/2⌋. Index l < h is paired with l + h.
- **A:** A[i, l] = base(seed, cls, 0, i, l); A[i, l + h] = the same bits XOR (H(seed, cls, 0, i, l, 2) & mask).
  - mask = 2²² − 1 for `cancel30-d0`, 0 for `X-cancel-exact`, 1 for `X-cancel-deep`.
  - The flip leaves the sign and exponent unchanged.
- **B:** B[l, j] = base(seed, cls, 1, l, j); B[l + h, j] = −B[l, j], an exact sign flip.
- **Odd K** (131073): A[i, K − 1] = +0, and B[K − 1, j] = base.

Hence Cᵢⱼ = Σ_{l<h}(A[i, l] − A[i, l + h])·B[l, j] exactly [CHECKED]. Every output entry is a cancellation entry, so P L339's "cancellation block" is the whole output, and §5.3 needs no extra set.

### 5.5 Witnesses

As in §2.4 and §3.4–§3.5. The bit patterns are KAT 3, e.g. a\* for D = 24 is 0x3e7fffffffffffff.

### 5.6 ⌈log₂ρ⌉ and `max_ratio`

- The reference decides λᵢⱼ = ⌈log₂ρᵢⱼ⌉ exactly: an exact big-integer comparison of \|C − Ĉ\| with S·2^(λ−53) (Q1C §2, `ceil_log2_rho`, verified with 0/60,916 mismatches).
- λ_rec = max λᵢⱼ is recorded as an **integer** (`max_ceil_log2_rho`).
- `max_ratio` is recorded as `repr(RU(ρ_rec))`: rounded **upward** to binary64. Since 2^e is representable and RU is monotone, ⌈log₂RU(ρ)⌉ = ⌈log₂ρ⌉, so EV2's `frexp` rule decides exactly.
  - [CHECKED] V4: 0 mismatches in 20,000 values. With round-to-nearest there were 4,983 mismatches in the same set (it was concentrated near powers of two), which confirms Q1C's harness finding.
- **Saturation.** If ρ_rec > DBL_MAX (possible only for grossly wrong finite outputs), `max_ratio` = "1.7976931348623157e308" and `ratio_saturated` = 1. Every threshold is ≤ 2¹⁹, so no decision changes.

### 5.7 Zero denominators

- Sᵢⱼ = 0 implies Cᵢⱼ = 0 exactly, and every contract requires Ĉᵢⱼ ∈ {+0, −0}.
- Violations are counted in `zero_den_nonzero_err` and excluded from ρ_rec.
- The sign of a zero result is reported, never judged.
- Zero denominators arise from the zero rows and columns of `sparse-d0` and from W2.

### 5.8 Nonfinite outputs

In D_S, C is finite and \|C\| ≤ S < 2⁹⁸², so a NaN or ±∞ output violates every contract.
- Such outputs are counted in `nonfinite_out` and excluded from ρ_rec.
- A record with `nonfinite_out` > 0 violates every contract.
- In stress classes outside D_S, nonfinite outputs are compared with the IEEE expectation computed from the exact sum: ±∞ when RN(C) overflows; NaN when a NaN is present, when ∞·0 occurs, or when +∞ and −∞ terms are both present. They are reported only.

### 5.9 Subnormals

- **Inputs:** excluded from D_S (D3); they are exercised only by `X-subnormal-in` and `X-special`.
- **Outputs in D_S:** possible only through cancellation of at least 62 bits. No special rule applies:
  - ρ uses the exact S;
  - FAITH and RN(C) use the binary64 grid with gradual underflow (verified in the Q1C gate, category "subnormal");
  - ulp distances use the ordered integer image of the bit pattern, with −0 ≡ +0.
- GEMMul8's subnormal path (double rounding, flush below 2⁻¹⁰⁷⁵) adds less than 2⁻⁶⁰ to ρ in D_S (§3.1).

---

## 6. (f) Exact reference

### 6.1 The verified compiled reference

| Item | Value |
|---|---|
| Sources | `Q1C/trackB/src/exactref.hpp` (`e31ef91e…fcfab`), `src/trackb_ref.cpp` (`246267cd…a497`) |
| Binary | `build/trackb_ref` (`4c04b99b…0f896`). `SHA256SUMS` re-checked: OK. |
| Method | Exact superaccumulator of 32-bit digits; one correct rounding; exact C − Ĉ; exact ⌈log₂ρ⌉ |
| Verification (Q1C §3) | **0 mismatches in 60,916 values** against the independent `Fraction` implementation, over 1,775 cases (292 constructed edge cases, 1,483 class samples, K up to 262,144); reversed-order recomputation agreed; **9 of 9 deliberately wrong references caught** |

### 6.2 Reuse across configurations

- The exact quantities C, S and RN(C), and the per-row and per-column exponent extremes, are functions of (A, B) and the checked set only. Those are functions of (class, seed, shape).
- **One reference per family serves all 19 configurations** (18 GEMMul8 + native), streamed and compared in one pass (Q1C §6–§7).
- Repeated runs of one configuration on the same family reuse it, but only if the matrix hashes are equal.
- **Not transferred between cells:** τ̂, ρ̂, PRED, verdicts or any other accuracy result.
- Calibration and evaluation families are disjoint, so their references are never shared.
- The 19 configurations of a family see common inputs: their comparisons are paired, and a sampled-entry blind spot is shared by all 19. This is stated with every n > 1024 result.

### 6.3 Required extensions (code not written here; each must pass an extended gate before F0)

| ID | Extension | Gate additions (exact `Fraction` side as in Q1C `scripts/verify_gate.py`) |
|---|---|---|
| R1 | Integer-only generators of §5.2–5.5, replacing `gen_elem`; host and device implementations | KAT 1–4 bit-exact on both |
| R2 | Sampler of §5.3 | KAT 4 set sizes and sha256 |
| R3 | Per entry: CWG decided exactly (λ unambiguous, else \|C − Ĉ\|·(2⁵³ − K) ≤ K·2⁵³·u·S in the accumulator); FAITH (Ĉ = RN(C), or Ĉ adjacent to RN(C) with sign(Ĉ − RN(C)) = sign(C − RN(C)) ≠ 0); zero-denominator and nonfinite flags | Constructed cases at ρ just above and below K/(1 − Ku); FAITH with Ĉ ∈ {RD, RU, RN, two ulps away} and with representable C. **Negative controls:** CWG decided with T = K; FAITH decided by \|ulp distance\| ≤ 1 alone; `max_ratio` with RN instead of RU. |
| R4 | e_max and e_min per row of A and column of B (from generation, no extra pass); the E-B-IMPL bound of §7.5 | Known cases from V2 and V3 of `verify_analytic.py` |
| R5 | Output fields of §7.1 | Schema test |

The gate is expected to cost about a CPU-minute, comparable to Q1C's 10.7 CPU-s gate plus the new cases. It needs its own authorization (§9).

---

## 7. (g) Acceptance and reporting predicates

### 7.1 Record (one per family × configuration × shape; schema `atlas.pilot.b.v3`)

| Field group | Fields |
|---|---|
| Identity | `seq`, `set` ∈ {cal, eval, stress, witness}, `class`, `config` ∈ {native, fast, accurate}, `N` (null for native), `m`, `n`, `k`, `alpha` "1", `beta` "0", `seed`, `a_sha256`, `b_sha256`, `family_id` |
| Verification | `verification`, `entries_checked`, `entries_S_pos` |
| Error | `max_ceil_log2_rho` (integer, or null if every error is 0), `max_ratio` (RU string), `ratio_saturated` |
| Contract counts | `viol_FAITH`, `viol_CW2`, `viol_CWG`, `zero_den_nonzero_err`, `nonfinite_out` |
| Implementation check (§7.5) | `impl_flag`, `exact_regime_entries`, `exact_regime_mismatch` |
| Descriptive | `max_ulp`, `count_ulp0`, `relerr_F` (string) |
| Freeze | `cal_table_sha256` (every record after F1) |

### 7.2 Calibration (computed by `--emit-cal-table`; calibration records only)

For every supported cell:
- **Coverage:** exactly the 29 calibration seeds, otherwise refused.
- The table holds τ̂ (§4.3), PRED_X for X ∈ {FAITH, CW2, CWG}, the calibration witnesses (record seq of any violation) and N\*_X (§4.4).
- **No cross-class field exists** (the pooled A2 value is removed).

### 7.3 Evaluation verdicts (per cell and contract X; evaluation records only, plus the frozen table)

| Status | Condition |
|---|---|
| **FAILS** | A violating entry of X (or a zero-denominator, nonfinite or saturated violation) in **any** calibration or evaluation record of the cell. The record seqs are listed. An exact witness is definitive. |
| **PROOF-CONFLICT** | FAILS while the cell's stratum is PROVEN MEET (§3.6), or native fails CWG. This is an implementation or proof fault: stop, diagnose per A2 §3 and P §3.1, and claim nothing for that configuration until resolved. |
| **MEETS-PROVEN** | The stratum is PROVEN MEET, no violation, and E-B-IMPL is clean (§7.5) |
| **MEETS-EMPIRICAL** | Not proven, PRED_X true, and 0 violations in the 29 evaluation records. Report "per-record violation probability < 0.098 (one-sided 95%, Clopper–Pearson, 0 of 29)". |
| **NOT-ESTABLISHED** | No violation anywhere, but PRED_X false (τ̂ > T_X) and not proven. This is a negative finding for prediction; no claim either way. |
| `PREDICTION-FAILED` (flag) | PRED_X true but FAILS in evaluation. Reported; no re-selection on evaluation data. |

### 7.4 Comparison eligibility (performance; P §8.3 and the B3 timing data)

For (X, class c, shape):
- **Eligible:** native if it is MEETS-PROVEN or MEETS-EMPIRICAL; for each mode, the configuration N\*_X, if it is MEETS-PROVEN or MEETS-EMPIRICAL.
- If N\*_X FAILS, that mode has no eligible configuration for (X, c, shape). Other N with MEETS status are reported as **post-hoc** only.
- **Stratum-level comparisons** (a "for all inputs" claim) need MEETS-PROVEN on both sides. Empirical class results cannot support a for-all claim.

### 7.5 Calibration-free implementation checks

**E-B-IMPL** applies to every GEMMul8 entry with S > 0, in every set.
- Bound: B̂ᵢⱼ = 1 + (1 + u)(Qᵢ + Q′ⱼ), with Qᵢ = max(0, 2^(53 − σ(N,K) + e_max(i) − e_min(i)) − 2) (the shift-free form of Lemma A with §3.2's bound sᵢ ≥ σ − e_max). Q′ⱼ is defined the same way for columns.
- **Flag** iff 2^(λᵢⱼ − 1) ≥ B̂ᵢⱼ, i.e. ρ certainly exceeds the bound. In addition, every entry with Qᵢ = Q′ⱼ = 0 and normal C must equal RN(C) bit-exactly (`exact_regime_mismatch`).
- A flag or mismatch is a PROOF-CONFLICT (§7.3). It is never a tail event: no seeds or τ are involved.
- With owner decision O2 (exported shifts), Qᵢ uses the actual sᵢ and the exact-regime test becomes exact for every entry.

**E-B-W, witness records.**
- **W1(D):** at entry (i, 0), observed ρ ≥ 2^(52 + D − s_W) − 1 (capped at 2⁵³), with s_W from §3.4, for every (mode, N, shape).
  - Where that predicts L ≤ 0 (the exact regime), Ĉ must equal C exactly.
  - If the observation is smaller than predicted, the W1-based PROVEN FAIL entries of that (mode, N, K) are **withdrawn to OPEN** by amendment. A threshold is never relaxed.
- **W2(156):** max(ρ₀₀, ρ₀₁) ≥ 2⁵² for every GEMMul8 configuration; native exact. The all-zero rows of W2 test §5.7.

**E-B-EQ, outer-scaling equivariance** (descriptive). Per GEMMul8 record of `outer300-d0`, report the fraction of entries with Ĉ_outer = 2^(rᵢ+cⱼ)·Ĉ_sgn bit-exactly, against the `sgn-d0` record at the same seed and configuration.
- Equality is expected except where the device's float shift computation rounds differently after the exponent change (calc_sft.hpp:19), which can move a shift by one.
- This is a property test, not a contract.

### 7.6 Stress reporting

Per (stress class, configuration, shape): the same metrics, labelled "exploratory / outside the contract domain"; for `X-special`, the IEEE-expectation table.
- No stress record enters §7.2–§7.4.
- **E-B-X** refuses any calibration table or eligibility computed with a stress record present.

### 7.7 Evaluator changes required (EV2 is not edited; a v3 is needed)

1. **Schema.** Add `atlas.pilot.b.v3` (§7.1): configuration `native`, the `set` field, the new class list (§2.2–2.3), the stress range 3,000,000–3,999,999 and witness seed 0. Matrix-hash disjointness across all four sets.
2. **Exact decision.** Use the integer `max_ceil_log2_rho`, and refuse if ceil_log2(float(`max_ratio`)) differs from it (EV2 L857–860 is kept as the cross-check).
3. **Remove pooling.** EV2 `compute_tau_table` (L863–880) pools all classes per (mode, N, shape) and uses factor 4 as a pass threshold. Replace it with the per-cell τ̂ = 2^(1+λ̂), PRED and N\* table (§4.3–4.4).
4. **Coverage.** Change S_CAL_MIN = 8 (L204) to exact seed-set equality: 29 calibration and 29 evaluation seeds per (class, shape), every configuration, every shape. This includes the K-blocking evaluation of A2 §5.5.
5. **Verdicts.** Replace "violation iff ρ > τ(cell)" (L1007) with the contract statuses of §7.3, the fixed thresholds T_X (CWG decided exactly in integers), and the zero-denominator and nonfinite rules.
6. **New predicates.** E-B-IMPL, E-B-W, E-B-EQ (§7.5); E-B-ELIG (§7.4); E-B-X (§7.6).
7. **Analytic table.** Embed the log2P constants and the σ, s_W, D_meet, D_fail functions. The test suite must reproduce `out/analytic_thresholds.out` byte for byte.
8. **Freeze.** Add F0 fields (§4.5) to `freeze.json`. F1 replaces `tau_freeze` with `cal_freeze`. Every post-F1 record names the F1 hash.
9. **Tests.** Port EV2's B2 tests (T.40–T.58) and add negative controls for each change above: pooled input, RN `max_ratio`, a stress record in calibration, a missing seed, a native CWG violation, a PRED-FAILED cell and a W1 shortfall.

---

## 8. (h) Cost: measured and assumed portions

Script: `scripts/cost_projection.py` → `out/cost_projection.out`. It reads Q1C's measured rates from `Q1C/trackB/out/analysis.json` (`29d3a7ad…e531`). With Q1C's own choices it reproduces Q1C's reference term exactly (1.392 CPU-h).

### 8.1 The Q1C 3.41 CPU-h projection, split (owner §4)

| Term | CPU-h | Label |
|---|---|---|
| Reference + generation + comparison (Q1C rates × exact counts × κ_max 1.086 × m_err 1.131) | 1.392 | MEASURED rates |
| 1% permuted-order recheck | 0.014 | design factor on a MEASURED term |
| H_gpu, harness CPU during 13,122 GPU calls | 2.000 | **ASSUMED** |
| **P_hi** | **3.406 = 1.406 measured (41%) + 2.000 assumed (59%)** | |

Within the measured part, three inputs were design readings rather than measurements: b = 4, e_ev = 1, and Q1C's own generators (5 of 9 libm-based). Matrix hashing (+0.1–0.3 CPU-h, ASSUMED) and session overheads were outside P_hi.

### 8.2 This protocol

  **P_hi = R + V + H + Y**

| Term | Formula and inputs | CPU-h | Label |
|---|---|---|---|
| F | 9 supported classes × (29 + 29) + 6 stress classes × 8 + 5 witnesses = **575 families** (+ `X-special`, 8 small families at n = 256) | — | EXACT |
| R | F × Σ_shapes [MAC·t_mac(K) + GEN·t_gen + 20·entries·t_cmp] × κ_max × m_err. Per family as in Q1C, with b = 3.984; 20 = 18 GEMMul8 + 1 native + 1 faithful-direction check per entry. | **9.98** (central 6.77) | MEASURED rates × EXACT counts. Two transfers are ASSUMED: the new integer generators cost at most the measured 25.1 ns per entry, and the kernel rate transfers to the new classes (Q1C measured it to be independent of class and spread). |
| V | 0.01·R | **0.10** | design factor |
| H | 98,477 GPU calls [EXACT: 575 × 9 shapes × 19 + 152] × 0.549 CPU-s per call | **15.01** | **ASSUMED** (Q1C's 2.0 h / 13,122 calls) |
| Y | sha256 of every A and B: 3.41 TB [EXACT] ÷ 1.5 GB/s | **0.63** | **ASSUMED** rate |
| **P_hi** | | **25.72 = 10.08 measured-rate + 15.64 assumed** | |
| Central | | 22.47 | |

**Sensitivity.**

| Change | P_hi (CPU-h) |
|---|---|
| H at 0.1 CPU-s per call | 13.4 |
| H at 0.549 CPU-s per call (as assumed) | 25.7 |
| H at 2 CPU-s per call | 65.4 |
| κ = 2 | 34.2 |
| κ = 3 (G3 limit) | 43.5 |
| (q, confidence) = (0.95, 0.95), i.e. 59 + 59 seeds | 49.9 |

Each additional supported seed (all classes) adds 0.158 CPU-h at measured rates plus 0.235 CPU-h assumed.

**What this means.**
- The assumed harness term H dominates. It must be measured as harness rusage per call in the first authorized GPU session (Q1C §8.4 item 1).
- The increase over Q1C comes from protocol choices made for scientific reasons: 58 instead of 9 seeds per (class, shape), and native as a 19th configuration. It does not come from reference arithmetic.
- GPU calls: 98,477, of which 10,925 at n = 16384. This is GPU time, budgeted separately (P §3.5); it is not CPU.

---

## 9. (i) Open items and owner decisions

**Owner decisions (three):**

| ID | Decision | Default proposed | Effect |
|---|---|---|---|
| O1 | Statistical strength of calibration and evaluation: (q, confidence) = (0.90, 0.95) with 29 + 29 seeds, or (0.95, 0.95) with 59 + 59 | 29 + 29 | P_hi 25.7 vs 49.9 CPU-h; MEETS-EMPIRICAL bound 0.098 vs 0.050 |
| O2 | The harness exports GEMMul8's shift vectors (O(n) per call, copied after the call; numerics unchanged) | Yes | E-B-IMPL becomes exact for every entry instead of shift-free and conservative |
| O3 | Authorize, as CPU-only work before F0: the reference extensions R1–R5 and their gate (§6.3), evaluator v3 with tests (§7.7), and the generator rate timing | Yes | About 1–2 CPU-min. No GPU. Nothing is calibrated. |

**Open items** (no decision needed; each is resolved by work that is already part of the plan):
1. **H_gpu:** measure per-call harness CPU in the first GPU session (it is 58% of P_hi).
2. **New generator rate:** a seconds-long CPU timing under O3. It replaces the assumed upper bound.
3. **Analytic constants marked [UNVERIFIED] (§3.9):** the float log₂ slack, accurate-mode bounds ≤ 64, and line-by-line accurate-mode CRT exactness. They are confirmed or corrected by E-B-IMPL and the W records. Any correction is made by hashed amendment and moves a threshold by at most one spread unit.
4. **Theorem 2 of 2602.02549:** a verbatim check against the PDF. No verdict depends on it (§3.8).
5. **Accurate-mode outer-scaling equivariance:** not derived; measured descriptively by E-B-EQ.

---

## 10. Integrity, CPU and reproduction

**CPU used.** All runs single-threaded under `nice -n 10`; 1-minute load average 6.7–7.0 from the other project. Figures are the scripts' own rusage.

| Run | user CPU-s |
|---|---|
| `analytic_thresholds.py` (2 runs, 0.73 s each) | 1.5 |
| `verify_analytic.py` (3 full runs, 2.4 s each, + 1 short debug run ≤ 0.5 s) | 7.8 |
| `generator_kat.py` (2 runs, 0.8 s each) | 1.6 |
| `cost_projection.py` (3 runs) | 0.05 |
| Hashing and inspection commands | < 1 |
| **Total** | **≈ 11 CPU-s (0.2 CPU-min)** |

The limits were < 1 CPU-min per script and < 5 CPU-min in total. No GPU, no device query, no remote access, no installation.

**Files read, not modified:**
- `Q1D/OWNER-Q1D-AUTHORIZATION.md`
- `Q1C/trackB/TRACKB-FEASIBILITY-REPORT.md`, `out/analysis.json`, `src/exactref.hpp`
- `Q1/trackB/TRACKB-FEASIBILITY-PROPOSAL.md`
- `Q1P/PROTOCOL-AMENDMENT-2.md`, `-3.md`
- `Q0B/PROTOCOL-AMENDMENT-1.md`
- `Q0/REVISED-PROTOCOL.md`
- `Q1P/evaluator/atlas_pilot_evaluator_v2.py`
- the GEMMul8 sources cited in §3.1 (sha256 of `fast/calc_sft.hpp` 5ef4ade9…3d01, `accu/calc_sft.hpp` 3b3ff997…995f, `general/roundup.hpp` c53d90d6…3cc9, `common/table.hpp` 2d4397b7…5e59, `undo_scaling/crt_tree.hpp` e0a666ab…5f25, `undo_scaling/rescale.hpp` 01dcba15…339b, `undo_scaling/final_reduction.hpp` a6f1cd68…c1c4, `core/matmult.hpp` e2ba2539…2c30)
- the local copy of 2504.08009 (paper.txt `426fc48d…d39c`)

**Reproduction** (from the Atlas directory; deterministic except the CPU line):

```sh
cd Q1D/trackB/scripts
python3 -I analytic_thresholds.py > ../out/analytic_thresholds.out
python3 -I verify_analytic.py     > ../out/verify_analytic.out
python3 -I generator_kat.py       > ../out/generator_kat.out
cd ../../.. && python3 -I Q1D/trackB/scripts/cost_projection.py > Q1D/trackB/out/cost_projection.out
cd Q1D/trackB && sha256sum -c SHA256SUMS && sha256sum -c TRACKB-ACCURACY-PROTOCOL.sha256
```
