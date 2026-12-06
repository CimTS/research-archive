"""Assemble the frozen evaluator's inputs from device records + INDEPENDENT verifier verdicts.
  c: assemble_pilots.py c <cp2_sid> <cp1_sid> <out_dir>      a: assemble_pilots.py a <ap_sid> <out_dir>"""
import json, sys, os
X = "<research-root>/X1/results"
def recs(path): return [json.loads(l) for l in open(path)]
def vres(sid, name): return json.load(open(f"{X}/{sid}/verify/{name}.json"))
def cmin(n, d): return {(1024, 2): 8, (1024, 8): 11, (4096, 2): 8, (4096, 8): 13}[(n, d)]
if sys.argv[1] == "c":
    s2, s1, out = sys.argv[2:5]
    tl = []
    for c in (8, 20):
        for arm in ("C1", "C2"):
            r = vres(s2, f"TL-c{c}-{arm}"); e = {"n": 1024, "c": c, "arm": arm, "fre": r["fre"]}
            if arm == "C1": e["mie"], e["dre"] = r["mie"], r["dre"]
            tl.append(e)
    flagged = vres(s2, "W-c8-C1")["flagged"] and vres(s2, "W-c8-C2")["flagged"]
    pts = []
    for n in (1024, 4096):
        for d in (2, 8):
            for c in (cmin(n, d), 20):
                L = f"G-n{n}-d{d}-c{c}"; R = recs(f"{X}/{s1}/device/{L}/run/q1style.jsonl")
                tm = {r["accounting"]: r["TIMING"] for r in R if r["kind"] == "timing"}
                ph = [r for r in recs(f"{X}/{s1}/device/PHASE-n{n}-d{d}-c{c}/run/q1style.jsonl") if r["kind"] == "phase-split"][0]["result"]
                pts.append({"n": n, "d": d, "c": c, "c_role": "c20" if c == 20 else "min-admitted",
                            "exactness": {arm: vres(s1, f"{L}-{arm}")["verdict"] for arm in ("C1", "C2")},
                            "comparisons": {acc: tm[acc] for acc in ("cold-operand", "amortized")},
                            "c1_recon_conv_share": {acc: ph[acc]["c1_recon_conv_share_median"] for acc in ("cold-operand", "amortized")}})
    obj = {"schema": "atlas.pilot.c.v1", "c_p2": {"tl": tl, "w_negative": {"n": 1024, "c": 8, "label": "CERTIFIED-NEGATIVE", "flagged": flagged}},
           "c_p1": {"points": pts}}
    os.makedirs(out, exist_ok=True); json.dump(obj, open(f"{out}/c_pilot.json", "w"), indent=1)
else:
    sa, out = sys.argv[2:4]; pts = []
    for w in (16, 32):
        for n in (1024, 8192):
            L = f"A-w{w}-n{n}"; R = recs(f"{X}/{sa}/device/{L}/run/q1style.jsonl")
            tm = {r["candidate"]: r["TIMING"] for r in R if r["kind"] == "timing"}
            for cand in ("A1", "A2"):
                pts.append({"w": w, "candidate": cand, "n": n, "seed": 1, "input": "full-range-uniform",
                            "exactness": {a: vres(sa, f"{L}-{a}")["verdict"] for a in ("A0", cand)}, "comparison": tm[cand]})
    os.makedirs(out, exist_ok=True); json.dump({"schema": "atlas.pilot.a.v1", "points": pts}, open(f"{out}/a_pilot.json", "w"), indent=1)
print("assembled", out)
