# Attribution, third-party material and licensing

## Prior work this investigation builds on

This project is **complementary** to the published research below. It does not claim the residue-arithmetic emulation technique, the GEMMul8 implementation, or the idea of keeping operands in residue form across chained products.

| Work | Role in this project |
|---|---|
| K. Ozaki, Y. Uchino, T. Imamura, *Ozaki Scheme II: A GEMM-oriented emulation of floating-point matrix multiplication using an integer modular technique*, arXiv:2504.08009 (2025) | The established technique: INT8 products over coprime moduli, with Chinese-remainder reconstruction |
| RIKEN R-CCS, **GEMMul8**, <https://github.com/RIKEN-RCCS/GEMMul8>, MIT licence; revision `d8d39012` inspected and built | Reference implementation. Its INT8 moduli table and ordering are the basis used here. It is the subject of the Track B accuracy analysis. |
| X. Ren, *You Only Convert Twice: Ozaki Scheme II for Chained Tensor Mode Products*, arXiv:2610.05059 (2026) | Persistent residue chains with rescaling and base extension (floating point, NVIDIA). Track C tests the exact-integer core of the same persistence idea on RDNA4. |
| Y. Uchino, K. Ozaki, T. Imamura, *Double-Precision Matrix Multiplication Emulation via Ozaki-II Scheme with FP8 Quantization*, arXiv:2603.10634 (2026) | Prior measurement of GEMMul8 on an RDNA4 consumer GPU |
| Y. Uchino, Q. Ma, T. Imamura, K. Ozaki, P. L. Gutsche, *Emulation of Complex Matrix Multiplication based on the Chinese Remainder Theorem*, arXiv:2512.08321 (2025) | Related prior work, surveyed |
| S. Hayashi, D. Mukunoki, T. Hoshino, T. Katagiri, *DGEMM with Ozaki Scheme I/II on FP4 Tensor Cores: A Base-13 E2M1 Limb Representation*, arXiv:2608.06812 (2026) | Related prior work, surveyed |
| T. Kouya, *Ozaki Scheme II Is Fast on CPUs Too: Multiple-Precision Matrix Multiplication on Intel AMX-INT8 and Arm SVE2-i8mm*, arXiv:2609.27831 (2026) | Related prior work, surveyed |

### Citations requested by GEMMul8

The pinned GEMMul8 README (revision `d8d39012`, sections "Scaling Modes" and "Citations") asks users to cite the following works. They are listed here because Track B analyses both of GEMMul8's scaling modes.
- K. Ozaki, Y. Uchino, T. Imamura, *Ozaki scheme II: A GEMM-oriented emulation of floating-point matrix multiplication using an integer modular technique*, The International Journal of High Performance Computing Applications (2026), doi:10.1177/10943420261467787. This is the journal version of arXiv:2504.08009.
- Y. Uchino, K. Ozaki, T. Imamura, *High-Performance and Power-Efficient Emulation of Matrix Multiplication using INT8 Matrix Engines*, Proceedings of the SC '25 Workshops (2025), pp. 1824–1831, doi:10.1145/3731599.3767539. This is the accurate-mode scaling.
- S. Kawakami, D. Takahashi, *Improved Scaling for Fast Mode of Ozaki Scheme II*, arXiv:2606.29129 (2026). This is the fast-mode scaling.
- Y. Uchino, Q. Ma, T. Imamura, K. Ozaki, P. L. Gutsche, *Emulation of Complex Matrix Multiplication based on the Chinese Remainder Theorem*, ISC High Performance 2026, doi:10.23919/ISC.2026.11520500. This is the proceedings version of arXiv:2512.08321.
- The README also asks fast-mode users to cite P. Caday, arXiv:2609.05419; S. Hayashi et al., arXiv:2609.24519; and Y. Sugizaki, D. Takahashi, IPSJ SIG Technical Report 2026-HPC-204(5). This project did not use those methods directly.

### Also cited in this archive

- Y. Uchino, K. Ozaki, T. Imamura, *Error Analysis of Matrix Multiplication Emulation Using Ozaki-II Scheme*, preprint arXiv:2602.02549 (2026). Its Theorem 2 is referenced in `TRACK-B.md`. The citation is taken from the Track B protocol; the identifier was not re-checked against a saved copy, and no verdict depends on it.

**Discrepancies with external papers.** Where this project found one (listed in `MATH.md` §6), it is stated as a discrepancy found by exact computation, with the computation included. No author was contacted.

## Third-party material: what is and is not included

| Material | Status in this archive |
|---|---|
| GEMMul8 source code and binaries | **Not redistributed.** The Track B model (`code/trackB/review-model/g8model.py`) is an independent re-implementation written from the pinned source. It cites file and line numbers and reproduces numeric constants of the moduli and log₂ tables. GEMMul8's MIT notice is reproduced below for those constants. |
| ROCm (HIP runtime, hipBLAS, hipBLASLt, rocBLAS, compiler) | **Not redistributed.** Run records contain SHA-256 hashes of the loaded libraries, and kernel names as reported by the libraries, for identification only. |
| Published papers | **Not redistributed.** Cited by arXiv identifier. |
| Hardware vendor names | Used only to identify the tested platform. |

### GEMMul8 licence notice (MIT)

```
MIT License

Copyright (c) 2025- RIKEN R-CCS

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Licence of the original material in this archive

**Approved by the project owner:** MIT, under the repository's licence (`../LICENSE`), as set out in [`ATLAS-LICENSE.txt`](ATLAS-LICENSE.txt).
- The grant covers only original Atlas material.
- Third-party software, notices, publications, documentation and trademarks keep their own terms. **No ownership of third-party intellectual property is claimed or implied.**

## Vendor documentation cited

The A2A documents cite saved text copies of these public pages, identified by title and line numbers:
- ROCm Optimization Guide, *RDNA4 dense WMMA builtins*: <https://rocm-handbook.amd.com/projects/amd-rocm-optimization-guide/en/latest/compiler-builtins/rdna/rdna4-dense-wmma-builtins.html>
- ROCm, *GPU architecture specifications*: <https://rocm.docs.amd.com/en/latest/reference/gpu-arch-specs.html>
- AMD, *Radeon AI PRO R9700* product page: <https://www.amd.com/en/products/graphics/workstations/radeon-ai-pro/ai-9000-series/amd-radeon-ai-pro-r9700.html>
- AMD, *Radeon RX 9070 XT* product page: <https://www.amd.com/en/products/graphics/desktops/radeon/9000-series/amd-radeon-rx-9070xt.html>

The pages were retrieved on 2026-12-05. The saved copies are not redistributed, and the pages may since have changed.

## AI assistance

The investigation was carried out with substantial AI assistance. Roles and the limits of AI-based verification are set out in [`AI-ASSISTANCE.md`](AI-ASSISTANCE.md).
