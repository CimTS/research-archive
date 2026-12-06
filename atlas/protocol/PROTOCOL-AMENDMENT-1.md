# Project Atlas — Protocol Amendment 1 (amends `Q0/REVISED-PROTOCOL.md`)

| Field | Value |
|---|---|
| Date | 2026-12-05 |
| Status | Plan only. **No GPU execution is authorized by this document** (§6). |
| Amends | `Q0/REVISED-PROTOCOL.md`, sha256 `52c7f751e75d9ff6e994912d2d1456a1fbce464144fe821208be0fd8989b8c6f`, cited as "P L*n*". It is not modified. |
| Authority | `Q0B/OWNER-Q0B-AUTHORIZATION.md` (verbatim owner text), cited as "owner L*n*". Section 6 (owner L63–83) and section 4 (owner L45–53) are implemented here. |
| Builds on | `A2A/A2A-ADDENDUM-1.md` ("Add. L*n*"), `A2A/A2A-report.md` ("A2A L*n*"), `Q0/evidence/target-inventory*.txt`, and the pinned GEMMul8 sources under `A2A/sources/gemmul8/GEMMul8` at `d8d390125964c7f1c60d5f1e0e5d9656e5614852` ("G *file:line*"). |
| Precedence | Where this amendment and REVISED-PROTOCOL differ, this amendment governs. Every other part of REVISED-PROTOCOL is unchanged. |
| Evidence | Four new scripts in `Q0B/scripts/`. All use the standard library only and run on the CPU with `python3 -I`. Three are deterministic and abort on any false claim, and two runs of each gave byte-identical output. The fourth measures timing and is not byte-reproducible. See the table below. |

| Key | Script → output (in `Q0B/evidence/`) | Content | Checks |
|---|---|---|---|
| [K…] | `protocol_amend1_cancellation.py` → `protocol_amend1_cancellation.out` | Track C cancellation chain, admission rule, C1/C2 equivalences, rescaling contracts, base extension, GPU-size scaling | 31 pass |
| [S…] | `protocol_amend1_stats.py` → `protocol_amend1_stats.out` | Repeated looks (exact), AR(1) coverage, whole stopping rule, ABBA | 19 pass |
| [C…] | `protocol_amend1_citations.py` → `protocol_amend1_citations.out` | Document hashes, every line citation, coupling search, interface × type evidence, device-identity evidence | 22 pass |
| [RC] | `protocol_amend1_refcost.py` → `protocol_amend1_refcost.out` | CPU time per exact multiply-add and certificate times. **Timing:** it varies by machine and must be recalibrated on the target host (P L183). | self-check |

All paths are relative to the Atlas directory. "The target host" is the GPU machine; "the research host" is where this work ran. Model-serving services are not named.

---

## 1. Track independence (replaces P §2 "Priority / dependency" and P L60; amends P L39, L71, L208–209, L288)

Owner L65: "Preserve separate advancement criteria for Tracks A, B and C."

### 1.1 Search for cross-track coupling in REVISED-PROTOCOL.md

[C2] matches every line of REVISED-PROTOCOL that hits a set of coupling patterns ("only if", "depend", "Track A/B/C", "qualified", "§8.1/§8.2", "B1/B2/B3", "Q1", "Session order", "excluded until", "withdrawn", …). It requires every hit to be classified; one unclassified hit aborts the run. Of the 57 hits, 51 are independence statements, track-internal rules, headings or shared protections. Six are couplings:

| P line | Coupling | Removed by |
|---|---|---|
| L39 (G1) | One precondition requires *both* the GEMMul8 build and Atlas's own programs before any GPU work. A failed Track A or C program build would therefore block Track B. | §1.4: build qualification per track. |
| L60 | "Q1, then C, then A, then B" can be read as a sequence in which each track waits for the previous one. | §1.6: scheduling only, in any order. |
| L71 | A mismatch in **any** exact track excludes "the library path or variant … until the cause is understood". A Track C fault, possibly in its own elementwise kernels, would therefore disqualify a path that Track A uses. | §1.3: attribution rule. |
| L208 | A Q1 check (GEMMul8 K-blocking) is judged by the **Track B2** contract of P §8.2, whose τ is frozen in a B pilot (P L333). Q1, which gates A and C, depended on Track B. | Moved to Track B (B2). It is not a Q1 gate. |
| L209 | "Dispatch identification … this is B1 (§8.1), run here because Q1 needs it." B1's status could be read as part of the Q1 gate. | §1.2: dispatch is a shared *record*. B1 completeness gates nothing in A or C. |
| L288 | Track A's exact baseline A0 uses "the best **qualified** native FP64 path (§8.1)". FP64 paths are qualified by B2's accuracy contract (P L327). | §1.5: A0 is chosen from Q1's dispatch record and qualified by Track A's own exact checks on integer data. |

The original A2A couplings, "only if Q2-C passes" (A2A L557) and "only if C passes" (A2A L474), were already removed (P L22, L56, L306). A Track C internal inconsistency at P L73/L263 is handled in §2.2; it is not cross-track.

**Result:** after §1.2–1.6, **no remaining rule in REVISED-PROTOCOL makes any track's start, advancement or rejection depend on another track's outcome.** The only shared gates are:
- the device and operating-condition preconditions G2–G4 (P L40–42);
- the protections (P §3.5);
- Q1 library qualification, **per library path**.

### 1.2 Shared preconditions are not track outcomes

- **Q1 qualifies a library path, not a track.** A path is the tuple (interface, operand types, backend setting `ROCBLAS_USE_HIPBLASLT`, library build hash).
  - A path's qualification (P L211, with §3.2 below) is consumed by whichever configurations call that path, in any track.
  - An unqualified path removes only the configurations that call it.
- **The dispatch record** (backend label, solution name, instruction class) is a shared measurement. It is made in Q1 runs and in B1 runs.
  - Track B's B1 completion criterion (P L364) is B's own.
  - An "undeterminable" dispatch entry blocks nothing in A or C.

### 1.3 Mismatch attribution (replaces P L71)

A mismatch against the exact reference in Track A or C does the following:
- It invalidates that configuration (P L69–72 otherwise unchanged).
- It excludes that **variant within that track** until diagnosed.
- It triggers a **Q1 re-qualification** of each library call in the failing step. The failing GEMM's exact operands (or the counter-based generator indices that reproduce them, P L183) are re-run as a standalone Q1 vector on the same path.
  - **Only if the standalone library call reproduces the error** is the path disqualified. That is a Q1 fact, recorded in Q1, and it applies to every configuration that uses the path.
  - If the call does not reproduce the error, the fault is attributed to the track's own code. The path stays qualified for the other tracks.

P L277 (withdrawing Track C timing claims) applies to Track C only.

### 1.4 Per-track build qualification (amends G1, P L39)

| Consumer | Needs, before its own hardware work |
|---|---|
| Q1 | The Atlas Q1 test program, built and statically qualified. |
| Track A | The Atlas Track A programs, plus Q1 qualification of the paths they call. |
| Track B | The pinned GEMMul8 normal and instrumented builds. **It does not need the Q1 INT32 gate:** GEMMul8's correctness is B2's own subject, and Q1 results are reported context for B2. |
| Track C | The Atlas Track C programs, plus Q1 qualification of the strided-batched i8 → i32 path. |

