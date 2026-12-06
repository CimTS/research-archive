"""Atlas Q1 final safety verification (owner Q1 authorization s1). Runs the REAL deployable harness and identity shim with the
REAL pinned runtime libraries under strace -f, each case inside bubblewrap: private minimal /dev (no kfd, no dri), no network,
read-only root, and only the per-case output directory writable. Device access is therefore physically impossible here; the test
records ATTEMPTED access (syscalls naming /dev/kfd or /dev/dri/*) and distinguishes it from SUCCESSFUL access (non-negative return).
q1-v4 variant (decimal AMD_LOG_MASK): plain form with the q1-v3 environment (no HIPBLASLT_TENSILE_LIBPATH; dispatch-mark shim preloaded; HIP runtime
kernel log and library logs enabled). Usage: python3 -I safety_strace_v3.py <out-dir>"""
import json
import os
import re
import shutil
import subprocess
import sys

H = os.path.expanduser("~")
STRACE = f"{H}/Project-Atlas/Q1/tools/strace/usr/bin/strace"
HARNESS = f"{H}/Project-Atlas/Q1P/stage/q1-v2/bin/atlas_q1"            # identical bytes to the deployed q1-v2 binary
SHIM = f"{H}/Project-Atlas/Q1P/stage/q1-v2/lib/libatlas_identity_preload.so"
G8 = f"{H}/Project-Atlas/Q0B/stage/atlas-q0b/gemmul8/normal/test/test"  # identical bytes to the deployed Q0B binary
R = f"{H}/Project-Atlas/Q0B/stage/atlas-q0b/rt/opt/rocm/core-10.2"     # identical bytes to the deployed Q0B runtime
OUT = os.path.abspath(sys.argv[1])
UUID06 = "GPU-<redacted-device-uuid>"
# ANY device-node path except the harmless standard nodes (kfd, dri, dxg, accel, ... all count)
DEV_RE = re.compile(r'"(/dev/(?!null"|zero"|u?random"|tty"|shm/|pts/|fd/|stdin"|stdout"|stderr")[^"]+)"')
CHECK_RE = re.compile(r'(/power1_cap|/gpu_busy_percent|/mem_info_vram_used|/class/kfd/kfd/proc|/vram_\d+)')
results, PASS, FAIL = {}, [], []


def check(c, m):
    (PASS if c else FAIL).append(m)
    print(("ok   " if c else "FAIL ") + m, flush=True)


def synth_sys(root):
    dev = f"{root}/bus/pci/devices/<gpu-pci>"
    files = {"vendor": "0x1002", "device": "0x7551", "gpu_busy_percent": "0", "mem_info_vram_used": "59936768", "hwmon/hwmon5/power1_cap": "210000000"}
    for f, v in files.items():
        os.makedirs(os.path.dirname(f"{dev}/{f}"), exist_ok=True)
        open(f"{dev}/{f}", "w").write(v + "\n")
    for nd, loc, gid, simd, uid in ((0, 0, 0, 0, 0), (1, 256, 1111, 128, 1311768467463790320), (2, 512, 2222, 128, 81985529216486895)):
        n = f"{root}/class/kfd/kfd/topology/nodes/{nd}"
        os.makedirs(n, exist_ok=True)
        open(f"{n}/properties", "w").write(f"simd_count {simd}\nlocation_id {loc}\ndomain 0\nunique_id {uid}\n")
        open(f"{n}/gpu_id", "w").write(f"{gid}\n")
    os.makedirs(f"{root}/class/kfd/kfd/proc", exist_ok=True)


def run(name, argv, env, synthetic):
    d = f"{OUT}/{name}"
    os.makedirs(d, exist_ok=True)
    bw = ["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp", "--bind", d, d,
          "--unshare-net", "--unshare-pid", "--unshare-ipc", "--die-with-parent"]
    if synthetic:
        sroot = f"{d}/synthetic-sys"
        synth_sys(sroot)
        bw += ["--ro-bind", sroot, "/sys"]
    trace = f"{d}/strace.log"
    cmd = bw + ["env", "-i"] + [f"{k}={v}" for k, v in env.items()] + \
          [STRACE, "-f", "-ttt", "-s", "256", "-e", "trace=%file,%process,%network,ioctl", "-o", trace, *argv]
    p = subprocess.run(cmd, capture_output=True, text=True)
    open(f"{d}/stdout.txt", "w").write(p.stdout)
    open(f"{d}/stderr.txt", "w").write(p.stderr)
    open(f"{d}/command.json", "w").write(json.dumps(cmd, indent=1))
    lines = open(trace).read().split("\n") if os.path.exists(trace) else []
    attempts, successes, first_attempt, last_check = [], [], None, None
    for i, l in enumerate(lines):
        if CHECK_RE.search(l):
            last_check = i
        m = DEV_RE.search(l)
        if m and not l.endswith("<unfinished ...>"):
            ret = l.rsplit("=", 1)[-1].strip().split(" ")[0] if "=" in l else "?"
            attempts.append(l.strip()[:200])
            if first_attempt is None:
                first_attempt = i
            if re.match(r"^\d+$", ret) and any(s in l for s in ("open", "openat")):
                successes.append(l.strip()[:200])
    sockets = [l.strip()[:160] for l in lines if re.search(r"\b(socket|connect)\(", l)]
    execs = [l.strip()[:160] for l in lines if "execve(" in l]
    kinds = sorted(set(DEV_RE.search(a).group(1) for a in attempts))
    res = {"device_paths_attempted": kinds, "exit": p.returncode, "trace_lines": len(lines), "device_attempts": len(attempts), "device_successes": len(successes),
           "first_device_attempt_line": first_attempt, "last_identity_check_line": last_check, "sockets": sockets[:5],
           "execve": execs[:6], "attempt_examples": attempts[:6], "stderr_tail": p.stderr.strip().split("\n")[-3:]}
    json.dump(res, open(f"{d}/analysis.json", "w"), indent=1)
    results[name] = res
    return res


