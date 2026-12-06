# Project Atlas X1: independent verifier

This folder holds the exact CPU references and the PASS/FAIL tools for X1 (Track C: C-P2 exactness controls and C-P1 pilots; Track A pilot). They were written from `SPEC.md` (sha256 `f67ca4c7…79d7`) alone. The builder's sources and build outputs were never opened. No GPU is used. All tools run with `python3 -I` and numpy, and nothing else is needed.

## 1. Files

| File | Role |
|---|---|
| `gen.py` | SPEC §1 generator (scalar and vector versions, cross-checked against each other), plus the TL, W, G and Track A input generators, R4, R16 and the Freivalds vectors. Running it writes `out/kat.json`. |
| `xexact.py` | Exact big-integer matrix arithmetic: 16-bit limbs and float64 products with a proven exactness bound (§3). |
| `certify_tl.py` | SPEC §3.1 pre-run certificate. Writes `out/tl_certificate_n<n>_c<c>.json`. |
| `plan_g.py` | SPEC §3.3 planner. Writes `out/g_plan.json`. |
| `expected_w.py` | SPEC §3.2 W control: exact value, decoded representative, certificate. Writes `out/w_expected_n1024_c8_d4.json`. |
| `verify_c.py` | Track C verdict for one run directory (SPEC §8). |
| `verify_a.py` | Track A verdict for one run directory (SPEC §8). |
| `selftest.py` | Unit tests, synthetic run directories, negative controls, and an n = 1024 performance check (`--perf`). Writes `out/selftest_results.json`. |

The sha256 of each tool is listed in §9. Every verdict JSON also records the hashes of the tools that produced it (`verifier_sha256`).

## 2. Generator (SPEC §1)

`mix_s`, `raw_s` and `uni_s` transcribe the SPEC formulas literally with Python integers. `mix_v`, `raw_v` and `uni_v` are the numpy uint64 versions, which wrap mod 2^64. In UNI, `(RAW >> 32) * (hi - lo + 1)` is below 2^32 · 2^32 = 2^64, so the uint64 product never wraps. The two implementations are compared on the known-answer vectors and on about 1,700 pseudo-random (stream, i, j, range) tuples, including the variable-`hi` path used by Fisher–Yates.

As an outside anchor, RAW(1, 0, 0, 0) = 0xe220a8397b1dcdaf is the well-known first output of splitmix64 from state 0, because MIX(seed · golden) is exactly splitmix64's first step.

Known-answer values (`out/kat.json`):

| Expression | Value |
|---|---|
| RAW(1, 0, 0, 0) | 16294208416658607535 (0xe220a8397b1dcdaf) |
| RAW(1, 1, 0, 1) | 62654667206561001 (0x00de98167e5e0ce9) |
| UNI(1, 1, 5, 7, −128, 127) | 13 |
| UNI(1, 11, 3, 4, −32768, 32767) | −21011 |
| UNI(1, 12, 9, 9, −2^31, 2^31−1) | −940492748 |

`kat.json` also gives sha256 digests of generated inputs as an optional bit-for-bit cross-check for the builder. Each digest is over the row-major little-endian matrix: int8 for Track C operands, int16/int32 for Track A. It also gives the first entries of R4, R16, the σ_j and the Freivalds vectors.

## 3. Exact arithmetic and its proof (`xexact.py`)

**Representation.** An integer array V is stored as an int64 stack `a[0..T]`:

V = Σ_{t<T} a[t] · 2^(16t) + a[T] · 2^(16T)

Each limb a[t] (t < T) is in [0, 2^16), and the sign word a[T] is in {0, −1}. This is two's complement at width 16T, so the representation is unique for a fixed T. Equality is therefore limb-wise equality after sign extension to a common T. `normalize` reduces any limb accumulation with |entries| < 2^62 to this form, using int64 masks and floor shifts.

**Exactness bound.** A product is formed limb by limb with float64 matrix products (numpy matmul / BLAS dgemm). Let L be a limb matrix (|entries| ≤ 2^16 − 1; sign words ≤ 1) and M an integer matrix (|entries| ≤ Mmax), with inner dimension K. Every exact partial sum, in any order, satisfies

|Σ L·M| ≤ (2^16 − 1) · Mmax · K.

