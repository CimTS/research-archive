# Inspect the record or replay an experiment

The first block only checks records and hashes. Everything under **Experimental replay** describes an optional independent replication in a fresh directory. Publication preparation checked file references, plans and arithmetic against the staged contents. It did not acquire the external inputs again, invoke LLVM, rerun the solvers or execute GPU work.

Run these commands from the repository root, the directory containing both `README.md` and `clockwork/`. GNU sha256sum resolves the listed paths from that working directory. The record checks use Python 3.10 or later.

```sh
sha256sum --strict --quiet -c clockwork/manifests/SHA256SUMS
sha256sum --strict --quiet -c clockwork/manifests/PAYLOAD.sha256
python3 -B clockwork/scripts/check-results.py
python3 -B clockwork/scripts/acquire.py --list
```

The record checker sums opcode histograms, reconstructs store-pair counts from dynamic index and constant fields, compares the five DLL metrics and sums the job ledger. It does not reproduce disassembly, dominance or solver proofs merely by reading the published projections.

## Experimental replay

**Inputs.** Use Linux x86-64, an external cache and work directory, and the official Ubuntu 24.04 packages in the manifest. Package versions and compiler commits are in REPORT.md. Select the matching `amdrocm-llvm` and `amdrocm-sysdeps` package for each arm. For source compilations add the five 10.1 development/runtime packages. The original acquisition checked the stable AMD index signature and package digests. Dated nightly authenticity is limited to the recorded HTTPS/index/digest chain. Mutable index URLs may no longer return the historical bytes. The reproducible package identity is its digest. [Exact URLs, lengths and SHA-256](manifests/downloads.json) · [Index and key digests](manifests/distribution-indices.json) · [Compiler executable hashes](manifests/compiler-tools.json) · [Additional pass tools](manifests/pass-tools.json)

Example preparation for the historical B arms, from the archive root. Set CACHE and WORK to distinct external directories with adequate free space. `dpkg-deb -x` extracts packages without installing them. The original acquisition used ar and tar equivalently.

```sh
CW="$PWD/clockwork"
mkdir -p "$CACHE" "$WORK"
for name in amdrocm-llvm10.1_10.1.0-3_amd64.deb amdrocm-sysdeps10.1_10.1.0-3_amd64.deb; do
    python3 "$CW/scripts/acquire.py" "$name" "$CACHE"
    dpkg-deb -x "$CACHE/$name" "$WORK/compiler"
done
export LLVM_BIN="$WORK/compiler/opt/rocm/core-10.1/lib/llvm/bin"
python3 "$CW/scripts/acquire.py" therock-9990-backend-repro.zip "$CACHE"
unzip -p "$CACHE/therock-9990-backend-repro.zip" \
  therock-9990-backend-repro/fattn-32x2-dkq256.opt.bc > "$WORK/input.bc"
printf '%s  %s\n' 844542a42e5e926c1c00596475179e56e509bba39abcaafb176b69c39938b06b "$WORK/input.bc" | sha256sum -c -
"$LLVM_BIN/clang++" --version
```

**C0.** Use the exact optimized bitcode unchanged. The paired B1/B2 invocations differ only in the real-true16 target feature. Repeat with A, C or D tools for their corresponding arms.

```sh
for feature in +real-true16 -real-true16; do
    "$LLVM_BIN/clang++" -cc1 -triple amdgcn-amd-amdhsa -target-cpu gfx1201 -O3 \
      -disable-llvm-passes -emit-obj -target-feature "$feature" "$WORK/input.bc" \
      -o "$WORK/$feature.o"
    "$LLVM_BIN/llvm-objdump" -d --no-show-raw-insn "$WORK/$feature.o" > "$WORK/$feature.s"
done
```

Restrict counts to the ELF extents of the two D256 32×2 `flash_attn_ext_f16` symbols. For the selection witness substitute fixtures/divergent-zext.ll for the bitcode and add `-mllvm -print-after=finalize-isel`. fixtures/hi16-control.ll tests the separate high-half rule; fixtures/stride-wrap-control.ll supplies an address control. The original reproducer README and supplied script are identified by member digests; the script was inspected, not executed. [Member identities](manifests/reproducer-members.json)

**C2.** The alignment checker writes to a caller-selected output file. Compare the JSON to evidence/bitvector-results.json. The following pass commands use the pinned 10.1 tool. The historical variant generator accepts only the identified bitcode and reproduces the six isolated IR alternatives in a new directory.

