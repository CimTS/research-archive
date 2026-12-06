# Project Atlas — Persistent Residue Arithmetic on RDNA4: Partial Experimental Validation

**Disposition: PARTIAL — EXPERIMENTAL CAMPAIGN SUSPENDED**

## In plain terms

Graphics processors are very fast at multiplying small 8-bit integers, and much slower at high-precision arithmetic.

**The established technique.** A known way to use the fast units for precise work is residue arithmetic:
1. Represent each large number by its remainders modulo several small numbers (the *moduli*).
2. Do the multiplications on those small remainders.
3. Reconstruct the large result at the end with the Chinese remainder theorem.

This is the basis of **Ozaki Scheme II** and its GPU implementation **GEMMul8**. A recent paper, **"You Only Convert Twice"**, showed that in a chain of matrix products the remainders can be *kept* between products, so the expensive conversion and reconstruction happen once at the start and once at the end.

**What this project asked.** On an AMD RDNA4 GPU, for chains of exact integer matrix products:
- Is keeping the remainders across the chain exactly correct?
- How much time does it save compared with reconstructing and reconverting after every product?

We also examined, analytically, what accuracy guarantees FP64 emulation with GEMMul8 can and cannot give.

**What we found, within a single-session pilot on one GPU:**
- **Exactness.** In every completed configuration, the persistent-remainder method returned the **exactly correct** final result. This includes test chains whose intermediate values grew far beyond what the remainders can represent (191 bits, against about 154) before cancelling back. In a deliberately unrepresentable case, the method silently returned the wrapped-around value, as theory predicts, and the independent verifier flagged it.
- **Time.** Keeping the remainders was faster than *our own implementation* of reconstruct-and-reconvert-after-every-product at every point that met the pre-registered statistical stopping rule, from 1.55× up to a **maximum of about 4.5×**. The gain grows with chain length. This compares two pipelines built in this project, and the baseline does strictly more work per step, so only the size of the gain was in question. It is **not** a comparison with conventional high-precision arithmetic or any other system.
- **Accuracy contracts of FP64 emulation.** Over a broad input domain, GEMMul8 provably does **not** guarantee faithful rounding or the classical FP64 error bound. We constructed explicit counterexamples. This is shown analytically and by an independent CPU model; **it has not yet been observed on the GPU**. It refutes a universal guarantee that is stronger than anything we found claimed by GEMMul8's authors; it does not show general inaccuracy.
- **Not done:** the exact-integer GEMM track (A), three of eight timing points, the instrumented phase runs, the GPU confirmation of the counterexamples, and any replication.
- **Inconclusive:** the GPU's on-board power telemetry showed brief, unexplained readings above its power cap. We could not determine whether they reflect real power draw. **All energy figures are provisional, and no energy claim is made.**

## Executive summary

| Area | Result | Evidence class |
|---|---|---|
| Platform qualification | INT8→INT32, FP64 and FP32 BLAS paths qualified on gfx1201 for the qualification test shapes; there, with hipBLASLt selected, INT8 ran WMMA matrix instructions (runtime-recorded; not recorded for the Track C GEMMs); INT32 accumulation wraps, so only proven no-wrap limits are used | Physical measurement, builder-checked (frozen evaluator) |
| Track C exactness controls (C-P2) | Certified cancellation chains (c = 8 and c = 20 moduli; 16 and 34 steps) exact in both arms; negative control flagged; **E-C1 = TRUE** | Independently verified physical result |
| Track C pilot exactness (C-P1, 5 of 8 points) | Exact, with 0 mismatches. Final outputs checked exhaustively in both arms (including 16.8 M entries per arm at n = 4096). C1 intermediates checked exhaustively at n = 1024, and on 16 seeded rows at n = 4096. | Independently verified physical result |
| Track C pilot timing (9 converged cells) | Persistent residues 1.55×–4.54× faster than the implemented per-step reconstruction baseline (max at n = 1024, d = 8, c = 20, amortized) | Physical measurement, builder-checked (frozen decision code), pilot scope; not replicated |
| Non-converged cell (n = 4096, d = 2, c = 8, amortized) | Reported, **excluded** from conclusions | — |
| Track B (GEMMul8 accuracy contracts) | No configuration meets FAITH, CW2 or CWG on the spread ≤ 52 domain; explicit witnesses | Analytical and model-confirmed, **not confirmed on hardware** |
| Track A (exact integer GEMM) | Implemented and verifier ready; **not executed** | Not executed |
| Power telemetry and energy | Short-window readings above the 210 W cap: up to 384 W in completed runs, 454 W in the void run, one 316 W reading at n = 1024; cause undetermined | **Inconclusive**; energy **provisional** |
| Replication | None | — |

**Verification.**
- **Exactness results** were checked by a verifier written by a separate AI agent instance from the specification alone, without the producing code.
- **The Track B analysis** was checked by a separately written bit-exact model.
- **Timing and platform-qualification decisions** were made by frozen, pre-registered decision code written by the builder, and recomputed by a second implementation, also by the builder; these are **not** independently verified.

All of this is **AI-based verification, not external academic peer review** (see [`AI-ASSISTANCE.md`](AI-ASSISTANCE.md) and [`REVIEW.md`](REVIEW.md)).

## Reading guide

| Document | Contents |
|---|---|
| [`REPORT.md`](REPORT.md) | Technical research report |
| [`MATH.md`](MATH.md) | Mathematical derivations, bounds and corrections |
| [`METHODOLOGY.md`](METHODOLOGY.md) | Experimental methodology and protocol history (amendments 1–6, deviations) |
| [`TRACK-B.md`](TRACK-B.md) | Track B analytical findings and counterexamples |
| [`OUTSTANDING.md`](OUTSTANDING.md) | Exact unexecuted configurations and the minimum work per track |
| [`LIMITATIONS.md`](LIMITATIONS.md) | Limitations, including the unresolved power findings |
| [`RESOURCES.md`](RESOURCES.md) | Actual computational expenditure |
| [`REPRODUCE.md`](REPRODUCE.md) | Reproduction instructions: `code/reproduce_cpu.sh` (CPU analyses) and `code/verify_raw_subset.sh` (original raw-output subset) |
| [`CHANGES-RC2.md`](CHANGES-RC2.md) | Change ledger from release candidate 1 to 2 |
| [`CLAIMS-LEDGER.md`](CLAIMS-LEDGER.md) | Evidence-to-claim ledger |
| [`ERRATA.md`](ERRATA.md) | Errors found in frozen documents |
| [`ATTRIBUTION.md`](ATTRIBUTION.md), [`ATLAS-LICENSE.txt`](ATLAS-LICENSE.txt) | Prior work, third-party notices, licensing |
| [`AI-ASSISTANCE.md`](AI-ASSISTANCE.md) | Who did what, and what "independent" means here |
| [`REVIEW.md`](REVIEW.md) | Pre-publication review findings (AI-based) |
| [`PUBLICATION-MANIFEST.md`](PUBLICATION-MANIFEST.md) | Directory structure, artifact manifest, redactions and exclusions |
| `protocol/` | Frozen protocol documents: byte-identical copies, except four sanitized derivatives listed in `manifests/protocol-verbatim.txt` |
| `code/` | Research implementation, independent verifier, frozen evaluator, Track B model, analysis scripts |
| `evidence/` | Run records, verifier verdicts, decisions, telemetry (sanitized). `evidence/raw-subset/` holds a compressed subset of original device outputs; see its README for what it supports and what cannot be re-verified publicly. |