`_assert_exact` checks before every product, at run time, that this bound is ≤ 2^53. Every integer of magnitude ≤ 2^53 is representable in binary64. An IEEE add, multiply or FMA whose exact result is representable returns that result. So by induction over the evaluation order, every intermediate is the exact integer, whatever the blocking, the order, or the use of FMA. This assumes the BLAS computes a sum of the K products, as reference/netlib (installed here), OpenBLAS and BLIS do; none of them uses Strassen-type algorithms. `selftest.py` also compares dgemm with numpy's exact int64 matmul at the bounds.

The bounds that actually occur (all < 2^53 ≈ 9.0e15):

| Use | Bound |
|---|---|
| Chain step Y_{j−1} · M_j (\|M\| ≤ 128, K ≤ 8192) | < 2^36 |
| Track A A·B, both split into 16-bit limbs (K ≤ 8192) | < 2^45 |
| Freivalds F̂·r and A·(B·r) (r < 2^32 split into limbs) | < 2^45 |
| Chain-vector products M·z and X·z | < 2^36 |

Products are converted back to int64 exactly, because they are integers below 2^53. Accumulated limbs are asserted to stay below 2^61, so carry propagation is exact too.

The representation has **no width limit**. The TL c = 20 chain reaches bit length 191 at its peak (§6), and the verifier never truncates it.

**Cross-checks** (`selftest.py`):
- add, neg, equal, interval tests, mod m for all 20 moduli, and int192 round trips against Python integers;
- `matmul_small`, `matmul_big` and `matmul_left_small` against Python-integer object products;
- the TL certificate recomputes the forward half on the R4 rows with Python integers using the block formulas [Y1 Y2]·T(E) = [Y1, Y1·E + Y2] and [Y1 Y2]·L(F) = [Y1 + Y2·F, Y2]. That is a different algorithm from the dense limb products.

## 4. Track C (`verify_c.py`)

The verifier regenerates X and every operator from the generator and computes the exact chain Y_j = Y_{j−1}·M_j in row blocks. Rows are independent (row locality). It uses up to 4 threads.

**Checks**, on every compared entry, with I = [−P_c/2, P_c/2 − 1]:

| Check | Decision |
|---|---|
| **FRE** | F̂ = F exactly. |
| **MIE** (C1, steps 1..d−1) | V_j = Y_j wherever Y_j ∈ I. The number of applicable entries is reported. |
| **DRE** (C1, steps 1..d−1, every entry) | V_j ∈ I **and** V_j ≡ Y_j (mod m_i) for every basis modulus m_i. |
| `final_representative` | F̂ = rep(F mod P_c), decided the same way. Reported for every run; for W it is the expected decoded value. |
| `flagged` | FRE fails. |

The basis moduli are pairwise coprime, so congruence modulo every m_i is congruence modulo P_c. The representative in I is unique, so (V ∈ I and V ≡ Y mod P_c) holds if and only if V = rep(Y). **Congruence alone is never accepted.** The negative control for this is an off-by-P_c value: it is congruent modulo every m_i and outside I, and DRE fails on it.

**Admission and configuration** (`config` field):

| Class | Label | Configuration check |
|---|---|---|
| TL | ADMITTED-S | The SPEC §3.1 certificate is rerun (INT8 range, structure, R4 window). The run's k must equal the certified k, and d must be 2k (d ≠ 2k is malformed input). |
| W | ADMITTED-F if (−128)^(d+1)·n^d ∈ I, else CERTIFIED-NEGATIVE | |
| G | ADMITTED-F if the SPEC §3.3 bound B fits P_c/2 − 1 | Otherwise `config` is FAIL: the point is not an exactness test under §3.3. |

A `rows.txt` that does not list R16 in order is a configuration FAIL.

**`verdict`:**
- For exactness tests and positive controls, `verdict` is PASS when `config`, FRE, MIE and DRE all pass. MIE and DRE count as passed when they are N/A, as in C2.
- For a CERTIFIED-NEGATIVE run, `verdict` is PASS when `config` passes, `flagged` is true, and MIE and DRE do not fail. For W at n = 1024 and d = 4, the C1 steps 1–3 lie inside I, so MIE applies to them. The `control` field states which rule was used.

**Methods:**

| Method | When | What it checks |
|---|---|---|
| `exhaustive-exact` | Default at n ≤ 1024 | Every entry of the final output and of every `step_<j>.i192`. |
| `freivalds+rows` | Default at n > 1024 | FRE by Freivalds, F̂·r = X·(M_1·(…·(M_d·r))) exactly, with the two vectors r_v[l] = UNI(1, 13+v, l, 0, 0, 2^32−1), v = 0, 1. Plus the R16 rows exhaustive-exact for FRE, MIE and DRE (`steprows_<j>.i192` are in R16 order, duplicates kept). |

