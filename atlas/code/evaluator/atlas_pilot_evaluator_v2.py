#!/usr/bin/env python3
"""Project Atlas frozen pilot-expansion evaluator, version 2 (PROTOCOL-AMENDMENT-2 section 6 as amended by PROTOCOL-AMENDMENT-3).
Version 2 differs from version 1 ONLY in the FP test-ID table and the FP REQUIRED-CORE set (adds FX3, FX4: Amendment 3 s1)
and in EVALUATOR_ID. freeze.json pins this file's sha256; amendment2_sha256 is unchanged; Amendment 3 pins this file.

Standard library only. CPU only. Deterministic. Run with:  python3 -I atlas_pilot_evaluator.py DIR
    [--predicates E-Q1,E-C1,E-C2,E-C3,E-A,E-B1,E-B2,E-B3]  [--out FILE]  [--amendment PATH]

It evaluates the frozen expansion predicates of Amendment 1 section 5 as amended by Amendment 2:
E-Q1 (qualification predicate of Amendment 2 section 1, no-wrap K limits of section 2), E-C1, E-C2,
E-C3, E-A (family-wise CIs with restart accounting, section 4), E-B1, E-B2 (tau calibration coverage,
separation and freezing, section 5), E-B3.

Exit status: 0 evaluated, no flags; 3 evaluated with flags (decisions still written); 2 REFUSED
(message on stderr, nothing written); 64 usage error.

---------------------------------------------------------------------------------------------------
INPUT DIRECTORY (all files are UTF-8/ASCII JSON; every floating-point value is a JSON STRING such as
"1.25e-16"; a JSON number with a fraction or exponent anywhere is a schema violation; duplicate keys
are a schema violation; unknown keys are ignored unless stated)

DIR/freeze.json        required for every run
  {"schema":"atlas.freeze.v1", "amendment2_sha256":<64 hex>, "evaluator_sha256":<64 hex>}
  evaluator_sha256 must equal the sha256 of this file; with --amendment, amendment2_sha256 must
  equal the sha256 of that file.

DIR/q1/*.jsonl         E-Q1. Exactly three files, one per backend setting "unset", "0", "1".
  FIXED harness format: one canonical JSON object per line (json.dumps(sort_keys=True,
  separators=(",",":"), ensure_ascii=True)); "kind", "seq" (0,1,2,...), "prev_hash" (64 zeros for
  seq 0), "record_hash" = sha256(prev_hash + "\\n" + canonical(record minus record_hash)).
  seq 0 kind "identity"; last record kind "summary"; all others kind "test". Field lists: see
  Amendment 2 section 6.2. Counts in summary.paths[p] are defined over class "valid" test IDs by
  their FINAL outcome (the last record for that test ID): pass=#PASS, fail=#FAIL,
  unsupported_api=#(UNSUPPORTED-API or SKIPPED-PROBE-UNSUPPORTED), unsupported_doc=#UNSUPPORTED-DOC,
  invalid=#INVALID-TEST.

DIR/c_pilot.json       E-C1, E-C2, E-C3
  {"schema":"atlas.pilot.c.v1",
   "c_p1":{"points":[ {"n":1024|4096, "d":2|8, "c":<int 8..20>,
                       "c_role":"min-admitted"|"c20"|"min-admitted=c20",
                       "exactness":{"C1":"PASS"|"FAIL","C2":"PASS"|"FAIL"},
                       "comparisons":{"cold-operand":TIMING(C2/C1),"amortized":TIMING(C2/C1)},
                       "c1_recon_conv_share":{"cold-operand":"<0..1>","amortized":"<0..1>"}} ...]},
   "c_p2":{"tl":[ {"n":1024,"c":8|20,"arm":"C1","fre":R,"mie":R,"dre":R},
                  {"n":1024,"c":8|20,"arm":"C2","fre":R} ...],          R = "PASS"|"FAIL"
           "w_negative":{"n":1024,"c":8,"label":"CERTIFIED-NEGATIVE","flagged":true|false}},
   "c_p3":{"n":1024,"d":8,"c":20,"contract":"R-odd(173)",
           "exactness":{"C1":R,"C3":R},
           "comparisons":{"cold-operand":TIMING(C3/C1),"amortized":TIMING(C3/C1)}}}

DIR/a_pilot.json       E-A
  {"schema":"atlas.pilot.a.v1",
   "points":[ {"w":16|32, "candidate":"A1"|"A2", "n":1024|8192, "seed":1,
               "input":"full-range-uniform", "exactness":{"A0":R,"<candidate>":R},
               "comparison":TIMING(candidate/A0, accounting "end-to-end")} ...]}

TIMING (one paired-ratio statistic, Amendment 1 section 4.2 as amended by Amendment 2 section 4)
  {"numerator":"C2", "denominator":"C1", "accounting":"cold-operand"|"amortized"|"end-to-end",
   "n":<int>, "B_initial":50,
   "schedules":[ {"B":50,  "block_stats":["0.9731", ...]},      schedule 0
                 {"B":100, "block_stats":[...]} ...]}           schedule s has B = 50 * 2^s
  block_stats are the block statistics in time order (finite, > 0).

DIR/b_pilot.json       E-B1, E-B2, E-B3
  {"schema":"atlas.pilot.b.v1",
   "b1":{"records":[ {"call":"hipblasGemmStridedBatchedEx.i8i32.TN"|"hipblasDgemm.NN",
                      "backend_setting":"unset"|"0"|"1", "size":1000|1024|4096|4100,
                      "determinable":true|false, "backend_label":<str|null>,
                      "solution_name":<str|null>} ...]},
   "b2":{"calibration":[ B2REC ...],
         "tau_freeze":{"seq":<int>, "tau_table_sha256":<64 hex>},
         "evaluation":[ B2REC + {"tau_table_sha256":<64 hex>} ...]},
   "b3":{"points":[ {"mode":"fast"|"accurate","N":14|20,"n":1024|8192,
                     "gemm_phase_share":"<0..1>"} ...]}}
  B2REC = {"seq":<int>, "mode":"fast"|"accurate", "N":<12..20>, "m":<int>, "n":<int>, "k":<int>,
           "input_class":<one of B2_CLASSES>, "alpha":"1", "beta":"0", "seed":<int>,
           "a_sha256":<64 hex>, "b_sha256":<64 hex>,
           "verification":"exhaustive-exact"|"sampled", "entries_checked":<int>,
           "max_ratio":"<max |C^-C|/((|A||B|)u) over checked entries with (|A||B|)>0>",
           "zero_den_nonzero_err":<int: entries with (|A||B|)=0 and C^ != C>}

OUTPUT: one JSON object (sorted keys, ASCII, indent 1) with, per predicate, "inputs", "value",
"consequence" (and "flags" where applicable).
"""
import argparse
import hashlib
import json
import math
import os
import re
import statistics
import sys
from fractions import Fraction

EVALUATOR_ID = "atlas-pilot-evaluator/2 (PROTOCOL-AMENDMENT-2 + PROTOCOL-AMENDMENT-3)"


class Refusal(Exception):
    def __init__(self, code, msg):
        super().__init__(f"REFUSED[{code}]: {msg}")
        self.code = code


def refuse(code, msg):
    raise Refusal(code, msg)


HEX64 = re.compile(r"^[0-9a-f]{64}$")
ZERO_HASH = "0" * 64

# ================================================================== constants (Amendment 2)
SETTINGS = ("unset", "0", "1")
INT_PATHS = ("hipblasGemmEx.i8i32.TN", "hipblasGemmStridedBatchedEx.i8i32.TN")
FP_PATHS = ("hipblasDgemm.NN", "hipblasSgemm.NN")
ALL_PATHS = INT_PATHS + FP_PATHS

INT_TESTS = {"PROBE": "probe"}
INT_TESTS.update({f"V{i}": "valid" for i in range(1, 9)})
INT_TESTS.update({f"R{i}": "valid" for i in range(1, 8)})
INT_TESTS.update({f"N{i}": "control" for i in range(1, 7)})
INT_TESTS.update({"D1": "discriminator", "RES-N1": "residue"})
INT_CORE = frozenset(["V1", "V2", "V3", "V4", "V5", "V7", "V8", "R1", "R2", "R3", "R5"])
DOC_ONLY = frozenset(["V6", "N5"])
FP_TESTS = {"PROBE": "probe"}
FP_TESTS.update({f"F{i}": "valid" for i in range(1, 7)})
FP_TESTS.update({"FX1": "valid", "FX2": "valid", "FX3": "valid", "FX4": "valid"})   # exact-representable vectors (Amendment 2 s1.1; Amendment 3 s1)
FP_CORE = frozenset(["F1", "F2", "F3", "F4", "FX1", "FX2", "FX3", "FX4"])

