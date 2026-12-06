#!/bin/bash
# GPU-less sandbox for X1: private minimal /dev (no kfd, no dri), no network, X1 is the only writable host path.
Q=$HOME/Project-Atlas/X1
exec bwrap --ro-bind / / --dev /dev --proc /proc --tmpfs /tmp --bind "$Q" "$Q" \
  --unshare-net --unshare-pid --unshare-ipc --die-with-parent --chdir "$PWD" "$@"
