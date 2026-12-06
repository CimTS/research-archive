"""X1 owner power ruling 1: recompute the frozen C-P1 timing decisions from the recorded block statistics, CPU only.
Two independent computations per (point, accounting):
  (1) FROZEN: the frozen evaluator v2's own eval_timing() (sha256 621d946a..., hash-checked), called unmodified;
  (2) INDEPENDENT: a separate implementation of SPEC §5 / Amendment 1 §4.1 / Amendment 2 §4.2 written here
      (exact binomial median CI, Bonferroni over 7 looks x (R_max+1) schedules, r1 restart rule),
and both compared with the decision the program recorded online. Energy records are not read (provisional).
The interrupted block G-n4096-d2-c20 has no timing record and is listed as VOID, never as a point.
Usage: python3 -I recompute_cp1_timing.py <cp1 session dir> <out.json>"""
import hashlib, importlib.util, json, os, statistics, sys
from fractions import Fraction
from math import comb

EV = "<research-root>/Q1P/evaluator/atlas_pilot_evaluator_v2.py"
src = open(EV, "rb").read()
EV_SHA = hashlib.sha256(src).hexdigest()
assert EV_SHA.startswith("621d946a"), "frozen evaluator hash"
spec = importlib.util.spec_from_file_location("ev2", EV); ev = importlib.util.module_from_spec(spec); spec.loader.exec_module(ev)

# ---------------- independent implementation
LOOKS = [16, 24, 32, 48, 64, 96, 128]; RMAX = 3; ALPHA = Fraction(5, 100)
def rank(R, alpha):          # largest j <= R/2 with P(X <= j-1) * 2 <= alpha, X ~ Bin(R, 1/2): CI = [x_(j), x_(R+1-j)]
    best = 0
    for j in range(1, R // 2 + 1):
        if 2 * Fraction(sum(comb(R, i) for i in range(j)), 2 ** R) <= alpha: best = j
    return best
RK = {b: rank(b, ALPHA / (len(LOOKS) * (RMAX + 1))) for b in LOOKS}
def r1(x):
    m = statistics.fmean(x); d = sum((v - m) ** 2 for v in x)
    return 0.0 if d == 0 else sum((x[i] - m) * (x[i + 1] - m) for i in range(len(x) - 1)) / d
def indep(t):
    target = 0.01 if t["n"] >= 2048 else 0.02
    for s, sc in enumerate(t["schedules"]):
        assert sc["B"] == 50 * 2 ** s
        x = [float(v) for v in sc["block_stats"]]
        a = r1(x[:16])
        if abs(a) > 0.2:
            if s < RMAX: continue
            o = sorted(x[:16]); j = RK[16]
            return dict(status="NON-CONVERGED-AUTOCORRELATION", lo=o[j - 1], hi=o[16 - j], median=statistics.median(x[:16]), look=16, sched=s + 1, r1=a)
        for b in LOOKS:
            o = sorted(x[:b]); j = RK[b]; lo, hi = o[j - 1], o[b - j]; med = statistics.median(x[:b])
            if (hi - lo) / 2 <= target * med or b == 128:
                return dict(status="CONVERGED" if (hi - lo) / 2 <= target * med else "NON-CONVERGED-CHECKPOINT",
                            lo=lo, hi=hi, median=med, look=b, sched=s + 1, r1=a)
    raise SystemExit("schedule list ends without a decision")

d = sys.argv[1]; dev = os.path.join(d, "device")
out = {"evaluator_sha256": EV_SHA, "script_sha256": hashlib.sha256(open(__file__, "rb").read()).hexdigest(),
       "independent_ranks": RK, "frozen_ranks": ev.RANKS, "ranks_agree": RK == ev.RANKS, "points": {}, "void": {}}
for p in sorted(os.listdir(dev)):
    rows = [json.loads(l) for l in open(os.path.join(dev, p, "run", "q1style.jsonl"))]
    tim = [r for r in rows if r["kind"] == "timing"]
    st = open(os.path.join(dev, p, "exit_status")).read().strip()
    if st != "0" or len(tim) != 2:
        out["void"][p] = {"exit_status": st, "timing_records": len(tim), "status": "VOID (interrupted block; not a C-P1 point)"}
        continue
    ent = {}
    for r in tim:
        t = r["TIMING"]; acc = t["accounting"]
        fz = ev.eval_timing(t, f"{p}.{acc}", "C2", "C1", acc)
        ind = indep(t)
        rec_lo, rec_hi = (r["ci"].split("..") + ["", ""])[:2]
        sched_meds = [statistics.median([float(v) for v in s["block_stats"]]) for s in t["schedules"]]
        allb = [float(v) for s in t["schedules"] for v in s["block_stats"]]
        ent[acc] = {
            "frozen": ev.ci_out(fz),
            "independent": {k: (repr(v) if isinstance(v, float) else v) for k, v in ind.items()},
            "frozen_vs_independent_agree": (fz["status"], fz["lo"], fz["hi"], fz["median"], fz["look"]) ==
                                            (ind["status"], ind["lo"], ind["hi"], ind["median"], ind["look"]),
            "online": {"status": r["status_online"], "ci": r["ci"], "ratio_median": r["ratio_median"]},
            "online_status_agrees": r["status_online"] == fz["status"],
            "online_ci_agrees": fz["status"] != "CONVERGED" or (float(rec_lo) == fz["lo"] and float(rec_hi) == fz["hi"]),
            "u_upper_bound": fz["hi"], "u_below_1": fz["hi"] < 1,
            "descriptive": {"C1_unit_s_median": r["C1_unit_s_median"], "C2_unit_s_median": r["C2_unit_s_median"],
                            "units_each": r["units_each"], "schedule_medians": sched_meds,
                            "all_blocks_min": min(allb), "all_blocks_max": max(allb), "all_blocks_n": len(allb),
                            "saving_per_chain_ms": 1e3 * (float(r["C1_unit_s_median"]) - float(r["C2_unit_s_median"]))}}
    out["points"][p] = ent
json.dump(out, open(sys.argv[2], "w"), indent=1)
print("ranks agree:", out["ranks_agree"], RK)
for p, e in out["points"].items():
    for acc, v in e.items():
        f = v["frozen"]
        print(f"{p:16s} {acc:12s} {f['status']:30s} median {float(f['median']):.4f} CI [{float(f['Lo']):.4f}, {float(f['U']):.4f}] look {f['stopping_look_blocks']:3d} sched {f['schedules_used']} "
              f"| indep agree {v['frozen_vs_independent_agree']} online status {v['online_status_agrees']} ci {v['online_ci_agrees']} | u<1 {v['u_below_1']}")
for p, v in out["void"].items(): print(p, v)
