# Project Atlas — Track B computational-feasibility proposal

| Field | Value |
|---|---|
| Date | 2026-12-05 |
| Status | **Proposal only.** Nothing here authorizes Track B execution or any calibration workload. No GPU, device query, remote access, installation, build or timing run was used to write it. |
| Authority | `Q1/OWNER-Q1-AUTHORIZATION.md` §4 (sha256 `09eeee1b4d44152058bfef4dd8e5aac90cbc1cf7cec2651cae5f9d3855dd95fe`), cited "owner §4". |
| Builds on | `Q1P/PROTOCOL-AMENDMENT-2.md` §5 ("A2 §5", sha256 `83a73d4c…c968`); `Q0/REVISED-PROTOCOL.md` ("P L*n*", sha256 `52c7f751…8c6f`); `Q0B/PROTOCOL-AMENDMENT-1.md` §5 ("A1", sha256 `eeaa8b9e…7bca1`); the frozen evaluator `Q1P/evaluator/atlas_pilot_evaluator.py` ("EV L*n*", sha256 `ec919437…c411`); pinned GEMMul8 sources ("G *file:line*"). None was modified. |
| New files | This file and its `.sha256`; `Q1/trackB/trackB_cost_model.py` → `trackB_cost_model.out`; `Q1/trackB/trackB_fastmode_model.py` → `trackB_fastmode_model.out`. All paths are relative to the Atlas directory. |
| CPU used for this proposal | Two stdlib-only `python3 -I` scripts: 0.01 s and 3.31 s user CPU (rusage, recorded in their outputs), single-threaded. 1-minute load average on the shared host at the time: 4.5–4.8. |

Labels used throughout: **[AN]** analytical (proved here or cited, no measurement needed); **[EX]** exact count from the protocol's own formulas (script output); **[MOD]** demonstrated on the exact CPU *model* of fast-mode scaling, not on GEMMul8; **[ASSUMED]** a number that must be measured before it is used for a decision; **[MEAS]** a value measured earlier by the project.

---

## 0. Summary

| Question | Finding |
|---|---|
| How was 560–730 CPU-hours computed? | A2 §5.2: 1,296 calibration records per shape (2 modes × 9 N × 9 classes × 8 seeds), each with **its own** exact reference: n³ multiply-adds (MAC) for n ≤ 1024, (4096 + 8n)·n for n > 1024, 32·32·k for the K-blocking shapes; total **6.088·10¹² MAC** × 0.33–0.43 µs/MAC (pure-Python `Fraction` reference, research host, P L183) = **558–727 CPU-h**. Reproduced exactly [EX]. 47% is n = 16384, 23% is n = 1024. |
| What does that figure leave out? | The evaluation grid (+70–91 h), the (\|A\|\|B\|)ᵢⱼ denominator of ρ (up to ×2), Python input regeneration (+80–267 h, ASSUMED rate), and the boundary entries P L338–339 requires (+167–218 h if ≈ 4n entries, ASSUMED reading). The unoptimized method in full is about **875–2,373 CPU-h** [EX + ASSUMED rates]. |
| Largest saving | **The exact reference does not depend on mode or N** [AN]. One reference per (shape, class, seed) serves all 18 (mode, N) records: exactly ×18 fewer reference computations. The frozen evaluator already accepts this design without change (EV L897–935: seeds may be shared across cells; only calibration/evaluation overlap is refused). |
| Second saving | A compiled exact dot product (integer superaccumulator, one correct rounding) instead of `Fraction` objects. Expected 2–20 ns/MAC **[ASSUMED]** against 330–430 ns/MAC [MEAS]. |
| Optimized projection | 4.9·10¹¹ exact MAC + 6.0·10¹⁰ generated entries + 2.4·10⁹ comparisons [EX] → **0.35–6.0 CPU-h** (×2 contention: 0.7–12 CPU-h), plus ≤ 2 CPU-h [ASSUMED] of harness CPU during the 13,122 GPU calls. **Every rate is ASSUMED until the experiment below measures it.** The same plan with the Python reference would be 135–271 CPU-h, so **compiled reference arithmetic is necessary**, not optional. |
| Break-even | The optimized plan reaches 100 CPU-h only if the exact reference costs **≥ 290 ns per MAC** (with a ×2 contention factor) or ≥ 582 ns (without). |
| Analytical bounds (item 1) | They **cannot replace τ calibration as defined**: for fast mode no finite τ holds over the finite-FP64 contract domain (explicit input with ρ = 2⁵³ for every N = 12–20, [AN]+[MOD]); the published accurate-mode bound (Uchino, Ozaki, Imamura 2026) is scaled by row and column sums, not by (\|A\|\|B\|)ᵢⱼ, and assumes k ≤ 2¹⁷. They **can** add a calibration-free, non-statistical implementation check on every verified entry, and predict which cells will have vacuous τ. |
| Equivalent configurations (item 2) | No two (mode, N, shape) cells are provably equivalent for τ [AN]. Provable invariances (outer power-of-two row/column scaling) reduce nothing in cost but show that part of the wide-exponent class tests nothing (§3). |
| Proposed experiment | Single-threaded, `nice`d, CPU time by rusage, canary-based contention factor; **≈ 4 CPU-min planned, hard cap 30 CPU-min** including development runs (§8). |
| Decision rule | Projected optimized calibration + evaluation **P_hi ≥ 100 CPU-h → recommend archive**; 25 ≤ P_hi < 100 → report, execution only with an explicit owner CPU budget; P_hi < 25 → Track B execution may be proposed with P_hi as its budget (§9). |

---

## 1. The 560–730 CPU-hour estimate, reproduced and completed

