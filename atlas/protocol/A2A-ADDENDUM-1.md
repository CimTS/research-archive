# Project Atlas — A2A Addendum 1: corrections to the A2A report

| Field | Value |
|---|---|
| Corrects | `A2A-report.md`, 57,082 bytes, sha256 `e227fec5e80376e0b82b1a48e540de79d9a53f23b02447a2e3e9e341c4af488f` (the same value as `evidence/EVIDENCE-MANIFEST.tsv` line 2) |
| Date | 2026-12-05 |
| Authority | Owner acceptance and Q0 authorization, `../Q0/OWNER-Q0-AUTHORIZATION.md` (verbatim copy): resource policy at lines 9–29, mathematical corrections at lines 55–63, the instruction to use a separately hashed addendum at line 75 |
| Scope | This addendum corrects the timing account (§1), the resource policy (§2) and the mathematics (§3), and lists every change in §4. It does **not** change the disposition. A2A remains **PARTIAL**. The revised experimental protocol that replaces A2A §6 and the resource request in §8–9 is a separate document: `../Q0/REVISED-PROTOCOL.md`. |
| Original files | Not modified. Only new files were added under `A2A/`: this addendum, its `.sha256`, `scripts/addendum1_checks.py`, `evidence/addendum1_checks.out` and the two hash lists in `evidence/addendum1_preexisting_sha256_*.txt`. The before and after hashes are in §5. |
| Evidence | `python3 -I scripts/addendum1_checks.py A2A-report.md sources/gemmul8/GEMMul8/src/oz2/common/table.hpp > evidence/addendum1_checks.out`. The script uses the standard library only and fixed seeds. Every claim below is an assertion in it, so a false claim aborts the run. **98 checks pass.** Two runs gave byte-identical output. Section labels T0–T5 refer to that output. |

Line numbers like "line 572" refer to `A2A-report.md`. The citation keys [G …], [R …], [P…] and [D …] are the original's (its lines 9–15). [E file] means a file in `evidence/`.

---

## 1. Corrected timing account

| | Original | Corrected |
|---|---|---|
| A2A main-thread wall time | "about 2026-12-05 21:10 → 21:40 (UTC) … about 30 minutes" (line 610). `evidence/command-log.md` line 16 repeats "21:23-21:40". | **1,104,856 ms = 18 min 24.9 s ≈ 18.4 minutes**, as measured by the agent harness and reported to the lead. The research agent's own hand-back said 21:10–21:28. |

Corroborating local timestamps:
- The first logged action is at 21:10:44 (`evidence/command-log.md` line 2).
- The report's mtime is 21:27:49 (`EVIDENCE-MANIFEST.tsv` line 2).
- The manifest file was written at 21:28:24 (filesystem mtime).
- 21:10:44 + 1,104.856 s = 21:29:08.9, which is consistent with all three [E addendum1_checks.out T0].

"21:40" was later than the last artifact, so it cannot have been an end time. The two 2–3 minute paper-reading agents (line 610) ran inside the 18.4 minutes. Other expenditure figures in §8 (disk, CPU, GPU = 0) are unaffected.

## 2. Resource-policy correction

Per the owner, there are **no predetermined execution-time, CPU-hour, GPU-hour or energy limits**. These quantities are measured and reported, but they are not termination criteria (owner text lines 11–17).

**Withdrawn:**

| Original | Location | Status |
|---|---|---|
| Build "cap of 2 h CPU wall" | line 607; repeated as "capped at 2 h CPU" at line 640 | **Withdrawn.** Build time is measured and reported. |
| "≤ 4 GPU-hours" | line 642; the 3–4 GPU-hour estimate at line 604 | **Withdrawn as a limit.** Line 604 is kept as a planning estimate only. |
| "≤ 1.5 kWh" | line 642 | **Withdrawn.** It was also inconsistent with the report's own §8 table (line 605), which gives "≤ 300 W TBP × 4 h ≈ 1.2 kWh upper bound": 300 W × 4 h = 1.2 kWh ≠ 1.5 kWh [E T0]. Both numbers are now moot. Note also that both cards run with a 210 W power cap (`../Q0/evidence/target-inventory-2.txt`, "hwmon power cap range"), so a 300 W figure does not describe the current operating condition. |
| "≤ 8 CPU cores" | line 642 | Withdrawn as a limit. Parallelism is now set by the memory and service-interference protections below. |
| "5 GB disk" for the build | line 640 | Kept as a **planning estimate**. The binding protection is the 20% free-space reserve, below. |

