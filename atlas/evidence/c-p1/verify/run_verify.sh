#!/bin/bash
# CPU-only verification of the C-P1 G runs (owner power ruling 1). Sequential, 4 threads, nice 10, inside the GPU-less sandbox.
cd <research-root>/X1
R=results/atlas-x1-cp1-20261206a
for p in G-n1024-d2-c8 G-n1024-d2-c20 G-n1024-d8-c11 G-n1024-d8-c20 G-n4096-d2-c8 G-n4096-d2-c20; do
  for a in C1 C2; do
    o=$R/verify/$p-$a.json; [ -s "$o" ] && continue
    s=$(date +%s)
    scripts/sandbox.sh nice -n 10 python3 -I verifier/verify_c.py $R/device/$p/run/verify-$a $o --threads 4 > $R/verify/$p-$a.log 2>&1
    echo "$p $a rc=$? $(( $(date +%s)-s ))s" >> $R/verify/progress.txt
  done
done
echo DONE >> $R/verify/progress.txt
