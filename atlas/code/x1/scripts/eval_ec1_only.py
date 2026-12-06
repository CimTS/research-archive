"""X1 shim for E-C1 ONLY with the FROZEN evaluator v2 (sha256 621d946a...). evaluate_c() in v2 unconditionally requires a c_p3 block,
but C-P3 is not authorized in X1, and placeholder C-P3 data would be fabricated input. This shim:
  1. verifies the evaluator file's sha256 against freeze.json (the module's own check_freeze);
  2. takes the source text of evaluate_c() from the frozen file BYTE-FOR-BYTE, up to (not including) the line '    # ---- E-C2';
  3. appends the frozen function's own epilogue for the 'inputs' attachment and 'return out';
  4. executes it in the frozen module's namespace (its eval_timing, RES, ci_out, constants), so no decision logic is re-implemented.
Usage: python3 -I eval_c_shim.py <results_dir> <out.json>"""
import hashlib, importlib.util, json, sys, os
EV = "<research-root>/Q1P/evaluator/atlas_pilot_evaluator_v2.py"
FROZEN = "621d946a"
src = open(EV, "rb").read(); assert hashlib.sha256(src).hexdigest().startswith(FROZEN), "evaluator hash"
spec = importlib.util.spec_from_file_location("atlas_pilot_evaluator_v2", EV); ev = importlib.util.module_from_spec(spec); spec.loader.exec_module(ev)
lines = src.decode().split("\n")
a = lines.index("def evaluate_c(d, flags):"); b = next(i for i in range(a, len(lines)) if lines[i] == "    # ---- E-C2")
body = "\n".join(lines[a:b]).replace("def evaluate_c(d, flags):", "def evaluate_c_p1only(d, flags):", 1)
body += "\n    for k in out:\n        out[k][\"inputs\"][\"file\"] = inputs\n    return out\n"   # identical to the frozen epilogue
ns = ev.__dict__; exec(compile(body, EV + ":evaluate_c[E-C1 verbatim]", "exec"), ns)
d = sys.argv[1]; flags = []
try:
    self_sha, a2, frz_sha = ev.check_freeze(d)
    res = ns["evaluate_c_p1only"](d, flags)
except ev.Refusal as r:
    print("REFUSED", r); sys.exit(2)
doc = {"evaluator_sha256": self_sha, "amendment2_sha256": a2, "freeze_file_sha256": frz_sha, "shim_sha256": hashlib.sha256(open(__file__, "rb").read()).hexdigest(),
       "shim_note": "E-C1 computed by the frozen evaluate_c source executed verbatim up to the E-C2 section (C-P1 incomplete: power suspension, owner power ruling 1)",
       "frozen_lines": [a + 1, b], "decisions": res, "flags": sorted(flags)}
json.dump(doc, open(sys.argv[2], "w"), indent=1); print(json.dumps({k: res[k]["value"] for k in res}), "flags:", len(flags))
