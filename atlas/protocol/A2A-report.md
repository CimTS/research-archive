# Project Atlas — A2A report: arithmetic representation and existing-implementation qualification

**Phase:** A2A (source inspection, exact mathematical verification, planning). **Prepared:** 2026-12-05.
**Researcher:** Claude (A2A role). **No GPU was executed.** No library was built or linked, no device kernel was written, and no runtime query touched a GPU.
**Disposition:** **PARTIAL** (justification in §12).

All paths are relative to the A2A working directory. The citation keys are:

| Key | Meaning |
|---|---|
| **[G …:L]** | GEMMul8 at commit `d8d390125964c7f1c60d5f1e0e5d9656e5614852`, under `sources/gemmul8/GEMMul8/` |
| **[R …:L]** | ROCm `rocm-libraries` at tag `therock-10.2` = commit `8faffed0f978198ccf6fcfbd57e8db6afc83f35f`; individual files are under `sources/rocm-libraries-therock-10.2/` |
| **[P&lt;id&gt; L]** | Line of `sources/arxiv-<id>/paper.txt` (pdftotext of the arXiv PDF) |
| **[E file]** | My own script output in `evidence/` |
| **[D file]** | Official documentation snapshot in `sources/docs/` |

Superscripts are flattened by pdftotext (for example, "217" in a paper means 2^17).

---

## 0. Most important findings (read first)

1. **The arithmetic claims in the audit are correct.** I re-derived every one independently with 99 exact-integer assertions [E atlas_bounds_check.out]. I found these refinements:
   - **18 eight-bit moduli are necessary for INT64 K=1024 under asymmetric decoding too, not only centered.** Any 17 moduli ≤256 have lcm ≤ product ≤ 2^136, which is less than the interval size 2^137−2^73+1. The "≤256^17" argument does not need pairwise coprimality, because lcm ≤ product always holds (§1.3).
   - **K=22 centered decoding has an explicit wrong-answer witness.** The value 22·(−128)² = 360448 decodes to −360272. The INT4 K=1024 case needs exactly 5 channels; I checked by exhaustive search that no four moduli ≤16 suffice.
   - **Signed limb packing is harder than the handoff states.** A full-range signed int16 cannot be written as two signed int8 digits: the maximum is 127·256+127 = 32639 < 32767. The same holds for int32/int64 and for INT4 digits. rocBLAS `gemm_ex` accepts only signed i8×i8→i32 [R projects/rocblas/library/src/blas_ex/rocblas_gemm_ex_kernels.cpp:577-579]. So positional decomposition needs an offset/bias correction, which I verified, or one extra digit (§1.5).
   - **"Three-pass INT4 Karatsuba for INT8" is not expressible on INT4 hardware.** The middle operand needs 5–6 signed bits (§1.5).
   - **The INT4 2× peak applies only to the K=32 instruction form.** The RDNA4 builtin table gives `iu4 16x16x16` the same ops/cycle as `iu8`; only `iu4 16x16x32` doubles it [D ROCm Optimization Guide, RDNA4 dense WMMA builtins (saved copy):580-610].
2. **Gemini's numeric errors are confirmed:**
   - lcm(1..256) ≈ 2^362.83, not 2^365.
   - The INT64 channel count is 18, not 19.
   - The INT4 K=1024 channel count is 5, not 6.
   - Peak specifications for the R9700 match the official AMD page [D AMD Radeon AI PRO R9700 product page (saved copy)].
   - **No official FP64 peak is published** on the AMD R9700 or RX 9070 XT pages I retrieved, so a native-FP64 ratio cannot be sourced; it must be measured.
3. **Prior art already covers the headline Track B question on the same chip family.**
   - arXiv 2603.10634 (Uchino, Ozaki, Imamura; v2) benchmarked GEMMul8 on an **AMD Radeon RX 9070 XT (gfx1201) with ROCm 7.2.1** [P2603.10634 540-541]. It reports that on such low-FP64 GPUs "all emulation schemes provide substantially higher throughput than native FP64 DGEMM even for m = n = k = 1024" [P2603.10634 573-576].
   - Its AMD numbers are plot-only. It does not name the AMD BLAS backend, and its accuracy plots are from an NVIDIA GPU [P2603.10634 555-563].
   - So "is GEMMul8 faster than native FP64 on gfx1201" is **largely superseded**. An Atlas Track B experiment would add value only by doing the following on the R9700: verifying the backend and dispatch, measuring accuracy against independent high-precision references, and separating cold from amortized cost.
4. **GEMMul8 already supports gfx1201 explicitly at the source level, at the pinned revision:**
   - device code guards list `__gfx1200__`/`__gfx1201__` [G src/oz2/mod/mod_core.hpp:62-73];
   - OCP (non-FNUZ) FP8 types are selected for every architecture except gfx94x [G src/oz2/common/self_hipify.hpp:368-387];
   - the HIP INT8 path calls `hipblasGemmStridedBatchedEx` (i8→i32, `HIPBLAS_COMPUTE_32I`) [G src/oz2/common/matmult.hpp:14-47; self_hipify.hpp:30-33,343-350].

   Compilation was **not** verified: the research host has no HIP SDK, hipcc, rocBLAS, hipBLAS or hipBLASLt (§3.1).
5. **The dispatch on gfx1201 is non-trivial and must be verified at run time.**
   - rocBLAS defaults to trying **hipBLASLt first on gfx1200/gfx1201** for every GEMM data type, and falls back to Tensile on failure [R projects/rocblas/library/src/include/handle.hpp:308-346; tensile_host.cpp:1287-1384].
   - hipBLASLt ships gfx1201 INT8 (`I8II`) logic that uses `MatrixInstruction [16,16,16,1]`, including an analytical "Origami" library for the TN layout GEMMul8 uses.
   - For **FP64 it ships only four exact-size "Equality" entries (1024–4096 square), all non-matrix-instruction (VALU) kernels** [R hipblaslt gfx1201 listings; Equality/gfx1201_Cijk_Ailk_Bljk_D_B_UserArgs.yaml:112,183].
   - rocBLAS has no gfx1201 Tensile assembly logic. Its comments say consumer RDNA has no size-tuned FP32/FP64 logic and "Tensile falls back to a source kernel" [R rocblas_gemm_ex.hpp:235-238].
   - **The quality of the native FP64 baseline on gfx1201 is therefore an open, measurable risk.** A slow fallback kernel would inflate any emulation "speedup".
6. **Track C is the least-covered and most distinctive direction.**
   - arXiv 2610.05059 ("You Only Convert Twice", Ren, v1) implements persistent INT8 residue chains on NVIDIA only. It has no public code, never mentions AMD, has no formal accuracy guarantee, and its accuracy degrades at depth 8 (§5).
   - A minimal **exact-integer** residue chain tests the core deferred-reconstruction hypothesis with no floating point. My CPU prototype shows exactness, the silent-overflow failure mode, and that exact base extension and rescaling are well defined (§1.8, §7).

---

## 1. Corrected mathematical analysis and exact bounds (deliverable 1)

**How this was checked.** My checker is `scripts/atlas_bounds_check.py` (standard library only, run with `python3 -I`). It was written independently of the handoff's `verify_bounds.py`, which I did not modify or import. The output is [E atlas_bounds_check.out]: 99 checks passed. Section labels S1–S9 below refer to that output.

**Terms used.**
- *Sufficient*: a construction that works.
- *Necessary*: a proven lower bound.
- *Attainable*: an explicit operand witness exists.

### 1.1 Dot-product extrema and output widths (S1)

**Exact ranges.** For signed w-bit operands, q = 2^(w−1). A single product lies in [−q(q−1), q²]. A K-term dot product lies exactly in [L, H] = [−Kq(q−1), Kq²]. Both ends are **attainable** (all operands −q gives H; −q·(q−1) gives L).

**Minimal two's-complement output width at K=1024** (necessary and sufficient for full-range inputs):

| w | 4 | 8 | 16 | 32 | 64 |
|---|---|---|---|---|---|
| exact signed width at K=1024 | 18 | 26 | 42 | 74 | 138 |

