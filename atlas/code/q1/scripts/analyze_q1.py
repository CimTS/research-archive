"""Summarize the physical Q1 plain runs (read-only over the fetched, hash-verified results)."""
import collections, csv, json, os, sys
B = sys.argv[1]; out = {}
runs = {s: [json.loads(l) for l in open(f"{B}/target/{s}-plain/q1.jsonl")] for s in ("unset", "1", "0")}
idr = runs["unset"][0]
out["identity_unset"] = {k: idr[k] for k in idr if k not in ("loaded_libraries", "prev_hash", "record_hash")}
out["loaded_libraries_unset"] = idr.get("loaded_libraries")
out["identity_equal_across_settings_except_backend"] = all(
    {k: v for k, v in r[0].items() if k not in ("backend_setting", "backend_env", "prev_hash", "record_hash", "t_ns", "time", "pid", "sysfs", "busy", "vram_used")} ==
    {k: v for k, v in idr.items() if k not in ("backend_setting", "backend_env", "prev_hash", "record_hash", "t_ns", "time", "pid", "sysfs", "busy", "vram_used")}
    for r in runs.values())
table = collections.OrderedDict()
for s, R in runs.items():
    for r in R[1:-1]:
        key = (r.get("path"), r.get("test_id"))
        table.setdefault(key, {})[s] = {k: r.get(k) for k in ("outcome", "class", "required_core", "api_status", "sync_status", "output_sha256", "expected_sha256", "observed", "mismatches", "first_mismatch", "guard_ok", "inputs_ok", "derived_from", "last_error_after", "m", "n", "k", "batch") if k in r}
out["tests"] = [{"path": p, "id": t, **{s: v for s, v in d.items()}} for (p, t), d in table.items()]
out["output_identical_across_settings"] = {f"{p}|{t}": len({(d[s].get("output_sha256")) for s in d}) == 1 for (p, t), d in table.items()}
out["summaries"] = {s: R[-1] for s, R in runs.items()}
sens = {}
for s in runs:
    rows = list(csv.DictReader(open(f"{B}/target/{s}-plain/sysfs-samples.csv")))
    num = lambda k: [int(r[k]) for r in rows if (r.get(k) or "").isdigit()]
    p, t, b, v = num("power_average_uw"), num("temp_edge_mc"), num("busy_pct"), num("vram_used")
    sens[s] = {"samples": len(rows), "duration_s": (int(rows[-1]["t_ns"]) - int(rows[0]["t_ns"])) / 1e9, "power_w_max": max(p) / 1e6, "power_w_mean": sum(p) / len(p) / 1e6,
               "temp_c_max": max(t) / 1000, "busy_max": max(b), "vram_used_max_mib": max(v) / 2**20,
               "energy_j_approx": sum(p) / 1e6 * ((int(rows[-1]["t_ns"]) - int(rows[0]["t_ns"])) / 1e9) / len(p)}
    sens[s]["start"], sens[s]["end"] = open(f"{B}/target/{s}-plain/start.txt").read().strip(), open(f"{B}/target/{s}-plain/end.txt").read().strip()
    sens[s]["stderr_lines"] = collections.Counter(l.strip() for l in open(f"{B}/target/{s}-plain/stderr.txt") if l.strip()).most_common(8)
out["sensors"] = sens
json.dump(out, open(f"{B}/analysis.json", "w"), indent=1, default=str)
print(json.dumps({"identity_keys": sorted(out["identity_unset"]), "identity_equal": out["identity_equal_across_settings_except_backend"],
                  "n_tests": len(out["tests"]), "not_identical": [k for k, v in out["output_identical_across_settings"].items() if not v], "sensors": sens}, indent=1, default=str))
