"""Read-only test of the hypothesis "power1_average is a running average of true power over a window W longer than the sample
spacing". Consecutive samples k-1, k, k+1 (spacing D ~0.12 s) then share all but a slice of length D. With true power >= 0:
  mean power in the newest slice (t_{k-1}, t_k]   >= (A_k - A_{k-1}) * W / D
  mean power in the dropped slice (t_k - W, t_{k+1} - W] >= (A_k - A_{k+1}) * W / D
For each sample above 330 W, report the larger lower bound for several W. If it exceeds what the board can draw for >= D,
that W is inconsistent with the data. Usage: window_bound.py <session device dir> <out.json>"""
import csv, json, os, sys
root = sys.argv[1]; WS = (0.25, 0.5, 1.0, 2.0, 5.0); res = {}
for L in sorted(os.listdir(root)):
    f = os.path.join(root, L, "sysfs-samples.csv")
    if not os.path.exists(f): continue
    rows = [r for r in csv.DictReader(open(f)) if r["power_average_uw"]]
    t = [int(r["t_ns"]) / 1e9 for r in rows]; p = [int(r["power_average_uw"]) / 1e6 for r in rows]
    req = {w: [] for w in WS}; spikes = []
    for k in range(1, len(p) - 1):
        if p[k] <= 330: continue
        spikes.append({"W_reported": p[k], "prev": p[k - 1], "next": p[k + 1]})
        for w in WS:
            b1 = (p[k] - p[k - 1]) * w / (t[k] - t[k - 1]); b2 = (p[k] - p[k + 1]) * w / (t[k + 1] - t[k])
            req[w].append(max(b1, b2))
    if not spikes: res[L] = {"spikes_above_330": 0}; continue
    res[L] = {"spikes_above_330": len(spikes),
              "neighbour_max_W": max(max(s["prev"], s["next"]) for s in spikes),
              "required_slice_mean_power_W": {f"W={w}s": {"min": round(min(v)), "median": round(sorted(v)[len(v) // 2]), "max": round(max(v))} for w, v in req.items()},
              "largest_spike": max(spikes, key=lambda s: s["W_reported"])}
json.dump(res, open(sys.argv[2], "w"), indent=1)
for L, v in res.items():
    if v["spikes_above_330"]:
        print(L, v["spikes_above_330"], "max neighbour", v["neighbour_max_W"], {k: (x["min"], x["median"], x["max"]) for k, x in v["required_slice_mean_power_W"].items()})
