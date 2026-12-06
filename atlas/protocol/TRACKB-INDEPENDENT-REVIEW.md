# Project Atlas, Track B: independent mathematical review of the analytic negative finding

| Field | Value |
|---|---|
| Date | 2026-12-05 (host local time) |
| Authority | `X1/OWNER-X1-AUTHORIZATION.md` §3 and §4 |
| Under review | `Q1D/trackB/TRACKB-ACCURACY-PROTOCOL.md` (sha256 `87968602d1110e3d…ef16`, verified), §1 contracts, §2 domain, §3 analysis; outputs in `Q1D/trackB/out/` |
| Primary source | Pinned GEMMul8 at `A2A/sources/gemmul8/GEMMul8/`, revision `d8d390125964c7f1c60d5f1e0e5d9656e5614852` (verified). File references below are relative to `src/oz2/` unless they start with `src/` or `include/`. |
| Method | Source read line by line; an independent bit-exact CPU model written from the source (exact integers and rationals) before the author's scripts were opened; every claim re-derived with it. The author's scripts were read only afterwards, to compare. |
| New files | All under `X1/trackB-review/`: this report and its `.sha256`; `model/g8model.py` (the model), `model/test_model.py` (sanity tests), `model/check_claims.py` + `model/check_claims_lib.py` (claim checks), `model/predict_hw.py` (hardware predictions), `model/check_bitspan.py` (narrow-domain hypothesis), `model/check_native.py` (native FP64 points); outputs `out_*.txt`. No existing file was modified. |
| Compute | CPU only, single-threaded, `nice -n 10`, about 30 CPU-s in total (§8). No GPU of any kind, no device query, no network, no installs. |

---

## Verdict in one paragraph

The broad-domain negative finding **holds**. Every counterexample in the protocol was reproduced bit-exactly by an independent model of the pinned code, in **both** modes, for every N = 12–20 and every one of the 9 shapes. All 162 D_fail values (CW2 and CWG) and all 162 D_meet values match the protocol, and so do the 81 σ and s_W values and the exact-regime table. W1 lies in D_S. W1 violates CW2 and CWG directly, and FAITH directly as well. No failure is inferred from another failure. The corrections below make the statement more precise, and one of them makes it stronger (FAITH fails one spread value earlier than claimed). None of them reverses a verdict. Three gaps must be closed before the protocol is frozen:

1. Accurate mode at K = 131073 and K = 262144 lies outside GEMMul8's documented support.
2. Memory-saving mode must be pinned off, because it changes the algorithm.
3. Proposition N for native FP64 needs gradual underflow, and subnormal partial sums do occur in D_S.

The analysis leaves one question open: whether the device follows the source exactly. A 26-call experiment of seconds settles it (§7).

---

## (1) The algorithm, derived from the pinned source

The scope is the default FP64 GEMM path with the INT8 backend, α = 1 and β = 0, cold operands (`skip_scal* = false`) and memory saving off.

