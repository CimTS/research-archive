#!/bin/bash
# Project Atlas: CPU-only reproduction of every archived analysis that does not need the GPU or the raw device outputs.
# Requirements: bash, python3 (>= 3.10) with numpy. No GPU, no network. Writes only to a fresh temporary directory.
# Usage: bash code/reproduce_cpu.sh   (run from the archive root, i.e. the folder containing README.md)
set -u
A=$(pwd); [ -f "$A/REPORT.md" ] || { echo "run from the archive root"; exit 2; }
T=${ATLAS_REPRO_TMP:-$(mktemp -d)}; mkdir -p "$T"; echo "work dir: $T"
# The tools were executed inside a private layout (<research-root>/X1/..., <research-root>/Q1P/evaluator). Rebuild that layout
# from this archive in $T, and point the redacted "<research-root>" placeholder at it in working copies only.
mkdir -p $T/X1/trackB-review $T/X1/trackB-witness $T/X1/scripts $T/Q1P
cp -r "$A/code/verifier" $T/X1/verifier; rm -rf $T/X1/verifier/out; mkdir $T/X1/verifier/out
cp -r "$A/code/evaluator" $T/Q1P/evaluator
cp -r "$A/code/trackB/review-model" $T/X1/trackB-review/model; cp "$A"/evidence/trackB/review-outputs/out_*.txt $T/X1/trackB-review/
cp -r "$A/code/trackB/witness-tools" $T/X1/trackB-witness/tools; cp -r "$A/evidence/trackB/witness/evidence" $T/X1/trackB-witness/evidence
# reference-model = byte copy of the review (model + outputs + review text); its integrity is checked against the review's own SHA256SUMS
RM=$T/X1/trackB-witness/reference-model; mkdir -p $RM; cp -r "$A/code/trackB/review-model" $RM/model; cp "$A"/evidence/trackB/review-outputs/* $RM/
cp "$A/protocol/TRACKB-INDEPENDENT-REVIEW.md" $RM/; cp "$A/protocol/TRACKB-INDEPENDENT-REVIEW.md" $T/X1/trackB-review/
cp "$A/protocol/PROTOCOL-AMENDMENT-6.md" $T/X1/trackB-witness/
# the project owner's authorization text is not published; a placeholder stands in (only its hash enters the freeze file)
echo "withheld" > $T/X1/trackB-witness/OWNER-TRACKB-WITNESS-AUTHORIZATION.md
for f in "$A"/code/x1/scripts/*.py; do sed "s#<research-root>#$T#g" "$f" > $T/X1/scripts/$(basename $f); done
PY="python3 -I"; fail=0
ok(){ echo "PASS  $1"; }; bad(){ echo "FAIL  $1"; fail=1; }
jcmp(){ $PY - "$1" "$2" "$3" <<'P'
import json, re, sys
VOL = re.compile(r"^(cpu_wall_s|script_sha256|frozen_at|authorization_sha256|reference_model_files)$")   # run-dependent fields only; the withheld authorization text and the reconstructed reference-model folder are checked separately
def strip(o):
    if isinstance(o, dict): return {k: strip(v) for k, v in o.items() if not VOL.search(k)}
    if isinstance(o, list): return [strip(v) for v in o]
    return o
a, b = (strip(json.load(open(p))) for p in sys.argv[1:3])
if a == b: sys.exit(0)
print("   differs:", sys.argv[3]); sys.exit(1)
P
}
cd $T/X1/verifier
# 1. generator known answers and input digests
$PY gen.py > /dev/null && jcmp out/kat.json "$A/evidence/verifier-precomputed/kat.json" kat && ok "generator known-answer file equals the archived kat.json" || bad "kat.json"
(cd $RM && sha256sum -c --quiet SHA256SUMS) && ok "Track B review model and outputs match the review's own SHA256SUMS" || bad "review integrity"
# 2. pre-run certificates and plans (Track C admission)
$PY certify_tl.py --n 1024 --c 8 --c 20 > /dev/null
for c in 8 20; do jcmp out/tl_certificate_n1024_c$c.json "$A/evidence/verifier-precomputed/tl_certificate_n1024_c$c.json" "TL c=$c" && ok "TL certificate c=$c reproduced" || bad "TL certificate c=$c"; done
$PY plan_g.py > /dev/null && jcmp out/g_plan.json "$A/evidence/verifier-precomputed/g_plan.json" g_plan && ok "G admission plan reproduced (c_min 8/11/8/13)" || bad "g_plan"
$PY expected_w.py > /dev/null && jcmp out/w_expected_n1024_c8_d4.json "$A/evidence/verifier-precomputed/w_expected_n1024_c8_d4.json" W && ok "W negative-control expectation reproduced" || bad "w_expected"
# 3. verifier self-test (unit tests, synthetic runs, negative controls; without the slow --perf part)
$PY selftest.py --workdir $T/selftest > $T/selftest.log 2>&1 && ok "verifier self-test ($(grep -c PASS $T/selftest.log) PASS lines)" || bad "verifier self-test (see $T/selftest.log)"
# 4. frozen statistical decisions recomputed from the recorded block statistics
cd $T
mkdir -p $T/cp1 && ln -s "$A/evidence/c-p1/runs" $T/cp1/device
$PY X1/scripts/recompute_cp1_timing.py $T/cp1 $T/timing.json > $T/timing.out && jcmp $T/timing.json "$A/evidence/c-p1/analysis/timing-recompute.json" timing && ok "C-P1 timing decisions: frozen = independent = online, equal to archive" || bad "timing recomputation"
# 5. E-C1 with the frozen evaluator source
mkdir -p $T/ec1 && cp "$A/evidence/c-p2/eval/c_pilot.json" "$A/evidence/c-p2/eval/freeze.json" $T/ec1/
$PY X1/scripts/eval_ec1_only.py $T/ec1 $T/ec1/out.json > /dev/null && $PY -c "import json,sys; a=json.load(open('$T/ec1/out.json'))['decisions']; b=json.load(open('$A/evidence/c-p2/eval/E-C1-frozen.json'))['decisions']; sys.exit(0 if a==b and a['E-C1']['value'] is True else 1)" && ok "E-C1 = TRUE by the frozen evaluator" || bad "E-C1"
# 6. Track B: the independent model's bit-level predictions and the frozen witness file
cd $T/X1/trackB-review/model && $PY predict_hw.py > $T/predict_hw.txt 2>&1 && cmp -s $T/predict_hw.txt "$A/evidence/trackB/review-outputs/out_predict_hw.txt" && ok "Track B model predictions byte-identical to the archived review output" || bad "predict_hw"
cd $T/X1/trackB-witness/tools && $PY make_freeze.py ../evidence/harness-input-hashes.txt ../evidence/pc_expected.f64 $T/freeze.json > /dev/null && jcmp $T/freeze.json "$A/evidence/trackB/witness/WITNESS-FREEZE.json" freeze && ok "Track B witness freeze (inputs, predictions, contract verdicts) reproduced" || bad "WITNESS-FREEZE"
# 7. power-telemetry analyses from the archived sampler files
cd $T
$PY "$A/code/power/analyze_power.py" "$A/evidence/c-p1/runs" $T/power.json > /dev/null && jcmp $T/power.json "$A/evidence/power/power-analysis.json" power && ok "power telemetry statistics reproduced" || bad "power analysis"
$PY "$A/code/power/window_bound.py" "$A/evidence/c-p1/runs" $T/wb.json > /dev/null && jcmp $T/wb.json "$A/evidence/power/window-bound.json" window && ok "averaging-window bound reproduced" || bad "window bound"
# 8. exact test vectors for the device element arithmetic
$PY "$A/code/x1/tests/make_vectors.py" $T/vectors.txt > /dev/null && cmp -s $T/vectors.txt "$A/code/x1/tests/vectors.txt" && ok "element-arithmetic test vectors reproduced" || bad "vectors"
echo; [ $fail = 0 ] && echo "ALL CPU REPRODUCTION CHECKS PASSED" || echo "SOME CHECKS FAILED"; exit $fail
