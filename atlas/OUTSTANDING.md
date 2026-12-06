# Outstanding experimental configurations

**Status:** every item below is **NOT EXECUTED**. The experimental campaign is suspended pending the project owner's review.

- **Builds.** The programs that would run these items exist (`code/x1/src/`) and were built from the pinned toolchain.
- **Frozen decision rules.** Statistical decisions: `code/evaluator/atlas_pilot_evaluator_v2.py`. Track B predictions: `evidence/trackB/witness/WITNESS-FREEZE.json`.
- **Seed.** Every configuration uses seed 1 unless stated otherwise.

## Track C (persistent residues)

| # | Configuration | Program and mode | Reason outstanding |
|---|---|---|---|
| C-1 | G, n = 4096, d = 2, c = 20 (c = 20 role) | `atlas_c --mode pilot --class G` | A full rerun is required. The original block was terminated and is VOID. |
| C-2 | G, n = 4096, d = 8, c = 13 (minimum admitted c) | same | Not run |
| C-3 | G, n = 4096, d = 8, c = 20 | same | Not run |
| C-4…C-11 | PHASE runs (instrumented build, ≥ 30 units each), one for each C-P1 point: (1024, 2, 8), (1024, 2, 20), (1024, 8, 11), (1024, 8, 20), (4096, 2, 8), (4096, 2, 20), (4096, 8, 13), (4096, 8, 20) | `atlas_c_instr --mode phase --class G` | Not run. They give C1's reconstruction and conversion share, an input to E-C2. |

**After execution:**
1. Verify each run with `code/verifier/verify_c.py`.
2. Assemble with `code/x1/scripts/assemble_pilots.py`.
3. Evaluate E-C1 and E-C2 with `code/x1/scripts/eval_c_shim.py`, which runs the frozen evaluator source verbatim.

**Reading of the frozen E-C2 logic.** This is a reading, not a decision.
- If any point fails exactness, the result is BLOCKED-EXACTNESS. Otherwise branch (a) is selected when any point's upper bound is below 1.
- All five completed points already have upper bounds below 1.
- So the outstanding runs can change the branch only through an exactness failure or a malformed input. Branch (a) would only license a *proposal* for a larger grid.

**Not in scope until separately established and authorized:** C-P3, the floating-point-style contract R-odd(173) with rescaling.

## Track A (exact integer GEMM)

| # | Configuration | Candidates | Program |
|---|---|---|---|
| A-1 | w = 16, n = K = 1024 | A0 (FP64 GEMM on integer data), A1 (INT8 limbs, offset correction), A2 (c = 6 moduli) | `atlas_a --mode pilot --w 16 --n 1024` |
| A-2 | w = 16, n = K = 8192 | same | `--w 16 --n 8192` |
| A-3 | w = 32, n = K = 1024 | A0 (4 exact FP64 GEMMs on 16-bit halves), A1, A2 (c = 10 moduli) | `--w 32 --n 1024` |
| A-4 | w = 32, n = K = 8192 | same | `--w 32 --n 8192` |

**After execution:**
1. Check exactness with `code/verifier/verify_a.py`: exhaustive at n = 1024; Freivalds with 2 vectors plus 16 rows at n = 8192.
2. Assemble `a_pilot.json`.
3. Decide E-A with the frozen evaluator.

## Track B (FP64 emulation accuracy, GEMMul8 at revision d8d39012)

The authorized device validation consists of **26 calls at m = n = k = 256**, with memory-saving mode off.

| Calls | Configuration |
|---|---|
| 10 | W1(D), N = 20 moduli, D ∈ {21, 22, 23, 29, 30}, each in fast and accurate mode |
| 10 | W1(D), N = 16, D ∈ {6, 7, 8, 14, 15}, fast and accurate |
| 4 | W1(D), N = 12, D ∈ {0, 52}, fast and accurate |
| 2 | Positive control, N = 20, fast and accurate: full 52-bit fractions with row and column exponent spread ≤ 20 |

- **Program:** `atlas_bw --mode witness`.
- **Inputs, predicted output bits, predicted stored shifts, contract verdicts and expected violations:** frozen in `evidence/trackB/witness/WITNESS-FREEZE.json`.
- **Comparison:** `code/trackB/witness-tools/compare.py`, using the decision rule in `protocol/PROTOCOL-AMENDMENT-6.md` §3.

**Not planned, by the project owner's decision:** a calibration campaign (29 + 29 seeds) or any larger Track B grid.

## Replication (outside this campaign's scope)

1. A second independent session for each pilot point, including cold-process (fresh process per measurement) timing.
2. A second device of the same model.
3. One repeat of the 26 Track B witness calls, to confirm bit-exact determinism.
4. Any energy result requires first resolving the power-telemetry question (see `LIMITATIONS.md`). That investigation is closed as INCONCLUSIVE, and no equipment or diagnostic replay is authorized.

## Minimum work to complete each track at pilot scope

| Track | Minimum work | GPU time |
|---|---|---|
| C | Items C-1 to C-11, then verification, assembly and the frozen E-C1/E-C2 evaluation | **Estimate:** 2.5–4 GPU-hours with energy windows, less without. Energy is not an input to any frozen decision. The comparable completed point took 39 min. |
| A | A-1 to A-4, then verification and the frozen E-A evaluation | Not yet measured. The n = 8192 runs dominate. |
| B | The 26 witness calls, the comparison, classification of any deviation, and a disposition | Under 1 s of GPU computation; minutes in total |