| Step | What the code does | Source |
|---|---|---|
| Entry | `num_moduli > 1` dispatches to `oz2::gemm::gemm_launch`, which instantiates N = 2…20. | `src/gemm/gemm_impl.hpp:34-42`; `gemm/gemm_launch.hpp:22-43` |
| Memory saving | When `memory_saving` is on and the workspace limit is exceeded, the GEMM is split into (m, n, k) blocks. Each K-block is a separate emulated GEMM with its own shifts, and the blocks are accumulated in FP64 with β = 1. **This is a different algorithm: Lemma A does not hold for it.** The default is off. | `gemm/gemm_core.hpp:49-69, 71-131`; `src/config/config.hpp:7` |
| Mode | Fast mode, or accurate mode. Accurate mode falls back to fast scaling only when k > 2³¹ − 1. | `core/oz2_core.hpp:123-143`; `scaling/accu/calc_sft.hpp:35-38` |
| Documented limit | "When BACKEND = INT8 and fastmode = false, currently supports the inner dimension … of at most 2^17." | `include/gemm.hpp:98-99` (repeated in every routine header) |
| Padding | k_pad = 256·⌈k/256⌉. The padding is zero-filled and does not change any value. | `common/common.hpp:18-23`; `core/oz2_core.hpp:55-57` |
| Fast shift | vecnrm = Σ a² accumulated with `fma_ru`, and warp reductions with `add_ru`, so the computed value is at least the exact sum. Then e = ilogb(vecnrm), v = RU_f32(vecnrm·2⁻ᵉ), μ₀ = RD_f32(log2P − e/2), μ₁ = RU_f32(½·`__log2f`(v) + 2⁻²³), and **s = ⌊RD_f32(μ₀ − μ₁)⌋**. A zero vector gives s = 0. The value stored is −s (int16). The same rule applies per row of A and per column of B. | `scaling/fast/find_max.hpp:34-52, 58-124`; `common/template_math.hpp:61, 271-293`; `scaling/fast/calc_sft.hpp:10-22, 42-43, 63-66` |
| Accurate pre-shift | ufp(k) = min(5, ⌊max(0, clz₃₂(k) − 1)/2⌋ − 1), which is **5 for every protocol shape**, and pre = ufp − ilogb(max\|a\|). | `scaling/accu/calc_sft.hpp:20-33, 114-133, 152-174` |
| Accurate bounds | Ā = ⌈\|a\|·2^pre⌉ as int8, so Ā ≤ 64. Then C̄ = ĀᵀB̄ is formed with int32 accumulation; C̄ ≤ 2¹²·K < 2³¹ for K ≤ 2¹⁸ + 1. | `scaling/accu/store.hpp:13-17, 29-38`; `core/scaling.hpp:20-46, 301-305` |
| Accurate shift | amax_i = maxⱼ C̄ᵢⱼ, and **s = pre + ⌊RD_f32(−0x1.000006p−1 · `__log2f`(RU_f32(amax)) + log2P)⌋**, with a correction of 0 when amax = 0. Columns of B use max over i. | `scaling/accu/calc_sft.hpp:54-62, 299-317, 342-359` |
| Moduli, log2P | Moduli 256, 255, 253, 251, 247, 241, 239, 233, 229, 227, 223, 217, 211, 199, 197, 193, 191, 181, 179, 173 (pairwise coprime). log2P_N = RD_f32(log₂(M_N − 1)/2 − ½); my test T1 recomputes this for N = 2…20. | `common/table.hpp:17-36, 288-315` |
| Quantisation | A′ = trunc(2^s·a), **toward zero**, by an exact bit manipulation (int32 for N ≤ 7, int64 for N = 8…15) or by an FP64 `trunc` (N ≥ 16). The applied shift is −sftA. | `scaling/general/roundup.hpp:6-34, 66-94, 126-195`; `common/threshold.hpp:11-14`; `scaling/general/scaling_rowwise.hpp:31,98,162`; `scaling/general/scaling_colwise.hpp:273,334,433` |
| Residue GEMMs | INT8 × INT8 → INT32. For k_pad > 2¹⁷, every modulus except 256 is K-blocked, with a mod-p reduction between blocks. That is exact: \|residue\| ≤ 127, so 127²·2¹⁷ plus the reduced carry stays below 2³¹. **The modulus-256 plane is never blocked: it relies on INT32 accumulation wrapping modulo 2³².** | `core/matmult.hpp:24-52, 64-72`; `common/matmult.hpp:39-48, 66-121` |
| CRT | Multiword exact reconstruction, either a plain tree (sizeC > 8192²) or grouped (sizeC ≤ 8192²). The result is centred: positive iff r ≤ ⌊M/2⌋. It is converted to binary64 by **RN-even with a sticky bit**, which is a correct rounding. | `undo_scaling/final_reduction.hpp:97-126`; `undo_scaling/crt_tree.hpp:199-238, 240-505`; `common/crt_group_plan.hpp:6-8` |
| Undo scaling | sft = sftA[i] + sftB[j] = −(sᵢ + tⱼ), applied by adding to the exponent field. This is exact in the normal range. A subnormal target is rounded a second time (×2⁻⁵⁴); overflow gives ±∞. With α = 1 and β = 0 the output is exactly that value. | `undo_scaling/rescale.hpp:9-22`; `undo_scaling/undo_scaling.hpp:151-182` |

**CRT exactness.**
- Fast mode: \|Σ A′B′\| ≤ ‖A′ᵢ‖‖B′ⱼ‖ ≤ 2^(2·log2P) ≤ (M − 1)/2.
- Accurate mode: \|Σ A′B′\| ≤ 2^(corᵢ+corⱼ)·C̄ᵢⱼ ≤ 2^(2·log2P)·C̄ᵢⱼ/√(amaxᵢ·bmaxⱼ) ≤ (M − 1)/2. This uses trunc ≤ \|·\| ≤ ceil, and C̄ᵢⱼ ≤ amaxᵢ, bmaxⱼ.
- On 60 random D_S-like inputs × 2 modes (3×3 outputs each), the model's largest ratio of Σ\|A′B′\| to (M − 1)/2 was 0.922, and no product wrapped.