OUTCOMES = ("PASS", "FAIL", "UNSUPPORTED-API", "UNSUPPORTED-DOC", "INVALID-TEST", "OBSERVED-WRAP",
            "OBSERVED-SATURATE", "OBSERVED-OTHER", "PROBE-OK", "PROBE-UNSUPPORTED",
            "SKIPPED-PROBE-UNSUPPORTED")
ALLOWED = {
    "probe": {"PROBE-OK", "PROBE-UNSUPPORTED", "INVALID-TEST"},
    "valid": {"PASS", "FAIL", "UNSUPPORTED-API", "UNSUPPORTED-DOC", "INVALID-TEST", "SKIPPED-PROBE-UNSUPPORTED"},
    "control": {"OBSERVED-WRAP", "OBSERVED-SATURATE", "OBSERVED-OTHER", "UNSUPPORTED-API", "UNSUPPORTED-DOC",
                "INVALID-TEST", "SKIPPED-PROBE-UNSUPPORTED"},
}
ALLOWED["discriminator"] = ALLOWED["control"]
ALLOWED["residue"] = ALLOWED["control"]
SUCCESS_STATUS_REQUIRED = {"PASS", "PROBE-OK", "OBSERVED-WRAP", "OBSERVED-SATURATE", "OBSERVED-OTHER"}
UNSUPPORTED_FINAL = {"UNSUPPORTED-API", "SKIPPED-PROBE-UNSUPPORTED"}
# Addendum 1 section 3.4 (L192-202): (wrap prediction, saturation prediction)
PREDICTIONS = {
    "N1": (-2147483648, 2147483647),
    "N2": (2147468416, -2147483648),
    "N3": (-2147471591, 2147483647),
    "N4": (2147471591, -2147483648),
    "N6": (-2147483648, 2147483647),
    "D1": (16777216, 16777215),
}
IDENTITY_FIELDS = ("ok", "reasons", "expected_pci", "hip_pci", "uuid", "gcn_arch", "power_cap_uw",
                   "backend_setting", "binary_sha256", "suite_sha256")
POWER_CAP_UW = 210_000_000
GFX = "gfx1201"
NO_WRAP_K = {"full-range (-128)(-128)": 131071, "(-128)(127)": 132104, "centred |r|<=127": 133144}

# ---- statistics (Amendment 1 section 4.1-4.2, Amendment 2 section 4)
LOOKS = (16, 24, 32, 48, 64, 96, 128)
R_MAX = 3
ALPHA = Fraction(5, 100)
FAMILY_LOOKS = len(LOOKS) * (R_MAX + 1)
PER_LOOK_ALPHA = ALPHA / FAMILY_LOOKS
R1_THRESHOLD = 0.2
B_INITIAL = 50
ENERGY_LOOKS = (8, 12, 16, 24)


def _binom_cdf_counts(R):
    c, acc, out = 1, 0, []
    for j in range(R + 1):
        acc += c
        out.append(acc)
        c = c * (R - j) // (j + 1)
    return out


def rank_j(R, alpha):
    cdf = _binom_cdf_counts(R)
    tot = 1 << R
    a = Fraction(alpha)
    j = 0
    while j + 1 <= R // 2 and 2 * cdf[j] <= a * tot:
        j += 1
    return j


RANKS = {b: rank_j(b, PER_LOOK_ALPHA) for b in LOOKS}
RANKS_NO_RESTART = {b: rank_j(b, ALPHA / len(LOOKS)) for b in LOOKS}
ENERGY_RANKS = {w: rank_j(w, ALPHA / len(ENERGY_LOOKS)) for w in ENERGY_LOOKS}
assert RANKS == {16: 2, 24: 5, 32: 7, 48: 13, 64: 20, 96: 33, 128: 46}, RANKS   # Amendment 2 section 4.2
assert RANKS_NO_RESTART == {16: 3, 24: 6, 32: 9, 48: 15, 64: 21, 96: 35, 128: 49}
assert ENERGY_RANKS == {8: 1, 12: 2, 16: 3, 24: 6}

# ---- tau calibration (Amendment 2 section 5)
B2_MODES = ("fast", "accurate")
B2_N = tuple(range(12, 21))
B2_SQUARE = (256, 512, 1024, 4096, 8192, 16384)
B2_KB = ((32, 32, 131072), (32, 32, 131073), (32, 32, 262144))
B2_SHAPES = tuple((n, n, n) for n in B2_SQUARE) + B2_KB
B2_CLASSES = ("phi0.5", "phi1", "phi2", "phi4", "normal", "cancellation", "wide-exponent",
              "adversarial-truncation", "subnormal-output")
CAL_SEEDS = (1_000_000, 1_999_999)
EVAL_SEEDS = (2_000_000, 2_999_999)
S_CAL_MIN = 8
TAU_SAFETY = 4
SAMPLED_MIN_ENTRIES = 4096

B1_CALLS = ("hipblasGemmStridedBatchedEx.i8i32.TN", "hipblasDgemm.NN")
B1_PILOT_SIZES = (1000, 1024, 4096, 4100)
B1_GRID_SIZES = (1000, 1024, 2048, 3072, 4096, 4100, 8192, 16384)