`--method` overrides the default. For example, `--method exhaustive-exact` at n = 4096 checks the whole final output; the step files still hold only the R16 rows there. Freivalds rows that disagree are reported as `first_rows`, which localises the error.

For a fixed nonzero error matrix, each vector misses it with probability ≤ 2^−32. The vectors are public and seeded, so this bound applies to errors that do not depend on r.

**Output fields:** `fre`, `mie`, `dre` (PASS/FAIL/N/A), `flagged`, `method`, `mismatches` (counts per check), `first_mismatches` (up to 10 per check, each with step, i, j, the value read, and the exact value or expected representative, as decimal strings), and `steps`. For each step, `steps` gives the entries compared, the number outside I (that is, values a C1 decode cannot reproduce: "not true values"), the exact maximum bit length, the MIE-applicable count and the mismatch counts. The output also has `admission`, `config`, `config_notes`, `control`, `verdict`, `freivalds`, `certificate`/`plan`, `P_c` and `cpu_wall_s`.

**Exit codes:** 0 when a verdict was computed (PASS or FAIL); 2 on malformed input. Malformed input includes a missing or invalid params.json, d ≠ 2k for TL, a missing output file, a wrong file size, and steprows without rows.txt. On exit 2 an `{"error": …}` JSON is written.

## 5. Track A (`verify_a.py`)

The verifier regenerates A and B and computes C = A·B exactly with 16-bit limbs (bound < 2^45). It compares this entrywise with `C.i64` (w = 16) or `C.i128` (w = 32).

| Method | When | What it checks |
|---|---|---|
| `exhaustive-exact` | Default at n ≤ 1024 | Every entry. |
| `freivalds+rows` | Default at n > 1024 | Ĉ·r = A·(B·r) exactly for the two SPEC §4 vectors, plus the R16 rows exhaustive-exact. B and A are regenerated in row blocks, so memory stays bounded at n = 8192. |

For A2, `config` checks that c equals the minimum c with n·2^(2w−2) ≤ P_c/2 − 1. This minimum is c = 6 (w = 16) and c = 10 (w = 32) at both n = 1024 and n = 8192, which confirms SPEC §4. `verdict` is PASS when `exact` and `config` both pass. The exit codes are the same as for `verify_c.py`.

## 6. Pre-run results

**TL certificate** (`certify_tl.py`, n = 1024, S = 16, h = 1):

| c | log2(P/2) | j0′ | k | d | Window min excess (bits) | R4 peak log2 | Full-matrix peak bit length | Status |
|---|---|---|---|---|---|---|---|---|
| 8 | 62.575 | 7 | 8 | 16 | 20.28 | 93.58 | – | CERTIFIED (ADMITTED-S) |
| 20 | 154.371 | 16 | 17 | 34 | 24.91 | 189.98 | 191 (step 17) | CERTIFIED (ADMITTED-S) |

For both c, the following checks pass:
- INT8 range: X ∈ [−128, 127] with X00 = −128 and the last row all −128; the blocks and the negated blocks are in [−127, 127], and ±127 occurs;
- inverse = negated block;
- M_j·M_j⁻¹ = I, on rows R4 and in full;
- on R4, the symmetry Y_{k+i} = Y_{k−i} and Y_d = X;
- the Python-integer block-formula cross-check.

The Amendment 1 planning table expected (k, d) = (9, 18) and (18, 36); the certificate fixes k = 8 and k = 17 for this generator. At n = 64 the tool reproduces the Amendment's certified k = 10 (c = 8) and k = 20 (c = 20).

The exact c = 20 chain over the full matrix has its peak at step 17, where every entry is outside I and the largest |Y| has bit length 191. Steps 14–20 contain entries outside I: 5,775,804 entries in total, and 28,827,204 entries where MIE applies.

**G plan** (`plan_g.py`): B = max|X|·∏‖M_k‖₁ is the smaller bound everywhere.

| n | d | log2 B | c_min | Margin at c_min (bits) | c points |
|---|---|---|---|---|---|
| 1024 | 2 | 26.464 | 8 | 36.11 | 8, 20 |
| 1024 | 8 | 84.777 | 11 | 1.27 | 11, 20 |
| 4096 | 2 | 30.053 | 8 | 32.52 | 8, 20 |
| 4096 | 8 | 99.204 | 13 | 2.32 | 13, 20 |

