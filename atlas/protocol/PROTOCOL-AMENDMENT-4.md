# Project Atlas — Protocol Amendment 4 (q1-v3 correction)

**Amends:** Protocol Amendment 3 (`Q1P/PROTOCOL-AMENDMENT-3.md`, sha256 `063898132ee09976a139789dd79369ab8365c2059f43c6056295a97416b965a1`) and the q1-v2 deployment. Neither is modified.
**Date:** 2026-12-06.
**Authority:** `Q1C/OWNER-Q1C-AUTHORIZATION.md` §1, §2 and §5 (verbatim owner text).
**Results this amendment knows:** the q1-v2 physical results (Q1, accepted as PARTIAL). It changes no numerical contract, vector, qualification predicate or evaluator. It changes only the runtime environment, the dispatch-evidence method and the run form.

## 1. hipBLASLt kernel-library path (owner §1)

**Defect.** Q0B `bin/atlas-env.sh` (line 16), the q1-v2 launcher and the q1-v2 `atlas-identity-run.sh` all set `HIPBLASLT_TENSILE_LIBPATH=<runtime>/lib/hipblaslt/library`.

**Cause**, from the public source of the pinned release line (`rocblaslt/src/tensile_host.cpp`, the branch that handles the variable) and confirmed against the pinned binary:
- When the variable is set, its value is used **verbatim**.
- Only when it is unset does hipBLASLt locate `<libdir>/hipblaslt/library` itself, and then select the per-architecture subfolder `gfx1201/` because `TensileLibrary_lazy_gfx1201.dat(.zlib)` exists there.
- The ExtOp and Transform code objects are always resolved library-relatively under `<arch>/`.
- The pinned runtime has every gfx1201 hipBLASLt file under `library/gfx1201/` and none in the flat root (`evidence/runtime-assets.json`). With the variable set, hipBLASLt therefore loads no kernels, and rocBLAS completes the call on its own kernels.

**Correction.** q1-v3 does not set `HIPBLASLT_TENSILE_LIBPATH`.
- `bin/atlas-gemmul8-env.sh` replaces the use of Q0B `atlas-env.sh` for GEMMul8, and additionally **unsets** an inherited `HIPBLASLT_TENSILE_LIBPATH` / `HIPBLASLT_EXT_OP_LIBRARY_PATH`.
- `bin/atlas-identity-run.sh` (q1-v3) drops the variable.
- Q0B, q1-v1 and q1-v2 are preserved unchanged.

**Verification (CPU-only, GPU-less sandbox, real pinned libraries):**
- **Null-HIP stand-in** (`tests/gen_null_hip.py`, `tests/null_hip_special.cpp`): a preloaded library that exports every HIP symbol the pinned BLAS stack imports, with the real version nodes. It describes one gfx1201 device, logs module loads and kernel lookups, and never touches a device.
  - It must be preloaded, because the pinned libraries carry `DT_RPATH=$ORIGIN…`, which outranks `LD_LIBRARY_PATH`.
  - In every verified run, no real HIP library was opened and no device node was probed.
  - *Loader hygiene note:* `libtensilelite-host.so.1` also carries the build-host RPATH entries `/opt/rh/gcc-toolset-13/root/usr/lib{64,}`. The target loader trace resolves nothing from there.
- **Old setting, ROCBLAS_USE_HIPBLASLT unset or 1:** `Cannot read …/library/TensileLibrary_lazy_gfx1201.dat`, failed loads of `Kernels.so-000-gfx1201*.hsaco`, and rocBLAS fallback kernels. This reproduces the q1-v2 physical stderr exactly.
- **Corrected setting:** hipBLASLt loads `library/gfx1201/{Kernels.so-000-gfx1201.hsaco, TensileLibrary_I8I8_II8_…, _DD_DD_…, _SS_SS_…}.co` with no load error (`evidence/libpath-*`, `evidence/predict-*`).
- **Launcher and GEMMul8 environment tests: 10/10** (`evidence/launcher_test.out`). These run the real scripts with synthetic `/sys` and a recorder in place of the harness. The test cases:
  - an inherited misdirecting variable is dropped;
  - the marker shim and runtime log are set;
  - the UUID token is used;
  - traced mode is refused, as are unauthorized runs, a missing allocation record and reuse of a result folder;
  - the GEMMul8 environment with the real pinned stack selects the gfx1201 INT8 matrix kernel.
- **Runtime data assets** (`evidence/runtime-assets.json`):
  - The deployed runtime is byte-identical to the SDK for `lib/rocblas/library` (110 files) and `lib/hipblaslt/library` (292 files).
  - Every file hipBLASLt resolves by name is present: the lazy mapping, TensileLite mapping, helper kernels, ExtOp library and code, transform kernels, and the INT8 TN library.
  - The four SDK kpacks that are not deployed (FFT, MIOpen, rand, RCCL) are outside this stack.

## 2. Dispatch-evidence classes (owner §2)

The report must keep these four classes apart. **Bit-identical outputs are never dispatch evidence.**

