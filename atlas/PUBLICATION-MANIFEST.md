# Publication manifest

**Release candidate 2** (`atlas/`) for the public repository `research-archive`. Changes from RC1: `CHANGES-RC2.md`. **Status:** awaiting the project owner's approval; not committed, not pushed.
**Files:** 503 (including this manifest and `manifests/SHA256SUMS`). **Size:** 28.7 MB. **Checksums:** `manifests/SHA256SUMS` (verify with `sha256sum -c manifests/SHA256SUMS` from `atlas/`).

## Proposed repository structure

```
research-archive/
├── README.md            (existing index; add one row for Atlas, proposed text below)
├── LICENSE              (existing, MIT)
├── clockwork/           (existing, unchanged)
└── atlas/
    (top level)                                    16 files     183.2 kB
    code                                            2 files      10.1 kB
    code/a2a                                        4 files      73.6 kB
    code/evaluator                                  4 files     212.2 kB
    code/power                                      2 files       7.6 kB
    code/q1                                        11 files     113.6 kB
    code/trackB                                    18 files     111.9 kB
    code/verifier                                   8 files     101.6 kB
    code/x1                                        21 files     369.0 kB
    evidence/a2a                                    4 files      56.5 kB
    evidence/c-p1                                 133 files    4518.8 kB
    evidence/c-p2                                  66 files      65.3 kB
    evidence/c-p2-refused-attempt                  12 files       7.3 kB
    evidence/power                                  9 files     711.0 kB
    evidence/q1                                    46 files    1059.6 kB
    evidence/q1-history                            97 files    2074.4 kB
    evidence/raw-subset                             6 files   11919.9 kB
    evidence/trackB                                16 files    6578.4 kB
    evidence/verifier-precomputed                   6 files      36.8 kB
    manifests                                       4 files      24.2 kB
    protocol                                       16 files     464.3 kB
```

Proposed index row for the repository README (not applied):

```
| [Atlas](atlas/README.md) | Can persistent INT8 residues replace per-operation reconstruction in exact chained matrix products on RDNA4, and what accuracy guarantees can FP64 emulation give? | **PARTIAL — EXPERIMENTAL CAMPAIGN SUSPENDED.** Track C exactness verified on hardware for tested configurations; up to ≈4.5× faster than the implemented per-step reconstruction baseline (single-session pilot). Track B universal-accuracy hypothesis refuted analytically, **UNVERIFIED** on hardware. Track A **NOT EXECUTED**. Power telemetry **OPEN** (inconclusive); energy provisional. |
```

## Protocol documents

Twelve files in `protocol/` are byte-identical copies of the frozen originals. Four are **sanitized derivatives** with their own hashes; the original hashes are recorded alongside (`manifests/protocol-verbatim.txt`). They are not byte-identical originals. Errors found later are in `ERRATA.md`. Where these documents speak of an "independent" verifier, reviewer or review, that party was a separate AI agent instance (`AI-ASSISTANCE.md`).

## Sanitization

Text files copied from the private evidence had the following replacements applied (`manifests/redaction-log.json` lists every affected file; 104 files):

| Replacement | Occurrences |
|---|---|
| ` (UTC)` | 3 |
| `(1, 256, 1111,` | 1 |
| `(2, 512, 2222,` | 1 |
| `1311768467463790320` | 1 |
| `81985529216486895` | 1 |
| `<gpu-pci>` | 137 |
| `<other-gpu-pci>` | 5 |
| `<redacted-device-uuid-hex>` | 42 |
| `<research-root>` | 7 |
| `<target-home>` | 19 |
| `<target-host>` | 4 |
| `<target>/project-atlas` | 237 |
| `AMD Radeon AI PRO R9700 product page (saved copy)` | 3 |
| `AMD Radeon RX 9070 XT product page (saved copy)` | 1 |
| `For each authorized window, the GPU was allocated exclusively to this project, the allocation was verified by the checks in §3.7, and the GPU was released afterwards` | 1 |
| `GPU-<redacted-device-uuid>` | 113 |
| `Input-package identity: archive sha256` | 1 |
| `No load occurred, so no comparison under load is possible from this window.` | 1 |
| `ROCm GPU architecture specifications (saved copy)` | 1 |
| `ROCm Optimization Guide, RDNA4 dense WMMA builtins (saved copy)` | 5 |
| `T21:10Z` | 1 |
| `This is the time the GPU was allocated exclusively to this project.` | 1 |
| `[E private input-package check]` | 1 |
| `\1 UTC` | 2 |
| `busy 0 % in every sample: no GPU workload occurred during the window.` | 1 |
| `fn` | 43 |
| `kfd_gpu_id=<redacted>` | 19 |

