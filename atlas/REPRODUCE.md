# Reproduction instructions

There are three levels. Only Level 1 can be completed with this archive alone.

| Level | What it reproduces | Needs |
|---|---|---|
| 1. CPU analyses | Every certificate, plan, frozen statistical decision, frozen E-C1 decision, Track B model prediction and witness freeze, and every power-telemetry statistic in the archive, compared against the archived files | bash, Python ≥ 3.10 with numpy |
| 2. Builds | The device programs, from source | The pinned ROCm 10.2 SDK and GEMMul8 at `d8d39012` (not redistributed) |
| 3. Device runs | New runs of the pre-registered configurations | An AMD gfx1201 GPU allocated exclusively, plus Level 2 |

## Level 1: CPU-only (no GPU, no network)

From the `atlas/` folder:

```bash
bash code/reproduce_cpu.sh
```

- **Output location.** The script works in a fresh temporary directory and does not modify the archive.
- **Paths.** Several tools were executed inside a private directory layout, and their absolute paths were redacted to the placeholder `<research-root>`. The script rebuilds an equivalent layout in the temporary directory and points the placeholder at it, in working copies only.
- **Comparison.** Each result is compared with the archived file. Only these run-dependent fields are ignored: `cpu_wall_s`, `script_sha256` (the working copy differs by the path placeholder), `frozen_at`, `authorization_sha256` (the authorization text is withheld) and `reference_model_files` (checked separately against the review's `SHA256SUMS`). Everything else, including every input and output hash, must be equal.
- **Expected result:** every line reads `PASS`, and the last line is `ALL CPU REPRODUCTION CHECKS PASSED`.
- **Duration:** about 2–3 minutes on a 16-core desktop CPU.
- **Archived reference run:** `manifests/reproduce-cpu-run.txt`.

| Check | Reproduces |
|---|---|
| Generator known answers | `evidence/verifier-precomputed/kat.json` (counter-based input generator, input digests) |
| TL certificates (c = 8, 20), G plan, W expectation | `evidence/verifier-precomputed/*.json` (Track C admission) |
| Verifier self-test | Unit tests, synthetic run directories, and negative controls: flipped bits, off-by-P_c values, wrong limb signs, swapped rows, wrong k |
| Timing decisions | `evidence/c-p1/analysis/timing-recompute.json`: frozen evaluator = independent implementation = online record |
| E-C1 | `evidence/c-p2/eval/E-C1-frozen.json` (frozen evaluator source executed verbatim) |
| Track B review integrity | The model and outputs match the review's own `SHA256SUMS` |
| Track B model predictions | `evidence/trackB/review-outputs/out_predict_hw.txt`, byte for byte |
| Track B witness freeze | `evidence/trackB/witness/WITNESS-FREEZE.json`: inputs, predicted bits and shifts, exact contract verdicts. The project owner's authorization text is withheld, so its hash in the freeze cannot be re-derived. |
| Power telemetry statistics | `evidence/power/power-analysis.json`, `evidence/power/window-bound.json` |
| Element-arithmetic test vectors | `code/x1/tests/vectors.txt` |

**Additional checks run by hand** (see `MATH.md` §8 and `TRACK-B.md`):
- `python3 -I code/a2a/atlas_bounds_check.py [GEMMul8/src/oz2/common/table.hpp]` and `python3 -I code/a2a/addendum1_checks.py protocol/A2A-report.md [table.hpp]` reproduce `evidence/a2a/*.out`. `addendum1_checks.py` checks the hash of the **private original** A2A report (check T0). Against the sanitized public copy, that identity check and two quoted-line checks therefore differ by design.The GEMMul8-table checks run only if you pass `table.hpp` from a GEMMul8 checkout at revision `d8d39012`: 99/99 and 98/98 checks with it, 76/99 and 96/98 without.
- Run the verifier tools from a copy of `code/verifier/`, or pass `--outdir`. By default they write an `out/` folder next to themselves, which would modify the archive.
- `python3 -I code/verifier/selftest.py --perf` adds the n = 1024, c = 20 performance check (≈ 3 min).

**Level 1b: re-verifying the published raw-output subset.**

```bash
bash code/verify_raw_subset.sh
```

- It decompresses the original device outputs in `evidence/raw-subset/` and checks each file against its run-time hash.
- It runs the independent verifier on them and compares every verdict with the archive. It also confirms that the C1 and C2 final outputs have identical original hashes.
- Expected: `ALL RAW-SUBSET CHECKS PASSED`, as in `manifests/verify-raw-subset-run.txt`.
- Needs `zstd` and `tar` in addition to Python and numpy.

**Not reproducible from this archive: the rest of the raw device outputs.**
- The raw device outputs (`final.i192`, `step_*.i192`, `steprows_*.i192`; about 2.1 GB) are not included. Their SHA-256 hashes are in each run's `SHA256SUMS`.
- With those files placed in a run's `run/verify-C1` or `run/verify-C2` folder (the published subset shows the layout), `python3 -I code/verifier/verify_c.py <run>/run/verify-<arm> out.json` recomputes the verdicts in `evidence/c-p1/verify/` and `evidence/c-p2/verify/`.

## Level 2: builds

**Inputs:**
- **ROCm 10.2.0**, the HIP SDK for Linux (compiler, HIP runtime, hipBLAS, hipBLASLt, rocBLAS). This project used the vendor's GPG-signed package repository and extracted the packages without running maintainer scripts. The library hashes recorded in every run (`run/q1style.jsonl`, `loaded_libraries`) identify the exact binaries used.
- **GEMMul8** at revision `d8d39012` from <https://github.com/RIKEN-RCCS/GEMMul8>, built for `gfx1201` with its HIP back end. It is needed only for the Track B witness program.

**Build** (`code/x1/scripts/build.sh`, executed as is):
- The script expects the layout `$HOME/Project-Atlas/{X1,Q0B}`; adjust the variables `Q`, `R`, `G8` and `G8L` at its top.
- It compiles with `clang++ -x hip --offload-arch=gfx1201 -O3 -std=c++17` and links `hipblas` and `amdhip64`, plus `gemmul8` for `atlas_bw`.
- Builds were run inside a sandbox without GPU device nodes or network (`code/x1/scripts/sandbox.sh`, bubblewrap).

**After building:**
- Compare the binary hashes with `evidence/c-p1/freeze.json` (`builder`). Builds were reproducible on the project's toolchain; a different compiler build will give different hashes.
- Run the CPU unit tests of the element arithmetic: `build/cpu/cpu_unit code/x1/tests/vectors.txt`, with `LD_LIBRARY_PATH` pointing at the SDK `lib/`. Expected: 10,446 of 10,446 pass.

## Level 3: device runs

> **Do not run these on a GPU that serves other workloads.** The programs check the device's identity and that it is used exclusively, and they refuse otherwise.

**Pre-run conditions:**
- An AMD gfx1201 GPU (this project: Radeon AI PRO R9700, 32 GB), allocated exclusively to the run, with no other process on it.
- The launcher (`code/x1/launcher/atlas-x1-run.sh`) does the following:
  - refuses unless `ATLAS_GPU_EXECUTION_AUTHORIZED=yes` is set and an allocation file names the device's PCI address;
  - runs a preflight: device identity, power cap, busy state, other compute processes, free disk;
  - starts a ~0.12 s sysfs telemetry sampler;
  - executes the program with a clean environment;
  - writes `SHA256SUMS`.
- The programs themselves repeat the identity and exclusivity checks before any device access.
- **The original runs used a 210 W power cap.** It was set as a thermal-protection measure, and the programs refuse if the cap changes during a run. Results at other caps are not comparable.

**Command forms** (as executed; `run_cp1.sh` and `run_ap.sh` show the sequences):

```
atlas_c  --mode pilot --class G --n <n> --d <d> --c <c> --energy --expect-pci <addr> --backend-setting unset --out-dir <dir>
atlas_c_instr --mode phase --class G --n <n> --d <d> --c <c> ...
atlas_a  --mode pilot --w <16|32> --n <1024|8192> --energy ...
atlas_bw --mode witness ...
```

- `--energy` adds idle and energy windows. Energy is not an input to any frozen decision; with the power telemetry unresolved, omitting it is reasonable.

**Afterwards:**
1. Verify with `code/verifier/verify_c.py` or `verify_a.py`.
2. Assemble with `code/x1/scripts/assemble_pilots.py`.
3. Evaluate with the frozen evaluator through `code/x1/scripts/eval_c_shim.py`.
4. For Track B, compare with `code/trackB/witness-tools/compare.py evidence/trackB/witness/WITNESS-FREEZE.json <run dir> <out.json>`.

The pre-registered but unexecuted configurations are listed in `OUTSTANDING.md`.
