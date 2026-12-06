# Actual computational expenditure

Figures come from launcher start and end records and from the tools' own timing output. Items that were not metered are marked as such, and no estimate is given in their place.

## GPU (one AMD Radeon AI PRO R9700 on the target host)

**Launcher-recorded wall time of GPU program runs.** This is the process wall time, including identity checks, idle and energy windows, and host-side work.

| Phase | Runs | Wall time | Notes |
|---|---|---|---|
| Q1 (qualification, q1-v2) | 3 | 108 s | Diagnostic runs, not performance |
| Q1C (q1-v3) | 3 | 111 s | same |
| Q1D (q1-v4) | 3 | 111 s | same |
| X1 C-P2, first session | 1 attempt | 2 s process wall time; no device access | Refused at the identity check, before any device access (builder defect, fixed) |
| X1 C-P2 | 3 | 10 s | TL c = 8, TL c = 20, W c = 8 |
| X1 C-P1, completed | 5 | 5,437 s | 584 + 888 + 831 + 816 + 2,318 s |
| X1 C-P1, void | 1 | 837 s | Terminated (exit status 143) |
| **Total** | **18 runs + 1 refused attempt** | **6,616 s ≈ 1.84 h** | |

**Exclusive device allocation.** This is the time the GPU was allocated exclusively to this project.

| Phase | Window |
|---|---|
| Q1 | ≈ 3 min |
| Q1C | ≈ 3 min |
| Q1D | ≈ 3 min |
| X1 | ≈ 11 h 58 min |

Of the X1 window, about 10 h 8 min was idle: from the termination of the active block, through the read-only power investigation, to the release.

**Energy.** Device energy is not reported as a result. The only source is the on-board telemetry, whose reliability is unresolved; all energy figures in `evidence/` are **PROVISIONAL**. During C-P1 load phases the telemetry's mean was 209.4–209.9 W.

**Passive observation.** A 20-minute read-only telemetry observation after the release issued no GPU work.

## CPU

**Research host:**

| Item | Recorded cost |
|---|---|
| Builds: pinned GEMMul8 variants (Q0B) | 3,367.5 CPU-s (≈ 56 CPU-min), 425 s wall |
| Verifier self-test, including n = 1024 performance checks | 185 s wall |
| C-P2 verification (6 runs) | 161 s wall, verifier-reported |
| C-P1 verification (12 run-arms, plus 2 exhaustive n = 4096 final-output checks) | 22 s + 62 s wall, verifier-reported |
| X1 builds, unit tests (10,446 vectors), sandbox safety tests, Track B model and review computations, timing recomputation, power analyses | **Not metered.** Individually short; one recorded Track B check took 10.4 CPU-s. |

**Target host:** launcher-side sampling and the passive observation only. Not separately metered.

The optimized Track B accuracy campaign projected **2.95–3.41 CPU-h** (`protocol/TRACKB-FEASIBILITY-REPORT.md`). It was **never run**: no calibration was authorized.

## Storage

| Item | Size |
|---|---|
| Pinned ROCm 10.2 SDK, extracted on the research host | 8.9 GB |
| GEMMul8 builds and staged runtime | about 1.5 GB each |
| Runtime deployed on the target host | 1.56 GB |
| X1 raw device outputs, retained privately (subset in `evidence/raw-subset/`) | about 2.1 GB |
| This release candidate | about 30 MB on disk, including the 12 MB raw-output subset |

## Monetary and external resources

- No purchases, paid APIs or cloud services.
- All software is publicly available. ROCm came from the vendor's signed package repository; GEMMul8 from its public repository.
- AI model usage (see `AI-ASSISTANCE.md`) is not metered here.
