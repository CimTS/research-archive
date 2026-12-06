# Project Atlas — Protocol Amendment 5 (q1-v4: dispatch capture)

**Amends:** Protocol Amendment 4 (`Q1C/PROTOCOL-AMENDMENT-4.md`, sha256 `27f5b27774e30b36a6c1fd8466711b429c0fb176d7a4f063022720642aaaff16`). Amendment 4 is not modified.
**Date:** 2026-12-06. **Authority:** `Q1D/OWNER-Q1D-AUTHORIZATION.md` §1 (verbatim).
**Results this amendment knows:** the q1-v3 physical results (Q1C, accepted as PARTIAL). It changes no numerical contract, vector, predicate, evaluator, harness binary or identity rule.

## 1. Correction

- **The fault:** the HIP runtime parses `AMD_LOG_MASK` with `atoi`, so the q1-v3 hex value `0x200080` evaluated to 0 and suppressed the kernel-submission log.
- **The change:** q1-v4 sets **`AMD_LOG_MASK=2097280`** (decimal; equals 0x200000 | 0x80), keeping `AMD_LOG_LEVEL=3`.
- **Why this value:** the pinned `libamdhip64` checks `level ≥ 3` and `mask & 0x200000` before printing `ShaderName : %s` (Q1C report §4).
- **Unchanged from q1-v3:** every other launcher line. q1-v3 and its evidence are preserved.

## 2. Dispatch record v4 (replaces the q1-v3 builder for q1-v4 runs)

`scripts/build_dispatch_record_v4.py` (sha256 `a2db2b84…0b95`) joins, for every issued test:

| Link | Source |
|---|---|
| Test | `q1.jsonl` record, hash chain verified |
| Library-selected solution | hipBLASLt trace: `sol-idx` decoded through the pinned gfx1201 solution tables to the kernel symbol (`kernelName`); setting 0: "rocBLAS, no solution identifier logged" |
| Runtime-submitted kernels | HIP runtime `ShaderName` lines inside the test's range: main GEMM kernels and helpers |
| Successful synchronisation | `api_status`, `sync_status` |
| Numerical output | outcome, `output_sha256`, the q1 record hash |
| Code object | `scripts/kernel_isa_v4.py` (sha256 `b44af6f2…4581`): every defining code object examined; file and ELF sha256, address range, instruction-text sha256, instruction classes, excerpts, tool identities |

**Ranges.**
- `atlas:` ranges are test ranges and must be at depth 0.
- Other roctx ranges (rocBLAS emits them under `ROCBLAS_LAYER`) must nest inside a test range and balance. Their kernels belong to the enclosing test.

**Refusal rules (exit 2, nothing written).**
- **R1** broken chain.
- **R2** unbalanced or mis-nested ranges.
- **R3** range order differs from issued-test order.
- **R4** an issued test without a range.
- **R5** a successful call without a main GEMM submission.
- **R6** a library kernel outside every range after identity.
- **R7** a main kernel whose data-type or transpose tokens contradict the path.
- **R8** a main kernel MISSING from, or AMBIGUOUS in, the static table (candidates with differing instruction text).
- **R9** hipBLASLt runs: the selected kernel is not the submitted main kernel, or another main kernel was submitted.
- **R10** hipBLASLt call count differs from issued tests (unset/1), or any hipBLASLt call under setting 0.
- **R11** an unparseable `ShaderName` line.
- **R12** setting 0 submitted a hipBLASLt kernel.

**Validation before physical execution** (`tests/dispatch_v4_validation.py`, `evidence/dispatch_v4_validation.out`): **26/26**.
- **A.** End-to-end positive controls through the real q1-v4 launcher, preflight and environment (synthetic `/sys`). The harness test build, which shares the harness source, runs over the real pinned BLAS stack and a null-HIP stand-in that logs launches in the runtime's format. All three settings pass, with real nested rocBLAS ranges and a real hipBLASLt trace.
- **B.** Existing raw records (q1-v3 physical runs):
  - As recorded, all three are refused under R5, because they contain no runtime submissions.
  - With `ShaderName` lines injected from the library-selected or predicted kernels, all three pass.
- **C.** 14 negative controls, at least one per rule R1–R12 (R2 and R8 two each); each is refused with the expected rule.

**Safety re-check of the q1-v4 environment** (strace, GPU-less sandbox, real binaries and libraries): 14/14 (`evidence/safety_strace_v4.out`).

## 3. Evidence statement for q1-v4

**When the record passes, it establishes for each test:**
- the library-selected solution;
- the runtime-recorded submission of that same kernel;
- successful completion of the stream;
- the numerical result;
- the identity and instruction content of the submitted kernel's code object.

**What it does not establish:** hardware-traced execution (class H; the profiler is deferred by the owner).

**Not performance data:** diagnostic logging runs are never used as performance measurements.

**If capture fails** (the builder refuses on the physical runs): the precise limitation is reported and work **stops for review**. No further correction cycle starts (owner §1).

## 4. Run form

- **Runs:** three plain runs (`ROCBLAS_USE_HIPBLASLT` = unset, 1, 0), using harness `c402a454…`, suite `1d140a16…` and frozen evaluator v2 `621d946a…`.
- **Post-run:**
  1. Run `kernel_isa_v4.py` on **every** kernel name the runs' `ShaderName` lines contain.
  2. Run `build_dispatch_record_v4.py <run> <table> <runtime>/lib/hipblaslt/library/gfx1201` per run.
  3. Apply evaluator v2 to the three `q1.jsonl` files.
- **Stop rules:** as Amendment 4.

## 5. Integrity

- **Preserved:** Amendments 1–4, q1-v1, q1-v2, q1-v3 and all results.
- **Hash of this file:** `PROTOCOL-AMENDMENT-5.sha256`.