The operators were checked as well: entries in [−127, 127], each σ_j a permutation, |D| in [64, 126], about 66.7 % of entries nonzero. ‖M‖₁ is about 838–852 at n = 1024 and about 2934–2967 at n = 4096.

**W control** (`expected_w.py`, n = 1024, c = 8, d = 4):
- d_max = 3. Y_1 = 2^24, Y_2 = −2^41 and Y_3 = 2^58 are inside I.
- Y_4 = −2^75 = −37778931862957161709568 is outside I, so the configuration is **CERTIFIED-NEGATIVE**.
- Decoded representative: **−2846940137119785728**, which is Y_4 + 2749·P_8 (log2 |rep| = 61.30).
- Its int192 limbs: l0 = 0xd87da3076e2c5d00, l1 = 0xffffffffffffffff, l2 = −1.
- Centred residues of the exact value: (256: 0, 255: −8, 253: −98, 251: 1, 247: −8, 241: −8, 239: −85, 233: 107).
- The closed form is confirmed by an exact one-row chain through the generated operators.

## 7. Self-test (`selftest.py`)

Correct outputs for the synthetic Track C run directories come from a residue-pipeline model written in `selftest.py` and independent of the verifier's reference. It uses:
- centred INT8 residues per channel;
- residue GEMMs with accumulation asserted < 2^31;
- centred re-reduction;
- Garner decoding with 256 first, centred to I;
- for C1, a decode, materialisation and reconversion after every step.

Track A outputs come from Python-integer products.

**Positive runs, all PASS:**
- TL C1 and C2 (n = 64, c = 8);
- TL C1 (n = 32, c = 20), with 4,264 step entries outside I, all DRE-correct;
- W at d_max (ADMITTED-F), and W at d_max + 1 for C1 and C2 (flagged, verdict PASS, decoded value = representative);
- G n = 128, d = 8, c_min, C1: exhaustive, Freivalds+rows, and the steprows layout;
- G d = 2 C2;
- Track A w ∈ {16, 32} × {A0, A1, A2} at n = 96, exhaustive and Freivalds+rows.

**Negative controls, all FAIL as required:**
- Single flipped bit in the final output (a high bit and the LSB): FRE fails.
- Flipped bit in a C1 step:
  - at an entry inside I: MIE and DRE fail;
  - at an entry outside I: DRE fails, MIE is vacuous.
- Off-by-P_c (congruent modulo every m_i):
  - in a window step: DRE fails while MIE and FRE pass;
  - in the final output: FRE and `final_representative` fail.
- Wrong limb sign: a negative value zero-extended; the top limb +1 instead of −1; the top limb negated in a step.
- Swapped rows in the final output, and in a G step (MIE and DRE fail).
- Transposed output.
- Wrong k:
  - k = k_cert − 1 with otherwise correct data: `config` FAIL;
  - data from the wrong-k chain under the certified k: MIE and DRE fail.
- A flipped bit outside R16 under Freivalds+rows: caught by both vectors, with the row localised.
- rows.txt not in R16 order: `config` FAIL.
- A W "control" that outputs the true value instead of the residue result: not flagged, so the verdict is FAIL.
- G at c_min − 1: `config` FAIL.
- Track A, for w = 16 and w = 32: off-by-one in one entry (exhaustive, and Freivalds with the entry outside R16), flipped bit, swapped rows, transposed output, and wrong limb sign (w = 32).
- A2 with a wrong c: `config` FAIL.
- Malformed input (wrong file size, missing step file, d ≠ 2k): exit 2.

**n = 1024 performance check** (`--perf`):
- TL C1, n = 1024, c = 20, d = 34, exhaustive: PASS.
- The same run with one off-by-P_c entry in step k: DRE FAIL, exactly 1 mismatch, at the right location.

## 8. Measured CPU cost

Measured on the target host CPU: netlib reference BLAS, single-threaded at about 8.7 GFLOP/s per thread, with ≤ 4 worker threads, under `nice -n 10`.

"CPU" below is user + system time. The wall time is with up to 4 threads.

**Pre-run tools:**

