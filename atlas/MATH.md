# Mathematics of Project Atlas (Tracks A and C)

This document collects the arithmetic behind the Track C residue-chain experiments and the Track A design: the residue basis, the accumulator limits, why persistent residues give exact final results, the pre-run certificates, the verifier's exactness argument, and every correction made along the way. Track B (accuracy of GEMMul8 FP64 emulation) is covered in [`TRACK-B.md`](TRACK-B.md) and is not repeated here.

**Attribution.** Residue (modular) arithmetic with INT8 moduli on integer matrix engines, and Chinese-remainder reconstruction, are established prior work: **Ozaki Scheme II** (Ozaki, Uchino, Imamura, arXiv:2504.08009), its reference implementation **GEMMul8** (RIKEN R-CCS, <https://github.com/RIKEN-RCCS/GEMMul8>, MIT licence; the moduli below are its INT8 table), and the persistent-residue idea for chained products, **"You Only Convert Twice"** (Ren, arXiv:2610.05059). This project does not claim any of these. Its contribution is narrow: exact-integer chain experiments whose results are known in advance, the certificates and admission rules that make them decidable bit for bit, and the checks listed below.

## 0. Labels and citations

Every result carries one label:

| Label | Meaning |
|---|---|
| **ESTABLISHED PRINCIPLE** | Standard mathematics (CRT, residue number systems, mixed-radix conversion, IEEE-754 binary64, two's-complement arithmetic, Freivalds' check) or published prior work. Cited as such; not a contribution. |
| **PROJECT DERIVATION** | Derived in this project and checked by a script whose output is in this package. Where a derivation is checked only in a file that is *not* in the package, this is said explicitly. |
| **CORRECTION** | A preliminary statement that was found wrong or imprecise, with the corrected statement and its evidence (§6). |

Paths are relative to the package root. "S1–S9" are sections of `evidence/a2a/atlas_bounds_check.out` (99 checks, from `code/a2a/atlas_bounds_check.py`); "T0–T5" are sections of `evidence/a2a/addendum1_checks.out` (98 checks, from `code/a2a/addendum1_checks.py`). Where `protocol/A2A-report.md` and `protocol/A2A-ADDENDUM-1.md` differ, the addendum governs.

## 1. Residue number system

### 1.1 Notation

| Symbol | Meaning |
|---|---|
| m₁, …, m_c | the first c moduli of the pinned basis (§1.2), in that order |
| P_c | m₁·m₂·…·m_c |
| [v]_m | centred residue of the integer v modulo m (§1.3) |
| I = I_c | the representable interval [−P_c/2, P_c/2 − 1] |
| rep(v) | the unique element of I congruent to v modulo P_c |
| n, K | matrix size; inner (accumulation) dimension of one GEMM |
| X, M_j, Y_j | chain input, j-th operator, Y_j = Y_{j−1}·M_j, Y_0 = X; F = Y_d |
| ‖M‖₁, ‖M‖_∞ | maximum absolute column sum; maximum absolute row sum |

### 1.2 The pinned basis — ESTABLISHED PRINCIPLE (GEMMul8 table), checked here

The basis is the first c entries of

256, 255, 253, 251, 247, 241, 239, 233, 229, 227, 223, 217, 211, 199, 197, 193, 191, 181, 179, 173

which is GEMMul8's INT8 real-moduli table at revision `d8d39012` (`protocol/X1-SPEC.md` §2). S3 and S8 check that it is pairwise coprime and equals the greedy descending pairwise-coprime prefix of length 20 of the integers ≤ 256. Pairwise coprimality makes ℤ/P_cℤ ≅ ∏ ℤ/m_iℤ (CRT).

| c | log2 P_c | log2(P_c/2) | used for |
|---|---|---|---|
| 6 | 47.810 | 46.810 | Track A, A2 at w = 16 |
| 8 | 63.575 | 62.575 | Track C (TL, W, G) |
| 10 | 79.241 | 78.241 | Track A, A2 at w = 32 |
| 11 | 87.042 | 86.042 | G, n = 1024, d = 8 |
| 13 | 102.525 | 101.525 | G, n = 4096, d = 8 |
| 20 | 155.371 | 154.371 | Track C, largest basis |

Source of the log2 values: S8, `evidence/verifier-precomputed/g_plan.json` (`log2_P_over_2`).

### 1.3 Centred residues — definition (X1-SPEC §2)

- m = 256: [v]_256 is the unique r ≡ v (mod 256) with r ∈ [−128, 127].
- odd m: [v]_m is the unique r ≡ v (mod m) with |r| ≤ (m − 1)/2 ≤ 127.

Every residue fits in int8. Only modulus 256 admits −128; odd moduli give |r| ≤ 127. (GEMMul8's own `center_reduced` maps modulus 256 to [−127, 128]; this project uses the SPEC convention above. See T4.)

### 1.4 Representable interval and decoding

**Decoding rule (X1-SPEC §2).** Decode returns the unique V ≡ residues (mod every m_i) with V ∈ I = [−P_c/2, P_c/2 − 1]. The interval is fixed and does not depend on the algorithm. — ESTABLISHED PRINCIPLE (CRT): since the m_i are pairwise coprime, every residue tuple has exactly one preimage in any P_c consecutive integers.

**Garner (mixed-radix) decoding with 256 first.** — ESTABLISHED PRINCIPLE (Garner's mixed-radix conversion). The builder (`code/x1/src/xcore.hpp`, `decode_garner`) and the verifier's independent self-test model (`code/verifier/selftest.py`, `garner_decode`) compute digits a_i ∈ [0, m_i) with a₁ = r₁ mod 256 and a_i = ((r_i − a₁ − m₁a₂ − …)·(m₁⋯m_{i−1})⁻¹) mod m_i, evaluate V = a₁ + m₁(a₂ + m₂(a₃ + …)) ∈ [0, P_c) by Horner's rule, and subtract P_c if V ≥ P_c/2. That lands in I.

**Why "256 first" gives exactly I.** — PROJECT DERIVATION. With *centred* digits instead (the form used by arXiv:2610.05059 and by the A2A scripts), a₁ ∈ [−128, 127] and a_i ∈ [−(m_i−1)/2, (m_i−1)/2] for the odd m_i. Write P′ = P_c/256 (odd). Then

- max V = 127 + 256·(P′ − 1)/2 = 128P′ − 1 = P_c/2 − 1,
- min V = −128 − 256·(P′ − 1)/2 = −128P′ = −P_c/2,

and the digit representation is unique, so centred mixed radix with 256 first is a bijection onto exactly I. Both implementations therefore decode to the same interval. Checks: exhaustive base extension {256, 255} → 253 over V ∈ [−P, P] is correct exactly on [−32640, 32639] (T3); 3000 random signed values recovered and base-extended (S9).

## 2. INT32 accumulator safety

### 2.1 The no-wrap limits on K — PROJECT DERIVATION (S4, T4)

A residue GEMM accumulates K products of int8 operands into a signed int32 initialised to 0. Requiring **every partial sum** to lie in [−2^31, 2^31 − 1], and noting that with constant-sign products the partial sums are monotone, so the final sum is the binding one:

| Operand set | Largest product magnitude | Binding side | Largest safe K |
|---|---|---|---|
| full-range (−128)(−128) | 16384 = 2^14 | positive: K·2^14 ≤ 2^31 − 1 | ⌊(2^31 − 1)/2^14⌋ = **131071** (K = 2^17 gives exactly 2^31) |
| mixed (−128)(127) | 16256 | negative: K·16256 ≤ 2^31 | ⌊2^31/16256⌋ = **132104** |
| centred odd moduli, \|r\| ≤ 127 | 16129 | either: K·16129 ≤ 2^31 − 1 | ⌊(2^31 − 1)/16129⌋ = **133144** |

T4 tests each limit and its successor: V1 (K = 131071) fits and N1 (K = 131072) does not; V3 (K = 132104, sum −2,147,482,624) fits and N2 (K = 132105) does not; V4/V5 (K = 133144, ±2,147,479,576) fit and N3/N4 (K = 133145) do not.

### 2.2 Why overflow cannot be tolerated — ESTABLISHED PRINCIPLE, checked in S4/T4

Two's-complement wrap computes in ℤ/2^32ℤ. Reduction modulo m commutes with wrap **iff m divides 2^32**. For modulus 256 a wrapped sum still has the correct residue; for every odd m in 3..255, 2^32 mod m ≠ 0 (S4), so a wrapped sum has the wrong residue. Example N1: the exact sum 2^31 wraps to −2^31; modulo 255 these are 128 and 127 (T4, which also lists all 20 moduli). Saturation would be wrong even modulo 256.

### 2.3 What the device did, and the rule adopted

On the qualified INT8→INT32 library paths, under all three backend settings, every valid vector V1–V5, V7, V8 was exact, every overflowing control N1–N4, N6 returned the two's-complement wrap prediction, the discriminator D1 returned 16,777,216 (wrap, not in-order saturation), and the wrapped N1 result was correct modulo 256 and wrong modulo all 19 odd moduli (`evidence/q1/eval/q1/{0,1,unset}.jsonl`; `evidence/q1/eval/decisions.json`, `E-Q1`). So overflow is **silent** and **corrupts odd-modulus residues**. Under `protocol/PROTOCOL-AMENDMENT-2.md` §2, wrap-consistent observations are scoped claims about the calls that ran and **never** license K beyond the no-wrap limits. Only 131071 / 132104 / 133144 are used.

### 2.4 Margins actually used — PROJECT DERIVATION

- Track C residue GEMMs have K = n and |operands| ≤ 128, so |sum| ≤ 2^14·n ≤ 2^28 for n ≤ 16384 (X1-SPEC §2); the pilots use n ≤ 4096, so |sum| ≤ 2^26.
- Track A, A1 limb GEMMs and A2 residue GEMMs: K = n ≤ 8192, |sum| ≤ 2^27 (`code/x1/src/atlas_a.cpp`, header).
- For reference only: GEMMul8 blocks K at 2^17 and carries a centred residue between blocks; the worst later block is 127 + 2^17·16129 = 2,114,060,415 ≤ 2^31 − 1 (margin 33,423,232). This holds for centred odd residues and would fail for full-range operands (N6) (S4, T4).

## 3. Track C: persistent residue chains

### 3.1 The chain and the two arms (X1-SPEC §3)

Y_0 = X, Y_j = Y_{j−1}·M_j (j = 1..d), F = Y_d, all n×n integer matrices with entries in [−128, 127].

- **C2 (persistent).** Convert X and every M_j to centred residues per channel. Each step is one residue GEMM per channel followed by centred re-reduction. Decode once, after step d.
- **C1 (per-step reconstruction baseline).** After every step j < d, decode each entry to V_j ∈ I, **materialise** it as an int192 integer, and re-convert V_j to centred residues for the next step. Decode after step d as in C2.

### 3.2 Final-only principle — ESTABLISHED PRINCIPLE, checked in T2 and S9

The map ℤ → ℤ/P_cℤ ≅ ∏ ℤ/m_iℤ is a ring homomorphism, and a GEMM uses only additions and multiplications. So the C2 residue state after step j is exactly (Y_j mod m_i)_i, centred, **whatever the size of Y_j**. Intermediates may exceed I, or wrap around it, any number of times without harm. The decoded output is rep(F), which equals F **if and only if F ∈ I**.

If F ∉ I the decoded value is rep(F) ≠ F: it is inside I, congruent to F, and nothing signals the error (S9 depth 8; T2 forward-only chain; the W control, §3.8). Machine-checked witnesses that intermediates may exceed I while the final value is exact: an all-INT8 unimodular chain over {256, 255} (P = 65,280) whose peak intermediate is 2^60.7 ≈ 2^45.7·P/2, and a full-range chain over 8 moduli with peak 2^77.0 (T2).

### 3.3 Final-result equivalence vs materialised intermediates — PROJECT DERIVATION

**C1 and C2 have identical residue states at every step.** rep(Y_j) ≡ Y_j (mod P_c), so its centred residues equal those of Y_j. Re-conversion in C1 therefore reproduces exactly the residue tuple C2 holds at that point, and by induction the two arms carry the same residues after every step. Their final outputs are both rep(F); they agree with each other always, and with F whenever F ∈ I.

**The intermediates C1 materialises are rep(Y_j), not Y_j.** They equal the true intermediate only where Y_j ∈ I. Elsewhere they are correct representatives but **not true values**. The verifier (`protocol/VERIFIER.md` §4; `protocol/PROTOCOL-AMENDMENT-1.md` §2.3) separates the two properties:

| Check | Applies to | Decision |
|---|---|---|
| **FRE** | final output, both arms | F̂ = F entrywise |
| **MIE** | C1 steps 1..d−1, entries with Y_j ∈ I | V_j = Y_j |
| **DRE** | C1 steps 1..d−1, every entry | V_j ∈ I **and** V_j ≡ Y_j (mod m_i) for every i |

Because the m_i are pairwise coprime and the representative in I is unique, "V ∈ I and V ≡ Y mod every m_i" holds iff V = rep(Y). Congruence alone is never accepted: an off-by-P_c value is congruent modulo every m_i but lies outside I, and DRE rejects it (self-test negative controls, `evidence/verifier-precomputed/selftest_results.json`). On the exact CPU model, 65 of 80 C1 intermediate decodes on a unimodular chain are wrong integers while the final value is exact (T2).

Persistence is therefore not merely "as good as" per-step reconstruction for ring-only chains: it gives the same final result, and per-step reconstruction adds no depth (T2; correction C-13 in §6).

### 3.4 Worst-case growth and maximum depth — PROJECT DERIVATION (T1), CORRECTION of A2A §7

For full-range INT8 operands, every entry of Y_d lies in the exact attainable interval

- d odd: [−127·128^d·n^d, +128^(d+1)·n^d];
- d even: [−128^(d+1)·n^d, +127·128^d·n^d].

The maximum magnitude 128^(d+1)·n^d is attained by all-(−128) operands, with sign (−1)^(d+1). The largest depth whose worst case is decodable, d_max, from T1 (all four decoding conventions agree in every tabulated case):

| c | n = 8 | n = 1024 | n = 4096 |
|---|---|---|---|
| 8 | 5 | 3 | 2 |
| 20 | 14 | 8 | 7 |

These are worst-case bounds; the TL and G classes below go deeper by using structure or measured norms.

### 3.5 Admission labels (PROTOCOL-AMENDMENT-1 §2.2)

Each configuration is labelled before any run:

| Label | Condition | Role |
|---|---|---|
| ADMITTED-F | a norm bound B (§3.7) fits I at every required point | exactness test |
| ADMITTED-S | an exact algebraic identity, checked on the CPU, fixes the operator product as a known Q, and max\|X\|·‖Q‖₁ fits | exactness test, positive control |
| ADMITTED-E | the exact value at every required point is computed and lies in I | exactness test (not used in X1) |
| CERTIFIED-NEGATIVE | an exact computation shows a required point outside I | negative control: the verifier must flag it |
| UNCERTIFIED | none of the above | not run as a test or control |

Required points: the final value for C1 and C2. C1's intermediates are checked by MIE/DRE, not admitted.

### 3.6 TL: certified cancellation chain (positive control) — PROJECT DERIVATION

**Construction (X1-SPEC §3.1).** n even, m = n/2. Operators are block-unimodular, T(E) = [[I, E], [0, I]] for odd j and L(F) = [[I, 0], [F, I]] for even j, with E, F ∈ [−127, 127]^(m×m) from the counter-based generator. Their inverses T(−E) and L(−F) are also INT8. The chain is X·M₁⋯M_k·M_k⁻¹⋯M₁⁻¹, so d = 2k and **the exact final value is X**, with |X| ≤ 128 ≤ P_c/2 − 1. X has X₀₀ = −128 and its last row all −128, so the full signed range is exercised. By symmetry Y_{k+i} = Y_{k−i}.

**Certificate (`code/verifier/certify_tl.py`).** (a) INT8 range of all operands; (b) structural check: each inverse is the negated block, and M_j·M_j⁻¹ = I exactly, on rows R4 and in full; (c) window: carry the four seeded rows R4 exactly through the forward half, let j₀′ be the first step with max over R4 of |Y_j| ≥ 2^16·P_c/2, and set k = j₀′ + 1. A row subset bounds the full maximum from below, so the window steps k−1, k, k+1 certainly hold entries ≥ 2^16·P_c/2. (a) and (b) together prove F = X, which gives the label ADMITTED-S with Q = I.

| c | log2(P_c/2) | j₀′ | k | d | min window excess (bits) | R4 peak log2\|Y\| | full-matrix peak |
|---|---|---|---|---|---|---|---|
| 8 | 62.575 | 7 | **8** | **16** | 20.28 | 93.58 | 95 bits |
| 20 | 154.371 | 16 | **17** | **34** | 24.91 | 189.98 | **191 bits** (step 17) |

Sources: `evidence/verifier-precomputed/tl_certificate_n1024_c8.json`, `…_c20.json`; full-matrix peaks from the verifier's exact recomputation in `evidence/c-p2/verify/TL-c8-C1.json` and `TL-c20-C1.json`. At c = 20 the peak intermediate has bit length 191, against log2(P_20/2) = 154.37: about 36 bits above the interval. At step 17 every one of the 1,048,576 entries is outside I. Across steps 1–33 there are 5,775,804 entries outside I (steps 14–20) and 28,827,204 where MIE applies. The R4 growth per GEMM is 10.4–11.1 bits, consistent with Amendment 1's planning model log2(73.6·√m) = 10.70 at m = 512 (that model's own fit, [K7], is not in this package).

**Why a norm bound cannot admit TL.** — PROJECT DERIVATION. Every TL operator contains the identity, so ‖M_k‖₁ ≥ 1 and ‖M_k‖_∞ ≥ 1. Hence either norm bound on the final value is at least the corresponding bound on every prefix, which is at least max|Y_j| at the window, which the certificate shows is ≥ 2^16·P_c/2. So ADMITTED-F is impossible for TL, and only the structural route admits it. This is the content of correction C-22 (§6).

### 3.7 G: bounded growth (economics) — PROJECT DERIVATION

**Bound (X1-SPEC §3.3).** B = min(max|X|·∏‖M_k‖₁, ‖X‖_∞·∏‖M_k‖_∞), computed exactly in integers from the generated operators.

Validity (ESTABLISHED PRINCIPLE: induced norms are submultiplicative): |Y_d[i][j]| ≤ max|X|·Σ_l |(M₁⋯M_d)[l][j]| ≤ max|X|·∏‖M_k‖₁, and max|Y_d| ≤ ‖Y_d‖_∞ ≤ ‖X‖_∞·∏‖M_k‖_∞. G operators have ‖M_k‖ ≥ 1, so the final bound dominates every prefix bound, and all C1 intermediates are inside I by admission.

c_min is the smallest c ∈ 8..20 with B ≤ P_c/2 − 1 (`code/verifier/plan_g.py` → `evidence/verifier-precomputed/g_plan.json`; the builder's independent computation agreed, `protocol/X1-SPEC-RULINGS-1.md` item 8). The column-sum form is the smaller bound at every point.

| n | d | log2 B | c_min | margin at c_min (bits) | fits at c_min − 1? |
|---|---|---|---|---|---|
| 1024 | 2 | 26.464 | **8** | 36.11 | (8 is the lowest c allowed) |
| 1024 | 8 | 84.777 | **11** | 1.27 | no |
| 4096 | 2 | 30.053 | **8** | 32.52 | (8 is the lowest c allowed) |
| 4096 | 8 | 99.204 | **13** | 2.32 | no |

The bound is sufficient, not tight. At n = 1024, d = 8 the exact chain peaks at 63 bits against log2 B = 84.8 (`evidence/c-p1/verify/G-n1024-d8-c11-C1.json`, `max_bits`).

### 3.8 W: certified negative control — PROJECT DERIVATION

n = 1024 = 2^10, c = 8, X and every M_j all −128. Every entry of Y_d is a sum over n^d paths of products of d+1 factors −128, so

Y_d = (−128)^(d+1)·n^d,  |Y_d| = 2^(17d+7).

Y₁ = 2^24, Y₂ = −2^41 and Y₃ = 2^58 lie in I_8 (log2(P_8/2) = 62.575), so d_max = 3. Y₄ = −2^75 = −37,778,931,862,957,161,709,568 does not, so d = 4 is CERTIFIED-NEGATIVE. The decoded representative is

rep(Y₄) = Y₄ + 2749·P_8 = **−2846940137119785728** (log2|rep| = 61.30),

with centred residues (256: 0, 255: −8, 253: −98, 251: 1, 247: −8, 241: −8, 239: −85, 233: 107). The closed form is confirmed by an exact one-row chain through the generated operators (`code/verifier/expected_w.py` → `evidence/verifier-precomputed/w_expected_n1024_c8_d4.json`). A correct system must return this representative, and the verifier must flag it. For C1, steps 1–3 are inside I, so MIE applies to them (`protocol/X1-SPEC-RULINGS-1.md` item 5).

### 3.9 Operations not implemented here (for completeness)

Rescaling, base extension and nonlinear operations were **not** implemented in this project. Addendum §3.3 (T3) records their exact preconditions, which apply at each point where such an operation is used, not globally:

- exact division by a basis modulus (the RnsDrop map v ↦ (v − [v]_q)/q) needs no interval;
- base extension needs the value inside the source basis' interval at that point;
- sign, compare, ReLU and max need the value in I plus cross-channel information.

## 4. Track A (design; not executed on hardware)

Inputs are signed w-bit, w ∈ {16, 32}, with n = K ∈ {1024, 8192}. The output C = A·B must be exact (X1-SPEC §4). The extreme value H = K·q², q = 2^(w−1), is attained (S1).

**A0, FP64 on split integers.** — PROJECT DERIVATION on ESTABLISHED PRINCIPLE (binary64 represents every integer of magnitude ≤ 2^53).
- w = 16: |products| ≤ 2^30, so the dot product is exact for K ≤ 2^23 (T5, correction C-17).
- w = 32: split x = 2^16·hi + lo with hi = ⌊x/2^16⌋ ∈ [−2^15, 2^15) and lo ∈ [0, 2^16). Each of the four partial products has magnitude < 2^32, so with K ≤ 8192 every partial sum satisfies |·| ≤ 2^32·2^13 = 2^45 < 2^53. Recombination hh·2^32 + (hl + lh)·2^16 + ll is done in int128 (`code/x1/src/atlas_a.cpp`).

**A1, offset limbs.** — PROJECT DERIVATION (S5). A full-range signed w-bit value cannot be written as w/8 signed int8 digits: two digits reach only 127·256 + 127 = 32639 < 32767. And the library GEMM is signed-only. So each operand uses T = w/8 limbs: s_t = byte_t(x) − 128 ∈ [−128, 127] for t < T−1, and the top limb is the signed top byte. Then x = Σ_t 256^t·s_t + K₀ with K₀ = 128·Σ_{t<T−1} 256^t. Therefore

C_ij = Σ_{t,u} 256^(t+u)·(S_t(A)·S_u(B))_ij + K₀·(Σ_l s(a_il)) + K₀·(Σ_l s(b_lj)) + n·K₀²,

where s(·) = x − K₀. This needs T² INT8 GEMMs (4 at w = 16, 16 at w = 32) plus rank-one corrections. Each limb GEMM has |sum| ≤ 2^14·K ≤ 2^27. S5 verified the identity on 2000 random int16 pairs.

**A2, modular.** — PROJECT DERIVATION. Decoding into I is exact iff the output range [−K·q(q−1), K·q²] ⊆ I, i.e. **n·2^(2w−2) ≤ P_c/2 − 1** (the negative end is then automatically inside). The minimum c is **6 for w = 16** and **10 for w = 32**, at both n = 1024 and n = 8192 (X1-SPEC §4; `protocol/VERIFIER.md` §5). This agrees with the channel counts of S3 at K = 1024 (6 and 10 also meet the 256^c lower bound there).

No Track A run was executed on hardware (`REPORT.md` §5.7). The verifier's Track A paths were exercised only on synthetic run directories (`evidence/verifier-precomputed/selftest_results.json`).

## 5. Verifier exactness and Freivalds bound

**Exact big-integer products in binary64** (`protocol/VERIFIER.md` §3; `code/verifier/xexact.py`). Integers are stored as 16-bit limbs with a sign word, and products are formed with float64 GEMMs. If a limb matrix L (|entries| ≤ 2^16 − 1) multiplies an integer matrix M (|entries| ≤ M_max) over inner dimension K, every exact partial sum in any order satisfies |Σ| ≤ (2^16 − 1)·M_max·K.
- ESTABLISHED PRINCIPLE (IEEE 754): every integer of magnitude ≤ 2^53 is representable, and an add, multiply or FMA whose exact result is representable returns that result. By induction every intermediate is exact, whatever the blocking, the order or the use of FMA. This assumes the BLAS forms a sum of the K products (no Strassen-type algorithm).
- PROJECT DERIVATION: the bound is asserted at run time before every product. The bounds that occur are < 2^36 for chain steps (|M| ≤ 128, K ≤ 8192) and < 2^45 for Track A and the Freivalds products. `selftest_results.json` includes dgemm-at-bound comparisons against exact integer products. The representation has no width limit, so the 191-bit TL intermediates are handled exactly.

**Freivalds check** (n > 1024). The check is F̂·r = X·(M₁·(…(M_d·r))) in exact integers, with r_v[l] = UNI(1, 13+v, l, 0, 0, 2^32 − 1), v ∈ {0, 1} (`protocol/X1-SPEC-RULINGS-1.md` item 1). — ESTABLISHED PRINCIPLE (Freivalds): for a fixed nonzero error matrix E, pick E_il ≠ 0. Conditional on the other entries of r, at most one of the 2^32 values of r_l makes (E·r)_i = 0. So one vector misses E with probability ≤ 2^−32, and two independent vectors with probability ≤ 2^−64.
- **Scope:** the vectors are seeded and public, so the bound covers errors that do not depend on r (implementation faults), not adversarial outputs (`protocol/VERIFIER.md` §10 item 12).
- Every error, wherever it lies, is covered probabilistically. The 16 seeded rows R16 are also checked exhaustively; this works because row i of every Y_j depends only on row i of X (row locality).

## 6. Corrections made during the project — CORRECTION

Each line gives the preliminary statement, its source, the correction and the evidence. "Preliminary analysis" means the pre-A2A planning documents (not included). "A2A" means `protocol/A2A-report.md`; "Add." means `protocol/A2A-ADDENDUM-1.md`.

| # | Preliminary statement (source) | Correction | Evidence |
|---|---|---|---|
| C-1 | lcm(1..256) ≈ 2^365 (preliminary analysis) | 2^362.83 (bit length 363) | S3; A2A §1.3 |
| C-2 | INT64 at K = 1024 needs 19 INT8 channels (preliminary) | 18 are necessary and sufficient, even with asymmetric decoding: any 17 moduli ≤ 256 have lcm ≤ 256^17 = 2^136 < 2^137 − 2^73 + 1. No coprimality is needed for the lower bound | S3 |
| C-3 | INT4 at K = 1024 needs 6 channels (preliminary) | 5; no 4 moduli ≤ 16 suffice (max lcm 34320 < 122881) | S2 |
| C-4 | three INT4 Karatsuba passes give an INT8 product (preliminary) | not expressible on INT4 units: the middle operand needs 5–6 signed bits | S5 |
| C-5 | "lower limbs unsigned, high limb signed" (preliminary audit) | correct but incomplete: the library INT8 GEMM is signed-only, so an offset correction (A1) or an extra digit is needed | S5 |
| C-6 | output width 2w + log2 K (preliminary audit) | sufficient; exact for power-of-two K, up to one bit loose otherwise (w = 8, K = 3 needs 17, not 18) | S1 |
| C-7 | arXiv:2609.27831: K ≤ 133146 for \|r\| ≤ 127 | exact maximum **133144** (133145·16129 > 2^31 − 1). Harmless there, since that work caps K at 133000 (as read by A2A) | S4, T4; A2A §1.4 |
| C-8 | Ozaki II, eq. (19): 16-modulus list without 241 | GEMMul8's table and arXiv:2603.10634 include 241; probably a typo or an older table; minor | A2A §1.8; S8 (GEMMul8 list) |
| C-9 | chain bound \|Y\| ≤ (127n)^d·127 (A2A §7) | false for full-range INT8: the bound is 128^(d+1)·n^d, attained, with sign alternating in d (§3.4). 127 is correct only for operands in [−127, 127] | T1; Add. §3.1 |
| C-10 | 127-based d_max | overstates d_max by exactly one GEMM in 3 of 90 tabulated and 308 searched (k, n) pairs; never by more | T1 |
| C-11 | c = 20, n = 8: d_max "about 15" (A2A §7) | **14** under every convention (2^157 > P/2 ≈ 2^154.37) | T1 |
| C-12 | "silent-overflow failure mode", "silent failure past P" (A2A §0, §7) | the failure is the **final** value (or a materialised, rounded, compared or base-extended value) leaving the decoding interval [−P/2, P/2 − 1], not exceeding P; intermediate excursions are harmless for ring-only chains | T2; Add. §3.2 |
| C-13 | "depth before reconstruction is forced" (A2A §7) | for exact-integer chains, mid-chain decoding does **not** extend depth: it preserves the residue class. Only rescaling, basis growth while in range, or a larger basis does | T2; Add. §3.2 |
| C-14 | planner bound B_d = max\|X\|·∏(row-sum norms) (A2A §4) | invalid for right multiplication (n = 4 counterexample: 64,516 > 16,129). Use max\|X\|·∏‖M_k‖₁ or ‖X‖_∞·∏‖M_k‖_∞ (§3.7). The row-sum form in arXiv:2610.05059 is valid there because it multiplies on the left | T5; Add. §3.5 E3 |
| C-15 | K = 131072 listed as a correctness test (A2A §6) | it is negative control N1 (sum 2^31). Tests split into valid V1–V8, controls N1–N6 and discriminator D1 | T4; Add. §3.4 |
| C-16 | 127 + 2^17·16129 = 2,113,994,879 (A2A §1.4) | **2,114,060,415**; the stated margin 33,423,232 was right | T4 |
| C-17 | FP64-exact int16 GEMM for K < 2^23 (A2A §4) | K ≤ 2^23 suffices (\|partial sums\| ≤ 2^53); the original was conservative by one | T5 |
| C-18 | S9 prototype on "INT8 matrices" (A2A §1.8) | its operands were in [−127, 127]; −128 was never exercised. S9 "depth" counts matrices, so "depth 8" is 7 GEMMs | T1, T5 |
| C-19 | "99 exact-integer assertions" (A2A §0) | 4 of the 99 are labels whose substance is asserted elsewhere (precision note) | T5 |
| C-20 | decoding-interval requirement stated globally (A2A §4) | it applies per point: final value for C2; final value plus MIE/DRE scoping for C1; each base-extension point for rescaling chains (§3.3, §3.9) | T3; Add. §3.3 |
| C-21 | wrap observed in Q1 may license K beyond the no-wrap limits (Amendment 1 §3.3) | withdrawn: no-wrap limits only; wrap observations are scoped claims (§2.3) | `protocol/PROTOCOL-AMENDMENT-2.md` §2; `evidence/q1/eval/decisions.json` |
| C-22 | admit Track C only if a norm bound fits, and treat rejected configurations as negative controls (REVISED-PROTOCOL §6.2, §6.4) | this excludes the TL positive control, which is exactly decodable, and would have called it a negative control. Replaced by the labels of §3.5 | `protocol/PROTOCOL-AMENDMENT-1.md` §2.2; derivation §3.6 (Amendment 1's own [K3] check output is not in this package) |
| C-23 | TL planning values (k, d) = (9, 18) at c = 8 and (18, 36) at c = 20, n = 1024 (Amendment 1 §2.1) | certified (8, 16) and (17, 34); the certificate, not the planning table, fixes k | tl_certificate JSONs; `protocol/X1-SPEC-RULINGS-1.md` item 7 |
| C-24 | TL c = 20 intermediates of about 2^184 (assumption in the verifier's brief) | bit length 191 at step 17. This fits int192 only just, which matters for any fixed-width reference at larger n; the verifier has no width limit | `protocol/VERIFIER.md` §10 item 7; `evidence/c-p2/verify/TL-c20-C1.json` |

Confirmed without change (T5): log2 P_c values; the K = 22 witness and K = 23 collision for 4-bit channels; the whole safe-K table of A2A §1.4; c = 20, n = 1024 → d_max = 8; the final-only principle; the GEMMul8 carried-residue bound of 127. Non-mathematical corrections (wall time, energy and resource limits, memory estimates; Add. §1–2, E4, E6, E7, E12) are not repeated here.

## 7. Statements in the sources that this package cannot verify

These are reported as claims. No script output in this package checks them:

1. **External papers.** The quoted text of arXiv:2609.27831 (133146; the 133000 cap), Ozaki II eq. (19), arXiv:2603.10634 and arXiv:2610.05059 (planner conditions, 49-moduli pool, accuracy figures, and the claim that GEMMul8 rejects GEMMs with 2^18 or more columns, which A2A could not find at the pinned revision). The paper texts are not included. Only the arithmetic facts (e.g. 133144, the 49-modulus greedy pool of log2 341.88) are checked, in S3/S4.
2. **GEMMul8 source-level facts** (the moduli table, `log2P` constants, 2^17 K-blocking, `mod_small` and `center_reduced` behaviour). They were checked against the pinned source, which is not redistributed here. Without that file, re-running the scripts reproduces 76 of 99 (S8 skipped) and 96 of 98 checks, with identical output apart from the skipped lines. The fast-mode Cauchy–Schwarz argument also relies on device-side directed rounding that was never verified.
3. **Amendment 1 certificate checks [K1–K7]**: the 16 small TL configurations, the exclusion margins of [K3], the rounding contracts [K5], base-extension variants [K6] and the growth fit [K7]. Their script and output are not in the package. The n = 1024 TL certificates and the derivation in §3.6 are.
4. **Device instruction semantics.** Wrap was observed on specific library calls and settings (§2.3). This is not an instruction-level guarantee for other shapes, solutions or backends.
5. **`protocol/VERIFIER.md` §8**: "exact G values at n = 4096, d = 8 reach only 64 bits". No n = 4096, d = 8 run is in the package.

## 8. Reproducing the checks

All checks use the standard library, except the verifier tools, which need numpy. Run them with `python3 -I`:

```
python3 -I code/a2a/atlas_bounds_check.py                              # S1–S9 (S8 needs GEMMul8 table.hpp as argument 1)
python3 -I code/a2a/addendum1_checks.py protocol/A2A-report.md          # T0–T5 (two checks need table.hpp as argument 2)
python3 -I code/verifier/certify_tl.py; python3 -I code/verifier/plan_g.py; python3 -I code/verifier/expected_w.py
```

By default the verifier tools write into an `out/` directory next to themselves; `certify_tl.py`, `plan_g.py` and `expected_w.py` accept `--outdir`. Compare their output with `evidence/verifier-precomputed/`.
