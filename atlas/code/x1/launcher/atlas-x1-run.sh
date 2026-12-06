#!/bin/bash
# Atlas X1 run (target host): one Track A / Track C program execution on the allocated card, normal builds, no diagnostic logging.
# Usage: atlas-x1-run.sh <atlas_c|atlas_c_instr|atlas_a|atlas_bw> <session-id> <label> [program arguments...]
# Requires ATLAS_GPU_EXECUTION_AUTHORIZED=yes and a passing read-only preflight (owner allocation record, exclusivity, 210 W cap).
set -euo pipefail
PROG=$1; SID=$2; LABEL=$3; shift 3
X1=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd); Q0B=$(cd "$X1/../q0b/atlas-q0b" && pwd)
[ "${ATLAS_GPU_EXECUTION_AUTHORIZED:-}" = yes ] || { echo "atlas-x1-run: GPU execution not authorized" >&2; exit 3; }
case "$PROG" in atlas_c|atlas_c_instr|atlas_a|atlas_bw) ;; *) echo "bad program" >&2; exit 4;; esac
[[ "$SID" =~ ^[A-Za-z0-9._-]+$ ]] && [[ "$LABEL" =~ ^[A-Za-z0-9._-]+$ ]] || { echo "bad session id or label" >&2; exit 4; }
OUT="$X1/results/$SID/$LABEL"; [ -e "$OUT" ] && { echo "refusing to reuse $OUT" >&2; exit 4; }; mkdir -p "$OUT"
"$X1/bin/atlas-x1-preflight.sh" > "$OUT/preflight.txt" 2> "$OUT/preflight.err" || { echo "preflight failed; see $OUT/preflight.err" >&2; exit 5; }
PCI=$(grep '^allocated_pci=' "$OUT/preflight.txt" | cut -d= -f2); TOK=$(grep '^rocr_visible_devices_uuid=' "$OUT/preflight.txt" | cut -d= -f2)
D=/sys/bus/pci/devices/$PCI; HW=$(ls -d $D/hwmon/hwmon* | head -1)
( echo "t_ns,power_average_uw,temp_edge_mc,temp_junction_mc,temp_mem_mc,busy_pct,vram_used,sclk,mclk"; while :; do
    echo "$(date +%s%N),$(cat $HW/power1_average 2>/dev/null),$(cat $HW/temp1_input 2>/dev/null),$(cat $HW/temp2_input 2>/dev/null),$(cat $HW/temp3_input 2>/dev/null),$(cat $D/gpu_busy_percent),$(cat $D/mem_info_vram_used),$(grep '\*' $D/pp_dpm_sclk 2>/dev/null | tr -d ' '),$(grep '\*' $D/pp_dpm_mclk 2>/dev/null | tr -d ' ')"; sleep 0.1; done ) > "$OUT/sysfs-samples.csv" &
SAMPLER=$!
R="$Q0B/rt/opt/rocm/core-10.2"
ENVV=(HOME="$HOME" PATH="$R/bin:/usr/bin:/bin" LD_LIBRARY_PATH="$Q0B/gemmul8/normal/lib:$R/lib:$R/lib/rocm_sysdeps/lib:$R/lib/llvm/lib/x86_64-unknown-linux-gnu"
      ROCM_PATH="$R" HIP_PATH="$R" ROCBLAS_TENSILE_LIBPATH="$R/lib/rocblas/library" ROCM_KPACK_PATH="$R/.kpack" ROCR_VISIBLE_DEVICES="$TOK")
CMD=("$X1/bin/$PROG" "$@" --expect-pci "$PCI" --backend-setting unset --out-dir "$OUT/run")
printf '%q ' env -i "${ENVV[@]}" "${CMD[@]}" > "$OUT/command.txt"; echo >> "$OUT/command.txt"
date -Is > "$OUT/start.txt"
env -i "${ENVV[@]}" "${CMD[@]}" > "$OUT/stdout.txt" 2> "$OUT/stderr.txt" &
PID=$!
# stall watchdog (REVISED-PROTOCOL §3.5): no heartbeat for 180 s after the first heartbeat, or none within 1800 s of start -> stop Atlas's own process
( T0=$(date +%s); while kill -0 $PID 2>/dev/null; do sleep 5; HBF="$OUT/run/heartbeat"; NOW=$(date +%s)
    if [ -f "$HBF" ]; then AGE=$(( NOW - $(stat -c %Y "$HBF") )); [ $AGE -gt 180 ] && { echo "STALL: no heartbeat for ${AGE}s" > "$OUT/stall.txt"; kill -TERM $PID; sleep 10; kill -KILL $PID 2>/dev/null; break; }
    elif [ $(( NOW - T0 )) -gt 1800 ]; then echo "STALL: no heartbeat within 1800 s" > "$OUT/stall.txt"; kill -TERM $PID; sleep 10; kill -KILL $PID 2>/dev/null; break; fi; done ) &
WD=$!
set +e; wait $PID; RC=$?; set -e; date -Is > "$OUT/end.txt"
kill $SAMPLER $WD 2>/dev/null || true; wait $SAMPLER 2>/dev/null || true; echo "$RC" > "$OUT/exit_status"
(cd "$OUT" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS)
echo "atlas-x1-run: $PROG $LABEL exit $RC; results in $OUT"; exit $RC