This equals 2w+10 and confirms A1's widths.

**General K.** 2w+⌈log2 K⌉ is always sufficient and is exact for powers of two. Otherwise it can over-estimate by one bit: for example, w=8, K=3 needs 17 bits, not 18. I checked all w ∈ {4,8,16,32,64} and K ≤ 4096.

**Other operand types.** Unsigned and mixed signed×unsigned extrema are tabulated in S1.

### 1.2 Four-bit residue channels (S2)

**Capacity.**
- The combined capacity of any channel set with moduli ≤16 is lcm(set), which divides lcm(1..16) = 720720 (19.459 bits).
- [16,9,5,7,11,13] is a pairwise-coprime basis that attains it.

**INT8 dot products, K=21/22/23:**
- **K=21:** centered decoding works.
- **K=22:** the interval [−357632, 360448] (718081 values) fits under an asymmetric decoding interval. Centered decoding fails even with the most favourable even-M tie convention.
  - Witness: 360448 = 22·(−128)² decodes centered to −360272.
- **K=23:** the interval size 750721 exceeds 720720, so no decoding rule over moduli ≤16 is injective (pigeonhole).
  - Explicit collision: 363088 = 22·(−128)(−128) + 24·110 and −357632 = 22·(−128)(127) + 0·0. Both are attainable with K=23 INT8 operands, and their difference is 720720.
  - Extra zero products extend the collision to every K > 23.
  - These statements assume the same residue tuple and no extra information, as the audit states.

**Full-range INT16 product.** It is not recoverable from these channels: 0 = 0·0 and 720720 = 720·1001 are both int16 products with identical residues.

**INT4 at K=1024.**
- The interval is [−57344, 65536].
- Centered decoding needs M > 131072; [16,13,11,9,7] gives 144144.
- **Four channels are impossible even asymmetrically:** an exhaustive search over all 4-subsets of 2..16 gives a maximum lcm of 34320, below the 122881 values needed.
- **Five channels are therefore necessary and sufficient.** A1's six were sufficient but not minimal.

**Largest K that a full 4-bit tuple can decode:**

| Operands | Centered | Asymmetric |
|---|---|---|
| INT8×INT8 | 21 | 22 |
| INT4×INT4 | 5630 | 6005 |

### 1.3 Eight-bit channels (S3)

**Capacity of all moduli ≤256.** lcm(1..256) has bit length 363 and log2 = 362.8278. **Gemini's "≈2^365" is wrong.**
- The greedy descending pairwise-coprime pool contains 49 moduli with product 2^341.88. This matches the "49 moduli, ≈2^342" statement in [P2610.05059 95]. The pinned GEMMul8 table holds only the first 20 (§2).

**INT64, K=1024:**
- H = 2^136. The interval size is 2^137 − 2^73 + 1.
- Centered decoding needs M > 2^137.
- The audit's 18-modulus list (= GEMMul8's first 18 moduli) has product ≈ 2^140.453, which suffices.

**Lower bound, valid without pairwise coprimality.**
- For any c channels with moduli ≤256, the CRT capacity is lcm ≤ product ≤ 256^c.
- At c = 17, 256^17 = 2^136, which is below **both** 2^137 (centered) and 2^137 − 2^73 + 1 (asymmetric).
- So 18 is necessary and sufficient under either decoding. Coprimality matters only for *attaining* lcm = product.
- **Caveat:** "≤256" is a contract about 8-bit residue *storage*. Wider moduli held as positional limbs inside a channel would escape it, at extra cost.

**Channel counts for other widths at K=1024.** The greedy prefix meets the 256^c lower bound in every case, so these counts are minimal:

| w | 4 | 8 | 16 | 32 | 64 |
|---|---|---|---|---|---|
| minimal channels, centered and asymmetric | 3 | 4 | 6 | 10 | **18** |
| A1's count | 3 | 4 | 6 | 10 | 19 |

### 1.4 INT32 accumulation (S4)

Safe K below assumes non-saturating signed int32, initialisation to 0, and that every partial sum must stay in range:

| Operand set | Product range | Safe K |
|---|---|---|
| signed INT8 [−128,127] | [−16256, 16384] | **131071** (2^17 overflows: 2^17·2^14 = 2^31) |
| centered residues, \|r\| ≤ 127 (odd m ≤ 255) | ±16129 | **133144** |
| unsigned residues [0,255] into **signed** int32 | [0, 65025] | **33025** |
| unsigned [0,255] into **uint32** | | 66051 |
| unsigned [0,254] (m ≤ 255) into signed int32 | | 33286 |
| signed INT4 [−8,7] | [−56, 64] | 33554431 |
| centered 4-bit residues, \|r\| ≤ 7 | ±49 | 43826196 |
| signed × unsigned INT8 (mixed limbs) | [−32640, 32385] | 65793 |

Notes on this table:
- **Error found in arXiv 2609.27831.** It gives K ≤ 133146 for |r| ≤ 127 [P2609.27831 164-167, 321-323]; the exact maximum is **133144**. The error is harmless because that implementation caps K at 133000.
- **GEMMul8 blocking.**
  - GEMMul8 blocks K at 2^17 = 131072 [G src/oz2/core/matmult.hpp:24-43]. It reduces the INT32 product modulo p between blocks and accumulates the next block with β=1 [G src/oz2/common/matmult.hpp:86-120].
  - With centered residues |r| ≤ 127 this is safe: 127 + 2^17·16129 = 2,113,994,879 ≤ 2^31−1, a margin of 33,423,232.
  - It would **not** be safe for full-range [−128,127] operands.
  - Modulus 256 is exempted from blocking [G matmult.hpp:40-41]. That is correct, because a wrap modulo 2^32 preserves residues modulo 256: the INT32 result is reduced by `int8_t(in)` [G src/oz2/mod/mod_hi2mid.hpp:26-27].
- **Wrap counterexample for odd moduli.**
  - Take K = 2^17 products (−128)(−128). The true sum is 2^31, which wraps to −2^31.
  - Modulo 255 these are 128 and 127, because 2^32 ≡ 1 (mod 255).
  - Wrap modulo 2^32 preserves residues modulo m **iff m divides 2^32**. I checked that 2^32 mod m ≠ 0 for every odd m in 3..255.
- **Residue storage.** Storing residues in [0,m) instead of centered form cuts the safe K by about 4× for a signed INT32 accumulator (33025 vs 133144). Centered storage is also what makes INT8 (signed) storage possible.

### 1.5 Positional limbs, signedness and pass counts (S5)

**Schoolbook product counts** are ⌈w/b⌉² for equal-width positional decomposition:

| w | 4 | 8 | 16 | 32 | 64 |
|---|---|---|---|---|---|
| INT8 limbs | 1 | 1 | 4 | 16 | 64 |
| INT4 limbs | 1 | 4 | 16 | 64 | 256 |

These are algorithmic counts, not lower bounds on circuits and not timing claims.

**Signed digits are insufficient.** n signed b-bit digits in radix 2^b cover [−2^(b−1)·S, (2^(b−1)−1)·S] with S = (2^(bn)−1)/(2^b−1). This always misses the top of the signed w = bn range: int16 as two int8 digits reaches only 32639. The same holds for int32/int64 with int8 or int4 digits; n+1 digits suffice.

Since rocBLAS accepts only signed i8 [R rocblas_gemm_ex_kernels.cpp:577-579], a native-library positional scheme must use one of three options:
- **(a)** unsigned low limbs. This is not expressible as `HIP_R_8I`; WMMA itself does support unsigned via `a_neg`/`b_neg` [D ROCm Optimization Guide, RDNA4 dense WMMA builtins (saved copy):559-567], but only in custom kernels.
- **(b)** the offset trick x = 256h + (l−128) + 128. It keeps n² signed products plus cheap linear (rank-1) corrections. I verified it on 2000 random int16 pairs.
- **(c)** one extra balanced digit, giving (n+1)² products.