### 1.5 Separate criteria per track

| Track | Entry (first hardware pilot) | Advancement (pilot → grid) | Rejection | Completion |
|---|---|---|---|---|
| **A** | §1.4 holds. A0 path: the FP64 call that Q1's dispatch record identifies for each size, **qualified by Track A's own exhaustive-exact checks** of A0 on integer data at n ≤ 2048 (P L299). Integer data with K ≤ 2^23 is exact in correct FP64 (Add. L248, E14), so B2's FP accuracy contract is irrelevant. | The frozen predicates E-A (§5). | P L305 (H_A rejected if no completed point is supported). Exactness per §1.3. | P §3.3, for Track A's grid only. |
| **B** | §1.4 holds (GEMMul8 builds). τ is frozen from B's own pilot (P L333). | E-B1, E-B2, E-B3 (§5). | B is descriptive: P L364–366. A contract violation is a finding (P L74). | P L364–366. |
| **C** | §1.4 holds, and the §2.1 certificates pass on the CPU for every pilot configuration. | E-C1, E-C2, E-C3 (§5). | P L275 (H_C), P L277 (exactness, Track C only), §2.2. | P §3.3, for Track C's grid only. |

The moved Q1 check (P L208) becomes a **B2 pilot item**: FP64 inputs with K ∈ {131072, 131073, 262144} at small m and n, exhaustive-exact.

### 1.6 Session order (replaces P L60)

Q1 → C → A → B is a **default scheduling order only**. Any track may run as soon as its own entry criterion (§1.5) holds. No track waits for another track to start, finish, pass or fail.

---

## 2. Track C (amends P §6.1–6.4; replaces P L230–235, L73 as it applies to Track C, L253 and L263)

### 2.1 Certified cancellation-chain positive control "TL" (instantiates class U, P L245)

Owner L69: "Include a mathematically certified cancellation chain whose intermediate values exceed the reconstruction interval. Do not inadvertently exclude this positive control through an overly conservative norm bound."

#### Construction

The parameters are n (even, m = n/2), the basis size c, the excess S (bits), the hold h and a seed. The basis is the first c GEMMul8 INT8 moduli, read from G `src/oz2/common/table.hpp:17–36`: 256, 255, 253, 251, 247, 241, 239, 233, 229, 227, 223, 217, 211, 199, 197, 193, 191, 181, 179, 173 [K0.1]. P = their product. Decoding is centred mixed radix with 256 first, on the interval [−P/2, P/2−1] [K0.4] (Add. L90).

The block operators are, with dense E, F ∈ [−127, 127]^(m×m) from the counter-based splitmix64 generator of P L183:
- T(E) = [[I, E], [0, I]];
- L(F) = [[I, 0], [F, I]].

Both are unimodular, and their inverses T(E)⁻¹ = T(−E) and L(F)⁻¹ = L(−F) are exact and also INT8.

The chain is X · M₁ · M₂ · … · M_k · M_k⁻¹ · … · M₁⁻¹, with d = 2k GEMMs, where:
- M_j = T(E_j) for odd j and M_j = L(F_j) for even j;
- X ∈ [−128, 127]^(n×n), with X₀₀ = −128 and its last row all −128, so the full signed INT8 range is exercised.

The product of all operators is I, so the **exact final value is X**. The intermediates Y_j = X·M₁⋯M_j grow by about log2(73.6·√m) bits per GEMM [K7], and they are symmetric: Y_{k+i} = Y_{k−i} [K2.2].

k is chosen as k = j₀ + h, where j₀ is the first j with max|Y_j| ≥ 2^S · P/2. The *window* is Y_{k−h}, …, Y_{k+h}. Here S = 16 and h = 1.

The first intermediates cannot exceed P/2: |Y₁| ≤ 128·127·n, which is below P/2 for every c ≥ 3 at the sizes used. So "every intermediate exceeds" is certified over the window, and the ramp steps are listed separately.

#### Certified properties [K1–K4], exact integers, 16 configurations (n ∈ {8, 16, 32, 64} × c ∈ {8, 12, 16, 20})

1. Every entry of X and of every operator is a signed INT8 value in [−128, 127]. −128 occurs in X and ±127 in the operators [K1.1–K1.2]. Inputs are signed int8, which the interfaces accept (§3.1).
2. **Structural certificate.**
   - Each M_j · M_j⁻¹ = I, checked exactly by full products [K1.3].
   - Equivalently, and with O(n²) work, each inverse equals its partner with the off-diagonal block negated [K1.4].
   - Hence the final value equals X with |X| ≤ 128 ≤ P/2 − 1 [K2.3].
3. **Window excess.** Every window intermediate has max|Y_j| ≥ 2^16 · P/2. Over the 16 configurations, the smallest window excess is **2^16.30** (n = 8, c = 20) and the largest is **2^24.23** [K2.1]. At the peak, **100% of entries** lie outside [−P/2, P/2−1] for every configuration [K2.4].
4. **INT32 safety.** Residue GEMMs have |operands| ≤ 128 and K = n, so |sum| ≤ 2^14·n < 2^31 for n ≤ 131071 (Add. V1, L191) [K4.5, K7.2].

| n | c | log2(P/2) | j₀ | k | d | Minimum window excess (log2 over P/2) | Peak log2 max\|Y\| |
|---|---|---|---|---|---|---|---|
| 8 | 8 | 62.575 | 11 | 12 | 24 | 23.14 | 92.85 |
| 8 | 20 | 154.371 | 23 | 24 | 48 | 16.30 | 177.75 |
| 16 | 8 | 62.575 | 10 | 11 | 22 | 22.17 | 92.43 |
| 16 | 20 | 154.371 | 22 | 23 | 46 | 21.67 | 183.32 |
| 32 | 8 | 62.575 | 9 | 10 | 20 | 18.89 | 90.32 |
| 32 | 20 | 154.371 | 20 | 21 | 42 | 18.60 | 181.48 |
| 64 | 8 | 62.575 | 9 | 10 | 20 | 24.23 | 95.96 |
| 64 | 12 | 93.803 | 12 | 13 | 26 | 18.89 | 121.62 |
| 64 | 16 | 124.376 | 16 | 17 | 34 | 22.84 | 155.46 |
| 64 | 20 | 154.371 | 19 | 20 | 40 | 18.74 | 182.12 |

All 16 rows are in [K2].

5. **Residue pipeline**, modelled exactly with INT8 residues, INT32 accumulation and centred re-reduction after every GEMM, over 14 of the configurations [K4]:
   - **C2** decodes X exactly.
   - **C1** also returns X exactly, although 7–9 of its d materialised steps contain wrong integers: 296 to 24,280 wrong entries per chain.
   - A C1 entry is wrong **exactly when** the exact intermediate lies outside the interval [K4.4]. This agrees with Add. L134 and L145.

#### Scaling to GPU sizes [K7, RC]

