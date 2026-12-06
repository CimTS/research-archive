# Research Archive

Completed and suspended computational research investigations, preserved with their methodology, evidence, limitations and outstanding questions.

## Purpose

This repository documents investigations that produced useful scientific or engineering findings, including work that may warrant further investigation.

Research is evaluated against explicit hypotheses, measurable outcomes and available evidence. A completed investigation does not necessarily imply a production-ready implementation.

Investigations whose hypotheses did not justify continuation are maintained separately in [failed-research](https://github.com/CimTS/failed-research).

## Research index

| Investigation | Research question | Principal finding | Disposition |
|---|---|---|---|
| [Project Clockwork](clockwork/README.md) | Can LLVM recover aligned GPU output addresses while preserving signed-index semantics? | Stock LLVM already recovers all 64 identified address pairs in tested ordinary Linux release builds. Explicit wrapping matched all five published Windows DLL metrics. | Address investigation complete; independently reviewed by AI. Engineering candidate superseded within tested Linux scope. Windows compilation semantics and True16 dependencies remain open. Physical performance unverified. |
| [Project Atlas](atlas/README.md) | Can persistent INT8 residues improve exact chained matrix arithmetic on RDNA4, and what accuracy guarantees can FP64 emulation provide? | Track C exactness verified for completed configurations. Persistent residues were 1.55–4.54 times faster than the implemented per-step reconstruction baseline in nine converged timing cells on one GPU in a single session. Track B universal-accuracy hypothesis refuted analytically. | Partial; experimental campaign suspended. Timing not independently replicated. Track B unverified on hardware. Track A not executed. Power telemetry inconclusive; energy provisional. |

## Research methodology

Individual investigations document their applicable:

- Research questions and hypotheses.
- Mathematical derivations and prior art.
- Experimental protocols and amendments.
- Baselines, controls and acceptance criteria.
- Measured results and analytical estimates.
- Verification procedures and independent review scope.
- Computational resource consumption.
- Limitations, corrections and outstanding questions.

Measured hardware performance, modeled performance and analytical conclusions are distinguished throughout the archive.

## Understanding research dispositions

| Label | Meaning |
|---|---|
| REAL | Independent review supports the stated finding within its documented scope. |
| COMPLETE | The investigation answered its stated question at the declared evidence level. |
| PARTIAL | Some research objectives were established; others remain incomplete. |
| SUSPENDED | Experimental work has stopped without completing the planned campaign. |
| SUPERSEDED | Existing implementations provide the investigated behavior within the specified scope. |
| NEGATIVE | The tested hypothesis or candidate failed its stated criteria. |
| INCONCLUSIVE | Available evidence does not support a definitive conclusion. |
| OPEN | A material research question remains unanswered. |
| UNVERIFIED | A particular outcome or measurement has not been established. |
| NOT EXECUTED | A planned experiment was not performed. |
| NONE | No production change resulted. |

## Reproduction and evidence integrity

Each investigation provides its own reproduction instructions and evidence manifests.

- [Clockwork reproduction guide](clockwork/REPRODUCE.md)
- [Atlas reproduction guide](atlas/REPRODUCE.md)

Verifying published checksums or recalculating saved results does not constitute independent experimental replication.

### Historical publication integrity

Repository-level documentation may evolve as investigations are added. Historical publication manifests remain unchanged.

| Investigation | Original publication revision |
|---|---|
| [Clockwork](https://github.com/CimTS/research-archive/tree/a179215330a9d511b2a4125550daa5df71eb30a2) | `a179215330a9d511b2a4125550daa5df71eb30a2` |
| [Atlas](https://github.com/CimTS/research-archive/tree/3a405f81521608201fecefa4992ce5c268c142f8) | `3a405f81521608201fecefa4992ce5c268c142f8` |

The original Clockwork payload manifest includes the repository-level README and LICENSE. Both files subsequently changed. Historical verification must therefore use the original publication revision.

The Atlas public manifest is scoped to its investigation directory. Some retained historical run manifests identify private originals rather than sanitized public derivatives.

Future investigation manifests should exclude mutable repository-level documentation.

## Attribution and AI assistance

CimTS provides human research direction, experimental decisions, authorization and responsibility for publication.

AI systems contribute to literature investigation, mathematical analysis, experimental implementation, verification and documentation. Individual investigation records identify their respective contributors and responsibilities.

Independent AI review is not equivalent to external human peer review or independent experimental replication.

- [Clockwork attribution](clockwork/ATTRIBUTION.md)
- [Clockwork review](clockwork/REVIEW.md)
- [Atlas attribution](atlas/ATTRIBUTION.md)
- [Atlas AI assistance](atlas/AI-ASSISTANCE.md)
- [Atlas review](atlas/REVIEW.md)

## Licensing

The repository contains an [MIT license](LICENSE). Individual research materials retain their explicitly documented licensing scopes.

- [Clockwork original scripts and fixtures](clockwork/fixtures/CLOCKWORK-LICENSE.txt)
- [Atlas original research materials](atlas/ATLAS-LICENSE.txt)

Third-party publications, software, source excerpts and other credited materials retain their respective terms.

## Related research

- [Research Archive](https://github.com/CimTS/research-archive) — completed and suspended investigations.
- [Failed Research](https://github.com/CimTS/failed-research) — negative findings, rejected hypotheses and candidates that did not justify further implementation.
