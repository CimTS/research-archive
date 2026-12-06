# Launcher versions

| Folder | sha256 of `atlas-x1-run.sh` | Used for |
|---|---|---|
| `launcher-x1-v2/` | `4edc9d00…` (matches `builder` in `evidence/c-p1/freeze.json` and `evidence/c-p2/freeze.json`) | Every published X1 run (C-P2, C-P1) |
| `launcher/` | `70f0974a…` | x1-v3, prepared for Track A and the Track B witness calls. It adds `atlas_bw` and the GEMMul8 library path. **It was never used for a published run.** |

The preflight script `launcher/atlas-x1-preflight.sh` (`43a439a1…`) is identical in both versions.