Measured growth per GEMM is 7.06, 7.64, 8.27 and 8.69 bits at m = 4, 8, 16 and 32, against the model log2(73.6·√m) = 7.20 to 8.70. The fit is 5.99 + 0.550·log2 m.

The **planning** predictions in the table below are estimates. The pre-run certificate fixes k.

| n | c = 8: k, d | c = 20: k, d | INT32-safe | Structural certificate | 4-row window certificate (CPU, 1 thread) | Full exact final (CPU), 1 thread / 8 threads |
|---|---|---|---|---|---|---|
| 1024 | 9, 18 | 18, 36 | yes | ≤ 4.7e6 comparisons | 1.7–3.6 s | 0.2–0.5 h / ≤ 0.1 h |
| 2048 | 9, 18 | 17, 34 | yes | ≤ 1.8e7 | 6.8–13.6 s | 1.9–3.9 h / 0.2–0.5 h |
| 4096 | 9, 18 | 16, 32 | yes | ≤ 6.7e7 | 27–51 s | 15.5–29.2 h / 1.9–3.6 h |
| 8192 | 8, 16 | 16, 32 | yes | ≤ 2.7e8 | 97–205 s | 111–233 h / 14–29 h |

The times use 0.025–0.048 µs per big-integer × INT8 multiply-add on the research host [RC]. Every multiply-add is priced at the peak bit width, which is conservative.

**Required pre-run certificate at GPU sizes** (CPU only, before the configuration is admitted):
- (a) the INT8 range of all generated operands;
- (b) the O(k·n²) structural certificate. Together with (a), this certifies that the final value is X;
- (c) the window certificate: ≥ 4 seeded rows of X are carried exactly through the forward half. If, for every window step, the maximum entry in those rows is ≥ 2^S·P/2, the window is certified, because a row subset is a lower bound on the full maximum (P L181, row locality).

The full exact final computation is **not** required: the structural certificate replaces it. Verifying the GPU output is then cheap and exhaustive-exact: it is compared bit-for-bit with X.

### 2.2 Admission rule (replaces P L230–235; replaces "planner-rejected configurations" as negative controls at P L73 and L263 for Track C; P L253 now reads "the minimum c admitted by §2.2 of Amendment 1")

**The a-priori tests exclude the positive control [K3].** For all 16 certified configurations:

| Test | Source | Excess over P/2 (log2), range over the 16 configurations | Verdict |
|---|---|---|---|
| Reject if 2·B_d ≥ P, with B_d = max\|X\|·∏‖M_k‖_∞ | A2A L462 | +143.4 to +303.2 | **excluded** |
| B = min(max\|X\|·∏‖M_k‖₁, ‖X‖_∞·∏‖M_k‖_∞) must fit | P L230, L233 | +145.8 to +302.9 | **excluded** |
| C1: every step's bound fits | P L234 | 15–31 of d steps fail | **excluded** |
| Worst case 128^(d+1)·n^d (d > d_max) | P L231, L236–239; Add. L96–106 | +184.4 to +372.6 | **excluded** |
| **Amended rule** (structural route): final bound = max\|X\|·‖I‖₁ = 128 | §2.2 | inside the interval | **admitted** [K3.4] |

Under P L73 and L263, such a planner-rejected configuration would also have been treated as a **negative control that must differ**. It is in fact exactly decodable, which is a second error that the amendment removes.

**Amended admission rule.** Each Track C configuration is labelled before any run. "Required points" means:
- C2: the final value;
- C1: the final value (materialised intermediates per §2.3);
- C3: every base-extension point and the final value (Add. L169–170, P L224).

| Label | Condition | Use |
|---|---|---|
| **ADMITTED-F** (fast path) | The P L230 bound B fits at every required point. | Exactness test. Sufficient, not necessary. |
| **ADMITTED-S** (structural certificate) | An exact algebraic identity, checked on the CPU, proves the operator product (or the product up to each required point) equals a known integer matrix Q, and max\|X\|·‖Q‖₁ (or ‖X‖_∞·‖Q‖_∞) fits. Example: TL, where Q = I. | Exactness test. Positive control. |
| **ADMITTED-E** (exact certificate) | The exact value at every required point is computed on the CPU from the counter-based generator and lies in the interval. | Exactness test. Cost d·n³ big-integer multiply-adds [RC]. Used when F fails and no structure exists, e.g. a deep class-G chain. |
| **CERTIFIED-NEGATIVE** | An exact computation shows at least one entry at a required point **outside** the interval. One exact row suffices: d·n² cost. For class W at d_max+1, the closed form for all −128 operands (Add. L71–72) suffices. | **Negative control only.** The verifier must flag it (P L73). |
| **UNCERTIFIED** | None of the above. | **Not run** as an exactness test or as a negative control. It may run only as "exploratory" (P L85), never counted in a gate. |

**Which configurations need which certificate:**
- **W:** the fast path is tight because the bound is attained (Add. L76). d ≤ d_max is ADMITTED-F, and d_max+1 is CERTIFIED-NEGATIVE.
- **G:** ADMITTED-F where its norm product fits. Otherwise ADMITTED-E, at d·n³ multiply-adds: for d = 8 at n = 8192 that is 4.4e12, about 57 h on one thread or about 7 h on the 8 threads P L98 allows, at the [RC] rate of about 0.046 µs. Otherwise UNCERTIFIED.
- **U/TL:** ADMITTED-S.

### 2.3 Final-result equivalence vs equivalence of materialised intermediates (amends P L222–224, L257–263)

Owner L70.

| Check | Definition | Applicable when | Reference |
|---|---|---|---|
| **FRE**: final-result equivalence | The decoded final integers equal the exact final value, entrywise. | Required points admitted (§2.2). | Exact chain (or X for TL). Exhaustive-exact, or the P §4.5 classes. |
| **MIE**: materialised-intermediate equivalence | An intermediate reconstructed from residues equals the **exact** intermediate. | **Only** where that intermediate lies in the decoding interval (Add. L172). | Exact intermediate, by rows. |
| **DRE**: decoded-representative equality | A materialised intermediate equals the interval representative of the exact intermediate mod P (the unique value in [−P/2, P/2−1] congruent to it). | Always, for a decoded intermediate. | Exact intermediate reduced mod P [K0.4, K4.4]. |
| **RWE**: residue-wise equality | The device residues at step j equal the exact intermediate's residues mod each m_i (centred). | Always, for persistent residues. | Exact intermediate reduced mod m_i [K4.2]. |

| Arm | Checks | A pass means |
|---|---|---|
| **C1**: decode and re-convert after every step | FRE at the final value. At every step: MIE where in the interval, DRE where outside. | The final value is exact, and every materialised intermediate is exactly what decoding *should* produce. Intermediates outside the interval are reported as **not true values** (non-exact by construction), never as failures, and are never delivered as results (Add. L178). |
| **C2**: persistent residues, final decode only | FRE. RWE at sampled steps (instrumented builds only, which copy residues). | The final value is exact and the residue state tracks the exact chain mod every modulus. **No claim about intermediate integers is made**, because none are materialised. |
| **C3**: persistent residues with rescale and base extension | Contract equivalence: FRE against the **exact rounding-map chain** of the declared contract (§2.4). RWE against that chain's exact intermediates. At each base-extension point, MIE of the extended value, which must be in the interval by admission. | The output equals the declared contract exactly. A different rounding contract is a contract difference (§2.4), not a pass. |

