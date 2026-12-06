#!/bin/bash
# C-P1 driver (research host): sequential runs on the allocated card; stop at the first failure.
SID=$1; LOG=<research-root>/X1/results/$SID/driver.log; mkdir -p "$(dirname $LOG)"
run() { L=$1; P=$2; shift 2; s=$(date +%s); echo "[$(date -Is)] start $L" >> $LOG
  ssh -o BatchMode=yes -o ServerAliveInterval=30 <target-host> "ATLAS_GPU_EXECUTION_AUTHORIZED=yes ~/project-atlas/x1-v2/bin/atlas-x1-run.sh $P $SID $L $*" >> $LOG 2>&1; rc=$?
  echo "[$(date -Is)] end $L rc=$rc ($(( $(date +%s)-s ))s)" >> $LOG; [ $rc = 0 ] || { ssh -o BatchMode=yes <target-host> "tail -5 ~/project-atlas/x1-v2/results/$SID/$L/stderr.txt" >> $LOG; exit $rc; }; }
for pt in "1024 2 8" "1024 2 20" "1024 8 11" "1024 8 20" "4096 2 8" "4096 2 20" "4096 8 13" "4096 8 20"; do set -- $pt
  run "G-n$1-d$2-c$3" atlas_c --mode pilot --class G --n $1 --d $2 --c $3 --energy; done
for pt in "1024 2 8" "1024 2 20" "1024 8 11" "1024 8 20" "4096 2 8" "4096 2 20" "4096 8 13" "4096 8 20"; do set -- $pt
  run "PHASE-n$1-d$2-c$3" atlas_c_instr --mode phase --class G --n $1 --d $2 --c $3; done
echo "[$(date -Is)] C-P1 driver done" >> $LOG