**Karatsuba middle operand.**
- With 8-bit limbs, the middle operand (a1±a0) spans (−128, 382) or (−383, 127): 10 signed bits, or 9 for balanced digits.
- With 4-bit limbs it spans (−8, 22): 6 signed bits, or 5 balanced.
- **So "three INT4 passes for an INT8 product" is not executable on INT4 matrix hardware.** The middle pass needs an INT8 (or wider) pass or narrower limbs. A1's "3 passes → 2/3" row is therefore conditional on hardware that does not exist in this form.

**Per-pass accumulation.** Every limb product is an i8×i8 dot product, so §1.4 limits apply per pass. Recombination needs the full output width from §1.1, for example 138 bits for INT64 at K=1024.

### 1.6 Peak-ratio claims (S6)

At vendor peaks (INT8 383 TOPS, INT4 766 TOPS [D AMD Radeon AI PRO R9700 product page (saved copy)]), the ideal relative rate of p INT4 passes against one INT8 pass is 2/p (4 passes give 1/2; 2 passes tie). But per the RDNA4 builtin table, `iu4 16x16x16` runs 8192 ops / 8 cycles, the same as `iu8`, while only `iu4 16x16x32` runs 16384 ops / 8 cycles [D ROCm Optimization Guide, RDNA4 dense WMMA builtins (saved copy):580-610]. With the K=16 INT4 form, 4 passes give 1/4.

These are **conditional models**: equal sustained utilisation, the same operation-count convention, and zero packing, conversion, memory or reduction overhead. They do not establish architectural dominance in either direction. Similarly, 383/G TOPS is a ceiling for a G-pass INT8 scheme, not a prediction.

### 1.7 Hierarchical LUT composition (S7)

**Exactness is not the limit.**
- A single 256-entry 4×4 product table, plus shifts and adds, reproduces **all** 65536 unsigned 8×8 products exhaustively.
- It reproduces 200002 random and edge-case 16×16 products.
- With a two's-complement correction, it reproduces all signed int8×int8 products exhaustively.

**Cost is the limit.**
- A full single table for w=16 would need 2^32 entries × 32 bits = 16 GiB.
- The composed form needs 16 lookups plus adds and carries.
- The audit's statement (exact for arbitrary finite functions; cost, not logic, is the issue) is confirmed constructively. Gemini's categorical rejection was too strong.

### 1.8 Ozaki-II / GEMMul8 tables and bounds (S8) and the exact chain (S9)

**GEMMul8 moduli.**
- The INT8 real table [G src/oz2/common/table.hpp:17-36] is exactly the greedy descending pairwise-coprime prefix of length 20: 256, 255, …, 181, 179, 173. Its first 18 entries equal the audit's list.
- The INT8 complex moduli [G table.hpp:39-58] are pairwise coprime, and **every prime factor is ≡ 1 (mod 4)**. This is consistent with the 2M complex method needing √−1 mod p [G src/oz2/mod/complex_2m.hpp:72-86].
- The `log2P` constants [G table.hpp:297-315] equal, for every N=2..20, the float32 round-down of log2(P−1)/2 − 0.5, as the source comment states [G table.hpp:288].
  - Hence 2^(2·log2P) ≤ (P−1)/2.
  - Fast mode bounds row and column 2-norms of the scaled operands by 2^log2P [G src/oz2/scaling/fast/calc_sft.hpp:12-22].
  - By Cauchy–Schwarz, the exact integer product therefore lies in the centered CRT range.
  - This relies on device-side directed rounding (`__fsub_rd`, `__fadd_ru`, `Tsqr_add_ru`), which I did not verify at run time.

**Paper discrepancies.**
- Ozaki II eq. (19) lists 16 moduli without 241 [P2504.08009 421-427]. GEMMul8 and 2603.10634 [P2603.10634 136-145] include 241. This is minor, probably a paper typo or an older table.
- The paper's exactness condition q < 2^17 for INT8 [P2504.08009 438-440] agrees with §1.4.

**Exact-integer residue chain (S9, CPU).** Basis: the first 8 GEMMul8 moduli, log2 P = 63.58. INT8 matrices, INT32 accumulation with wrap modelled, and centered re-reduction after every product.
- **Depths 2–4:** a single final CRT reproduces the exact big-integer chain.
- **When the final magnitude exceeds P/2 (depth 8 here):** reconstruction is **silently wrong**; nothing signals the error.
- **Intermediates may exceed P:** a unimodular pair with intermediate 7·2^70 ≫ P still returns the exact final vector. This illustrates the audit's §5: only the final interval must be unique when nothing nonlinear happens between products.
- **Base extension:** centered mixed-radix (Garner) digits with modulus 256 first, the method of [P2610.05059 789-793, 843-846], recover 3000 random signed values and base-extend them exactly.
- **Rescaling:** (v − [v]_q)/q is exact and residue-local once [v]_q is broadcast.

### 1.9 Audit/Gemini items: what was right, wrong or overstated

| Claim | Source | Verdict |
|---|---|---|
| lcm moduli ≤256 ≈ 2^365 | Gemini A1 | **Wrong:** 2^362.83 |
| INT64 K=1024 needs 19 centered INT8 channels | Gemini A1 | **Not minimal:** 18 necessary and sufficient |
| INT4 K=1024 six channels | Gemini A1 | Sufficient, **not minimal:** 5 |
| Categorical rejection of hierarchical LUTs or INT4 decomposition | Gemini A1 | **Overstated:** exact constructions exist; the cost is conditional |
| "Three INT4 Karatsuba passes ⇒ 2/3" | digest/audit, as a conditional | **Not executable** on INT4 units (middle operand 5–6 bits) |
| K=22 fits asymmetric / K=23 collision / 18-vs-17 centered | audit | **Confirmed**; 17 also fails *asymmetrically*, and the bound needs no coprimality |
| "2w + log2 K" output width | audit | Sufficient; exact for power-of-two K; up to 1 bit loose otherwise |
| Signed INT8 safe K 131071 / unsigned 33025 / INT4 33554431 | audit | **Confirmed.** Added: centered \|r\| ≤ 127 → 133144; uint32 accumulator → 66051 |
| Wrap mod 2^32 does not preserve odd residues | audit | **Confirmed** with an attainable witness; preserves residues for m \| 2^32 (GEMMul8 relies on this for 256) |
| "Lower limbs unsigned, high limb signed" | audit | Correct but incomplete: the native i8 GEMM is signed-only, so an offset correction or an extra digit is required |
| MI300X gains limited | Gemini | **Confirmed** by 2512.08321: ZGEMM 0.8–1.1×, CGEMM 1.1–1.6× [P2512.08321 474-487] |
| Consumer AMD potential "conjectured" | Gemini | **Already measured** on RX 9070 XT by 2603.10634 (plot-only; backend unnamed) |
| 2610.05059 uses a "15-modulus INT8 basis, separable scales, mixed-radix base extension" | digest | Confirmed, but 7–8 of 15 moduli are dropped and re-extended each step, accuracy degrades by depth 8, and there is no code (§5) |
| 2609.27831 K ≤ 133146 | paper | Off by 2 (exact 133144) |

---

## 2. Pinned implementation and dependency identities; license assessment (deliverable 2)

### 2.1 GEMMul8

**Identity.**
- Cloned with `git clone --filter=blob:none https://github.com/RIKEN-RCCS/GEMMul8` at 2026-12-05T21:10Z.
- Commit **`d8d390125964c7f1c60d5f1e0e5d9656e5614852`**, committed 2026-11-16T12:49:21-08:00 ("Update version.hpp"), version **3.5.7** [G include/version.hpp].
- 123 commits; tags up to v3.5.7.
- **License: MIT** (`LICENSE`, "Copyright (c) 2025- RIKEN R-CCS"; GitHub API SPDX = MIT). This is compatible with the project's permissive-license rule. There are no submodules (`.gitmodules` is empty).

