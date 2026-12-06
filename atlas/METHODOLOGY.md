# Methodology and protocol history

This document describes how Project Atlas was run:
- the sequence of phases and the protocol amendments each phase produced;
- the measurement and verification methods as they were actually executed;
- the deviations and incidents, with their consequences;
- the governance that applied to every hardware step.

Results are summarised only where they explain a methodological decision. The evidence files are the authority.

**Terms.** All paths are relative to the package root. "The research host" is the machine where analysis, builds, CPU tests and verification ran. "The target host" is the machine holding the GPU under test: one RDNA4 card, gfx1201. "The project owner" is the person who authorized each step.

**Hashes.** The 8-hex-digit prefixes below are those of the **frozen private originals**, which later documents and the `freeze.json` records cite. Most documents in `protocol/` are byte-identical copies. Four (`A2A-report.md`, `A2A-ADDENDUM-1.md`, `PROTOCOL-AMENDMENT-1.md`, `PROTOCOL-AMENDMENT-4.md`) are **sanitized derivatives** with their own hashes: device addresses replaced, timestamps converted to UTC, private reference filenames replaced. See `manifests/protocol-verbatim.txt`. The two frozen evaluator versions are in `code/evaluator/`.

---

## 1. Phase history

| Phase | Goal | Outcome | Documents produced (sha256 prefix) |
|---|---|---|---|
| **A2A** | Read the pinned GEMMul8 and ROCm library sources; re-derive every arithmetic claim (modulus counts, centred-interval bounds, accumulator bounds) with exact integer checks; plan. No GPU. | **PARTIAL.** Bounds confirmed or corrected. Published prior work on the same chip family (arXiv 2603.10634, Uchino, Ozaki and Imamura) already covers the headline emulation-speed question, so Track B was narrowed. Corrections were issued as a separately hashed addendum; the report is unmodified. | `A2A-report.md` (`e227fec5`); `A2A-ADDENDUM-1.md` (`4115bcf9`). Evidence: `evidence/a2a/`, `code/a2a/` |
| **Q0** | Inventory the target host read-only; build the pinned implementation if a sufficient toolchain existed. | Inventory complete. **No build:** the target host had no HIP compiler, no ROCm SDK and no host C++ toolchain, and acquiring one was not authorized. A toolchain proposal followed, and the protocol was rewritten. | `REVISED-PROTOCOL.md` (`52c7f751`) |
| **Q0B** | Acquire a pinned toolchain, build, and qualify the deployment without GPU execution. | ROCm 10.2.0 SDK taken from the vendor's signed package repository. Each package was hash-checked against the signature-verified index and unpacked into an isolated directory, without maintainer scripts and without root. Pinned GEMMul8 was built (normal and profiling variants) in a GPU-less sandbox on the research host. Symbol-version audit, runtime closure and the target loader's trace mode (which runs no program code) all passed. Only the runtime closure was deployed to the target host. | `PROTOCOL-AMENDMENT-1.md` (`eeaa8b9e`) |
| **Q1P** | Write the qualification harness, identity gate and evaluator; verify everything on the CPU; freeze the decision code before any physical result. | Harness, launchers and GEMMul8 identity shim were written, built in the sandbox, and tested against stub libraries and a synthetic sysfs. Evaluator v1 was frozen by Amendment 2. An independent code review then led to evaluator v2, frozen by Amendment 3. No GPU program ran. | `PROTOCOL-AMENDMENT-2.md` (`83a73d4c`); `PROTOCOL-AMENDMENT-3.md` (`06389813`); evaluator v1 (`ec919437`), v2 (`621d946a`) |
| **Q1** (q1-v2) | First physical runs: qualify four hipBLAS paths under three backend settings and record dispatch. | Frozen evaluator v2: 12/12 (path, setting) pairs numerically qualified. **But** a library-path defect meant rocBLAS's generic kernels served every call under every setting (§5.7), and the traced runs were held (§5.6). Accepted as PARTIAL. | `PROTOCOL-AMENDMENT-4.md` (`27f5b277`) |
| **Q1C** (q1-v3) | Correct the library path; obtain dispatch evidence. | hipBLASLt served the calls under both hipBLASLt-enabled settings. Every INT8 call used a kernel whose code contains `v_wmma_i32_16x16x16_iu8`. The runtime submission log was not obtained (§5.8), so dispatch rested on library-reported selection plus static code content. Accepted as PARTIAL. A small CPU experiment measured the cost of a compiled exact reference for Track B. | `PROTOCOL-AMENDMENT-5.md` (`8ba54c49`); `TRACKB-FEASIBILITY-PROPOSAL.md` (`83236437`, written in Q1); `TRACKB-FEASIBILITY-REPORT.md` (`6978e74a`) |
| **Q1D** (q1-v4) | Runtime-recorded dispatch evidence; final Q1 disposition. | The runtime recorded every kernel submission. The frozen dispatch-record builder passed all three runs, joining test, library selection, submitted kernel, synchronisation, output and code object. **Q1 QUALIFIED within the stated scope** (§1.1). A Track B accuracy protocol was drafted (proposed, not frozen). | `TRACKB-ACCURACY-PROTOCOL.md` (`87968602`). Evidence: `evidence/q1/` |
| **X1** | Pre-registered pilots: Track C exactness controls (C-P2) and economics (C-P1); Track A pilot (A-P); Track B independent review and device witness. | **C-P2 PASS** (E-C1 TRUE). **C-P1:** 5 of 8 points completed and verified exact, 1 VOID, 2 not run, and none of the 8 instrumented PHASE runs. **A-P:** built and safety-tested, not run. **Track B:** the review upheld the analytic negative finding with corrections (Amendment 6); 26 witness calls frozen with predictions, not run. **Suspended** after a power-telemetry investigation closed INCONCLUSIVE (§5.5). | `X1-SPEC.md` (`f67ca4c7`); `X1-SPEC-RULINGS-1.md` (`1790a049`); `VERIFIER.md` (`47c91802`); `TRACKB-INDEPENDENT-REVIEW.md` (`7aadd1e4`); `PROTOCOL-AMENDMENT-6.md` (`ed176e29`) |