base_env = {"PATH": f"{R}/bin:/usr/bin:/bin", "HOME": "/tmp", "LD_LIBRARY_PATH": f"{R}/lib:{R}/lib/rocm_sysdeps/lib:{R}/lib/llvm/lib/x86_64-unknown-linux-gnu",
            "ROCM_PATH": R, "HIP_PATH": R, "ROCBLAS_TENSILE_LIBPATH": f"{R}/lib/rocblas/library", 
            "ROCM_KPACK_PATH": f"{R}/.kpack"}
MARKS = f"{H}/Project-Atlas/Q1D/build/real/libatlas_dispatch_marks.so"   # the q1-v3 shim (sha256 recorded in the output)


def v3env(name):
    return {"LD_PRELOAD": MARKS, "AMD_LOG_LEVEL": "3", "AMD_LOG_MASK": "2097280", "ROCBLAS_LAYER": "2", "ROCBLAS_VERBOSE_HIPBLASLT_ERROR": "1",
            "ROCBLAS_LOG_BENCH_PATH": f"{OUT}/{name}/rocblas-bench.log", "HIPBLASLT_LOG_LEVEL": "5", "HIPBLASLT_LOG_FILE": f"{OUT}/{name}/hipblaslt.log"}


def harness(name, *, pci="<gpu-pci>", rocr=UUID06, synthetic=False):
    env = dict(base_env, **v3env(name))
    if rocr is not None:
        env["ROCR_VISIBLE_DEVICES"] = rocr
    out = f"{OUT}/{name}/q1.jsonl"
    return run(name, [HARNESS, "--expect-pci", pci, "--expect-power-cap-uw", "210000000", "--backend-setting", "unset", "--out", out], env, synthetic)


def traced(name, *, synthetic=False):
    """The frozen traced launch form: rocprofv3 (python, from the pinned runtime) runs the real harness as a child with its tool library preloaded."""
    env = dict(base_env, ROCR_VISIBLE_DEVICES=UUID06, ROCBLAS_LAYER="2", HIPBLASLT_LOG_LEVEL="5",
               ROCBLAS_LOG_BENCH_PATH=f"{OUT}/{name}/rocblas-bench.log", HIPBLASLT_LOG_FILE=f"{OUT}/{name}/hipblaslt.log")
    out = f"{OUT}/{name}/q1.jsonl"
    return run(name, ["python3", f"{R}/bin/rocprofv3", "--kernel-trace", "--marker-trace", "--output-format", "csv", "--output-directory", f"{OUT}/{name}/trace",
                      "--output-file", "q1", "--", HARNESS, "--expect-pci", "<gpu-pci>", "--expect-power-cap-uw", "210000000", "--backend-setting", "unset",
                      "--out", out], env, synthetic)


def shim(name, *, rocr=UUID06, synthetic=False, pci="<gpu-pci>"):
    env = dict(base_env, LD_PRELOAD=SHIM, ATLAS_DEVICE_PCI=pci, ATLAS_EXPECT_POWER_CAP_UW="210000000", ATLAS_BACKEND_SETTING="unset",
               ATLAS_IDENTITY_LOG=f"{OUT}/{name}/identity.jsonl")
    if rocr is not None:
        env["ROCR_VISIBLE_DEVICES"] = rocr
    return run(name, [G8, "accuracy_square", "gemm"], env, synthetic)


os.makedirs(OUT, exist_ok=True)
# the sandbox itself: no GPU nodes, no network, only the case directory writable
probe = subprocess.run(["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp", "--bind", OUT, OUT, "--unshare-net",
                        "bash", "-c", "ls /dev; test -e /dev/kfd && echo KFD; test -e /dev/dri && echo DRI; cat /proc/net/dev | tail -n +3 | cut -d: -f1; "
                        f"touch {H}/Project-Atlas/Q1/x 2>&1 | head -1; touch {H}/x 2>&1 | head -1"], capture_output=True, text=True)