**The author's citations.** Every source line cited in protocol §3.1 says what the protocol says it does. The author's model (`verify_analytic.py`) covers fast mode only, with idealised logarithms. Mine models both modes, including every directed float rounding.

**Lemma A, confirmed:** in both modes, Ĉᵢⱼ = RN(2^−(sᵢ+tⱼ)·Σₗ trunc(2^sᵢ aᵢₗ)·trunc(2^tⱼ bₗⱼ)). It assumes four things:
- the CRT tree and the residue kernels are exact, as written;
- the modulus-256 plane wraps modulo 2³²;
- memory saving is off;
- the result is normal (otherwise it is faithful).

## (2) Claim-by-claim verdicts

Notation: a\* = (2⁵³ − 1)·2^(−D−52). W1(D) has every row of A = [1, …, 1, a\*], column 0 of B = e_{K−1} and every other column of B all ones; the entry is (i, 0), where C = S = a\*. L = 52 + D − s, and ρ_W = (2^L − 1)·2⁵³/(2⁵³ − 1) for 0 < L ≤ 53. The CWG threshold is T_G = K/(1 − Ku), with u = 2⁻⁵³.

| # | Claim (protocol §) | Verdict | Witness / reference / predicted result / inequality | Coverage (modes, N, shapes) |
|---|---|---|---|---|
| 1 | Lemma A structure: exact CRT integer, one RN, exact rescale (§3.1) | **CONFIRMED** | From the source (table above). The model gave exact results on small-integer inputs (T3) and RN(C) whenever q = 0 (T4). The CRT bound held with headroom of 0.922 at most. | Both modes, N = 12–20. Under the four assumptions of (1). |
| 2 | Lemma A error bound ρ ≤ \|C\|/S + (1+u)(qᵢ + q′ⱼ) (§3.1) | **CONFIRMED** | The proof was checked step by step. The bound held on all random entries of T4 (exponent spreads 0–52, zeros included). | Both modes |
| 3 | σ(N,K) = ⌊log2P − ½log₂K − 1 − 2⁻¹⁶⌋ bounds sᵢ + e_max from below; the 2⁻¹⁶ slack is marked [UNVERIFIED] (§3.2, §3.9) | **CONFIRMED-WITH-CORRECTION** | The 2⁻¹⁶ slack is not what makes σ valid. In fast mode, RD(log2P − e/2) and the final RD can each lose up to 2⁻¹⁴ when e_max is near ±480, which exceeds 2⁻¹⁶. σ is nevertheless correct, because the floor margins frac(log2P − ½log₂K) are ≥ 0.0805 in all 81 (N, K) cells; the author checked only ≥ 10⁻⁶. I evaluated the model's minimum of s + e_max over e_max ∈ [−480, 479] (fast mode) and the exact accurate-mode σ: both equal the protocol's σ in all 81 cells. | Both modes, all N and shapes |
| 4 | Prop E / positive claim: Ĉ = RN(C) on D ≤ σ − 52 (§3.2, §0) | **CONFIRMED** | Proof: s ≥ σ − e_max ≥ 52 − e_min, so truncation is exact. Model: 96 random entries at D = σ − 52, with A at e_max ∈ {±470, ±300, 0} and B at e_max ∈ {±470, 0}; every one equals RN(C) exactly. Tables match: N = 20 D ≤ 15–20; N = 16 D ≤ 0–5; N = 15 D ≤ 1/0/0 at K ≤ 1024; none for N ≤ 14. | Both modes. A subnormal C gives a faithful result (double rounding). |
| 5 | §3.3 upper bound and D_meet tables (§3.3, §3.6) | **CONFIRMED** | All 162 D_meet cells recomputed with the model's σ; they match `out/analytic_thresholds.out`. | Both modes |
| 6 | W1(D) ∈ D_S(D); closed form for ρ_W; s ≤ s_W in both modes (§3.4) | **CONFIRMED** | Domain: entries are 1, a\* (exponent −D) and +0, all normal and ≥ 2⁻⁵², with spread exactly D in each row of A and 0 in each column of B. Every protocol shape works, because column 0 of B is e_{K−1} and the other columns are ones. Closed form: the compressed W1 computation equals the full model in 24 cases. The shift is the same under three different RU accumulation orders. **Accurate mode:** the protocol left this [UNVERIFIED]; the model now confirms it (amax = 1024(K − 1) + 32·⌈32a\*⌉). | Both modes, N = 12–20, all 9 shapes |
| 7 | CW2 D_fail table (smallest spread with a proven violation) (§3.6) | **CONFIRMED** | The model's W1 sweep over D = 0…52 gives exactly the protocol's table in both modes, and the violation is monotone in D. Example: N = 20, K = 256, D = 23 gives Ĉ(i,0) = `0x1.ffffffffffffcp-23` and ρ = 3 > 2. | Both modes; all N, all 9 shapes |
| 8 | CWG D_fail table (§3.6) | **CONFIRMED** | Same sweep. Example: N = 20, K = 256, D = 30 gives `0x1.ffffffffffe00p-30` and ρ = 511 > 256/(1 − 256u). At K = 262144, D = 35 gives ρ = 524287 > T_G. | Both modes; all N, all shapes |
| 9 | Finding A: on D_S no configuration meets CW2, CWG or FAITH; largest D_fail is 23 (CW2) and 35 (CWG) (§0, §3.6) | **CONFIRMED-WITH-CORRECTION** | W1(52) violates all three in every configuration (for example N = 20, K = 256: ρ ≈ 2.1·10⁹; N = 12: Ĉ = +0, so ρ = 2⁵³/(1 + 2⁻⁵³)). This is a proven counterexample to a universal guarantee, not evidence of general inaccuracy. **Corrections:** (a) accurate mode at K = 131073 and 262144 is outside the documented support (`include/gemm.hpp:98-99`). Nothing in the code path breaks there (no int32 overflow, exact K-blocking), so the prediction stands, but those cells must be labelled undocumented and are not comparison-eligible until the device confirms them. (b) Memory saving must be pinned off, and `GEMMUL8_MEMORY_SAVING` must stay unset in hook mode. (c) FAITH fails one spread value earlier than stated (row 11). | Both modes, N = 12–20; all 9 shapes (fast mode); 7 shapes plus 2 undocumented ones (accurate mode) |
| 10 | Finding B, stratum 0: CW2 fails for N ≤ 14 at every K and is met for N ≥ 16; CWG fails for N = 12 at K ≤ 1024, is OPEN at 4096–16384, and is met for N ≥ 14 (§3.6) | **CONFIRMED** | W1(0) with a\* = 2 − 2⁻⁵². Examples: N = 14, K = 256: s = 50, L = 2, ρ = 3 > 2. N = 12, K = 1024: L = 11, ρ = 2047 > 1024/(1 − 1024u). At N = 12, K = 4096 the witness gives ρ = 4095 ≤ T_G (so OPEN). N = 12 is also proven MEET at K ≥ 131072, and N = 13 at K ≥ 512; this is consistent, because "N ≥ 14" is a sufficient statement. | Both modes |
| 11 | FAITH: "fails wherever CW2 fails; MEET only in the exact regime" (§3.6) | **CONFIRMED-WITH-CORRECTION** | The implication used (C normal and faithful ⇒ ρ < 2) is valid. But W1 violates FAITH **directly** as soon as L ≥ 1, because C = a\* is representable and FAITH then requires Ĉ = C. That gives D_fail(FAITH) = D_fail(CW2) − 1 for N ≥ 15 (both are 0 for N ≤ 14). Examples: N = 20, K = 256, D = 22: Ĉ = `0x1.ffffffffffffep-22`, ρ = 1 (CW2 met, FAITH violated). N = 16, K = 256, D = 7: same pattern. The FAITH OPEN band is therefore one value narrower than the CW2 band. | Both modes, all N and shapes |
| 12 | Theorem 1: W2(δ) gives max ρ ≥ 2⁵² for **any** shifts when 2^δ > ⌊M/2⌋; δ_min = 94, 102, 110, 117, 125, 132, 140, 147, 155 (§3.5) | **CONFIRMED** (valid as stated) | The proof was re-derived. Ĉ₀₀ is accurate only if s₀ ≥ δ. Then the integer 2^(s₀+t₁) ≥ 2^δ wraps, and \|Ĉ₀₁ − 1\| ≥ ½ whether it lands in (⌊M/2⌋, M) or above M. The final RN does not rescue it. The δ_min values were recomputed. My own brute force over all shifts in [−3, δ_min + 5]³ for M ∈ {105, 1001, 256·255, 256·255·253} confirms the threshold exactly for truncation, floor and RN with ties-to-even. Upward rounding is not covered, as the protocol says: I find min max-ρ = 0 at M = 65280. W2 lies outside D_S on two counts: the spread is δ > 52, and 2×2×2 is not a protocol shape (zero padding to a protocol shape is allowed). **Precision note:** "RN" must mean ties-to-even. Ties-away was not proven and is not needed. | Every Ozaki-II-style scheme with per-row/per-column shifts and a centred CRT; GEMMul8 truncates, so both modes, all N |
| 13 | Finding C framing: digit loss needs spread ≥ 94–155, outside D_S (§0) | **CONFIRMED**, with a stronger fact | Theorem 1 is about every shift rule. For GEMMul8's own rule, total loss happens much earlier: W2 fails CW2 from δ = 47 (N = 12) and δ = 78 (N = 20). **Inside D_S**, W1(52) loses every digit for N ≤ 14 (L > 53; at N = 12 and K = 256 the output is +0 for C ≈ 2⁻⁵¹). | Both modes |
| 14 | "Both modes share σ and s_W, so the verdicts are identical" (§3.6) | **CONFIRMED** | The model gives identical D_fail, σ and W1 row shifts in both modes. Only t₀ differs (column 0 of B); B′ = 2^t₀ is exact, so this is harmless. | Both modes |
| 15 | Prop N: native FP64 meets CWG on D_S (§1.3, D3) | **CONFIRMED-WITH-CORRECTION** | The arithmetic claims hold: products ≥ 2⁻⁹⁶⁰ (normal), S < 2^978.000006, no overflow, every product a multiple of 2⁻¹⁰⁶⁴, and (1+u)^K − 1 ≤ γ_K. **Missing assumptions:** (a) FP64 **gradual underflow** (no flush-to-zero or denormals-are-zero). Subnormal partial sums do occur in D_S: a₁ = b₁ = 2⁻⁴⁸⁰(1+2⁻⁵²), a₂ = −2⁻⁴⁸⁰(1+2⁻⁵¹), b₂ = 2⁻⁴⁸⁰ gives fma = 2⁻¹⁰⁶⁴ exactly. With flushing, the provable bound becomes ρ ≤ T_G + K·2⁻⁹. (b) β = 0 must not read C. (c) The vendor DGEMM must not itself use an emulated or fast algorithm. B1 dispatch evidence should cover (a)–(c). | Native |
| 16 | "FAITH and CW2 are not provable for native FP64" (§1.3) | **CONFIRMED-WITH-CORRECTION** | The cited example [1, 2⁻⁶⁰, −1] has spread 60 and lies **outside** D_S. Replacements inside D_S, run on CPU binary64 in recursive order: [1, 2⁻⁵²(1+2⁻⁵²), −1] against ones returns 2⁻⁵² instead of the representable 2⁻⁵²(1+2⁻⁵²), which violates FAITH. [1, 1.5·2⁻⁵², …] (K terms, fma chain) gives ρ = K − 1, which violates CW2 (ρ = 255 at K = 256 and 4095 at K = 4096; still ≤ T_G). | Native, recursive order |
| 17 | log2P = RD_f32(log₂(M − 1)/2 − ½); CRT headroom (§3.1) | **CONFIRMED** | Test T1, N = 2…20 | — |

