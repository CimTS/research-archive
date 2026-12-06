#!/bin/bash
# Project Atlas: independent re-verification of the published subset of ORIGINAL raw device outputs (evidence/raw-subset/).
# For each archive:
#   1. decompress it (zstd, lossless) into a fresh temporary directory;
#   2. check every .i192 file against the ORIGINAL output hash recorded at run time in the run's SHA256SUMS;
#   3. run the independent verifier (code/verifier/verify_c.py) on it;
#   4. compare the verdict with the archived verdict file.
# It also checks that the C1 and C2 final outputs have identical original hashes, so verifying C2's final verifies C1's as well.
# Requirements: bash, zstd, tar, python3 (>= 3.10) with numpy. CPU only. About 2-4 minutes.
# Usage (from the archive root, the folder containing README.md): bash code/verify_raw_subset.sh
set -u
A=$(pwd); [ -f "$A/REPORT.md" ] || { echo "run from the archive root"; exit 2; }
T=${ATLAS_REPRO_TMP:-$(mktemp -d)}; mkdir -p "$T"; echo "work dir: $T"
cp -r "$A/code/verifier" "$T/verifier"; rm -rf "$T/verifier/out"; mkdir "$T/verifier/out"
fail=0; ok(){ echo "PASS  $1"; }; bad(){ echo "FAIL  $1"; fail=1; }
# name | archive arm | run folder in evidence | archived verdict file
while read -r name arm run verdict; do
  d="$T/$name-$arm"; mkdir -p "$d"
  zstd -dc --long=27 "$A/evidence/raw-subset/$name-$arm.tar.zst" | tar -xf - -C "$d" || { bad "$name $arm: decompression"; continue; }
  # (2) original hashes
  hb=0; for f in "$d/verify-$arm"/*.i192; do
    want=$(grep "  ./run/verify-$arm/$(basename "$f")\$" "$A/$run/SHA256SUMS" | cut -d' ' -f1)
    got=$(sha256sum "$f" | cut -d' ' -f1); [ -n "$want" ] && [ "$want" = "$got" ] || hb=1
  done
  [ $hb = 0 ] && ok "$name $arm: every .i192 file equals its original run-time hash ($(ls "$d/verify-$arm"/*.i192 | wc -l) files)" || bad "$name $arm: hash mismatch against $run/SHA256SUMS"
  # (3) independent verifier
  python3 -I "$T/verifier/verify_c.py" "$d/verify-$arm" "$d/verdict.json" --threads 4 > "$d/verify.log" 2>&1 || { bad "$name $arm: verifier error (see $d/verify.log)"; continue; }
  # (4) compare with the archived verdict (all fields except CPU time and the run-directory label)
  python3 -I - "$d/verdict.json" "$A/$verdict" <<'P' && ok "$name $arm: verdict $(python3 -I -c "import json,sys;d=json.load(open(sys.argv[1]));print(d['verdict'],'fre',d['fre'],'mie',d['mie'],'dre',d['dre'],'flagged',d['flagged'])" "$d/verdict.json") equals the archived verdict" || bad "$name $arm: verdict differs from $verdict"
import json, sys
a, b = (json.load(open(p)) for p in sys.argv[1:3])
for k in ("cpu_wall_s", "run_dir"): a.pop(k, None); b.pop(k, None)
sys.exit(0 if a == b else 1)
P
done <<'L'
G-n1024-d8-c20 C2 evidence/c-p1/runs/G-n1024-d8-c20 evidence/c-p1/verify/G-n1024-d8-c20-C2.json
TL-c8 C2 evidence/c-p2/runs/TL-c8 evidence/c-p2/verify/TL-c8-C2.json
TL-c20 C2 evidence/c-p2/runs/TL-c20 evidence/c-p2/verify/TL-c20-C2.json
W-c8 C1 evidence/c-p2/runs/W-c8 evidence/c-p2/verify/W-c8-C1.json
W-c8 C2 evidence/c-p2/runs/W-c8 evidence/c-p2/verify/W-c8-C2.json
L
# C1 final = C2 final (original run-time hashes)
for run in evidence/c-p1/runs/G-n1024-d8-c20 evidence/c-p2/runs/TL-c8 evidence/c-p2/runs/TL-c20; do
  h1=$(grep "  ./run/verify-C1/final.i192\$" "$A/$run/SHA256SUMS" | cut -d' ' -f1); h2=$(grep "  ./run/verify-C2/final.i192\$" "$A/$run/SHA256SUMS" | cut -d' ' -f1)
  [ -n "$h1" ] && [ "$h1" = "$h2" ] && ok "$(basename $run): C1 final output has the same original hash as the verified C2 final" || bad "$(basename $run): C1/C2 final hashes differ"
done
echo; [ $fail = 0 ] && echo "ALL RAW-SUBSET CHECKS PASSED" || echo "SOME CHECKS FAILED"; exit $fail
