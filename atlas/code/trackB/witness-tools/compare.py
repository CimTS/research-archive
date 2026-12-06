"""Compare device witness results against WITNESS-FREEZE.json. Usage: compare.py <freeze.json> <device run dir> <out.json>
Every entry of C, every stored shift, input hashes from the device record; contracts recomputed exactly from OBSERVED outputs."""
import json, math, struct, sys, os
from fractions import Fraction as Fr
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wcommon import S, astar, sha
from contracts import evaluate
fz = json.load(open(sys.argv[1])); RD = sys.argv[2]
rec = {r["id"]: r for r in (json.loads(l) for l in open(os.path.join(RD, "q1style.jsonl"))) if r.get("kind") == "witness-call"}
ident = [json.loads(l) for l in open(os.path.join(RD, "q1style.jsonl"))][0]
pce = open(os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), "evidence", "pc_expected.f64"), "rb").read()
CS = [tuple(map(int, l.split())) for l in open(os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), "evidence", "pc_exact_C_S.txt"))]
out = {"identity_ok": ident.get("ok"), "calls": []}
def bits(x): return "%016x" % struct.unpack("<Q", struct.pack("<d", x))[0]
for c in fz["calls"]:
    r = rec.get(c["id"]); res = {"id": c["id"], "mode": c["mode"], "N": c["N"], "D": c["D"]}
    if r is None: res["status"] = "MISSING"; out["calls"].append(res); continue
    d = os.path.join(RD, c["id"]); Cb = open(os.path.join(d, "C.f64"), "rb").read()
    sA = struct.unpack("<256h", open(os.path.join(d, "sftA.i16"), "rb").read()); sB = struct.unpack("<256h", open(os.path.join(d, "sftB.i16"), "rb").read())
    C = struct.unpack("<%dd" % (S * S), Cb)                     # column-major: C[i + j*S]
    res["inputs_match_freeze"] = (r["A_sha256"], r["B_sha256"]) == (c["A_sha256"], c["B_sha256"]); res["C_file_matches_record"] = sha(Cb) == r["C_sha256"]
    res["memory_saving_after"] = r["memory_saving_after"]; res["nonfinite"] = sum(1 for x in C if not math.isfinite(x))
    if c["class"] == "W1":
        p = c["predicted"]; a = Fr(astar(c["D"]))
        col0 = [C[i] for i in range(S)]; rest = [C[i + j * S] for j in range(1, S) for i in range(S)]
        m0 = sum(1 for x in col0 if bits(x) != p["C_i0_bits"]); m1 = sum(1 for x in rest if bits(x) != p["C_ij_bits(j>=1)"])
        mA = sum(1 for v in sA if v != p["sftA_all"]); mB0 = int(sB[0] != p["sftB_0"]); mB = sum(1 for v in sB[1:] if v != p["sftB_rest"])
        res.update({"C_col0_bit_mismatches": m0, "C_cols_ge1_bit_mismatches": m1, "sftA_mismatches": mA, "sftB0_mismatch": mB0, "sftB_rest_mismatches": mB,
                    "observed": {"C_i0_hex_distinct": sorted({x.hex() for x in col0}), "C_ij_hex_distinct": sorted({x.hex() for x in rest})[:4],
                                 "sftA_distinct": sorted(set(sA)), "sftB0": sB[0], "sftB_rest_distinct": sorted(set(sB[1:]))}})
        v0 = [evaluate(x, a, a, S) for x in set(col0)]; v1 = [evaluate(x, 255 + a, 255 + a, S) for x in set(rest)]
        obs = {k: all(v[k] for v in v0 + v1) for k in ("FAITH", "CW2", "CWG")}
        res["observed_contracts"] = obs; res["observed_rho_col0_max"] = max(float(v["rho"]) for v in v0 if v["rho"] is not None) if v0 else None
        res["observed_violations"] = [k for k in ("FAITH", "CW2", "CWG") if not obs[k]]
        res["violations_as_predicted"] = res["observed_violations"] == c["expected_violation"]
        exact = m0 == 0 and m1 == 0 and mA == 0 and mB0 == 0 and mB == 0
    else:
        mis = sum(1 for k in range(S * S) if Cb[8 * k:8 * k + 8] != pce[8 * k:8 * k + 8])
        obs = {"FAITH": True, "CW2": True, "CWG": True}; maxrho = Fr(0)
        for k in range(S * S):
            Cn, Sn = CS[k]; v = evaluate(C[k], Fr(Cn, 2**124), Fr(Sn, 2**124), S)
            for kk in obs: obs[kk] = obs[kk] and v[kk]
            if v["rho"] is not None: maxrho = max(maxrho, v["rho"])
        res.update({"C_bit_mismatches_vs_RN": mis, "observed_contracts": obs, "observed_rho_max": float(maxrho),
                    "observed_violations": [k for k in obs if not obs[k]], "observed_shifts": {"sftA_range": [min(sA), max(sA)], "sftB_range": [min(sB), max(sB)]}})
        res["violations_as_predicted"] = res["observed_violations"] == []
        exact = mis == 0
    ok_env = res["inputs_match_freeze"] and res["C_file_matches_record"] and res["nonfinite"] == 0 and not res["memory_saving_after"]
    if not ok_env: res["status"] = "UNEXPECTED-HARDWARE-OR-HARNESS"
    elif exact: res["status"] = "MATCH"
    elif c["class"] == "W1" and res["sftA_mismatches"] in (0, S) and len(set(sA)) == 1 and abs(sA[0] - c["predicted"]["sftA_all"]) == 1: res["status"] = "SHIFT-OFF-BY-ONE (closed-form check required)"
    else: res["status"] = "DISCREPANCY"
    res["classification"] = ("mathematical-contract-violation" if res["status"] == "MATCH" and res["observed_violations"] else
                             "no violation (as predicted)" if res["status"] == "MATCH" else res["status"])
    out["calls"].append(res)
out["summary"] = {s: sum(1 for x in out["calls"] if x["status"] == s) for s in sorted({x["status"] for x in out["calls"]})}
out["all_match"] = all(x["status"] == "MATCH" for x in out["calls"]) and len(out["calls"]) == len(fz["calls"])
json.dump(out, open(sys.argv[3], "w"), indent=1); print(json.dumps(out["summary"]), "all_match =", out["all_match"])