| Tool and scope | Wall | CPU | Peak RSS |
|---|---|---|---|
| `gen.py` (KAT, digests including n = 4096 X) | 0.2 s | 0.2 s | 0.55 GB |
| `certify_tl.py` n = 1024, c = 8 and c = 20, including full M·M⁻¹ products and the Python-integer cross-check | 7.0 s | 6.9 s | 0.13 GB |
| `plan_g.py` n ∈ {1024, 4096}, d ∈ {2, 8} | 1.4 s | 1.0 s | 0.68 GB |
| `expected_w.py` | < 1 s | < 1 s | small |

**`verify_c.py`:**

| Run | Method | Wall | CPU | Peak RSS |
|---|---|---|---|---|
| TL C1, n = 1024, c = 20, d = 34 (heaviest TL; C2 is cheaper) | exhaustive | 23.4 s | 90.8 s | 1.46 GB |
| W C1, n = 1024, c = 8, d = 4 | exhaustive | 1.2 s | 4.7 s | ≤ 0.47 GB |
| G C1, n = 1024, d = 8, c = 11 | exhaustive | 2.6 s | 10.0 s | ≤ 0.88 GB |
| G C1, n = 4096, d = 8 | Freivalds + R16 rows (timed on zero-filled files) | 4.9 s | 4.9 s | 1.8 GB |
| G, n = 4096, d = 8 (estimate from one timed 64-row block: 8.3 s × 64 blocks) | exhaustive (`--method exhaustive-exact`) | ≈ 130 s | ≈ 530 s | ≈ 1.5 GB |

The exact G values at n = 4096, d = 8 reach only 64 bits, well below the 99-bit planner bound, so the limb count stays small.

**`verify_a.py`:**

| Run | Method | Wall | CPU | Peak RSS |
|---|---|---|---|---|
| w = 32, n = 1024 (w = 16 is cheaper) | exhaustive | 0.6 s | 2.3 s | ≤ 0.88 GB |
| w = 32, n = 8192 (timed on a zero-filled 1 GB file) | Freivalds + R16 rows | 11.0 s | 11.0 s | 1.9 GB |

**`selftest.py`:**

| Scope | Wall | CPU |
|---|---|---|
| Small suite (n ≤ 256) | ≈ 5 s | ≈ 5 s |
| `--perf` | ≈ 190 s, of which 135 s generates the n = 1024 reference outputs | ≈ 135 s for the generation (single thread) + 2 × 91 s for the two n = 1024 verifications |

Verification at the pilot sizes is cheap compared with GPU session time. Exhaustive n = 4096 for G is feasible at about 9 CPU-minutes per run directory; see issue 2 in §10.

## 9. Tool hashes

```
2ef632a1d59e61ae7a05df11a35ea3239d908e7a87df243cb75890983fef5c2b  gen.py
57ac4b2766e5f735cfbff052eac82d9769a4c81cd3514b7b54ff3b06b4d5cda1  xexact.py
e89a68ac05f28716d841cd0aa10cd6fb970b76cc18e7b43a91a6f31e3edeb885  certify_tl.py
82d142696add058193b2a6de2381df7b031dd4e956e41adfb3bd642d1709bc8f  plan_g.py
34505d0296a33d34e460638e2318da7f650667449e7a02e9a1fdd0dd7a93f752  expected_w.py
71b1cd1108323c61d0f1e452d2fa942c64550457512efea7b4c0f6908addbd8d  verify_c.py
5da599996123e8978a9aa61c351cbd5a3c4e3b1752d8939209d4121e3f18204c  verify_a.py
fce826ecfa57f91e9d4815c4f94fc1e8df4445d520ee24875beaa8715736e0bf  selftest.py
```

`verify_c.py` imports `gen.py`, `xexact.py` and `certify_tl.py`. `verify_a.py` imports `verify_c.py`, `gen.py` and `xexact.py`. `freeze.json` should therefore record all eight hashes.

## 10. SPEC points found ambiguous or worth noting

None of these changes a result. Each records an interpretation the verifier had to choose. They are listed so the lead can confirm or override them.