### 1.1 Scope of the Q1 qualification

- **What:** four hipBLAS paths (INT8→INT32 `hipblasGemmEx` and `hipblasGemmStridedBatchedEx`, TN; `hipblasDgemm` and `hipblasSgemm`, NN), each under the backend-selection settings unset, 1 and 0, with one process per setting.
- **Where:** one card, at the unchanged 210 W power cap, under the pinned ROCm 10.2 runtime. The 70 frozen test shapes per process.
- **Unsigned INT8** vectors are UNSUPPORTED-by-documentation and were never issued.
- **INT32 accumulation** was **OBSERVED-WRAP** on every path and setting. That is an observation for those vectors and that runtime, not a guarantee. Tracks A and C therefore keep the mathematically safe no-wrap K limits (Amendment 2 §2).
- **Dispatch evidence:** runtime-recorded submission plus successful stream completion, library selection and static code content (Amendment 5 §3). Hardware-traced execution was not obtained.
- **Not performance data:** every Q1 run had diagnostic logging enabled.

---

## 2. Protocol amendments

Every amendment is a new hashed document. None modifies an earlier one. Each names the hash of what it amends and states which physical results were already known when it was written.

**Amendment 1** (`eeaa8b9e`, Q0B; amends `REVISED-PROTOCOL.md`). Why: the owner's review asked for track independence and valid sequential statistics before any pilot.
- Tracks became independent: Track A no longer waits on Track C, and shared preconditions are not track outcomes.
- Track C gained the certified cancellation-chain positive control (TL), an exact admission rule, and the separation of final-result exactness from exactness of materialised intermediates (FRE, MIE, DRE).
- Q1 gained an interface × operand-type matrix, an explicit outcome taxonomy and a mandatory device-identity procedure. The 210 W cap became an operating condition, not a budget.
- The per-call 95% stopping rule was replaced, because its exact simultaneous coverage over 28 looks is only 0.7975. The replacement uses block statistics and Bonferroni-corrected looks.
- The pilot set and the expansion predicates (E-Q1, E-C1…E-C3, E-A, E-B1…E-B3) were frozen.