**No REFUTED or UNPROVEN items.** I tried four ways to make a claimed failure pass:
- a different RU accumulation order;
- the float rounding in either mode;
- `__log2f` error: every predicted shift has a floor margin ≥ 0.095, against an intrinsic error of order 2⁻²²;
- K-blocking at K = 131073 and 262144.

None changed a verdict.

## (3) Native FP64 error-bound assumptions

These are confirmed for the stated domain, with the additions marked **(add)**:
- Products: \|ab\| ∈ [2⁻⁹⁶⁰, 2⁹⁶⁰), so products are normal and there is no product underflow. Any zero entry gives an exact zero.
- Sums: S ≤ (2¹⁸ + 1)·2⁹⁶⁰ < 2^978.000006, and every computed partial sum is ≤ (1 + γ_K)S < 2⁹⁸². There is no overflow, with about 45 bits of margin.
- Underflow: an exact sum or fma result below 2⁻¹⁰²² is a multiple of 2⁻¹⁰⁷⁴, so it is representable, and such results do occur in D_S (row 15). This holds **only with gradual underflow (add)**. The device's FP64 denormal mode should be recorded once.
- Fast-mode GEMMul8 norms: squares ≥ 2⁻⁹⁶⁰ and sums < 2⁹⁸⁰. Correct.
- GEMMul8's own intermediates in D_S: shifts lie in about [−420, 560], which fits int16. 2^s·a is at most about 2^(log2P+6), within int64 for N ≤ 15 (FP64 trunc for N ≥ 16). The CRT magnitude is < 2¹⁵⁶ and the output is < 2⁹⁷⁹. There is no intermediate overflow; a subnormal output gets one extra rounding, which Lemma A covers.
- **(add)** Classical algorithm: no internal FP64 emulation in the vendor DGEMM, β = 0 does not read C, and rounding mode is RN.