Effects of sanitization:
- **Integrity after sanitization.** Per-run `SHA256SUMS` files and the input hashes recorded in evaluator outputs (for example `evidence/q1/eval/decisions.json`) refer to the **private originals**. In every run folder, the redacted files (typically `command.txt`, `preflight.txt` and `run/q1style.jsonl` or `q1.jsonl`; the full list is in `manifests/redaction-log.json`) therefore fail `sha256sum -c`. Unredacted files pass. `manifests/SHA256SUMS` covers the archive as published.
- Identity records (`run/q1style.jsonl`, sequence 0) are hash-chained. Redacting the device identifiers changes those records, so their `record_hash` no longer recomputes; all later records in each chain are unchanged. The private originals are retained unchanged and verify.
- Scripts that contained absolute paths now contain the placeholders `<research-root>` / `<target>`. `code/reproduce_cpu.sh` maps them for the CPU checks.
- PCI slot addresses are replaced by `<gpu-pci>` / `<other-gpu-pci>`; local timestamps converted to UTC; private reference filenames replaced (RC2). Scientifically relevant identities (hardware model, kernel release, firmware, compiler and library versions and hashes) are retained.

## Files with archive notes

These internal records carry a prepended, clearly marked archive note; the text below each note is unchanged: `evidence/c-p1/analysis/CP1-VERIFIED-RESULTS.md` (corrections; see `REVIEW.md`), `evidence/power/POWER-ASSESSMENT.md`, `evidence/power/DIAGNOSTIC-METHOD-PROPOSAL.md`, `evidence/c-p1/ENERGY-PROVISIONAL.txt`, `evidence/c-p2/ENERGY-PROVISIONAL.txt`. `code/x1/LAUNCHERS.md` explains the two launcher versions.

## Reproduction results for this candidate

- `manifests/reproduce-cpu-run.txt`: `code/reproduce_cpu.sh`, 14/14 PASS.
- `manifests/verify-raw-subset-run.txt`: `code/verify_raw_subset.sh`, 13/13 PASS.

## Excluded material

| Material | Reason |
|---|---|
| Raw device outputs (`*.i192`, about 2.1 GB), **except the published subset** in `evidence/raw-subset/` (about 12 MB of original outputs, compressed losslessly) | Size. Retained privately; every file's SHA-256 is in its run's `SHA256SUMS`. `evidence/raw-subset/README.md` lists what cannot be re-verified publicly. |
| Library debug logs (`hipblaslt.log`, runtime dispatch logs) and kernel instruction dumps | Contain third-party binary detail and host paths; summaries are included (`evidence/q1/dispatch/`) |
| Phase reports Q0–Q1D, owner authorization documents, allocation and restoration logs, deployment manifests | Contain private infrastructure and operational service configuration; summarized in `METHODOLOGY.md` without those details |
| Allocation scripts (`target_alloc.sh`, `target_release.sh`) and the raw read-only host diagnostics of the power investigation | Operational service configuration |
| GEMMul8 source and builds, ROCm SDK and runtime, paper PDFs | Third-party; not redistributed (see `ATTRIBUTION.md`) |
| Track B model scratch files, build directories, caches | Not needed |

## Retention

All private originals (evidence, frozen documents, raw outputs) are retained unchanged by the project owner. This candidate was produced by copying; no source file was modified.
