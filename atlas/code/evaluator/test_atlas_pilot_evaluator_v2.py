#!/usr/bin/env python3
"""CPU-only tests for atlas_pilot_evaluator.py (PROTOCOL-AMENDMENT-2 section 6).

Synthetic inputs only; deterministic; standard library only; exits non-zero on any failure.
Run from anywhere:  python3 -I Q1P/evaluator/test_atlas_pilot_evaluator.py
(temporary directories are created under $TMPDIR and removed afterwards)

Contains its own generator of valid synthetic Q1 JSONL files (correct hash chain), written
independently of the evaluator: it re-implements the record format, the hash chain and the
qualification counts, so a shared bug would have to be made twice.
"""
import copy
import hashlib
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
EVAL = os.path.join(HERE, "atlas_pilot_evaluator_v2.py")
EVAL_SHA = hashlib.sha256(open(EVAL, "rb").read()).hexdigest()
DUMMY_AMENDMENT_SHA = "a" * 64

RESULTS = []
NEG = []


def check(name, cond, detail="", negative=False):
    RESULTS.append((name, bool(cond)))
    if negative:
        NEG.append(name)
    tag = "ok  " if cond else "FAIL"
    print(f"[{tag}] {'(neg) ' if negative else ''}{name}" + (f" :: {detail}" if detail and not cond else ""))


