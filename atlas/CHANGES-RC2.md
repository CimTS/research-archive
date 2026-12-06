# Change ledger: release candidate 1 → release candidate 2

**Basis:** the project owner's final publication-preparation ruling (2026-12-06), and the RC1 review (`REVIEW.md`).

**Unchanged:** RC1's scientific content and its interpretation:
- the 4.54× observed speedup is still stated as a single-session pilot result against the implemented reconstruct-and-reconvert baseline;
- exactness is still independently AI-verified, and timing still builder-checked;
- there are still no claims of replication, superiority, energy savings or peer review.

| Area | Change |
|---|---|
| Licensing | MIT for original Atlas material, **approved** by the project owner (`ATLAS-LICENSE.txt`). The third-party notices are kept, and `ATTRIBUTION.md` now states that no ownership of third-party intellectual property is claimed. |
| Privacy: device addresses | Every PCI slot address was replaced by `<gpu-pci>` or `<other-gpu-pci>`, in code, evidence and protocol copies. The synthetic topology fixture's location IDs were changed to match. Device unique IDs were already redacted in RC1. |
| Privacy: timestamps | Local-time timestamps were converted to UTC: `evidence/c-p1/driver.log`, `protocol/A2A-report.md`, `protocol/A2A-ADDENDUM-1.md`, `evidence/a2a/addendum1_checks.out`. All other records were already UTC. |
| Privacy: reference filenames | Local filenames of saved public vendor pages were replaced by page titles; the public URLs are listed in `ATTRIBUTION.md`. A private input-package reference was neutralized. |
| Privacy: operational wording | Wording about the GPU's other workload was removed (`METHODOLOGY.md` §6, `RESOURCES.md`, `evidence/power/passive-observation/RESULT.txt`). |
| Retained | Hardware model and specifications, kernel release, firmware version, compiler and library identities and hashes, power cap and operating conditions |
| Protocol documents | Four public copies are now **sanitized derivatives**, not byte-identical originals: `A2A-report.md`, `A2A-ADDENDUM-1.md`, `PROTOCOL-AMENDMENT-1.md`, `PROTOCOL-AMENDMENT-4.md`. Original and derivative hashes are both in `manifests/protocol-verbatim.txt`. The private originals are unchanged. `METHODOLOGY.md`, `ERRATA.md` and `README.md` were updated so they no longer call these copies verbatim. |
| Evidence availability | New `evidence/raw-subset/`: about 12 MB of **original** device outputs, compressed losslessly with zstd. Each file is checked against its run-time hash. New `code/verify_raw_subset.sh` re-verifies them (13/13 PASS, `manifests/verify-raw-subset-run.txt`). `evidence/raw-subset/README.md` gives the format and lists what cannot be re-verified publicly. Updates in `REPORT.md` §3.4, `LIMITATIONS.md` §15, `REPRODUCE.md` (Level 1b) and `CLAIMS-LEDGER.md` (new check type X). |
| Reproduction | `REPRODUCE.md` notes that `addendum1_checks.py` check T0 verifies the private original report's hash, so it differs against the sanitized public copy by design. |
| Review record | `REVIEW.md` finding 20 is marked resolved. |
| Manifest | `manifests/SHA256SUMS`, `manifests/protocol-verbatim.txt`, `manifests/redaction-log.json` (RC2 sanitization entries added) and `PUBLICATION-MANIFEST.md` were regenerated. |

A final review of this exact candidate is recorded **outside** the candidate, so that the candidate under review stays immutable. If the review requires changes, they will be listed in a new change ledger and the affected material re-reviewed.
