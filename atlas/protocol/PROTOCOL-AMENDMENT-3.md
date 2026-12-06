# Project Atlas — Protocol Amendment 3

**Amends:** `Q1P/PROTOCOL-AMENDMENT-2.md` (sha256 `83a73d4c463ad4aad7ffc368c4f768567a6df37b8a01c79c10047917a3fec968`). Amendment 2 is not modified.

**Date:** 2026-12-05.

**Why it exists:** an independent code review of the Q1 harness, shim and launchers ran after Amendment 2 was hashed. A CPU-only test run of the dispatch parser and the preflight script followed. Both produced findings that change the protocol. **No physical result has been observed:** no GPU program has run on either host. Amendment 1 §5 therefore allows these changes by a new hashed amendment.

**Authority:** owner instruction `Q1P/OWNER-Q1P-AUTHORIZATION.md` §2 ("appropriately defined numerical contracts", "dispatch identification", "kernel-tracing integration") and §4–§6.

---

## 1. Floating-point REQUIRED-CORE set gains FX3 and FX4 (amends Amendment 2 §1.1)

**Finding (review I7).** The FP contracts of Amendment 2 cannot tell native precision from a path a few bits short of it:
- **γ_K contract alone.** The tolerance is γ_K·(|A||B|). The reviewer's simulation (inputs, products and accumulator rounded to p bits) found:
  - FP64 at K = 32: p = 50 passes, p ≤ 48 fails.
  - FP64 at K = 1024: p = 44 passes.
  - FP32 at K = 32: p ≥ 21 passes.
  - The lead's CPU test had already shown that, at K = 2048, an FP32 GEMM with 11-bit significands passes.
- **FX1 and FX2.** Their inputs have at most 21 significant bits (FP64), or 12 and 6 (FP32). Any path with that input width and exact accumulation passes them.

**Change.** Two more exact-representable valid vectors join the FP paths. Both are **REQUIRED-CORE** with an **exact-equality** contract, and both are deterministic, with no calibration:

| ID | Shape | Construction | What it detects |
|---|---|---|---|
| **FX3** | 256×256, K = 4096 (FP64) / 2048 (FP32) | A has **full significands**: 53 or 24 bits, odd, random sign, exponent in [−8, 8]. B is **one-hot per column**: a single ±2^e, e ∈ [−8, 8], at a random row. Exact C_ij = A_il·(±2^e). | Any rounding or truncation of A or B inside the path |
| **FX4** | 64×64, K = 32 (FP64) / 16 (FP32), padded leading dimensions | FP64: a ∈ ±[2^25, 2^26), b ∈ ±[2^20, 2^21). FP32: a ∈ ±[2^11, 2^12), b ∈ ±[2^6, 2^7). Even rows and columns are all-positive, so sums approach 2^52 (FP64) or 2^23 (FP32) with every bit significant. | An accumulator, or product rounding, a few bits short of the working precision |

**Exactness.**
- **FX3:** each output is one product by a power of two; the other terms are exact zeros.
- **FX4:** every partial sum, in any order, is an integer with |s| < 32·2^26·2^21 = 2^52 (FP64) or 16·2^12·2^7 = 2^23 (FP32). It is exactly representable with or without FMA, and with split-K.

**Verification** (`Q1P/evidence/cpu_unit_tests.out`):
- Correct reversed-order FMA computation passes FX3 and FX4 in both precisions.
- Inputs 5 bits short fail FX3, and an accumulator 5 bits short fails FX4.

**FP REQUIRED-CORE becomes F1, F2, F3, F4, FX1, FX2, FX3, FX4.** FX1 and FX2 are unchanged (FX1 K = 4096 FP64 / 2048 FP32, as Amendment 2 states).

**Also (review M2):** F6 becomes NN, 128×96×512. The FP paths are defined as NN, so a TN failure must not disqualify an NN path. F6 stays non-core.

## 2. Evaluator version 2 (amends Amendment 2 §6.1)

