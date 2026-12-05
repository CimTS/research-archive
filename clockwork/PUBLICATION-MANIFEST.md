# Publication manifest

This tree is a curated scientific record approved for publication after independent review of the staged archive. The original evidence sets remain sealed and separate. All public paths and individual payload file digests are listed relative to the archive root. [Public payload index](manifests/PAYLOAD.sha256) · [Public outer seal](manifests/SHA256SUMS)

## Public artifact inventory

| Paths | Contents and treatment |
|---|---|
| LICENSE | Pre-existing public repository license, preserved byte-for-byte. The separate Clockwork owner grant specifies its covered files. |
| README.md and clockwork/*.md | Archive index, narrative, mathematical argument, reproduction instructions, limitations, attribution, resources and sanitized review. Review findings are paraphrased. |
| clockwork/evidence/c0-* and c2-* | Symbol and object summaries, per-opcode histograms, pass counts, selected control and determinism results. Machine identifiers refer to compiler symbols. |
| clockwork/evidence/c3a-* | Nine source arms, both principal symbols, metadata and compact opcode/EXEC histograms. The histograms were projected from sealed disassembly inside the recorded symbol extents. |
| Other clockwork/evidence files | Windows comparison, change ancestry, donor-screen counts, test exit status, arithmetic counterexample, pair operands/offsets, dominance and fingerprint receipts, solver outcomes, store-to-query assignments and sanitized metered jobs. Job commands, wall-clock timestamps, host paths and environmental details were omitted. |
| clockwork/fixtures/*.ll and obligations/*.smt2 | Six research-authored reduced IR inputs and 27 small SMT-LIB inputs. These are independently created fixtures and query encodings. |
| clockwork/fixtures/source-deltas/ | Six historical single-file comparison diffs and their MIT context notice. None was deployed. |
| clockwork/scripts/ | Original proof, variant-generation and address-checking logic with relocated inputs/outputs; portable acquisition, replay and record-check helpers. The source metrics exporter reads the relevant scalar LLVM note fields using Python’s standard library. |
| clockwork/manifests/ | Package, source, public-attribution, original-input and executable identities; SHA-256 indices for the publication revision. |

## Original sealed identities

| Private historical artifact | Original SHA-256 |
|---|---|
| C0 outer manifest | `a173fe67cecdd8bde73e6eb2cf75bd2ac92bd453756771a1d260b8b0b9902ea5` |
| C0 attribution addendum manifest | `c63e31800295e5ea5ad0793bf274f4bf13dff69602d020dca6ca121889a2fa4f` |
| C2 outer manifest | `1348897c321228b51ea96c9d46347f1c4d00bc12b1f4ebf96ddbf75e9e0a8546` |
| Independent C2 review | `00c67ca0f55bb2d10c775adfde4dc88be7d10fd3f2092b9e2b7e24391bd8cecf` |
| C3A outer manifest | `7448c47a75a6d213db8cb770d91acd43e32eca2d66cd44bac82b324f6f0ed537` |
| Final independent review of the historical research | `0eb43f04f75ec41534fa0914fa1a6027d3f923911d7666c0070448e0891af905` |
| Final independent publication review of the staged archive | `8a8d56e74b7a68aed30f7bb1d2113bc8e2f891736b376264f7636f5fc74a2476` |

## Exclusions, rights and verification

The original reproducer ZIP and bitcode, compiler and runtime packages, extracted dependencies, the Z3 wheel, complete source trees, binaries, object files, complete disassembly, MIR dumps and raw API responses are excluded. Use the pinned URLs, revisions and digests to obtain inputs separately. Full private reviews, absolute paths, hostnames, account details, contact addresses, command environments, repository history and Git administrative data are also excluded. Public author handles appear only to identify credited work. Content was selected by allowlist, with result fields projected where a private receipt mixed public and private information.

The owner approved the file-scoped MIT grant for the listed original Python scripts, LLVM IR fixtures and SMT-LIB files. The historical patch context carries the ggml authors’ notice. External works retain their own terms. [Attribution and license scope](ATTRIBUTION.md)

Gitleaks 8.30.1 returned zero findings with its built-in rules in a directory scan and a second pass over the concatenated bytes of every file. An independent inventory and privacy check found no private paths, host identifiers, contact addresses, credentials, Git metadata, links to local files outside the archive or binary payloads. Two reader-relative paths into the public AMD package layout were examined explicitly. Scans establish the outcome for this revision and the rules applied.

The public outer seal identifies this document and the public payload listing. The payload identifies every other public file. This two-level design lets the reader check all bytes without a self-referential hash. From the repository root (the directory containing `clockwork/`), verify `clockwork/manifests/SHA256SUMS` first, then `clockwork/manifests/PAYLOAD.sha256`. Both lists use paths relative to that root. [Verification commands](REPRODUCE.md) · [Final review and scope](REVIEW.md)

## Public payload identity

The SHA-256 of the public 94-file payload index is `5d57aa71372a804a240ce7cbe2c92a8cdfbc4a30765c7da71795ccc556e6332f`. The entries in that index identify the individual sanitized artifacts. The outer seal covers this document and the payload index.
