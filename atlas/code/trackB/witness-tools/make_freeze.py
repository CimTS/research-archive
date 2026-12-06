"""Build WITNESS-FREEZE.json from the independent review's bit-level predictions (trackB-review/out_predict_hw.txt) and the
independently regenerated inputs. Usage: make_freeze.py <harness-input-hashes.txt> <pc_expected.f64> <out.json>"""
import json, sys, os, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wcommon import *
from contracts import evaluate
R = os.path.join(X1, "trackB-review"); W = os.path.join(X1, "trackB-witness")
pred = {}
for line in open(os.path.join(R, "out_predict_hw.txt")):
    t = line.split()
    if len(t) == 13 and t[0] in ("fast", "accurate") and t[1] == "256":
        pred[(int(t[2]), int(t[3]), t[0])] = {"s": int(t[4]), "t0": int(t[5]), "t1": int(t[6]), "C0_hex": t[7], "rho0_printed": t[8],
                                              "FAITH": t[9] == "ok", "CW2": t[10] == "ok", "CWG": t[11] == "ok", "C1_hex": t[12]}
harness = {l.split()[0]: (l.split()[1], l.split()[2]) for l in open(sys.argv[1])}
pce = open(sys.argv[2], "rb").read()
fz = []
for c in calls():
    A, B, _, _ = inputs(c); ha, hb = sha(colmajor_bytes(A)), sha(colmajor_bytes(B))
    assert harness[c["id"]] == (ha, hb), ("harness inputs differ from the independent regeneration", c["id"])
    e = dict(c); e["A_sha256"] = ha; e["B_sha256"] = hb; e["shape"] = "256x256x256"; e["alpha"] = 1; e["beta"] = 0
    if c["class"] == "W1":
        p = pred[(c["N"], c["D"], c["mode"])]; a = Fr(astar(c["D"]))
        c0, c1 = float.fromhex(p["C0_hex"]), float.fromhex(p["C1_hex"])
        v0 = evaluate(c0, a, a, S); v1 = evaluate(c1, 255 + a, 255 + a, S)
        assert (v0["FAITH"], v0["CW2"], v0["CWG"]) == (p["FAITH"], p["CW2"], p["CWG"]), ("reviewer flags disagree with exact evaluation", c["id"])
        e["input"] = "A[i][l] = 1 (l < 255), A[i][255] = a* = (2^53-1) 2^(-D-52); B[l][0] = [l = 255]; B[l][j>=1] = 1. C(i,0) = a*, C(i,j>=1) = 255 + a*"
        e["predicted"] = {"sftA_all": -p["s"], "sftB_0": -p["t0"], "sftB_rest": -p["t1"], "C_i0_hex": p["C0_hex"], "C_ij_hex(j>=1)": p["C1_hex"],
                          "C_i0_bits": "%016x" % ufloat_bits(c0), "C_ij_bits(j>=1)": "%016x" % ufloat_bits(c1)}
        e["expected_contracts_col0"] = {"FAITH": v0["FAITH"], "CW2": v0["CW2"], "CWG": v0["CWG"], "rho": str(v0["rho"]), "rho_float": float(v0["rho"])}
        e["expected_contracts_cols_ge1"] = {"FAITH": v1["FAITH"], "CW2": v1["CW2"], "CWG": v1["CWG"], "rho_float": float(v1["rho"])}
        e["expected_violation"] = [k for k in ("FAITH", "CW2", "CWG") if not (v0[k] and v1[k])]
        e["prediction_source"] = "independent review, bit-exact model of pinned GEMMul8 (trackB-review/model/predict_hw.py)"
    else:
        e["input"] = ("A[i][l] = s*(2^52+f)*2^(e-52): f = UNI(1,4000,i,l,0,2^26-1)*2^26 + UNI(1,4003,i,l,0,2^26-1), e = UNI(1,4001,i,l,-10,10), "
                      "s = -1 iff UNI(1,4002,i,l,0,1) = 1; B[l][j] likewise with streams 4010, 4013, 4011, 4012. Row/column exponent spread <= 20; all entries normal (D3).")
        e["predicted"] = {"C": "RN(C) in every entry (positive claim, review row 4: correctly rounded when spread <= sigma - 52 = 21)", "expected_file_sha256": sha(pce)}
        e["expected_contracts"] = {"FAITH": True, "CW2": True, "CWG": True}; e["expected_violation"] = []
        e["prediction_source"] = "positive claim of the review (proof); RN(C) from tools/exact_pc.py (two independent exact methods)"
    fz.append(e)
mh = {}
for root, _, fs in os.walk(os.path.join(W, "reference-model")):
    for f in sorted(fs): p = os.path.join(root, f); mh[os.path.relpath(p, W)] = sha(open(p, "rb").read())
doc = {"schema": "atlas.trackB.witness-freeze.v1", "frozen_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
       "authorization_sha256": sha(open(os.path.join(W, "OWNER-TRACKB-WITNESS-AUTHORIZATION.md"), "rb").read()),
       "amendment_sha256": sha(open(os.path.join(W, "PROTOCOL-AMENDMENT-6.md"), "rb").read()),
       "review_sha256": sha(open(os.path.join(R, "TRACKB-INDEPENDENT-REVIEW.md"), "rb").read()),
       "reference_model_files": mh, "tools": {f: sha(open(os.path.join(W, "tools", f), "rb").read()) for f in sorted(os.listdir(os.path.join(W, "tools"))) if f.endswith(".py")},
       "gemmul8": {"revision": "d8d390125964c7f1c60d5f1e0e5d9656e5614852", "library": "Q0B stage gemmul8/normal/lib/libgemmul8.so (Q0B manifest)",
                   "settings": "Backend INT8, op N/N, alpha 1, beta 0 (C pre-zeroed), set_memory_saving(false) asserted, workA = workB = nullptr, all skip flags false"},
       "decision_rule": ["MATCH: every output bit and every stored shift equals the prediction -> the device implements the analysed algorithm on this path",
                         "SHIFT-OFF-BY-ONE-CONSISTENT: shifts differ by +-1 but outputs follow the closed form with the observed shift -> analysis right, constants move by one spread value",
                         "DISCREPANCY: anything else -> implementation discrepancy; investigate before any comparison"],
       "classification": {"mathematical-contract-violation": "the device output equals the prediction and the prediction violates the contract",
                          "implementation-defect": "the device output differs from the bit-exact model of the pinned source, with consistent, finite, deterministic outputs",
                          "unexpected-hardware-behaviour": "nonfinite outputs, rows that should be identical but differ, workspace or runtime errors, or identity/exclusivity faults"},
       "calls": fz}
json.dump(doc, open(sys.argv[3], "w"), indent=1, sort_keys=True); print(len(fz), "calls frozen")