**Frozen evaluator:** `Q1P/evaluator/atlas_pilot_evaluator_v2.py`, sha256 **`621d946a88b70741cd5da0a0e9d7eb192aa5f176e3054bdc919179730921f05b`**.

**Differences from version 1** (`atlas_pilot_evaluator.py`, sha256 `ec919437…c411`, preserved unmodified):
- `FP_TESTS` adds FX3 and FX4 (valid).
- `FP_CORE` adds FX3 and FX4.
- `EVALUATOR_ID` changes.

Nothing else differs (`diff` against v1 shows only these lines and the docstring header).

**Tests:** `evaluator/test_atlas_pilot_evaluator_v2.py` (sha256 `ec961b76…e873`) is the v1 suite with the FP constants updated, plus 4 negative controls: FX3 or FX4 FAIL, or FX3 or FX4 UNSUPPORTED-API, makes the path not qualified. Result: **107 checks, 107 passed, 72 negative controls** (`evidence/evaluator_v2_tests.out`, sha256 `dcf34057…2ada`).

**Freeze record:**
- `freeze.json` keeps schema `atlas.freeze.v1`, with `amendment2_sha256` unchanged and `evaluator_sha256` = the v2 hash.
- It additionally records `amendment3_sha256`. v2 ignores unknown keys; this amendment is what binds v2.
- The session log records the Amendment 3 hash before the first pilot.

## 3. Harness output, without schema change (clarifies Amendment 2 §6.2)

| Item | Rule | Review ref |
|---|---|---|
| Control or discriminator whose call fails (status 5, 6, 11 or a synchronisation error) | **INVALID-TEST**, never OBSERVED-*. OBSERVED-* outcomes always carry `api_status` 0, as required by evaluator Q1.18. | I1 |
| RES-N1 | Derived from N1's call and recorded with N1's status and `derived_from: "N1"`. If N1 gave no observation, RES-N1 mirrors N1's UNSUPPORTED-API, INVALID-TEST or SKIPPED outcome, otherwise INVALID-TEST. | I1 |
| D1 `observed` | The observed integer value as a decimal string, so evaluator Q1.25 can check it | M3 |
| Status classification | `hipDeviceSynchronize` plus the hipBLAS status only. The sticky last error is cleared before each call and recorded separately (`last_error_after`). | I2 |
| Identity record | Adds `sysfs_root`, `busy_max`, `vram_max_bytes`, `allow_unverified_exclusivity`, `kfd_ordinal`, `kfd_uuid`, `build_variant` and `loaded_libraries` (sha256 of every loaded HIP/BLAS runtime object) | I4, M10 note, agent note on library hashes |
| Summary | Adds `post_run` (exclusivity, cap, VRAM and busy re-checked after the last call) | I3 |
| Strided-batched gaps | 128 elements, aligned, instead of 97. The gaps are still sentinel-filled and verified untouched. | M1 |

**Deployable vs test builds (I4).** The synthetic-sysfs override (`--sysfs-root`, `ATLAS_SYSFS_ROOT`) exists only in builds compiled with `ATLAS_TEST_BUILD`. The deployable harness and shim always read `/sys`, and their identity records say `"build_variant":"deploy"`. The physical runs must use the deployable artifacts; the frozen manifest pins their hashes.

## 4. Device visibility and exclusivity (amends Amendment 1 §3.4 steps 1–2)

- **One token (I5).** `ROCR_VISIBLE_DEVICES` must name exactly one device.
  - The default token is the expected card's KFD unique id, `GPU-<16 hex>`. The preflight converts it exactly from KFD topology; the CPU test caught a rounding bug here.
  - An index is accepted only on explicit request (`ATLAS_ROCR_FORM=index`), and only if it equals the expected card's ordinal among KFD GPU nodes.
  - The harness and the shim re-derive the expected token from KFD topology and **refuse before initialising HIP** on any mismatch, list or malformed value.
  - Whether ROCr accepts the UUID form is undocumented locally. If it does not, `hipGetDeviceCount` returns 0, identity rejects, and the owner decides whether to use the index form.