| Class | Source | What it can establish |
|---|---|---|
| **P (predicted selection)** | Real pinned libraries over the null-HIP stand-in, CPU-only (`scripts/predict_dispatch.py`) | Which kernel the libraries *select* for each test's descriptors under nominal device properties. Not dispatch. |
| **S (static code content)** | `scripts/kernel_isa.py`: unbundle the code object, disassemble exactly that kernel's extent, count instruction classes | What a named kernel's code contains, e.g. `v_wmma_i32_16x16x16_iu8`. Not dispatch. |
| **R (runtime-recorded dispatch)** | The HIP runtime's own log (`AMD_LOG_LEVEL=3`, `AMD_LOG_MASK=0x200080`) writes `ShaderName : <kernel>` when it submits a kernel dispatch packet. The q1-v3 marker shim writes `ATLAS-MARK push/pop <label>` around each harness call, on the same unbuffered stream in program order. `scripts/build_dispatch_record_v3.py` binds the result to the run's `q1.jsonl` chain. | That the runtime submitted kernel K for test T, in a queue that then completed (`hipDeviceSynchronize` success). This is **observed submission**. Execution is implied by in-order queue completion, not individually observed. |
| **H (hardware-traced execution)** | Profiler kernel trace with device timestamps | Execution per dispatch. **Not available in q1-v3:** the profiler is withheld (§4). |

**Claims allowed after q1-v3:**
- "For test T under setting X, the runtime submitted kernel K, whose code contains matrix instructions" (R + S).
- "Path P under setting X is hipBLASLt-backed for the tested shapes" **only if** every successful core test's submitted kernels come from `lib/hipblaslt/library/`.

"Executed on the matrix engine" is not claimed without class H.

**Dispatch-record builder.** It refuses (exit 2, nothing written) when:
- the `q1.jsonl` chain is broken;
- the marks are unbalanced or nested;
- an issued test has no range;
- a successful call has no library-kernel submission;
- a library kernel is submitted outside every range after identity.

CPU tests: **8/8**, five of them negative controls (`evidence/dispatch_v3_test.out`). If the runtime prints no `ShaderName` lines on the hardware, the builder refuses and dispatch stays **undetermined**, reported as such.

**Logging changes nothing numerical.** The runtime and library logs are host-side output only. The marker shim makes no HIP call; its sha256 is `e3077bf2…a04a` and it is in the frozen manifest.

## 3. Safety (owner §1 conditions; Q1 authorization §1)

`scripts/safety_strace_v3.py` runs the real harness `c402a454…`, the real identity shim with real GEMMul8, the q1-v3 environment and the marker shim, all under `strace -f` in the GPU-less sandbox. Result: **14/14** (`evidence/safety_strace_v3.out`).
- No device-node attempt occurs before the identity checks complete.
- When the pre-checks pass, the first attempt follows the last check, and none succeeds.
- The marker shim was loaded in every case.

## 4. Profiler confinement (owner §2: "whether the profiler can be restricted reliably to the allocated PCI device before any driver connection occurs")

**Finding (Q1, `Q1/SAFETY-VERIFICATION-2.md`):** the profiler's tool constructor opens every DRM render node before `main()`, and `ROCR_VISIBLE_DEVICES` does not limit it.

**Restriction mechanism, verified on the target without opening any device** (`evidence/target-namespace-check.txt`):
- bubblewrap 0.11.1 under the shipped AppArmor `bwrap`/`unpriv_bwrap` profiles creates a mount namespace in which only `/dev/kfd` and the allocated card's `renderD129` exist. `renderD128`, the operational card, is absent.
- That namespace exists before the profiled process starts, so no DRM connection to another card is possible from inside it.

**Reasoning (not verified on hardware):** KFD per-GPU binding (`ACQUIRE_VM`) requires that GPU's DRM file descriptor. Without `renderD128`, no KFD virtual-memory context can be created on <other-gpu-pci> from inside the namespace.

**Unverified:**
1. That the profiler and runtime work inside the confined namespace (the render node shows `nobody:nogroup` ownership; access still depends on the real supplementary groups).
2. The profiler's own behaviour when a topology node has no render node. In the sandbox it tolerated absent nodes.
3. The pre-`main()` render-node open of the **allocated** card still precedes Atlas's in-process identity checks. Only the preflight's sysfs checks precede it.

**This is a proposal for a later owner decision; q1-v3 does not use the profiler.**

## 5. Run form (q1-v3)

**Runs:** three plain runs (`ROCBLAS_USE_HIPBLASLT` = unset, 1, 0), using the unchanged harness `c402a454…`, the unchanged suite `1d140a16…` and the unchanged identity rules. The launcher refuses `traced`.

**Post-run, on the research host:**
1. Verify `SHA256SUMS`.
2. Run frozen evaluator v2 (`621d946a…`).
3. Run `build_dispatch_record_v3.py <run> kernel_isa.json` per run, after `kernel_isa.py` has run on the kernel names the runs recorded.
4. Compare R with P per test. A mismatch is a finding, not a failure.

**Stop rules as Amendment 3:**
- An identity rejection stops the session; so do any non-zero exit and a changed cap.
- A failed post-run exclusivity or cap check invalidates the session.
- A FAIL is a result.
- `rocblaslt error` lines in the stderr of a hipBLASLt-enabled run make the backend attribution for that run **invalid** and must be reported. They are not bypassed.

## 6. Integrity

- **Preserved byte-identical:** Q0B; q1-v1; q1-v2 (including its results); all frozen manifests; evaluator v1 and v2; Amendments 1–3.
- **Hash of this file:** `PROTOCOL-AMENDMENT-4.sha256`.