**Amendment 2** (`83a73d4c`, Q1P). Why: owner instructions to account for error across restarts and to hash the evaluator before any physical result.
- **Qualification predicate:** a nonempty PASS set, every REQUIRED-CORE vector PASS, zero FAIL, no pending INVALID-TEST, identity OK and a verified hash chain. An all-unsupported path never qualifies.
- **No-wrap INT32 limits:** wrap-consistent observations are claims about behaviour only.
- **Attribution:** a track failure that a standalone reproduction does not reproduce is INCONCLUSIVE, not attributed to track code.
- **Restart accounting:** R_max = 3 and Bonferroni α/28 over all looks of all schedules. The restart rule fires with probability about 0.41 even for independent blocks, and re-using α/7 ranks in every schedule would drop exact coverage to 0.906.
- **Track B:** the τ calibration was redesigned.
- **Evaluator v1** was frozen, with its input schemas and refusal rules.

**Amendment 3** (`06389813`, Q1P; after an independent code review and CPU tests, before any GPU program ran).
- Added two exact-equality floating-point vectors: FX3 (full-significand inputs) and FX4 (near-full-width integer sums). The γ_K contracts alone cannot tell native precision from a path a few bits short.
- Froze **evaluator v2** (`621d946a`). It differs from v1 only in those vectors and its identifier.
- Tightened harness outcome rules. Only test builds accept a synthetic sysfs; deployable builds always read the real one.
- Required exactly one visible-device token, derived exactly from the kernel driver topology. Unverifiable exclusivity is a rejection.
- Gated 39 GEMMul8 entry points behind the identity check, and specified a hash-chained dispatch record.

**Amendment 4** (`27f5b277`, after Q1). It changed no numerical contract, vector, predicate or evaluator.
- Removed the hipBLASLt kernel-library override that had prevented hipBLASLt from loading its per-architecture kernels (§5.7). The fix was verified CPU-only with the real pinned libraries over a stand-in HIP layer that never touches a device.
- Defined four dispatch-evidence classes that must be kept apart (§3.10). Bit-identical outputs are never dispatch evidence.
- Recorded the profiler's pre-`main()` device enumeration as a finding (§5.6) and proposed, without using, a confinement mechanism.
- Set the q1-v3 run form and stop rules.

**Amendment 5** (`8ba54c49`, after Q1C). Why: Q1C could only establish library-reported dispatch.
- Corrected the HIP runtime's log-mask variable to the decimal value 2097280. The runtime parses it with `atoi`, and the hexadecimal value had evaluated to 0 (§5.8).
- Replaced the dispatch-record builder with v4. It refuses, writing nothing, under twelve rules R1–R12: for example a broken hash chain, mis-nested ranges, a selected kernel that differs from the submitted one, or a kernel missing from or ambiguous in the static table.
- The builder was validated 26/26 before execution, including 14 negative controls.

**Amendment 6** (`ed176e29`, X1; amends `TRACKB-ACCURACY-PROTOCOL.md`).
- Incorporated the independent review's corrections C1–C9:
  - accurate mode beyond the library's documented inner-dimension limit is labelled UNDOCUMENTED;
  - memory-saving mode is pinned off and asserted before and after each call;
  - the native-FP64 proposition gains its missing assumptions (gradual underflow, β = 0 does not read C, no internal fast algorithm);
  - the counterexamples are now in-domain, and a stronger FAITH failure is stated.
- Stated the broad-domain negative finding as proven analytically and confirmed by an independent model, but not confirmed on the device.
- Replaced calibration with a 26-call counterexample validation (§3.11).
- Kept a restricted-domain correctly-rounded hypothesis (H-B) separate: assessed, not tested.

**X1 SPEC rulings 1** (`1790a049`) is not an amendment. It resolved ambiguities the independent verifier raised, before any pilot ran:
- fixed the Freivalds vectors for Track C;
- adopted freivalds+rows as the G method at n = 4096;
- defined the W verdict;
- took TL's chain depth from the verifier's certificates: k = 8 for c = 8 and k = 17 for c = 20, not the planning estimates 9 and 18.

---

## 3. Methodology as executed

### 3.1 Pre-registration and freezing

- **Decision code before data.** The expansion predicates are implemented in a standalone evaluator. It was tested on synthetic inputs (v2: 107 checks, 72 of them negative controls) and hashed before any pilot. It refuses to run if its own hash differs from the session's `freeze.json`, or if that file is missing (Amendment 2 §6.1).
- **`freeze.json`** (schema `atlas.freeze.v1`) is written before the first run of a session.
  - X1 (`evidence/c-p2/freeze.json`, `evidence/c-p1/freeze.json`): Amendments 1 and 2, evaluator v2, `X1-SPEC.md` and its rulings, every builder binary (`atlas_c`, `atlas_c_instr`, `atlas_a`) and launcher, every verifier tool, and the verifier's pre-run certificates.
  - Q1 (`evidence/q1/freeze.json`): Amendments 2–5, the evaluator, the dispatch builder, the static-analysis tool and the frozen run manifest.
