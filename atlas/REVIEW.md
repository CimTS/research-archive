# Pre-publication review (AI-based)

**Reviewer:** a separate Claude agent instance. It had not seen the work before, and its brief was read-only: it could read the release candidate and the private originals, run CPU-only checks, and make no changes.
**Date:** 2026-12-06.
**Nature:** this is an **AI-based internal review. It is not external academic peer review.** The reviewer shares a model family with the builder (`AI-ASSISTANCE.md`).

**Scope of the brief:**
- scientific claims and evidence classes;
- recomputation of the key numbers;
- baseline fairness;
- the statistical method;
- the reproduction instructions, including a full run of `code/reproduce_cpu.sh`;
- attribution and licensing;
- publication safety.

## Verdict on release candidate 1, and status after fixes

- **Verdict on rc1: NOT READY.** One blocking finding, four major ones.
- **After the fixes below:** every BLOCKING, MAJOR and MINOR finding was addressed in this candidate. The NOTE items marked **owner decision** remain open.
- **The fixed candidate was not re-reviewed by the reviewer.** The builder re-ran the privacy scan and the CPU reproduction.

## Findings and disposition

| # | Severity | Finding | Disposition |
|---|---|---|---|
| 1 | **BLOCKING** | A test fixture (`code/q1/scripts/safety_strace_v4.py`) contained the real KFD unique IDs of the host's two GPUs in **decimal** form. Only the `GPU-<hex>` form had been redacted. | **Fixed.** Replaced with synthetic values. Redaction rules were extended to the decimal and bare-hex forms of both IDs, and the whole candidate was re-scanned for all forms. |
| 2 | MAJOR | Verification coverage was overstated. Counts such as "33.5 M entries per arm" were the verifier's exact recomputation, not entries compared against device output. At n = 4096, C1 intermediates exist only for 16 seeded rows, and C2 is compared on its final output only. | **Fixed** in `README.md`, `REPORT.md` §5.1–5.2, `CLAIMS-LEDGER.md` (C1, C6), `METHODOLOGY.md` §3.3, and an archive note on `CP1-VERIFIED-RESULTS.md`. Compared counts are now stated per arm. |
| 3 | MAJOR | Timing and platform qualification were labelled "independently verified physical result", but their decision code and the recomputation were written by the builder. | **Fixed.** New class **PHYSICAL MEASUREMENT, BUILDER-CHECKED** (`REPORT.md` §2, §4, §5.3; README; ledger class MEAS). The independence wording is restricted to the exactness verifier and the Track B model, and `AI-ASSISTANCE.md` now states what was not independently checked. |
| 4 | MAJOR | An archived internal record (`evidence/c-p1/analysis/CP1-VERIFIED-RESULTS.md`) stated that the timing ratios were valid regardless of power behaviour, and used the excluded cell interpretively. | **Fixed** by a prepended archive note that withdraws the statement and points to `REPORT.md` §5.3 and `METHODOLOGY.md` §3.5. The record below the note is unchanged. |
| 5 | MAJOR | `REVIEW.md` was referenced but missing. | **Fixed:** this file. |
| 6 | MINOR | Per-run `SHA256SUMS` and evaluator input hashes fail on sanitized files, and this was not disclosed. | **Fixed:** disclosed in `PUBLICATION-MANIFEST.md` §Sanitization. |
| 7 | MINOR | The archived launcher was the x1-v3 version, not the x1-v2 launcher that ran the published runs. | **Fixed:** `code/x1/launcher-x1-v2/` added (`4edc9d00…`, matching `freeze.json`), with `code/x1/LAUNCHERS.md`. |
| 8 | MINOR | The `addendum1_checks.py` command in `REPRODUCE.md` lacked its argument, and the verifier tools write `out/` inside the archive. | **Fixed** in `REPRODUCE.md`. |
| 9 | MINOR | Broken or private-layout references in archived records (ENERGY-PROVISIONAL files, POWER-ASSESSMENT, CP1-VERIFIED-RESULTS). | **Fixed** by archive notes. |
| 10 | MINOR | "Three-way agreement" held only for the status in the non-converged cell; the online record has no interval or median. | **Fixed** in `METHODOLOGY.md` §3.2, §5.4 and `REPORT.md` §5.3. |
| 11 | MINOR | The excluded cell appeared unflagged in the descriptive timing table. | **Fixed:** replaced by the converged cold-operand times, labelled. |
| 12 | MINOR | The statistical description was incomplete: B doubles on restart; the family-wise level is per cell, not across cells; the i.i.d. assumption. | **Fixed:** note under the timing table in `REPORT.md` §5.3; `METHODOLOGY.md` §3.4. The restart rule fired in 14 of the 23 schedules run; the reviewer's "24" was off by one. |
| 13 | MINOR | The baseline description was incomplete: C1 does a superset of C2's per-step work, so the direction holds by construction; "representative" was unsupported; cost factors were unstated. | **Fixed** in `REPORT.md` §3.1 and §5.3, README, and ledger C11. |
| 14 | MINOR | Negative-control wording implied the method detects the out-of-range result; it is the verifier that flags it. | **Fixed** in README and `REPORT.md` §5.1 and §7. |
| 15 | MINOR | The WMMA claim was broader than the evidence, which covers the qualification shapes only. | **Fixed** in README, `REPORT.md` §4 and ledger L2. |
| 16 | MINOR | Attribution gaps: citations requested by the GEMMul8 README; arXiv:2602.02549; README qualifier on Track B. | **Fixed** in `ATTRIBUTION.md` (requested citations added) and README. The arXiv:2602.02549 identifier is noted as not re-checked against a saved copy. |
| 17 | MINOR | Proposed index row labelled Track A "UNVERIFIED". | **Fixed:** "NOT EXECUTED". |
| 18 | NOTE | Resource figures: package size; C-P1 verification time; the refused attempt's 2 s. | **Fixed** in `RESOURCES.md` and ledger R1. |
| 19 | NOTE | Rounding of one descriptive time (6.755 ms). | **Fixed.** |
| 20 | NOTE | Low-sensitivity disclosures: local-time offsets in some timestamps; the kernel release string; text revealing that the tested card normally serves another workload and that the host has a second GPU; a private reference-file name in the A2A documents; the PCI bus address. | **Owner decision**, left as is in RC1. **Resolved in RC2** by the owner's privacy ruling: device addresses replaced, timestamps converted to UTC, private reference filenames replaced, operational wording removed; the kernel release is retained as scientifically relevant (`CHANGES-RC2.md`). |
| 21 | NOTE | Power figures: 454 W occurred in the void run (384 W in the completed run), and one 316 W sample occurred at n = 1024. | **Fixed** in README, `REPORT.md` §5.6, `LIMITATIONS.md` §7, `METHODOLOGY.md` §5.5 and ledger P1. |
| 22 | NOTE | The verbatim protocol documents call AI reviewers "independent" without saying they are AI. | **Fixed:** note in `PUBLICATION-MANIFEST.md` §Protocol documents. |
| 23 | NOTE | "Run unmodified" for E-C1 was imprecise: the shim runs frozen lines 632–669 plus the frozen two-line epilogue. | **Fixed** in `REPORT.md` §5.1. |

