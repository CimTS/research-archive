#!/bin/bash
# GPU-less sandbox for Q1D: private minimal /dev (no kfd, no dri), no network, Q1D is the only writable host path.
Q=$HOME/Project-Atlas/Q1D
exec bwrap --ro-bind / / --dev /dev --proc /proc --tmpfs /tmp --bind "$Q" "$Q" \
  --unshare-net --unshare-pid --unshare-ipc --die-with-parent --chdir "$PWD" "$@"