- **No post-hoc edits.** Predicates and evaluator change only through a new hashed amendment that states why and lists the results already seen (Amendment 1 §5). Superseded deployments, results and documents are preserved byte-identical.
- **Pre-run certificates.** TL chain depth, G's minimum modulus count and the W negative-control value were computed before any GPU run (`evidence/verifier-precomputed/`). The builder and the verifier computed G's c_min independently and agreed at every point (rulings §8).

### 3.2 Builder/verifier separation

- **Two authors, one specification.** The GPU programs (builder) and the exact CPU verifier were written from `X1-SPEC.md` alone, by separate AI agent instances. The verifier's author never opened the builder's sources or build outputs (`protocol/VERIFIER.md`).
- **Narrow interface.** The two meet only at the run directory: `params.json` plus the output files (SPEC §8). The verifier does not read the builder's run record.
- **Shared inputs, independently generated.** A counter-based generator is specified bit-exactly. Both sides reproduce its known-answer vectors (SPEC §1).
- **Exact arithmetic.** The verifier uses 16-bit limbs with a proven float64 exactness bound and has no width limit (`code/verifier/xexact.py`). Its self-test includes synthetic faults and negative controls (`evidence/verifier-precomputed/selftest_results.json`).
- **Ambiguities** the verifier found were resolved by written rulings before any run, not by the builder.
- **Triple computation of timing decisions.** Each C-P1 decision was computed three ways: by the frozen evaluator's own function, by a second implementation, and by the online program. All three were written by the builder, so this is a consistency check, **not** independent verification; only the exactness verifier is independent. Frozen and second implementation agree on all 10 decisions in status, median, interval and stopping look. The online record agrees in status everywhere, and in interval and median for the 9 converged cells; for the non-converged cell it recorded neither (§5.4) (`evidence/c-p1/analysis/CP1-VERIFIED-RESULTS.md` §3, `timing-recompute.json`).

### 3.3 Exactness classes and verification methods

| Class | Construction (SPEC §3) | Role | Checks |
|---|---|---|---|
| **TL** | Chain M_1…M_k, M_k⁻¹…M_1⁻¹ of block-triangular INT8 operators; the exact final value equals the input X. k is certified so that intermediates leave the decoding interval (at c = 20 they reach 191 bits, against an interval of about 154 bits). | C-P2 positive control | FRE (final = X); MIE and DRE on every materialised C1 step |
| **W** | All entries −128. At d = 4 the exact result −2^75 lies outside the c = 8 interval (d_max = 3). | C-P2 certified negative control | Must be flagged (F̂ ≠ F) in every arm; MIE/DRE must pass on the in-interval steps 1–3 |
| **G** | Dense permutation-plus-noise operators with bounded growth; c ≥ the planner's exact minimum. | C-P1 economics | FRE in both arms; MIE/DRE in C1 |

Verification methods (REVISED-PROTOCOL §4.5; rulings §2–§3):
- **exhaustive-exact:** every entry of the device files compared exactly.
  - Used for every TL and W run and every n = 1024 G point: final outputs in both arms, and every C1 intermediate step.
  - At n = 4096, d = 2, c = 8, an exhaustive check of the **final outputs** (16,777,216 entries per arm) was run in addition to the SPEC default.
  - The device wrote C1 intermediates only for the R16 rows at n = 4096, so they cannot be checked exhaustively there.
- **freivalds+rows** (n > 1024):
  - Freivalds with two seeded vectors, evaluated exactly. False acceptance ≤ 2⁻⁶⁴ for errors that do not depend on the vectors. The vectors are public, so the bound covers implementation faults, not adversarial outputs.
  - Plus the 16 seeded rows R16 checked exhaustively. R16 also scopes C1's MIE/DRE at that size.

Each verdict file records its method and the hashes of the tools that produced it (`evidence/c-p2/verify/`, `evidence/c-p1/verify/`).

### 3.4 Timing design

