# Which compiler contract permits the shared address?

DanoPTT’s Windows report associated a ROCm 10.0→10.1 regression with head-width-256 flash attention. The investigator measured about 6.5% more GPU time per prefill graph for the fork’s attention operator and about 2.5% lower prompt-processing performance in one workload. Clockwork asked which static differences could be reproduced from the same optimized input, which compiler rules produced them, and whether the address calculation could be simplified safely. All Clockwork observations below are CPU-only. [DanoPTT’s measurements and AI-drafting disclosure](https://github.com/ROCm/TheRock/issues/9990)

## The comparison that changes the interpretation

| ROCm 10.1, one kernel | Instructions | Scratch instructions | Wait + delay instructions | Allocated VGPRs | WMMA instructions |
|---|---:|---:|---:|---:|---:|
| Windows DLL, published by DanoPTT | 106,347 | 1,221 | 18,004 | 256 | 576 |
| Linux r281 source, explicit signed wrapping | 106,347 | 1,221 | 18,004 | 256 | 576 |
| Linux r281 source, ordinary release | 106,911 | 1,222 | 19,100 | 256 | 576 |
| Linux backend compilation of the historical optimized bitcode, F | 104,888 | 1,367 | 17,634 | 256 | 576 |

Mark identified the five-metric agreement in final review. The wrapping build emitted 8,742 waits and 9,262 delays. The exact match is consistent with wrapping signed-overflow semantics or an equivalent compilation contract. The Windows frontend flags remain unknown. Five counts cannot establish machine-code identity, physical performance equivalence or the complete cause of the Windows slowdown. The machine metrics that differed in the earlier C3A account were those of the separate optimized-bitcode artifact. The three source alternatives were tested only with ordinary Linux release semantics. **None was tested under `-fwrapv`.** [DLL comparison](evidence/windows-dll-comparator.csv) · [Linux source kernels](evidence/c3a-kernels.csv)

## C0 · A fixed input separates frontend and backend

Every arm consumed the same 3,275,320-byte optimized device bitcode. F and T are the two D256 32×2 attention symbols, distinguished by the false/true softcap template argument. The Windows reproducer README gives **combined two-kernel** expectations for three arms. The preceding DLL table is for **one** kernel. The public issue does not supply a complete template signature for that DLL excerpt.

| Arm | Official Linux package | ROCm LLVM source commit |
|---|---|---|
| A | 10.0.0-4 | `8f497e0992fb7513f7f78a6f6b6f1056c375e961` |
| B | 10.1.0-3 | `d6f6cb691863e9258034ab48c1dfce21689d5606` |
| C | 10.2.0-2 | `bdc35841c97ff51400273b91d7bc05c96e19c2d9` |
| D | 10.3.0~20261115-43656079872 | `557591b1fc45c222405ce102c53683da4b89d30e` |

| Arm | real-true16 | F + T instructions | Scratch | Wait + delay | Whole object instructions |
|---|---|---:|---:|---:|---:|
| A1 | on | 207,568 | 2,699 | 35,961 | 216,473 |
| A2 | off | 221,583 | 2,563 | 40,371 | 230,712 |
| B1 | on | 216,086 | 2,570 | 37,212 | 225,138 |
| B2 | off | 221,652 | 2,539 | 41,280 | 230,865 |
| C1 | on | 206,908 | 2,610 | 38,804 | 215,555 |
| C2 | off | 214,369 | 2,382 | 43,761 | 223,361 |
| D1 | on | 195,400 | 2,265 | 34,598 | 203,860 |
| D2 | off | 205,408 | 2,593 | 37,168 | 214,280 |

Linux reproduced every published README count for A1, B1 and B2. A2 completes the factorial comparison. The increase from A to B was 8,518 instructions with true16 enabled and 69 with it disabled. The 12 input kernel definitions carried no conflicting function-level real-true16 override. Default feature controls and repeated A1/B1/B2 builds matched the expected object hashes. Whole-object totals include helpers. Both F and T had 576 WMMA instructions. [Opcode histograms](evidence/c0-opcodes.csv) · [Per-symbol metadata](evidence/c0-kernels.csv) · [Object and reference checks](evidence/c0-crosschecks.json)

**Unsigned widening.** A divergent i16 result used at both widths selected a zero high half plus `REG_SEQUENCE` on A1 and `V_CVT_U32_U16` on B1. The difference was present at finalized instruction selection. The family gained 4,062 such conversions. LLVM #208045 deliberately changed this rule to avoid artificial register dependencies. LLVM #221960 subsequently improved a high-half extraction idiom. C and D contain that change and still emit all 4,062 conversions. LLVM #239673 proposed folding a conversion using a donor with a known-zero high half. At the captured fold-pass boundaries none of the 4,062 unique sites satisfied even its immediate low-half-donor prerequisite. The proposal’s pass was not executed in Clockwork. Its test inputs distinguished five fold candidates and seven retentions. An initial check conflated a low-half operand with a low half from the correct donor; correcting that diagnostic left the corpus count intact. [Fold screen](evidence/conversion-screen.json) · [Upstream changes and authors](ATTRIBUTION.md)

**Address formation.** A1 and B1 entered straight-line strength reduction (SLSR) with 423 signed i32 extensions in F. They left with 287 and 423 respectively. The corresponding low/high carry-producing instruction counts were 2,746/2,746 and 2,882/2,882. LLVM #204278 added a correctness check when the stride is narrower than the pointer index. Factoring a narrow sum through sign extension can change the address when the sum wraps. The upstream signed-no-wrap positive control passed on A, while four may-wrap checks failed. All five passed on B, C and D. The separate variable-delta test had an IR leg and an NVPTX assembly leg; only the IR leg was run. Triton #11750 separately documents the impact of unflagged arithmetic. [Test exits](evidence/test-exits.json) · [Ancestry against the exact compiler revisions](evidence/change-ancestry.json) · [Upstream change](https://github.com/llvm/llvm-project/pull/204278)

The pinned ancestry checks place #204278 and #208045 in B, C and D, and #221960 in C and D. Neither the first implementation commit nor the inspected head of #239673 is an ancestor of any of the four compilers. The addendum used the actual contribution head and compared the pinned rule bodies. These are historical relationships, independent of subsequent PR status.

**Other machine changes.** All four primary arms had 678 paired B32 LDS stores across F and T. A1 and B1 each had 17,972 waits across the two kernels. The 1,251 extra wait/delay operations in B1 came from delay instructions. F scratch instructions rose from 1,310 to 1,367 while T fell from 1,389 to 1,203. Static counts alone cannot identify a throughput bottleneck. [Stage observations](evidence/c0-mir-stages.csv)

## C2 · Supply only the fact the launcher guarantees

Of the 136 static SLSR differences, 64 are aligned output-address pairs and 72 involve unqualified runtime strides. In the investigated r281 path the host passes the device-reported warp size as the block X dimension. For the scoped gfx1201 launch with X=32, the work-item X coordinate lies in [0,31]. A wave32 code object alone cannot establish that bound. Each pair writes two eight-byte elements at indices 32 apart. The aligned row plus low fields fits in signed i32 on every admitted lane. The separate Q row/head stride product lacks a sufficient bound. It was left alone. [Proof and counterexample](PROOF.md) · [Address groups](evidence/address-groups.json)

The reduced analysis also separated representability from pass consumption. The inspected ValueTracking implementation can combine known bits with ConstantRange information. ScalarEvolution could represent the relevant bounds in the inspected cases. Constraint elimination alone did not recover the pair. Pipeline order and expression form affected the surviving IR.

On the reduced fixture, InstCombine and ValueTracking exposed disjoint low fields. SLSR alone retained both extensions on the masked case. Stock NaryReassociate shared the basis with an explicit mask, a range-bearing argument or a dominating assumption. The three insufficient-bound controls retained two extensions. In the full historical input, placing a range on a duplicate work-item read failed: the tighter fact disappeared before NaryReassociate and the object matched baseline. A local lane mask survived. The pass removed exactly 64 signed extensions, 423→359, with all 24 Q bases and 72 unqualified Q deltas protected. [Pass results](evidence/c2-passes.csv) · [Reduced fixture results](evidence/reduced-pass-results.json)

| Historical input, F | Instructions | Low/high carries, each | Scratch ops | VGPR / SGPR spills | s_and_saveexec_b32 |
|---|---:|---:|---:|---:|---:|
| original | 104888 | 2882 | 1367 | 376 / 71 | 130 |
| roundtrip | 104888 | 2882 | 1367 | 376 / 71 | 130 |
| bound | 104174 | 2818 | 1222 | 378 / 71 | 144 |
| call_range | 104888 | 2882 | 1367 | 376 / 71 | 130 |
| fields | 104190 | 2818 | 1222 | 378 / 71 | 144 |
| flags | 104488 | 2850 | 1367 | 376 / 71 | 130 |
| wide | 104440 | 2818 | 1367 | 376 / 71 | 130 |

The wide-basis and masked arms each eliminated 64 low and 64 high carry adds. The mask added 14 saveexec instructions and two reported VGPR spills. The wide form kept the baseline saveexec and spill counts. The explicit-fields and final-add-flags controls also produced distinct allocation outcomes. The round trip and unchanged softcap sibling provided identity controls. [Original per-opcode counts](evidence/c2-opcodes.csv)

## C3A · What survives an ordinary source build?

Matched builds used AMD clang 10.1’s release O3 pipeline. The r281 input was the complete D256 32×2 production instance. On the pinned upstream tree the experiment compiled the corresponding F16/F16 declaration from a file that also contains other widths. The guarded mask and guarded wide variants check the actual block width and stride within the qualified specialization and preserve the original fallback. The structural wide variant adds the final five index bits after widening. These six small r281/upstream deltas are historical research exhibits. [Source deltas and upstream notice](fixtures/source-deltas/) · [Build recipe](REPRODUCE.md)

In both ordinary baselines 64/64 pairs had the same dynamic address plus 256 bytes **before** NaryReassociate. All three alternatives had 0/64 at that checkpoint and afterward. Under explicit wrapping the r281 baseline had zero shared pairs and 423 sign extensions, matching the historical bitcode on those two measures. Diagnostic print flags were also enabled for that control. [Per-pair terms and byte offsets](evidence/store-pairs.csv) · [Checkpoint counts](evidence/pair-checkpoints.csv)

| Source arm, F | Instructions | Low/high carry, each | EXEC mentions / saveexec | Scratch ops | VGPR / SGPR spills | Private bytes |
|---|---:|---:|---:|---:|---:|---:|
| base | 106911 | 2778 | 2042 / 438 | 1222 | 378 / 77 | 688 |
| mask | 108166 | 2810 | 2042 / 438 | 1230 | 380 / 77 | 704 |
| wide | 108703 | 2938 | 2043 / 438 | 1229 | 381 / 77 | 704 |
| split | 107357 | 2878 | 2044 / 436 | 1227 | 370 / 65 | 688 |
| wrap-control | 106347 | 2882 | 2077 / 453 | 1221 | 372 / 71 | 688 |
| up-base | 18195 | 304 | 416 / 121 | 456 | 194 / 0 | 548 |
| up-mask | 19467 | 336 | 415 / 122 | 405 | 138 / 0 | 360 |
| up-wide | 19958 | 464 | 416 / 121 | 448 | 190 / 0 | 544 |
| up-split | 18709 | 404 | 416 / 121 | 403 | 138 / 0 | 352 |

C3A counts explicit EXEC operands and EXEC-named opcodes, and separately counts all saveexec opcodes. The C2 table reports one specific saveexec mnemonic. Spill counts and fixed private bytes are allocation metadata. The upstream mask and structural wide arms each reduced VGPR spills from 194 to 138. Private bytes fell from 548 to 360 and 352 respectively, despite losing the shared-address form. On r281 the alternatives added 446 to 1,792 instructions. Mark independently recounted all nine F-kernel machine rows. The engineering candidate is superseded for the tested Linux non-wrapping release builds. The wrapping case and the scheduling consequences of True16 remain open. [Numerical evidence](evidence/c3a-kernels.csv) · [Review coverage](REVIEW.md)
