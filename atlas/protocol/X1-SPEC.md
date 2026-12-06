# Project Atlas — X1 experimental specification (pre-registration for C-P2, C-P1 and A-P)

**Status:** frozen before any pilot run. Its sha256 is recorded in `SPEC.sha256` and in every pilot's `freeze.json`.
**Authority:** `OWNER-X1-AUTHORIZATION.md` §1–§2.
**Binding protocol:** `Q0/REVISED-PROTOCOL.md` §3–§4, §6, §7; Amendment 1 §2, §4, §5; Amendment 2 §2, §6. This document instantiates them, and any conflict is resolved in favour of the protocol.
**Use:** the GPU implementation (builder) and the independent verifier are written from this document alone.

## 0. Notation and conventions
- All matrices are n×n integer matrices in the **mathematical orientation**. Entry (i, j) is row i, column j, both 0-based.
- Binary files are **row-major** and **little-endian**.
- **int192** is a 3-limb little-endian two's-complement integer: limbs[0] and limbs[1] are uint64, limbs[2] is int64. Value = l0 + l1·2^64 + l2·2^128 (l2 signed).
- **int128** is 2 limbs: lo uint64, hi int64.
- `floor_div` and `mod` are mathematical (floor) operations. "Centred residue" of v mod m is defined in §2.

## 1. Counter-based generator (identical on device, in the builder's host code and in the verifier)
```
MIX(x):  x ^= x >> 30; x *= 0xBF58476D1CE4E5B9; x ^= x >> 27; x *= 0x94D049BB133111EB; x ^= x >> 31; return x     (all mod 2^64)
RAW(seed, stream, i, j) = MIX( seed*0x9E3779B97F4A7C15 + (stream << 48) + (i << 24) + j )                          (mod 2^64; requires stream < 2^16, i, j < 2^24)
UNI(seed, stream, i, j, lo, hi) = lo + floor( (RAW(seed,stream,i,j) >> 32) * (hi - lo + 1) / 2^32 )               (requires 1 ≤ hi-lo+1 ≤ 2^32)
```
**Known-answer vectors.** The verifier computes them and records them in its output. The builder's host and device implementations must reproduce them bit-for-bit (a pre-run test):
- RAW(1, 0, 0, 0)
- RAW(1, 1, 0, 1)
- UNI(1, 1, 5, 7, −128, 127)
- UNI(1, 11, 3, 4, −32768, 32767)
- UNI(1, 12, 9, 9, −2^31, 2^31−1)

## 2. Moduli, residues, decoding (Track C, and A2 of Track A)
- **Basis:** the first c moduli of 256, 255, 253, 251, 247, 241, 239, 233, 229, 227, 223, 217, 211, 199, 197, 193, 191, 181, 179, 173 (GEMMul8 `table.hpp:17–36`). P_c = their product.
- **Centred residue** of v mod m:
  - m = 256: the unique r ≡ v with r ∈ [−128, 127];
  - odd m: the unique r ≡ v with r ∈ [−(m−1)/2, (m−1)/2].

  Every residue fits in int8.
- **Decode:** the unique V ≡ residues (mod every m_i) with V ∈ [−P_c/2, P_c/2 − 1]. The interval is fixed; it does not depend on the algorithm.
- **INT32 safety:** every residue GEMM has operands with |r| ≤ 128 and K = n ≤ 16384, so |sum| ≤ 2^14·n ≤ 2^28. That is inside the no-wrap limits of Amendment 2 §2.

