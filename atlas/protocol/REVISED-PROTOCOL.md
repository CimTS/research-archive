# Project Atlas — revised experimental protocol (replaces A2A §6 and the resource request in A2A §8–9)

**Date:** 2026-12-05.
**Status:** plan only. **No GPU execution is authorized by this document.** Preconditions are in §1.
**Authority:** owner acceptance and Q0 authorization, `Q0/OWNER-Q0-AUTHORIZATION.md`, cited below as "owner L*n*".

**Builds on:**
- `A2A/A2A-report.md`, cited as "A2A L*n*". It is unchanged, with sha256 `e227fec5…488f`.
- `A2A/A2A-ADDENDUM-1.md`, cited as "Add. §*x*". It holds the corrected bounds.
- `Q0/Q0-REPORT.md`, cited as "Q0 §*x*".
- The target-host inventory, `Q0/evidence/target-inventory*.txt`.
- The planning arithmetic in `Q0/scripts/q0_memory_plan.py` → `Q0/evidence/q0_memory_plan.out`, cited as "[M]". It is standard-library only and deterministic: 13 checks pass, and its copied GEMMul8 workspace port reproduces all 40 rows of `A2A/evidence/atlas_resource_estimate.out`.

All paths are relative to the Atlas directory. The target machine is called "the target host"; the machine where A2A ran is "the research host".

---

## 0. What changed from A2A §6, §8 and §9

| A2A | Revised |
|---|---|
| Q2-A runs "only if Q2-C passes" (A2A L557). Floating-point Track C "only if C passes" (A2A L474). | **Track A is independent** (owner L49). It has its own gates and rejection criteria. Its schedule never waits on a Track C outcome. |
| Track B: a speedup gate "≥ 1.5× at 4096 cold" (A2A L554) | **Track B is narrowed** to three contributions beyond arXiv 2603.10634's RX 9070 XT results (owner L51, L53; A2A L35–38): **B1** verified dispatch, **B2** independently qualified accuracy, **B3** representation-conversion economics. No benchmark table is repeated for its own sake. |
| Caps: 2 h build, 4 GPU-hours, 1.5 kWh, 8 cores, 16 GB RAM (A2A L640–642) | **No time, CPU-hour, GPU-hour or energy limits** (owner L11–17). Stopping follows the correctness, convergence, completeness and rejection rules in §3. The seven protections in §3.5 remain. |
| "10 warm-up + 30 timed calls" (A2A L529) | Repetitions continue until a stated confidence-interval width is reached, with a minimum count and an outlier policy (§4.4). |
| Correctness "against a CPU reference", sampled at large sizes (A2A L524, L544) | Each output is labelled **exhaustive-exact**, **exhaustive-probabilistic** or **sampled**, with what each can and cannot detect (§4.5). |
| INT32 boundary "K = 131071/131072" as correctness (A2A L524) | Valid vectors V1–V8 are separated from negative controls N1–N6 and the discriminator D1 (Add. §3.4). |
| Interval requirement stated globally; the 127 bound (A2A L462, L572) | 128 for full-range INT8. Only the **final** value matters for pure ring chains. **Per-point** requirements apply at rescale, base-extension and nonlinear points (Add. §3.1–3.3). A **valid** a-priori bound replaces the invalid one (Add. §3.5 E3). |
| Energy and power not measured | sysfs power sampling, energy integration with idle-baseline subtraction, and the 210 W cap recorded (§4.3). |

---

## 1. Preconditions before ANY GPU execution

All four must hold. Until they do, the only permitted work is planning and static checks; no GPU program is started.

| # | Precondition | Status |
|---|---|---|
| G1 | **Q0 build qualified:** the pinned GEMMul8 (`d8d39012…`) and Atlas's own programs are built for gfx1201 and pass the static checks (Q0 §4, steps A1–A6). | **Pending (see Q0 report).** The toolchain acquisition needs separate authorization. The target host has no ROCm SDK, no HIP compiler, no `make`, `gcc` or `g++`, no C++ standard-library headers and no `ensurepip` (`target-inventory.txt` "compilers"/"build-tools"; `target-inventory-3.txt`). HIP and BLAS libraries exist only inside an operational service's bundle and inside prior-project research directories (`target-inventory-2.txt`). **Neither is authorized for Atlas use** (Q0 §1). |
| G2 | **An exclusively allocated, idle device.** | **Needs an owner decision.** Neither card is independently allocated. A system-level model-serving service runs with `ROCR_VISIBLE_DEVICES=0`, and a user-level one with `ROCR_VISIBLE_DEVICES=0,1` and Vulkan enabled (`target-inventory-2.txt`, `-3.txt`). `ROCR_VISIBLE_DEVICES` governs only the ROCm runtime; it does **not** fence the Vulkan path, so any fencing must cover both. **The researcher does not stop or reconfigure services.** |
| G3 | **Separate owner authorization of the physical experiment** (owner L83). | Not granted. |
| G4 | **Operating condition confirmed:** both cards run with `power1_cap` = 210 W (default 300 W, maximum 330 W) (`target-inventory-2.txt`, "hwmon power cap range"). | Owner confirmation requested (Q0 §5 item 4). The cap is an owner setting that the researcher **never changes**. It is recorded at the start and end of every block, and every timing and energy result is labelled "at 210 W cap". |