All estimates in line 593 and lines 597–607 remain **planning figures only**.

**Protections that remain** (owner text lines 19–27; operationalised in `../Q0/REVISED-PROTOCOL.md` §3):
1. **Memory exhaustion,** both device and host. On the target host, 14 GiB of RAM and 34,208,743,424 B of VRAM per card.
2. **Insufficient filesystem capacity.** The 20% free-space reserve is preserved. On the target host that leaves about 11.28 GB of headroom.
3. **Unsafe hardware operating conditions.**
4. **Interference with operational services.**
5. **Demonstrably stalled processes.**
6. **Invalid numerical results.**
7. **Redundant experiments** that no longer answer a meaningful research question.

The VRAM figures at lines 599 and 642 were computed against a nominal 32e9 B. They are superseded by the inventoried 34,208,743,424 B, whose 80% budget is 27,366,994,739 B [E T5]. Line 642's "≤ 26 GB VRAM peak" also slightly exceeded its own 20%-headroom rule from line 599 (0.8 × 32e9 B = 25.6e9 B); this is a minor inconsistency, now moot. Line 642's "≤ 16 GB host RAM" was written before the target host was known; that host has 14 GiB in total.

---

## 3. Mathematical corrections

### 3.1 Full-range signed INT8 magnitudes: 128, not 127 [E T1]

**What was wrong.** Line 572 states that a chain of d products of n×n INT8 matrices has |Y| ≤ (127n)^d · 127 in the worst case. For full-range signed INT8 operands [−128, 127] this is **false**. The largest magnitude of one entry is 128 (for −128), so the bound is |Y| ≤ (128n)^d · 128 = 128^(d+1) n^d.

**Counterexample.** All entries −128 give Y = (−128)^(d+1) n^d, which exceeds (127n)^d · 127 for every n ≥ 1 and d ≥ 0. This was checked for n ∈ {1,2,3,5} and d ∈ 0..4 by explicit matrix products. For example, n=2, d=3 gives 2,147,483,648 against the stated bound of 2,081,157,128.

**Exact attainable interval** of every entry of Y = X·M1·…·Md, with d GEMMs and d+1 INT8 factors on each of the n^d paths:

| d | Interval | Where the maximum magnitude is attained |
|---|---|---|
| odd (d+1 even) | [ −127·128^d·n^d , +128^(d+1)·n^d ] | positive side; all −128 gives +128^(d+1) n^d |
| even (d+1 odd) | [ −128^(d+1)·n^d , +127·128^d·n^d ] | negative side; all −128 gives −128^(d+1) n^d |

**Why this is the exact interval:**
- Each path product lies between the extreme products of d+1 factors from [−128, 127]. Those extremes were verified exhaustively for 1–2 INT8 factors and for 3–6 factors on reduced alphabets.
- A uniform assignment attains an extreme on every path at once: all −128, or X = 127 with every M_k = −128.
- The chain extremes were confirmed by exhaustive enumeration on small alphabets.

The signs therefore alternate with depth. When d is even, a positive value of magnitude 128^(d+1) n^d is **not** attainable: the positive maximum is 127·128^d·n^d.

**Where 127 *is* correct.** It is correct for operands restricted to [−127, 127], in particular centered residues of odd moduli ≤ 255 (|r| ≤ (m−1)/2 ≤ 127). The modulus 256, stored centered in int8, admits −128.

The original's S9 prototype drew its operands from [−127, 127] only (`randint(-127,127)` and `choice((-127,127))` in `scripts/atlas_bounds_check.py` S9), so −128 was never exercised there, although line 221 describes the operands as "INT8 matrices".

**Exact d_max.** d_max is the largest number of GEMMs for which every entry of Y is uniquely decodable from the first k GEMMul8 moduli. It was computed with integers [E T1] for four decoding conventions:

| Convention | Admissible interval |
|---|---|
| (i) symmetric | \|Y\| ≤ ⌊(P−1)/2⌋ |
| (ii) centered mixed radix with 256 first | [−P/2, P/2−1] |
| (iii) the original S9 CRT convention | (−P/2, P/2] |
| (iv) asymmetric | any P consecutive integers |

In every tabulated case all four conventions give the **same** d_max. Asymmetric decoding never gained a GEMM there; the script asserts that it can never gain more than one.