## (4) Flaws and gaps found

1. **The accurate mode's documented K limit is ignored.** The header says the INT8 accurate mode supports inner dimension ≤ 2¹⁷ (`include/gemm.hpp:98-99`); the protocol applies "both modes at every shape", which includes K = 131073 and 262144. I found no mechanism that breaks there: the bound GEMM is ≤ 2³⁰ and the residue K-blocking is exact. The limit may be a stale note from a version with 7-bit bounds. Even so, those 2 shapes × 9 N cells in accurate mode must be labelled undocumented until hardware confirms them. This affects comparisons, not the negative finding, which already holds at the 7 documented shapes.
2. **FAITH is stated too weakly** (row 11): D_fail(FAITH) = D_fail(CW2) − 1 for N ≥ 15.
3. **Memory-saving mode is not pinned.** It replaces Lemma A's single rounding with per-K-block emulation plus FP64 accumulation (`gemm/gemm_core.hpp:71-131`). The protocol should require memory saving off, workspace limits unbinding and `GEMMUL8_MEMORY_SAVING` unset, and record that.
4. **Proposition N lacks the gradual-underflow, no-emulation and β = 0 assumptions** (row 15). Its native counterexample lies outside D_S (row 16).
5. **The [UNVERIFIED] 2⁻¹⁶ slack.** The argument given is insufficient (fast-mode RD errors can reach 2⁻¹⁴ at extreme magnitudes), but the conclusion is safe because the floor margins are ≥ 0.08. The register should say "verified by margin ≥ 0.0805", not "2⁻¹⁶ slack".
6. **Unstated implementation assumptions inside "CRT exact":**
   - the modulus-256 residue GEMM relies on INT32 wrap-around and is never K-blocked;
   - the residue and CRT kernels are assumed exact;
   - the non-grouped CRT path (sizeC > 8192², i.e. n = 16384) is a separate code path from the grouped one used for every other shape.

   None of these is exercised by W1 at K = 256. The experiment in §7 covers the grouped path, and its optional part covers K-blocking.