```sh
python3 "$CW/scripts/alignment.py" "$WORK/alignment.json"
"$LLVM_BIN/opt" -S -passes=nary-reassociate "$CW/fixtures/minimal.ll" -o "$WORK/minimal-nary.ll"
"$LLVM_BIN/opt" -S -passes=slsr "$CW/fixtures/address.ll" -o "$WORK/controls-slsr.ll"
python3 "$CW/scripts/historical-variants.py" "$WORK/input.bc" "$LLVM_BIN" "$WORK/c2-arms"
```

For each generated .bc file use the C0 B1 command with `+real-true16`. To replay the dominance check, filter the pass dump to the B1 F symbol in evidence/c0-kernels.csv using `-mllvm -filter-print-funcs=SYMBOL -mllvm -print-before=nary-reassociate -mllvm -print-after=nary-reassociate`. Capture stderr, compress it with zstd and run `python3 "$CW/scripts/ircheck.py" --historical-bound DUMP.zst "$WORK/sites.json"`. The reduced threshold and constraint fixtures and the model inputs are in fixtures/. The stock upstream test bodies remain at their original revisions. [Exact regression input URLs and digests](manifests/upstream-test-inputs.json) [SLSR tests](https://github.com/llvm/llvm-project/tree/5506a59c7ff2a3a066d1ec6c3fb0ce69754923d4/llvm/test/Transforms/StraightLineStrengthReduce) · [Nary test](https://github.com/ROCm/llvm-project/blob/d6f6cb691863e9258034ab48c1dfce21689d5606/llvm/test/Transforms/NaryReassociate/NVPTX/nary-gep.ll)

**C3A.** Acquire the independent 10.1 headers/runtime into a separate SDK root. Obtain the pinned llama.cpp base and r281 delivery. The fork delivery is a public input, separate from the six small Clockwork source deltas. The following constructs independent replay inputs. These are instructions for a future replicator, outside the publication tree. The source tree identities and SHA-256 digests of the relevant headers, units, build file and license are recorded for both builds. [Source identities](manifests/source-trees.json)

```sh
for kind in base runtime runtime-dev blas-dev hipblas-common-dev; do
    name="amdrocm-${kind}10.1_10.1.0-3_amd64.deb"
    python3 "$CW/scripts/acquire.py" "$name" "$CACHE"
    dpkg-deb -x "$CACHE/$name" "$WORK/sdk"
done
export HIP_SDK="$WORK/sdk/opt/rocm/core-10.1"
git init -q "$WORK/r281"
git -C "$WORK/r281" fetch --depth=1 https://github.com/ggml-org/llama.cpp.git 4f9dfa0e360c2bbc3afdf11cbc6384f54a62c8ad
git -C "$WORK/r281" checkout --detach FETCH_HEAD
python3 "$CW/scripts/acquire.py" rdna-boosts-all.patch "$CACHE"
git -C "$WORK/r281" apply --index --binary "$CACHE/rdna-boosts-all.patch"
test "$(git -C "$WORK/r281" write-tree)" = 549f379e615684f900ca8059f15af69b64c5372b
git init -q "$WORK/upstream"
git -C "$WORK/upstream" fetch --depth=1 https://github.com/ggml-org/llama.cpp.git 7f6ead10de4fdc3ddd5028db4de6d1dd3d8694b2
git -C "$WORK/upstream" checkout --detach FETCH_HEAD
test "$(git -C "$WORK/upstream" rev-parse 'HEAD^{tree}')" = 634fa47327c3229e40938d238e129cdda8dd5360
```

Set CACHE and WORK to absolute paths for these Git and SDK commands. To inspect a command without compiling, append `--plan`. Each output directory must be new. Use the r281 checkout for base, mask, wide, split and wrap-control; use the upstream checkout for up-base, up-mask, up-wide and up-split. The only wrapping arm is wrap-control.

```sh
python3 "$CW/scripts/replay-source.py" base "$WORK/r281" "$WORK/base" --trace
python3 "$CW/scripts/source-metrics.py" "$WORK/base"
zstd -q "$WORK/base/compiler.stderr" -o "$WORK/base/pass.raw.zst"
```

The optional solver replay consumes the published SMT-LIB files with a matching Z3 4.15.4 solver. The pinned wheel identity is in downloads.json. For the 512-store translation replay, produce the same trace file for each of base/mask/wide/split, provide the verified Python z3 module on PYTHONPATH and run `python3 -B "$CW/scripts/translation.py" "$WORK" "$WORK/translation"`. Scripts use the named directories rather than a prior investigator’s filesystem. The archive supplies compact evidence and selected replay tools; the full private command and diagnostic streams are excluded. [Published evidence scope](PUBLICATION-MANIFEST.md)