| k (log2 P) | n=1 | 2 | 8 | 16 | 64 | 256 | 1024 | 4096 | 8192 | 16384 |
|---|---|---|---|---|---|---|---|---|---|---|
| 8 (63.58) | 7 | 6 | 5 | 5 | 4 | 3 | 3 | 2 | 2 | 2 |
| 10 (79.24) | 10 | 8 | 7 | 6 | 5 | 4 | 4 | 3 | 3 | 3 |
| 12 (94.80) | 12 | 10 | 8 | 7 | 6 | 5 | 5 | 4 | 4 | 4 |
| 14 (110.16) | 14 | 12 | 10 | 9 | 7 | 6 | 6 | 5 | 5 | 4 |
| 15 (117.78) | 15 | 13 | 10 | 9 | 8 | 7 | 6 | 5 | 5 | 5 |
| 16 (125.38) | 16 | 14 | 11 | 10 | 9 | 7 | 6 | 6 | 5 | 5 |
| 18 (140.45) | 18 | 16 | 13 | 12 | 10 | 8 | 7 | 6 | 6 | 6 |
| 19 (147.94) | 19\* | 17 | 13\* | 12 | 10 | 9 | 8 | 7 | 6\* | 6 |
| 20 (155.37) | 21 | 18 | **14** | 13 | 11 | 9 | **8** | 7 | 7 | 7 |

\* The original's 127 bound gives one more GEMM than is valid: 20, 14 and 7 instead of 19, 13 and 6.

**Consequences:**
- **127 overstates d_max** by exactly one GEMM in 3 of the 90 tabulated cases. In a wider search (k = 2..20, n = 1..4999 and n = 2^13..2^19) it does so in 308 (k, n) pairs, and never by more than one [E T1].
- The original's approximation d_max ≈ (log2(P/2) − 7)/(7 + log2 n) uses 7 = log2 128. Rounded down, it agrees with the exact 128-based value in all 81 tabulated cases with n > 1. So the *formula* was effectively the corrected one; the *stated inequality* was wrong.
- **Line 573** (c=20, n=1024: ≈ 8) is **confirmed**.
- **Line 574** ("For n=8: about 15") is **wrong**. The exact value is **14** under every convention, and also under the 127 bound. 15 fails because the bound 2^157 exceeds P/2 ≈ 2^154.37. The original rounded instead of taking the floor.

**Sweep of every occurrence of "127" in the original** [E T1, sweep]:

| Line | Verdict |
|---|---|
| 26 | Correct: the maximum of two signed int8 digits |
| 93 | Correct: the operand pair of the K=23 collision |
| 141, 155 | Correct: full INT8 range written as [−128,127] |
| 142, 151, 239 | Correct: centered residues of odd moduli |
| 154 | The 127 (carried residue of an odd modulus) is correct, but the printed sum is wrong; see §3.4 |
| 159 | Correct: residue of −2^31 mod 255 |
| 182 | Correct: Karatsuba range |
| 474, 488 | Not INT8 content: the digits are part of paper line numbers |
| **572** | **Wrong:** must use 128 |

No other line uses 127 where 128 is required.

### 3.2 Intermediate wrapping vs loss of unique final reconstruction [E T2]

For a chain of **only additions, subtractions and multiplications** (GEMMs included), reduction mod P is a ring homomorphism. Intermediates may exceed the decoding interval, or wrap, any number of times without harm. Correctness requires only that the **final exact value** lies in the chosen decoding interval: centered, or the appropriate asymmetric interval.

A **silent wrong answer** happens only when that final value (or a value that is materialised, rounded, compared or base-extended; see §3.3) leaves the interval. In that case the decoded value is congruent to the true one mod P, lies inside the interval, and nothing signals the error.

The script demonstrates this with the residue pipeline modelled exactly: INT8 residue operands, INT32 accumulation with wrap modelled, and centered re-reduction after every GEMM.

