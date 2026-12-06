#!/bin/bash
# Atlas Q1 preflight (target host). READ-ONLY: hashes, owner allocation record, sysfs and KFD topology. No GPU runtime use.
# Usage: atlas-q1-preflight.sh            -> prints KEY=VALUE lines; exit 0 only if every check passes
set -u
shopt -s nullglob
Q1=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd); Q0B=$(cd "$Q1/../q0b/atlas-q0b" && pwd)
fail=0; say(){ echo "$1=$2"; }; bad(){ echo "PREFLIGHT-FAIL: $1" >&2; fail=1; }
(cd "$Q1" && sha256sum -c --quiet MANIFEST.sha256) && say q1_manifest ok || bad "Q1 manifest hash mismatch"
(cd "$Q0B" && sha256sum -c --quiet MANIFEST.sha256) && say q0b_manifest ok || bad "Q0B manifest hash mismatch"
[ "$(sha256sum "$Q0B/MANIFEST.sha256" | cut -d' ' -f1)" = "$(cat "$Q1/Q0B-MANIFEST.expected-sha256")" ] && say q0b_manifest_identity ok || bad "Q0B manifest is not the qualified one"
ALLOC="$Q1/OWNER-ALLOCATION"   # written by the owner: a line "pci=<gpu-pci>" (and optionally a window); never by the researcher
PCI=$(grep -E '^pci=' "$ALLOC" 2>/dev/null | head -1 | cut -d= -f2)
[[ "$PCI" =~ ^[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]$ ]] || { bad "no valid owner allocation record ($ALLOC must contain pci=dddd:bb:dd.f)"; exit 1; }
say allocated_pci "$PCI"
D=/sys/bus/pci/devices/$PCI
[ -r "$D/vendor" ] || { bad "no sysfs device for $PCI"; exit 1; }
say vendor "$(cat $D/vendor 2>/dev/null)"; say device "$(cat $D/device 2>/dev/null)"
[ "$(cat $D/vendor 2>/dev/null)" = 0x1002 ] && [ "$(cat $D/device 2>/dev/null)" = 0x7551 ] || bad "not an R9700 (1002:7551)"
HW=$(ls -d $D/hwmon/hwmon* 2>/dev/null | head -1); CAP=$(cat $HW/power1_cap 2>/dev/null); say power1_cap_uw "$CAP"
[ "$CAP" = 210000000 ] || bad "power cap is not the recorded 210 W operating condition"
B=$(cat $D/gpu_busy_percent 2>/dev/null); V=$(cat $D/mem_info_vram_used 2>/dev/null); say busy "$B"; say vram_used "$V"
[ -n "$B" ] && [ "$B" -le 5 ] || bad "device busy"; [ -n "$V" ] && [ "$V" -le 536870912 ] || bad "device VRAM in use"
# ROCr enumerates GPU agents in KFD topology node order; find this PCI's position among GPU nodes (operational control only:
# the harness re-verifies identity in-process by PCI bus ID and refuses on any mismatch).
IFS=: read -r dom bus rest <<<"$PCI"; dev=${rest%.*}; fn=${rest#*.}; LOC=$(( (16#$bus << 8) | (16#$dev << 3) | fn ))
idx=-1; i=0; GID=""; UID_HEX=""
for n in $(ls /sys/class/kfd/kfd/topology/nodes | sort -n); do P=/sys/class/kfd/kfd/topology/nodes/$n/properties
  [ "$(awk '$1=="simd_count"{print $2}' $P)" -gt 0 ] 2>/dev/null || continue
  if [ "$(awk '$1=="location_id"{print $2}' $P)" = "$LOC" ] && [ "$(awk '$1=="domain"{print $2}' $P)" = "$((16#$dom))" ]; then idx=$i; GID=$(cat /sys/class/kfd/kfd/topology/nodes/$n/gpu_id)
    UID_DEC=$(awk '$1=="unique_id"{print $2}' $P)   # 64-bit: convert exactly (awk/bash arithmetic would round or overflow)
    UID_HEX=$(python3 -I -c 'import sys; v = int(sys.argv[1]); assert 0 <= v < 2**64; print(format(v, "016x"))' "$UID_DEC") || UID_HEX=""; fi
  i=$((i+1)); done
say rocr_visible_devices "$idx"; say rocr_visible_devices_uuid "GPU-$UID_HEX"; say kfd_gpu_id "$GID"; [ "$idx" -ge 0 ] && [ -n "$UID_HEX" ] || bad "PCI address not found in KFD topology"
others=0; unver=0
if [ -d /sys/class/kfd/kfd/proc ] && [ -r /sys/class/kfd/kfd/proc ] && [ -x /sys/class/kfd/kfd/proc ]; then
  for p in /sys/class/kfd/kfd/proc/*; do f="$p/vram_$GID"; [ -e "$f" ] || continue
    if v=$(cat "$f" 2>/dev/null) && [ -n "$v" ]; then [ "$v" -gt 0 ] && others=$((others+1)); else unver=1; fi; done
else unver=1; fi
say other_kfd_processes_on_gpu "$others"; say kfd_process_table_verifiable "$((1-unver))"
[ "$unver" = 0 ] || bad "KFD process table not fully readable: exclusivity cannot be verified"; [ "$others" = 0 ] || bad "another process holds memory on the allocated GPU"
FREE=$(df -B1 --output=avail "$Q1" | tail -1); SIZE=$(df -B1 --output=size "$Q1" | tail -1); say fs_free_fraction "$(awk -v f=$FREE -v s=$SIZE 'BEGIN{printf "%.4f", f/s}')"
awk -v f=$FREE -v s=$SIZE 'BEGIN{exit !(f/s > 0.21)}' || bad "filesystem within 1% of the 20% reserve"
exit $fail