1. **Freivalds vectors for Track C are not specified.** §3.3 says "Freivalds with two vectors" but names no stream; §4 gives UNI(1, 13+v, l, 0, 0, 2^32−1) for Track A only. The verifier uses the §4 vectors for Track C as well. Also, §4 does not state the range of v; the verifier assumes v ∈ {0, 1}.
2. **"Exhaustive-exact where feasible" (G, n = 4096) has no feasibility criterion.** The default at n > 1024 is Freivalds + R16 rows. Exhaustive costs about 530 CPU-s per run directory and is available with `--method exhaustive-exact`. Even then, C1 MIE and DRE at n = 4096 remain R16-scoped, because §3 has C1 write only `steprows`. The lead should say which the pilot uses.
3. **G C1 MIE scope at n = 1024.** §3.3 says "MIE on R16 rows of every materialised step". However, §3 has C1 write full `step_<j>` files at n ≤ 1024, and Amendment 1 §2.3 samples only at n > 1024. The verifier checks MIE (and DRE) exhaustively at n ≤ 1024, which is a superset. §3.3 does not mention DRE for G; the verifier applies §3's C1 definition (every entry).
4. **rows.txt is underspecified.** Its format is not given, and neither is whether it is required for C2 or at n ≤ 1024. The verifier accepts integers separated by whitespace, commas or brackets. It requires exactly R16 in order, duplicates kept. The file is required only together with `steprows` files and is validated whenever it is present.
5. **No verdict rule for a CERTIFIED-NEGATIVE run.** §8 does not define one, and §3.2 defines only `flagged`. The verifier's rule is that `verdict` is PASS when the run is flagged, and MIE and DRE pass on the materialised in-interval steps (W C1 steps 1–3). `final_representative` (whether the decoded value equals rep(−2^75 mod P_8)) is reported but not gated, because §3.2 says it is "expected" and "reported".
6. **The `mismatches` format is unspecified in §8.** The verifier reports a dict of counts per check, plus `first_mismatches`.
7. **The TL c = 20 chain magnitude is larger than the brief assumed.** The brief mentions about 2^184. At n = 1024, c = 20, the exact intermediates reach bit length **191** over the full matrix (step 17; 189.98 on R4). They still fit int192, whose range is [−2^191, 2^191), but with no margin. This does not affect the SPEC outputs: decoded values satisfy |V| ≤ P_20/2 ≈ 2^154.4. It would matter for any exact reference that stores intermediates in int192: that is just safe at n = 1024 and unsafe for larger n or S. The verifier's arithmetic has no width limit.
8. **k differs from the Amendment 1 planning table.** The certified k is 8 (c = 8) and 17 (c = 20), where the planning table expected 9 and 18. The SPEC says the certificate fixes k, so this is not an error. It does mean the builder must take k from `tl_certificate_n1024_c<c>.json`, not from the Amendment table.
9. **§3.1 step 4 has one automatic check.** k − 1 = j0′ meets the threshold by definition, so only step k is a real check. The window certificate is a certificate on the maximum: in the full c = 20 matrix, steps 16 and 18 still have 87 entries inside I, while the peak step 17 is 100 % outside, consistent with Amendment 1 [K2.4].
10. **k and d are redundant in the TL params.** The verifier treats d ≠ 2k in params.json as malformed (exit 2), and k ≠ certified k as a configuration FAIL (exit 0, verdict FAIL). A chain run with a wrong k still returns X, so FRE alone cannot detect it.
11. **G runs below c_min are a configuration FAIL.** A G run directory with c < c_min is not admitted by §3.3. The verifier still computes FRE, MIE and DRE but sets `config` to FAIL, because §3.3 admits G only via the fast path. An ADMITTED-E route would be possible from the exact computation, but X1 does not use it.
12. **The Freivalds bound applies only to errors that do not depend on r.** The 2^−32-per-vector bound assumes the error does not depend on r. The vectors are seeded and public, so the bound covers implementation faults, not adversarial outputs. The R16 rows are exhaustive regardless.

## 11. Usage

```
python3 -I gen.py                         # out/kat.json
python3 -I certify_tl.py                  # out/tl_certificate_n1024_c{8,20}.json (exit 1 if UNCERTIFIED)
python3 -I plan_g.py                      # out/g_plan.json
python3 -I expected_w.py                  # out/w_expected_n1024_c8_d4.json
python3 -I verify_c.py <run-dir> <out.json> [--method exhaustive-exact|freivalds+rows] [--threads N<=4]
python3 -I verify_a.py <run-dir> <out.json> [--method exhaustive-exact|freivalds+rows] [--threads N<=4]
python3 -I selftest.py [--perf] [--workdir DIR] [--keep]
```

Run on the shared host with `nice -n 10`. The tools set OPENBLAS_NUM_THREADS and OMP_NUM_THREADS to 4 and never use more than 4 worker threads.