| Chain | Basis | Peak intermediate | Final | Result |
|---|---|---|---|---|
| 40 × U then 40 × U⁻¹, with U = [[2,1],[1,1]] and U⁻¹ = [[1,−1],[−1,2]] (all entries INT8), X = [[127,−128],[−128,127]] | {256, 255}, P = 65,280 | 1,875,875,483,507,023,973 ≈ 2^60.7, i.e. **2^45.7 × P/2** | X | **Recovered exactly** |
| The same chain, forward part only | {256, 255} | — | ≈ 2^60.7 | **Every entry decodes wrongly**, to a value inside the interval and congruent mod P (silent) |
| X·J^8 with every J entry −128 (full range), then ·D (rows +1/−1, which annihilates constant rows), then +X | first 8 moduli, P/2 ≈ 2^62.6 | ≈ 2^77.0 | X | **Recovered exactly** |
| Exact-integer **C1** (decode to an exact integer after every GEMM, then re-reduce) on the unimodular chain | {256, 255} | — | X | 65 of 80 intermediate decodes are wrong integers, yet the **final is exact**, because a decoded value stays congruent mod P |

**Wording corrections in the original:**
- **Line 53**, "the silent-overflow failure mode": the failure mode is the **final value leaving the decoding interval**, not intermediate overflow. Intermediate overflow of the residue domain is harmless for ring-only chains.
- **Lines 221–223** are correct as written: line 223 conditions the silent failure on the *final* magnitude. Their "depth" counts *matrices* (S9 depth 2 = one GEMM), whereas §7 counts GEMMs. "Depth 8" at line 223 is therefore d = 7 GEMMs in §7 terms.
- **Line 224 is already correct**: "only the final interval must be unique when nothing nonlinear happens between products". No change is needed. One caveat: its witness matrix contains 2^70, which is not an INT8 operand. The T2 chains above give all-INT8 witnesses.
- **Line 462**, "Required: an exact match … whenever 2·max|Y| < P": this is a final-value condition and correct as a sufficient condition. However, its a-priori bound B_d is invalid (§3.5, E3). The phrase "because overflow is silent" should read "because a final value outside the decoding interval is decoded silently and wrongly".
- **Lines 572–573**, "the depth before reconstruction or rescaling is forced": for **exact-integer** chains, mid-chain reconstruction does **not** extend the reachable depth. Decoding and re-reducing preserves the residue class and leaves the capacity unchanged. Depth beyond d_max can be reached only by:
  - (a) **rescaling**, which changes the computed map to a defined rounding map;
  - (b) **growing the basis** by base extension while the value is still inside the current interval (§3.3);
  - (c) a larger basis from the start.

  In a *floating-point* chain, a reconstruction to FP64 followed by re-scaling is itself a rescaling, so the original phrase applies there.
- **Line 581**, "silent failure past P": the failure starts when the final value leaves the decoding interval. That is at |Y| > P/2 for centered decoding, or outside the chosen window of P integers for asymmetric decoding, not "past P".

### 3.3 Rescaling, base extension and nonlinear operations: per-point requirements [E T3]

The representable-interval requirement applies **at each point where a non-ring operation is applied**, not globally:

| Operation | Needs a unique intermediate? | Exact precondition at that point |
|---|---|---|
| Add, subtract, multiply, GEMM, re-reduction, multiplying by a unit mod P | No | None for congruence. |
| **Exact division by a basis modulus q** (2610.05059 RnsDrop: v′ = (v − [v]_q)/q on the basis without q [P2610.05059 641–647, 660–678]) | **No, for congruence.** It needs cross-channel *information* ([v]_q broadcast from channel q), but no interval. | q must divide P and be coprime to P/q, and [v]_q must be taken from channel q with a fixed (centered) convention. The map v ↦ (v − [v]_q)/q sends v + P to the old result + P/q, so it is well defined on residues. **Verified:** for 4,000 true values with \|V\| up to 1000·P (far outside the interval), the RnsDrop residues equal those of (V − [V]_q)/q of the *true* V mod P/q. The same holds for division by a product Q of dropped basis moduli, using [V]_Q obtained by CRT over the dropped channels. With a centered residue, (V − [V]_q)/q = round(V/q), so this is also the **rounding rescale**. |
| Division or rounding by a divisor D that is **not** a product of basis moduli (for example 7 when 7 ∤ P) | **Yes** | It needs V mod D, which is a base extension, so V must lie in the decoding interval. Witness: V = 12345 and V + P (P = 65,280) have identical residues, but ⌊V/7⌋ and ⌊(V+P)/7⌋ differ mod P. |
| **Base extension** to new moduli (centered Garner/MRC, 256 first, the method of [P2610.05059 789–793, 843–846]) | **Yes** | The value must lie in the decoding interval **of the source basis at that point**. For centered MRC with 256 first, that interval is [−P_s/2, P_s/2 − 1]. **Verified exhaustively** for {256,255} → 253 over V ∈ [−P, P]: correct exactly for V ∈ [−32640, 32639]. |
| **Rescale by q, then restore q by base extension** (the "drop then re-extend" pattern of 2610.05059) | Yes, at the restore point | The rescaled value v′ must lie in the reduced basis' interval [−P′/2, P′/2−1]. In terms of the pre-rescale value, for odd q this is V ∈ [−P/2 − (q−1)/2, P/2 − 1 − (q−1)/2], an interval of exactly P values. **Verified** at both ends for {256,255,253,251} with q = 251 (V ∈ [−P/2 − 125, P/2 − 126]). This is the condition 2610.05059's planner enforces ("2B′ < P_L/q" [P2610.05059 667]; "2B ≥ P_L → fail" [P2610.05059 686–690, 728]). |
| **Sign, compare, ReLU, max, abs** | **Yes** | V must lie in the decoding interval, and the operation needs cross-channel information: no single residue channel determines the sign (verified per channel). Witness: V = P/2 + 1 decodes to a negative value, so ReLU gives 0 instead of V and max(V, 1) gives 1. Cross-channel does not mean full CRT: the sign of the most significant centered MRC digit suffices (line 472 is correct). |
| **Materialising or decoding** an intermediate (CRT to an integer or to FP64) | Yes, if the materialised value is used as a result | The value must be inside the interval for the materialised integer to equal the true one. If it is only re-reduced, congruence is preserved (§3.2). |