7. **Theorem 1 wording:** "round to nearest" should read "round to nearest, ties to even".
8. **Scope note, not an error.** "Does not meet CWG" means that no *guarantee* as strong as native's *worst-case bound* exists; it does not mean that GEMMul8 is less accurate than native on typical data. W1 isolates one small entry of a wide-range row in its own output entry (S = \|a\*\|). Dense data rarely does that, and native FP64 itself reaches ρ = K − 1 on in-domain inputs (row 16). The protocol already keeps class-level questions empirical (§3.6), which is the right separation.

## (5) Recommended disposition for the broad-domain negative result

- **Preserve it.** I recommend the status **PROVEN (analytic; confirmed on an independent bit-exact model of the pinned source in both modes)**, with device confirmation pending the experiment in §7. Do not run a calibration campaign to confirm it.
- Apply corrections 1–5 and 7 of (4) before freezing. They tighten the result (FAITH), restrict the comparison eligibility of 18 accurate-mode cells, and complete Proposition N's assumptions. None changes a PROVEN FAIL to anything else.
- Seed count, which the owner deferred until this review: nothing here bears on 29 vs 59. PROVEN cells need no calibration, and the OPEN bands are 1–4 spread values wide per (N, K). 29 is the smallest sample whose maximum is a 95% upper confidence bound for the 0.90 quantile (1 − 0.9²⁹ = 0.953). That justifies 29 + 29 for the protocol's stated criterion, provided the 29 calibration seeds are used only in that way.

## (6) A narrower, mathematically justified domain: a separate hypothesis

This is **not** a relaxation of D_S or of any contract. It is a new hypothesis, H-B, to be evaluated under its own label.

**Definition.** For a nonzero binary64 x = (odd integer)·2^ν(x), let ν(x) be the exponent of its least significant set bit. For row i of A, let the **bit span** be β_A(i) = e_max(i) − min_l ν(a_il) over the row's nonzeros (0 for a zero row), and define β_B(j) the same way for column j of B. Let D_B(N, K) be the inputs that satisfy D1–D3, have a protocol shape with inner dimension K, and have max(β_A(i), β_B(j)) ≤ σ(N, K) for all i and j. Note that D4 (spread ≤ 52) is *not* required, but D3 still is.

