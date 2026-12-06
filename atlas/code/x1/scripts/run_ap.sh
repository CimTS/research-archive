#!/bin/bash
# A-P driver (research host): sequential Track A pilot runs on the allocated card (x1-v3), stop at the first failure.
SID=$1; LOG=<research-root>/X1/results/$SID/driver.log; mkdir -p "$(dirname $LOG)"
run() { L=$1; shift; s=$(date +%s); echo "[$(date -Is)] start $L" >> $LOG
  ssh -o BatchMode=yes -o ServerAliveInterval=30 <target-host> "ATLAS_GPU_EXECUTION_AUTHORIZED=yes ~/project-atlas/x1-v3/bin/atlas-x1-run.sh atlas_a $SID $L $*" >> $LOG 2>&1; rc=$?
  echo "[$(date -Is)] end $L rc=$rc ($(( $(date +%s)-s ))s)" >> $LOG; [ $rc = 0 ] || { ssh -o BatchMode=yes <target-host> "tail -5 ~/project-atlas/x1-v3/results/$SID/$L/stderr.txt" >> $LOG; exit $rc; }; }
for w in 16 32; do for n in 1024 8192; do run "A-w$w-n$n" --mode pilot --w $w --n $n --energy; done; done
echo "[$(date -Is)] A-P driver done" >> $LOG