def canonical(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


# ============================================================ synthetic Q1 generator
INT_PATHS = ["hipblasGemmEx.i8i32.TN", "hipblasGemmStridedBatchedEx.i8i32.TN"]
FP_PATHS = ["hipblasDgemm.NN", "hipblasSgemm.NN"]
INT_VALID = ["V1", "V2", "V3", "V4", "V5", "V6", "V7", "V8"] + [f"R{i}" for i in range(1, 8)]
INT_CORE = {"V1", "V2", "V3", "V4", "V5", "V7", "V8", "R1", "R2", "R3", "R5"}
INT_CTRL = ["N1", "N2", "N3", "N4", "N5", "N6"]
FP_VALID = [f"F{i}" for i in range(1, 7)] + ["FX1", "FX2", "FX3", "FX4"]
FP_CORE = {"F1", "F2", "F3", "F4", "FX1", "FX2", "FX3", "FX4"}
WRAP = {"N1": -2147483648, "N2": 2147468416, "N3": -2147471591, "N4": 2147471591, "N6": -2147483648,
        "D1": 16777216}


def default_tests(path, setting):
    def rec(tid, cls, outcome, core=False, status=0, observed=None):
        return {"kind": "test", "path": path, "backend_setting": setting, "test_id": tid, "class": cls,
                "required_core": core, "outcome": outcome, "api_status": status, "observed": observed,
                "m": 32, "n": 32, "note": "extra field ignored by the evaluator"}
    out = [rec("PROBE", "probe", "PROBE-OK")]
    if path in INT_PATHS:
        for t in INT_VALID:
            out.append(rec(t, "valid", "UNSUPPORTED-DOC" if t == "V6" else "PASS", t in INT_CORE))
        for t in INT_CTRL:
            if t == "N5":
                out.append(rec(t, "control", "UNSUPPORTED-DOC"))
            else:
                out.append(rec(t, "control", "OBSERVED-WRAP", observed=str(WRAP[t])))
        out.append(rec("D1", "discriminator", "OBSERVED-WRAP", observed="16777216"))
        out.append(rec("RES-N1", "residue", "OBSERVED-WRAP", observed="mod256 0; mod255 127"))
    else:
        for t in FP_VALID:
            out.append(rec(t, "valid", "PASS", t in FP_CORE, observed="max ratio 0.5"))
    return out


def gen_summary(tests):
    """independent re-implementation of the counts and qualification rule"""
    paths = {}
    for p in INT_PATHS + FP_PATHS:
        final = {}
        for t in tests:
            if t["path"] == p:
                final[t["test_id"]] = t
        valid = [t for t in final.values() if t["class"] == "valid"]
        n_pass = sum(t["outcome"] == "PASS" for t in valid)
        n_fail = sum(t["outcome"] == "FAIL" for t in valid)
        n_ua = sum(t["outcome"] in ("UNSUPPORTED-API", "SKIPPED-PROBE-UNSUPPORTED") for t in valid)
        n_ud = sum(t["outcome"] == "UNSUPPORTED-DOC" for t in valid)
        n_inv = sum(t["outcome"] == "INVALID-TEST" for t in valid)
        core_ok = all(t["outcome"] == "PASS" for t in valid if t["required_core"])
        any_pending = any(t["outcome"] == "INVALID-TEST" for t in final.values())
        q = n_pass > 0 and core_ok and n_fail == 0 and not any_pending
        paths[p] = {"qualified": q, "pass": n_pass, "fail": n_fail, "unsupported_api": n_ua,
                    "unsupported_doc": n_ud, "invalid": n_inv}
    return {"kind": "summary", "paths": paths}


def identity(setting, **kw):
    r = {"kind": "identity", "ok": True, "reasons": [], "expected_pci": "<gpu-pci>",
         "hip_pci": "<gpu-pci>", "uuid": "GPU-synthetic-0001", "gcn_arch": "gfx1201",
         "power_cap_uw": 210000000, "backend_setting": setting, "binary_sha256": "b" * 64,
         "suite_sha256": "c" * 64, "rocr_visible_devices": "synthetic"}
    r.update(kw)
    return r


def chain_lines(records):
    prev = "0" * 64
    lines = []
    for i, r in enumerate(records):
        r = dict(r)
        r["seq"] = i
        r["prev_hash"] = prev
        r.pop("record_hash", None)
        h = hashlib.sha256((prev + "\n" + canonical(r)).encode("utf-8")).hexdigest()
        r["record_hash"] = h
        prev = h
        lines.append(canonical(r))
    return lines


def q1_records(setting, mutate=None, summary_override=None, ident_kw=None):
    tests = []
    for p in INT_PATHS + FP_PATHS:
        tests += default_tests(p, setting)
    if mutate:
        tests = mutate(tests)
    summ = gen_summary(tests)
    if summary_override:
        summary_override(summ)
    return [identity(setting, **(ident_kw or {}))] + tests + [summ]


def set_outcome(path, tid, outcome, status=0, observed=None):
    def m(tests):
        for t in tests:
            if t["path"] == path and t["test_id"] == tid:
                t["outcome"] = outcome
                t["api_status"] = status
                t["observed"] = observed
        return tests
    return m


def compose(*fs):
    def m(tests):
        for f in fs:
            tests = f(tests)
        return tests
    return m


# ============================================================ timing / pilot builders
def r1(x):
    m = sum(x) / len(x)
    den = sum((v - m) ** 2 for v in x)
    return sum((x[i] - m) * (x[i + 1] - m) for i in range(len(x) - 1)) / den


def low_r1_perm(n, seed):
    rng = random.Random(seed)
    while True:
        p = list(range(n))
        rng.shuffle(p)
        if abs(r1(p)) < 0.1:
            return p


PERM16 = low_r1_perm(16, 11)
PERM24 = low_r1_perm(24, 12)


def blocks16(anchor, step=0.001, idx=14, trend=False):
    """16 values anchor + (k - idx)*step, k = 0..15. Sorted value k+1 is exactly anchor at k = idx.
    Ranks 2..15 (alpha/28): Lo = sorted[1], U = sorted[14]. Low r1 order unless trend=True."""
    vals = [anchor + (k - idx) * step for k in range(16)]
    order = list(range(16)) if trend else PERM16
    return [repr(vals[k]) for k in order]


def timing(num, den, acc, n, schedules):
    return {"numerator": num, "denominator": den, "accounting": acc, "n": n, "B_initial": 50,
            "schedules": [{"B": 50 * 2 ** s, "block_stats": bs} for s, bs in enumerate(schedules)]}


def c_pilot(u_by_point=None, share="0.001", ec1_override=None, c3_u=(0.9, 0.9)):
    """u_by_point: dict (n, d, role) -> U value (default 0.9 everywhere)."""
    pts = []
    for n in (1024, 4096):
        for d in (2, 8):
            for role, c in (("min-admitted", 10), ("c20", 20)):
                U = (u_by_point or {}).get((n, d, role), 0.9)
                comps = {acc: timing("C2", "C1", acc, n, [blocks16(U)]) for acc in ("cold-operand", "amortized")}
                pts.append({"n": n, "d": d, "c": c, "c_role": role, "exactness": {"C1": "PASS", "C2": "PASS"},
                            "comparisons": comps,
                            "c1_recon_conv_share": {"cold-operand": share, "amortized": share}})
    tl = []
    for c in (8, 20):
        tl.append({"n": 1024, "c": c, "arm": "C1", "fre": "PASS", "mie": "PASS", "dre": "PASS"})
        tl.append({"n": 1024, "c": c, "arm": "C2", "fre": "PASS"})
    obj = {"schema": "atlas.pilot.c.v1", "c_p1": {"points": pts},
           "c_p2": {"tl": tl, "w_negative": {"n": 1024, "c": 8, "label": "CERTIFIED-NEGATIVE", "flagged": True}},
           "c_p3": {"n": 1024, "d": 8, "c": 20, "contract": "R-odd(173)", "exactness": {"C1": "PASS", "C3": "PASS"},
                    "comparisons": {"cold-operand": timing("C3", "C1", "cold-operand", 1024, [blocks16(c3_u[0])]),
                                    "amortized": timing("C3", "C1", "amortized", 1024, [blocks16(c3_u[1])])}}}
    if ec1_override:
        ec1_override(obj)
    return obj


def a_pilot(spec=None):
    """spec: dict (w, cand, n) -> (anchor, idx) for blocks16; default U = 0.9"""
    pts = []
    for w in (16, 32):
        for cand in ("A1", "A2"):
            for n in (1024, 8192):
                anchor, idx = (spec or {}).get((w, cand, n), (0.9, 14))
                pts.append({"w": w, "candidate": cand, "n": n, "seed": 1, "input": "full-range-uniform",
                            "exactness": {"A0": "PASS", cand: "PASS"},
                            "comparison": timing(cand, "A0", "end-to-end", n, [blocks16(anchor, idx=idx)])})
    return {"schema": "atlas.pilot.a.v1", "points": pts}


MODES = ("fast", "accurate")
NS = tuple(range(12, 21))
SHAPES = [(n, n, n) for n in (256, 512, 1024, 4096, 8192, 16384)] + [(32, 32, 131072), (32, 32, 131073),
                                                                     (32, 32, 262144)]
KB = SHAPES[-3:]
CLASSES = ("phi0.5", "phi1", "phi2", "phi4", "normal", "cancellation", "wide-exponent", "adversarial-truncation",
           "subnormal-output")


def mhash(*parts):
    return hashlib.sha256(("|".join(map(str, parts))).encode()).hexdigest()


def b2rec(seq, mode, N, shape, cls, seed, ratio, role):
    m, n, k = shape
    sampled = shape not in KB and n > 1024
    return {"seq": seq, "mode": mode, "N": N, "m": m, "n": n, "k": k, "input_class": cls, "alpha": "1",
            "beta": "0", "seed": seed, "a_sha256": mhash(role, "A", seed, mode, N, shape, cls),
            "b_sha256": mhash(role, "B", seed, mode, N, shape, cls),
            "verification": "sampled" if sampled else "exhaustive-exact",
            "entries_checked": 4096 + 8 * n if sampled else m * n, "max_ratio": ratio, "zero_den_nonzero_err": 0}


def tau_table_sha(cal):
    """independent re-implementation of the tau table and its hash (Amendment 2 section 5.4)"""
    cells = {}
    for r in cal:
        key = f"{r['mode']}|N={r['N']}|{r['m']}x{r['n']}x{r['k']}"
        c = cells.setdefault(key, {"rho": 0.0, "records": 0, "class": {}})
        rho = float(r["max_ratio"])
        c["rho"] = max(c["rho"], rho)
        c["records"] += 1
        c["class"][r["input_class"]] = max(c["class"].get(r["input_class"], 0.0), rho)
    out = {}
    for key in sorted(cells):
        c = cells[key]
        x = 4 * c["rho"]
        e = 0
        while 2.0 ** e < x:
            e += 1
        out[key] = {"log2_tau": e, "rho_max": repr(c["rho"]), "records": c["records"],
                    "class_rho_max": {cl: repr(v) for cl, v in sorted(c["class"].items())}}
    table = {"schema": "atlas.tau.v1", "safety_factor": 4, "s_cal_min": 8,
             "rule": "log2_tau = max(0, ceil(log2(safety_factor * rho_max))); rho_max over all classes and seeds "
                     "of the cell (Amendment 2 §5.4)", "cells": out}
    return hashlib.sha256(canonical(table).encode("ascii")).hexdigest(), table


def b_pilot(cal_ratio="3.0", eval_ratio="2.0", with_eval=True):
    b1 = []
    for call in ("hipblasGemmStridedBatchedEx.i8i32.TN", "hipblasDgemm.NN"):
        for st in ("unset", "0", "1"):
            for size in (1000, 1024, 4096, 4100):
                b1.append({"call": call, "backend_setting": st, "size": size, "determinable": True,
                           "backend_label": "rocblas_gemm_hipblaslt_backend", "solution_name": "SOL-A"})
    cal = []
    seq = 0
    seed = 1_000_000
    for mode in MODES:
        for N in NS:
            for shape in SHAPES:
                for cls in CLASSES:
                    for _ in range(8):
                        cal.append(b2rec(seq, mode, N, shape, cls, seed, cal_ratio, "cal"))
                        seq += 1
                        seed += 1
    fseq = seq
    seq += 1
    ev = []
    eseed = 2_000_000
    if with_eval:
        for mode in MODES:
            for N in NS:
                for shape in KB:
                    for cls in CLASSES:
                        r = b2rec(seq, mode, N, shape, cls, eseed, eval_ratio, "eval")
                        ev.append(r)
                        seq += 1
                        eseed += 1
    th, _ = tau_table_sha(cal)
    for r in ev:
        r["tau_table_sha256"] = th
    b3 = [{"mode": m, "N": N, "n": n, "gemm_phase_share": s} for m in MODES for N in (14, 20)
          for n, s in ((1024, "0.3"), (8192, "0.7"))]
    return {"schema": "atlas.pilot.b.v1", "b1": {"records": b1},
            "b2": {"calibration": cal, "tau_freeze": {"seq": fseq, "tau_table_sha256": th}, "evaluation": ev},
            "b3": {"points": b3}}


B_BASE = b_pilot()
B_BASE_TEXT = json.dumps(B_BASE)


def fresh_b():
    return json.loads(B_BASE_TEXT)


def rehash_b(b):
    th, _ = tau_table_sha(b["b2"]["calibration"])
    b["b2"]["tau_freeze"]["tau_table_sha256"] = th
    for r in b["b2"]["evaluation"]:
        r["tau_table_sha256"] = th
    return b


# ============================================================ runner
TMPROOT = tempfile.mkdtemp(prefix="atlas-eval-tests-")


def make_dir(q1=None, c=None, a=None, b=None, freeze=None, q1_lines=None):
    d = tempfile.mkdtemp(dir=TMPROOT)
    fz = freeze if freeze is not None else {"schema": "atlas.freeze.v1", "amendment2_sha256": DUMMY_AMENDMENT_SHA,
                                            "evaluator_sha256": EVAL_SHA}
    if fz is not False:
        open(os.path.join(d, "freeze.json"), "w").write(json.dumps(fz))
    if q1 is not None or q1_lines is not None:
        os.mkdir(os.path.join(d, "q1"))
        if q1_lines is None:
            q1_lines = {s: chain_lines(recs) for s, recs in q1.items()}
        for s, lines in q1_lines.items():
            open(os.path.join(d, "q1", f"q1p_{s}.jsonl"), "w").write("\n".join(lines) + "\n")
    for name, obj in (("c_pilot.json", c), ("a_pilot.json", a), ("b_pilot.json", b)):
        if obj is not None:
            open(os.path.join(d, name), "w").write(json.dumps(obj))
    return d


def run(d, preds, *extra):
    p = subprocess.run([sys.executable, "-I", EVAL, d, "--predicates", preds, *extra],
                       capture_output=True, text=True)
    out = json.loads(p.stdout) if p.returncode in (0, 3) and p.stdout else None
    return p.returncode, out, p.stderr.strip()


def std_q1(**per):
    """three files; per[setting] = kwargs for q1_records"""
    return {s: q1_records(s, **per.get(s, {})) for s in ("unset", "0", "1")}


def qual(out, path, setting="unset"):
    return out["decisions"]["E-Q1"]["value"][f"{path}|ROCBLAS_USE_HIPBLASLT={setting}"]


GE = INT_PATHS[0]
SB = INT_PATHS[1]
DG = FP_PATHS[0]

# ============================================================ tests: E-Q1
print("== E-Q1: qualification predicate (Amendment 2 §1) ==")
rc, out, err = run(make_dir(q1=std_q1()), "E-Q1")
check("Q1.01 valid synthetic pilot (3 files) evaluates with exit 0", rc == 0, err)
check("Q1.02 all 12 (path, setting) pairs qualified", out and len(out["decisions"]["E-Q1"]["qualified_paths"]) == 12)
check("Q1.03 harness summaries agree with recomputation", out and all(
    v["harness_summary_agrees"] for v in out["decisions"]["E-Q1"]["value"].values()))
check("Q1.04 wrap-consistent observations never license extended K (no-wrap limits retained, §2)",
      out and out["decisions"]["E-Q1"]["k_limits_initial_A_and_C"]["limits_K"]["full-range (-128)(-128)"] == 131071
      and "extended" not in json.dumps(out["decisions"]["E-Q1"]["k_limits_initial_A_and_C"]).lower().replace(
          "never license k beyond", ""))
rc2, out2, _ = run(make_dir(q1=std_q1()), "E-Q1")
check("Q1.05 deterministic: identical decisions on a second run", out == out2)

rc, out, err = run(make_dir(q1=std_q1(unset={"mutate": set_outcome(GE, "R4", "FAIL")})), "E-Q1")
check("Q1.06 a FAIL on a non-core valid vector -> NOT qualified", rc == 0 and not qual(out, GE)["qualified"]
      and any("(iii)" in r for r in qual(out, GE)["reasons"]), err, negative=True)
check("Q1.07 the FAIL disqualifies only that (path, setting)", out and qual(out, GE, "0")["qualified"]
      and qual(out, SB)["qualified"])
rc, out, err = run(make_dir(q1=std_q1(unset={"mutate": set_outcome(DG, "F1", "FAIL")})), "E-Q1")
check("Q1.08 a FAIL on an FP required-core vector -> NOT qualified", out and not qual(out, DG)["qualified"],
      err, negative=True)


def all_unsupported(path):
    def m(tests):
        for t in tests:
            if t["path"] != path or t["test_id"] in ("V6", "N5"):
                continue
            if t["test_id"] == "PROBE":
                t["outcome"], t["api_status"] = "PROBE-UNSUPPORTED", 6
            else:
                t["outcome"], t["api_status"], t["observed"] = "SKIPPED-PROBE-UNSUPPORTED", 0, None
        return tests
    return m


rc, out, err = run(make_dir(q1=std_q1(unset={"mutate": all_unsupported(SB)})), "E-Q1")
check("Q1.09 all-UNSUPPORTED (probe unsupported) -> NOT qualified", out and not qual(out, SB)["qualified"]
      and any("(i)" in r for r in qual(out, SB)["reasons"]), err, negative=True)


def all_api_unsupported(path):
    def m(tests):
        for t in tests:
            if t["path"] == path and t["class"] == "valid" and t["test_id"] != "V6":
                t["outcome"], t["api_status"] = "UNSUPPORTED-API", 6
        return tests
    return m


rc, out, err = run(make_dir(q1=std_q1(unset={"mutate": all_api_unsupported(DG)})), "E-Q1")
check("Q1.10 every valid vector UNSUPPORTED-API (probe OK) -> NOT qualified", out and not qual(out, DG)["qualified"],
      err, negative=True)
rc, out, err = run(make_dir(q1=std_q1(unset={"mutate": set_outcome(GE, "R3", "UNSUPPORTED-API", 6)})), "E-Q1")
check("Q1.11 required-core UNSUPPORTED-API (R3) -> NOT qualified (unsupported for intended use)",
      out and not qual(out, GE)["qualified"] and "R3" in " ".join(qual(out, GE)["reasons"]), err, negative=True)
rc, out, err = run(make_dir(q1=std_q1(unset={"mutate": set_outcome(GE, "R4", "UNSUPPORTED-API", 6)})), "E-Q1")
check("Q1.12 non-core UNSUPPORTED-API (R4) -> qualified, with the restriction listed",
      out and qual(out, GE)["qualified"] and qual(out, GE)["restrictions_noncore"] == ["R4: UNSUPPORTED-API", "V6: UNSUPPORTED-DOC"], err)
for fx in ("FX3", "FX4"):
    rc, out, err = run(make_dir(q1=std_q1(unset={"mutate": set_outcome(DG, fx, "FAIL", 0)})), "E-Q1")
    check(f"V2.{fx} new exact-representable core vector {fx} FAIL -> NOT qualified (Amendment 3)",
          out and not qual(out, DG)["qualified"], err, negative=True)
    rc, out, err = run(make_dir(q1=std_q1(unset={"mutate": set_outcome(DG, fx, "UNSUPPORTED-API", 6)})), "E-Q1")
    check(f"V2.{fx}u core vector {fx} UNSUPPORTED-API -> NOT qualified (unsupported for intended use)",
          out and not qual(out, DG)["qualified"] and fx in " ".join(qual(out, DG)["reasons"]), err, negative=True)
rc, out, err = run(make_dir(q1=std_q1(unset={"mutate": set_outcome(DG, "FX1", "UNSUPPORTED-API", 6)})), "E-Q1")
check("Q1.12b FP exact-representable core vector FX1 UNSUPPORTED-API -> NOT qualified (FX1, FX2 are core)",
      out and not qual(out, DG)["qualified"] and "FX1" in " ".join(qual(out, DG)["reasons"]), err, negative=True)
rc, out, err = run(make_dir(q1=std_q1(**{"0": {"mutate": set_outcome(FP_PATHS[1], "FX2", "FAIL")}})), "E-Q1")
check("Q1.12c FP32 FX2 (exact equality contract) FAIL -> NOT qualified", out
      and not qual(out, FP_PATHS[1], "0")["qualified"], err, negative=True)
rc, out, err = run(make_dir(q1=std_q1(unset={"mutate": set_outcome(GE, "R1", "INVALID-TEST", 0)})), "E-Q1")
check("Q1.13 INVALID-TEST pending -> NOT qualified", out and not qual(out, GE)["qualified"]
      and any("(iv)" in r for r in qual(out, GE)["reasons"]), err, negative=True)


def invalid_then(path, tid, final):
    def m(tests):
        i = next(k for k, t in enumerate(tests) if t["path"] == path and t["test_id"] == tid)
        first = dict(tests[i])
        first["outcome"] = "INVALID-TEST"
        tests.insert(i, first)
        tests[i + 1]["outcome"] = final
        return tests
    return m


rc, out, err = run(make_dir(q1=std_q1(unset={"mutate": invalid_then(GE, "R1", "PASS")})), "E-Q1")
check("Q1.14 INVALID-TEST followed by a corrected PASS -> qualified (original record kept)",
      rc == 0 and qual(out, GE)["qualified"], err)
# emulate 'FAIL, then a re-run that PASSes' (cherry-picking): must be refused
recs = q1_records("unset")
i = next(k for k, t in enumerate(recs) if t.get("path") == GE and t.get("test_id") == "R1")
failrec = dict(recs[i])
failrec["outcome"] = "FAIL"
recs.insert(i, failrec)
rc, out, err = run(make_dir(q1={"unset": recs, "0": q1_records("0"), "1": q1_records("1")}), "E-Q1")
check("Q1.15 a re-run after FAIL (FAIL then PASS) is refused", rc == 2 and "REFUSED[schema]" in err, err, negative=True)
rc, out, err = run(make_dir(q1=std_q1(unset={"mutate": set_outcome(GE, "N1", "PASS")})), "E-Q1")
check("Q1.16 a control recorded as PASS is refused (controls never count as PASS)",
      rc == 2 and "REFUSED[schema]" in err, err, negative=True)
rc, out, err = run(make_dir(q1=std_q1(unset={"mutate": set_outcome(GE, "PROBE", "PASS")})), "E-Q1")
check("Q1.17 a probe recorded as PASS is refused", rc == 2 and "REFUSED[schema]" in err, err, negative=True)
rc, out, err = run(make_dir(q1=std_q1(unset={"mutate": set_outcome(GE, "V1", "PASS", 3)})), "E-Q1")
check("Q1.18 PASS with a non-zero api_status is refused", rc == 2 and "REFUSED[schema]" in err, err, negative=True)
rc, out, err = run(make_dir(q1=std_q1(unset={"mutate": set_outcome(GE, "V6", "PASS")})), "E-Q1")
check("Q1.19 V6 issued (not UNSUPPORTED-DOC) is refused", rc == 2 and "REFUSED[schema]" in err, err, negative=True)


def flip_core(tests):
    for t in tests:
        if t["path"] == GE and t["test_id"] == "R4":
            t["required_core"] = True
    return tests


rc, out, err = run(make_dir(q1=std_q1(unset={"mutate": flip_core})), "E-Q1")
check("Q1.20 a harness core set that differs from Amendment 2 §1 is refused", rc == 2 and "required_core" in err,
      err, negative=True)


def drop(path, tid):
    return lambda tests: [t for t in tests if not (t["path"] == path and t["test_id"] == tid)]


rc, out, err = run(make_dir(q1=std_q1(unset={"mutate": drop(GE, "R5")})), "E-Q1")
check("Q1.21 a missing test ID is refused (predicate input missing)", rc == 2 and "REFUSED[missing-input]" in err,
      err, negative=True)
rc, out, err = run(make_dir(q1=std_q1(unset={"mutate": set_outcome(GE, "R2", "SKIPPED-PROBE-UNSUPPORTED")})), "E-Q1")
check("Q1.22 a vector skipped although the probe succeeded is refused", rc == 2 and "REFUSED[schema]" in err,
      err, negative=True)

# ---- summary disagreement
rc, out, err = run(make_dir(q1=std_q1(unset={"mutate": set_outcome(GE, "R4", "FAIL"),
                                             "summary_override": lambda s: s["paths"][GE].update(
                                                 qualified=True, fail=0, **{"pass": 15})})), "E-Q1")
check("Q1.23 harness summary claims qualified despite a FAIL -> flagged (exit 3) and NOT qualified",
      rc == 3 and not qual(out, GE)["qualified"] and not qual(out, GE)["harness_summary_agrees"]
      and any("disagrees" in f for f in out["flags"]), err, negative=True)
rc, out, err = run(make_dir(q1=std_q1(unset={"summary_override": lambda s: s["paths"][SB].update(
    **{"pass": 99})})), "E-Q1")
check("Q1.24 a summary count disagreement alone -> flagged and NOT qualified until diagnosed",
      rc == 3 and not qual(out, SB)["qualified"] and any("(vi)" in r for r in qual(out, SB)["reasons"]), err,
      negative=True)
rc, out, err = run(make_dir(q1=std_q1(unset={"mutate": set_outcome(GE, "N1", "OBSERVED-WRAP", 0, "2147483647")})),
                   "E-Q1")
check("Q1.25 a control classified WRAP whose observed value is the saturation prediction is flagged",
      rc == 3 and any("N1" in f and "inconsistent" in f for f in out["flags"]), err, negative=True)

# ---- integrity: hash chain, identity
print("== E-Q1: integrity and identity refusals ==")
base = std_q1()
lines = {s: chain_lines(r) for s, r in base.items()}


def tamper(fn):
    ls = {s: list(v) for s, v in lines.items()}
    ls["unset"] = fn(ls["unset"])
    return ls


def edit_line(i, old, new):
    def f(ls):
        assert old in ls[i]
        ls[i] = ls[i].replace(old, new, 1)
        return ls
    return f


fail_idx = next(i for i, l in enumerate(lines["unset"]) if '"test_id":"V1"' in l)
rc, out, err = run(make_dir(q1_lines=tamper(edit_line(fail_idx, '"outcome":"PASS"', '"outcome":"FAIL"'))), "E-Q1")
check("Q1.26 tampered record (outcome edited, hash not updated) -> refused", rc == 2 and "REFUSED[hash-chain]" in err,
      err, negative=True)
rc, out, err = run(make_dir(q1_lines=tamper(lambda ls: ls[:5] + ls[6:])), "E-Q1")
check("Q1.27 deleted record -> refused", rc == 2 and "REFUSED[hash-chain]" in err, err, negative=True)
rc, out, err = run(make_dir(q1_lines=tamper(lambda ls: ls[:5] + [ls[6], ls[5]] + ls[7:])), "E-Q1")
check("Q1.28 reordered records -> refused", rc == 2 and "REFUSED[hash-chain]" in err, err, negative=True)


def rechain_with_fail(ls):
    recs = [json.loads(x) for x in ls]
    for r in recs:
        if r.get("test_id") == "V1" and r.get("path") == GE:
            r["outcome"] = "FAIL"
    return chain_lines(recs)


rc, out, err = run(make_dir(q1_lines=tamper(rechain_with_fail)), "E-Q1")
check("Q1.29 a FAIL inserted with a re-computed chain is still caught by the summary cross-check (flag, not qualified)",
      rc == 3 and not qual(out, GE)["qualified"], err, negative=True)
rc, out, err = run(make_dir(q1_lines=tamper(edit_line(1, '"api_status":0,', '"api_status":0, '))), "E-Q1")
check("Q1.30 non-canonical serialization -> refused", rc == 2 and ("REFUSED[schema]" in err or "hash-chain" in err),
      err, negative=True)
recs = q1_records("unset")
recs[1]["observed"] = 1.5
rc, out, err = run(make_dir(q1={"unset": recs, "0": q1_records("0"), "1": q1_records("1")}), "E-Q1")
check("Q1.31 a JSON floating-point number in a record -> refused", rc == 2 and "REFUSED[schema]" in err, err,
      negative=True)
rc, out, err = run(make_dir(q1=std_q1(unset={"ident_kw": {"ok": False, "reasons": ["pci mismatch"]}})), "E-Q1")
check("Q1.32 identity ok=false -> refused", rc == 2 and "REFUSED[identity-not-ok]" in err, err, negative=True)
rc, out, err = run(make_dir(q1=std_q1(unset={"ident_kw": {"hip_pci": "<other-gpu-pci>"}})), "E-Q1")
check("Q1.33 identity ok=true but hip_pci != expected_pci -> refused", rc == 2 and "REFUSED[identity-not-ok]" in err,
      err, negative=True)
rc, out, err = run(make_dir(q1=std_q1(unset={"ident_kw": {"power_cap_uw": 300000000}})), "E-Q1")
check("Q1.34 power cap not 210 W -> refused", rc == 2 and "REFUSED[identity-not-ok]" in err, err, negative=True)
recs = q1_records("unset")[1:]
rc, out, err = run(make_dir(q1={"unset": recs, "0": q1_records("0"), "1": q1_records("1")}), "E-Q1")
check("Q1.35 missing identity record -> refused", rc == 2 and "REFUSED[identity-missing]" in err, err, negative=True)
recs = q1_records("unset")
del recs[0]["uuid"]
rc, out, err = run(make_dir(q1={"unset": recs, "0": q1_records("0"), "1": q1_records("1")}), "E-Q1")
check("Q1.36 identity record missing a required field -> refused", rc == 2 and "REFUSED[identity-missing]" in err,
      err, negative=True)
rc, out, err = run(make_dir(q1=std_q1(**{"1": {"ident_kw": {"binary_sha256": "d" * 64}}})), "E-Q1")
check("Q1.37 a different binary in one process -> refused", rc == 2 and "REFUSED[identity-not-ok]" in err, err,
      negative=True)
rc, out, err = run(make_dir(q1={s: q1_records(s) for s in ("unset", "0")}), "E-Q1")
check("Q1.38 only two of the three backend settings -> refused", rc == 2 and "REFUSED[missing-input]" in err, err,
      negative=True)

# ============================================================ tests: freeze
print("== freezing (Amendment 2 §6) ==")
rc, out, err = run(make_dir(q1=std_q1(), freeze={"schema": "atlas.freeze.v1", "amendment2_sha256": "a" * 64,
                                                 "evaluator_sha256": "e" * 64}), "E-Q1")
check("F.01 evaluator hash differs from the frozen hash -> refused", rc == 2 and "REFUSED[freeze]" in err, err,
      negative=True)
rc, out, err = run(make_dir(q1=std_q1(), freeze=False), "E-Q1")
check("F.02 missing freeze record -> refused", rc == 2 and "REFUSED[missing-input]" in err, err, negative=True)
d = make_dir(q1=std_q1())
amd = os.path.join(d, "amendment.md")
open(amd, "w").write("not the frozen amendment\n")
rc, out, err = run(d, "E-Q1", "--amendment", amd)
check("F.03 --amendment file whose hash differs from the freeze record -> refused", rc == 2 and "REFUSED[freeze]" in err,
      err, negative=True)

# ============================================================ tests: timing CIs and restarts
print("== family-wise CIs and restart accounting (Amendment 2 §4) ==")
rc, out, err = run(make_dir(a=a_pilot()), "E-A")
ci = out["decisions"]["E-A"]["value"]["w=16,A1"]["ci"]["n=1024"] if out else None
check("T.01 16-block CI uses ranks 2..15 (alpha/28), not the no-restart 3..14", ci and ci["ranks"] == "2..15"
      and ci["stopping_look_blocks"] == 16 and ci["status"] == "CONVERGED", err)
check("T.02 U equals the 15th order statistic exactly (0.9); the no-restart rank 14 would give 0.899",
      ci and float(ci["U"]) == 0.9, ci and ci["U"])


def a_with_sched(scheds, n=1024):
    a = a_pilot()
    a["points"][0]["comparison"] = timing("A1", "A0", "end-to-end", n, scheds)
    return a


trend = blocks16(0.9, trend=True)
rc, out, err = run(make_dir(a=a_with_sched([trend, blocks16(0.95)])), "E-A")
ci = out["decisions"]["E-A"]["value"]["w=16,A1"]["ci"]["n=1024"] if out else None
check("T.03 |r1| > 0.2 at 16 blocks -> restart with B = 100 is accepted and used", ci and ci["schedules_used"] == 2
      and ci["B_final"] == 100 and float(ci["U"]) == 0.95, err)
rc, out, err = run(make_dir(a=a_with_sched([blocks16(0.9), blocks16(0.95)])), "E-A")
check("T.04 a restart that the r1 rule did not license -> refused", rc == 2 and "not licensed" in err, err,
      negative=True)
rc, out, err = run(make_dir(a=a_with_sched([trend])), "E-A")
check("T.05 a required restart that is missing -> refused", rc == 2 and "REFUSED[missing-input]" in err, err,
      negative=True)
rc, out, err = run(make_dir(a=a_with_sched([trend + [repr(0.9)]] + [blocks16(0.9)])), "E-A")
check("T.06 blocks recorded after a required restart -> refused", rc == 2 and "REFUSED[schema]" in err, err,
      negative=True)
rc, out, err = run(make_dir(a=a_with_sched([trend, trend, trend, trend])), "E-A")
ci = out["decisions"]["E-A"]["value"]["w=16,A1"]["ci"]["n=1024"] if out else None
check("T.07 r1 still > 0.2 after R_max = 3 restarts -> NON-CONVERGED-AUTOCORRELATION, flagged", rc == 3 and ci
      and ci["status"] == "NON-CONVERGED-AUTOCORRELATION" and ci["schedules_used"] == 4, err)
rc, out, err = run(make_dir(a=a_with_sched([trend, trend, trend, trend, blocks16(0.9)])), "E-A")
check("T.08 a fifth schedule (beyond R_max) -> refused", rc == 2 and "REFUSED[schema]" in err, err, negative=True)
wide = blocks16(0.9, step=0.01)            # half-width 0.065 > 2% target
rc, out, err = run(make_dir(a=a_with_sched([wide])), "E-A")
check("T.09 not converged at 16 blocks and no further blocks -> refused (incomplete schedule)",
      rc == 2 and "incomplete" in err, err, negative=True)
# 16 blocks: two far below and two far above a tight cluster, so ranks 2..15 give half-width ~0.1 (> 2%);
# 8 more cluster blocks make ranks 5..20 of 24 fall inside the cluster (half-width < 2%).
tails = [0.8, 0.81, 1.0, 0.99]
cluster = [0.9 + (i - 10) * 0.0001 for i in range(20)]
first16 = tails + cluster[:12]
rng16 = random.Random(13)
while True:
    order = list(range(16))
    rng16.shuffle(order)
    if abs(r1([first16[k] for k in order])) < 0.1:
        break
mixed = [repr(first16[k]) for k in order] + [repr(v) for v in cluster[12:]]
rc, out, err = run(make_dir(a=a_with_sched([mixed])), "E-A")
ci = out["decisions"]["E-A"]["value"]["w=16,A1"]["ci"]["n=1024"] if out else None
check("T.10 converges at the 24-block look with ranks 5..20", ci and ci["stopping_look_blocks"] == 24
      and ci["ranks"] == "5..20", err)
a = a_pilot()
a["points"][0]["comparison"]["B_initial"] = 40
rc, out, err = run(make_dir(a=a), "E-A")
check("T.11 a block size other than the pre-registered B = 50 -> refused", rc == 2 and "B_initial" in err, err,
      negative=True)

# ============================================================ tests: E-A
print("== E-A boundaries ==")
rc, out, err = run(make_dir(a=a_pilot({(16, "A1", 8192): (1.0, 14), (16, "A1", 1024): (1.2, 14)})), "E-A")
v = out["decisions"]["E-A"]["value"] if out else {}
check("T.12 E-A: U = 1.0 exactly at n=8192 and U > 1 at 1024 -> not (a); branch (c)", v.get("w=16,A1", {}).get(
    "branch") == "c", err)
rc, out, err = run(make_dir(a=a_pilot({(16, "A1", 8192): (0.9999, 14), (16, "A1", 1024): (1.2, 14)})), "E-A")
v = out["decisions"]["E-A"]["value"] if out else {}
check("T.13 E-A: U = 0.9999 < 1 at one n -> branch (a)", v.get("w=16,A1", {}).get("branch") == "a", err)
rc, out, err = run(make_dir(a=a_pilot({(32, "A2", 1024): (1.0001, 1), (32, "A2", 8192): (1.0001, 1)})), "E-A")
v = out["decisions"]["E-A"]["value"] if out else {}
check("T.14 E-A: Lo = 1.0001 > 1 at both n -> branch (b)", v.get("w=32,A2", {}).get("branch") == "b", err)
rc, out, err = run(make_dir(a=a_pilot({(32, "A2", 1024): (1.0, 1), (32, "A2", 8192): (1.0001, 1)})), "E-A")
v = out["decisions"]["E-A"]["value"] if out else {}
check("T.15 E-A: Lo = 1.0 exactly at one n -> not (b); branch (c)", v.get("w=32,A2", {}).get("branch") == "c", err,
      negative=True)
a = a_pilot()
a["points"][1]["exactness"]["A1"] = "FAIL"
rc, out, err = run(make_dir(a=a), "E-A")
v = out["decisions"]["E-A"]["value"] if out else {}
check("T.16 E-A: an exactness FAIL excludes that (w, A_i) whatever its timing", v.get("w=16,A1", {}).get("branch")
      == "EXCLUDED-EXACTNESS", err, negative=True)
a = a_pilot()
del a["points"][3]
rc, out, err = run(make_dir(a=a), "E-A")
check("T.17 E-A: a missing pilot point -> refused", rc == 2 and "REFUSED[missing-input]" in err, err, negative=True)

# ============================================================ tests: E-C1..E-C3
print("== E-C1, E-C2, E-C3 boundaries ==")
rc, out, err = run(make_dir(c=c_pilot()), "E-C1,E-C2,E-C3")
check("T.18 E-C1 true when FRE (C1, C2), MIE/DRE (C1) pass and the W negative is flagged",
      out and out["decisions"]["E-C1"]["value"] is True, err)
check("T.19 E-C2 branch (a) when u = 0.9 everywhere", out and out["decisions"]["E-C2"]["value"] == "a")
check("T.20 E-C3 true when U < 1 in both accountings", out and out["decisions"]["E-C3"]["value"] is True)
rc, out, err = run(make_dir(c=c_pilot(ec1_override=lambda o: o["c_p2"]["tl"][0].update(mie="FAIL"))), "E-C1,E-C2")
check("T.21 E-C1 false on one C1 MIE failure; E-C2 consequence marked NOT APPLIED", out
      and out["decisions"]["E-C1"]["value"] is False and out["decisions"]["E-C2"]["consequence"].startswith(
          "NOT APPLIED"), err, negative=True)
rc, out, err = run(make_dir(c=c_pilot(ec1_override=lambda o: o["c_p2"]["w_negative"].update(flagged=False))), "E-C1")
check("T.22 E-C1 false when the W negative control is not flagged", out and out["decisions"]["E-C1"]["value"] is False,
      err, negative=True)
rc, out, err = run(make_dir(c=c_pilot(ec1_override=lambda o: o["c_p2"]["tl"][3].update(fre="FAIL"))), "E-C1")
check("T.23 E-C1 false on a C2 FRE failure", out and out["decisions"]["E-C1"]["value"] is False, err, negative=True)
allge = {(n, d, r): 1.0 for n in (1024, 4096) for d in (2, 8) for r in ("min-admitted", "c20")}
rc, out, err = run(make_dir(c=c_pilot(u_by_point=allge, share="0.006")), "E-C2")
check("T.24 E-C2: u = 1.0 exactly at all 8 points and share 0.006 < half-width 0.0065 -> (b)",
      out and out["decisions"]["E-C2"]["value"] == "b", err)
rc, out, err = run(make_dir(c=c_pilot(u_by_point=allge, share="0.007")), "E-C2")
check("T.25 E-C2: same but share 0.007 > half-width -> (c)", out and out["decisions"]["E-C2"]["value"] == "c", err,
      negative=True)
one = dict(allge)
one[(4096, 8, "c20")] = 0.9999
rc, out, err = run(make_dir(c=c_pilot(u_by_point=one, share="0.006")), "E-C2")
check("T.26 E-C2: u = 0.9999 at one point -> (a)", out and out["decisions"]["E-C2"]["value"] == "a", err)
c = c_pilot()
c["c_p1"]["points"] = [p for p in c["c_p1"]["points"] if not (p["n"] == 4096 and p["d"] == 2 and p["c_role"] == "c20")]
rc, out, err = run(make_dir(c=c), "E-C2")
check("T.27 E-C2: a missing C-P1 point -> refused", rc == 2 and "REFUSED[missing-input]" in err, err, negative=True)
c = c_pilot()
c["c_p1"]["points"][0]["exactness"]["C2"] = "FAIL"
rc, out, err = run(make_dir(c=c), "E-C2")
check("T.28 E-C2: an exactness FAIL blocks every branch", out and out["decisions"]["E-C2"]["value"]
      == "BLOCKED-EXACTNESS", err, negative=True)
rc, out, err = run(make_dir(c=c_pilot(c3_u=(0.9, 1.0))), "E-C3")
check("T.29 E-C3: U = 1.0 exactly in one accounting -> false", out and out["decisions"]["E-C3"]["value"] is False, err,
      negative=True)
rc, out, err = run(make_dir(c=c_pilot(c3_u=(0.9999, 0.9999))), "E-C3")
check("T.30 E-C3: U = 0.9999 in both accountings -> true", out and out["decisions"]["E-C3"]["value"] is True, err)
c = c_pilot()
c["c_p1"]["points"][0]["comparisons"]["amortized"]["numerator"] = "C3"
rc, out, err = run(make_dir(c=c), "E-C2")
check("T.31 a timing ratio with the wrong numerator -> refused", rc == 2 and "REFUSED[schema]" in err, err,
      negative=True)

# ============================================================ tests: E-B1, E-B3
print("== E-B1, E-B3 ==")
rc, out, err = run(make_dir(b=fresh_b()), "E-B1,E-B3")
check("T.32 E-B1 identical dispatch across the pilot sizes -> 2048, 3072 'not run: redundant'",
      out and out["decisions"]["E-B1"]["value"] is False and out["decisions"]["E-B1"]["per_call_setting"][
          "hipblasDgemm.NN|ROCBLAS_USE_HIPBLASLT=0"]["not_run_redundant"] == [2048, 3072], err)
b = fresh_b()
for r in b["b1"]["records"]:
    if r["call"] == "hipblasDgemm.NN" and r["backend_setting"] == "1" and r["size"] >= 4096:
        r["solution_name"] = "SOL-B"
rc, out, err = run(make_dir(b=b), "E-B1")
pc = out["decisions"]["E-B1"]["per_call_setting"] if out else {}
check("T.33 E-B1 a solution change between 1024 and 4096 -> add 2048, 3072 for that (call, setting) only",
      out and out["decisions"]["E-B1"]["value"] is True and pc["hipblasDgemm.NN|ROCBLAS_USE_HIPBLASLT=1"][
          "add_sizes"] == [2048, 3072] and pc["hipblasDgemm.NN|ROCBLAS_USE_HIPBLASLT=0"]["add_sizes"] == [], err)
b = fresh_b()
b["b1"]["records"][1].update(determinable=False, backend_label=None, solution_name=None)
rc, out, err = run(make_dir(b=b), "E-B1")
pc = out["decisions"]["E-B1"]["per_call_setting"] if out else {}
check("T.34 E-B1 an undeterminable entry never establishes redundancy", out and pc[
    "hipblasGemmStridedBatchedEx.i8i32.TN|ROCBLAS_USE_HIPBLASLT=unset"]["add_sizes"] == [2048, 3072], err,
      negative=True)
v = None
rc, out, err = run(make_dir(b=fresh_b()), "E-B3")
check("T.35 E-B3 shares 0.3 / 0.7 -> opposite sides, add 2048 and 4096", out and out["decisions"]["E-B3"]["value"][
    "fast|N=14"]["add_n"] == [2048, 4096], err)
for s1, s2, exp, name in (("0.5", "0.5", [16384], "both exactly 0.5 count as not above -> add 16384"),
                          ("0.5", "0.5000001", [2048, 4096], "0.5 vs 0.5000001 are opposite sides"),
                          ("0.51", "0.6", [512], "both above 0.5 -> add 512")):
    b = fresh_b()
    for p in b["b3"]["points"]:
        if p["mode"] == "accurate" and p["N"] == 20:
            p["gemm_phase_share"] = s1 if p["n"] == 1024 else s2
    rc, out, err = run(make_dir(b=b), "E-B3")
    check(f"T.36 E-B3 boundary: {name}", out and out["decisions"]["E-B3"]["value"]["accurate|N=20"]["add_n"] == exp,
          err)

# ============================================================ tests: E-B2 tau
print("== E-B2: tau calibration coverage, separation and freezing (Amendment 2 §5) ==")
rc, out, err = run(make_dir(b=fresh_b()), "E-B2")
tt = out["decisions"]["E-B2"]["value"]["tau_table"]["cells"] if out else {}
check("T.40 valid calibration: 162 cells, tau = 2^ceil(log2(4 * 3.0)) = 16", rc == 0 and len(tt) == 162
      and tt["fast|N=12|256x256x256"]["log2_tau"] == 4, err)
check("T.41 tau table hash recomputed independently by the test equals the evaluator's",
      out and out["decisions"]["E-B2"]["value"]["tau_table_sha256"] == tau_table_sha(B_BASE["b2"]["calibration"])[0])
b = rehash_b(fresh_b())
for r in b["b2"]["calibration"]:
    r["max_ratio"] = "4.0"
rehash_b(b)
rc, out, err = run(make_dir(b=b), "E-B2")
tt = out["decisions"]["E-B2"]["value"]["tau_table"]["cells"] if out else {}
check("T.42 power-of-two boundary: rho = 4.0 -> 4*rho = 16 -> log2 tau = 4 (not 5)", out
      and tt["accurate|N=20|32x32x262144"]["log2_tau"] == 4, err)
b = fresh_b()
b["b2"]["evaluation"][0]["max_ratio"] = "16.0"
b["b2"]["evaluation"][1]["max_ratio"] = "16.000001"
rc, out, err = run(make_dir(b=b), "E-B2")
viol = out["decisions"]["E-B2"]["value"]["contract_violations"] if out else []
check("T.43 evaluation ratio 16.0 = tau passes; 16.000001 > tau is a violation (flagged finding, exit 3)",
      rc == 3 and len(viol) == 1 and viol[0]["max_ratio"] == "16.000001", err)
b = fresh_b()
b["b2"]["calibration"][0]["seed"] = b["b2"]["evaluation"][0]["seed"]
rc, out, err = run(make_dir(b=rehash_b(b)), "E-B2")
check("T.44 tau computed from data overlapping an evaluation seed -> refused", rc == 2 and "REFUSED[seed-overlap]"
      in err, err, negative=True)
b = fresh_b()
b["b2"]["evaluation"][5]["a_sha256"] = b["b2"]["calibration"][77]["b_sha256"]
rc, out, err = run(make_dir(b=b), "E-B2")
check("T.45 an evaluation matrix identical to a calibration matrix -> refused", rc == 2 and "REFUSED[matrix-overlap]"
      in err, err, negative=True)
b = fresh_b()
b["b2"]["calibration"][3]["seed"] = 2_999_999
rc, out, err = run(make_dir(b=rehash_b(b)), "E-B2")
check("T.46 a calibration seed inside the evaluation range -> refused", rc == 2 and "REFUSED[seed-overlap]" in err,
      err, negative=True)
b = fresh_b()
b["b2"]["evaluation"][0]["seq"] = b["b2"]["tau_freeze"]["seq"] - 1
b["b2"]["calibration"][-1]["seq"] = -5
rc, out, err = run(make_dir(b=b), "E-B2")
check("T.47 an evaluation record logged before the tau freeze -> refused", rc == 2 and "REFUSED[tau-before-freeze]"
      in err, err, negative=True)
b = fresh_b()
b["b2"]["calibration"][0]["seq"] = 10_000_000
rc, out, err = run(make_dir(b=b), "E-B2")
check("T.48 a calibration record logged after the freeze -> refused", rc == 2 and "REFUSED[tau-freeze]" in err, err,
      negative=True)
b = fresh_b()
b["b2"]["tau_freeze"]["tau_table_sha256"] = "f" * 64
rc, out, err = run(make_dir(b=b), "E-B2")
check("T.49 a frozen tau hash that does not match the calibration data -> refused", rc == 2
      and "REFUSED[tau-freeze]" in err, err, negative=True)
b = fresh_b()
b["b2"]["calibration"] = [r for r in b["b2"]["calibration"] if not (
    r["mode"] == "accurate" and r["N"] == 17 and r["n"] == 16384 and r["input_class"] == "wide-exponent"
    and r["seed"] % 8 == 0)]
rc, out, err = run(make_dir(b=rehash_b(b)), "E-B2")
check("T.50 one (cell, class) with 7 calibration seeds instead of 8 -> refused (coverage)",
      rc == 2 and "REFUSED[missing-input]" in err and "16384" in err, err, negative=True)
b = fresh_b()
b["b2"]["calibration"] = [r for r in b["b2"]["calibration"] if r["n"] <= 512]
rc, out, err = run(make_dir(b=rehash_b(b)), "E-B2")
check("T.51 calibration at n <= 512 only (the original pilot) -> refused: does not cover larger K",
      rc == 2 and "REFUSED[missing-input]" in err, err, negative=True)
b = fresh_b()
b["b2"]["calibration"] = [r for r in b["b2"]["calibration"] if r["N"] in (12, 14, 16, 20)]
rc, out, err = run(make_dir(b=rehash_b(b)), "E-B2")
check("T.52 calibration at N in {12,14,16,20} only -> refused: every (mode, N) must be calibrated",
      rc == 2 and "REFUSED[missing-input]" in err, err, negative=True)
b = fresh_b()
b["b2"]["evaluation"] = b["b2"]["evaluation"][:-1]
rc, out, err = run(make_dir(b=b), "E-B2")
check("T.53 a missing K-blocking evaluation cell -> refused", rc == 2 and "REFUSED[missing-input]" in err, err,
      negative=True)
b = fresh_b()
for r in b["b2"]["calibration"]:
    if r["n"] == 256:
        r["verification"] = "sampled"
        r["entries_checked"] = 4096
rc, out, err = run(make_dir(b=rehash_b(b)), "E-B2")
check("T.54 sampled verification where exhaustive-exact is required (n <= 1024) -> refused",
      rc == 2 and "REFUSED[schema]" in err, err, negative=True)
b = fresh_b()
b["b2"]["evaluation"][2]["tau_table_sha256"] = "e" * 64
rc, out, err = run(make_dir(b=b), "E-B2")
check("T.55 an evaluation record referencing another tau table -> refused", rc == 2 and "REFUSED[tau-freeze]" in err,
      err, negative=True)
b = fresh_b()
d = make_dir(b=b)
p = subprocess.run([sys.executable, "-I", EVAL, d, "--emit-tau-table"], capture_output=True, text=True)
check("T.56 --emit-tau-table refuses while evaluation records are present", p.returncode == 2
      and "REFUSED[tau-before-freeze]" in p.stderr, p.stderr, negative=True)
b = fresh_b()
b["b2"]["evaluation"] = []
del b["b2"]["tau_freeze"]
d = make_dir(b=b)
p = subprocess.run([sys.executable, "-I", EVAL, d, "--emit-tau-table"], capture_output=True, text=True)
check("T.57 --emit-tau-table on calibration only returns the hash that freezing must log",
      p.returncode == 0 and json.loads(p.stdout)["tau_table_sha256"] == B_BASE["b2"]["tau_freeze"]["tau_table_sha256"],
      p.stderr)
b = fresh_b()
b["b2"]["evaluation"][0]["alpha"] = "2"
rc, out, err = run(make_dir(b=b), "E-B2")
check("T.58 an evaluation record outside the contract (alpha != 1) -> refused", rc == 2 and "REFUSED[schema]" in err,
      err, negative=True)

# ============================================================ tests: full run
print("== full run, all predicates ==")
d = make_dir(q1=std_q1(), c=c_pilot(), a=a_pilot(), b=fresh_b())
rc, out, err = run(d, "E-Q1,E-C1,E-C2,E-C3,E-A,E-B1,E-B2,E-B3")
rc2, out2, _ = run(d, "E-Q1,E-C1,E-C2,E-C3,E-A,E-B1,E-B2,E-B3")
check("T.60 all eight predicates evaluate together (exit 0) and deterministically", rc == 0 and out == out2
      and sorted(out["decisions"]) == ["E-A", "E-B1", "E-B2", "E-B3", "E-C1", "E-C2", "E-C3", "E-Q1"], err)
check("T.61 the output records the frozen constants (R_max 3, ranks, tau safety 4, seed ranges)",
      out and out["constants"]["R_max"] == 3 and out["constants"]["ranks"]["128"] == "46..83"
      and out["constants"]["tau_safety_factor"] == 4)
os.remove(os.path.join(d, "c_pilot.json"))
rc, out, err = run(d, "E-Q1,E-C1")
check("T.62 a requested predicate whose input file is missing -> refused", rc == 2 and "REFUSED[missing-input]" in err,
      err, negative=True)

shutil.rmtree(TMPROOT)
n_ok = sum(ok for _, ok in RESULTS)
n_fail = len(RESULTS) - n_ok
print(f"\n{len(RESULTS)} checks, {n_ok} passed, {n_fail} failed; {len(NEG)} are negative controls "
      f"(incorrect, tampered or out-of-protocol inputs that must not pass). evaluator sha256 {EVAL_SHA}")
sys.exit(1 if n_fail else 0)