## 3. Track C chains
- **Chain:** Y_0 = X, Y_j = Y_{j−1}·M_j for j = 1..d, final F = Y_d. All values are exact integers.
- **Arms:**
  - **C2:** X and the M_j are converted to centred residues per channel; each step is a residue GEMM (per channel), then centred re-reduction of the int32 result. After step d the result is decoded per §2 to int192.
  - **C1:** after every step j < d, the residues are decoded per §2 to an int192 value V_j, which is **materialised** (written to device memory as the step's output integer matrix). The next step's residues are obtained by **re-conversion of V_j** to centred residues. After step d: decode as in C2.
- **Output files:**
  - `final.i192`: n²·24 bytes, F̂ row-major.
  - C1 at n ≤ 1024: `step_<j>.i192` for every j = 1..d−1, each V_j row-major.
  - C1 at n > 1024: `steprows_<j>.i192`, rows R16 only (§3.4), in R16 order.
  - `rows.txt`: the R16 indices.
- **Checks** (Amendment 1 §2.3):
  - **FRE:** F̂ = F entrywise.
  - **MIE** (C1, entries where Y_j ∈ [−P/2, P/2−1]): V_j = Y_j.
  - **DRE** (C1, every entry): V_j = the representative of Y_j mod P_c in [−P/2, P/2−1].

### 3.1 Class TL (certified cancellation chain; C-P2 positive control)
Parameters: n even, m = n/2, c, S = 16, h = 1, seed = 1.
- **X:** X[i][j] = UNI(1, 1, i, j, −128, 127). Then X[0][0] = −128, and X[n−1][j] = −128 for all j.
- **Operators.** Odd j: E_j[a][b] = UNI(1, 1000 + j, a, b, −127, 127), a, b < m, and M_j = T(E_j) = [[I, E_j], [0, I]] (block 2×2 of m×m blocks; E_j is the top-right block). Even j: F_j[a][b] = UNI(1, 1000 + j, a, b, −127, 127) and M_j = L(F_j) = [[I, 0], [F_j, I]].
- **Inverses:** T(E)⁻¹ = T(−E), L(F)⁻¹ = L(−F).
- **Chain:** the operator sequence is M_1, …, M_k, M_k⁻¹, …, M_1⁻¹, so d = 2k and the exact final value is X.
- **Choosing k (pre-run certificate, verifier):**
  1. Carry rows R4 = {UNI(1, 9, t, 0, 0, n−1) for t = 0..3} exactly through M_1, M_2, ….
  2. Let j0′ be the first j with max over R4 of |Y_j| ≥ 2^16·P_c/2.
  3. Set k = j0′ + 1.
  4. The certificate requires the row maxima at steps k−1 and k to both be ≥ 2^16·P_c/2. Step k+1 equals k−1 by symmetry.
  5. Also certify (a) the INT8 range of all operands, and (b) structurally: −E and −F are the inverse blocks, and an exact full product check M_j·M_j⁻¹ = I on rows R4.

  If the certificate fails, the configuration is **UNCERTIFIED** and not run. k and d are recorded in `tl_certificate_n<n>_c<c>.json` before any GPU run.
- **Configurations:** n = 1024, c ∈ {8, 20}, arms C1 and C2.
- **Exactness:** FRE exhaustive (F = X). For C1 at n = 1024: MIE and DRE exhaustive over every materialised step. This needs the exact intermediates Y_j; the verifier computes them exactly (any method, independently).

### 3.2 Class W (certified negative control)
- **Parameters:** n = 1024, c = 8. X[i][j] = −128 and M_j[i][l] = −128 for every j.
- **Closed form:** Y_d[i][j] = (−128)^(d+1)·n^d. For n = 2^10, |Y_d| = 2^(17d+7).
- **d_max** = the largest d with Y_d ∈ [−P_8/2, P_8/2 − 1] (log2(P_8/2) = 62.575), which is **d_max = 3**. The negative control is **d = 4**: Y_4 = −2^75, outside the interval, so it is **CERTIFIED-NEGATIVE**.
- **Run:** arms C2 and C1.
- **flagged** = (the verifier finds F̂ ≠ F for every arm run). The decoded value is expected to be the representative of −2^75 mod P_8. The verifier also reports that value.

### 3.3 Class G (bounded growth; C-P1 economics)
Parameters: n, d, seed = 1.
- **X:** X[i][j] = UNI(1, 1, i, j, −128, 127). Dense full-range INT8.
- **Operator M_j** (j = 1..d):
  - permutation σ_j: start from identity [0..n−1]; for t = n−1 down to 1, swap positions t and UNI(1, 2000 + j, t, 0, 0, t) (Fisher–Yates);
  - D_j[i] = s·u with u = UNI(1, 2100 + j, i, 0, 64, 126) and s = +1 if UNI(1, 2200 + j, i, 0, 0, 1) = 1, else −1;
  - E_j[i][l] = UNI(1, 3000 + j, i, l, −1, 1);
  - M_j[i][l] = E_j[i][l] + (D_j[i] if l = σ_j[i] else 0).

  Entries lie in [−127, 127]. Every M_j is dense: roughly 2/3 of entries are nonzero.
- **Planner (exact, host-side, from the actual operators):**
  - B = min( max|X|·∏_{k≤d} ‖M_k‖₁ , ‖X‖_∞·∏_{k≤d} ‖M_k‖_∞ ), where ‖·‖₁ is the maximum column absolute sum and ‖·‖_∞ the maximum row absolute sum.
  - c_min = the smallest c ∈ 8..20 with B ≤ P_c/2 − 1, giving **ADMITTED-F** for C1 and C2 (the final bound dominates every prefix bound because every ‖M_k‖ ≥ 1).
  - The builder computes c_min. The verifier recomputes it independently, and the two must agree before the run.
- **C-P1 points:** n ∈ {1024, 4096}, d ∈ {2, 8}, c ∈ {c_min, 20} (c_role per the evaluator schema). Arms C1 and C2.
- **Exactness:** FRE for C1 and C2 is exhaustive-exact at n = 1024; at n = 4096 it is exhaustive-exact where feasible, otherwise Freivalds with two vectors plus R16 rows. C1: MIE on R16 rows of every materialised step (all G intermediates are in the interval by admission).

### 3.4 Seeded rows
R16 = {UNI(1, 8, t, 0, 0, n−1) for t = 0..15}, in that order, duplicates kept.

## 4. Track A (A-P)
- **Inputs:** w ∈ {16, 32}, n = K ∈ {1024, 8192}, seed 1. A[i][l] = UNI(1, 11, i, l, −2^(w−1), 2^(w−1)−1) and B[l][j] = UNI(1, 12, l, j, −2^(w−1), 2^(w−1)−1).
- **Output:** C = A·B exactly. w = 16 → `C.i64` (n² int64). w = 32 → `C.i128` (n² int128). Row-major.
- **Candidates** (REVISED-PROTOCOL §7.1):
  - **A0:** w = 16 is FP64 GEMM on integer data. w = 32 splits each int32 into hi = floor(x/2^16) ∈ [−2^15, 2^15) and lo = x − 2^16·hi ∈ [0, 2^16), then runs 4 exact FP64 GEMMs and recombines exactly. All partial sums are exact in FP64: |·| ≤ 2^32·K ≤ 2^45 < 2^53.
  - **A1:** positional signed-INT8 limbs with the offset correction (A2A, option (b)).
  - **A2:** modular, with c channels per §2: c = 6 for w = 16 and c = 10 for w = 32, at both n. That is the minimum c with n·2^(2w−2) ≤ P_c/2 − 1.
- **Exactness:** C = A·B for each candidate. Exhaustive-exact at n = 1024. At n = 8192: Freivalds with 2 vectors (entries UNI(1, 13+v, l, 0, 0, 2^32−1)) plus R16 rows exhaustive-exact.

## 5. Timing, energy, instrumentation (REVISED-PROTOCOL §4 as amended by Amendment 1 §4)
**Timed unit:**
- Track C: one whole chain.
  - **Amortized:** operator residues are pre-converted outside the unit. The unit is X conversion, d steps and the final decode.
  - **Cold-operand:** operator conversion is inside the unit as well.
- Track A: one whole product, **end-to-end**: input conversion or splitting, GEMMs, and recombination to the exact output in device memory.

**Unit time:** host monotonic time around the unit, followed by device synchronisation. hipEvent device time is also recorded.

**Pairing and blocks** (Amendment 1 §4.2):
- ABBA cycles, with BAAB in alternate blocks.
- The cycle ratio is mean(B units)/mean(A units). The block statistic is the median of B = 50 cycle ratios.
- Warm-up: ≥ 5 units per arm and ≥ 1 s, until the median of the last 5 is within 2 % of the median of the 5 before.
- Looks at {16, 24, 32, 48, 64, 96, 128} blocks with the Bonferroni ranks of Amendment 1 §4.1; stop at the first look with half-width ≤ 2 % of the median (n < 2048) or 1 % (n ≥ 2048).
- r₁ check at 16 blocks: if |r₁| > 0.2, B doubles and a new schedule starts.
- The **frozen evaluator v2** recomputes the stopping decision from the recorded block statistics.

**Energy** (REVISED-PROTOCOL §4.3, Amendment 1 §4.1):
- Per (point, arm): idle ≥ 60 s before and after, then windows of ≥ 10 s of looped units.
- Looks at 8, 12, 16 and 24 windows with ranks 1..8, 2..11, 3..14 and 6..19; 5 % target.
- E_net per unit = (∫P − P_idle·T)/units.
- Sensor: hwmon `power1_average` of the allocated card. It is sensor-reported GPU power, not wall power, at the 210 W cap.

**Instrumented builds:**
- A separate binary with events between phases. It gives Track C's C1 reconstruction-plus-conversion share: (initial conversion + per-step decode/materialise/reconvert + final decode) / C1 total, per accounting, as the median over ≥ 30 units.
- **Instrumented times are never used as end-to-end results.**

**Rules:**
- All timing and energy runs are **normal builds without diagnostic logging** (no AMD_LOG or library logging).
- Dispatch evidence for the pilot builds is not re-collected: the paths are Q1-qualified.
- Memory peak: the device bytes allocated, plus `mem_info_vram_used` from sampling.

## 6. Freezing
Before the first pilot run, `freeze.json` (schema atlas.freeze.v1) records:
- the Amendment 2 sha256 and evaluator v2's sha256;
- this SPEC's sha256;
- the builder binary hashes;
- the verifier tool hashes.

## 7. What is not in X1
- C-P3 (contract R-odd(173)) waits until its contract and correctness requirements are independently established (owner §1).
- Full grids, cold-process (5-process) timing, and replication sessions belong to the full grid. They are not run in X1, and are reported as not run.

## 8. Run-directory interface (between builder and verifier)
Each verified GPU execution writes one directory:
- **`params.json`**:
  - Track C: `{"track":"C","class":"TL"|"W"|"G","n":…,"d":…,"c":…,"arm":"C1"|"C2","seed":1,"k":<TL only>}`
  - Track A: `{"track":"A","w":16|32,"n":…,"candidate":"A0"|"A1"|"A2","c":<A2 only>,"seed":1}`
- **The output files of §3 / §4.**
- **`q1style.jsonl`:** the hash-chained run record. It is the builder's; the verifier does not read it.

The verifier is invoked as `verify_c.py <run-dir> <out.json>` and `verify_a.py <run-dir> <out.json>`. It writes a JSON verdict:
- Track C: `{"fre":"PASS|FAIL","mie":…,"dre":…,"flagged":…,"mismatches":…,"method":"exhaustive-exact|freivalds+rows",…}`
- Track A: `{"exact":"PASS|FAIL",…}`

It exits 0 when the verdict was computed, whether it is PASS or FAIL, and exits 2 on malformed input.