**Supported operations and data types.**
- Operations: gemm, symm, syrk, syr2k, syrkx, hemm, herk, her2k, herkx, trmm, trsm and trtrmm, each in an ordinary and an `…Lt` variant [G README.md:152-165].
- Precisions S, D, C and Z [G README.md:291-296].
- `num_moduli` 2..20 [G src/oz2/gemm/gemm_launch.hpp:22-42].
  - Other values hit `assert(false)` and, under NDEBUG, return zero timings without computing — a silent misuse hazard [G src/gemm/gemm_impl.hpp:34-49].

**Backends.**
- INT8 runs through a standard BLAS handle or an Lt handle. FP8 runs through an Lt handle only [G README.md:68-71]. "Ordinary APIs are INT8-only; Lt APIs are emitted for every selected backend" [G make/selection.mk:2].
- On HIP, the INT8 GEMM call is `cublasGemmStridedBatchedEx`, mapped to `hipblasGemmStridedBatchedEx`, with:
  - op(A)=T, op(B)=N;
  - `HIP_R_8I` inputs, `HIP_R_32I` output, `HIPBLAS_COMPUTE_32I`;
  - `HIPBLAS_GEMM_DEFAULT`;
  - batch 1, strides 0 (single) or strided batches over moduli.

  Sources: [G src/oz2/common/matmult.hpp:11-47,123-160; self_hipify.hpp:12-33,179-182,343-351].
- hipBLAS 3.x (`therock-10.2`) defines `HIPBLAS_V2` [R projects/hipblas/library/include/hipblas.h:26438-26439], so the non-`_v2` names are used. hipBLAS forwards this call to `rocblas_gemm_strided_batched_ex` [R projects/hipblas/library/src/amd_detail/hipblas.cpp:33646-33700].
- The FP8 path uses `HIP_R_8F_E4M3` (OCP) with `HIPBLAS_COMPUTE_32F` and FP32 output via hipBLASLt; FNUZ is used only for gfx940–942 [G self_hipify.hpp:368-387; matmult.hpp:38-40].

**Scaling modes.**
- Fast mode uses Kawakami–Takahashi scaling (Cauchy–Schwarz norms). Accurate mode uses Uchino et al. and costs one extra INT8 GEMM [G README.md:77-83; P2603.10634 362-388].
- Inputs are **truncated toward zero** after power-of-two scaling: `__double2ll_rz(scalbn(x,sft))` [G src/oz2/scaling/general/roundup.hpp:14,74,126].
- README guideline: 14–15 moduli for real INT8 FP64, explicitly "not accuracy guarantees" [G README.md:87-99].

**Reconstruction.**
- The CRT is evaluated in exact multi-word integers (`uintx<N>`, `unsigned __int128`) [G src/oz2/undo_scaling/crt_tree.hpp:11,79-181].
- The result is converted to FP64 with a **single round-to-nearest using a sticky bit** [G crt_tree.hpp:200-237].
- It is then scaled by an exact power of two [G src/oz2/undo_scaling/rescale.hpp:9-22]. Results in the **subnormal range are rounded a second time**, and overflow saturates to ±Inf.
- α and β are applied afterwards via `Taxpby` [G src/oz2/undo_scaling/undo_scaling.hpp:108-181; scalar.hpp:52-65].
- No NaN/Inf handling appears anywhere in `src/`, `include/` or the README (grep), so **special-value behaviour is unspecified**.

**Workspace.**
- `workSize(m,n,k,num_moduli,…)` is a host-only arithmetic query [G README.md:509-555; src/oz2/core/worksize.hpp:10-63; product_workspace.hpp:8-73].
- The default `max_worksize` is 12 GiB, and memory-saving mode blocks internally [G README.md:457-461,557-614].
- I ported the formula to Python (§9). It gives **less** than 2603.10634 eq. (18) for large sizes, because current code groups CRT planes (`use_grouped_crt`, `crt_group_end`) [G src/oz2/common/crt_group_plan.hpp:6-27].

**Phase profiling.**
- Build with `PROFILE=on`. The routine then returns t[0..3] = scaling/quantization, low-precision GEMM, re-quantization and final CRT/undo-scaling; these are zeros when `PROFILE=off` [G README.md:474-486; make/config.mk:32-42].
- Timing uses `cudaEvent` (hipEvent on HIP) [G src/oz2/common/timer.hpp:10-33].

**Operand reuse.**
- `enable_skip_scalA/B` and `skip_scalA/B` reuse converted operands across calls [G README.md:649-697].
- Reuse is disabled whenever memory saving is enabled [G README.md:571,660,1066].
- In accurate mode, reuse may change bits and lower accuracy [G README.md:690-696].
- The hook mode caches by pointer identity without checking contents [G README.md:1069-1070].

**Build configuration.**
- GNU make; C++20; HIP needs ROCm ≥ 7.0, hipBLAS, hipBLASLt, AMD SMI and (for tests) hipRAND [G README.md:132-146].
- `BACKEND=auto` and `GPU_ARCH=auto` **invoke `rocminfo`/`amd-smi`** [G make/backend.mk:5-17,48-55]. A restricted build must pass `BACKEND=hip GPU_ARCH=gfx1201` explicitly.
- The HIP link line is `-lamd_smi -lamdhip64 -lhipblas -lhipblaslt -ldl`; the flags include `-ffp-contract=off` [G make/backend.mk:60-68].
- **No target-architecture list exists** in the build files: the architecture is a free parameter.

**AMD-specific history and known issues.**
- HIP support arrived in October 2025 (commit 60b634b). Later commits are "Fix: HIP execution via INT8" (2026-03-23), "resolve FP8-FNUZ bug on AMD CDNA3" (2026-04-06) and HIP compilation fixes (2026-06/09) (`git log`).
- **Issue #6** (closed 2026-11-03): ROCm gave wrong results without any error when a strided-batch stride reached 2^32 elements (m·n ≥ 2^32). It was confirmed on MI350X through hipBLAS, rocBLAS and hipBLASLt, and is worked around in GEMMul8 [sources/gemmul8/issue6.txt]. **Implication:** keep m·n < 2^32 in Atlas tests, or confirm the fix.
- The README's numerical results live in a separate repository, which I did not fetch [G README.md:1159-1161].

**Unverified claim.** 2610.05059 says GEMMul8 "rejects GEMMs with 2^18 or more columns" [P2610.05059 1709]. I did not find such a check at the pinned revision; grid-y limits are split by `launch_grid.hpp:15-23`. It may be version-specific.

### 2.2 ROCm libraries (source identities, not installed artifacts)

**Identity.**
- `ROCm/rocm-libraries` tag `therock-10.2`, commit `8faffed0f978198ccf6fcfbd57e8db6afc83f35f` (2026-10-29). Individual files were fetched via raw URLs and listed in `sources/rocm-libraries-therock-10.2/PIN.txt`.
- I chose this tag because the research host's `rocm-core` package reports 10.2. `rocm-7.2.4` is also tagged; the **target host's actual versions are unknown** and must be re-inventoried.
- rocBLAS, hipBLAS and hipBLASLt are **MIT** licensed [R projects/{rocblas,hipblas,hipblaslt}/LICENSE.md:1-3]. The standalone `ROCm/rocBLAS` repository is marked deprecated, "Moved to ROCm/rocm-libraries" (GitHub API).

**rocBLAS target lists include gfx1200 and gfx1201** for ROCm 6.3, 7.0, 7.1, 7.13 and 10.2 [R projects/rocblas/CMakeLists.txt:89-93]. It builds with hipBLASLt ≥ 1.2.2 by default [R CMakeLists.txt:162-176].

### 2.3 Dependency availability on the research host (indicative only)

**What is installed** (`pacman -Q`, file listing of `/opt/rocm`; evidence/command-log.md):
- `rocm-core 10.2`, `amdsmi 10.2` (`/opt/rocm/bin/amd-smi`, `libamd_smi.so.27.2.0`), and the system `clang/llvm 23.1.5` (AMDGPU target built in).

**What is absent:** hipcc, the HIP runtime and headers, rocBLAS, hipBLAS, hipBLASLt, rocWMMA and hipRAND.

