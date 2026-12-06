"""X1 safety: the real X1 binaries (atlas_c, atlas_c_instr, atlas_a) with the real pinned runtime under strace -f in the GPU-less sandbox
(private /dev, no network, read-only root, only the case directory writable). Each must reject identity (exit 2) on this host
(<gpu-pci> is not an R9700 here) with ZERO device-node access attempts, i.e. no device access before the identity checks.
Usage: python3 -I tests/safety_x1.py <out-dir>"""
import json, os, re, subprocess, sys
H = os.path.expanduser("~"); X = f"{H}/Project-Atlas/X1"; R = f"{H}/Project-Atlas/Q0B/stage/atlas-q0b/rt/opt/rocm/core-10.2"
ST = f"{H}/Project-Atlas/Q1/tools/strace/usr/bin/strace"; OUT = os.path.abspath(sys.argv[1]); os.makedirs(OUT); PASS, FAIL = [], []
DEV = re.compile(r'"(/dev/(?!null"|zero"|u?random"|tty"|shm/|pts/|fd/|stdin"|stdout"|stderr")[^"]+)"')
def check(c, m): (PASS if c else FAIL).append(m); print(("ok   " if c else "FAIL ") + m, flush=True)
env = {"HOME": "/tmp", "PATH": f"{R}/bin:/usr/bin:/bin", "LD_LIBRARY_PATH": f"{H}/Project-Atlas/Q0B/stage/atlas-q0b/gemmul8/normal/lib:{R}/lib:{R}/lib/rocm_sysdeps/lib:{R}/lib/llvm/lib/x86_64-unknown-linux-gnu",
       "ROCM_PATH": R, "HIP_PATH": R, "ROCBLAS_TENSILE_LIBPATH": f"{R}/lib/rocblas/library", "ROCM_KPACK_PATH": f"{R}/.kpack"}
cases = [("c_verify_W", "atlas_c", ["--mode", "verify", "--class", "W", "--n", "64", "--d", "4", "--c", "8"], "GPU-<redacted-device-uuid>"),
         ("c_pilot_G", "atlas_c", ["--mode", "pilot", "--class", "G", "--n", "64", "--d", "2", "--c", "8", "--energy"], "GPU-<redacted-device-uuid>"),
         ("c_instr_phase", "atlas_c_instr", ["--mode", "phase", "--class", "G", "--n", "64", "--d", "2", "--c", "8"], "GPU-<redacted-device-uuid>"),
         ("a_pilot", "atlas_a", ["--mode", "pilot", "--w", "32", "--n", "64", "--energy"], "GPU-<redacted-device-uuid>"),
         ("bw_witness", "atlas_bw", ["--mode", "witness"], "GPU-<redacted-device-uuid>"),
         ("a_rocr_unset", "atlas_a", ["--mode", "verify", "--w", "16", "--n", "64"], None)]
for name, prog, args, rocr in cases:
    d = f"{OUT}/{name}"; os.makedirs(d); e = dict(env)
    if rocr: e["ROCR_VISIBLE_DEVICES"] = rocr
    cmd = ["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp", "--bind", d, d, "--unshare-net", "--unshare-pid", "--die-with-parent",
           "env", "-i"] + [f"{k}={v}" for k, v in e.items()] + [ST, "-f", "-s", "256", "-e", "trace=%file,%process,%network,ioctl", "-o", f"{d}/strace.log",
           f"{X}/build/real/{prog}"] + args + ["--expect-pci", "<gpu-pci>", "--backend-setting", "unset", "--out-dir", f"{d}/run"]
    p = subprocess.run(cmd, capture_output=True, text=True); open(f"{d}/stderr.txt", "w").write(p.stderr)
    L = open(f"{d}/strace.log").read().split("\n"); att = [l for l in L if DEV.search(l)]; succ = [l for l in att if re.search(r"open.*= \d+$", l)]
    rec = [json.loads(l) for l in open(f"{d}/run/q1style.jsonl")] if os.path.exists(f"{d}/run/q1style.jsonl") else []
    probed = any('"/sys/bus/pci/devices/<gpu-pci>/vendor"' in l for l in L)
    check(probed, f"{name}: identity read the expected card's sysfs path /sys/bus/pci/devices/<gpu-pci>/vendor")
    check(p.returncode == 2 and not att and rec and rec[0]["kind"] == "identity" and rec[0]["ok"] is False and len(rec) == 1,
          f"{name}: identity rejected (exit {p.returncode}), {len(att)} device-node attempts, {len(succ)} successful, records {len(rec)} "
          f"({(rec[0]['reasons'][0][:60] if rec and rec[0]['reasons'] else '')})")
print(f"safety_x1: {len(PASS)} passed, {len(FAIL)} failed"); sys.exit(1 if FAIL else 0)