**Claim H-B.** On D_B(N, K), GEMMul8 at that N returns Ĉ = RN(C) for every normal C (faithful if C is subnormal), in both modes. It therefore meets FAITH, CW2 and CWG; that is, it is correctly rounded, which is stronger than native FP64.

**Proof.** In both modes sᵢ ≥ σ − e_max(i) (row 3; floor margins ≥ 0.08). Then sᵢ + ν(aᵢₗ) ≥ σ − β_A(i) ≥ 0, so 2^sᵢ·aᵢₗ is an integer and truncation is exact. The same holds for B. Hence Ĉ′ = C, and Lemma A gives the result. ∎

**Model check.** 224 entries, all equal to RN(C), with no mismatch (`out_check_bitspan.txt`). They covered N ∈ {12, 14, 16, 18, 20}, K = 256, both modes, magnitudes up to 2^±400 and 10% zeros, in three kinds of data:

| Data | Largest spread tested |
|---|---|
| Full-precision FP64 | σ − 52 |
| FP32-origin data (24-bit significands) | σ − 23 (49 at N = 20) |
| BF16-origin data (8-bit significands) | σ − 7 (65 at N = 20) |
| Integer data | \|x\| < 2⁵² at N = 16 and 20 |

**Practical reach.** D_B contains the exact regime D_S(σ − 52), and much more:
- FP64 GEMMs whose data originate in a lower precision (sensor or FP32 data upcast to FP64, quantised model weights in FP64 pipelines), up to a spread of σ − 23 (FP32) or σ − 7 (BF16);
- integer-valued FP64 matrices with \|x\| < 2^(σ+1), for example counting and combinatorial matrices or exact integer subproblems (N ≥ 16 covers \|x\| < 2⁵³ at every protocol K).

For general full-precision FP64 data the reach is only spread ≤ σ − 52 (≤ 20 at N = 20). A second, already proven, spread-based option is the D_meet table: for example CWG on D_S(d) with d ≤ 26–31 at N = 20. Whether either domain matters in practice is a workload question. H-B needs no calibration, because it is proven; it needs only the device confirmation in §7.

## (7) Smallest discriminating hardware experiment

**Purpose.** To test whether the device implementation equals the analysed algorithm bit for bit: shift rule, truncation, CRT and rescale. W1 is ideal for this, because every output bit is predicted and the inputs need no exact reference.

**Inputs.** W1(D) at shape 256×256×256 (a protocol shape):
- A[i][l] = 1 for l < 255, and A[i][255] = a\*(D) = (2⁵³ − 1)·2^(−D−52), for every row i;
- B[l][0] = 1 if l = 255, else +0; B[l][j] = 1 for every j ≥ 1.

**Calls.** `gemmul8::gemm<double>` with op N/N, m = n = k = 256, α = 1 and β = 0, C pre-zeroed, `work` of the documented size, `workA` = `workB` = nullptr, every skip flag false, and memory saving off (default, with the environment variable unset). Each (N, D) below is run in fast mode and in accurate mode:
- N = 20, D ∈ {21, 22, 23, 29, 30}: the boundaries of the exact regime, FAITH, CW2 and CWG;
- N = 16, D ∈ {6, 7, 8, 14, 15}: the same boundaries;
- N = 12, D ∈ {0, 52}: Finding B, and total loss inside D_S.

That is 12 inputs × 2 modes = **24 calls**. Add 2 positive-control calls: any deterministic input with every row and column spread ≤ 20, at N = 20 and K = 256, both modes. The expected result is Ĉ = RN(C) in all 65,536 entries, checked against the existing exact reference.

**Optional, for code paths W1 at K = 256 does not reach.** Shape 32×32×131073 (K-blocking), N = 20, D ∈ {17, 18, 24, 34}, both modes: 8 calls. Repeat at 32×32×262144 (8 calls) only as an accurate-mode diagnostic for the documented-limit question.

**Diagnostics.** Read the shift vectors back from the workspace after the call; this is read-only and does not alter the numerics. With W = align(work):
- sftA = (int16\*)(W + k_pad·m_pad·N);
- B_lo = (int8\*)(sftA + m_pad);
- sftB = (int16\*)(B_lo + k_pad·n·N).