**Consequence.** No GEMMul8 file could be compile-checked, because they all include `hip/hip_runtime.h`, `hipblas/hipblas.h` and `hipblaslt/hipblaslt.h` [G include/types.hpp:21-26].

**Owner statement.** The gfx1201 R9700 cards are on a **different machine (the target host)**. Its toolchain and library versions must be inventoried at the start of the hardware phase; nothing in this section describes the target host.

---

## 3. gfx1201 compatibility and dispatch assessment (deliverable 3)

### 3.1 Compiler-level evidence (compile-only, no execution)

`scripts/gfx1201_builtin_probe.c` and `scripts/run_clang_probe.sh` compile tiny builtin-acceptance functions to assembly with the system clang 23.1.5 (`-S`, never linked or run) [E clang-probe-gfx1201.txt]. This is not a kernel and proves nothing about hardware execution or library dispatch.

| Builtin on `-mcpu=gfx1201` | Result |
|---|---|
| `__builtin_amdgcn_udot4` | accepted → `v_dot4_u32_u8`. GEMMul8 uses this on gfx1201 [G mod_core.hpp:62-73] |
| `__builtin_amdgcn_sdot4` | **rejected** ("needs target feature dot1-insts"). Signed packed dot4 is unavailable on gfx1201; GEMMul8 does not use it |
| `wmma_i32_16x16x16_iu8_w32_gfx12` | accepted → `v_wmma_i32_16x16x16_iu8`. Signed/unsigned is selected per operand, appearing as `neg_lo:[1,1,0]` for signed A and B |
| `wmma_i32_16x16x16_iu4` / `16x16x32_iu4` | accepted |
| `wmma_f32_16x16x16_fp8_fp8` | accepted |
| `__builtin_fma` (double) | → `v_fma_f64` (VALU) |

The same gfx12 WMMA builtins are rejected for gfx1100 and gfx942 ("needs wmma-128b-insts,wavefrontsize32").

**Documentation** [D ROCm Optimization Guide, RDNA4 dense WMMA builtins (saved copy):559-574,830-880]:
- Integer WMMA takes compile-time `a_neg`/`b_neg`, documented as signed when true and unsigned when false.
- Accumulation is I32.
- `clamp` is described as clamping "to the representable range of the input type on overflow". This wording is ambiguous.
- **Overflow behaviour without clamp (wrap) is not stated. It requires ISA-manual or hardware verification.**

### 3.2 Library dispatch on gfx1201 (from source and logic listings; runtime unverified)

**rocBLAS → hipBLASLt by default.**
- `isDefaultHipBLASLtArch()` returns true for 1200/1201 [R projects/rocblas/library/src/include/handle.hpp:307-317].
- `useHipBLASLt()` restricts data types only for gfx942/950 [R tensile_host.cpp:1287-1324].
- `runContractionProblem` tries hipBLASLt and, on failure or exception, falls back to Tensile [R tensile_host.cpp:1347-1384].
- The environment variable `ROCBLAS_USE_HIPBLASLT` (0/1) overrides this [R handle.cpp:157-173].
- Which backend ran is labelled `rocblas_gemm_hipblaslt_backend` or `rocblas_gemm_tensile_backend` [R tensile_host.cpp:1511]. This is a hook for run-time verification.

**hipBLASLt gfx1201 logic** (listings in `sources/rocm-libraries-therock-10.2/hipblaslt-gfx1201-*-listing.txt`):
- 42 Equality, 109 GridBased and 3 Origami files.
- **INT8→INT32 (`I8II`):**
  - TN layout (`Alik_Bljk`, which GEMMul8 uses): an Equality entry for 4096³, plus an Origami (analytical, `Prediction`) library with 19 solutions.
  - Every solution uses `EnableMatrixInstruction: true`, `MatrixInstruction [16,16,16,1]`, `ISA [12,0,1]` [R …/gfx1201/Origami/gfx1201_Cijk_Alik_Bljk_I8II_BH_SHB_HA_S_SCD_SAV_UserArgs.yaml:132,151,231].
  - **Inference:** WMMA-backed INT8 kernels exist for GEMMul8's layout. That they are selected and run must be verified on hardware.
- **FP64 (`D_B`):** only Equality files (NN, NT, TN, TT). The NN file holds one solution:
  - no matrix instruction (`EnableMatrixInstruction: false`), MacroTile 64×64, DepthU 8;
  - entries only for 1024, 2048, 3072 and 4096 square [R …/Equality/gfx1201_Cijk_Ailk_Bljk_D_B_UserArgs.yaml:103-112,177-183, tail].
  - RDNA4 has no FP64 WMMA, so FP64 is VALU `v_fma_f64` in any case.
  - **For other sizes hipBLASLt likely finds no solution, and rocBLAS falls back to the generic Tensile source kernel.** This is inferred, not observed.
- **FP8 (`F8F8S`) and FP32 (`S_B`)** logic also exists for gfx1201.

**rocBLAS's own Tensile logic** has **no gfx1200/gfx1201 assembly directory** [R projects/rocblas/library/src/blas3/Tensile/Logic/asm_full listing]. The generic fallback logic (`hip_full/hip_Cijk_*_DB.yaml`, `…I8II_BH.yaml`) is tagged `hip / fallback / Device 0000` and has `EnableMatrixInstruction: false` [R …/hip_full/hip_Cijk_Alik_Bljk_I8II_BH.yaml:1-6]. The rocBLAS source states: "Consumer RDNA ships none [size-tuned Tensile fp32/fp64 logic] … so Tensile falls back to a source kernel" [R projects/rocblas/library/src/blas_ex/rocblas_gemm_ex.hpp:235-238].

**Is rocBLAS the right native FP64 path?**
- Yes: `hipblasDgemm` → `rocblas_dgemm` [R hipblas.cpp:31931].
- rocBLAS's DGEMM on gfx1201 is in turn routed to hipBLASLt first, so "rocBLAS vs hipBLASLt" is not a clean dichotomy on this architecture.
- The FP64 baseline must be measured both ways (`ROCBLAS_USE_HIPBLASLT=1` and `=0`) and across sizes on and off the Equality grid. The faster correct result is the honest baseline.

**INT8→INT32 WMMA vs fallback.**
- If hipBLASLt succeeds, the selected kernel has `MatrixInstruction [16,16,16,1]`, i.e. WMMA.
- If it fails, the rocBLAS fallback is a non-matrix-instruction source kernel.
- **Requires hardware verification:** rocBLAS/hipBLASLt logging (`ROCBLAS_LAYER`, `HIPBLASLT_LOG_LEVEL`, backend label), together with a code-object or ISA disassembly check for `v_wmma_i32_16x16x16_iu8`.

**Vendor peaks** (R9700 official page) [D AMD Radeon AI PRO R9700 product page (saved copy)]: 64 CU, boost up to 2920 MHz, FP32 vector 47.8 TFLOPS, FP16 matrix 191, FP8 383, INT8 383 TOPS, INT4 766 TOPS, 32 GB GDDR6, 640 GB/s, 64 MB Infinity Cache, 300 W TBP. The RX 9070 XT page gives 48.7 / 195 / 389 / 389 / 779 with 16 GB [D AMD Radeon RX 9070 XT product page (saved copy)]. ROCm architecture specs list the R9700 as gfx1201, 64 CU, wavefront 32 or 64, 128 KiB LDS [D ROCm GPU architecture specifications (saved copy)].

**Native FP64 rate.** It is **not published** on these official pages. The only empirical indication is the RX 9070 XT panel of [P2603.10634 Fig. 4], where native FP64 is below 1 TFLOP/s (read from the plot). For comparison, Ozaki II's RTX 4090 baseline is 0.61–0.62 TFLOPS [P2504.08009 664]. **Unknown for the R9700 until measured.**

---

## 4. Separate numerical contracts (deliverable 4)

Each track has its own gate. **Gemini's combined H1 (≥2× FP64 speedup and Frobenius error ≤ 1e−12 and positional INT8 beating an integer baseline) is rejected as an advancement gate.** It couples independent hypotheses, uses an error metric that is blind to elementwise failure, and the failure of one track says nothing about the others.