**Where the original's Track C design uses each point** (lines 465–472):

| Variant | Points where an interval requirement applies |
|---|---|
| **C1** (reconstruct after every product, line 465) | A decode point after every GEMM. The chain's congruence is safe regardless, but each *materialised* intermediate is the true integer only if it lies in the interval. If C1's intermediates are delivered as results (or, in the FP chain, converted to FP64), each step needs its own interval check. |
| **C2** (persistent, reconstruct once, line 466) | **The final decode only.** |
| **C3** (rescale plus base extension, line 467) | The RnsDrop itself needs no interval. **Each base-extension point** needs v′ inside the reduced basis' interval, and the final decode needs the final interval. |
| Sign/compare (line 471) and nonlinear operations | Out of scope for Track C v1 (line 587). Any later use must check the interval at each such point. |

As a side note, 2610.05059's no-rescale planner checks 2B_j < P for every step j, not only the final one [P2610.05059 1916–1918]. For pure ring chains that is conservative. It is equivalent to the final-only condition when the bounds are nondecreasing, as the paper notes.

### 3.4 INT32 accumulator boundary tests: valid cases vs negative controls [E T4]

**The original's gap.** Q1 (line 524) lists "K = 131071/131072 boundary tests" under *correctness*. However, K = 131072 with all (−128)(−128) has an exact sum of 2^31, which is **not representable** in int32. It is a **deliberately overflowing negative control**, not an exactness test. The test vectors are now separated:

| ID | Vector | Exact sum | Exact in int32? | Two's-complement wrap | Saturation (clamp) |
|---|---|---|---|---|---|
| V1 | (−128)(−128), K = 131,071 | 2,147,467,264 | yes | = exact | = exact |
| **N1** | (−128)(−128), K = 131,072 | 2,147,483,648 = 2^31 | **no (negative control)** | −2,147,483,648 | 2,147,483,647 |
| V2 | (−128)(127), K = 131,072 | −2,130,706,432 | **yes**: the negative side is not the binding limit | = exact | = exact |
| V3 | (−128)(127), K = **132,104** = ⌊2^31/16256⌋ (negative-side limit) | −2,147,482,624 | yes | = exact | = exact |
| **N2** | (−128)(127), K = 132,105 | −2,147,498,880 | **no** | +2,147,468,416 | −2,147,483,648 |
| V4 / V5 | ±127·127, K = 133,144 (centered \|r\| ≤ 127) | ±2,147,479,576 | yes | = exact | = exact |
| **N3 / N4** | ±127·127, K = 133,145 | ±2,147,495,705 | **no** | ∓2,147,471,591 | 2^31 − 1 (N3) / −2^31 (N4) |
| V6 | 255·255 unsigned into signed int32, K = 33,025 | 2,147,450,625 | yes | = exact | = exact |
| **N5** | 255·255, K = 33,026 | 2,147,515,650 | **no** | −2,147,451,646 | 2,147,483,647 |
| V7 / V8 | GEMMul8 later block: carried ±127, then 2^17 products ±127·127 | ±2,114,060,415 | yes, margin 33,423,232 | = exact | = exact |
| **N6** | one 2^17 block of full-range (−128)(−128) | 2^31 | **no**: GEMMul8's 2^17 blocking would be unsafe for full-range operands (line 155) | −2^31 | 2^31 − 1 |
| **D1** | 2^17 × (−128)(−128), then 2^17 × (−128)(127) | 16,777,216 | the final fits, but a **partial sum reaches 2^31** | **16,777,216 (exact)** | 16,777,215 in this order |