- **Timed unit.** Track C: one whole chain. Track A: one whole product, end-to-end. Unit time is host monotonic time around the unit, followed by device synchronisation; device event time is also recorded (SPEC §5).
- **Two accountings,** both reported for every point:
  - *amortized:* operator residues are pre-converted outside the unit;
  - *cold-operand:* operator conversion is inside the unit.
- **Pairing.** ABBA cycles, with BAAB in alternate blocks. The cycle ratio is mean(B)/mean(A), reported as T(C2)/T(C1). The block statistic is the median of B cycle ratios. B starts at 50 and doubles with each autocorrelation restart: final B was 100–400 in 8 of 10 cells.
- **Warm-up.** At least 5 units per arm and at least 1 s, until consecutive 5-unit medians agree within 2%.
- **Sequential looks.** At {16, 24, 32, 48, 64, 96, 128} blocks, the distribution-free interval of the median uses exact-binomial ranks at Bonferroni α/28: {16:2, 24:5, 32:7, 48:13, 64:20, 96:33, 128:46}. A point stops at the first look whose half-width is ≤ 2% of the median (n < 2048) or ≤ 1% (n ≥ 2048).
  - These are the Amendment 2 §4.2 ranks, asserted in the frozen evaluator v2.
  - `X1-SPEC.md` §5 cites "the Bonferroni ranks of Amendment 1 §4.1". Amendment 2 withdrew those ranks and governs where the two differ. The frozen, independent and online computations all used α/28.
- **Autocorrelation restarts.** At the 16-block look, if the lag-1 autocorrelation |r₁| of the block statistics exceeds 0.2, B doubles and a new schedule starts on new blocks: B = 50, 100, 200, 400 (R_max = 3).
  - Earlier blocks are reported, not pooled.
  - If the fourth schedule also triggers, the point is **NON-CONVERGED-AUTOCORRELATION**.
  - A point not converged at 128 blocks is **NON-CONVERGED-CHECKPOINT**.
  - Exact family-wise coverage for i.i.d. blocks is 0.979, against a nominal 0.95.
- **Wording rule.** Every interval states its unit of replication (blocks), the number of blocks, the method, the family-wise and per-look levels, and that coverage assumes independent, identically distributed blocks. The raw repetition count is never presented as the sample size (Amendment 1 §4.3).
- **Instrumented builds are separate.** E-C2 needs C1's reconstruction-plus-conversion share. It comes only from a separate PHASE binary (`atlas_c_instr`, separately hashed), with events between phases and the median over ≥ 30 units. Instrumented times are never end-to-end results, and timing runs never use diagnostic logging. No PHASE run was executed in X1.
- **Scope.** All X1 timing is one session, one card, seed 1. Second sessions, cold-process timing and a second device are outside X1 (SPEC §7).

### 3.5 Caveat: paired timing is not immune to power and clock variability