**At n > 1024,** the P L261 sampling applies unchanged: 16 seeded full rows, plus tile-boundary rows for C3. RWE, MIE and DRE are evaluated on those rows only, so these checks are **sampled**. FRE for C1 and C2 keeps the Freivalds class. For TL, FRE is exhaustive-exact at any n, because the expected output is X.

### 2.4 Rescaling under equivalent numerical contracts (amends P L224, L276)

Owner L71. Every rescaling variant declares one **contract ID**. Its reference implements exactly that contract.

| Contract ID | Map v ↦ v′ | Rounding rule | Precondition | Evidence |
|---|---|---|---|---|
| **R-odd(q)** | (v − [v]_q)/q, with [v]_q centred in [−(q−1)/2, (q−1)/2], for an odd basis modulus q | Round to nearest. **No ties are possible.** | None for congruence (RnsDrop, Add. L167). | [K5.1, K5.5]: equal for \|V\| up to 2^200 ≫ P |
| **R-256-up** | (v − [v]₂₅₆)/256, with [v] ∈ [−128, 127] | Round half **up** | None for congruence | [K5.2] |
| **R-256-down** | (v − [v]₂₅₆)/256, with [v] ∈ [−127, 128] (GEMMul8 `center_reduced` convention, Add. L226) | Round half **down** | None for congruence | [K5.2] |
| **R-floor(q)** | (v − (v mod q))/q, remainder in [0, q) | Floor | None for congruence | [K5.4] |
| **R-Q** | Division by a product Q of dropped moduli, with [V]_Q by CRT over the dropped channels | Set by the [V]_Q convention, which is declared | None for congruence (Add. L167) | Add. T3 |
| **D-ext(D)** | Division or rounding by D that is not a product of basis moduli (e.g. 2^k with k > 8) | Declared | **V in the decoding interval** (base extension needed, Add. L168) | Add. T3 |

- R-256-up and R-256-down are **not equivalent.** They differ on every tie, v ≡ 128 (mod 256): v = 128 gives 1 vs 0, and v = −128 gives 0 vs −1 [K5.3]. Uniformly random values are ties with frequency about 1/256 [K5]. Floor and round also differ: v = 200, q = 255 gives 0 vs 1 [K5.4].
- **Comparison rule.**
  - Speed comparisons are made only between variants with the **same contract ID**, each verified against that contract's exact reference.
  - Variants with different contracts are compared on speed only if their outputs are **identical on the full verification set**. If they are not, the result is reported as a **contract difference**, with the count and fraction of differing entries, and no speed ratio is presented as like-for-like.

**Base-extension variants and their preconditions:**

| Variant | Exact precondition | Evidence |
|---|---|---|
| **Centred mixed radix (Garner), 256 first** | V ∈ [−P_s/2, P_s/2−1] for the source basis at that point. For rescale-then-restore by odd q: V ∈ [−P/2 − (q−1)/2, P/2 − 1 − (q−1)/2] (Add. L170). | [K6.1]: exact on exactly P values over [−P, P], for 3 bases, exhaustively |
| **Shenoy–Kumaresan** (redundant modulus m_r) | Sufficient: V ∈ [0, P) (a centred value needs a known +P/2 offset), with an **exact redundant residue carried through every operation** (one extra channel, m_r ≥ number of moduli). Exact characterisation: (S(V) − V)/P ∈ [0, m_r − 1]. | [K6.2]: verified exhaustively over [−2P, 3P) for 2 bases |
| **Approximate-CRT / fixed-point α estimators** | Implementation-specific margin. | Not admitted until the precondition is proven for the implementation and verified exhaustively on a small basis. Not in the initial grid. |

---

## 3. Q1 (extends P §5, L187–211)

### 3.1 Interface × operand-type support (owner L75)

All evidence below is read from source and header text only [C3]:
- Library sources: `A2A/sources/rocm-libraries-therock-10.2`, tag therock-10.2, `8faffed0…` (`PIN.txt` line 1).
- SDK headers: `Q0B/sdk/opt/rocm/core-10.2/include`.

Nothing in the SDK or build trees was executed.

Abbreviations:
- **DS** = documented-supported; **DU** = documented-unsupported, including omission from a documented exhaustive list or a source path returning a not-supported status; **UD** = undocumented.
- `hb` = `projects/hipblas/library/src/amd_detail/hipblas.cpp`; `rk` = `projects/rocblas/library/src/blas_ex/rocblas_gemm_ex_kernels.cpp`; `hipblas.h`, `rocblas-functions.h` and `rocblas-types.h` are SDK headers.