**Expected behaviour.** N1–N6 are expected to **wrap** under two's-complement arithmetic, or to **saturate** if a clamp were enabled. D1 discriminates between the two:
- With wrap, Z/2^32 is a ring, so any final sum in range is exact even if partial sums overflowed. This is the same argument as §3.2.
- With saturation, the result depends on the accumulation order.

The worst-case safe-K values in lines 141–148 are unchanged, because their partial sums are monotone. The premise at line 137 ("every partial sum must stay in range") is the right conservative rule while the behaviour is unverified.

**The actual hardware or library behaviour is unverified until the hardware phase.** The WMMA clamp wording is ambiguous (lines 359–360). A BLAS path may also split K and reduce partial results elsewhere. So a result characterises the *library path* that ran, not the instruction in isolation. If the library interleaves the K order, D1 may be inconclusive.

**A wrapped sum is still correct mod 256 but not mod an odd m.** For N1:

| | Value | mod 256 | mod 255 | mod 253 | mod 173 |
|---|---|---|---|---|---|
| Exact | 2^31 | 0 | 128 | 167 | 48 |
| Wrapped | −2^31 | **0** | **127** | 86 | 125 |
| Saturated | 2^31 − 1 | 255 | 127 | 166 | 47 |

The wrapped value differs mod every odd GEMMul8 modulus, because 2^32 mod m ≠ 0 for odd m. The saturated value is wrong even mod 256. All 20 moduli are listed in [E T4].

**GEMMul8 blocking, re-verified.**
- GEMMul8's INT8 inter-block reduction calls `mod_small`: Barrett with ⌊2^32/p⌋, then `center_reduced`. For p = 255 on HIP it uses a byte-sum path (`GEMMUL8_INT8_MOD255_BIAS` = 0) [G src/oz2/mod/mod_core.hpp:21-26, 236-240, 335-373; src/oz2/common/table.hpp:186; src/oz2/mod/mod_reduce_matprod.hpp:26-55].
- An exact emulation returns a congruent value with |r| ≤ (p−1)/2 ≤ 127 for every odd modulus, on 32k boundary-dense and random int32 inputs. Analytically, the quotient error is below 1/2 for |a| ≤ 2^31.
- The "+127" carried offset at line 154 is therefore correct.
- For p = 256, `center_reduced` yields [−127, 128]; 256 is exempt from blocking [G src/oz2/core/matmult.hpp:39-42].
- **Line 154's sum is wrong.** 127 + 2^17·16129 = **2,114,060,415**, not 2,113,994,879, which is 65,536 too small. The stated margin of 33,423,232 is correct.

### 3.5 Other errors found while re-checking the original [E T5]

Re-run first. `scripts/atlas_bounds_check.py` and `scripts/atlas_resource_estimate.py`, re-run unmodified with `python3 -I`, reproduce `evidence/atlas_bounds_check.out` and `evidence/atlas_resource_estimate.out` **byte for byte**. The issues below are in the report text or its design, not in the scripts' asserted claims.