### Track A — exact integer arithmetic

**Contract.** For signed w-bit integer matrices (w ∈ {8,16,32}; w = 64 only as a capacity check), output C = A·B **exactly** as a signed integer of the width in §1.1. Bit-for-bit agreement with a Python big-integer reference is required for every element. **Any single mismatch fails the run.**

**Candidates:**
- **A0 (baseline, must be strong):** the widest native integer path that is actually exact.
  - For w=8: rocBLAS/hipBLASLt i8→i32, which is exact while K ≤ 131071 (full range) per §1.4.
  - For w=16/32: there is no native int16/int32 GEMM in rocBLAS `gemm_ex` [R rocblas_gemm_ex_kernels.cpp:577-579].
  - **An honest wide baseline is therefore "exact via FP64 GEMM" where exact:** an FP64 dot product is exact when every partial sum is an integer below 2^53. For w=16 that means K·2^30 < 2^53, so K < 2^23.
  - For w=32 FP64 is not exact, so the baseline becomes a split FP64 or CPU big-integer reference.
  - A narrow overflowing baseline (for example int32 accumulation of int16 products past its K bound) is **not** acceptable.
- **A1 (positional):** n signed i8 limbs per §1.5, with the offset correction. That is n² i8 GEMMs plus O(N²) corrections plus wide recombination.
- **A2 (modular):** c INT8 residues (c from §1.3, for example 4/6/10 for w = 8/16/32 at K=1024), c i8 GEMMs, re-reduction, and an exact integer CRT to a wide integer output.

**Inputs.**
- Full-range uniform; all-extreme (every entry −2^(w−1), which attains H); alternating extremes (attains L).
- Sparse with a single large entry; K values at and just beyond each safe-K bound (to prove the blocking is correct).
- Seeds 1..5 (fixed, recorded).

**Modular-wrap variant (separately labelled).** The contract C mod 2^w (wrap) is a different, weaker product. Its results must never be presented as exact wide results.

### Track B — FP64 GEMM emulation (GEMMul8) vs native FP64

**Contract (set before timing).**
- Inputs are finite FP64. Special values (NaN/Inf) are **out of contract**, because GEMMul8 has no handling (§2.1). They are tested only to document behaviour.
- α=1, β=0 for accuracy runs, so the `Taxpby` rounding is excluded; α and β get separate runs.
- Output requirement: per-element error |Ĉ_ij − C_ij| ≤ τ · (|A||B|)_ij · u with u = 2^−53, together with a normwise check. τ and the required N are fixed from a **pilot accuracy run on CPU-generated references**, not from timing.
- **GEMMul8 is not exact IEEE GEMM.** It exactly accumulates *truncated, power-of-two-scaled* integer mantissas, rounds once and rescales (§2.1). Its error comes from input truncation and is bounded by the scaling, not by K-term rounding. It must not be described as reproducing arbitrary IEEE FP64 results, and agreement with native FP64 is **not** the reference.

**Reference.** Exact rational / integer-scaled dot products with one correct rounding to FP64: `scripts/calibrate_reference_cost.py` measured 0.33–0.43 µs per exact multiply-add on one CPU core [E calibrate_reference_cost.out].
- Full references up to about 512³.
- For larger sizes, a seeded sample of entries (for example 4096 entries plus 4 full rows and 4 full columns).

**Metrics.**
- Maximum and median elementwise relative error.
- Error normalised by (|A||B|)_ij in units of u (an effective-bits measure).
- Count of elements over τ.
- Normwise ‖Ĉ−C‖_F/‖C‖_F only as a secondary metric.
- Agreement with native FP64 reported separately and informatively.

**Input classes** (seeded):
1. (rand−0.5)·exp(φ·randn) for φ ∈ {0.5, 1, 2, 4}, the protocol of [P2512.08321 417-448].
2. Standard normal.
3. **Cancellation:** C entries of near-zero magnitude formed from large terms, e.g. B = [X; −X] with a perturbation.
4. **Wide exponent:** row and column scalings spanning 2^±300, plus mixed magnitudes within one row (the fast-mode weakness).
5. **Adversarial for truncation:** values just below powers of two, and all entries with a full 53-bit significand.
6. Subnormal-producing outputs (the double-rounding path in `rescale.hpp`).

**Fixed conditions:** fast and accurate modes; N ∈ {12, 13, …, 20}.

### Track C — persistent residue domains

**Exact-integer contract (first).**
- Integer chain Y = X·M1·M2·…·Md with INT8 entries, kept in a fixed basis of c INT8 moduli.
- Residue GEMM + centered re-reduction after each product.
- **No reconstruction until the end.**
- Required: an exact match with the big-integer chain whenever 2·max|Y| < P. The planner must *reject* configurations with 2·B_d ≥ P, where B_d is the a-priori bound ∏ (row-sum norms) · max|X|, because overflow is silent (§1.8).

**Variants:**
- **C1:** convert and reconstruct after every product.
- **C2:** persistent residues, reconstruct once.
- **C3:** persistent residues with exact rescaling by dropped moduli plus mixed-radix base extension, as in 2610.05059 (Alg. 1, 4). The contract is then "exact integer result of the defined rounding map": the rescaling map v ↦ (v − [v]_q)/q is integer-exact and checkable bit-for-bit.

**Residue-local vs cross-channel operations:**
- *Residue-local:* addition, multiplication, the GEMM and its re-reduction, and scale bookkeeping.
- *Cross-channel:* rescaling (the [v]_q broadcast), base extension, sign and comparison, and the final reconstruction.
- Cross-channel information does **not** require full CRT. Mixed-radix conversion is one alternative, used by 2610.05059; there are others.

**Floating-point chain (later, only if C passes).** Same as above with FP64 encoding and reconstruction. The reference is the exact rational chain, as 2610.05059 uses [P2610.05059 1269-1271].

---

## 5. Existing implementation and prior-art assessment (deliverable 5)

| Work | What it establishes | What it leaves open for Atlas |
|---|---|---|
| **Ozaki II** (2504.08009 v4; Ozaki, Uchino, Imamura) | CRT emulation with INT8 moduli ≤256, eq. (16) bound, q < 2^17 exactness [P2504.08009 300-345, 421-440]; 7.4–9.8 TFLOPS on RTX 4090 vs 0.61 native [P2504.08009 30, 664] | NVIDIA only |
| **GEMMul8** (MIT, d8d39012) | Production HIP/CUDA library; INT8 + FP8; profiling; workspace query; operand reuse; gfx1201 code guards | gfx1201 build and dispatch unverified by me; no AMD numbers in the repository |
| **2603.10634** v2 (FP8 Ozaki-II) | **Measured GEMMul8 on RX 9070 XT (gfx1201), ROCm 7.2.1**: emulation substantially faster than native FP64 from 1024³ [P2603.10634 540-541, 573-576]; dequant (FP64-heavy CRT) is a large fraction on such GPUs [P2603.10634 663-668]; workspace eq. (18) | Plot-only AMD data; AMD backend unnamed; accuracy shown for NVIDIA; R9700 not tested |
| **2512.08321** v3 (complex) | GEMMul8 on MI300X: ZGEMM 0.8–1.1×, CGEMM 1.1–1.6× [P2512.08321 474-487]; hipBLAS/rocBLAS lack gemm3m [384-386]; φ test protocol | CDNA only |
| **2608.06812** v1 (FP4 base-13) | Doubled-E2M1 digit set is a complete residue system mod 13 (re-verified, S8); 19 moduli, P ≈ 2^123; RTX PRO 6000 only; GEMMul8 INT8 is the fastest emulation there [P2608.06812 352-366] | No AMD; RDNA4 has no FP4 WMMA among the builtins in [D ROCm Optimization Guide, RDNA4 dense WMMA builtins (saved copy)] (not applicable to gfx1201 as published) |
| **2609.27831** v1 (CPU AMX/SVE2) | Exact-integer CRT on CPU INT8 engines; conversion and packing dominate (GEMM 13–17%) [P2609.27831 547-567]; reuse of A's residues is future work | CPU only; no code URL found; LGPL dependencies (GMP/MPFR) |
| **2610.05059** v1 (YOCT) | Persistent INT8 residues across tensor-mode chains; first 15 GEMMul8 moduli; rescaling and base extension; 1.11–1.55× over FP64 from n=64, but slower at n=12–32 [P2610.05059 1526-1531]; depth-8 error up to 6e−13 normwise / 1e−7 elementwise [P2610.05059 1396-1439] | **NVIDIA only (CuTe DSL + inline PTX), no public code, no AMD content, no formal accuracy guarantee** [P2610.05059 776-778, 1113-1127]; acknowledges AI-assisted implementation [1781-1784] |