These come from `core/oz2_core.hpp:84-95`. The stored values are −s and −t.

**Expected results.** These are exact binary64 values; every row i gives the same values. The source is `out_predict_hw.txt`.

| N | D | Mode | stored sftA (all i) / sftB[0] / sftB[j≥1] | Ĉ(i,0) | ρ(i,0) | FAITH / CW2 / CWG | Ĉ(i,j≥1) |
|---|---|---|---|---|---|---|---|
| 20 | 21 | fast / accu | −73 / −77 (accu −79) / −73 | `0x1.fffffffffffffp-21` | 0 | ok ok ok | `0x1.fe00002000000p+7` |
| 20 | 22 | both | same | `0x1.ffffffffffffep-22` | 1 | **VIO** ok ok | `0x1.fe00001000000p+7` |
| 20 | 23 | both | same | `0x1.ffffffffffffcp-23` | 3 | VIO **VIO** ok | `0x1.fe00000800000p+7` |
| 20 | 29 | both | same | `0x1.fffffffffff00p-29` | 255 | VIO VIO ok | `0x1.fe00000020000p+7` |
| 20 | 30 | both | same | `0x1.ffffffffffe00p-30` | 511 | VIO VIO **VIO** | `0x1.fe00000010000p+7` |
| 16 | 6 | both | −58 / −62 (accu −64) / −58 | `0x1.fffffffffffffp-6` | 0 | ok ok ok | `0x1.fe10000000000p+7` |
| 16 | 7 | both | same | `0x1.ffffffffffffep-7` | 1 | VIO ok ok | `0x1.fe08000000000p+7` |
| 16 | 8 | both | same | `0x1.ffffffffffffcp-8` | 3 | VIO VIO ok | `0x1.fe04000000000p+7` |
| 16 | 14 | both | same | `0x1.fffffffffff00p-14` | 255 | VIO VIO ok | `0x1.fe00100000000p+7` |
| 16 | 15 | both | same | `0x1.ffffffffffe00p-15` | 511 | VIO VIO VIO | `0x1.fe00080000000p+7` |
| 12 | 0 | both | −42 / −46 / −42 | `0x1.ffffffffffc00p+0` | 1023 | VIO VIO VIO | `0x1.00ffffffffffcp+8` |
| 12 | 52 | both | −42 / −46 (accu −49) / −42 | `0x0.0p+0` (+0) | 2⁵³/(1+2⁻⁵³) | VIO VIO VIO | `0x1.fe00000000000p+7` |

Optional K-blocked rows (K = 131073, N = 20; stored shifts −68 / −77 (fast) or −79 (accurate) / −68):

| D | Ĉ(i,0) | ρ | Ĉ(i,j≥1) |
|---|---|---|---|
| 17 | `0x1.ffffffffffffep-17` | 1 | `0x1.0000000080000p+17` |
| 18 | `0x1.ffffffffffffcp-18` | 3 | `0x1.0000000040000p+17` |
| 24 | `0x1.fffffffffff00p-24` | 255 | `0x1.0000000001000p+17` |
| 34 | `0x1.ffffffffc0000p-34` | 262143 | `0x1.0000000000004p+17` |

**Decision rule.**
- If every bit matches, the device implements the analysed algorithm on these paths, and the negative finding and H-B carry over to the device.
- If shifts differ by ±1 but the outputs still follow the closed form with the observed s, the analysis is right and the shift constants move by at most one spread value; record that.
- Any other mismatch is an implementation discrepancy and must be investigated before any comparison.

**Cost.**
- 26 calls (42 with the optional set); each emulated GEMM is ≤ 256³ or 32×32×131073, so GPU time is well under one second.
- Wall time is dominated by harness setup: minutes, in one slot between Track C runs, under the existing allocation and the 210 W cap.
- CPU: under 10 s to compare bits. The positive control needs one exact-reference pass over 65,536 entries.
- No calibration campaign.

## (8) CPU used

- One x86-64 host core, single-threaded Python 3.14 under `nice -n 10`.
- The final full run of all scripts took 12.1 CPU-s (test_model 0.7, check_claims 10.4, predict_hw 0.1, check_bitspan 0.9, check_native < 0.1). Development runs bring the total to about 30 CPU-s.
- No GPU, no device query, no network, no installs.
- Fully deterministic: fixed seeds, exact arithmetic, and the binary32 log₂ modelled as correctly rounded. Its approximation error is covered by the reported floor margins (≥ 0.095 for every predicted shift; ≥ 0.0805 for σ).