| ID | Original | Issue | Correction |
|---|---|---|---|
| E1 | line 154 | Arithmetic: 127 + 2^17·16129 printed as 2,113,994,879 | 2,114,060,415; the margin of 33,423,232 is right (§3.4) |
| E2 | line 574 | "For n=8: about 15" | **14** (§3.1) |
| E3 | line 462 | "B_d … ∏ (row-sum norms) · max\|X\|" is **not a valid bound** for Y = X·M1·…·Md (right multiplication). With n = 4, X all 127 and M1 having 127 in column 0, \|Y\| = 64,516 > 16,129 | Use **max\|X\| · ∏ ‖M_k‖₁** (max column sums) or **‖X‖_∞ · ∏ ‖M_k‖_∞** (row sums, including X's). Both were verified on 300 random chains. 2610.05059's row-sum form is valid there because it multiplies on the *left* [P2610.05059 653–656, 719–725]. |
| E4 | line 600 | "Track A / C device memory: below 5 GB for n ≤ 8192" | Contradicted by the original's own output: Track A int64 at n = 8192 is 1.074 + 4.027 + 1.074 = **6.17 GB** [E atlas_resource_estimate.out]. Track C was never computed; c = 20 at n = 8192 needs ≥ 8.05 GB for residues plus int32 products alone. The full model is `../Q0/scripts/q0_memory_plan.py`. |
| E5 | line 524 | K = 131072 listed as a correctness test | It is negative control N1 (§3.4) |
| E6 | lines 605 / 642 | 1.2 kWh vs 1.5 kWh | Inconsistent; both withdrawn (§2) |
| E7 | line 610; command-log line 16 | 30 minutes, 21:40 | 18.4 minutes (§1) |
| E8 | line 53, 581 | "silent-overflow", "past P" | Final value outside the decoding interval (§3.2) |
| E9 | lines 572–573 | "reconstruction … is forced" | For exact chains, reconstruction does not extend depth (§3.2) |
| E10 | lines 222–223, 244 vs §7 | "depth" counts matrices in S9 and GEMMs in §7 | Terminology only; S9 "depth 8" = 7 GEMMs; results unaffected |
| E11 | line 221 | "INT8 matrices" in S9 | The operands were in [−127, 127]; −128 was never exercised (§3.1) |
| E12 | line 601 with line 437 | The "≈ 10 s" sample cost covers the 4096 entries only (confirmed 5.6–7.2 s) | The "4 full rows and 4 full columns" in line 437 add 44–58 s at 0.331–0.432 µs per multiply-add; this was uncosted |
| E13 | line 23 | "99 exact-integer assertions" | 4 of the 99 are `check(…, True)` labels whose substance is asserted elsewhere (loop asserts in S5/S9; S3 w=64 minimality); `atlas_bounds_check.py` lines 249, 342, 589, 599. Precision note only. |
| E14 | lines 414, 557 | "K < 2^23" for FP64-exact int16 | K ≤ 2^23 suffices, because \|partial sums\| ≤ 2^53 are representable. The original is conservative by one value; harmless, no action needed. |

**Re-checked and confirmed** (negative findings):
- log2 P = 63.58, 117.78, 155.37 and 140.453 (lines 120, 221, 571).
- lcm(1..256): 363 bits, log2 = 362.8278 (line 114).
- The K = 22 witness and the K = 23 collision (lines 91–93).
- The whole safe-K table (lines 141–148).
- The 512³ and 1024³ reference costs (line 601).
- 2^(2·log2P) ≤ (P−1)/2 for N = 2..20 (line 212). The smallest margin is 1.5e−7 in log2 units, far above the double-precision error.
- The GEMMul8 moduli table.
- c = 20, n = 1024: d_max = 8 (line 573).
- The final-only principle at line 224.
- The GEMMul8 carried-residue bound of 127 (line 154).

---

## 4. Change table: original location → issue → correction → evidence

| Original location | Issue | Correction | Evidence |
|---|---|---|---|
| §8 line 610; command-log line 16 | Wall time "21:10 → 21:40, about 30 minutes" | 1,104,856 ms ≈ 18.4 min (21:10–21:28 per hand-back) | Harness measurement relayed by the lead; command-log line 2; manifest line 2; [E T0] |
| §8 line 607; §9 line 640 | 2 h build cap | Withdrawn; measured and reported | Owner text lines 11–17 |
| §8 line 604; §9 line 642 | 4 GPU-hour cap | Withdrawn; line 604 is an estimate only | Owner text lines 11–17 |
| §8 line 605; §9 line 642 | 1.2 kWh vs 1.5 kWh; energy cap | Withdrawn; inconsistency recorded; cards run at 210 W cap | Owner text line 15; [E T0]; `../Q0/evidence/target-inventory-2.txt` |
| §9 line 642 | ≤ 8 cores, ≤ 16 GB RAM, ≤ 26 GB VRAM | Not limits; protections instead; 80 % of 34,208,743,424 B = 27,366,994,739 B | Owner text lines 19–27; [E T5]; `../Q0/evidence/q0_memory_plan.out` |
| §7 line 572 | (127n)^d·127 for full-range INT8 | 128^(d+1) n^d; exact signed interval; attainability and sign alternation | [E T1] |
| §7 line 574 | d_max "about 15" (c=20, n=8) | 14 | [E T1] |
| §7 line 572 (d_max) | 127 overstates d_max | Exact integer d_max tables (§3.1); 127 is one too many in 308 searched (k, n) pairs | [E T1] |
| §0 line 53; §7 line 581 | "silent-overflow", "past P" | Silent failure = final value outside the decoding interval | [E T2] |
| §7 lines 572–573 | "reconstruction … forced" | Mid-chain decoding does not extend exact depth; rescaling or basis growth does | [E T2] |
| §4 line 462 | Invalid a-priori bound B_d (row-sum norms with max\|X\|) | max\|X\|·∏‖M_k‖₁ or ‖X‖_∞·∏‖M_k‖_∞ | [E T5] |
| §4 lines 465–472 | Interval requirement implied globally | Per-point requirements for C1, C2, C3 (§3.3) | [E T3] |
| §1.4 line 154 | Sum printed as 2,113,994,879 | 2,114,060,415 (margin unchanged) | [E T4] |
| §6 line 524 | K = 131072 as a correctness test | Valid vectors V1–V8 vs negative controls N1–N6, plus discriminator D1 | [E T4] |
| §1.8 lines 221–223, S9 | Depth counts matrices; operands never −128 | Terminology note; scope note | [E T1, T5] |
| §8 line 600 | Track A/C < 5 GB at n ≤ 8192 | Track A int64 6.17 GB; Track C computed separately | [E T5]; `../Q0/evidence/q0_memory_plan.out` |
| §8 line 601 / §4 line 437 | Row/column sample cost uncosted | +44–58 s per 4096-size check | [E T5] |
| §0 line 23 | "99 assertions" | 4 are labels backed by other asserts | [E T5] |
| §4 line 414; §6 line 557 | K < 2^23 | K ≤ 2^23 suffices (no action needed) | [E T5] |

---

## 5. Integrity of the original files

**Before** this work, at 2026-12-05 21:38 UTC, sha256 was taken of every file under `A2A/` (486 files, including `sources/`, `inputs/` and `work/`). The list is `evidence/addendum1_preexisting_sha256_before.txt`. The same files were hashed **after** this addendum was written, into `evidence/addendum1_preexisting_sha256_after.txt`; the two lists are identical. Key files:

| File | sha256 (before = after) |
|---|---|
| `A2A-report.md` | `e227fec5e80376e0b82b1a48e540de79d9a53f23b02447a2e3e9e341c4af488f` |
| `REPRODUCE.md` | `43a98141fbde2365f7d9b741f629790013c11b0813e2b9218970059be57c7887` |
| `evidence/EVIDENCE-MANIFEST.tsv` | `076ca20d64fdb6ebd814e4af21f1bf96582603abb00bdc282510cec97db62fb8` |
| `scripts/atlas_bounds_check.py` | `0d5afec3263cce325d1566cf3e7d4b6b3c368b9b70efabd2f7af60489a46b5a5` |

In addition, all 464 entries of the original `evidence/EVIDENCE-MANIFEST.tsv` still hash-match their files.

One observation: `sources/gemmul8/GEMMul8/.git/index` (not in the manifest) has an mtime of 21:29:16. That is after the A2A manifest was written and before this work began. Its content hash is the same before and after this work.

This addendum's own sha256 is in `A2A-ADDENDUM-1.sha256` (`sha256sum -c A2A-ADDENDUM-1.sha256`).

**Reproduction** (from the A2A directory):
```sh
sha256sum A2A-report.md   # e227fec5…488f
python3 -I scripts/addendum1_checks.py A2A-report.md sources/gemmul8/GEMMul8/src/oz2/common/table.hpp > evidence/addendum1_checks.out
tail -1 evidence/addendum1_checks.out   # ALL 98 CHECKS PASSED. ...
(cd .. && sha256sum -c A2A/evidence/addendum1_preexisting_sha256_before.txt)
```

**Limits of this addendum:**
- No hardware was used.
- The wrap or saturation behaviour, library dispatch and K-splitting remain unverified until the hardware phase.
- The 1,104,856 ms figure comes from the harness as relayed by the lead. No file in `evidence/` records it directly; the local timestamps above are consistent with it.
