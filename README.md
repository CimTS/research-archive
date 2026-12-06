# research-archive
Archive projects to eventually return to, or learn from. 

This archive preserves completed investigations, their evidence and the questions they leave open. Each entry identifies the artifact, measurement and scope behind its conclusion.

| Investigation | Question | Disposition |
|---|---|---|
| [Clockwork](clockwork/README.md) | Can stock LLVM recover aligned GPU output addresses while preserving the signed-index contract? | **REAL** independent scientific review. Address investigation **COMPLETE**. Engineering candidate **SUPERSEDED** for tested Linux non-wrapping release builds. Windows/wrapping semantics and True16 dependencies **OPEN**. Physical performance **UNVERIFIED**. |
| [Atlas](atlas/README.md) | Can persistent INT8 residues replace per-operation reconstruction in exact chained matrix products on RDNA4, and what accuracy guarantees can FP64 emulation give? | **PARTIAL — EXPERIMENTAL CAMPAIGN SUSPENDED.** Track C exactness verified on hardware for tested configurations; up to ≈4.5× faster than the implemented per-step reconstruction baseline (single-session pilot). Track B universal-accuracy hypothesis refuted analytically, **UNVERIFIED** on hardware. Track A **NOT EXECUTED**. Power telemetry **OPEN** (inconclusive); energy provisional. |

## How to read a disposition

| Label | Meaning |
|---|---|
| REAL | Independent review supports the stated scientific finding within its scope. The review record identifies what was independently checked. |
| COMPLETE | The investigation answered its stated question at the declared level of evidence. |
| SUPERSEDED | An existing implementation already provides the investigated behavior in the specified configuration. |
| OPEN | The evidence leaves a material question unanswered. |
| UNVERIFIED | The reported work did not establish a particular outcome or measurement. |
| NONE | No production change resulted. |

Evidence checksums, reuse terms and reproduction instructions belong to each entry. The Clockwork owner’s MIT grant covers the [listed original scripts and fixtures](clockwork/fixtures/CLOCKWORK-LICENSE.txt). [Third-party notices and other materials](clockwork/ATTRIBUTION.md) retain their separate terms.
