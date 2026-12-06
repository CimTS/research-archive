# Raw device-output subset (original physical outputs)

These five archives hold **original device outputs**, byte for byte as written by the GPU runs. They are compressed losslessly with zstd. Nothing in them was regenerated, substituted or edited.

To show this: every `.i192` file inside an archive has the same SHA-256 as recorded **at run time** in that run's `SHA256SUMS` (`evidence/c-p*/runs/<run>/SHA256SUMS`). The check is part of `code/verify_raw_subset.sh`.

| Archive | Run | Contents (inside `verify-<arm>/`) | Supports external re-verification of |
|---|---|---|---|
| `G-n1024-d8-c20-C2.tar.zst` (9.0 MB) | C-P1, n = 1024, d = 8, c = 20, the strongest observed speedup | `final.i192` (25.2 MB uncompressed), `params.json`, `rows.txt` | Exactness of the C2 final output, every entry. The C1 final has the identical original hash (`run/verify-C1/final.i192` in the run's `SHA256SUMS`), so it is the same bytes. |
| `TL-c8-C2.tar.zst` (1.4 MB) | C-P2, certified cancellation chain, c = 8, d = 16 | `final.i192`, `params.json`, `rows.txt` | Exactness of the final output (both arms, through identical hashes), and the TL certificate (re-run by the verifier) |
| `TL-c20-C2.tar.zst` (1.4 MB) | C-P2, certified cancellation chain, c = 20, d = 34 | as above | as above |
| `W-c8-C1.tar.zst` (9 KB) | C-P2, certified negative control, c = 8, d = 4, C1 arm | `final.i192`, `step_1..3.i192`, `params.json`, `rows.txt` | The complete control: the final is flagged as not the true value, every entry equals the precomputed representative, and every C1 intermediate is checked (MIE, DRE) |
| `W-c8-C2.tar.zst` (2.4 KB) | same, C2 arm | `final.i192`, `params.json`, `rows.txt` | The complete control for C2 |

**Format.**
- Each `.i192` file is a row-major n × n matrix of int192 values: 3 little-endian 64-bit limbs, two's complement, value = l0 + l1·2⁶⁴ + l2·2¹²⁸ with l2 signed (`protocol/X1-SPEC.md` §0, §3).
- `params.json` gives (class, n, d, c, arm, seed, k). `rows.txt` lists the seeded rows R16.
- The inputs are not stored. The verifier regenerates them exactly from the counter-based generator (`code/verifier/gen.py`, `protocol/X1-SPEC.md` §1), together with the exact expected values.

**Verify:**

```bash
bash code/verify_raw_subset.sh    # from the archive root; needs zstd, tar, python3 + numpy; CPU only
```

The archived result is in `manifests/verify-raw-subset-run.txt`.

## What the public package alone can NOT re-verify

The full raw output (about 2.1 GB) is retained privately; its hashes are in each run's `SHA256SUMS`. The following verdicts therefore rest on the archived verifier outputs (`evidence/c-p*/verify/*.json`) and cannot be re-derived from public data:

- **C1 materialized intermediates of the certified cancellation chains.** This includes the steps whose true values exceed the residue interval (up to 191 bits). Compressed, they are about 44 MB at c = 8, and an estimated several hundred MB at c = 20 (one step alone is 22 MB).
- **C1 intermediates of every G point.** This includes the strongest speedup point (7 steps, about 37 MB compressed).
- **Final outputs of the other C-P1 points:** (1024, 2, 8), (1024, 2, 20), (1024, 8, 11), (4096, 2, 8), and the void block (4096, 2, 20).
- **The platform-qualification outputs** (Q1).
- **Timing:** only the per-block statistics and unit-time medians were recorded. The timing decisions can be recomputed (`code/reproduce_cpu.sh`), but individual unit timings cannot be re-examined.
- **Energy:** derives from unresolved telemetry and stays PROVISIONAL.