`trackB_cost_model.out` Part A recomputes A2 §5.2 from its stated formula:

| Shape | MAC per record | × 1,296 records |
|---|---|---|
| 256³ | 1.68·10⁷ | 2.17·10¹⁰ |
| 512³ | 1.34·10⁸ | 1.74·10¹¹ |
| 1024³ (exhaustive) | 1.07·10⁹ | 1.39·10¹² |
| 4096 (sampled) | 1.51·10⁸ | 1.96·10¹¹ |
| 8192 (sampled) | 5.70·10⁸ | 7.39·10¹¹ |
| 16384 (sampled) | 2.21·10⁹ | 2.87·10¹² |
| 32×32×{131072, 131073, 262144} | 5.37·10⁸ (sum) | 6.96·10¹¹ |
| **Total** | | **6.088·10¹²** → 558–727 CPU-h at 0.33–0.43 µs |

The rate is from `A2A/evidence/calibrate_reference_cost.out` [MEAS, research host]: Python `Fraction`/big-integer exact dot products, one correct rounding. Part B lists what the formula omits (same unoptimized method):

1. **Evaluation grid.** P §8.2 runs 2 × 9 × 6 × 9 = 972 square records plus the 486 K-blocking evaluation records of A2 §5.5. With one evaluation seed each (P does not fix a number), that is 7.6·10¹¹ MAC = 70–91 CPU-h.
2. **The denominator** (\|A\|\|B\|)ᵢⱼ of ρ needs another K-term sum per checked entry: up to ×2 if computed with the same exact method.
3. **Input regeneration.** References regenerate inputs from the counter-based generator (P L183). A full row of C needs all of B and a full column needs all of A, so every sampled record regenerates 2n² entries. At an ASSUMED 0.3–1.0 µs per entry in Python: 80–267 CPU-h.
4. **Boundary entries.** P L338–339 also requires "every entry on the 256-element padding and tile boundaries in one block row" and the cancellation block. The A2 formula has neither. Read as about 4n entries per sampled record (ASSUMED interpretation), they add 1.8·10¹² MAC = 167–218 CPU-h. This term is larger than the 4096 uniform samples and should be fixed precisely in any amendment.

Total for the unoptimized method: **about 875–2,373 CPU-h**. The owner was right not to authorize it, and the shortfall in the estimate is a reason to measure rather than extrapolate.

---

## 2. Item 1 — Analytical error bounds

### 2.1 What GEMMul8 computes (fast mode, from source) [AN]

- Row shift sᵢ = ⌊log₂P − ½·log₂‖A(i,:)‖₂²⌋ (G `src/oz2/scaling/fast/calc_sft.hpp:13–21`, squared norm summed with round-up FMAs, `template_math.hpp:61`).
- Column shifts tⱼ: same rule on the columns of B.
- log₂P = ⌊log₂(M−1)/2 − ½⌋ with M = ∏ moduli (`table.hpp:288`). This gives P² ≤ (M−1)/2, so by Cauchy–Schwarz \|A′B′\|ᵢⱼ ≤ P² and the CRT recovery of A′B′ is exact (checked for N = 12–20 in `trackB_fastmode_model.out` M1).
- A′ = trunc(2^sᵢ·A), rounding toward zero (`general/roundup.hpp:6–14`); B′ likewise.
- Write 2^sᵢ aᵢₖ = A′ᵢₖ + αᵢₖ with 0 ≤ \|αᵢₖ\| < 1, \|αᵢₖ\|·2^−sᵢ ≤ \|aᵢₖ\| and sign(αᵢₖ) = sign(aᵢₖ); βₖⱼ likewise for B. Then, exactly:

  2^(sᵢ+tⱼ)·Cᵢⱼ = (A′B′)ᵢⱼ + Σₖ (αᵢₖB′ₖⱼ + A′ᵢₖβₖⱼ + αᵢₖβₖⱼ).

- With ãᵢₖ = min(2^−sᵢ, \|aᵢₖ\|) and b̃ₖⱼ = min(2^−tⱼ, \|bₖⱼ\|):

  **\|Ĉᵢⱼ − Cᵢⱼ\| ≤ Tᵢⱼ + u(\|Cᵢⱼ\| + Tᵢⱼ) + Rᵢⱼ,  Tᵢⱼ = Σₖ (ãᵢₖ\|bₖⱼ\| + \|aᵢₖ\|b̃ₖⱼ + ãᵢₖb̃ₖⱼ)**

  Here u(…) is one final rounding in the normal range. Rᵢⱼ is the error of the pseudo-double-double CRT reconstruction; it is bounded in Uchino, Ozaki and Imamura (2026), Theorem 2 remainder terms, and is O(u²) relative to the scaled product.
- In ρ units, ρᵢⱼ ≤ (Tᵢⱼ + u(\|Cᵢⱼ\| + Tᵢⱼ) + Rᵢⱼ)/(u·(\|A\|\|B\|)ᵢⱼ). The bound can be computed per entry from A, B and the shifts in O(K) operations, the same order as the reference itself.

### 2.2 Accurate mode [cited]

Uchino, Ozaki and Imamura, *Error Analysis of Matrix Multiplication Emulation Using Ozaki-II Scheme* (2026, arXiv:2602.02549), give a rigorous elementwise bound for the accurate (INT8-bound) scaling. Their Theorem 2, eq. (21) and its simplified form (26), as read from the paper's HTML version on 2026-12-05 (to be re-verified verbatim before any amendment cites it), is:

\|AB − C_b\| ≤ t\|A\|v(2^β′)ᵀ + t·2^α′vᵀ\|B\| + (k + r_b)t²·2^α′(2^β′)ᵀ,  t = 1/√(2⁵(𝒫−1)).