Pairing and interleaving **reduce** sensitivity to slow drift that both arms share. They do **not** eliminate sensitivity to power and clock variability.
- **Power-managed clocks.** The card ran at a 210 W power cap (the owner's setting, unchanged throughout) under the firmware's own power management. Clocks were not pinned and did vary.
  - In one n = 4096 run the median shader clock was 2075 MHz in samples reading above 300 W and 2663 MHz in samples at or below the cap. Another run showed no such separation (`evidence/power/POWER-ASSESSMENT.md`, finding 5).
- **Arm-dependent exposure.** At n = 4096 a unit lasts about 23–38 ms and alternates GEMM and decode phases on time scales close to the sensor's refresh interval. The two arms have different phase mixes, so a millisecond-scale power-management response need not affect them equally. Interleaving within a cycle does not cancel an effect that depends on the arm.
- **No independent record.** The power telemetry is unresolved (§3.6, §5.5), so nothing shows what the power manager did during each unit.
- **One unexplained cell.** The amortized (4096, 2, 8) cell triggered the r₁ rule in all four schedules on an extremely low-variance series. It is preserved as NON-CONVERGED-AUTOCORRELATION. The cause of that autocorrelation was not diagnosed.

The measured ratios are therefore statements about this card, at the 210 W cap, under this firmware's power management, in one session. They are not cap-independent properties of the method, and they are not claimed to transfer to other power limits or devices.

### 3.6 Energy protocol (now PROVISIONAL)

**As designed** (REVISED-PROTOCOL §4.3; Amendment 1 §4.1; SPEC §5):
- A separate read-only sampler reads the allocated card's hwmon `power1_average` at about 10 Hz.
- Each (point, arm) gets an idle period of ≥ 60 s before and after, then windows of ≥ 10 s of looped units.
- E_net per unit = (∫P − P_idle·T)/units.
- Looks at 8, 12, 16 and 24 windows, ranks 1..8, 2..11, 3..14 and 6..19 (α/4, no restarts), 5% target.

**What the X1 investigation found** (`evidence/power/`):
- The reading is the firmware's short-window **socket** power (the GPU package), not total board power.
- It refreshes in ≤ about 4 ms at idle, so each 10 Hz sample is a near-instantaneous snapshot, not an interval mean.
- No independent energy counter or board-level measurement was available.

**Consequence.** Every X1 energy figure is **PROVISIONAL** (`evidence/c-p1/ENERGY-PROVISIONAL.txt`, `evidence/c-p2/ENERGY-PROVISIONAL.txt`). Energy is not an input to any frozen decision: E-C1 uses exactness verdicts, E-C2 timing intervals and PHASE shares, E-A timing comparisons, and Track B output bits.

### 3.7 Device protection checks

Before any device access, in this order:
1. **Launcher preflight**, read-only (`code/x1/launcher/atlas-x1-preflight.sh`):
   - deployment manifests hash-check;
   - an allocation record naming the allocated device must exist;
   - sysfs vendor and device IDs must match; the power cap must equal 210 W;
   - the device must be idle (busy ≤ 5%, VRAM ≤ 512 MiB);
   - the kernel driver's process table must be readable and show no other process holding memory on that GPU. Unverifiable exclusivity is a failure.
2. **In-process identity**, before HIP initialises: exactly one visible-device token, equal to the allocated card's unique ID from the kernel driver topology. Then, through HIP: device count 1, PCI bus ID equal in both directions, architecture gfx1201, UUID recorded. Any mismatch exits with status 2 and zero allocations (`code/x1/src/xcore.hpp`, `code/x1/src/atlas_core.hpp`).
3. **During the run:** a 10 Hz read-only monitor stops the block if the power cap changes or any temperature comes within 10 °C of its critical value. Exclusivity and the cap are re-checked before every timing schedule and at the end; a failed post-run check invalidates the session.
4. **Ordering verified, not assumed:** the real binaries, with the real pinned runtime, ran under `strace` in the GPU-less sandbox. Each case had to reject identity with **zero** device-node access attempts, and had to have read the expected card's sysfs path (`code/x1/tests/safety_x1.py`; the Q1 equivalents are in Amendments 4 §3 and 5 §2).

### 3.8 Single exclusive device; GPU-less sandbox on the research host

- All physical work used one GPU, exclusively allocated for the duration of each authorized window.
- The research host has a GPU of its own. Every build, CPU test, safety test and verification there ran inside a bubblewrap sandbox with a private minimal `/dev` (no GPU device nodes), no network, and only the working tree writable (`code/x1/scripts/sandbox.sh`). GPU discovery was impossible there, not merely avoided.
- Verification on the shared research host ran at reduced priority with at most 4 worker threads (`protocol/VERIFIER.md` §11).

### 3.9 Q1 qualification method

- **Vectors** (Amendment 2; Amendment 3 §1):
  - integer: boundary vectors exact in INT32 without assuming wrap; random full-range vectors (padded leading dimensions, large K, a misaligned base); overflow controls N1–N4 and N6 and the discriminator D1, which separates wrap from in-order saturation;
  - floating point: F1–F6 under the γ_K contract, plus the exact-equality vectors FX1–FX4.
- **Workload integrity:** sentinel-filled padding, guard zones and batch gaps are checked unchanged after each call; inputs are checked unchanged; β = 0 with NaN preloaded in C catches a library that reads C.
- **Records:** every call is a record in a hash-chained run file; the frozen evaluator recounts and re-derives the qualification.
- **Outcome taxonomy:** PASS, FAIL, UNSUPPORTED-API, UNSUPPORTED-DOC, INVALID-TEST, OBSERVED-WRAP/SATURATE/OTHER and probe outcomes. Unsupported outcomes never count as failures; controls never count as PASS.

### 3.10 Dispatch-evidence classes (Amendment 4 §2)

| Class | Source | What it can establish |
|---|---|---|
| **P** | The real pinned libraries over a CPU stand-in for HIP | Which kernel the libraries *select*. Not dispatch. |
| **S** | Disassembly of exactly that kernel's code | What the kernel's code contains (e.g. WMMA instructions). Not dispatch. |
| **R** | The HIP runtime's own submission log between per-test markers, bound to the run's hash chain | That the runtime submitted kernel K for test T in a queue that then completed. |
| **H** | Profiler kernel trace with device timestamps | Execution per dispatch. **Not obtained** (§5.6). |

### 3.11 Track B method (X1)

- **Analysis first.** The accuracy protocol proves, from the pinned source, that both GEMMul8 modes reconstruct the product of the truncated, scaled operands exactly and round it once, and derives an explicit witness input W1(D) that violates the FAITH, CW2 and CWG contracts inside the supported domain.
- **Independent review.** A separate reviewer wrote a bit-exact CPU model of the pinned source *before* opening the author's scripts, and re-derived every claim (`protocol/TRACKB-INDEPENDENT-REVIEW.md`; outputs in `evidence/trackB/review-outputs/`).
- **Device witness, frozen not run.** The 26 calls (24 witness calls plus 2 positive controls) have their input hashes, predicted output bits, stored shifts, contract verdicts and decision rule (MATCH / SHIFT-OFF-BY-ONE-CONSISTENT / DISCREPANCY) frozen in `evidence/trackB/witness/WITNESS-FREEZE.json`. No calibration and no larger grid are run (Amendment 6 §2–§3).

---

## 4. Decision status after X1

| Predicate | Status | How computed |
|---|---|---|
| E-C1 | **TRUE.** TL c = 8 and c = 20 pass FRE in both arms and MIE/DRE in C1; W is flagged. | Frozen evaluator v2 source, executed verbatim through the E-C1-only shim (`evidence/c-p2/eval/E-C1-frozen.json`) |
| E-C2 | **Not reachable.** The frozen evaluator refuses with missing input until all four (n, d) points have both c roles and PHASE shares. | — |
| E-C3 | Not applicable (C-P3 not authorized in X1) | — |
| E-A | Not reached (A-P not run) | — |

---

## 5. Deviations and incidents

**5.1 Identity refused the first C-P2 run.**
- *What:* the first X1 build passed an empty sysfs root to the identity check. The check found no sysfs device and refused the first C-P2 run at identity, before any device access. The protection worked as designed.
- *Consequence:* that session was abandoned. Build x1-v2 (`atlas_c` 1.0.1, sha256 prefix `72f8dbc0`) reads `/sys` explicitly. A safety-test assertion was added: each case must read the expected card's sysfs path (`code/x1/tests/safety_x1.py`). The new session's `freeze.json` records that it supersedes the refused one.

**5.2 The frozen evaluator requires C-P3 input that X1 did not authorize.**
- *What:* evaluator v2's `evaluate_c` unconditionally requires a C-P3 block. Placeholder data would be fabricated input.
- *Consequence:* E-C1/E-C2 are computed by a shim (`code/x1/scripts/eval_c_shim.py`). It verifies the evaluator hash against `freeze.json`, takes the source of `evaluate_c` from the frozen file byte-for-byte up to the E-C3 section, appends the function's own epilogue, and executes it in the frozen module's namespace. No decision logic is re-implemented.
- An E-C1-only variant (`code/x1/scripts/eval_ec1_only.py`) stops before the E-C2 section. Because C-P1 is incomplete, it produced the recorded E-C1 decision. The evaluator file itself is unmodified.

**5.3 Block G-n4096-d2-c20 terminated (VOID).**
- *What:* under the owner's instruction to investigate the power telemetry, the running block was stopped with SIGTERM, exit 143 (`evidence/c-p1/driver.log`).
- *Consequence:* the block is preserved unchanged and hashed. It has no timing record and is **not** a C-P1 point. Its exactness outputs pass, which is recorded for completeness only. A full rerun is required if C-P1 resumes.

**5.4 Online record shows `ratio_median = 0` for one cell.**
- *What:* for (4096, 2, 8) amortized, which is NON-CONVERGED-AUTOCORRELATION, the online record stores a median of 0. This is a cosmetic defect in the program's output for that status, not a decision error.
- *Consequence:* the frozen recomputation supplies the median, 0.6361, with CI [0.6359, 0.6363]. The frozen and second computations agree. The online record agrees in status only, because it recorded no interval or median for this status (`ERRATA.md` E4).

**5.5 Power-telemetry investigation and suspension.**
- *What:* C-P1 sampling showed isolated single-sample readings above 300 W under the 210 W cap. They reached a maximum of 384 W in the completed n = 4096 run and 454 W in the void run, and one 316 W sample occurred at n = 1024. Means over 30–60 s stayed within about 2% of the cap (`evidence/power/POWER-ASSESSMENT.md`).
- A read-only investigation found the readings to be short-window socket-power snapshots; a long averaging window is contradicted by the data (`evidence/power/window-bound.json`). Whether the excursions are real electrical draw or a telemetry artefact could not be decided, because a single on-board sensor cannot check itself. The investigation was closed **INCONCLUSIVE**.
- A tiered diagnostic method using an independent electrical reference was proposed and not run (`evidence/power/DIAGNOSTIC-METHOD-PROPOSAL.md`).
- *Consequence:* all GPU experiments were stopped and the device was released. Energy figures are PROVISIONAL. The outstanding C-P1 points, PHASE runs, A-P and Track B witness calls remain suspended pending owner authorization.

**5.6 Q1 traced runs held.**
- *What:* safety verification under `strace` showed that the profiler's tool library opens every GPU render node in its constructor, before `main()`. That would touch the non-allocated card before identity was verified, and the visible-device variable does not limit it.
- *Consequence:* the traced runs were held; the protection was not bypassed. Dispatch evidence later came from the runtime's own submission log (Amendments 4–5). Hardware-traced execution remains unobtained.

**5.7 Q1 library-path defect.**
- *What:* the deployment set hipBLASLt's kernel-library variable to the flat library root. hipBLASLt uses that value verbatim, while the pinned runtime keeps every gfx1201 file in a per-architecture subfolder. hipBLASLt therefore loaded no kernels, and rocBLAS completed every call on its generic fallback kernels, including under the settings meant to select hipBLASLt.
- *Consequence:* the Q1 numerical qualification stands, but it is not a hipBLASLt qualification. The frozen launcher was not patched in place; a corrected deployment (q1-v3, Amendment 4) repeated the runs.

**5.8 Q1C runtime log suppressed.**
- *What:* the runtime parses its log-mask variable with `atoi`, so the hexadecimal value given became 0 and no kernel-submission lines were written. The frozen dispatch builder refused all three runs, as designed.
- *Consequence:* Q1C dispatch rested on library-reported selection plus static code content, labelled as such. Amendment 5 corrected the value, and Q1D obtained runtime-recorded dispatch.

---

## 6. Governance

- **Authorization.** Every phase, and every step that touched the target host's GPU, required an explicit written authorization by the project owner. Each protocol document names the authorization it rests on. Work stopped for owner review at the end of each phase and whenever a stop rule fired.
- **No resource caps.** There were no elapsed-time, CPU-hour, GPU-hour or energy limits; these quantities were measured and reported. A track or grid point stops only for one of these reasons (REVISED-PROTOCOL §3):
  - **correctness:** a mismatch on an exact track;
  - **convergence:** the interval target is met, or a pre-registered non-convergence status applies;
  - **completeness:** every grid point is converged and verified, or excluded with a recorded reason;
  - **scientific rejection.**

  Grid points that cannot change a conclusion are not run (the redundant-experiment rule). Failures never trigger silent re-runs.
- **Protections** (REVISED-PROTOCOL §3.5; Amendment 1 §6):
  - one GPU, exclusively allocated by the owner and identified by its bus address;
  - the power cap left unchanged and recorded as an operating condition;
  - read-only thermal and cap monitoring, with automatic stop;
  - device-memory, host-memory and filesystem reserves;
  - termination of demonstrably stalled Atlas processes only;
  - no modification of drivers, firmware, power or fan limits, device permissions or persistent system configuration.
- **Allocation and restoration.** For each authorized window, the GPU was allocated exclusively to this project, the allocation was verified by the checks in §3.7, and the GPU was released afterwards and its configuration verified unchanged. Workloads bound to the other GPU were never touched.
- **Preservation.** Frozen documents, superseded deployments, void blocks and all raw results were kept byte-identical in the private record. Public copies that needed sanitization are marked as derivatives. Corrections were always new, hashed files.