**Device identity.** At the start of every session the allocated card is identified by its **PCI address**, not by index. Both cards are identical (`1002:7551`, KFD `gfx_target_version` 120001, 64 CUs, 34,208,743,424 B; `target-inventory.txt` "kfd-topology", "drm-cards"). Runtime indices, KFD node numbers and DRM card numbers need not agree.
- Each Atlas process restricts itself with `ROCR_VISIBLE_DEVICES`/`HIP_VISIBLE_DEVICES` to the decided card.
- Before allocating anything, it checks the runtime-reported PCI bus ID against the decision.
- A mismatch stops the process.

---

## 2. Tracks, priority and independence

| Track | Question | Priority / dependency |
|---|---|---|
| **C** (first) | On gfx1201, do **persistent residue representations with deferred reconstruction** (C2, and C3 with rescaling) reduce end-to-end cost compared with per-step reconstruction (C1), on exact-integer chains, with bit-exact results? | Runs first after Q1. Its exactness gates use Add. §3.1–3.3. |
| **A** (independent) | On gfx1201, is **exact wide-integer GEMM** built from INT8 matrix operations (positional A1 or modular A2) faster than the strongest *exact* baseline (A0)? | Independent of Track C (owner L49). It depends only on Q1 having qualified the specific library path it calls. |
| **B** (narrowed) | **B1:** which BLAS path and kernels execute for GEMMul8's INT8 GEMMs and for native FP64 on gfx1201? **B2:** what is GEMMul8's accuracy against independent exact references, under conditions beyond relative Frobenius error? **B3:** what do scaling, conversion, the GEMMs, modular reduction and reconstruction cost, separately, cold and with reused operands? | Independent. No throughput-vs-size table is produced for its own sake (owner L53). |
| **Q1** (shared) | Are the library calls the tracks use exact or accurate on gfx1201, and how do they behave at the INT32 boundary? | A **correctness qualification of library calls**, not a coupling between tracks. |

**Session order:** Q1, then C, then A, then B. Order is scheduling only: a negative Track C result neither stops nor delays Track A or B.

---

## 3. Stopping rules and protections

There is no elapsed-time, CPU-hour, GPU-hour or energy stopping rule. Time, CPU, GPU-hours and energy are **measured and reported** for every stage (owner L13). A track, or a grid point, stops for one of the five reasons below.

### 3.1 Numerical correctness gates
- **Exact tracks (Q1 integer, A, C):** a single mismatch against the exact reference invalidates that configuration.
  - Its timing is not reported as a result.
  - The library path or variant is excluded until the cause is understood.
  - The mismatch is reported as a finding, with the failing indices, values and residues.
  - The **negative controls** (N1–N6, and the planner-rejected configurations in §6.4) are the exception: they are *expected* to differ, and the verifier must flag them. A negative control that does *not* differ is itself a finding: either the input did not overflow as designed, or the path is wider than assumed.
- **Track B:** the pre-registered contract in §8.2 applies. A violation is an accuracy finding, not a protocol failure. It never triggers silent re-runs.

### 3.2 Statistical convergence (§4.4)
A timing or energy point is complete when its 95% interval meets the stated width, after at least the minimum number of repetitions. A point that does not converge reaches a diagnostic checkpoint and is then reported as non-converged with the interval achieved. It is not repeated indefinitely.

### 3.3 Experimental completeness
A track is complete when every grid point in its section (§5–§8) is in one of three states:
- converged and verified;
- excluded by a memory-fit rule [M], recorded as excluded;
- excluded because a correctness gate or protection fired, recorded with the reason.

Grid points are not added after results are seen, except to localise an anomaly; such points are labelled "exploratory".

### 3.4 Scientific rejection criteria
These are per track, in §6.6, §7.4 and §8.4. A rejected hypothesis is reported as a negative result. Further grid points that cannot change the conclusion are not run: that is the redundant-experiment protection.

### 3.5 Protections (owner L19–27)