**What a new Atlas experiment would contribute:**
- **Track A:** I found no published *exact-integer, full-range, wide-output* comparison of positional INT8, modular INT8 and a strong native baseline on gfx1201.
- **Track B:** only a narrow increment. R9700-specific numbers, named and verified backend dispatch, independent elementwise accuracy, and cold vs amortized (skip-scaling) costs.
- **Track C:** the first AMD implementation of persistent residue chains, starting with an exact-integer chain that 2610.05059 did not isolate.

**No novelty is claimed.** "Not found" reflects a bounded search: the papers above, the GEMMul8 repository and its issues, and one GitHub search reported by the reading agent.

---

## 6. Smallest useful physical benchmark, with success and stopping criteria (deliverable 6)

All of this applies to one independently allocated R9700 (gfx1201) on the target host. Nothing below has been executed.

### Q0 — inventory and build (no GPU execution)

1. **Inventory (read-only):**
   - ROCm version files;
   - presence of hipcc/clang and hipBLAS, hipBLASLt and rocBLAS versions;
   - `ls` of `…/hipblaslt/library/*gfx1201*` and `…/rocblas/library/*gfx1201*` code objects;
   - `lspci`.
2. **GEMMul8 build at the pinned SHA**, restricted: `make BACKEND=hip GPU_ARCH=gfx1201 OPS="gemm" OZ2_BACKENDS="INT8 FP8"`, built twice (`PROFILE=off` and `PROFILE=on`) into separate directories.
   - Record time, disk use and warnings.
   - The explicit `BACKEND` and `GPU_ARCH` avoid the `rocminfo`/`amd-smi` auto-detection.
3. **Host-only `workSize()` call** compared against `scripts/atlas_resource_estimate.py`.

**Stop if:** the toolchain does not accept gfx1201, the libraries lack gfx1201 code objects, or the build fails for reasons beyond trivial flags.

### Q1 — library qualification (first GPU use)

**Calls:**
- `hipblasDgemm`, `hipblasSgemm`, and `hipblasGemmEx` with i8→i32 / `COMPUTE_32I` in the TN layout.
- Sizes {1024, 2048, 3072, 4096 (on the hipBLASLt Equality grid), 1000, 4100 (off grid), 8192}.

**For each call:**
- Correctness against a CPU reference: exact for i8→i32 including K = 131071/131072 boundary tests, and the §4-B bounds for FP64/FP32.
- Backend label and kernel name (`ROCBLAS_LAYER`, hipBLASLt logging), both with `ROCBLAS_USE_HIPBLASLT` unset, `=1` and `=0`.
- For i8 kernels: confirm `v_wmma_i32_16x16x16_iu8` in the selected code object.

**Timing protocol:**
- 10 warm-up calls, 30 timed calls with event timing, median and interquartile range.
- Paired order randomisation between variants.
- Clocks and temperature logged before and after each block (read-only sysfs/amd-smi on the target host, if permitted).

**Pass:** correct, and the backend is identified. **Stop if:** i8→i32 is incorrect, or no WMMA kernel is selected for the TN i8 layout (report as a negative result).

### Q2 — the discriminating benchmark (two independent mini-tracks)

**Q2-C, exact residue chain (Track C core).**
- n×n INT8 matrices, n ∈ {256, 1024, 4096}, depth d ∈ {2, 3, 4}, basis c from the a-priori bound with an explicit 2B_d < P check.
- Implemented with **library calls only** (hipBLAS i8→i32 GEMM per modulus) plus simple elementwise reduction and CRT steps. No custom WMMA kernel is required.
- Compare C1 (reconstruct after every product) against C2 (persistent, reconstruct once).

| Outcome | Criterion |
|---|---|
| Success | bit-exact against a big-integer reference (sampled entries at 4096), **and** C2 elapsed ≤ 0.8 × C1 elapsed for at least one (n, d) in cold *and* amortized accounting |
| Stop (negative) | C2 not faster than C1 at any tested (n, d) after phase accounting shows reconstruction < 20% of C1's time. That would mean deferral has nothing to amortize. |

**Q2-B, GEMMul8 vs native FP64.**
- m=n=k ∈ {1024, 4096, 8192}, N ∈ {14, 16, 18}, fast and accurate, PROFILE on and off.
- Accuracy per §4-B on sampled references.
- Timing: cold (scaling included) and amortized (`skip_scalB=true`).

| Outcome | Criterion |
|---|---|
| Success | meets the §4-B accuracy contract with the smallest N, and the speedup over the **best verified** native FP64 path is ≥ 1.5× at 4096 cold |
| Stop | if neither holds; also if the result merely duplicates 2603.10634 (report it as a reproduction, with no further Track B work) |

**Q2-A (only if Q2-C passes).** Exact int16 GEMM: positional (4 i8 GEMMs + offset corrections) vs modular (c = 6 at K=1024) vs FP64-exact baseline (K < 2^23). The same exactness gate applies.

**Builds.** Normal timing builds (`PROFILE=off`) and instrumented builds (`PROFILE=on`) are separate binaries. Phase timings are reported only from the instrumented build, and end-to-end timings only from the normal build.

**Phase accounting.** Setup, conversion/scaling, packing, GEMM, modular reduction, reconstruction and device→host transfer are measured separately where the API allows, plus total elapsed time. Each is reported cold (first call) and amortized (reused operands).

**Performance thresholds** are relative to the *verified best* baseline on the same device in the same session. Vendor peaks are never used as a baseline.

---

## 7. Persistent-domain experimental design and representational limits (deliverable 7)

**Limits (exact, from §1).**
- An INT8 basis of c moduli ≤256 has capacity ≤ 256^c, and at most 2^362.83 overall.
- With GEMMul8's table, c=15 gives log2 P = 117.78 and c=20 gives 155.37.
- A chain of d products of n×n INT8 matrices has |Y| ≤ (127n)^d · 127 in the worst case. So log2 B_d ≈ d·(7+log2 n) + 7, and the depth before reconstruction or rescaling is forced is roughly d_max ≈ (log2(P/2) − 7)/(7 + log2 n).
  - For c=20 and n=1024: d_max ≈ (154.4 − 7)/17 ≈ 8 products.
  - For n=8: about 15.