- **Unverifiable is not exclusive (I3).**
  - A KFD process table that is missing or unreadable, or a per-process `vram_<gpu_id>` file that exists but cannot be read, makes exclusivity **unverified**. That rejects unless the explicit, recorded override is given.
  - The preflight does the same.
  - The post-run re-check is in the summary; a failed post-run check **invalidates the session** (stop rule in the frozen manifest).
  - DRM or Vulkan clients without KFD memory are visible only through the idle checks (busy ≤ 5 %, VRAM ≤ 512 MiB). Isolating them is the owner's allocation responsibility.
- **Backend variable (M7).** `ROCBLAS_USE_HIPBLASLT` must be exactly `0` or `1` when set; any other value rejects.

## 5. GEMMul8 identity gate (amends Q1P §4 implementation)

**Change.** The preload shim gates 39 entry points, including the queries and initialisation calls that GEMMul8's `printEnvironmentInfo` makes first (review I6):
- `hipInit`, `hipGetDeviceCount`, `hipGetDevice`, `hipGetDevicePropertiesR0600`, `hipDeviceGetAttribute`, `hipDriverGetVersion`, `hipRuntimeGetVersion`, `hipMemGetInfo` and `hipPointerGetAttributes`;
- `hipDeviceReset` and `hipCtxCreate`;
- every allocation, stream, event, module and launch variant in the pinned headers;
- `hipblasCreate`, `hipblasLtCreate` and `rocblas_create_handle`.

**Static check.** Every HIP or hipBLAS symbol the pinned GEMMul8 test binary imports is classified. The rule: every device-acting import that can come first is gated. The only exceptions are error-state or handle queries, calls that need an object from a gated call, host-only descriptors, teardown, and `__hip*` registration.

**Other shim changes:**
- A re-entrancy guard lets library-internal calls made during the check pass through (M9).
- The identity record adds the shim's own path and sha256, the loaded-library hashes, and the thresholds (M4).

## 6. Dispatch record (review I8; owner §2 "dispatch identification", "kernel-tracing integration")

Kernel names exist only in the profiler output written after the process ends, so they cannot sit inside the harness's own hash chain.

**Builder:** `Q1P/scripts/build_dispatch_record.py` (sha256 `7b1ce6cb…dd58`) writes `dispatch.jsonl` for each traced run, with its own hash chain:
- record 0 binds the run's `q1.jsonl` chain head and the sha256 of every trace file and of the parser;
- each later record maps one `atlas:` roctx range to the kernel names whose execution interval lies inside it.

**Refusals (exit 2, nothing written):** a missing required column, an issued call without a range, overlapping ranges, or a broken `q1.jsonl` chain.

**Columns:** `Kernel_Name`, `Function`, `Start_Timestamp` and `End_Timestamp` are taken from the deployed profiler's strings. They are **unverified until a real trace is read**; if they differ, the parser refuses and dispatch is recorded as undeterminable rather than guessed.

**Role of logs:** library logs (rocBLAS bench, hipBLASLt) stay secondary evidence.

## 7. Open items (not resolved by this amendment)

- **M8.** That the deployable `atlas_q1` makes no device access before its checks pass is verified only with stub libraries. A direct check needs the real binary loaded: for example, running it under `strace` in the GPU-less sandbox with a failing configuration and asserting no `/dev/kfd` or `/dev/dri` access. The owner's Q1P instruction forbids executing GPU programs, so this needs the owner's decision.
- **M10.** The frozen evaluators do not pin the allocated PCI address. The launcher (owner allocation record) and the identity record do.

## 8. Integrity

- **Preserved byte-identical:**
  - `PROTOCOL-AMENDMENT-2.md` (`83a73d4c…`);
  - `evaluator/atlas_pilot_evaluator.py` (`ec919437…`) and `evaluator/test_atlas_pilot_evaluator.py` (`evaluator_v1_hashes_before_v2.txt`);
  - the A2A, Q0 and Q0B documents.
- **Pre-review sources:** copies are kept in `Q1P/build/*.pre-review`.
- **Hash of this file:** `PROTOCOL-AMENDMENT-3.sha256`.
