"""Read-only analysis of existing sysfs telemetry (launcher sampler, ~10 Hz) for the C-P1 runs. Usage: analyze_power.py <session device dir> <out.json>"""
import csv, json, os, sys, statistics as st
root = sys.argv[1]; res = {}
def runs_above(t, p, thr):
    out = []; start = None
    for k in range(len(p)):
        if p[k] > thr and start is None: start = k
        if (p[k] <= thr or k == len(p) - 1) and start is not None:
            end = k if p[k] <= thr else k + 1; out.append((t[start], (t[end - 1] - t[start]) + 0.1, end - start, max(p[start:end]))); start = None
    return out
for L in sorted(os.listdir(root)):
    f = os.path.join(root, L, "sysfs-samples.csv")
    if not os.path.exists(f): continue
    rows = [r for r in csv.DictReader(open(f)) if r["power_average_uw"]]
    t = [int(r["t_ns"]) / 1e9 for r in rows]; raw = [int(r["power_average_uw"]) for r in rows]; p = [x / 1e6 for x in raw]
    busy = [int(r["busy_pct"]) for r in rows]; sclk = [int(r["sclk"].split(":")[1].rstrip("Mhz*")) if ":" in r["sclk"] else -1 for r in rows]
    tj = [int(r["temp_junction_mc"]) / 1000 for r in rows]; tm = [int(r["temp_mem_mc"]) / 1000 for r in rows]
    dt = [t[k + 1] - t[k] for k in range(len(t) - 1)]
    changes = [t[k + 1] - t[k] for k in range(len(p) - 1) if raw[k + 1] != raw[k]]
    load = [k for k in range(len(p)) if busy[k] >= 90]
    pl = [p[k] for k in load]
    def roll(win):   # max and mean of time-based rolling means over samples (window seconds), over the whole run
        best = 0.0; j = 0; s = 0.0; q = []
        for k in range(len(p)):
            q.append(p[k]); s += p[k]
            while t[k] - t[j] > win: s -= p[j]; j += 1; q.pop(0)
            if t[k] - t[0] >= win: best = max(best, s / len(q))
        return round(best, 1)
    a210 = runs_above(t, p, 210); a300 = runs_above(t, p, 300); a330 = runs_above(t, p, 330)
    hi = [k for k in load if p[k] > 300]; lo = [k for k in load if p[k] <= 210]
    res[L] = {
        "samples": len(p), "duration_s": round(t[-1] - t[0], 1), "sample_interval_s_median": round(st.median(dt), 4),
        "raw_units": "microwatts", "raw_all_whole_watts": all(x % 1000000 == 0 for x in raw), "raw_min_max_uW": [min(raw), max(raw)],
        "value_change_interval_s_median": round(st.median(changes), 3) if changes else None, "fraction_consecutive_identical": round(1 - len(changes) / max(1, len(p) - 1), 3),
        "load_samples(busy>=90)": len(load), "load_power_W": {"mean": round(st.mean(pl), 1), "median": round(st.median(pl), 1), "p95": round(sorted(pl)[int(0.95 * len(pl))], 1), "max": max(pl)} if pl else None,
        "rolling_mean_max_W": {f"{w}s": roll(w) for w in (0.5, 1, 2, 5, 10, 30, 60)},
        "above_210": {"samples": sum(1 for x in p if x > 210), "fraction": round(sum(1 for x in p if x > 210) / len(p), 4), "episodes": len(a210),
                      "longest_episode_s": round(max((e[1] for e in a210), default=0), 2), "episodes_over_1s": sum(1 for e in a210 if e[1] > 1.0)},
        "above_300": {"samples": sum(1 for x in p if x > 300), "episodes": len(a300), "longest_episode_s": round(max((e[1] for e in a300), default=0), 2),
                      "episodes_over_0.5s": sum(1 for e in a300 if e[1] > 0.5)},
        "above_330_cap_max": {"samples": sum(1 for x in p if x > 330), "episodes": len(a330), "longest_episode_s": round(max((e[1] for e in a330), default=0), 2),
                              "top5": sorted((round(x, 0) for x in p if x > 330), reverse=True)[:5]},
        "sclk_MHz_when_load_power_gt300": round(st.median([sclk[k] for k in hi]), 0) if hi else None,
        "sclk_MHz_when_load_power_le210": round(st.median([sclk[k] for k in lo]), 0) if lo else None,
        "sclk_MHz_load_range": [min(sclk[k] for k in load), max(sclk[k] for k in load)] if load else None,
        "temp_max_C": {"junction": max(tj), "mem": max(tm), "edge": max(int(r["temp_edge_mc"]) / 1000 for r in rows)},
        "lag1_autocorr_load_power": round(sum((pl[k] - st.mean(pl)) * (pl[k + 1] - st.mean(pl)) for k in range(len(pl) - 1)) / sum((x - st.mean(pl)) ** 2 for x in pl), 3) if len(pl) > 2 else None,
    }
    # the program's own 10 s energy windows (in-process 10 Hz samples, trapezoid): mean power per window
    jf = os.path.join(root, L, "run", "q1style.jsonl"); wm = []
    if os.path.exists(jf):
        for l in open(jf):
            r = json.loads(l)
            if r["kind"] == "energy":
                for arm in ("C1", "C2"):
                    wm += [float(w["mean_power_w"]) for w in r["result"][arm]["windows"]]
    res[L]["program_10s_window_mean_W"] = {"windows": len(wm), "max": round(max(wm), 1), "median": round(st.median(wm), 1)} if wm else None
json.dump(res, open(sys.argv[2], "w"), indent=1)
for L, r in res.items():
    print(f"\n{L}: {r['samples']} samples / {r['duration_s']} s; interval {r['sample_interval_s_median']} s; value changes every {r['value_change_interval_s_median']} s; whole-watt raw: {r['raw_all_whole_watts']}")
    print("  load power", r["load_power_W"], " lag1", r["lag1_autocorr_load_power"])
    print("  rolling-mean max", r["rolling_mean_max_W"]); print("  >210", r["above_210"]); print("  >300", r["above_300"]); print("  >330", r["above_330_cap_max"])
    print("  sclk load range", r["sclk_MHz_load_range"], "median sclk at >300 W:", r["sclk_MHz_when_load_power_gt300"], "at <=210 W:", r["sclk_MHz_when_load_power_le210"], " temps", r["temp_max_C"])
    print("  program 10-s window means", r["program_10s_window_mean_W"])