## What the reviewer checked and found correct

- **Manifest:** `manifests/SHA256SUMS` verified. The CPU reproduction gave **14 of 14 PASS**, identical to `manifests/reproduce-cpu-run.txt`, and the archive was unmodified afterwards.
- **Track B:**
  - The model outputs are byte-identical; the witness inputs match (26/26 hashes); recomputed contract verdicts have 0 mismatches.
  - The positive-control expectation files are byte-identical.
  - The A2A checks pass: 99/99 and 98/98 with the GEMMul8 table, 76/99 and 96/98 without.
- **Timing:** the reviewer's own re-implementation of the frozen rule reproduces every status, median, interval and speedup. The headline is 4.536× [4.531, 4.545]. The non-converged cell is correctly excluded.
- **Verifier verdicts:** all 0 mismatches. TL counts (entries outside I, MIE-applicable entries, peaks of 95 and 191 bits) match. The W representative equals rep(−2⁷⁵). C1 and C2 finals match each other and the online hashes in all 9 runs.
- **Power statistics and GPU-time totals** match the evidence.
- **Citations:** all six arXiv works match the saved abstracts. The GEMMul8 MIT notice is verbatim.
- **Required wording:**
  - the speedup is stated only against the implemented baseline;
  - there are no superiority, general-acceleration or energy claims;
  - final-result and intermediate equivalence are kept apart;
  - the cap is described as thermal protection;
  - energy is PROVISIONAL;
  - AI review is not called peer review.
- **Privacy scan:** after finding 1, no hostnames, usernames, home paths, service names, IP addresses, private email addresses, credentials, copied third-party source or third-party binaries.