| Interface | i8×i8 → i32, COMPUTE_32I | u8 inputs | i32 inputs | FP8 OCP E4M3/E5M2 | FP8 FNUZ | FP64 | FP32 |
|---|---|---|---|---|---|---|---|
| `hipblasGemmEx` | **DS**: hipblas.h:23836; hb:33365–33366 | **DU**: absent from the "Supported types are as follows" table (hipblas.h:23825–23838); hb:33381–33383 returns `HIPBLAS_STATUS_NOT_SUPPORTED` | **DU** (same) | **DU** (same; no 8F row) | **DU** (same) | **DS**: hipblas.h:23835; hb:33360–33361 | **DS**: hipblas.h:23834; hb:33355–33356 |
| `hipblasGemmStridedBatchedEx` | **DS** via backend: its header defers to the backend (hipblas.h:24396). The same type filter applies (hb:33678), then rocBLAS (hb:33684), whose doc lists i8 → i32 (rocblas-functions.h:22222). | **DU** (hb:33383) | **DU** | **DU** | **DU** | **DS** (filter hb:33360; rocBLAS list) | **DS** |
| `rocblas_gemm_ex` / `_strided_batched_ex` (the backend both hipBLAS calls reach, hb:33422, 33684) | **DS**: rocblas-functions.h:21824, 22222; rk:577–581 (backend), rk:681 (source-kernel fallback). No packing flag (rocblas-types.h:280); hipBLAS passes `flags_none` (hb:33413). | **DU**: the enum exists (rocblas-types.h:173) but it is not in the supported list (rocblas-functions.h:21812–21827), and there is no dispatch branch, so rk:603 and rk:710 return `rocblas_status_not_implemented` [C3.3]. hipBLAS maps it to `HIPBLAS_STATUS_NOT_SUPPORTED` (hb:300–301). | **DU** (not in the list; rk:710) | **DU**: rocBLAS has no FP8 datatype [C3.4] | **DU** | **DS**: rocblas-functions.h:21813; rk:530 | **DS**: rocblas-functions.h:21814; rk:536 |
| `hipblasLtMatmul` (**not called by the protocol**; it is rocBLAS's default backend for gfx1201, "All data types", rocblas-design-notes.rst:39–40; handle.hpp:311) | **UD** in headers. gfx1201 kernel logic is present: I8II files in Equality 1, GridBased 5 and Origami 1 [C3.5]. | **UD**. No U8 kernel files. | **UD** | **UD** in headers. F8/B8 kernel files are present (Equality 10/12, GridBased 40/39, Origami 1/1). That the tags mean OCP formats is an **inference, not verified**. | **UD**. No FNUZ-style tags. | **UD**. D_B kernels only in the Equality listing (4 files); none in GridBased. | **UD** |
| `hipblasDgemm` / `hipblasSgemm` | n/a | n/a | n/a | n/a | n/a | **DS**: hb:31931 → `rocblas_dgemm` | **DS**: hb:31895 → `rocblas_sgemm` |

**Consequences:**
- Add. V6 and N5 (255·255 **unsigned** into int32, Add. L198–199) cannot be issued through any interface the protocol uses. They are recorded as **UNSUPPORTED-DOC** (§3.2) with the citations above. They are not run as correctness vectors and not counted.
- Every other V/N/D vector is signed int8 and in scope.
- FP8 is not used by the protocol (GEMMul8's FP8 moduli table is marked "NOT USED", G `table.hpp:60`).

**Backend chain on gfx1201:**
- The documented chain is hipBLASLt first, then Tensile, then rocBLAS source kernels (rocblas-design-notes.rst:39–40, 57–58, 65–67; tensile_host.cpp:1351, 1371; rk:608).
- `ROCBLAS_USE_HIPBLASLT` unset, `=0` and `=1` select different chains (rocblas-design-notes.rst:65–67).
- So a `SUCCESS` status does **not** identify the backend that ran. The dispatch record (P §8.1, logging plus static disassembly) is required for every qualified path.

**Probe before vectors (hardware phase).** Before any correctness vector on a path, one minimal call (m = n = k = 16, the vector's types and layout, each backend setting) is issued, and its status is recorded:
- `HIPBLAS_STATUS_NOT_SUPPORTED` (hb:33383; hb:300–301);
- `rocblas_status_not_implemented` (rk:603, 710; tensile_host.cpp:1434);
- for hipBLASLt, if it is ever called directly: `hipblasLtMatmulAlgoGetHeuristic` returning `HIPBLAS_STATUS_NOT_SUPPORTED` (hipblaslt.h:1263–1264), or `SUCCESS` with zero returned algorithms. Which of the two occurs is **undocumented**.

Any of these makes the path **UNSUPPORTED-API** for those types, and no vector is run on it.

### 3.2 Outcome taxonomy (owner L76; replaces the implicit pass/fail of P L200–211)

| Outcome | Meaning | Recorded as | Counted in the P L211 gate? |
|---|---|---|---|
| **PASS** | Supported path. The valid vector's output equals the exact expectation. | Values and hash | Yes: in the denominator and as a pass |
| **FAIL** | Supported path. A valid vector's output differs. | Failing indices, values, residues (P L72) | Yes: one FAIL disqualifies the path |
| **UNSUPPORTED-API** | The probe or the call returned a not-supported or not-implemented status, or no algorithm. | Status code, interface, types, backend setting, library hash | **No.** Reported in a separate count. |
| **UNSUPPORTED-DOC** | The interface's documentation or source shows the combination is unsupported (§3.1). The vector is **not issued**. | Citation | **No** |
| **INVALID-TEST** | The vector itself is wrong. Examples: its exact expectation fails the self-check, the inputs violate the interface contract (e.g. ld or alignment), the harness errs, or the device was not idle (P L98). | Cause; the corrected vector is re-run with the original record kept | **No.** A gate decision waits for the corrected run. |
| **OBSERVED-WRAP / OBSERVED-SATURATE / OBSERVED-OTHER** | Negative controls N1–N6 and discriminator D1 (P L201–202). | Observed value and classification | **No.** These are observations, not passes or failures (P L201). |

**Gate (restates P L211):**
- A path is qualified iff **every supported valid vector PASSES** and no supported valid vector is INVALID-TEST pending.
- A track may use a path only for the operand types that were *supported and passed*.
- Pass rates are always reported as PASS/(PASS+FAIL). UNSUPPORTED and INVALID-TEST counts appear separately and never in a failure rate.

### 3.3 Observed library behaviour vs instruction-level guarantees (owner L77)

| Claim type | Example | Evidence required | Scope of the claim |
|---|---|---|---|
| **L: observed library accumulation behaviour** | "On path p, N1 returned −2^31 (wrap-consistent) and D1 returned 16,777,216." | The V/N/D vectors (Add. L189–202) issued through that call. | **Only** that interface, library build hash, backend setting and the solution or kernel name recorded for that call. Not transferable to other sizes, layouts, backends, library versions or solutions (Add. L210: "a result characterises the *library path* that ran"). |
| **I: instruction-level guarantee** | "v_wmma_i32_16x16x16_iu8 wraps (or clamps) its int32 accumulator." | The vendor ISA documentation text, **or** a direct instruction-level test kernel. | The instruction. **Out of scope** until custom kernels are authorized: P L226, "No custom matrix-instruction kernel". The protocol makes no I-claim. |

**Interpreting the observations:**
- D1 = 16,777,216 is consistent with wrap **or** with wider-than-int32 accumulation. D1 alone does not separate the two.
- D1 = 16,777,215 is consistent with in-order saturation.
- Any other value, or a K-split, is inconclusive (Add. L202–210).
- N1–N6 against the three predictions (Add. L192–201), and the N1 residue check (P L203), separate the output conversion (wrap or saturate).

**Wording rule:** reports say "call X (build, backend, solution) returned …". They never say "the hardware wraps or saturates". No local header documents int32 overflow behaviour [C3.6]. Extended K beyond the no-wrap limits (P L205) is allowed on a path only if, for every backend setting it runs under, D1 = 16,777,216 **and** N1–N6 match the wrap prediction on that path.

### 3.4 Device identity (extends P L44–47; owner L47)

**Facts:**
- The two target cards are at PCI **<other-gpu-pci>** (card0, subsystem 0x0626) and **<gpu-pci>** (card1, subsystem 0xe499) (`Q0/evidence/target-inventory.txt` L78–79, L87, L89; `target-inventory-3.txt` L16–17) [C4.4].
- "Second" in PCI order is **<gpu-pci>**. **This is an expectation, not the allocation.** The owner's allocation record names the PCI address, and that record governs (owner L47, L49).

**The GEMMul8 harness:**
- It selects **HIP device index 0** (G `test/time/time_gemm.cu:132`, `test/accuracy/accuracy_gemm.cu:63`; `cudaSetDevice` → `hipSetDevice`, G `src/oz2/common/self_hipify.hpp:469`). It records only a device name and an index (G `test/common/gpu_info.hpp:243`).
- Its power shim (G `test/common/self_hipify.hpp:36–63`) works as follows:
  - it enumerates amd_smi processors of the **first socket only** (`sockets[0]`, L46) and indexes them by an integer unrelated to HIP enumeration (L52);
  - it returns `average_socket_power` or `current_socket_power` × 1000 (L60–62). These fields are in **whole watts** (amdsmi.h:1368–1370), `current_socket_power` is documented only for a newer accelerator series, and unsupported members are `UINT32_MAX` (amdsmi.h:1362).
- At the pinned commit the shim **has no caller** outside its header [C4.1].

**Required procedure, every process and every session:**
1. **Visibility.** The process environment sets `ROCR_VISIBLE_DEVICES` to the identifier that maps to the allocated PCI address. The mapping is taken before launch from read-only sysfs/KFD topology, or from the device UUID. Whether UUID values are accepted is **undocumented in the local headers**, so verify it on hardware.
2. **In-process check before any allocation:**
   - `hipGetDeviceCount` = 1;
   - `hipDeviceGetPCIBusId(…, 0)` equals the allocated address;
   - `hipDeviceGetByPCIBusId(allocated)` returns 0 (hip_runtime_api.h:2406, 2414);
   - `hipDeviceGetUuid` is recorded (hip_runtime_api.h:2372).

   A mismatch stops the process (P L47). GEMMul8 harness binaries run only under a wrapper or launcher that performs and logs this check in the same process environment.
3. **Power source.**
   - The sysfs hwmon directory is reached through `/sys/bus/pci/devices/<allocated PCI>/`, never by card or hwmon index.
   - If amd_smi is used, the handle comes from `amdsmi_get_processor_handle_from_bdf(<allocated PCI>)` (amdsmi.h:3529), and `amdsmi_get_gpu_device_bdf` and `amdsmi_get_gpu_device_uuid` (amdsmi.h:3546, 3568) must equal the PCI address and the HIP UUID.
   - Whether `ROCR_VISIBLE_DEVICES` changes amd_smi enumeration is undocumented locally. Assume it does not.
4. **Recorded cross-check, one row per session:**
   - HIP PCI = sysfs PCI path = amd_smi BDF (if used);
   - HIP UUID = amd_smi UUID (if used);
   - an **activity-correlation check**: a short known load raises `gpu_busy_percent` and power on the allocated card's sysfs, and not on the other card.
5. **The harness's built-in power readings are not used** for any Atlas energy result unless steps 3–4 verify their handle mapping for that binary and their 1 W resolution is recorded. Energy comes from the P §4.3 sysfs sampler only.

### 3.5 Power cap (owner L51)

The 210 W `power1_cap` is an **operating condition recorded per run and per block** (P L42, L97, L155), never a budget. There is no energy budget. Every result is labelled "at the 210 W cap". A changed cap stops the block (P L97).

---

## 4. Statistics (replaces P L162–166 and P §3.2 L77; amends P L153, L159, L171)

Owner L79.

### 4.1 Repeated confidence-interval checks (sequential stopping)

**The problem, computed exactly [S1].** For i.i.d. continuous units, the number of units below the true median is a simple random walk, so the probability that *any* of a set of order-statistic CIs misses is computed exactly by dynamic programming. That probability bounds the miss rate of the CI reported at any data-dependent stopping look.

| Schedule | Per-look level | Simultaneous coverage (exact) |
|---|---|---|
| P L162/L166 as written: 95% at R = 30, 40, …, 300 (28 looks) | 0.95 | **0.7975** |
| Same 28 looks, Bonferroni α/28 | ≥ 0.9982 | 0.9900 |
| Same 28 looks, O'Brien–Fleming-type (Lan–DeMets) spending, exact-calibrated ranks | varies | 0.9533 |
| Amended block schedule, naive 95% (7 looks) | 0.95 | **0.8913** |
| **Amended block schedule, Bonferroni α/7 = 0.00714** | 0.9930–0.9963 | **0.9756** |
| Amended block schedule, OBF-type (comparison only) | varies | 0.9517 |
| P L153 energy, 3 windows, CI = [min, max] | — | **at most 0.75**; 6 windows are needed for 0.95 [S1.7] |
| **Amended energy schedule**, 8, 12, 16, 24 windows, Bonferroni α/4 | 0.9922–0.9958 | **0.9821** |

**Amended rule.** It is pre-registered and fixed before any pilot (§5).
- **Unit of replication: a block** (§4.2), not a call.
- **Looks** at b ∈ {16, 24, 32, 48, 64, 96, 128} blocks.
- **CI:** at look b, the distribution-free CI of the median of the block statistics, with ranks from the exact binomial at level 1 − 0.05/7. The ranks are 3..14, 6..19, 9..24, 15..34, 21..44, 35..62 and 49..80 [S1].
- **Stop** at the first look where the half-width ≤ the P L162 target (1% of the median for n ≥ 2048, 2% for smaller n).
- **Checkpoint:** a point not converged at b = 128 is reported as non-converged with that interval, and the P L167–169 diagnostics apply. This replaces the R = 300 checkpoint.
- **Energy:** looks at 8, 12, 16 and 24 windows of ≥ 10 s (P L113), with ranks 1..8, 2..11, 3..14 and 6..19 and a 5% target.
- Bonferroni is chosen because its validity needs only each look's marginal coverage. The exact-calibrated OBF ranks are reported for comparison, not used.

### 4.2 Correlated timing samples

**The problem [S2].** The model is AR(1) noise at lag-1 correlation φ, with R = 1200, 1000 runs per φ and fixed seeds. Coverage of nominal 95% intervals:

| φ | Naive median CI | Naive mean ± 1.96 s/√R | Block-median CI (24 × 50) | Batch means t₂₃ (24 × 50) | Mean r₁ raw | Mean r₁ of blocks | n_eff/R |
|---|---|---|---|---|---|---|---|
| 0.0 | 0.952 | 0.949 | 0.970 | 0.943 | −0.001 | −0.039 | 1.000 |
| 0.3 | 0.894 | 0.846 | 0.982 | 0.947 | 0.299 | −0.035 | 0.538 |
| 0.6 | **0.758** | **0.676** | 0.976 | 0.944 | 0.597 | −0.025 | 0.250 |
| 0.9 | **0.410** | **0.337** | 0.970 | 0.933 | 0.896 | 0.058 | 0.053 |

The Monte Carlo standard error is about 0.007. **The whole stopping procedure** [S3] was simulated with true median 1.0, CV 2% and 400 runs:

| φ | P L162 rule: coverage at stop | Mean R at stop | Amended rule: coverage at stop | Mean blocks at stop |
|---|---|---|---|---|
| 0.0 | 0.958 | 36.4 | 0.995 | 16.0 |
| 0.6 | **0.703** | 35.2 | 0.998 | 16.0 |
| 0.9 | **0.357** | 33.5 | 0.990 | 24.0 |

The amended rule is conservative: about 0.99 against a nominal 0.95.

**Amended rule:**
- **Block.**
  - A block is B consecutive timed units of one configuration pair, in ABBA cycles (BAAB in alternate blocks), after the P L160 warm-up. B = 50 by default.
  - For a single configuration, the block statistic is the median of the block's times. For a paired comparison, it is the median over the block's cycles of the per-cycle ratio mean(B)/mean(A).
  - Blocks of different configurations are interleaved in a seeded random order (P L159).
- **Independence check.** At the 16-block look, the lag-1 autocorrelation r₁ of the block statistics is computed.
  - If |r₁| > 0.2, B doubles for that point and the look schedule restarts on new blocks.
  - Earlier blocks are reported but not pooled. This is pre-registered, so it is not a post-hoc change.
- **Reporting.** Every point reports:
  - the raw lag-1 autocorrelation and the AR(1) effective sample size n_eff ≈ R(1 − r₁)/(1 + r₁), as a diagnostic;
  - r₁ of the block statistics;
  - **the number of blocks**, which is the effective n for the CI. The raw repetition count is never presented as the sample size.
- **Ordering.** ABBA cancels linear drift exactly, where AB leaves a bias of one drift step per call. ABBA leaves a quadratic-drift bias, which ABBABAAB cancels [S4]. Drift is still tested by P L167.
- **Sessions** remain the top-level unit (P L171). Within-session CIs do not cover session-to-session variation. With two sessions, only a consistency comparison is made, and no pooled interval is claimed.

### 4.3 Wording rule (owner L79)

Every reported interval states:
- the **unit of replication** (block of B calls, energy window, or session);
- the **number of independent units**;
- the **method** (distribution-free median CI, ranks, Bonferroni over the pre-registered looks);
- the **family-wise nominal level and the per-look level**;
- that **coverage is approximate**, because it assumes independent, identically distributed blocks, and that assumption was only checked through r₁.

No interval is called "95%" without "family-wise over k pre-registered looks", and no p-value or interval is quoted from a raw-call count.

---

## 5. Pilots and frozen expansion criteria (amends P L85 and the grids of P §6.3, §7.2, §8)

Owner L81.

**Freezing procedure:**
- Before the first pilot run, the session log records:
  - (i) this amendment's sha256 (from `PROTOCOL-AMENDMENT-1.sha256`);
  - (ii) the predicates below;
  - (iii) the sha256 of the script that evaluates them mechanically on the pilot outputs. That script is written and hashed before any pilot.
- The predicates **may not be edited after any pilot result has been seen**, except by a new hashed amendment that states why and lists the results already seen.
- Pilot points are part of the grid: they are reused, not repeated.

**Notation:** U(x) and Lo(x) are the upper and lower ends of the §4.1 family-wise CI of the median paired ratio x. "Both accountings" means cold-operand and amortized.

| Pilot | Configurations | What it discriminates |
|---|---|---|
| **Q1-P** | Probe (§3.1), then V1–V5, V7–V8, N1–N4, N6 and D1 at m = n = 32 (P L196), on `hipblasGemmEx`, `hipblasGemmStridedBatchedEx` i8 → i32 TN and `hipblasDgemm`, each with `ROCBLAS_USE_HIPBLASLT` unset, 1 and 0. V6/N5 are UNSUPPORTED-DOC. | Which paths are qualified; wrap/saturate observations per path |
| **C-P1**: economics | Class G, n ∈ {1024, 4096}, d ∈ {2, 8}, c = minimum admitted and c = 20. C1 vs C2, both accountings, normal builds, plus one instrumented build per point. | Whether deferral has anything to amortize, across the regime change (P L111) |
| **C-P2**: exactness controls | TL at n = 1024, c ∈ {8, 20} (§2.1: d = 18 and 36), C1 and C2. CERTIFIED-NEGATIVE W at d_max + 1, n = 1024, c = 8. | FRE/MIE/DRE/RWE machinery, and that the verifier flags negatives |
| **C-P3**: C3 | n = 1024, d = 8, c = 20, contract R-odd(q = 173) | C3 cost vs C1 under one declared contract |
| **A-P** | w ∈ {16, 32}, n ∈ {1024, 8192}, A0, A1 and A2, full-range uniform seed 1 | Whether A1 or A2 has any advantage at the smallest and a large size |
| **B-P** | B1: dispatch at {1000, 1024, 4096, 4100}, three backend settings. B2: τ pilot at n ≤ 512 (P L333), N ∈ {12, 14, 16, 20}, both modes, plus the K-blocking check moved from P L208. B3: phase split at n ∈ {1024, 8192}, N ∈ {14, 20}. | Dispatch boundaries; the frozen τ; the GEMM-phase share at small and large n |

**Expansion predicates (frozen):**

| ID | Predicate on pilot outputs | Consequence |
|---|---|---|
| **E-Q1** | Path p is qualified ⇔ every supported valid vector on p is PASS (§3.2). Extended K on p ⇔ D1 = 16,777,216 **and** N1–N4 and N6 equal their wrap predictions, under every backend setting used. | Tracks use only qualified (path, types). K limits follow. |
| **E-C1** | C-P2: FRE passes for C1 and C2 on both TL points **and** DRE/MIE pass on C1 **and** the W negative control is flagged. | True → Track C timing may expand (E-C2, E-C3). False → Track C timing does not expand; the exactness failure is diagnosed (§1.3). |
| **E-C2** | Let u = max over both accountings of U(T(C2)/T(C1)) at each C-P1 point. (a) u < 1 at ≥ 1 point. (b) u ≥ 1 at all 4 points **and**, at all 4, C1's instrumented reconstruction-plus-conversion share < the CI half-width. (c) Otherwise. | (a) The full P §6.3 grid for C2 vs C1. (b) Run only the confirmation points n ∈ {2048, 8192}, d = 8. If none is supported there, H_C is rejected (P L275) and no further grid is run (P L101). (c) The grid restricted to d ∈ {4, 8}, n ≥ 1024. |
| **E-C3** | U(T(C3)/T(C1)) < 1 at C-P3 (both accountings) | True → C3 at every n of the grid, d = 8. False → C3 at n ∈ {4096, 8192}, d = 8 only. |
| **E-A** | For each (w, A_i): (a) U(T(A_i)/T(A0)) < 1 at some pilot n. (b) Lo(T(A_i)/T(A0)) > 1 at both pilot n. (c) Otherwise. | (a) The full P §7.2 grid for that (w, A_i). (b) A confirmation at n = 16384 only; if not supported there, H_A is rejected for that (w, A_i) (P L305). (c) n ∈ {2048, 4096, 16384}. |
| **E-B1** | Adjacent pilot sizes with different (backend label, solution name) under a setting | True → add the P §8.1 sizes between them. Identical across the range → interior sizes "not run: redundant" (P L101). |
| **E-B2** | τ per (mode, N) from the B-P pilot | Frozen as in P L333. The P §8.2 grid runs as written. |
| **E-B3** | The GEMM-phase share at n = 1024 and at 8192 lies on opposite sides of 0.5 | True → add n ∈ {2048, 4096} to locate the crossover. False → add n = 16384 if both are below 0.5, or n = 512 if both are above. |

---

## 6. Restatement

- **There are no arbitrary time, energy or CPU-hour limits** (owner L83; Add. L32; P L66). Time, CPU, GPU-hours and energy are measured and reported. The CPU certificate times in §2.1 are planning figures, not limits.
- **The protections remain** as in P §3.5 (Add. L46–53): memory (device and host), the 20% filesystem reserve, unsafe hardware conditions, interference with operational services, demonstrably stalled processes, invalid numerical results and redundant experiments.
- **210 W** is recorded as an operating condition, never changed and never a budget (§3.5).
- **No GPU execution** of any kind until physical qualification is separately authorized **and** the device is exclusively allocated by the owner, identified by PCI address (owner L49, L91, L93; P L33–35, G2–G3). This amendment was prepared without any GPU, device query, remote access, network, installation or build.

---

## 7. Change table

| REVISED-PROTOCOL location | Change | Reason (owner §6 item) | Evidence |
|---|---|---|---|
| §1 G1, L39 | Build qualification per track (§1.4) | Separate advancement (L65) | [C2] |
| §1, L44–47 | PCI-pinned identity, recorded cross-check, harness power readings excluded unless verified (§3.4) | Owner §4 (L47) | [C4]; G `self_hipify.hpp:36–63`; inventory L78–89 |
| §2 table, L55–58; L60 | Entry, advancement, rejection and completion per track; session order is scheduling only (§1.5–1.6) | L65 | [C2] |
| §3.1, L71 | Mismatch attribution through a standalone Q1 reproduction (§1.3) | L65 | [C2] |
| §3.1, L73 (Track C part); §6.4, L263 | Negative controls must be CERTIFIED-NEGATIVE, not merely planner-rejected (§2.2) | L69 | [K3] |
| §3.2, L77; §4.4, L162–166 | Block units, pre-registered looks, Bonferroni ranks, checkpoint at 128 blocks (§4.1–4.2) | L79 | [S1–S3] |
| §4.3, L153 | Energy windows: looks at 8, 12, 16, 24 with Bonferroni ranks (§4.1) | L79 | [S1.7–S1.8] |
| §4.4, L159 | ABBA/BAAB alternating per block (§4.2) | L79 | [S4] |
| §4.4, L171 | Sessions are the top unit; no pooled cross-session interval (§4.2) | L79 | — |
| §5, L190–202 | Interface × type matrix; probe first; V6/N5 UNSUPPORTED-DOC (§3.1) | L75, L76 | [C3] |
| §5, L200–211 | Outcome taxonomy; gate counts only supported valid vectors (§3.2) | L76 | — |
| §5, L203–205 | Library-observation vs instruction claims; wrap-extension predicate (§3.3) | L77 | [C3.6]; Add. L210 |
| §5, L208 | Moved to Track B2 (§1.5) | L65 | [C2] |
| §5, L209 | Dispatch is a shared record and gates nothing in A or C (§1.2) | L65 | [C2] |
| §6.1, L222–224 | FRE, MIE, DRE and RWE checks per arm (§2.3) | L70 | [K4] |
| §6.1, L224; §6.6, L276 | Contract IDs; like-for-like comparisons only; base-extension preconditions (§2.4) | L71 | [K5, K6] |
| §6.2, L230–235 | Admission F/S/E; CERTIFIED-NEGATIVE; UNCERTIFIED (§2.2) | L69 | [K3]; A2A L462 |
| §6.3, L245 | Class U instantiated as the certified TL chain (§2.1) | L69 | [K1–K2, K7]; [RC] |
| §6.3, L253 | "Minimum c admitted by Amendment 1 §2.2" | L69 | [K3] |
| §6.3, §7.2, §8 grids; §3.3, L85 | Pilots and frozen expansion predicates (§5) | L81 | — |
| §7.1, L288 | A0 is qualified by Track A's own exact checks plus the Q1 dispatch record, not by B2 (§1.5) | L65 | [C2] |
| §1 G4, L42; §4.3, L155 | 210 W is recorded per run and block as an operating condition (§3.5) | Owner §4 (L51) | — |
| §0 row 3, L24; §3, L66 | No limits; restated (§6) | L83 | — |

---

## 8. Integrity, reproduction and limits

**Protected documents, sha256 before and after this work:**

| File | Before | After |
|---|---|---|
| `Q0/REVISED-PROTOCOL.md` | `52c7f751e75d9ff6e994912d2d1456a1fbce464144fe821208be0fd8989b8c6f` | identical, re-asserted by [C0] after writing |
| `A2A/A2A-ADDENDUM-1.md` | `4115bcf974bb869f257646d8a0be3cd03ca7a555e65a817d9c260d4300de33ee` | identical |
| `A2A/A2A-report.md` | `e227fec5e80376e0b82b1a48e540de79d9a53f23b02447a2e3e9e341c4af488f` | identical |
| `Q0B/OWNER-Q0B-AUTHORIZATION.md` | `891979f299cc7a3a4baec0e6e21648ca35bbf3ca9c6d8c345d8c919b28aeefdb` | identical |

[C0] re-asserts all four. Only new files were created: this file, its `.sha256`, the four `Q0B/scripts/protocol_amend1_*.py` and the four `Q0B/evidence/protocol_amend1_*.out`.

**Reproduction** (from the Atlas directory):

```sh
python3 -I Q0B/scripts/protocol_amend1_cancellation.py A2A/sources/gemmul8/GEMMul8/src/oz2/common/table.hpp > Q0B/evidence/protocol_amend1_cancellation.out
python3 -I Q0B/scripts/protocol_amend1_stats.py Q0/REVISED-PROTOCOL.md > Q0B/evidence/protocol_amend1_stats.out
python3 -I Q0B/scripts/protocol_amend1_citations.py > Q0B/evidence/protocol_amend1_citations.out
python3 -I Q0B/scripts/protocol_amend1_refcost.py Q0B/evidence/protocol_amend1_cancellation.out > Q0B/evidence/protocol_amend1_refcost.out   # timing
(cd Q0B && sha256sum -c PROTOCOL-AMENDMENT-1.sha256)
```

The three deterministic scripts take about 22 s, 6 s and under 1 s.

**Limits: what is not verified**

- **No hardware was used.** Every Q1 statement in §3.1 is documentation or source evidence. Actual status returns, dispatch and accumulation behaviour remain hardware-phase observations.
- **hipBLASLt** C++ sources and docs are not in the local tree; only kernel listings and SDK headers are [C3]. So:
  - every hipBLASLt type cell is UD;
  - whether its heuristic returns `NOT_SUPPORTED` or zero algorithms is undocumented;
  - that F8/B8 tags mean OCP E4M3/E5M2 is an inference.
- **rocBLAS sources:** the local checkout is partial, and one fetched file (`tensile-arch-skiplist.cmake`) holds a failed download, not content.
- **Device visibility:** whether `ROCR_VISIBLE_DEVICES` accepts a UUID, and whether it affects amd_smi enumeration, is undocumented in the local headers. §3.4 therefore relies on in-process PCI checks.
- **GPU-size certificates:** the TL certification was executed only at n ≤ 64. At GPU sizes, k is a planning estimate from the fitted growth, and the pre-run certificate (§2.1 a–c) must be run on the CPU before admission. The [RC] times are from the research host and must be recalibrated on the target host.
- **Statistical models:** the S2/S3 results come from a Gaussian AR(1) model. Real timing noise may have heavier tails, regime shifts or longer memory; the r₁ check and the session replication are the safeguards. The exact coverage figures in S1 assume i.i.d. continuous units.
- **Checks that are labels:** some `check(…)` lines in the three deterministic scripts take their condition from asserts in the lines just above them, which the docstring of `check` notes. A false claim still aborts the run.
