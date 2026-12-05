# Clockwork

DanoPTT reported slower Windows GPU inference after a ROCm compiler change. Clockwork reproduced the published backend instruction counts on Linux and traced two changes to existing LLVM work. Under the investigated gfx1201 launch contract, stock LLVM recovered 64 aligned output-address pairs in the historical bitcode. Ordinary Linux source builds already shared all 64. With explicit signed wrapping, the Linux baseline shared none and matched all five published Windows DLL metrics. The original Windows flags and the effect on GPU time remain open.

Clockwork’s contribution is the matched Linux compiler comparison, the separation of 64 provable address pairs from 72 runtime-strided cases, and the source-level check of where the optimization already exists. The Windows benchmark and reproducer are DanoPTT’s work. [Original report](https://github.com/ROCm/TheRock/issues/9990)

| Dimension | Disposition |
|---|---|
| Scientific validity | **REAL** — independently reviewed |
| Address-optimization investigation | **COMPLETE** |
| Engineering candidate | **SUPERSEDED** for tested Linux non-wrapping release builds |
| Windows/wrapping arithmetic investigation | **OPEN** |
| True16 dependency investigation | **OPEN** |
| Physical performance | **UNVERIFIED** |
| Production changes | **NONE** |

Read the [scientific report](REPORT.md), [proof](PROOF.md) and [limitations](LIMITATIONS.md). The [independent review](REVIEW.md) separates recounts from builder-reported results. The [reproduction guide](REPRODUCE.md), [resource ledger](RESOURCES.md), [attribution](ATTRIBUTION.md) and [publication manifest](PUBLICATION-MANIFEST.md) document how to inspect and reuse the record.