| Protection | Operational check (read-only) | Action when it fires |
|---|---|---|
| **Memory exhaustion: device** | The planned peak for every grid point, from [M], is ≤ 80% of 34,208,743,424 B = **27,366,994,739 B**. The free-memory query before each allocation must show the planned bytes plus 1 GiB. `mem_info_vram_used` is logged at 10 Hz. | The grid point is not started. If it is detected mid-run, the Atlas process frees its buffers and exits. The event is recorded. |
| **Memory exhaustion: host** | The target host has 14 GiB RAM, about 12 GiB available, and 35 GiB swap (`target-inventory.txt` "mem"). Track B keeps A and B on the host but **streams outputs in row blocks** (4.36 GB at n = 16384, instead of 8.59 GB whole [M]). `MemAvailable` must stay ≥ 3 GiB, and swap use must not grow during a block. | Start no new step; finish or abort the current Atlas process. |
| **Filesystem capacity: 20% reserve** | The root filesystem is 488,420,507,648 B with 108,959,993,856 B available (`target-inventory-2.txt` "root fs exact"). The reserve is 97,684,101,530 B, leaving **11,275,892,326 B ≈ 11.28 GB** [M]. (Q0 §1 quotes 108,959,965,184 B available, 28,672 B less; that reading is not in the evidence files, but either way about 11.28 GB remains.) Before each session and every 10 minutes during it, available − reserve must be ≥ the session's planned output + 1 GB. `/tmp` is a 7.5 GiB tmpfs that consumes RAM, so it is **not** used for large files. | Stop writing and end the session. Results are copied off and verified, then deleted from the target host (§9). |
| **Unsafe hardware conditions** | `temp*_input` against the matching `temp*_crit` (read-only hwmon), `power1_cap`, and the device's error state, sampled at 10 Hz. | Stop the block if any temperature is within 10 °C of its critical value, if `power1_cap` ≠ 210 W (someone changed an owner setting), or on any device or driver error. No automatic retry. Report it. |
| **Interference with operational services** | Before every block: the allocated card's `gpu_busy_percent` must be 0 for 10 s; `mem_info_vram_used` must be within 64 MiB of the idle baseline (about 60 MB at inventory); no other process may have the card's render node or `/dev/kfd` open (as far as permissions show); the model-serving services' state is recorded read-only. During the block: activity on the card that Atlas did not cause invalidates the block. Atlas CPU work uses at most 8 of the 12 threads, leaving at least 4 for the OS and services. | The block is marked invalid and its raw data kept. Atlas waits and re-runs the block. Services are never touched. |
| **Demonstrably stalled processes** | Every Atlas program writes a heartbeat after each call. "Stalled" means no heartbeat for max(60 s, 20 × the call time predicted from smaller sizes of the same series), **and** either the card is idle (busy 0%) or it is busy without progress. | Terminate the Atlas process (only Atlas's own). Record the state, including clocks, temperature and busy %. Do not retry without a diagnosis. |
| **Invalid numerical results** | §3.1. | §3.1. |
| **Redundant experiments** | Stop repeating a converged point. Do not run grid points whose outcome the completed points already determine (for example, a dispatch identical across a size range: §8.1). Do not repeat published experiments (owner L53). | Record "not run: redundant" with the reason. |

---

## 4. Measurement methodology

### 4.1 Workload sizes

These sizes are justified by four arguments [M]:

1. **Amortization.** An n³ GEMM performs 2n³ operations on 3n² elements. Conversion, modular reduction and reconstruction are O(n²) per modulus. The O(n³)/O(n²) ratio grows linearly in n, from 2048 operations per output element at n = 1024 to 32768 at n = 16384. Deferral economics (Track C) and conversion economics (B3) must therefore be measured **across** the regime change, not only at small n.
2. **Timer resolution and launch overhead.** At the vendor INT8 peak, one 1024³ INT8 GEMM lasts only about 5.6 µs. At 8192³ it is about 2.9 ms, and at 16384³ about 23 ms. Native FP64, if below 1 TFLOP/s (A2A L398), takes about 0.14 s at 4096³ and about 8.8 s at 16384³. Small sizes are kept only as an explicit **overhead regime** and are timed as whole chains or loops of at least 1 ms per timed unit.
3. **Energy resolution.** A power measurement window must last at least 10 s (§4.3). Back-to-back calls are looped until the window is reached.
4. **VRAM fit.** Fits are computed exactly against the 80% budget [M]:

| Track | Largest sizes that fit |
|---|---|
| **B:** four FP64 n×n matrices (A, B, C_emul, C_native) + GEMMul8 workspace | Every N in 12..20 fits up to **n = 16384** (N = 20: 25.535 GB, 74.6%). At n = 18432, only N = 12 and 14 fit; at n = 20480, none. m·n < 2^32 at every size (GEMMul8 issue #6, A2A L312). |
| **C:** with all operators pre-converted ("reuse", needed for amortized accounting) | c = 20, d = 8 fits up to **n = 8192** (20.13 GB). At n = 12288, c = 20 fits only for d = 2. At n = 16384, c = 20 fits only in the "lean" layout (24.70 GB, 90% of the budget). |
| **A:** w = 32 modular (c = 10) | Fits at **n = 16384** (20.40 GB). |

BLAS-internal workspace and allocator overhead are not in [M]; the 20% headroom covers them (A2A L599).

### 4.2 Timing
- **Device time:** events on the work stream around each timed unit.
- **Host time:** a monotonic wall clock around the same unit with a device synchronise, to capture launch and host overheads.
- Each **timed unit** is defined per track (one GEMM call, one GEMMul8 call, or one whole chain).
- **Cold vs warm:**
  - The "cold-process" time is the first call in a fresh process, after handle creation. Handle creation and first library load are reported separately. It is measured in at least 5 separate processes.
  - "Cold-operand" means converted operands are not reused: conversion is inside the timed unit.
  - "Amortized" means converted operands are reused (GEMMul8 `skip_scalA/B`, A2A L299–302; Track C pre-converted operators).
- **Normal vs instrumented builds** are separate binaries with separate names and hashes (A2A L559):
  - Normal builds are GEMMul8 with `PROFILE=off` and Atlas programs without inner phase events.
  - Instrumented builds are GEMMul8 with `PROFILE=on`, whose phase times t[0..3] are listed at A2A L295, and Atlas programs with events between phases.
  - **End-to-end results come only from normal builds, and phase splits only from instrumented builds.**
  - The instrumentation overhead (instrumented total − normal total, each with its CI) is reported for every phase-split point.
- **Clocks are not pinned.** The performance level is "auto" (`target-inventory.txt` "drm-cards"). Changing it would change an owner setting. Clocks are recorded instead.

### 4.3 Power, energy, clocks and temperature
- **Sensor.** The allocated card's hwmon `power1_average` (or `power1_input` if only that exists), in µW, read-only. The inventory read about 11–12 W idle per card (`target-inventory.txt`). The file used is recorded.
  - This is **sensor-reported GPU power**, not wall or total-system power, and is labelled as such.
- **Sampler.** A separate low-priority process reads sysfs only, at **10 Hz**, with a monotonic timestamp. Each record holds:
  - power, `power1_cap`, `temp1/2/3_input` with their `_crit` values, fan;
  - the current `pp_dpm_sclk` and `pp_dpm_mclk` levels, `gpu_busy_percent`, `mem_info_vram_used`.

  The sensor's internal update period is unknown. It is estimated from the intervals between value changes, and windows are sized so that they contain at least 20 distinct updates. The sampler's effect on timing is measured once: one converged point with and without the sampler, compared by the paired ratio of §4.4.
- **Idle baseline.** Before and after each block, the card is idle for at least 60 s. P_idle is the median of that window. The before/after drift is reported, and a drift above 10% invalidates the block's net energy.
- **Energy.**
  - E_gross = trapezoidal integral of P over the window bracketing the looped calls.
  - E_net = E_gross − P_idle·T.
  - Per call: E_net divided by the number of calls in the window.
  - Report J/call, GOP/J, and the fraction of samples within 5% of the cap ("power-limited" flag).
  - At least 3 windows per point; the median and a distribution-free CI are reported.
- **Phase energy is not claimed.** Phases shorter than the sensor's update period cannot be separated. Only whole-call energy is reported.
- **The 210 W cap** is recorded in every record. All results are labelled "at the 210 W cap". The cap is not generalised to the 300 W default.
- **Clocks.** The KFD topology reports a maximum compute clock of 2350 MHz (`target-inventory.txt` "kfd-topology"), against the vendor's "boost up to 2920 MHz" (A2A L396). The observed clocks are reported, and vendor peaks are never used as a baseline (A2A L563).

### 4.4 Statistics
- **Order.** Within a block, configurations run in a seeded random order. Paired comparisons (C1 vs C2, A1 vs A0, GEMMul8 vs native, …) alternate in ABBA order on the same inputs.
- **Warm-up.** At least 5 calls, and at least 1 s cumulative, and until the median of the last 5 calls is within 2% of the median of the 5 before. The first call is kept as a separate cold sample.
- **Repetitions.**
  - At least **R_min = 30**; then batches of 10 continue until the **distribution-free 95% CI of the median** has a half-width ≤ **1% of the median** for n ≥ 2048, or ≤ **2%** for smaller n.
  - The CI uses the order-statistic ranks [x_(j), x_(R+1−j)] from the exact binomial: for R = 30, ranks 10..21; for R = 100, ranks 40..61 [M].
  - For a paired comparison the criterion applies to the per-pair ratio.
  - For energy (§4.3) the half-width target is 5%.
- **Diagnostic checkpoint at R = 300 without convergence.**
  - Test for drift: Spearman correlation of time with repetition index, plus clock, temperature and power trends.
  - Check for interference (§3.5).
  - The point is then reported as **non-converged**, with its interval and the diagnosis. Further repetitions are run only if a cause within the researcher's control has been removed; otherwise they are redundant (§3.5).
- **Outliers.** No sample is deleted. Samples above Q3 + 3·IQR are flagged and counted. If more than 5% of samples are flagged, the point is marked "unstable" and checked for interference; the median of all samples is still reported.
- **Replication.** Every headline ratio (§6.6, §7.4, §8.4) is replicated in **at least two sessions**, in separate processes on separate days. If the two sessions' CIs do not overlap, a session effect is reported and both values are given.

### 4.5 Exhaustive vs sampled verification

| Class | Meaning | Detects | Does not detect |
|---|---|---|---|
| **Exhaustive-exact** | Every output element is compared bit-for-bit (integers) or with exact rational arithmetic (FP) against an independent exact reference. | Every error. | Nothing missed within the verified output. |
| **Exhaustive-probabilistic** (Freivalds, exact integer arithmetic on the CPU) | Check Ĉ·r = A·(B·r) exactly for random r with entries uniform in [0, 2^32), using 2 independent vectors. For chains: Ŷ·r = X·(M1·(…(Md·r))). Cost O(d·n²) per vector. | **Any** nonzero error matrix, with false-acceptance probability ≤ 2^−32 per vector (≤ 2^−64 for two), because every element is covered. | It cannot localise an error (rows are then localised by exact row checks). It **does not apply to inexact (FP) results or to nonlinear steps** such as the C3 rounding. |
| **Sampled** | Selected entries or full rows are compared with an exact reference, using a seeded scheme. | If a fraction f of entries is wrong, s uniform samples miss it with probability (1−f)^s; for example, s = 4096 detects f ≥ 0.1% with probability ≥ 98.3%. Full rows catch row-structured faults; tile-boundary samples catch padding and tiling faults. | Isolated errors (f ≈ 1/n²) outside the sampled set. |

**Reference location.** For right-multiplied chains, **row i of the output depends only on row i of X and on all of the M_k**, including after the rescaling rounding. Any full row can therefore be recomputed exactly at d·n² cost. This makes exact row sampling possible for every Track C variant.

**Where verification runs.** On the target host CPU, streaming over output row blocks, with at most 8 threads (§3.5). The research host is used only after the copy-off (§9). Inputs are generated from a **counter-based seeded generator** (for example splitmix64 over the (matrix, row, column) index) that is implemented identically in the device program and in the Python reference, so references can regenerate any row or column without storing the inputs. The reference cost per exact multiply-add was 0.33–0.43 µs on the research host (A2A L601, `A2A/evidence/calibrate_reference_cost.out`). It is **recalibrated on the target host** before planning reference times.

---

## 5. Q1 — library qualification (first GPU use; prerequisite for the specific paths used)

**Calls:**
- `hipblasGemmEx` and `hipblasGemmStridedBatchedEx`, i8 → i32, `COMPUTE_32I`, TN layout (as GEMMul8 calls them, A2A L267–271);
- `hipblasDgemm`;
- the pinned GEMMul8 `gemm` at small sizes.

Each runs with `ROCBLAS_USE_HIPBLASLT` unset, `=1` and `=0` (A2A L368, L389).

**INT32 boundary vectors** (Add. §3.4). They use m = n = 32, so that full matrix-instruction tiles are filled, and K up to 2^18 (8 MiB per operand):

| Set | Vectors | Expected | Verification |
|---|---|---|---|
| Valid | V1–V8, including the negative-side limit K = 132104 and the GEMMul8 carried-±127 blocks | **Exact.** Any mismatch fails that path (§3.1). | Exhaustive-exact |
| Negative controls | N1–N6 (true sum outside int32) | Expected to **wrap** (two's complement), or to **saturate** if a clamp is active. The observed value is recorded and classified as wrap, saturate or other. It is **not** a failure of the library: the controls are out of range by design. | Exhaustive-exact against the three predictions |
| Discriminator | D1: partial sum reaches 2^31, final sum fits | 16,777,216 under wrap; 16,777,215 under in-order saturation. If the library interleaves the K order, the result may be inconclusive. | Exhaustive-exact |
| Residue check | N1's wrapped result reduced mod 256 and mod each odd GEMMul8 modulus | Mod 256 correct and every odd modulus wrong under wrap (Add. §3.4 table). | Exhaustive-exact |

**Whether the hardware or library path wraps or saturates is unknown until this step** (A2A L359–360, L625; Add. §3.4). Every later exact track uses only K values that are valid **without** assuming wrap, unless Q1 has positively established wrap for that exact path.

**Other Q1 checks:**
- GEMMul8 K-blocking path: FP64 inputs with K ∈ {131072, 131073, 262144}, small m and n, accuracy per §8.2 (exhaustive-exact at these sizes).
- **Dispatch identification** for every call: this is B1 (§8.1), run here because Q1 needs it.

**Gate:** a library path is qualified for Tracks A and C if and only if all valid vectors are exact on it, for the backend setting it will run under.

---

## 6. Track C — persistent residues and deferred reconstruction (priority)

### 6.1 Variants
These are the definitions of A2A L458–472, with the corrected requirements of Add. §3.3:

| Variant | Description | Where the decoding interval must hold |
|---|---|---|
| **C1** | Decode after every GEMM to an exact integer (materialised), then re-convert. | At **each** step for the materialised intermediates to be true values (Add. §3.2: congruence alone survives, but the materialised integers do not). Each step's output is verified as a result. |
| **C2** | Persistent residues, one decode at the end. | **Final decode only.** |
| **C3** | Persistent residues, with exact division by dropped moduli (RnsDrop) and centered mixed-radix base extension to restore them, as in 2610.05059 Alg. 1/4 (A2A L467). | **At each base-extension point** (the rescaled value in the reduced basis' interval [−P′/2, P′/2−1]; equivalently V ∈ [−P/2 − (q−1)/2, P/2 − 1 − (q−1)/2] for odd q) and at the final decode. **No requirement at RnsDrop itself** (Add. §3.3). The contract is the exact integer result of the defined rounding map. |

Implementation follows A2A L539 and L645: library i8 → i32 GEMMs (strided-batched over channels), plus simple elementwise kernels for centered re-reduction, RnsDrop, MRC base extension and CRT. **No custom matrix-instruction kernel.** Nonlinear operations (sign, compare, ReLU, max) remain out of scope for v1 (A2A L587). Any later addition must check the interval at each such point.

### 6.2 Planner (a priori, exact, host-side)
- Basis: the first c GEMMul8 moduli, c ∈ {8, …, 20}.
- **Bound:** B = min( max|X| · ∏‖M_k‖₁ , ‖X‖_∞ · ∏‖M_k‖_∞ ), computed exactly in integers from the actual operators. This replaces the invalid A2A L462 bound (Add. §3.5 E3).
- For worst-case planning, the exact full-range interval of Add. §3.1 applies (128^(d+1) n^d, with alternating sign).
- **Acceptance:**
  - C2: the final value's bound fits the decoding interval of the chosen convention. Centered mixed radix with 256 first is the interval [−P/2, P/2−1].
  - C1: every step's bound fits.
  - C3: every base-extension point and the final value fit (§6.1).
- **Worst-case feasibility** (Add. §3.1 table, all conventions agree):
  - d = 8 is guaranteed only up to n = 1024, with c ≥ 19.
  - d = 4 needs c = 10 at n = 1024, and c = 12 at n = 4096 to 16384.
  - d = 2 needs c = 8 up to n = 16384.

### 6.3 Operator classes and grid
**Operator classes:**
- **W (worst case):** dense full-range INT8, including all-(−128) operators that attain the bound (Add. §3.1). Depth is limited by the table above.
- **G (bounded growth):** dense INT8 operators of controlled norm, for example a signed permutation with entries in [−128, 127] plus a dense low-magnitude perturbation, so that ∏‖M_k‖₁ admits deep chains while every GEMM is still a dense n³ GEMM. The economics depend on cost, not values, so G isolates the effect of depth.
- **U (cancelling):** unimodular INT8 pairs (U, U⁻¹) whose intermediates exceed P/2 by large factors while the final value is small (Add. §3.2, T2). This is a **positive control** for the final-only principle: C2 must be exact. C1's materialised intermediates must be flagged as non-true, yet its final output must also be exact. This tests the claim of Add. §3.2 on hardware.

**Grid:**

| Parameter | Values |
|---|---|
| n | 256 and 512 (overhead regime, whole-chain timing); 1024, 2048, 4096, 8192 (reuse layout); 12288 and 16384 in the lean layout for C2 vs C1 cold only (memory fit [M]) |
| d | 2, 4, 8 (W: as feasible; G and U: all) |
| c | the minimum accepted by §6.2 for each point, and also c = 20 at the same point to measure the cost of a larger basis |
| Accounting | cold-operand and amortized (§4.2) |
| Builds | normal (end-to-end) and instrumented (phase split) |

### 6.4 Correctness
| n | C1 / C2 | C3 |
|---|---|---|
| ≤ 1024 | Exhaustive-exact against the big-integer chain | Exhaustive-exact against the exact rounding-map chain |
| all n | Exhaustive-probabilistic (Freivalds on the chain), plus 16 seeded full rows exhaustive-exact | 16 seeded full rows plus all rows containing a tile boundary (every 256th row) exhaustive-exact. **No probabilistic exhaustive check exists** because of the nonlinear rounding, so C3 at n > 1024 is reported as **sampled**. |

**Negative controls** (verifier must flag): one planner-*rejected* configuration per (n, c) family whose final value lies just outside the interval (for example W with d = d_max + 1).

### 6.5 Measurements
- Per GEMM step: residue GEMMs (c channels), re-reduction, and for C3 RnsDrop and base extension; for C1 per-step CRT and re-conversion; initial conversion; final CRT.
- End-to-end per chain.
- Energy per chain (§4.3).
- Device memory peak.

### 6.6 Hypotheses and rejection criteria
- **H_C (primary):** C2 is faster than C1.
  - **Supported** at a grid point if the 95% CI of the median paired ratio T(C2)/T(C1) lies entirely below 1 in **both** cold-operand and amortized accounting, all exactness gates pass, and the result replicates (§4.4).
  - The A2A threshold of 0.8 (A2A L544) is kept as a pre-registered **material-benefit** level: the protocol reports whether the CI's upper end is below 0.8.
  - **Rejected** if, across the completed grid, no point is supported **and** the instrumented builds show the reconstruction-plus-conversion share of C1 to be smaller than the paired CI half-width at every point. That would mean there is nothing for deferral to amortize (A2A L545, made precise).
- **H_C3:** the per-step rescale and base-extension cost of C3 leaves an advantage over C1. Reported as the ratio T(C3)/T(C1) with its CI. No gate.
- **Exactness rejection:** if a planner-accepted configuration fails §6.4 on a qualified path, Track C timing claims for that path are withdrawn until it is diagnosed.

---

## 7. Track A — exact integer GEMM (independent)

### 7.1 Candidates
These are from A2A L406–425, with corrected bounds:

| Candidate | Description |
|---|---|
| **A0** (strong exact baseline) | w = 16: FP64 GEMM on integer data, which is exact for K ≤ 2^23 (Add. §3.5 E14), using the best qualified native FP64 path (§8.1). w = 32: each int32 split into int16 halves, giving 4 exact FP64 GEMMs plus exact recombination. |
| **A1** (positional) | Signed i8 limbs with the offset correction (A2A L176–179): n² i8 GEMMs per product. Every pass obeys the §5-qualified K limits. Full-range inputs need K ≤ 131071 per pass unless wrap is established. |
| **A2** (modular) | c INT8 residue channels, with c the minimum for the exact output range at K = n (c = 6 for w = 16 and c = 10 for w = 32 at K = 1024; [M], A2A L132). Then c i8 GEMMs, centered re-reduction and exact CRT. |

A narrow overflowing baseline is not admissible (A2A L416). The wrap-mod-2^w product is reported separately and is never presented as exact (A2A L425).

### 7.2 Grid and inputs
- w ∈ {16, 32}; n = K ∈ {1024, 2048, 4096, 8192, 16384}. All fit [M]; w = 32 modular at 16384 needs 20.40 GB.
- Inputs: full-range uniform; all-extreme (every entry −2^(w−1), which attains H); the extreme pair attaining L; a sparse matrix with a single large entry. Seeds 1–5, recorded.

### 7.3 Correctness
- Exhaustive-exact for n ≤ 2048.
- Exhaustive-probabilistic (Freivalds) for every n, plus 16 seeded full rows exhaustive-exact.

### 7.4 Hypothesis and rejection criteria
- **H_A:** A1 or A2 is faster than A0 for some (w, n).
  - **Supported** if the CI of the median paired ratio T(A_i)/T(A0) lies below 1 and the result replicates.
  - **Rejected** if no completed point is supported. A negative result is reported, with the phase split explaining it.
- **Exactness:** §3.1. Track A's progress never depends on Track C's outcome.

---

## 8. Track B — narrowed to contributions beyond the RX 9070 XT study

### 8.1 B1 — verified dispatch
For GEMMul8's INT8 GEMMs (`hipblasGemmStridedBatchedEx`, i8 → i32, TN, batched over moduli) and for native `hipblasDgemm`:

| Dimension | Values |
|---|---|
| Sizes | On the hipBLASLt Equality grid {1024, 2048, 3072, 4096} and off it {1000, 4100, 8192, 16384} (A2A L377–381) |
| Backend setting | `ROCBLAS_USE_HIPBLASLT` unset, 1 and 0 |

**Recorded for each point:**
1. Which backend ran: the rocBLAS backend label, `rocblas_gemm_hipblaslt_backend` or `rocblas_gemm_tensile_backend` (A2A L369).
2. The solution or kernel name, from library logging (`ROCBLAS_LAYER`, `HIPBLASLT_LOG_LEVEL`). Logging runs only in dedicated dispatch runs, never in timing runs.
3. The **instruction class actually present** in the loaded code object, checked by static disassembly with the qualified toolchain: `v_wmma_i32_16x16x16_iu8` for INT8, and VALU `v_fma_f64` vs other forms for FP64 (A2A L394).

**Output:** a dispatch table. It is complete when every listed point is identified or recorded as undeterminable. Points whose dispatch is identical across a size range are not re-timed separately (§3.5, redundancy). Kernel-tracing profilers are absent from the target host (`target-inventory.txt` "profilers"). Adding one is an owner decision (§11). Without one, identification relies on logging plus static disassembly.

**Native FP64 baseline:** the fastest *qualified* (§8.2) native path per size. This resolves the risk at A2A L50 and L623.

### 8.2 B2 — independently qualified accuracy
- **Contract** (A2A L428–433):
  - Finite FP64 inputs; α = 1, β = 0 (α and β in separate runs).
  - Elementwise contract |Ĉ_ij − C_ij| ≤ τ·(|A||B|)_ij·u, with u = 2^−53.
  - τ is fixed per (mode, N) from a **pilot run at n ≤ 512 before any timing**, then frozen.
  - Native FP64 is judged against the classical bound γ_K·(|A||B|)_ij.
- **Reference:** exact rational, i.e. integer-scaled, dot products with one correct rounding to FP64. Exhaustive-exact for n ≤ 1024. For n > 1024, **sampled** as follows:
  - 4096 uniform entries;
  - 4 full rows and 4 full columns (the extra 44–58 s per 4096-size check is costed, Add. §3.5 E12);
  - every entry on the 256-element padding and tile boundaries in one block row (GEMMul8 `PAD_SIZE` = 256, A2A `scripts/atlas_resource_estimate.py`);
  - every entry of the cancellation block.

  Detection power is as in §4.5. Single isolated failures outside the sample cannot be excluded at n > 1024, and this is stated with every large-n result.
- **Metrics** (beyond relative Frobenius error, A2A L439–444):
  - componentwise relative error |Ĉ_ij − C_ij|/|C_ij| for C_ij ≠ 0; absolute error, flagged, for C_ij = 0;
  - the condition-aware ratio |Ĉ_ij − C_ij| / ((|A||B|)_ij·u) and its maximum;
  - **maximum ulp distance** between Ĉ_ij and RN(C_ij), the correctly rounded exact value;
  - the count over τ;
  - normwise error as a secondary metric.
- **Input classes** (A2A L446–452):
  - φ-scaled (φ ∈ {0.5, 1, 2, 4});
  - normal;
  - cancellation (B = [X; −X] plus a perturbation);
  - wide exponent (row and column scalings spanning 2^±300; mixed magnitudes within a row);
  - adversarial truncation (values just below powers of two; full 53-bit significands);
  - subnormal-producing outputs (the double-rounding path, A2A L285).
- **Special values** (NaN, ±Inf, −0, subnormal inputs) are **out of contract** (A2A L287, L430). They are run at n ≤ 256 only to **document** behaviour, with exhaustive-exact comparison against IEEE expectations.
- **Fixed conditions:** fast and accurate modes; N ∈ {12, …, 20}; n ∈ {256, 512, 1024, 4096, 8192, 16384}.

### 8.3 B3 — representation-conversion economics
- **Instrumented build** (`PROFILE=on`): t[0..3] = scaling/quantization, low-precision GEMMs, re-quantization/modular reduction, CRT/undo-scaling (A2A L295), per (n, N, mode).
- **Normal build:** end-to-end, cold-operand vs amortized (`skip_scalA/B`, with reuse disabled under memory-saving mode and possible bit changes in accurate mode noted, A2A L299–302).
- **Model:** each phase is fitted as T_phase(n, N) = a·n²·N + b·n³·N (GEMM phase) + c. The report gives the size where the GEMM phase first exceeds 50% of the total, and the amortized saving per reused operand. Native FP64 time and energy at the same sizes provide context, not a speedup gate.

### 8.4 Completion and rejection
- **B1** is complete when the dispatch table is complete.
- **B2** reports, per (mode, N), whether GEMMul8 meets its frozen contract. A violation at the README's recommended N = 14–15 (A2A L280) is a reported negative finding.
- **B3** is complete when the phase grid has converged.

Any part of B that would only reproduce 2603.10634 (A2A L36–38, L555) — for example a throughput-vs-size plot with no dispatch, accuracy or phase content — is **not run** (owner L53).

---

## 9. Artifact placement and disk budget on the target host

Headroom above the 20% reserve is about 11.28 GB [M]. The planning budget [M]:

| Item | Bytes |
|---|---|
| Runtime closure including built binaries (Q0 §4 A5: 2–5 GB, upper value) | 5.000 GB |
| Power, clock and temperature log (10 Hz × 160 B; per 100 device-hours) | 0.576 GB |
| Timing records (100 B × 10 million calls) | 1.000 GB |
| Library dispatch logs (dispatch runs only) | 0.300 GB |
| Stored full outputs, n ≤ 1024 only (200 matrices) | 1.678 GB |
| Sampled entries, hashes and summaries | 0.200 GB |
| **Total** | **8.754 GB**, leaving a **2.522 GB margin** |

**Rules:**
- One Atlas directory on the root filesystem, the only filesystem with space. Nothing large goes in `/tmp`, which is tmpfs and consumes RAM.
- Outputs larger than n = 1024 are **verified in-run** and kept only as sha256, sampled entries and error summaries. No large matrix is written to disk.
- After each session, the lead copies results to the research host. sha256 lists are compared, and the copies are then deleted from the target host. The steady-state footprint is one session.
- The disk check of §3.5 runs before and during every session.
- The runtime-closure size is measured before copying (Q0 §4 A5). If it exceeds the upper estimate, this budget is recomputed before any session.

---

## 10. Remaining blockers

1. **Toolchain acquisition:** pending (see Q0 report). G1 cannot be met without it.
2. **Exclusive, idle device:** both cards are reachable by the operational model-serving services, including through the Vulkan path (G2).
3. **Physical-experiment authorization:** not granted (G3).
4. **Operating condition:** confirmation of the 210 W cap (G4).
5. **Disk headroom:** about 11.28 GB above the reserve. With the upper closure estimate, the margin is about 2.5 GB, so the copy-off policy of §9 is required.
6. **Unverified until hardware:**
   - INT32 wrap or saturate behaviour on the library paths (§5);
   - BLAS dispatch and kernel instruction classes (§8.1);
   - the native FP64 baseline;
   - the sensor update period of `power1_average`;
   - whether temperature `_crit` values and the needed hwmon files are readable by the research account.

## 11. Owner decisions needed

1. **Toolchain acquisition option** (Q0 §4; option A recommended there).
2. **Device allocation:** which card (by PCI address) is reserved for Atlas, how the system-level and user-level model-serving services are fenced from it (ROCm **and** Vulkan paths), who applies the fencing, and for which time windows. The researcher will not stop or reconfigure services.
3. **Authorization of the physical experiment** under this protocol (G3). This includes the 10 Hz read-only sysfs sampling (§4.3) and CPU reference work on the target host using at most 8 threads (§3.5).
4. **Power cap:** confirm 210 W as the operating condition to be recorded, not changed (G4).
5. **Artifact policy:** approve the copy-off-and-delete rule of §9, or provide other storage.
6. **Optional:** whether a kernel-tracing profiler may be included in the runtime closure for B1. Without one, dispatch is identified by library logging plus static disassembly.