# ================================================================== generic helpers
def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def _no_dupes(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            refuse("schema", f"duplicate key {k!r}")
        d[k] = v
    return d


def _reject_float(s):
    refuse("schema", f"JSON floating-point number {s!r}: floating-point values must be strings")


def _reject_const(s):
    refuse("schema", f"JSON constant {s!r} not allowed")


def strict_loads(text, where):
    try:
        return json.loads(text, object_pairs_hook=_no_dupes, parse_float=_reject_float,
                          parse_constant=_reject_const)
    except Refusal as e:
        raise Refusal(e.code, f"{where}: {e}") from None
    except ValueError as e:
        refuse("schema", f"{where}: invalid JSON ({e})")


def load_json_file(path):
    if not os.path.isfile(path):
        refuse("missing-input", f"required file {path} is missing")
    raw = open(path, "rb").read()
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError:
        refuse("schema", f"{path}: not ASCII")
    return strict_loads(text, path), sha256_bytes(raw)


def need(obj, key, typ, where):
    if not isinstance(obj, dict):
        refuse("schema", f"{where}: expected an object")
    if key not in obj:
        refuse("missing-input", f"{where}: missing field {key!r}")
    v = obj[key]
    if typ is int:
        ok = isinstance(v, int) and not isinstance(v, bool)
    elif typ is bool:
        ok = isinstance(v, bool)
    else:
        ok = isinstance(v, typ)
    if not ok:
        refuse("schema", f"{where}: field {key!r} has wrong type")
    return v


def fstr(v, where, lo=None, hi=None, positive=False):
    if not isinstance(v, str):
        refuse("schema", f"{where}: floating-point value must be a string")
    try:
        x = float(v)
    except ValueError:
        refuse("schema", f"{where}: not a number: {v!r}")
    if not math.isfinite(x):
        refuse("schema", f"{where}: not finite: {v!r}")
    if positive and not x > 0:
        refuse("schema", f"{where}: must be > 0: {v!r}")
    if lo is not None and x < lo or hi is not None and x > hi:
        refuse("schema", f"{where}: out of range [{lo}, {hi}]: {v!r}")
    return x


def fout(x):
    return repr(float(x))


# ================================================================== E-Q1
def read_q1_file(path):
    raw = open(path, "rb").read()
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError:
        refuse("schema", f"{path}: not ASCII")
    if "\r" in text:
        refuse("schema", f"{path}: carriage return present")
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    if not lines:
        refuse("identity-missing", f"{path}: empty file, no identity record")
    recs = []
    prev = ZERO_HASH
    for i, line in enumerate(lines):
        where = f"{os.path.basename(path)} line {i + 1}"
        if line == "":
            refuse("schema", f"{where}: empty line")
        obj = strict_loads(line, where)
        if not isinstance(obj, dict):
            refuse("schema", f"{where}: not an object")
        if canonical(obj) != line:
            refuse("schema", f"{where}: not canonical serialization")
        for key in ("kind", "seq", "prev_hash", "record_hash"):
            if key not in obj:
                refuse("hash-chain" if key in ("prev_hash", "record_hash", "seq") else "schema",
                       f"{where}: missing {key!r}")
        if not isinstance(obj["seq"], int) or isinstance(obj["seq"], bool) or obj["seq"] != i:
            refuse("hash-chain", f"{where}: seq {obj['seq']!r} != {i}")
        if not isinstance(obj["prev_hash"], str) or obj["prev_hash"] != prev:
            refuse("hash-chain", f"{where}: prev_hash does not equal the previous record_hash")
        body = {k: v for k, v in obj.items() if k != "record_hash"}
        h = hashlib.sha256((prev + "\n" + canonical(body)).encode("utf-8")).hexdigest()
        if obj["record_hash"] != h:
            refuse("hash-chain", f"{where}: record_hash mismatch (record altered)")
        prev = h
        recs.append(obj)
    return recs, sha256_bytes(raw), prev


def check_identity(rec, where):
    if rec.get("kind") != "identity":
        refuse("identity-missing", f"{where}: record seq 0 is not an identity record")
    for f in IDENTITY_FIELDS:
        if f not in rec:
            refuse("identity-missing", f"{where}: identity field {f!r} missing")
    if not isinstance(rec["ok"], bool) or not isinstance(rec["reasons"], list):
        refuse("schema", f"{where}: identity ok/reasons wrong type")
    if rec["ok"] is not True:
        refuse("identity-not-ok", f"{where}: identity ok=false, reasons={rec['reasons']!r}")
    if rec["reasons"]:
        refuse("identity-not-ok", f"{where}: identity ok=true but reasons non-empty: {rec['reasons']!r}")
    for f in ("expected_pci", "hip_pci", "uuid", "gcn_arch", "binary_sha256", "suite_sha256"):
        if not isinstance(rec[f], str) or not rec[f]:
            refuse("schema", f"{where}: identity {f} must be a non-empty string")
    if rec["hip_pci"].lower() != rec["expected_pci"].lower():
        refuse("identity-not-ok", f"{where}: hip_pci {rec['hip_pci']} != expected_pci {rec['expected_pci']}")
    if rec["gcn_arch"].split(":")[0] != GFX:
        refuse("identity-not-ok", f"{where}: gcn_arch {rec['gcn_arch']!r} is not {GFX}")
    if not isinstance(rec["power_cap_uw"], int) or isinstance(rec["power_cap_uw"], bool):
        refuse("schema", f"{where}: power_cap_uw must be an integer")
    if rec["power_cap_uw"] != POWER_CAP_UW:
        refuse("identity-not-ok", f"{where}: power_cap_uw {rec['power_cap_uw']} != {POWER_CAP_UW}")
    if rec["backend_setting"] not in SETTINGS:
        refuse("schema", f"{where}: backend_setting {rec['backend_setting']!r}")
    for f in ("binary_sha256", "suite_sha256"):
        if not HEX64.match(rec[f]):
            refuse("schema", f"{where}: {f} is not 64 lowercase hex")


def evaluate_path(path, tests, setting, where, flags):
    """tests: list of test records for this path, in file order. Returns the qualification dict."""
    table = INT_TESTS if path in INT_PATHS else FP_TESTS
    core = INT_CORE if path in INT_PATHS else FP_CORE
    hist = {}
    for t in tests:
        tid = t["test_id"]
        if tid not in table:
            refuse("schema", f"{where} {path}: unknown test_id {tid!r}")
        if t["class"] != table[tid]:
            refuse("schema", f"{where} {path} {tid}: class {t['class']!r} != {table[tid]!r}")
        if t["required_core"] != (tid in core):
            refuse("schema", f"{where} {path} {tid}: required_core {t['required_core']} contradicts Amendment 2 §1")
        if t["outcome"] not in ALLOWED[t["class"]]:
            refuse("schema", f"{where} {path} {tid}: outcome {t['outcome']} not allowed for class {t['class']}")
        if t["outcome"] == "UNSUPPORTED-DOC" and tid not in DOC_ONLY:
            refuse("schema", f"{where} {path} {tid}: UNSUPPORTED-DOC only for V6/N5")
        if tid in DOC_ONLY and t["outcome"] != "UNSUPPORTED-DOC":
            refuse("schema", f"{where} {path} {tid}: must be UNSUPPORTED-DOC (Amendment 1 §3.1)")
        if t["outcome"] in SUCCESS_STATUS_REQUIRED and t["api_status"] != 0:
            refuse("schema", f"{where} {path} {tid}: outcome {t['outcome']} with api_status {t['api_status']}")
        hist.setdefault(tid, []).append(t)
    missing = sorted(set(table) - set(hist))
    if missing:
        refuse("missing-input", f"{where} {path}: test IDs missing: {missing}")
    final = {}
    for tid, hs in hist.items():
        for h in hs[:-1]:
            if h["outcome"] != "INVALID-TEST":
                refuse("schema", f"{where} {path} {tid}: a re-run follows a non-INVALID-TEST outcome "
                                 f"({h['outcome']}); only INVALID-TEST may be re-run")
        final[tid] = hs[-1]
    probe = final["PROBE"]["outcome"]
    for tid, r in final.items():
        if tid == "PROBE" or tid in DOC_ONLY:
            continue
        if probe == "PROBE-UNSUPPORTED" and r["outcome"] != "SKIPPED-PROBE-UNSUPPORTED":
            refuse("schema", f"{where} {path} {tid}: probe unsupported but vector issued ({r['outcome']})")
        if probe == "PROBE-OK" and r["outcome"] == "SKIPPED-PROBE-UNSUPPORTED":
            refuse("schema", f"{where} {path} {tid}: skipped although the probe succeeded")
    valid = sorted(t for t, c in table.items() if c == "valid")
    fo = {t: final[t]["outcome"] for t in table}
    passes = [t for t in valid if fo[t] == "PASS"]
    fails = [t for t in valid if fo[t] == "FAIL"]
    core_not_pass = sorted(t for t in core if fo[t] != "PASS")
    core_unsupported = sorted(t for t in core if fo[t] in UNSUPPORTED_FINAL)
    pending = sorted(t for t in table if fo[t] == "INVALID-TEST")
    counts = {
        "pass": len(passes),
        "fail": len(fails),
        "unsupported_api": sum(fo[t] in UNSUPPORTED_FINAL for t in valid),
        "unsupported_doc": sum(fo[t] == "UNSUPPORTED-DOC" for t in valid),
        "invalid": sum(fo[t] == "INVALID-TEST" for t in valid),
    }
    reasons = []
    if not passes:
        reasons.append("(i) no PASS outcome (all-unsupported or empty is never qualification)")
    if core_not_pass:
        reasons.append(f"(ii) required-core not PASS: {core_not_pass}"
                       + (f"; UNSUPPORTED on required core {core_unsupported}: unsupported for intended use"
                          if core_unsupported else ""))
    if fails:
        reasons.append(f"(iii) FAIL among supported valid vectors: {fails}")
    if pending:
        reasons.append(f"(iv) INVALID-TEST pending: {pending}")
    restrictions = sorted(f"{t}: {fo[t]}" for t in valid if t not in core and fo[t] != "PASS")
    obs = {}
    for t in sorted(table):
        if table[t] in ("control", "discriminator", "residue"):
            r = final[t]
            o = {"outcome": r["outcome"], "observed": r["observed"]}
            if t in PREDICTIONS and isinstance(r["observed"], str) and re.fullmatch(r"-?\d+", r["observed"]):
                v = int(r["observed"])
                wrap, sat = PREDICTIONS[t]
                expect = {"OBSERVED-WRAP": v == wrap, "OBSERVED-SATURATE": v == sat,
                          "OBSERVED-OTHER": v not in (wrap, sat)}.get(r["outcome"])
                if expect is False:
                    flags.append(f"{where} {path} {t}: outcome {r['outcome']} inconsistent with observed {v} "
                                 f"(wrap {wrap}, saturate {sat}; Addendum 1 §3.4)")
                    o["classification_consistent"] = False
                elif expect is True:
                    o["classification_consistent"] = True
            elif t in PREDICTIONS and r["outcome"].startswith("OBSERVED"):
                o["classification_consistent"] = "not checkable (observed is not a single integer)"
            obs[t] = o
    return {
        "path": path, "backend_setting": setting, "probe": probe, "final_outcomes": fo,
        "counts": counts, "qualified_before_summary_check": not reasons, "reasons": reasons,
        "restrictions_noncore": restrictions, "observations_L_claims_only": obs,
    }


def evaluate_q1(d, flags):
    qdir = os.path.join(d, "q1")
    if not os.path.isdir(qdir):
        refuse("missing-input", f"{qdir} missing (E-Q1 input)")
    files = sorted(f for f in os.listdir(qdir) if f.endswith(".jsonl"))
    if len(files) != 3:
        refuse("missing-input", f"E-Q1 needs exactly 3 JSONL files (unset, 0, 1); found {len(files)}")
    per_setting = {}
    inputs = []
    ident_ref = None
    for fn in files:
        path = os.path.join(qdir, fn)
        recs, fsha, head = read_q1_file(path)
        check_identity(recs[0], fn)
        ident = recs[0]
        setting = ident["backend_setting"]
        if setting in per_setting:
            refuse("schema", f"two files for backend setting {setting!r}")
        key = tuple(ident[f].lower() if f.endswith("pci") else ident[f]
                    for f in ("expected_pci", "hip_pci", "uuid", "gcn_arch", "binary_sha256", "suite_sha256"))
        if ident_ref is None:
            ident_ref = key
        elif key != ident_ref:
            refuse("identity-not-ok", f"{fn}: device/binary identity differs from the other Q1 processes")
        if len(recs) < 2 or recs[-1].get("kind") != "summary":
            refuse("missing-input", f"{fn}: last record is not a summary")
        tests_by_path = {p: [] for p in ALL_PATHS}
        for r in recs[1:-1]:
            if r.get("kind") != "test":
                refuse("schema", f"{fn} seq {r['seq']}: kind {r.get('kind')!r}; only 'test' between identity and summary")
            for f, typ in (("path", str), ("backend_setting", str), ("test_id", str), ("class", str),
                           ("required_core", bool), ("outcome", str), ("api_status", int)):
                need(r, f, typ, f"{fn} seq {r['seq']}")
            if "observed" not in r or not (r["observed"] is None or isinstance(r["observed"], str)):
                refuse("schema", f"{fn} seq {r['seq']}: observed must be a string or null")
            if r["path"] not in ALL_PATHS:
                refuse("schema", f"{fn} seq {r['seq']}: unknown path {r['path']!r}")
            if r["backend_setting"] != setting:
                refuse("schema", f"{fn} seq {r['seq']}: backend_setting differs from the identity record")
            if r["class"] not in ALLOWED or r["outcome"] not in OUTCOMES:
                refuse("schema", f"{fn} seq {r['seq']}: class/outcome not in the fixed vocabulary")
            tests_by_path[r["path"]].append(r)
        summ = recs[-1]
        sp = need(summ, "paths", dict, f"{fn} summary")
        if set(sp) != set(ALL_PATHS):
            refuse("schema", f"{fn} summary.paths keys {sorted(sp)} != {sorted(ALL_PATHS)}")
        res = {}
        for p in ALL_PATHS:
            q = evaluate_path(p, tests_by_path[p], setting, fn, flags)
            s = sp[p]
            for f in ("pass", "fail", "unsupported_api", "unsupported_doc", "invalid"):
                need(s, f, int, f"{fn} summary.paths[{p}]")
            need(s, "qualified", bool, f"{fn} summary.paths[{p}]")
            disagree = [f for f in ("pass", "fail", "unsupported_api", "unsupported_doc", "invalid")
                        if s[f] != q["counts"][f]]
            if s["qualified"] != q["qualified_before_summary_check"]:
                disagree.append("qualified")
            q["harness_summary"] = {f: s[f] for f in ("qualified", "pass", "fail", "unsupported_api",
                                                     "unsupported_doc", "invalid")}
            q["harness_summary_agrees"] = not disagree
            if disagree:
                flags.append(f"{fn} {p}: harness summary disagrees with recomputation on {disagree}")
                q["reasons"].append(f"(vi) harness summary disagrees on {disagree}: not qualified until diagnosed")
            q["qualified"] = not q["reasons"]
            res[p] = q
        per_setting[setting] = res
        inputs.append({"file": f"q1/{fn}", "sha256": fsha, "backend_setting": setting, "records": len(recs),
                       "chain_head": head, "binary_sha256": ident["binary_sha256"],
                       "suite_sha256": ident["suite_sha256"], "hip_pci": ident["hip_pci"], "uuid": ident["uuid"]})
    if set(per_setting) != set(SETTINGS):
        refuse("missing-input", f"E-Q1 needs backend settings {SETTINGS}; found {sorted(per_setting)}")
    value = {}
    for p in ALL_PATHS:
        for s in SETTINGS:
            value[f"{p}|ROCBLAS_USE_HIPBLASLT={s}"] = per_setting[s][p]
    return {
        "inputs": inputs,
        "value": value,
        "qualified_paths": sorted(k for k, v in value.items() if v["qualified"]),
        "k_limits_initial_A_and_C": {
            "rule": "no-wrap limits only (Amendment 2 §2); wrap-consistent observations are L-claims and never "
                    "license K beyond these limits in the initial Track A and C experiments",
            "limits_K": NO_WRAP_K,
        },
        "consequence": "Tracks use only the (path, backend setting) pairs listed in qualified_paths, and only "
                       "for operand types and layouts that were supported and passed; non-core restrictions "
                       "are listed per path. K limits: no-wrap limits for every path.",
    }


# ================================================================== timing CIs
def lag1(x):
    m = sum(x) / len(x)
    den = sum((v - m) ** 2 for v in x)
    if den == 0:
        return 0.0
    return sum((x[i] - m) * (x[i + 1] - m) for i in range(len(x) - 1)) / den


def eval_timing(t, where, num, den, accounting):
    for f, v in (("numerator", num), ("denominator", den), ("accounting", accounting)):
        if need(t, f, str, where) != v:
            refuse("schema", f"{where}: {f} must be {v!r}")
    n = need(t, "n", int, where)
    b0 = need(t, "B_initial", int, where)
    if b0 != B_INITIAL:
        refuse("schema", f"{where}: B_initial {b0} != pre-registered {B_INITIAL}")
    scheds = need(t, "schedules", list, where)
    if not scheds:
        refuse("missing-input", f"{where}: no schedules")
    if len(scheds) > R_MAX + 1:
        refuse("schema", f"{where}: {len(scheds)} schedules > R_max+1 = {R_MAX + 1}")
    target = 0.01 if n >= 2048 else 0.02
    r1s = []
    for s, sc in enumerate(scheds):
        w = f"{where} schedule {s}"
        B = need(sc, "B", int, w)
        if B != b0 * 2 ** s:
            refuse("schema", f"{w}: B {B} != {b0 * 2 ** s}")
        bs = [fstr(v, f"{w} block {i}", positive=True) for i, v in enumerate(need(sc, "block_stats", list, w))]
        if len(bs) < LOOKS[0]:
            refuse("missing-input", f"{w}: fewer than {LOOKS[0]} blocks")
        r1 = lag1(bs[:LOOKS[0]])
        r1s.append(r1)
        last = s == len(scheds) - 1
        if abs(r1) > R1_THRESHOLD:
            if len(bs) > LOOKS[0]:
                refuse("schema", f"{w}: blocks recorded after the 16-block look although |r1| = {abs(r1):.4f} > 0.2 "
                                 f"requires {'a restart' if s < R_MAX else 'stopping'}")
            if s < R_MAX:
                if last:
                    refuse("missing-input", f"{w}: |r1| > 0.2 requires a restart with B = {2 * B}, none recorded")
                continue
            j = RANKS[16]
            srt = sorted(bs[:16])
            lo, hi = srt[j - 1], srt[16 - j]
            return dict(status="NON-CONVERGED-AUTOCORRELATION", lo=lo, hi=hi, median=statistics.median(bs[:16]),
                        look=16, schedules=s + 1, B=B, r1=r1s, target=target, blocks_ignored=0)
        if not last:
            refuse("schema", f"{w}: restart recorded but |r1| = {abs(r1):.4f} <= 0.2 (restart not licensed)")
        for b in LOOKS:
            if len(bs) < b:
                refuse("missing-input", f"{w}: schedule incomplete: {len(bs)} blocks, next look needs {b}")
            j = RANKS[b]
            srt = sorted(bs[:b])
            lo, hi = srt[j - 1], srt[b - j]
            med = statistics.median(bs[:b])
            if (hi - lo) / 2 <= target * med or b == LOOKS[-1]:
                st = "CONVERGED" if (hi - lo) / 2 <= target * med else "NON-CONVERGED-CHECKPOINT"
                return dict(status=st, lo=lo, hi=hi, median=med, look=b, schedules=s + 1, B=B, r1=r1s,
                            target=target, blocks_ignored=len(bs) - b)
    raise AssertionError("unreachable")


def ci_out(c):
    return {"status": c["status"], "Lo": fout(c["lo"]), "U": fout(c["hi"]), "median": fout(c["median"]),
            "half_width": fout((c["hi"] - c["lo"]) / 2), "stopping_look_blocks": c["look"],
            "schedules_used": c["schedules"], "B_final": c["B"], "r1_per_schedule": [fout(r) for r in c["r1"]],
            "target_fraction": fout(c["target"]), "blocks_ignored_after_stop": c["blocks_ignored"],
            "ranks": f"{RANKS[c['look']]}..{c['look'] + 1 - RANKS[c['look']]}",
            "method": f"distribution-free median CI of block statistics; Bonferroni alpha/{FAMILY_LOOKS} per look "
                      f"over {len(LOOKS)} looks x {R_MAX + 1} schedules (Amendment 2 §4)"}


def RES(v, where):
    if v not in ("PASS", "FAIL"):
        refuse("schema", f"{where}: must be 'PASS' or 'FAIL', got {v!r}")
    return v


# ================================================================== E-C1..E-C3
def evaluate_c(d, flags):
    obj, fsha = load_json_file(os.path.join(d, "c_pilot.json"))
    if need(obj, "schema", str, "c_pilot") != "atlas.pilot.c.v1":
        refuse("schema", "c_pilot.schema")
    inputs = {"file": "c_pilot.json", "sha256": fsha}
    # ---- E-C1
    p2 = need(obj, "c_p2", dict, "c_pilot")
    tl = need(p2, "tl", list, "c_p2")
    seen = {}
    for i, e in enumerate(tl):
        w = f"c_p2.tl[{i}]"
        n, c, arm = need(e, "n", int, w), need(e, "c", int, w), need(e, "arm", str, w)
        if n != 1024 or c not in (8, 20) or arm not in ("C1", "C2"):
            refuse("schema", f"{w}: (n, c, arm) = ({n}, {c}, {arm}) is not a C-P2 TL point")
        if (c, arm) in seen:
            refuse("schema", f"{w}: duplicate TL entry")
        ent = {"fre": RES(need(e, "fre", str, w), w + ".fre")}
        if arm == "C1":
            ent["mie"] = RES(need(e, "mie", str, w), w + ".mie")
            ent["dre"] = RES(need(e, "dre", str, w), w + ".dre")
        seen[(c, arm)] = ent
    miss = [k for k in ((8, "C1"), (8, "C2"), (20, "C1"), (20, "C2")) if k not in seen]
    if miss:
        refuse("missing-input", f"c_p2.tl missing {miss}")
    wn = need(p2, "w_negative", dict, "c_p2")
    if (need(wn, "n", int, "w_negative"), need(wn, "c", int, "w_negative"),
            need(wn, "label", str, "w_negative")) != (1024, 8, "CERTIFIED-NEGATIVE"):
        refuse("schema", "w_negative must be the CERTIFIED-NEGATIVE W control at n=1024, c=8")
    flagged = need(wn, "flagged", bool, "w_negative")
    fre_ok = all(seen[k]["fre"] == "PASS" for k in seen)
    c1_ok = all(seen[(c, "C1")][x] == "PASS" for c in (8, 20) for x in ("mie", "dre"))
    ec1 = fre_ok and c1_ok and flagged
    out = {"E-C1": {"inputs": {"tl": {f"c={c},{a}": seen[(c, a)] for (c, a) in sorted(seen)},
                               "w_negative_flagged": flagged},
                    "value": ec1,
                    "consequence": "Track C timing may expand (E-C2, E-C3)" if ec1 else
                    "Track C timing does not expand; the exactness failure is diagnosed (Amendment 1 §1.3 as "
                    "amended by Amendment 2 §3)"}}
    # ---- E-C2
    p1 = need(obj, "c_p1", dict, "c_pilot")
    pts = need(p1, "points", list, "c_p1")
    got = {}
    exact_fail = []
    for i, e in enumerate(pts):
        w = f"c_p1.points[{i}]"
        n, dd, c, role = need(e, "n", int, w), need(e, "d", int, w), need(e, "c", int, w), need(e, "c_role", str, w)
        if n not in (1024, 4096) or dd not in (2, 8) or not 8 <= c <= 20:
            refuse("schema", f"{w}: (n, d, c) = ({n}, {dd}, {c}) not a C-P1 point")
        if role not in ("min-admitted", "c20", "min-admitted=c20") or (role != "min-admitted" and c != 20) \
                or (role == "min-admitted" and c == 20):
            refuse("schema", f"{w}: c_role {role!r} inconsistent with c = {c}")
        if (n, dd, role) in got:
            refuse("schema", f"{w}: duplicate C-P1 point")
        ex = need(e, "exactness", dict, w)
        for arm in ("C1", "C2"):
            if RES(need(ex, arm, str, w + ".exactness"), w) == "FAIL":
                exact_fail.append(f"n={n},d={dd},c={c},{arm}")
        comps = need(e, "comparisons", dict, w)
        shares = need(e, "c1_recon_conv_share", dict, w)
        cis = {}
        sh = {}
        for acc in ("cold-operand", "amortized"):
            t = need(comps, acc, dict, w + ".comparisons")
            if need(t, "n", int, w) != n:
                refuse("schema", f"{w}.{acc}: timing n differs from the point's n")
            cis[acc] = eval_timing(t, f"{w}.{acc}", "C2", "C1", acc)
            sh[acc] = fstr(need(shares, acc, str, w + ".c1_recon_conv_share"), f"{w}.share.{acc}", 0.0, 1.0)
        got[(n, dd, role)] = dict(c=c, cis=cis, shares=sh)
    for n in (1024, 4096):
        for dd in (2, 8):
            roles = {r for (nn, d2, r) in got if (nn, d2) == (n, dd)}
            if roles not in ({"min-admitted", "c20"}, {"min-admitted=c20"}):
                refuse("missing-input", f"C-P1 point n={n}, d={dd}: need c = minimum admitted and c = 20 "
                                        f"(or one 'min-admitted=c20' entry); found {sorted(roles)}")
    ptab = {}
    all_u_ge1, any_u_lt1, all_share = True, False, True
    for (n, dd, role) in sorted(got):
        g = got[(n, dd, role)]
        u = max(g["cis"][a]["hi"] for a in g["cis"])
        hw = {a: (g["cis"][a]["hi"] - g["cis"][a]["lo"]) / 2 for a in g["cis"]}
        share_lt = all(g["shares"][a] < hw[a] for a in g["cis"])
        any_u_lt1 |= u < 1
        all_u_ge1 &= u >= 1
        all_share &= share_lt
        for a in g["cis"]:
            if g["cis"][a]["status"] != "CONVERGED":
                flags.append(f"C-P1 n={n} d={dd} c={g['c']} {a}: {g['cis'][a]['status']}")
        ptab[f"n={n},d={dd},c={g['c']},{role}"] = {
            "u": fout(u), "ci": {a: ci_out(g["cis"][a]) for a in g["cis"]},
            "c1_recon_conv_share": {a: fout(g["shares"][a]) for a in g["shares"]},
            "share_below_half_width_both_accountings": share_lt}
    if exact_fail:
        val, cons = "BLOCKED-EXACTNESS", (f"exactness failed at {exact_fail}: no E-C2 branch is taken; the "
                                          f"variant is excluded and diagnosed (Amendment 1 §1.3, Amendment 2 §3)")
    elif any_u_lt1:
        val, cons = "a", "the full P §6.3 grid for C2 vs C1"
    elif all_u_ge1 and all_share:
        val, cons = "b", ("run only the confirmation points n in {2048, 8192}, d = 8; if none is supported there, "
                          "H_C is rejected (P L275) and no further grid is run (P L101)")
    else:
        val, cons = "c", "the grid restricted to d in {4, 8}, n >= 1024"
    if not ec1:
        cons = f"NOT APPLIED (E-C1 false). Branch computed for the record: {cons}"
    out["E-C2"] = {"inputs": {"points": ptab, "point_definition": "(n, d, c) with c in {min admitted, 20} "
                              "(Amendment 2 §6.4)"}, "value": val, "consequence": cons}
    # ---- E-C3
    p3 = need(obj, "c_p3", dict, "c_pilot")
    if (need(p3, "n", int, "c_p3"), need(p3, "d", int, "c_p3"), need(p3, "c", int, "c_p3"),
            need(p3, "contract", str, "c_p3")) != (1024, 8, 20, "R-odd(173)"):
        refuse("schema", "c_p3 must be n=1024, d=8, c=20, contract R-odd(173)")
    ex = need(p3, "exactness", dict, "c_p3")
    ex3 = [a for a in ("C1", "C3") if RES(need(ex, a, str, "c_p3.exactness"), "c_p3") == "FAIL"]
    comps = need(p3, "comparisons", dict, "c_p3")
    cis = {}
    for acc in ("cold-operand", "amortized"):
        t = need(comps, acc, dict, "c_p3.comparisons")
        if need(t, "n", int, "c_p3") != 1024:
            refuse("schema", "c_p3 timing n must be 1024")
        cis[acc] = eval_timing(t, f"c_p3.{acc}", "C3", "C1", acc)
        if cis[acc]["status"] != "CONVERGED":
            flags.append(f"C-P3 {acc}: {cis[acc]['status']}")
    u3 = max(c["hi"] for c in cis.values())
    if ex3:
        v3, c3 = "BLOCKED-EXACTNESS", f"exactness failed for {ex3}: diagnosed per Amendment 1 §1.3 / Amendment 2 §3"
    else:
        v3 = u3 < 1
        c3 = "C3 at every n of the grid, d = 8" if v3 else "C3 at n in {4096, 8192}, d = 8 only"
    if not ec1:
        c3 = f"NOT APPLIED (E-C1 false). Branch computed for the record: {c3}"
    out["E-C3"] = {"inputs": {"ci": {a: ci_out(cis[a]) for a in cis}, "u": fout(u3)}, "value": v3, "consequence": c3}
    for k in out:
        out[k]["inputs"]["file"] = inputs
    return out


# ================================================================== E-A
def evaluate_a(d, flags):
    obj, fsha = load_json_file(os.path.join(d, "a_pilot.json"))
    if need(obj, "schema", str, "a_pilot") != "atlas.pilot.a.v1":
        refuse("schema", "a_pilot.schema")
    pts = need(obj, "points", list, "a_pilot")
    got = {}
    for i, e in enumerate(pts):
        w = f"a_pilot.points[{i}]"
        wv, cand, n = need(e, "w", int, w), need(e, "candidate", str, w), need(e, "n", int, w)
        if wv not in (16, 32) or cand not in ("A1", "A2") or n not in (1024, 8192):
            refuse("schema", f"{w}: (w, candidate, n) = ({wv}, {cand}, {n}) not an A-P point")
        if need(e, "seed", int, w) != 1 or need(e, "input", str, w) != "full-range-uniform":
            refuse("schema", f"{w}: A-P uses full-range uniform seed 1")
        if (wv, cand, n) in got:
            refuse("schema", f"{w}: duplicate")
        ex = need(e, "exactness", dict, w)
        exf = [a for a in ("A0", cand) if RES(need(ex, a, str, w + ".exactness"), w) == "FAIL"]
        t = need(e, "comparison", dict, w)
        if need(t, "n", int, w) != n:
            refuse("schema", f"{w}: timing n differs")
        got[(wv, cand, n)] = (exf, eval_timing(t, w, cand, "A0", "end-to-end"))
    miss = [(wv, c, n) for wv in (16, 32) for c in ("A1", "A2") for n in (1024, 8192) if (wv, c, n) not in got]
    if miss:
        refuse("missing-input", f"A-P points missing: {miss}")
    val = {}
    for wv in (16, 32):
        for cand in ("A1", "A2"):
            cs = {n: got[(wv, cand, n)][1] for n in (1024, 8192)}
            exf = sum((got[(wv, cand, n)][0] for n in (1024, 8192)), [])
            for n in cs:
                if cs[n]["status"] != "CONVERGED":
                    flags.append(f"A-P w={wv} {cand} n={n}: {cs[n]['status']}")
            if exf:
                br, cons = "EXCLUDED-EXACTNESS", (f"exactness failed ({exf}): (w, A_i) excluded until diagnosed "
                                                  f"(Amendment 1 §1.3, Amendment 2 §3)")
            elif any(cs[n]["hi"] < 1 for n in cs):
                br, cons = "a", "the full P §7.2 grid for this (w, A_i)"
            elif all(cs[n]["lo"] > 1 for n in cs):
                br, cons = "b", ("a confirmation at n = 16384 only; if not supported there, H_A is rejected for "
                                 "this (w, A_i) (P L305)")
            else:
                br, cons = "c", "n in {2048, 4096, 16384}"
            val[f"w={wv},{cand}"] = {"branch": br, "consequence": cons,
                                     "ci": {f"n={n}": ci_out(cs[n]) for n in cs}}
    return {"E-A": {"inputs": {"file": {"file": "a_pilot.json", "sha256": fsha}}, "value": val,
                    "consequence": "per (w, A_i), see value[*].consequence"}}


# ================================================================== E-B1..E-B3
def b2_cell(r):
    return (r["mode"], r["N"], (r["m"], r["n"], r["k"]))


def cell_key(mode, N, shape):
    return f"{mode}|N={N}|{shape[0]}x{shape[1]}x{shape[2]}"


def validate_b2rec(r, w, evaluation):
    for f, typ in (("seq", int), ("mode", str), ("N", int), ("m", int), ("n", int), ("k", int),
                   ("input_class", str), ("alpha", str), ("beta", str), ("seed", int), ("a_sha256", str),
                   ("b_sha256", str), ("verification", str), ("entries_checked", int), ("max_ratio", str),
                   ("zero_den_nonzero_err", int)):
        need(r, f, typ, w)
    if evaluation:
        need(r, "tau_table_sha256", str, w)
    if r["mode"] not in B2_MODES or r["N"] not in B2_N or r["input_class"] not in B2_CLASSES:
        refuse("schema", f"{w}: (mode, N, class) not pre-registered")
    shape = (r["m"], r["n"], r["k"])
    if shape not in B2_SHAPES:
        refuse("schema", f"{w}: shape {shape} not pre-registered (Amendment 2 §5.1)")
    if (r["alpha"], r["beta"]) != ("1", "0"):
        refuse("schema", f"{w}: contract records need alpha = 1, beta = 0 (P L331)")
    for f in ("a_sha256", "b_sha256"):
        if not HEX64.match(r[f]):
            refuse("schema", f"{w}: {f} not 64 lowercase hex")
    exhaustive_required = shape in B2_KB or shape[0] <= 1024
    if r["verification"] not in ("exhaustive-exact", "sampled"):
        refuse("schema", f"{w}: verification {r['verification']!r}")
    if exhaustive_required and r["verification"] != "exhaustive-exact":
        refuse("schema", f"{w}: shape {shape} requires exhaustive-exact verification (P L335, L208)")
    if r["verification"] == "exhaustive-exact" and r["entries_checked"] != r["m"] * r["n"]:
        refuse("schema", f"{w}: exhaustive-exact but entries_checked != m*n")
    if r["verification"] == "sampled" and r["entries_checked"] < SAMPLED_MIN_ENTRIES:
        refuse("schema", f"{w}: sampled verification with fewer than {SAMPLED_MIN_ENTRIES} entries")
    if r["zero_den_nonzero_err"] < 0 or r["entries_checked"] < 1:
        refuse("schema", f"{w}: negative count")
    return fstr(r["max_ratio"], w + ".max_ratio", lo=0.0)


def ceil_log2(x):
    """smallest integer e with 2**e >= x, for x > 0 (exact, via frexp)."""
    m, e = math.frexp(x)
    return e - 1 if m == 0.5 else e


def compute_tau_table(cal):
    cells = {}
    for r, rho in cal:
        k = cell_key(*b2_cell(r))
        c = cells.setdefault(k, {"rho": 0.0, "records": 0, "class": {}})
        c["rho"] = max(c["rho"], rho)
        c["records"] += 1
        c["class"][r["input_class"]] = max(c["class"].get(r["input_class"], 0.0), rho)
    out = {}
    for k in sorted(cells):
        c = cells[k]
        e = 0 if c["rho"] == 0 else max(0, ceil_log2(TAU_SAFETY * c["rho"]))
        out[k] = {"log2_tau": e, "rho_max": fout(c["rho"]), "records": c["records"],
                  "class_rho_max": {cl: fout(v) for cl, v in sorted(c["class"].items())}}
    return {"schema": "atlas.tau.v1", "safety_factor": TAU_SAFETY, "s_cal_min": S_CAL_MIN,
            "rule": "log2_tau = max(0, ceil(log2(safety_factor * rho_max))); rho_max over all classes and seeds "
                    "of the cell (Amendment 2 §5.4)", "cells": out}


def b2_calibration(b2, freeze_required):
    """Validate calibration (and evaluation, if any) records; separation and coverage checks; tau table."""
    cal_raw = need(b2, "calibration", list, "b2")
    ev_raw = b2.get("evaluation", [])
    if not isinstance(ev_raw, list):
        refuse("schema", "b2.evaluation must be a list")
    if freeze_required:
        frz = need(b2, "tau_freeze", dict, "b2")
        fseq = need(frz, "seq", int, "b2.tau_freeze")
        fhash = need(frz, "tau_table_sha256", str, "b2.tau_freeze")
    else:
        if ev_raw:
            refuse("tau-before-freeze", "evaluation records are present while tau is being computed for freezing")
        fseq, fhash = None, None
    cal = [(r, validate_b2rec(r, f"b2.calibration[{i}]", False)) for i, r in enumerate(cal_raw)]
    ev = [(r, validate_b2rec(r, f"b2.evaluation[{i}]", True)) for i, r in enumerate(ev_raw)]
    # separation (Amendment 2 section 5.3)
    cs = {r["seed"] for r, _ in cal}
    es = {r["seed"] for r, _ in ev}
    if cs & es:
        refuse("seed-overlap", f"calibration and evaluation share seeds {sorted(cs & es)[:5]}")
    cm = {h for r, _ in cal for h in (r["a_sha256"], r["b_sha256"])}
    em = {h for r, _ in ev for h in (r["a_sha256"], r["b_sha256"])}
    if cm & em:
        refuse("matrix-overlap", f"an evaluation matrix hash appears in calibration: {sorted(cm & em)[:3]}")
    for r, _ in cal:
        if not CAL_SEEDS[0] <= r["seed"] <= CAL_SEEDS[1]:
            refuse("seed-overlap", f"calibration seed {r['seed']} outside the calibration range {CAL_SEEDS}")
    for r, _ in ev:
        if not EVAL_SEEDS[0] <= r["seed"] <= EVAL_SEEDS[1]:
            refuse("seed-overlap", f"evaluation seed {r['seed']} outside the evaluation range {EVAL_SEEDS}")
    seqs = [r["seq"] for r, _ in cal] + [r["seq"] for r, _ in ev] + ([fseq] if fseq is not None else [])
    if len(set(seqs)) != len(seqs):
        refuse("schema", "b2 seq values are not unique")
    if fseq is not None:
        late_cal = [r["seq"] for r, _ in cal if r["seq"] > fseq]
        if late_cal:
            refuse("tau-freeze", f"calibration records after the tau freeze (seq {late_cal[:5]})")
        early_ev = [r["seq"] for r, _ in ev if r["seq"] < fseq]
        if early_ev:
            refuse("tau-before-freeze", f"evaluation records precede the tau freeze (seq {early_ev[:5]})")
    dup = set()
    for r, _ in cal:
        k = (b2_cell(r), r["input_class"], r["seed"])
        if k in dup:
            refuse("schema", f"duplicate calibration record {k}")
        dup.add(k)
    # coverage (Amendment 2 section 5.1-5.2)
    seeds_per = {}
    for r, _ in cal:
        seeds_per.setdefault((b2_cell(r), r["input_class"]), set()).add(r["seed"])
    short = [(cell_key(m, N, s), cl) for m in B2_MODES for N in B2_N for s in B2_SHAPES for cl in B2_CLASSES
             if len(seeds_per.get(((m, N, s), cl), ())) < S_CAL_MIN]
    if short:
        refuse("missing-input", f"tau calibration does not cover {len(short)} required (cell, class) pairs "
                                f"with >= {S_CAL_MIN} seeds, e.g. {short[:3]}")
    table = compute_tau_table(cal)
    th = sha256_bytes(canonical(table).encode("ascii"))
    return cal, ev, fseq, fhash, table, th


def evaluate_b(d, flags, want):
    obj, fsha = load_json_file(os.path.join(d, "b_pilot.json"))
    if need(obj, "schema", str, "b_pilot") != "atlas.pilot.b.v1":
        refuse("schema", "b_pilot.schema")
    finput = {"file": "b_pilot.json", "sha256": fsha}
    out = {}
    if "E-B1" in want:
        recs = need(need(obj, "b1", dict, "b_pilot"), "records", list, "b1")
        got = {}
        for i, r in enumerate(recs):
            w = f"b1.records[{i}]"
            call, st, size = need(r, "call", str, w), need(r, "backend_setting", str, w), need(r, "size", int, w)
            det = need(r, "determinable", bool, w)
            if call not in B1_CALLS or st not in SETTINGS or size not in B1_PILOT_SIZES:
                refuse("schema", f"{w}: (call, setting, size) not a B-P B1 point")
            lab, sol = r.get("backend_label"), r.get("solution_name")
            if det and not (isinstance(lab, str) and lab and isinstance(sol, str) and sol):
                refuse("schema", f"{w}: determinable entry needs backend_label and solution_name")
            if (call, st, size) in got:
                refuse("schema", f"{w}: duplicate")
            got[(call, st, size)] = (lab, sol) if det else None
        val = {}
        anydiff = False
        for call in B1_CALLS:
            for st in SETTINGS:
                miss = [s for s in B1_PILOT_SIZES if (call, st, s) not in got]
                if miss:
                    refuse("missing-input", f"B1 {call} setting {st}: sizes missing {miss}")
                add, red, pairs = [], [], []
                for a, b in zip(B1_PILOT_SIZES, B1_PILOT_SIZES[1:]):
                    da, db = got[(call, st, a)], got[(call, st, b)]
                    differ = da is None or db is None or da != db
                    inner = [s for s in B1_GRID_SIZES if a < s < b]
                    pairs.append({"pair": [a, b], "differ": differ,
                                  "undeterminable": da is None or db is None})
                    (add if differ else red).extend(inner)
                    anydiff |= differ
                outside = [s for s in B1_GRID_SIZES if s < B1_PILOT_SIZES[0] or s > B1_PILOT_SIZES[-1]]
                val[f"{call}|ROCBLAS_USE_HIPBLASLT={st}"] = {
                    "adjacent_pairs": pairs, "add_sizes": add, "not_run_redundant": red,
                    "outside_pilot_range_run_per_P_8_1": outside}
        out["E-B1"] = {"inputs": {"file": finput}, "value": anydiff, "per_call_setting": val,
                       "consequence": "per (call, setting): add_sizes are added (P §8.1 sizes between adjacent pilot "
                                      "sizes whose (backend label, solution name) differ or are undeterminable); "
                                      "not_run_redundant are recorded 'not run: redundant' (P L101)"}
    if "E-B2" in want:
        b2 = need(obj, "b2", dict, "b_pilot")
        cal, ev, fseq, fhash, table, th = b2_calibration(b2, freeze_required=True)
        evcells = {(b2_cell(r), r["input_class"]) for r, _ in ev}
        kb_short = [(cell_key(m, N, s), cl) for m in B2_MODES for N in B2_N for s in B2_KB for cl in B2_CLASSES
                    if ((m, N, s), cl) not in evcells]
        if kb_short:
            refuse("missing-input", f"K-blocking evaluation (moved from P L208) missing {len(kb_short)} cells, "
                                    f"e.g. {kb_short[:3]}")
        if th != fhash:
            refuse("tau-freeze", f"recomputed tau table sha256 {th} != frozen {fhash}")
        bad = [i for i, (r, _) in enumerate(ev) if r["tau_table_sha256"] != fhash]
        if bad:
            refuse("tau-freeze", f"evaluation records {bad[:5]} reference a different tau table")
        summ = {}
        viol = []
        for r, rho in ev:
            k = cell_key(*b2_cell(r))
            e = table["cells"][k]["log2_tau"]
            over = (rho > 0 and ceil_log2(rho) > e) or r["zero_den_nonzero_err"] > 0   # rho > 2^e, exact
            s = summ.setdefault(f"{r['mode']}|N={r['N']}", {"records": 0, "violations": 0})
            s["records"] += 1
            if over:
                s["violations"] += 1
                viol.append({"seq": r["seq"], "cell": k, "class": r["input_class"], "seed": r["seed"],
                             "max_ratio": r["max_ratio"], "log2_tau": e,
                             "zero_den_nonzero_err": r["zero_den_nonzero_err"]})
        calzero = sorted({cell_key(*b2_cell(r)) for r, _ in cal if r["zero_den_nonzero_err"] > 0})
        if calzero:
            flags.append(f"tau calibration records with errors where (|A||B|) = 0 in cells {calzero[:5]}")
        if viol:
            flags.append(f"B2 contract violations in {len(viol)} evaluation records (findings, P L74)")
        out["E-B2"] = {"inputs": {"file": finput, "calibration_records": len(cal), "evaluation_records": len(ev),
                                  "freeze_seq": fseq, "seed_ranges": {"calibration": list(CAL_SEEDS),
                                                                      "evaluation": list(EVAL_SEEDS)}},
                       "value": {"tau_table_sha256": th, "tau_table": table, "evaluation_by_mode_N": summ,
                                 "contract_violations": viol, "calibration_zero_den_cells": calzero},
                       "consequence": "tau frozen per (mode, N, shape) as in this table (hash above); the P §8.2 grid "
                                      "runs as written and each record is judged against its cell's tau; violations "
                                      "are accuracy findings, not protocol failures (P L74)"}
    if "E-B3" in want:
        pts = need(need(obj, "b3", dict, "b_pilot"), "points", list, "b3")
        got = {}
        for i, r in enumerate(pts):
            w = f"b3.points[{i}]"
            mode, N, n = need(r, "mode", str, w), need(r, "N", int, w), need(r, "n", int, w)
            if mode not in B2_MODES or N not in (14, 20) or n not in (1024, 8192):
                refuse("schema", f"{w}: not a B-P B3 point")
            if (mode, N, n) in got:
                refuse("schema", f"{w}: duplicate")
            got[(mode, N, n)] = fstr(need(r, "gemm_phase_share", str, w), w, 0.0, 1.0)
        val = {}
        anyopp = False
        for mode in B2_MODES:
            for N in (14, 20):
                if (mode, N, 1024) not in got or (mode, N, 8192) not in got:
                    refuse("missing-input", f"B3 ({mode}, N={N}) needs n = 1024 and 8192")
                s1, s2 = got[(mode, N, 1024)], got[(mode, N, 8192)]
                opp = (s1 > 0.5) != (s2 > 0.5)
                anyopp |= opp
                if opp:
                    add = [2048, 4096]
                elif s1 <= 0.5 and s2 <= 0.5:
                    add = [16384]
                else:
                    add = [512]
                val[f"{mode}|N={N}"] = {"share_1024": fout(s1), "share_8192": fout(s2), "opposite_sides": opp,
                                        "add_n": add}
        out["E-B3"] = {"inputs": {"file": finput}, "value": val,
                       "consequence": "per (mode, N): opposite sides (one share > 0.5, the other <= 0.5) -> add n in "
                                      "{2048, 4096}; both <= 0.5 -> add n = 16384; both > 0.5 -> add n = 512"}
    return out


# ================================================================== main
PREDICATES = ("E-Q1", "E-C1", "E-C2", "E-C3", "E-A", "E-B1", "E-B2", "E-B3")


def check_freeze(d, amendment=None):
    self_sha = sha256_bytes(open(os.path.abspath(__file__), "rb").read())
    frz, frz_sha = load_json_file(os.path.join(d, "freeze.json"))
    if need(frz, "schema", str, "freeze") != "atlas.freeze.v1":
        refuse("schema", "freeze.schema")
    a2 = need(frz, "amendment2_sha256", str, "freeze")
    ev = need(frz, "evaluator_sha256", str, "freeze")
    if not HEX64.match(a2) or not HEX64.match(ev):
        refuse("schema", "freeze hashes must be 64 lowercase hex")
    if ev != self_sha:
        refuse("freeze", f"this evaluator's sha256 {self_sha} differs from the frozen {ev}")
    if amendment is not None and sha256_bytes(open(amendment, "rb").read()) != a2:
        refuse("freeze", "the given amendment file's sha256 differs from freeze.amendment2_sha256")
    return self_sha, a2, frz_sha


def evaluate(d, want, amendment=None):
    flags = []
    self_sha, a2, frz_sha = check_freeze(d, amendment)
    out = {}
    if "E-Q1" in want:
        out["E-Q1"] = evaluate_q1(d, flags)
    if want & {"E-C1", "E-C2", "E-C3"}:
        c = evaluate_c(d, flags)
        out.update({k: v for k, v in c.items() if k in want})
    if "E-A" in want:
        out.update(evaluate_a(d, flags))
    if want & {"E-B1", "E-B2", "E-B3"}:
        out.update(evaluate_b(d, flags, want))
    return {
        "evaluator": EVALUATOR_ID, "evaluator_sha256": self_sha, "amendment2_sha256": a2,
        "freeze_file_sha256": frz_sha, "predicates_evaluated": sorted(want),
        "constants": {"R_max": R_MAX, "looks": list(LOOKS), "per_look_alpha": f"{PER_LOOK_ALPHA}",
                      "ranks": {str(b): f"{RANKS[b]}..{b + 1 - RANKS[b]}" for b in LOOKS},
                      "energy_ranks_no_restart": {str(w): f"{ENERGY_RANKS[w]}..{w + 1 - ENERGY_RANKS[w]}"
                                                  for w in ENERGY_LOOKS},
                      "r1_threshold": fout(R1_THRESHOLD), "B_initial": B_INITIAL,
                      "tau_safety_factor": TAU_SAFETY, "s_cal_min": S_CAL_MIN,
                      "seed_ranges": {"calibration": list(CAL_SEEDS), "evaluation": list(EVAL_SEEDS)}},
        "decisions": out, "flags": sorted(flags),
    }


def main(argv):
    ap = argparse.ArgumentParser(description="Atlas frozen pilot-expansion evaluator (Amendment 2)")
    ap.add_argument("results_dir")
    ap.add_argument("--predicates", default=",".join(PREDICATES))
    ap.add_argument("--out")
    ap.add_argument("--amendment")
    ap.add_argument("--emit-tau-table", action="store_true",
                    help="compute the tau table from b_pilot.json calibration records only (no evaluation "
                         "records may be present) and print it with its sha256, for freezing")
    try:
        a = ap.parse_args(argv)
    except SystemExit:
        return 64
    want = {p.strip() for p in a.predicates.split(",") if p.strip()}
    if not want or want - set(PREDICATES):
        print(f"usage: unknown predicates {sorted(want - set(PREDICATES))}", file=sys.stderr)
        return 64
    try:
        if a.emit_tau_table:
            check_freeze(a.results_dir, a.amendment)
            obj, _ = load_json_file(os.path.join(a.results_dir, "b_pilot.json"))
            _, _, _, _, table, th = b2_calibration(need(obj, "b2", dict, "b_pilot"), freeze_required=False)
            res = {"tau_table": table, "tau_table_sha256": th, "flags": []}
        else:
            res = evaluate(a.results_dir, want, a.amendment)
    except Refusal as e:
        print(str(e), file=sys.stderr)
        return 2
    text = json.dumps(res, sort_keys=True, indent=1, ensure_ascii=True) + "\n"
    if a.out:
        with open(a.out, "w", encoding="ascii") as f:
            f.write(text)
    else:
        sys.stdout.write(text)
    return 3 if res["flags"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