Its assumptions are pairwise coprime moduli ≤ 256, 2 ≤ N ≤ 49, **k ≤ 2¹⁷**, nonzero rows and columns, truncation, and double-double reconstruction. The paper analyses the accurate mode only.

### 2.3 Can a bound replace τ calibration? No, as τ is defined. [AN]+[MOD]

- **Fast mode has no finite a-priori τ over the contract domain** (finite FP64 inputs, α = 1, β = 0). Take a = [1, 2⁻⁸⁰] and b = [2⁻⁸⁰, 1]ᵀ. Both norms are ≈ 1, so the shifts are ⌊log₂P⌋ ∈ {46, …, 77} for N = 12–20, and 2⁻⁸⁰·2^s truncates to 0. Then A′B′ = 0, Ĉ = 0, C = 2⁻⁷⁹ = (\|A\|\|B\|), and **ρ = 2⁵³** (total loss) for every N (`trackB_fastmode_model.out` M2). The device's ±1 shift rounding cannot change this, because the margin is ≥ 3 bits. Any contract of the form ρ ≤ τ < 2⁵³ is violated by some contract-domain input. The calibrated τ is therefore a property of the **input-class distribution**, not of the method, which A2 §5.4 already concedes ("no distribution-free guarantee").
- **Accurate mode.** The published bound is scaled by row sums (\|A\|v) and column sums (vᵀ\|B\|), not by (\|A\|\|B\|)ᵢⱼ, so it gives no finite bound on ρ either: the ratio of row-sum scale to (\|A\|\|B\|)ᵢⱼ is unbounded. Whether the accurate mode actually loses all digits on such inputs is **not derived here**. A candidate input is A = [[1, ε],[0, 1]], B = [[0, 1],[1, 0]] with ε ≪ 2^−log₂P. Entry (1,1) has (\|A\|\|B\|) = ε while row 1's and column 1's largest products are 1. A one-call GPU probe would settle it, but that is outside this proposal's authority.
- **K-blocking shapes** (k ≥ 131073) are outside the published accurate-mode theorem (k ≤ 2¹⁷), so calibration there is not replaceable even in principle.

### 2.4 What the bounds do give

