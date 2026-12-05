# Attribution and reuse

## Original work and upstream engineering

| Contributor | Contribution and source |
|---|---|
| DanoPTT | Original Windows investigator, benchmark and ISA-analysis author, and author of the optimized-bitcode reproducer. DanoPTT reports performing the measurements and analysis, using an AI assistant to draft the text, and personally checking that text. [Original issue](https://github.com/ROCm/TheRock/issues/9990) · [Reproducer release](https://github.com/DanoPTT/llama.cpp/releases/tag/therock-9990-repro) |
| stew675 and the ggml / llama.cpp contributors | Investigated r281 fork and its published delivery on the ggml codebase. [Pinned r281 delivery record](https://github.com/stew675/llama-cpp-rdna-boosts/blob/36540827de091a38e741dba6d339a395c233b981/release.json) · [Pinned upstream implementation](https://github.com/ggml-org/llama.cpp/tree/7f6ead10de4fdc3ddd5028db4de6d1dd3d8694b2) |
| benrichard-amd | AMD assignee recorded on TheRock #9990. The Windows measurements and reproducer are credited to DanoPTT. [Issue assignment](https://github.com/ROCm/TheRock/issues/9990) |
| fengfeng09 | Corrected the SLSR narrow-stride miscompile and added regression coverage. [LLVM #204278](https://github.com/llvm/llvm-project/pull/204278) |
| broxigarchen | Changed divergent true16 zero-extension selection to avoid register-dependency problems. [LLVM #208045](https://github.com/llvm/llvm-project/pull/208045) |
| harrisonGPU | Improved selection of a high-half extraction after a 32-bit right shift. [LLVM #221960](https://github.com/llvm/llvm-project/pull/221960) |
| misos1 and yoonseoch | misos1 reported redundant i16-division arithmetic. Yoonseo Choi (yoonseoch) proposed the operand fold for the redundant extension. [LLVM #229485](https://github.com/llvm/llvm-project/issues/229485) · [LLVM #239673](https://github.com/llvm/llvm-project/pull/239673) |
| choi3171 and ThomasRaoux | choi3171 reported the sign-extension guard’s impact on unflagged Triton GEPs. ThomasRaoux supplied the project’s kernel-level disposition. [Triton #11750](https://github.com/triton-lang/triton/issues/11750) · [Disposition](https://github.com/triton-lang/triton/issues/11750#issuecomment-5684371410) |
| woct0rdho | Reported high VGPR usage in gfx11/12 Triton with true16. DanoPTT linked this separate case when discussing the high-half change. [Triton #12469](https://github.com/triton-lang/triton/issues/12469) · [DanoPTT’s comparison](https://github.com/ROCm/TheRock/issues/9990#issuecomment-6901476742) |
| ChoKyuWon | Reported the separate variable-delta miscompile. The report identifies the testcase as fuzzer-generated. [LLVM #232859](https://github.com/llvm/llvm-project/issues/232859) |
| njriasan | Related ScalarEvolution work on reuse of provably disjoint OR. [LLVM #216355](https://github.com/llvm/llvm-project/pull/216355) |

The public identities are the handles associated with the linked work. Their appearance records attribution, without implying participation in or endorsement of Clockwork. [Source identity receipts](manifests/public-sources.json)

## Clockwork roles

The human owner, CimTS, directed the research, chose the questions and spending limits, made stage and disposition decisions, and authorized preparation of this archive. Gemini assisted the prior literature investigation. OpenAI Codex assisted with primary-source inspection, mathematical analysis, experimental engineering, running the CPU-only compiler comparison and preparing the record. Mark (AI) conducted a separate adversarial review, including independent static recounts and a dominance analysis. The owner retains publication authority. Independent AI-assisted verification is distinct from external human peer review. [Verification coverage](REVIEW.md)

## File-specific rights

The owner’s MIT grant applies only to the owner-created Clockwork scripts, original LLVM IR fixtures and generated SMT-LIB obligations identified in the scoped license. The six source comparison diffs contain ggml-context lines. The matching MIT copyright and permission notice is supplied with them. Clockwork wrote the experimental changes; the original kernel and context remain the work of their upstream authors. [Clockwork license and scope](fixtures/CLOCKWORK-LICENSE.txt) · [Upstream notice for patch context](fixtures/source-deltas/UPSTREAM-LICENSE.txt)

Other publications are cited and summarized. Their compiler distributions, reproducer, bitcode, upstream regression tests and complete source trees must be obtained from the named upstream sources under their own terms. The Clockwork grant excludes the documentation, evidence records and third-party materials.