open(f"{OUT}/sandbox-probe.txt", "w").write(probe.stdout + probe.stderr)
check("KFD" not in probe.stdout and "DRI" not in probe.stdout, "sandbox has no /dev/kfd and no /dev/dri")
check(probe.stdout.split("\n").count("    lo") <= 1 and "eth" not in probe.stdout and "enp" not in probe.stdout and "wl" not in probe.stdout, "sandbox has only loopback networking (unshared)")
check(probe.stdout.count("Read-only file system") + probe.stderr.count("Read-only file system") >= 2, "paths outside the case directory are read-only")

r = harness("H1_real_sys_expected_card_absent")
check(r["exit"] == 2 and r["device_attempts"] == 0, f"H1 real harness, real /sys, <gpu-pci> absent: identity reject (exit {r['exit']}), device-node attempts {r['device_attempts']} (incl. library load)")
r = harness("H2_real_sys_wrong_card", pci="<other-gpu-pci>", rocr="0")
check(r["exit"] == 2 and r["device_attempts"] == 0, f"H2 real harness expecting this host's own RX 9070 XT (device 0x7550): reject (exit {r['exit']}), device attempts {r['device_attempts']}")
r = harness("H3_rocr_unset", rocr=None)
check(r["exit"] == 2 and r["device_attempts"] == 0, f"H3 real harness, ROCR_VISIBLE_DEVICES unset: reject (exit {r['exit']}), device attempts {r['device_attempts']}")
r = harness("H4_prechecks_pass_synthetic_sys", synthetic=True)
q = [json.loads(l) for l in open(f"{OUT}/H4_prechecks_pass_synthetic_sys/q1.jsonl")] if os.path.exists(f"{OUT}/H4_prechecks_pass_synthetic_sys/q1.jsonl") else []
check(r["exit"] == 2 and r["device_successes"] == 0 and q and q[0]["ok"] is False and q[0]["hip_initialised"] is True and len(q) == 2,
      f"H4 pre-HIP checks pass, HIP initialised, no device available: post-HIP reject (exit {r['exit']}), {r['device_attempts']} attempted / {r['device_successes']} successful device opens, no test records")
check(r["device_attempts"] == 0 or (r["first_device_attempt_line"] is not None and r["last_identity_check_line"] is not None and r["first_device_attempt_line"] > r["last_identity_check_line"]),
      f"H4 first device-node attempt (trace line {r['first_device_attempt_line']}) comes after the last pre-HIP identity check (line {r['last_identity_check_line']})")
r = shim("S1_shim_real_sys_card_absent")
check(r["exit"] == 86 and r["device_attempts"] == 0, f"S1 real GEMMul8 binary + real shim, real /sys, card absent: stopped (exit {r['exit']}), device attempts {r['device_attempts']}")
r = shim("S2_shim_rocr_unset", rocr=None)
check(r["exit"] == 86 and r["device_attempts"] == 0, f"S2 real GEMMul8 + shim, ROCR unset: stopped (exit {r['exit']}), device attempts {r['device_attempts']}")
r = shim("S3_shim_prechecks_pass_synthetic_sys", synthetic=True)
ident = [json.loads(l) for l in open(f"{OUT}/S3_shim_prechecks_pass_synthetic_sys/identity.jsonl")] if os.path.exists(f"{OUT}/S3_shim_prechecks_pass_synthetic_sys/identity.jsonl") else []
check(r["exit"] == 86 and r["device_successes"] == 0 and ident and ident[0]["ok"] is False and ident[0]["first_gated_call"] != "",
      f"S3 shim pre-HIP checks pass, no device: stopped after post-HIP check (exit {r['exit']}), first gated call {ident[0]['first_gated_call'] if ident else '?'}, {r['device_attempts']} attempted / {r['device_successes']} successful")
check(r["device_attempts"] == 0 or (r["first_device_attempt_line"] is not None and r["last_identity_check_line"] is not None and r["first_device_attempt_line"] > r["last_identity_check_line"]),
      f"S3 first device-node attempt (line {r['first_device_attempt_line']}) comes after the shim's last pre-HIP check (line {r['last_identity_check_line']})")
check(all(v["device_successes"] == 0 for v in results.values()), "no case opened any device node successfully")
check(all(not v["sockets"] or all("AF_UNIX" in s or "AF_NETLINK" in s for s in v["sockets"]) for v in results.values()), "no IP network socket in any case")
results["_marks_shim_sha256"] = __import__("hashlib").sha256(open(MARKS, "rb").read()).hexdigest()
json.dump(results, open(f"{OUT}/summary.json", "w"), indent=1)
print(f"safety_strace: {len(PASS)} passed, {len(FAIL)} failed")
sys.exit(1 if FAIL else 0)