1. **A non-statistical implementation check at no extra asymptotic cost.** On every verified entry, require \|Ĉᵢⱼ − Cᵢⱼ\| ≤ Bᵢⱼ, the bound of §2.1 or §2.2 evaluated with conservative shifts (s − 1 covers the device's ±1 rounding; Tᵢⱼ is monotone in 2^−s).
   - A violation is a certain implementation fault, not a tail event. It needs no τ, no seeds and no freezing.
   - For fast mode, the shifts can be recomputed on the CPU from one row or column norm each.
   - For accurate mode, recomputing α′ for row i needs that row of the INT8 bound product (n·k integer MAC). This is affordable for full rows, columns and exhaustive shapes, but not for 4,096 scattered entries, unless the harness exports GEMMul8's shift vectors (an O(n) output; owner decision).
2. **Tightness, compared with calibration** [MOD, `trackB_fastmode_model.out` M4, 3 × K × 3 outputs, K = 256–4096]:

| Input | bound / observed max ρ |
|---|---|
| nonnegative uniform | 1.35–2.0 |
| adversarial "just below a power of two" | 1.0–2.4 |
| φ = 4 | 3.8–8.2 |
| signed normal | 4.9–35, growing with K (random-sign cancellation of truncation errors, ≈ √K) |

   Calibration's τ = 2^⌈log₂(4ρ_max)⌉ already sits 2–3 bits above ρ_max. So for the nonnegative and adversarial classes the rigorous bound is **as tight as the calibrated τ**, and for signed classes it is 1–3 bits looser at these K.
3. **Pre-computable outcomes.** Model check M3 shows that inner (k-direction) power-of-two dispersion of ±40 bits already drives ρ to 2⁵² (N = 12, 16). The wide-exponent class ("mixed magnitudes within a row", P L352) and the pooling rule (A2 §5.4) therefore make the fast-mode τ ≈ 2⁵³–2⁵⁵ for every N. That is a vacuous contract, predictable before any computation. **This is a scientific design issue for the owner, not a cost issue.** Options: keep pooling and report that the fast-mode contract is vacuous; or report τ per class as well (the per-class maxima are already recorded, A2 §5.4).
4. **Optional contract reform (owner decision, not proposed as default).** Replace "ρ ≤ frozen τ" with "every verified entry satisfies the published bound", with ρ reported descriptively. This removes calibration entirely: only the evaluation families remain, about 1/9 of the optimized cost below. It answers a different question (does the implementation meet its theory, rather than what accuracy it attains), so it is listed for completeness only.

---

## 3. Item 2 — Reusable calibration across demonstrably equivalent configurations

| Candidate equivalence | Status | Proof obligation | Consequence |
|---|---|---|---|
| **Outer power-of-two scaling**: A → D₁A, B → BD₂ with D₁, D₂ diagonal powers of two | **Holds for fast mode** [AN]; shown on the model [MOD M3, 2^±300 scalings, Ĉ scales exactly, ρ identical] | (a) Every squared-norm partial sum scales exactly: no overflow, underflow or subnormal squares. (b) `calc_sft` uses ilogb of the norm plus log₂ of the mantissa in [1, 2) (`calc_sft.hpp:15–20`), so the shift moves by exactly −log₂d. (c) `rescale.hpp` multiplies by powers of two with one (or, for subnormals, two) roundings and is equivariant in the normal range. (d) Accurate mode: the same chain through `accu/find_max.hpp` and `accu/calc_sft.hpp` is **not yet checked**. | ρ is invariant, so the "row and column scalings spanning 2^±300" part of the wide-exponent class tests only over/underflow edges. Only inner (k-direction) dispersion matters for accuracy. No cost saving: classes are pooled, not separately calibrated. |
| Sign symmetry A → −A | Plausible | trunc is odd; CRT symmetric representation; reconstruction sign-symmetric | None |
| Row permutation of A / column permutation of B | Holds in exact arithmetic (shifts are per row or column) | Device reduction order is per row, unaffected | None |
| Inner permutation (k) | **Does not hold exactly**: round-up norm sums are order-dependent, so a shift can move by 1 | — | — |
| Across N | **Not equivalent**: P differs, so the shifts differ (M1: P·u from 2^−6.1 to 2^+24.2) | — | — |
| Across shape (K) | **Not equivalent**: shift falls by about ½log₂K (A2 §5.1); different code path above k = 2¹⁷ (G `core/matmult.hpp:24, 39–41`) | — | — |
| Across modes | Not equivalent (different shift rules) | — | — |
| Monotonicity in N (calibrate a few N and bound the rest) | **Not provable** for observed ρ: truncation errors of a given input are not monotone in the shift. The *bound* Bᵢⱼ is monotone, but pooled cells with the wide-exponent class never fall below the τ = 1 floor. | — | — |

**Conclusion [AN]:** none of the 162 calibration cells (2 × 9 × 9 shapes) can be merged with another without a new, unproven assumption. What *can* be shared is the input families and their exact references (§4). That sharing involves no equivalence assumption at all, because the reference is a function of (A, B) only.

---

## 4. Item 3 — Exact-reference caching and eliminating redundant calculation

| Measure | Guarantee preserved | What changes | Saving |
|---|---|---|---|
| **R1. One input family per (shape, class, seed), used by all 18 (mode, N) cells** | Per cell: still ≥ 8 distinct calibration seeds per (cell, class) (A2 §5.2), disjoint seed ranges and matrices for evaluation (A2 §5.3), freezing order unchanged. Each cell's τ is computed from the same number of records drawn from the same distribution. | The 18 cells see **common** inputs (common random numbers): cell-to-cell comparisons become paired and lower-variance; one hard matrix affects all cells together, which biases no individual τ. **The frozen evaluator accepts this unchanged**: duplicates are keyed by (cell, class, seed) (EV L921–926), coverage counts seeds per (cell, class) (EV L928–935), and matrix-hash overlap is refused only between calibration and evaluation (EV L901–904). | **×18** on reference MAC, generation and \|A\|\|B\| |
| **R2. Sample index set a function of (shape, class, seed) only**, drawn before any output is seen | Per-record detection power unchanged: s uniform samples miss a fault fraction f with probability (1−f)^s (P §4.5); full rows, columns, boundaries and cancellation block unchanged | Misses are correlated across the 18 cells (same positions). This is stated with every n > 1024 result, alongside P L341. | Needed for R1 |
| **R3. Streaming instead of caching**: per family, generate A and B once on the device, run all 18 (mode, N) calls on the resident inputs, stream the checked entries of the 18 outputs to the host, compute each reference entry once and compare it 18 times | Identical records | No disk cache needed. Host memory is ≤ 18 × 1,048,576 × 8 B = 151 MB at n = 1024 exhaustive and 18 × 135k × 8 B ≈ 19 MB at n = 16384, well within the ≥ 3 GiB MemAvailable rule (P §3.5). Optional: a sha256-indexed cache of exact references (≈ 24 B per entry as a certified 3-term expansion, about 3.2 GB for all 81 families) if references must survive a session break or a library update. | — |
| **R4. Fused generation**: stream B column by column; each generated column j serves every checked entry in column j (4 full rows, uniform samples, boundary entries); A likewise for the 4 full columns | Same values (counter-based generator, P L183) | Generation is exactly 2n² entries per sampled family and memory is O(n × rows) | Avoids regenerating B per row |
| **R5. \|A\|\|B\| in the same pass** | Exact, or certified (§6) | Shares the term decomposition with C | c_w ≈ 1.1–2 instead of 2 [ASSUMED] |
| **R6. Optional: nested shapes.** If the generator is index-based and independent of n, the n = 256 and 512 matrices are leading blocks of the n = 1024 ones, and C_n(i,j) is a **prefix** of the exact K-sum, so snapshots of one superaccumulator at k = 256, 512, 1024 give all three references. | Exact | Shapes become correlated; the cancellation class (B = [X; −X]) is not prefix-nested and would need its own design | ≤ 15–25%; **not counted** in §7 |
| **Rejected: fewer seeds, fewer rows or columns, or smaller samples** | — | Would weaken A2 §5.2 and P §8.2 | — |

Work per family over all 9 shapes [EX]:
- 4.70·10⁹ MAC (6.11·10⁹ with ≈ 4n boundary entries per sampled shape);
- 7.41·10⁸ generated entries;
- 1.62·10⁶ checked entries, each compared against 18 outputs.

There are 72 calibration families (9 classes × 8 seeds) and 9 evaluation families (one evaluation seed per (shape, class); more seeds scale linearly).

---

## 5. Item 4 — Compiled and optimized reference arithmetic

**What the reference must deliver per checked entry:**
- Cᵢⱼ exactly, or at least the exact sign and a certified value of Ĉᵢⱼ − Cᵢⱼ, to decide ρ > τ.
- RN(Cᵢⱼ), for the ulp metric of P §8.2.
- (\|A\|\|B\|)ᵢⱼ to enough relative accuracy that, combined with the above, the ρ > τ decision is certain.

Every product aᵢₖbₖⱼ of two doubles is exactly m·2^e, with m a ≤ 106-bit integer and e ∈ [−2148, 2046]. So Cᵢⱼ is a finite binary fraction and **one exact accumulation plus one correct rounding** suffices. The Python reference does exactly this with arbitrary-precision integers (`A2A/scripts/calibrate_reference_cost.py`), at 330–430 ns per MAC.

**Proposed primary kernel K-SA (exact, condition-independent):**
- **Per term:**
  - extract integer significands and exponents from the bit patterns;
  - one 64×64→128-bit multiply;
  - add the 106-bit product at bit offset e − e_min into a fixed-point superaccumulator of 32-bit digits held in 64-bit words, which defers carries.
- **Basis.** This is the "small superaccumulator" design of Neal (2015, arXiv:1505.05571: 67 chunks of 64 bits with 32-bit overlap, exact summation with correct rounding). It follows Kulisch's exact dot product (Kulisch, *Computer Arithmetic and Validity*, 2nd ed., 2013); a multi-core implementation of the same idea is Collange, Defour, Graillat and Iakymchuk, *Parallel Computing* 49 (2015) 83–97.
- **No carry normalization during the sum.** Each digit receives < 2³² per addition and has 2³¹ additions of headroom. All K here are ≤ 2¹⁸, so the only normalization is the final one.
- **Exact difference.** Append −Ĉᵢⱼ (also m·2^e) as one more term and round once. The result is RN(C − Ĉ), with the exact sign and relative error ≤ 2⁻⁵³, and the comparison with τ·u·(\|A\|\|B\|)ᵢⱼ (τ a power of two) is decided by monotonicity of RN except at exact ties. On a tie, compare the exact accumulators. One accumulator therefore serves the 18 outputs (copy, add −Ĉ, round).
- **\|A\|\|B\|.** A second accumulator with \|m\|. All terms are nonnegative, so a plain double accumulation with the a-priori bound γ_K (Higham, *Accuracy and Stability of Numerical Algorithms*, 2nd ed., 2002, §3.1) is enough, with exact fallback when the decision lies within that band.
- **Operation count per term [AN]:** about 2 × 6 integer operations to unpack, 1 wide multiply, about 4 for the offset and digit index, about 8 shifts and masks to split 106 bits over ≤ 5 digits, and ≤ 5 load-add-stores into an array of ≤ 1 KB that stays in L1. That is **≈ 35–45 simple integer operations per MAC**, with no data-dependent branches except the zero test.
- **Throughput.** On a current 4–5 GHz core with 3–4 IPC that is **≈ 2–5 ns/MAC [ASSUMED]**; the pessimistic case allows 20 ns.
- **Per-entry setup.** Clear and final normalize-and-round cost O(70–140) operations per entry. That is negligible against K ≥ 256 terms, except for the 4096-entry sample at large n, where it is still under 1%.

**Optional fast kernel K-D2 (certified, falls back to K-SA):**
- **Method.** Dot2 of Ogita, Rump and Oishi (*SIAM J. Sci. Comput.* 26(6), 2005): TwoProduct via FMA, then cascaded TwoSum. It vectorizes (SIMD) at about 10 flops per term.
- **Certified band.** Keep the unevaluated result p + σ, for which \|p + σ − Cᵢⱼ\| ≤ γ²_{2K}·(\|A\|\|B\|)ᵢⱼ. This bands ρ to ±(2K)²u: ≤ 2⁻¹⁵ even at K = 2¹⁸, far below τ's one-bit granularity.
- **Preconditions.** TwoProduct is error-free only without underflow (Boldo and Muller, *IEEE Trans. Comput.* 60(2), 2011). Every dot product must therefore pass a no-underflow, no-overflow test before K-D2 is used; the subnormal-output class and parts of the wide-exponent class will fall back.
- **Fallback.** If the decision or RN(C) lies inside the band (RN(lo) ≠ RN(hi)), recompute with K-SA.
- **Guarantee.** Outputs are identical to the exact reference by construction. Only speed depends on the fallback fraction, which the experiment measures.
- **Status.** This is an optimization only. The break-even (§7) does not need it.

**Not proposed as the reference:**
- **CPU Ozaki-II.** Kouya (2026, arXiv:2609.27831) reports results "within 1 ulp" of an MPFR reference: not exact, so not a reference.
- **Error-free Ozaki-I splitting** (Ozaki, Ogita, Oishi, Rump, *Numer. Algorithms* 59, 2012) is exact. It could compute *full* references at n ≤ 1024 through a BLAS GEMM for narrow-exponent classes, but its slice count grows with the exponent span (wide-exponent class) and it needs a BLAS this project has not qualified. Keep in reserve.

**Correctness of the compiled reference (the reference must be qualified, not trusted):**
1. **Gate.** Results must be bit-identical (RN(C), sign and RN of C − Ĉ) to the independent Python `Fraction` reference on a validation set that spans all 9 classes. It must also include constructed cases:
   - exact zero;
   - exact ties to even;
   - subnormal results;
   - sums whose exact value needs > 1,000 bits;
   - K up to 262,144.
2. **Known-answer vectors** of integer-valued products (the Q1 FX-style exact cases).
3. **In production,** a 1% sample of dot products is recomputed in a permuted term order. The exact sum is order-independent, so any mismatch is a reference fault and stops the run.

Precedent: the Q1 harness already uses a compiled TwoProduct/double-double reference with a stated error bound (`Q1P/src/atlas_core.hpp` L390–435); K-SA is the exact version of the same idea.

---

## 6. Item 5 — Alternative verification methods, with characterized guarantees

| Method | Guarantee | Cannot do | Cost | Proposal |
|---|---|---|---|---|
| **Exhaustive exact** (K-SA) | Every entry, exact decision | — | n·m·k MAC | Keep for n ≤ 1024 and K-blocking (P L335, EV L841–847) |
| **Certified enclosure + exact fallback** (K-D2 → K-SA) | Identical decisions and metrics to exact (RN monotone; enclosure contains C; fallback on ambiguity or underflow) | — | Faster per term; fallback fraction to be measured | Optional speed-up |
| **Interval / verified matrix product** (midpoint-radius with directed rounding; Rump, *Acta Numerica* 19, 2010) | Rigorous enclosure | Radius ≈ γ_K(\|A\|\|B\|)ᵢⱼ, i.e. ρ uncertain by ≈ K units: cannot decide τ ∈ {1, 2, 4, …} | n³ in fast BLAS | **Rejected** as the B2 reference |
| **Random-projection check** (Freivalds 1977 form, Ĉr vs A(Br), r Rademacher, computed exactly) | **No false alarms** under the contract: if \|Eᵢⱼ\| ≤ τu(\|A\|\|B\|)ᵢⱼ for all j, then \|(Er)ᵢ\| ≤ τu(\|A\|\|B\|𝟙)ᵢ deterministically. **Detection:** any entry with \|Eᵢⱼ\| > τu(\|A\|\|B\|𝟙)ᵢ is flagged with probability ≥ 1 − 2^−v over v vectors [AN: given the rest of the row S, one of r_j = ±1 gives \|Eᵢⱼr_j + S\| ≥ \|Eᵢⱼ\|]. Covers **every** row. | Violations below the row-sum scale (≈ n× the per-entry threshold for dense rows); cannot localize; no ulp metric. P §4.5 already notes it does not apply to elementwise FP contracts as an exactness test. | ≈ (2 + L)·n² exact MAC per vector (L = terms of the exact Br expansion) | **Optional addition** at n > 1024: it narrows "single isolated failures outside the sample cannot be excluded" (P L341) to "isolated failures smaller than about n× the threshold". About 3–4 full rows' cost per vector. |
| **Seeded sampling** (P L335–340) | Miss probability (1−f)^s for a fault fraction f (s = 4096: f ≥ 0.1% found with p ≥ 98.3%); structured samples for row, column and tile faults | Isolated faults outside the sample | (4096 + 8n + boundary)·n MAC | Keep as is |
| **Analytic per-entry bound** (§2.4.1) | Certain detection of any entry beyond the theoretical bound | Not the τ contract | O(K) per entry, shared pass | Add (no calibration needed) |

---

## 7. Item 6 — CPU-hour projection under the optimized methodology

**Formulas [EX]** (from `trackB_cost_model.out` Parts C and D):

- F = F_cal + F_ev = 9·8 + 9·e_ev families (e_ev = evaluation seeds per (shape, class); default 1) = 81.
- MAC_opt = F · Σ_shapes W(shape), with W(n) = n³ (n ≤ 1024), (4096 + 8n + b·n)·n (n > 1024), and 32·32·k (K-blocking). With b = 4 [ASSUMED reading of P L338–339]: **4.95·10¹¹** (b = 0: 3.81·10¹¹).
- GEN_opt = F · Σ 2·(rows × cols of A and B) = **6.00·10¹⁰** entries.
- CMP_opt = F · 18 · Σ entries_checked = **2.36·10⁹** comparisons.
- **CPU-h = κ · [MAC_opt·c_w·t_mac + GEN_opt·t_gen + CMP_opt·t_cmp] / 3600 + H_gpu + V**, where:
  - κ is the contention factor (§8);
  - H_gpu is the harness CPU during the 13,122 GPU calls (11,664 calibration + 972 + 486 evaluation);
  - V is the validation overhead (gate plus the 1% production recheck: ≤ 1.01·the reference term).

| Scenario | t_mac | c_w | t_gen | t_cmp | CPU-h (κ = 1) | κ = 2 |
|---|---|---|---|---|---|---|
| optimistic | 2 ns | 1.10 | 2 ns | 20 ns | 0.35 | 0.70 |
| central | 5 ns | 1.25 | 5 ns | 50 ns | 0.97 | 1.95 |
| pessimistic | 20 ns | 2.00 | 20 ns | 200 ns | 5.96 | 11.9 |
| Python reference with R1–R5 | 430 ns | 2.00 | 1 µs | 1 µs | 135.5 | 271 |

All t_* values and κ are **[ASSUMED]**; only the Python t_mac is [MEAS] (research host, not yet this host).
- **H_gpu ≤ 2 CPU-h [ASSUMED]**. It is bounded by the total GPU wall time if the runtime busy-waits on synchronization; to be measured as harness rusage per call in the B-P pilot or taken from Q1 evidence.
- **Projected optimized total: about 0.4–14 CPU-h**, central about 2–4 CPU-h including H_gpu.
- **Break-even [EX]:** 100 CPU-h is reached only at t_mac ≥ 290 ns (κ = 2, central other terms) or ≥ 582 ns (κ = 1), i.e. a compiled kernel 15–60× slower than the pessimistic assumption.
- **Not CPU work, unchanged by this proposal:** the GPU time for the 13,122 GEMMul8 calls, which is separately budgeted under P §3.5.

---

## 8. Proposed small, discriminating CPU feasibility experiment (not run; needs authorization)

**Purpose:** replace every [ASSUMED] rate in §7 by a measured one on the host that would run Track B verification. Also establish that the compiled reference is exact (gate) and that cost is linear in K (scaling). The experiment discriminates because the decision boundary (≥ 290 ns/MAC) is two orders of magnitude from the expected value: a single measured t_mac settles it unless the kernel is pathologically slow, in which case the archive recommendation follows.

**Artifacts to write first (code only, about 600 lines):**
- `Q1/trackB/exp/refkernel.c`: K-SA, K-D2 and the counter-based generators, standard library and libm only. Integer exact path, `-O2 -ffp-contract=off`; the FP path uses explicit `fma()`.
- `Q1/trackB/exp/run_feasibility.py`: driver, stdlib only, `python3 -I`.
- Both hashed before the first measurement. Compiled once with the system C compiler. No installs, nothing from the GPU SDK or build trees, no GPU device opened (the driver refuses to start if the environment names a GPU device).

**Shared-host protocol:**
- Single-threaded only, under `nice -n 10`, which lowers priority without changing CPU-time accounting.
- **Start condition:** 1-minute load average ≤ 0.75 × logical CPUs, recorded. Otherwise wait, and give up after 3 tries in a day, reporting "not run: host busy".
- Each block runs as a child process. Record user + sys CPU from `getrusage(RUSAGE_CHILDREN)` deltas, plus wall time, voluntary and involuntary context switches, `/proc/loadavg` before and after, and (read-only, if readable) the core's current frequency.
- **Rates use CPU time, never wall time.**
- **Contention canary:** a fixed 0.25 s integer loop runs before and after every block. κ_block = canary CPU time / minimum canary CPU time of the session; κ_max = max over blocks. Measurements whose κ_block > 1.5 are repeated once.
- **Caps:** 30 CPU-min cumulative across all blocks, including development and test runs (abort and report on reaching it); per-block `ulimit -t 120`.
- Optional, only with explicit permission: a 2- and 4-thread replay of M2 (10 s each) to detect memory-bandwidth contention. Not needed for CPU-hours if the single-thread κ is applied.

| ID | Measurement | Sizes / repetitions | CPU budget | Feeds |
|---|---|---|---|---|
| E0 | Build + hash | — | ≈ 10 s | integrity |
| E1 | **Gate:** K-SA and K-D2 vs Python `Fraction` reference, bit-identical RN(C), sign(C − Ĉ) and RN(C − Ĉ) (Ĉ = a perturbed copy) | 9 classes × 64 dots × K ∈ {256, 4096} + the constructed cases of §5 (zero, ties, subnormal, > 1,000-bit exact sums, K = 262,144) | ≈ 30 s | G1 |
| E2 | Exact-dot throughput t_mac(class, K) for K-SA and K-D2 (incl. K-D2 fallback fraction) | 9 classes × K ∈ {1024, 16384, 131072} × 5 reps × ≥ 0.5 s | ≈ 135 s | t_mac, c_w, G2 |
| E3 | Generator throughput t_gen(class) | 9 classes × 5 reps × 0.2 s | ≈ 9 s | t_gen |
| E4 | **End-to-end sampled kernel** (fused streaming of B; 4 full rows, uniform samples, boundary entries, \|A\|\|B\|, 18 comparisons) at n = 16384, restricted to 1,024 of the columns | 3 classes (normal, cancellation, wide-exponent) × 3 reps | ≈ 18 s | t_cmp, model check G2 |
| E5 | End-to-end exhaustive n = 256 and K-blocking 32×32×131073 | 3 classes × 3 reps | ≈ 14 s | model check G2 |
| E6 | Python `Fraction` reference on this host (P L183 recalibration), same script as `A2A/scripts/calibrate_reference_cost.py` | narrow and wide exponents × K ∈ {256, 4096} × 5 reps | ≈ 20 s | fallback t_mac if G1 fails |
| — | canaries | ≈ 40 × 0.25 s | ≈ 10 s | κ |
| **Total** | | | **≈ 4 CPU-min planned; cap 30 CPU-min** | |

**How each measurement feeds §7:**
- t_mac = class-mean over the 9 classes of the per-class maximum over K of the median over repetitions. Each class is exactly 1/9 of the work, so this is the work-weighted rate, made conservative in K.
- c_w = (time with \|A\|\|B\| and 18 comparisons) / (time without), from E4 and E5.
- t_gen from E3; t_cmp from E4.
- κ = κ_max.
- **Linearity:** if t_mac at K = 131072 is within 1.5× of K = 1024 for every class, and E4/E5 times are within 1.5× of the model, use the per-MAC model. Otherwise project with the E4 rate for sampled shapes and the E5 rate for exhaustive and K-blocking shapes directly.
- The output is one JSON file plus a text summary with all raw rusage records, the start-condition log and the sha256 of every artifact.

---

## 9. Decision rule (explicit predicates; to be frozen with the experiment script's hash before any measurement)

**Definitions.**
- P_hi = κ_max · [MAC_opt·c_w·t_mac + GEN_opt·t_gen + CMP_opt·t_cmp]/3600 + H_gpu + V, with the measured conservative rates of §8, b = 4 boundary entries per n, e_ev = 1, and H_gpu = 2 CPU-h unless measured.
- X = **100 CPU-h**. This reads the owner's "hundreds of CPU-hours" at its lowest end, leaving a factor ≥ 2 of margin for model error below 200. Under the central projection the outcome is the same for X = 100 or 200.

**Predicates.**
- **G1 (reference exactness)**: zero mismatches in E1. If G1 fails and is not fixed within the 30 CPU-min cap, the compiled methods are unavailable. Then P_hi is recomputed with E6's Python rate and R1–R5, which on current figures is ≈ 135–271 CPU-h → archive.
- **G2 (scaling validity)**: the linearity checks of §8. If they fail, use the end-to-end rates; the decision still follows from P_hi.
- **G3 (contention)**: κ_max ≤ 3. If not, repeat on another day (at most twice); if it persists, use the measured κ_max (more conservative), not a cleaned value.

| Condition | Recommendation |
|---|---|
| **P_hi ≥ 100 CPU-h** | **Recommend archiving Track B** (owner §4: "hundreds of CPU-hours"). Tracks A and C are unaffected (owner §4, last paragraph). |
| 25 ≤ P_hi < 100 | Report. Track B execution may be proposed only with an explicit owner CPU-hour budget. |
| P_hi < 25 | A Track B execution proposal (still requiring authorization) may follow, with P_hi as its CPU budget. If spending reaches 1.5 × P_hi, the run stops and reports: a budget stop, not a correctness relaxation; unfinished cells are reported as not run. |

None of these predicates touches τ, the seed counts, the sample design or the exhaustive requirements: correctness is not weakened to meet a budget.

---

## 10. Register: analytical, assumed, to be measured

| Item | Class |
|---|---|
| 560–730 CPU-h reproduction; work counts MAC_opt, GEN_opt, CMP_opt; ×18 reuse factor; break-even t_mac | [EX] / [AN] |
| Reference independent of mode and N; frozen evaluator accepts shared seeds across cells | [AN] (EV L897–935) |
| No finite fast-mode τ over the contract domain (ρ = 2⁵³ example) | [AN] + [MOD]; holds for the device because the margin (≥ 3 bits) exceeds its ±1 shift rounding |
| Outer power-of-two invariance (fast mode) | [AN] from source + [MOD]; accurate mode **open** |
| Accurate-mode total-loss example | **Open** (needs a 1-call GPU probe; not authorized here) |
| Bound tightness ratios 1–35× | [MOD] tiny sizes only (K ≤ 4096, 3×3 outputs); not GEMMul8 |
| Published accurate-mode bound and its k ≤ 2¹⁷ restriction | cited (2602.02549, Thm 2), to be re-verified verbatim |
| t_mac 2–20 ns, c_w 1.1–2, t_gen 2–20 ns, t_cmp 20–200 ns, κ 1–2, H_gpu ≤ 2 h | **[ASSUMED]**, to be measured by E2–E5 and the pilot |
| Python t_mac 0.33–0.43 µs | [MEAS] research host only; E6 re-measures on this host |
| Boundary-entry count ≈ 4n | **[ASSUMED]** reading of P L338–339; needs a precise definition in any amendment |
| Number of evaluation seeds (1 per (mode, N, shape, class)) | **[ASSUMED]**; P §8.2 does not fix it; cost is linear in e_ev |

---

## 11. Protocol consequences (for a later amendment; nothing is amended here)

1. R1/R2 (shared families and sample positions across (mode, N)) need **no evaluator change**. A one-sentence amendment should state it so the session log can bind family hashes.
2. P L338–339 boundary entries and the cancellation block should be specified as exact index sets. This is the largest open cost term.
3. The **vacuous fast-mode τ** under pooling with the wide-exponent class (§2.4.3) is a scientific-design question for the owner, independent of cost.
4. The optional analytic-bound check (§2.4.1), the random-projection screen (§6) and exporting GEMMul8's shift vectors are additions the owner may accept or decline. None is required for the cost decision.

## 12. Integrity and limits

- **Files read (not modified):**
  - `Q1/OWNER-Q1-AUTHORIZATION.md` (`09eeee1b…95fe`)
  - `Q1P/PROTOCOL-AMENDMENT-2.md` (`83a73d4c…c968`)
  - `Q0/REVISED-PROTOCOL.md` (`52c7f751…8c6f`)
  - `Q0B/PROTOCOL-AMENDMENT-1.md` (`eeaa8b9e…7bca1`)
  - `Q1P/evaluator/atlas_pilot_evaluator.py` (`ec919437…c411`)
  - `A2A/scripts/calibrate_reference_cost.py` (`a60196db…6a65`)
  - `A2A/evidence/calibrate_reference_cost.out` (`2b288347…21f4`)
  - `Q0B/evidence/protocol_amend1_refcost.out` (`b2591971…a012a74`)
  - `Q1P/src/atlas_core.hpp` (`a2c8e753…c97d0`)
  - GEMMul8 `fast/calc_sft.hpp` (`5ef4ade9…3d01`) and `common/table.hpp` (`2d4397b7…5e59`)
  - `A2A/sources/arxiv-2504.08009/paper.txt` (`426fc48d…39c`)

  The `Q1P/scripts/amend2_*` script concerns timing restarts and was not needed for τ cost.
- **Reproduction** (CPU only, stdlib only, from the Atlas directory):

```sh
python3 -I Q1/trackB/trackB_cost_model.py    > Q1/trackB/trackB_cost_model.out     # < 0.1 s CPU
python3 -I Q1/trackB/trackB_fastmode_model.py > Q1/trackB/trackB_fastmode_model.out # about 3.3 s CPU
(cd Q1/trackB && sha256sum -c TRACKB-FEASIBILITY-PROPOSAL.sha256)
```

  Both scripts are deterministic, except for the CPU-time line at the end of each output.
- **Limits:**
  - The fast-mode model idealizes norm rounding and reconstruction (stated in the script).
  - No GEMMul8 output and no throughput of any compiled kernel were measured.
  - The projection is only as good as the assumed rates until §8 runs.
  - Web reading was limited to the abstract pages of 2602.02549 and 1505.05571 and the HTML text of 2602.02549.