- These worst-case bounds are pessimistic for random data. Data-dependent bounds such as row-sum norms (2610's ρ_i) are tighter but must be computed exactly.

**Why exact first.**
- It isolates the deferral economics (conversion and reconstruction amortized over d GEMMs) from floating-point scaling and accuracy questions.
- It has a bit-exact pass/fail.
- It needs only library i8→i32 GEMMs and simple elementwise kernels.
- My CPU prototype (S9) demonstrates the full logic: persistent residues, exact single CRT, silent failure past P, exact centered Garner base extension, and exact rescaling.

**Design.** C1/C2/C3 as in §4-C. Measure the per-step time of the residue GEMM (c GEMMs), the re-reduction, and, for C3, the cross-channel rescale and base-extension pass.

**Prediction to test.** C2's advantage is (d−1) × (reconstruct + convert) saved, minus 0. C3 adds back a per-step cross-channel cost. 2610.05059 measured rescale plus base extension as 1.21 of 3.91 ms at n=8 [P2610.05059 1573, 1610]. On gfx1201, FP64-heavy reconstruction is known to be relatively expensive [P2603.10634 663-668], which favours deferral. This is a hypothesis, not a result.

**Out of scope for Track C v1:** nonlinear operations, comparisons, division, and FP special values.

---

## 8. Resource estimates and actual A2A expenditure (deliverable 8)

**Estimates** (computed by `scripts/atlas_resource_estimate.py` [E atlas_resource_estimate.out]; arithmetic, not measurements).

| Item | Estimate |
|---|---|
| GEMMul8 INT8 workspace, fast mode (source port) | 1024³ N=14: 0.08 GiB; 4096³ N=16: 1.0 GiB; 8192³ N=16: 4.0 GiB; 16384³ N=14: 11.3 GiB (2603's eq. 18 gives 24.5 GiB at the same point, an older and more conservative accounting) |
| Device total for a Track B point (FP64 A, B, C + workspace) | 8192³ N=16: 5.9 GB (18.5% of 32 GB); 16384³ N=20: 23.4 GB (73%) |
| Not included | BLAS library internal workspace and allocator overhead. Cap tests at ≤ 12288³ to keep ≥ 20% VRAM headroom, and keep m·n < 2^32 (issue #6) |
| Track A / C device memory | Below 5 GB for n ≤ 8192 |
| CPU reference | 0.33–0.43 µs per exact multiply-add (measured on the research host, single core): 512³ ≈ 1 min, 1024³ ≈ 6–8 min, sampled 4096-entry checks at K=4096 ≈ 10 s |
| CPU reference parallelism | Can use multiple processes; ≤ 8 cores requested |
| Host RAM | ≤ 16 GB (a 16384² FP64 set is 8.6 GB) |
| GPU time Q1+Q2 | ≈ 3–4 GPU-hours wall, including warm-up (≈ 1 h library qualification, ≈ 1.5 h Track B, ≈ 1 h Track C) |
| Energy | ≤ 300 W TBP × 4 h ≈ 1.2 kWh upper bound |
| Disk | ROCm SDK on the target host if absent (unknown size; owner decision); GEMMul8 restricted build ≤ 5 GB estimated; results ≤ 1 GB |
| Build time | Unknown: heavy template instantiation. Request a cap of 2 h CPU wall, measured and reported |

**Actual A2A expenditure** (measured):
- **Wall time:** about 2026-12-05 21:10 → 21:40 (UTC) for the main thread, about 30 minutes. Two parallel paper-reading agents ran inside that window for about 2–3 minutes each.
- **Disk:** about 37 MB under `sources/` (GEMMul8 blobless clone 4.2 MB, six arXiv PDFs and text, rocm-libraries files, documentation snapshots). Scripts, evidence and work are under 1 MB.
- **CPU:** under 10 s total for all scripts; about 0.4 s for the compile-only probes.
- **Network:** downloads only (git clone, curl, GitHub API, one web search).
- **GPU:** 0.
- The home filesystem remained at 66% used (34% free).

---

## 9. Blockers, assumptions and next authorization request (deliverable 9)

**Blockers and uncertainties:**
1. **No HIP SDK on the research host.** No GEMMul8 compile check was possible. Target-host toolchain and libraries are unknown and their inventory is deferred, per the owner.
2. **Native FP64 on gfx1201:** the peak is unpublished, and dispatch is either an Equality-only hipBLASLt VALU kernel at four sizes or a generic Tensile source fallback (inferred). The baseline's quality determines every Track B ratio.
3. **INT8 WMMA dispatch:** that it is selected, and its throughput, are unverified at run time.
4. **Integer WMMA overflow behaviour** without clamp is undocumented in the builtin docs.
5. **GEMMul8 limits:**
   - silent zero-result for unsupported `num_moduli` under NDEBUG;
   - no special-value handling;
   - the m·n ≥ 2^32 stride bug (worked around in source, unverified on gfx1201);
   - Makefile auto-detection calls GPU tools.
6. **Track B novelty is limited by 2603.10634** (RX 9070 XT, same chip family).
7. **2610.05059 has no public code.** Track C on AMD is a reimplementation; this concerns the algorithm, not a port.

**Assumptions.** The R9700 is gfx1201 (official ROCm specs). Vendor peaks are marketing ceilings. `therock-10.2` sources are representative of whatever ROCm the target host runs. Owner-stated hardware location is taken as given.

**Authorization request** (for the owner to grant or refuse; nothing is assumed):
- **(a) Q0 on the target host:**
  - read-only inventory of the ROCm installation and the library code-object listing;
  - if no ROCm SDK is present, a decision on installing one: system-wide or a user-space prefix, version ≥ 7.0 with hipBLAS, hipBLASLt, rocBLAS, hipRAND and amd-smi;
  - one restricted GEMMul8 build (`OPS=gemm`, `OZ2_BACKENDS="INT8 FP8"`, `BACKEND=hip GPU_ARCH=gfx1201`, PROFILE on and off) at SHA d8d39012, capped at 2 h CPU and 5 GB disk.
- **(b) Q1 + Q2 on one explicitly allocated, idle R9700:**
  - ≤ 4 GPU-hours, ≤ 1.5 kWh, ≤ 8 CPU cores, ≤ 16 GB host RAM, ≤ 26 GB VRAM peak;
  - no profilers beyond GEMMul8's internal events and library logging;
  - the stopping rules of §6 apply.
- **(c) Library-call-only Track C code:** host code plus trivial elementwise HIP kernels for reduction and CRT. No custom WMMA kernel; that would need a separate later request.
- The second R9700 and the RX 9070 XT stay unallocated.

---

## 10. Reproduction instructions and evidence manifest (deliverable 10)

- Step-by-step commands are in `REPRODUCE.md`, next to this report.
- `evidence/EVIDENCE-MANIFEST.tsv` lists the sha256, size, source URL or producer, and retrieval or creation time for every downloaded file and every artifact I produced.
- Input-package identity: archive sha256 `788a4cfd4dff232fffef94057d22d1a85ebe788b5cac667de5dc15c2956186eb`; its internal `SHA256SUMS` check passed for all 8 files [E private input-package check].
- The command log is `evidence/command-log.md`.

---

## 11. Restrictions that limited results

- **No GPU execution, by design.** All dispatch, WMMA selection, FP64 rate and overflow semantics are unverified at run time.
- **No HIP SDK on the research host**, and no installs were allowed, so GEMMul8 compilation is unverified. I substituted a compile-only builtin probe with the system clang.
- **Target host not accessed** (owner instruction), so its versions are unknown.
- The **GEMMul8 numerical-results repository and the AMD ISA PDF were not fetched**: the ISA documentation page is an index, and the RDNA4 ISA manual was not downloaded. FP64 rate and WMMA overflow semantics therefore rest on the builtin documentation and are labelled unverified.
- 2603.10634's AMD results are plot-only; values were read approximately by the reading agent.

---

## 12. Disposition: **PARTIAL**

**Complete:**
- Mathematical verification (§1, 99 exact checks; corrections recorded).
- GEMMul8 pinned and inspected at source level, with explicit gfx1201 support in code.
- ROCm dispatch logic and gfx1201 logic inventory pinned to a tag.
- Prior art read in full text.
- Separate track contracts, a staged smallest-benchmark plan with stop rules, and script-computed resource needs.

**Not complete, and why the disposition is not READY:**
- **(i)** Dependency availability and compilation for gfx1201 could not be qualified with tools available to A2A. There is no HIP SDK on the research host, and the target host is uninventoried.
- **(ii)** Track B's central question is already answered on the same chip family by 2603.10634, so only a narrowed Track B remains justified.
- **(iii)** The native FP64 baseline path on gfx1201 is an identified, unresolved risk.

**Why the disposition is not SUPERSEDED:**
- Tracks A and C, and the persistent-domain exact chain in particular, are not covered on AMD by any source found.
- The R9700 itself has not been characterised in any source found.

**Why the disposition is not BLOCKED:** the remaining items are authorization and inventory steps (§9 a–c), not research dead ends. If Q0 passes, the plan becomes READY FOR HARDWARE QUALIFICATION without further A2A work.
