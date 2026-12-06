# AI assistance and the nature of the verification

This investigation was directed by a human project owner and carried out largely by AI systems. This page states who did what, so that readers can judge how independent each check is.

## Roles

| Party | Role |
|---|---|
| **Project owner (human)** | Posed the research questions; authorized every phase and every hardware step; made protocol decisions; supplied and controlled the hardware; closed the power investigation; approves publication |
| **Google Gemini** | Preliminary literature survey and a first report (A1). Used as supporting research only; several of its numeric claims were corrected (`protocol/A2A-report.md` §1.9, `MATH.md` §6). |
| **OpenAI ChatGPT** | An audit of the preliminary mathematics, whose list of corrections framed the verification phase (A2A) |
| **Anthropic Claude** (Claude Code, Claude Opus 5.5), the **builder** | Source inspection and mathematical verification (A2A); the toolchain work; the qualification harness and the frozen statistical evaluator; all device programs (`code/x1/`, `code/q1/`); run orchestration; the analyses in `code/x1/scripts/` and `code/power/`; the phase reports; most of this archive (README, REPORT, OUTSTANDING, LIMITATIONS, RESOURCES, REPRODUCE, ATTRIBUTION, CLAIMS-LEDGER) |
| **Separate Claude agent instances** ("independent" below) | Each started without the builder's working context and with a written brief: <ul><li>the **X1 independent verifier** (`code/verifier/`), written from the specification alone and never shown the builder's code;</li><li>the **Track B accuracy protocol** draft;</li><li>the **Track B independent review** and its bit-exact model (`code/trackB/review-model/`);</li><li>a public-sources survey of RDNA4 power telemetry (`evidence/power/PUBLIC-SOURCES-RDNA4-PPT.md`);</li><li>the drafts of `MATH.md`, `METHODOLOGY.md` and `TRACK-B.md` for this archive;</li><li>the **pre-publication review** in `REVIEW.md`.</li></ul> |

## What "independent verification" means here

- **The checks are AI-based and internal.**
  - The independent verifier and reviewers are separate AI agent instances with separate briefs. They were not given the code or conclusions they were checking, except where the brief says so.
  - This is **not external academic peer review**, and no human expert outside the project has reviewed these results.
- **Builder and verifier are the same model family.** Systematic misunderstandings shared by that family would not be caught by this separation.
  - The strongest checks are those that do not depend on judgement: exact-integer recomputation of every compared entry, frozen decision code executed unmodified, and byte-identical regeneration (`code/reproduce_cpu.sh`).
- **Specifications were written by the builder** and frozen before execution. An error in a specification could propagate to both builder and verifier.
  - One discrepancy of this kind was caught: the verifier, the planner and the builder disagreed on the TL certificate parameters before any run, and the disagreement was resolved in `protocol/X1-SPEC-RULINGS-1.md`.
- **What was not independently checked.** The platform-qualification harness, the frozen statistical evaluator and the timing-decision recomputation were all written by the builder. Timing and qualification results are therefore pre-registered and recomputed, but **not** independently verified. The timing measurements themselves can be re-examined only from the recorded block statistics.
- **Human checks.** The project owner reviewed reports and made decisions, but did not re-derive the mathematics or re-run the verification.

## Recorded independence claims

| Claim | Basis |
|---|---|
| The verifier never opened the builder's sources | `protocol/VERIFIER.md` §1 (the verifier's own statement); the builder never edited `code/verifier/` |
| The Track B model was written from the GEMMul8 source, not from the protocol scripts | Header of `code/trackB/review-model/g8model.py`; `protocol/TRACKB-INDEPENDENT-REVIEW.md` |
| Frozen decision code was not modified after freezing | SHA-256 of `code/evaluator/atlas_pilot_evaluator_v2.py` (`621d946a…`), recorded in every `freeze.json` before the runs |
