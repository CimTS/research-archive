#!/usr/bin/env python3
"""Project Atlas X1 -- independent verifier for Track C run directories (SPEC 3, 8).

Usage:
  python3 -I verify_c.py <run-dir> <out.json> [--method exhaustive-exact|freivalds+rows]
                         [--threads N] [--force-steprows]
Exit 0 when a verdict was computed (PASS or FAIL), 2 on malformed input.

The run directory holds params.json and the SPEC 3 output files (final.i192;
step_<j>.i192 for C1 at n <= 1024, steprows_<j>.i192 for C1 at n > 1024; rows.txt).
The verifier regenerates X and every operator from the SPEC 1 generator (gen.py) and
computes the exact chain Y_j = Y_{j-1} M_j with exact limb arithmetic (xexact.py; the
float64-exactness proof is in that file's docstring). No residue arithmetic of the
builder's kind is used for the reference.

Checks (SPEC 3, Amendment 1 2.3), on every compared entry:
  FRE  final F^ = F exactly.
  MIE  (C1, steps 1..d-1) V_j = Y_j wherever Y_j is in [-P_c/2, P_c/2 - 1].
  DRE  (C1, steps 1..d-1) V_j is the interval representative of Y_j mod P_c, decided as
       (V_j in [-P_c/2, P_c/2 - 1]) AND (V_j = Y_j mod m_i for every basis modulus m_i).
       The m_i are pairwise coprime, so the second part is V_j = Y_j (mod P_c); with the
       first part this is equivalent to V_j = rep(Y_j) (the representative is unique).
  final_representative: F^ = rep(F mod P_c) (reported; for class W it is the expected
       decoded value of the negative control).
  flagged = (FRE fails).
Methods:
  exhaustive-exact (default for n <= 1024): every row, every step.
  freivalds+rows (default for n > 1024): FRE by Freivalds with the two SPEC 4 vectors
       r_v[l] = UNI(1, 13+v, l, 0, 0, 2^32-1) (F^ r == X (M_1 (... (M_d r)))) exactly), plus
       the R16 rows exhaustive-exact for FRE, MIE and DRE.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ["OPENBLAS_NUM_THREADS"] = "4"
os.environ["OMP_NUM_THREADS"] = "4"

import argparse
import hashlib
import json
import math
import re
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np

import gen
import xexact as xe

MAXREC = 10
HERE = os.path.dirname(os.path.abspath(__file__))


class Malformed(Exception):
    pass


def tool_hashes(names):
    out = {}
    for nm in names:
        with open(os.path.join(HERE, nm), "rb") as f:
            out[nm] = hashlib.sha256(f.read()).hexdigest()
    return out


def _int(p, key, lo=None, hi=None, required=True):
    if key not in p:
        if required:
            raise Malformed("params.json: missing %r" % key)
        return None
    v = p[key]
    if isinstance(v, bool) or not isinstance(v, int):
        raise Malformed("params.json: %r must be an integer" % key)
    if (lo is not None and v < lo) or (hi is not None and v > hi):
        raise Malformed("params.json: %r out of range: %r" % (key, v))
    return v


def load_params(rundir):
    path = os.path.join(rundir, "params.json")
    if not os.path.isfile(path):
        raise Malformed("missing params.json")
    try:
        with open(path) as f:
            p = json.load(f)
    except (ValueError, UnicodeDecodeError) as e:
        raise Malformed("params.json is not valid JSON: %s" % e)
    if not isinstance(p, dict):
        raise Malformed("params.json is not an object")
    if p.get("track") != "C":
        raise Malformed("params.json: track must be \"C\"")
    if p.get("class") not in ("TL", "W", "G"):
        raise Malformed("params.json: class must be TL, W or G")
    if p.get("arm") not in ("C1", "C2"):
        raise Malformed("params.json: arm must be C1 or C2")
    n = _int(p, "n", 2, (1 << 24) - 1)
    d = _int(p, "d", 1, 4096)
    c = _int(p, "c", 1, 20)
    seed = _int(p, "seed", 1, 1)
    k = None
    if p["class"] == "TL":
        k = _int(p, "k", 1, 2048)
        if n % 2:
            raise Malformed("TL needs even n")
        if d != 2 * k:
            raise Malformed("params.json: TL requires d = 2k (d=%d, k=%d)" % (d, k))
    return {"cls": p["class"], "n": n, "d": d, "c": c, "arm": p["arm"], "k": k, "seed": seed}


# ---------------------------------------------------------------- configuration
class Config:
    pass


def build_config(pr):
    cfg = Config()
    cfg.__dict__.update(pr)
    n, d, c = pr["n"], pr["d"], pr["c"]
    cfg.P = gen.P_of(c)
    cfg.half = cfg.P // 2
    cfg.moduli = gen.MODULI[:c]
    cfg.notes = []
    cfg.config_ok = True
    cfg.negative = False
    ops = []
    if pr["cls"] == "TL":
        import certify_tl
        cert = certify_tl.certify(n, c, full_product=False, crosscheck=False)
        cfg.certificate = {"status": cert["status"], "k": cert.get("k"), "d": cert.get("d"),
                           "window_min_excess_log2": cert.get("window", {}).get("min_excess_log2")}
        cfg.admission = "ADMITTED-S" if cert.get("certified") else "UNCERTIFIED"
        if not cert.get("certified"):
            cfg.config_ok = False
            cfg.notes.append("TL configuration is UNCERTIFIED by the SPEC 3.1 certificate")
        elif cert["k"] != pr["k"]:
            cfg.config_ok = False
            cfg.notes.append("params k=%d differs from the certified k=%d (d must be %d)" % (pr["k"], cert["k"], 2 * cert["k"]))
        cfg.X_rows = lambda rows: gen.tl_X_rows(rows, n)
        cache = {}
        for (j, inv) in gen.tl_sequence(pr["k"]):
            if j not in cache:
                cache[j] = gen.tl_block(j, n // 2)
            M = gen.tl_operator(j, n, inverse=inv, block=cache[j])
            ops.append((M.astype(np.float64), 127))
        cfg.Xmax = 128
    elif pr["cls"] == "W":
        y = [(-128) ** (j + 1) * n ** j for j in range(1, d + 1)]
        inside = [(-cfg.half <= v <= cfg.half - 1) for v in y]
        # |Y_j| increases with j, so all prefixes are inside iff the final is inside
        if inside[-1]:
            cfg.admission = "ADMITTED-F"
        else:
            cfg.admission = "CERTIFIED-NEGATIVE"
            cfg.negative = True
        cfg.X_rows = lambda rows: gen.w_X_rows(rows, n)
        Wf = gen.w_operator(n).astype(np.float64)
        ops = [(Wf, 128)] * d
        cfg.Xmax = 128
    else:  # G
        Xf = gen.dense_X_rows(np.arange(n), n)
        maxX = int(np.abs(Xf).max())
        nXinf = int(np.abs(Xf).sum(axis=1).max())
        p1 = pinf = 1
        for j in range(1, d + 1):
            M = gen.g_operator(j, n)
            p1 *= int(np.abs(M).sum(axis=0).max())
            pinf *= int(np.abs(M).sum(axis=1).max())
            ops.append((M.astype(np.float64), 127))
        B = min(maxX * p1, nXinf * pinf)
        cmin = next((cc for cc in range(8, 21) if B <= gen.P_of(cc) // 2 - 1), None)
        cfg.plan = {"log2_B": math.log2(B), "c_min": cmin}
        if B <= cfg.half - 1:
            cfg.admission = "ADMITTED-F"
        else:
            cfg.admission = "UNCERTIFIED"
            cfg.config_ok = False
            cfg.notes.append("G point not admitted by the SPEC 3.3 bound (B=2^%.3f > P_c/2-1); "
                             "it is not an exactness test under SPEC 3.3" % math.log2(B))
        cfg.X_rows = lambda rows: gen.dense_X_rows(rows, n)
        cfg.Xmax = 128
    cfg.ops = ops
    return cfg


# ---------------------------------------------------------------- files
def _open_i192(path, nrows, n):
    if not os.path.isfile(path):
        raise Malformed("missing output file %s" % os.path.basename(path))
    size = os.path.getsize(path)
    if size != nrows * n * 24:
        raise Malformed("%s has %d bytes, expected %d" % (os.path.basename(path), size, nrows * n * 24))
    return np.memmap(path, dtype="<u8", mode="r", shape=(nrows, n, 3))


def parse_rows_txt(path):
    with open(path) as f:
        txt = f.read()
    toks = [t for t in re.split(r"[\s,\[\]]+", txt) if t]
    try:
        return [int(t) for t in toks]
    except ValueError:
        raise Malformed("rows.txt is not a list of integers")


# ---------------------------------------------------------------- comparisons
class Acc:
    def __init__(self):
        self.counts = {}
        self.recs = {}
        self.steps = {}

    def add(self, key, v):
        self.counts[key] = self.counts.get(key, 0) + int(v)

    def rec(self, key, items):
        lst = self.recs.setdefault(key, [])
        lst.extend(items)
        lst.sort(key=lambda r: (r.get("step", 0), r["i"], r["j"]))
        del lst[MAXREC:]

    def merge(self, o):
        for k, v in o.counts.items():
            self.add(k, v)
        for k, v in o.recs.items():
            self.rec(k, v)
        for j, s in o.steps.items():
            t = self.steps.setdefault(j, {"entries": 0, "outside_interval": 0, "max_bits": 0,
                                          "mie_applicable": 0, "mie_mismatch": 0, "dre_mismatch": 0})
            for key in ("entries", "outside_interval", "mie_applicable", "mie_mismatch", "dre_mismatch"):
                t[key] += s.get(key, 0)
            t["max_bits"] = max(t["max_bits"], s.get("max_bits", 0))


def _rep(v, P):
    return (v + P // 2) % P - P // 2


def _congruent(V, Y, moduli):
    ok = np.ones(V.shape[1:], dtype=bool)
    for m in moduli:
        ok &= xe.mod_small(V, m) == xe.mod_small(Y, m)
    return ok


def _records(bad, rows, V, Y, P, step=None, kind="fre", limit=MAXREC):
    idx = np.argwhere(bad)[:limit]
    out = []
    for (r, col) in idx:
        got = xe.to_int(V, (int(r), int(col)))
        exact = xe.to_int(Y, (int(r), int(col)))
        rec = {"i": int(rows[r]), "j": int(col), "got": str(got)}
        if step is not None:
            rec["step"] = step
        if kind == "dre":
            rec["expected_representative"] = str(_rep(exact, P))
            rec["exact"] = str(exact)
        elif kind == "rep":
            rec["expected_representative"] = str(_rep(exact, P))
        else:
            rec["expected"] = str(exact)
        out.append(rec)
    return out


def process_rows(cfg, rows, final_mm, final_pos, step_mms, step_pos):
    """Exact chain on the given rows of X; compare with the files. rows may repeat."""
    acc = Acc()
    rows = np.asarray(rows, dtype=np.int64)
    Y = xe.from_int64(cfg.X_rows(rows))
    lo, hi = -cfg.half, cfg.half - 1
    for j in range(1, cfg.d + 1):
        M, Mmax = cfg.ops[j - 1]
        Y = xe.matmul_small(Y, M, Mmax)
        inY = xe.in_interval(Y, lo, hi)
        st = {"entries": int(inY.size), "outside_interval": int((~inY).sum()), "max_bits": xe.bitlen_max(Y)}
        if j < cfg.d and step_mms is not None:
            V = xe.from_words(np.asarray(step_mms[j][step_pos]))
            eq = xe.equal(V, Y)
            mie_bad = inY & ~eq
            dre_bad = ~(xe.in_interval(V, lo, hi) & _congruent(V, Y, cfg.moduli))
            st.update({"mie_applicable": int(inY.sum()), "mie_mismatch": int(mie_bad.sum()),
                       "dre_mismatch": int(dre_bad.sum())})
            acc.add("mie_applicable", inY.sum())
            acc.add("mie", mie_bad.sum())
            acc.add("dre", dre_bad.sum())
            acc.add("step_entries", inY.size)
            if mie_bad.any():
                acc.rec("mie", _records(mie_bad, rows, V, Y, cfg.P, step=j))
            if dre_bad.any():
                acc.rec("dre", _records(dre_bad, rows, V, Y, cfg.P, step=j, kind="dre"))
        acc.steps[j] = st
    F = xe.from_words(np.asarray(final_mm[final_pos]))
    fre_bad = ~xe.equal(F, Y)
    rep_bad = ~(xe.in_interval(F, lo, hi) & _congruent(F, Y, cfg.moduli))
    acc.add("final_entries", fre_bad.size)
    acc.add("fre", fre_bad.sum())
    acc.add("final_representative", rep_bad.sum())
    if fre_bad.any():
        acc.rec("fre", _records(fre_bad, rows, F, Y, cfg.P))
    if rep_bad.any():
        acc.rec("final_representative", _records(rep_bad, rows, F, Y, cfg.P, kind="rep"))
    return acc


def freivalds(cfg, final_mm, block=128):
    n = cfg.n
    Xfull = cfg.X_rows(np.arange(n))
    res = []
    for v in (0, 1):
        r = gen.freivalds_vector(v, n)
        rc = xe.from_int64(r[:, None])                     # value shape (n, 1)
        z = rc
        for j in range(cfg.d, 0, -1):
            M, Mmax = cfg.ops[j - 1]
            z = xe.matmul_left_small(M, z, Mmax)
        z = xe.matmul_left_small(Xfull.astype(np.float64), z, cfg.Xmax)
        bad_rows = []
        for r0 in range(0, n, block):
            r1 = min(n, r0 + block)
            Fb = xe.from_words(np.asarray(final_mm[r0:r1]))
            lhs = xe.matmul_big(Fb, rc)
            eq = xe.equal(lhs, z[:, r0:r1, :])[:, 0]
            bad_rows.extend((np.nonzero(~eq)[0] + r0).tolist())
        res.append({"vector": v, "stream": 13 + v, "pass": not bad_rows,
                    "mismatching_rows": len(bad_rows), "first_rows": bad_rows[:MAXREC]})
    return res


# ---------------------------------------------------------------- main
def verify(rundir, method=None, threads=4, force_steprows=False):
    t0 = time.time()
    pr = load_params(rundir)
    n, d = pr["n"], pr["d"]
    if method is None:
        method = "exhaustive-exact" if n <= 1024 else "freivalds+rows"
    if method not in ("exhaustive-exact", "freivalds+rows"):
        raise Malformed("unknown method")
    steprows_layout = (n > 1024) or force_steprows
    final_mm = _open_i192(os.path.join(rundir, "final.i192"), n, n)
    R16 = gen.R16(n)
    rows_txt = os.path.join(rundir, "rows.txt")
    rows_note = None
    rows_ok = True
    if os.path.isfile(rows_txt):
        got = parse_rows_txt(rows_txt)
        rows_ok = got == R16
        rows_note = "rows.txt matches R16" if rows_ok else "rows.txt does not match R16 (got %s)" % got[:16]
    step_mms = None
    if pr["arm"] == "C1" and d > 1:
        step_mms = {}
        for j in range(1, d):
            if steprows_layout:
                step_mms[j] = _open_i192(os.path.join(rundir, "steprows_%d.i192" % j), 16, n)
            else:
                step_mms[j] = _open_i192(os.path.join(rundir, "step_%d.i192" % j), n, n)
        if steprows_layout and not os.path.isfile(rows_txt):
            raise Malformed("rows.txt is required with steprows files")
    cfg = build_config(pr)
    if not rows_ok:
        cfg.config_ok = False
    if rows_note:
        cfg.notes.append(rows_note)

    acc = Acc()
    frv = None
    threads = max(1, min(4, threads))
    if method == "exhaustive-exact" and not steprows_layout:
        rb = 128 if n <= 2048 else 64
        blocks = [np.arange(r0, min(n, r0 + rb)) for r0 in range(0, n, rb)]
        with ThreadPoolExecutor(max_workers=threads) as ex:
            for a in ex.map(lambda rows: process_rows(cfg, rows, final_mm, rows, step_mms, rows), blocks):
                acc.merge(a)
        mie_scope = dre_scope = "exhaustive-exact"
        fre_method = "exhaustive-exact"
    elif method == "exhaustive-exact":
        # final exhaustively; steps on R16 (only those rows are materialised in the files)
        rb = 128 if n <= 2048 else 64
        blocks = [np.arange(r0, min(n, r0 + rb)) for r0 in range(0, n, rb)]
        with ThreadPoolExecutor(max_workers=threads) as ex:
            for a in ex.map(lambda rows: process_rows(cfg, rows, final_mm, rows, None, None), blocks):
                acc.merge(a)
        if step_mms is not None:
            a = process_rows(cfg, R16, final_mm, R16, step_mms, np.arange(16))
            for key in ("fre", "final_representative", "final_entries"):
                a.counts.pop(key, None)
                a.recs.pop(key, None)
            a.steps = {}
            acc.merge(a)
        mie_scope = dre_scope = "rows(R16)"
        fre_method = "exhaustive-exact"
    else:
        frv = freivalds(cfg, final_mm)
        pos = np.arange(16) if steprows_layout else np.asarray(R16)
        a = process_rows(cfg, R16, final_mm, R16, step_mms, pos)
        acc.merge(a)
        mie_scope = dre_scope = "rows(R16)"
        fre_method = "freivalds+rows"

    cnt = acc.counts
    fre_ok = cnt.get("fre", 0) == 0 and (frv is None or all(x["pass"] for x in frv))
    c1 = step_mms is not None
    mie = ("PASS" if cnt.get("mie", 0) == 0 else "FAIL") if c1 else "N/A"
    dre = ("PASS" if cnt.get("dre", 0) == 0 else "FAIL") if c1 else "N/A"
    fre = "PASS" if fre_ok else "FAIL"
    flagged = not fre_ok
    if cfg.negative:
        verdict_ok = cfg.config_ok and flagged and mie != "FAIL" and dre != "FAIL"
        control = {"type": "negative (CERTIFIED-NEGATIVE)", "required": "flagged",
                   "outcome": "FLAGGED" if flagged else "NOT FLAGGED"}
    else:
        verdict_ok = cfg.config_ok and fre_ok and mie != "FAIL" and dre != "FAIL"
        control = {"type": "positive control (ADMITTED-S)" if pr["cls"] == "TL" else "exactness test",
                   "required": "FRE PASS" + (", MIE PASS, DRE PASS" if c1 else "")}
    steps = [{"step": j, **acc.steps[j]} for j in sorted(acc.steps)]
    out = {
        "schema": "atlas.x1.verify_c.v1",
        "run_dir": os.path.basename(os.path.abspath(rundir)),
        "params": {"class": pr["cls"], "n": n, "d": d, "c": pr["c"], "arm": pr["arm"], "k": pr["k"], "seed": 1},
        "admission": cfg.admission,
        "config": "PASS" if cfg.config_ok else "FAIL",
        "config_notes": cfg.notes,
        "method": fre_method,
        "fre": fre,
        "mie": mie, "mie_scope": mie_scope if c1 else None,
        "dre": dre, "dre_scope": dre_scope if c1 else None,
        "final_representative": "PASS" if cnt.get("final_representative", 0) == 0 else "FAIL",
        "flagged": flagged,
        "control": control,
        "verdict": "PASS" if verdict_ok else "FAIL",
        "mismatches": {"fre": cnt.get("fre", 0), "mie": cnt.get("mie", 0), "dre": cnt.get("dre", 0),
                       "final_representative": cnt.get("final_representative", 0)},
        "entries_compared": {"final_exact_rows": cnt.get("final_entries", 0),
                             "steps_total": cnt.get("step_entries", 0),
                             "mie_applicable": cnt.get("mie_applicable", 0)},
        "first_mismatches": acc.recs,
        "freivalds": frv,
        "steps": steps,
        "P_c": str(cfg.P),
        "verifier_sha256": tool_hashes(["verify_c.py", "xexact.py", "gen.py", "certify_tl.py"]),
        "cpu_wall_s": round(time.time() - t0, 2),
    }
    if pr["cls"] == "TL":
        out["certificate"] = cfg.certificate
    if pr["cls"] == "G":
        out["plan"] = cfg.plan
    if pr["cls"] == "W":
        out["w_exact_final"] = str((-128) ** (d + 1) * n ** d)
        out["w_expected_decoded_representative"] = str(_rep((-128) ** (d + 1) * n ** d, cfg.P))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("rundir")
    ap.add_argument("out")
    ap.add_argument("--method", choices=["exhaustive-exact", "freivalds+rows"])
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--force-steprows", action="store_true", help=argparse.SUPPRESS)
    a = ap.parse_args()
    try:
        res = verify(a.rundir, a.method, a.threads, a.force_steprows)
    except Malformed as e:
        with open(a.out, "w") as f:
            json.dump({"schema": "atlas.x1.verify_c.v1", "error": "malformed input: %s" % e}, f, indent=1)
        print("MALFORMED:", e, file=sys.stderr)
        sys.exit(2)
    with open(a.out, "w") as f:
        json.dump(res, f, indent=1)
    print("verdict=%s fre=%s mie=%s dre=%s flagged=%s config=%s method=%s mismatches=%s (%.1f s)" % (
        res["verdict"], res["fre"], res["mie"], res["dre"], res["flagged"], res["config"], res["method"],
        res["mismatches"], res["cpu_wall_s"]))
    sys.exit(0)


if __name__ == "__main__":
    main()
