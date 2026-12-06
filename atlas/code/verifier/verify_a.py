#!/usr/bin/env python3
"""Project Atlas X1 -- independent verifier for Track A run directories (SPEC 4, 8).

Usage:
  python3 -I verify_a.py <run-dir> <out.json> [--method exhaustive-exact|freivalds+rows] [--threads N]
Exit 0 when a verdict was computed (PASS or FAIL), 2 on malformed input.

params.json: {"track":"A","w":16|32,"n":...,"candidate":"A0"|"A1"|"A2","c":<A2 only>,"seed":1}
Output: C.i64 (w = 16, n^2 int64) or C.i128 (w = 32, n^2 x (lo uint64, hi int64)), row-major.

Reference: A[i][l] = UNI(1, 11, i, l, -2^(w-1), 2^(w-1)-1), B[l][j] = UNI(1, 12, l, j, ...),
C = A B computed exactly by 16-bit limb products in float64 (every partial sum
< (2^16-1)^2 * n <= 2^45 < 2^53; proof in xexact.py) with exact int64 carry propagation.
Methods: exhaustive-exact (default n <= 1024): every entry.
         freivalds+rows (default n > 1024): C^ r == A (B r) exactly for the two vectors
         r_v[l] = UNI(1, 13+v, l, 0, 0, 2^32-1), v = 0, 1, plus the R16 rows exhaustive-exact.
Config check (A2): c must equal the minimum c with n * 2^(2w-2) <= P_c/2 - 1 (SPEC 4).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ["OPENBLAS_NUM_THREADS"] = "4"
os.environ["OMP_NUM_THREADS"] = "4"

import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np

import gen
import xexact as xe
from verify_c import Malformed, _int, tool_hashes, MAXREC


def load_params(rundir):
    path = os.path.join(rundir, "params.json")
    if not os.path.isfile(path):
        raise Malformed("missing params.json")
    try:
        with open(path) as f:
            p = json.load(f)
    except (ValueError, UnicodeDecodeError) as e:
        raise Malformed("params.json is not valid JSON: %s" % e)
    if not isinstance(p, dict) or p.get("track") != "A":
        raise Malformed("params.json: track must be \"A\"")
    w = _int(p, "w")
    if w not in (16, 32):
        raise Malformed("params.json: w must be 16 or 32")
    n = _int(p, "n", 1, (1 << 24) - 1)
    if p.get("candidate") not in ("A0", "A1", "A2"):
        raise Malformed("params.json: candidate must be A0, A1 or A2")
    _int(p, "seed", 1, 1)
    c = _int(p, "c", 1, 20, required=(p["candidate"] == "A2"))
    return {"w": w, "n": n, "candidate": p["candidate"], "c": c}


def c_min_A(w, n):
    need = n * (1 << (2 * w - 2))
    return next((c for c in range(1, 21) if need <= gen.P_of(c) // 2 - 1), None)


def open_C(rundir, w, n):
    name = "C.i64" if w == 16 else "C.i128"
    path = os.path.join(rundir, name)
    if not os.path.isfile(path):
        raise Malformed("missing output file %s" % name)
    W = 1 if w == 16 else 2
    if os.path.getsize(path) != n * n * 8 * W:
        raise Malformed("%s has %d bytes, expected %d" % (name, os.path.getsize(path), n * n * 8 * W))
    return np.memmap(path, dtype="<u8", mode="r", shape=(n, n, W)), name


def C_cls(mm, rows):
    return xe.from_words(np.asarray(mm[rows]))


def exact_rows(w, n, rows, Bcls=None, kblock=1024):
    """Exact C[rows, :] = A[rows, :] B as CLS. If Bcls (full B as CLS) is given it is
    used; otherwise B is regenerated in row blocks (K blocking)."""
    A = xe.from_int64(gen.trackA_A_rows(w, rows, n))
    if Bcls is not None:
        return xe.matmul_big(A, Bcls)
    acc = None
    for k0 in range(0, n, kblock):
        k1 = min(n, k0 + kblock)
        Bb = xe.from_int64(gen.trackA_B_rows(w, np.arange(k0, k1), n))
        Ab = A[:, :, k0:k1]
        acc = xe.matmul_big(np.ascontiguousarray(Ab), Bb, acc=acc)
    return xe.normalize(acc)


def records(bad, rows, Ch, Ce):
    out = []
    for (r, col) in np.argwhere(bad)[:MAXREC]:
        out.append({"i": int(rows[r]), "j": int(col),
                    "got": str(xe.to_int(Ch, (int(r), int(col)))),
                    "expected": str(xe.to_int(Ce, (int(r), int(col))))})
    return out


def freivalds(w, n, mm, block=256):
    res = []
    for v in (0, 1):
        r = gen.freivalds_vector(v, n)
        rc = xe.from_int64(r[:, None])
        # B r, by row blocks of B
        parts = []
        for k0 in range(0, n, block):
            Bb = xe.from_int64(gen.trackA_B_rows(w, np.arange(k0, min(n, k0 + block)), n))
            parts.append(xe.matmul_big(Bb, rc))
        T = max(xe.nlimbs(p) for p in parts)
        Br = np.concatenate([xe.extend(p, T) for p in parts], axis=1)
        bad_rows = []
        for r0 in range(0, n, block):
            r1 = min(n, r0 + block)
            Ab = xe.from_int64(gen.trackA_A_rows(w, np.arange(r0, r1), n))
            rhs = xe.matmul_big(Ab, Br)
            lhs = xe.matmul_big(C_cls(mm, np.arange(r0, r1)), rc)
            eq = xe.equal(lhs, rhs)[:, 0]
            bad_rows.extend((np.nonzero(~eq)[0] + r0).tolist())
        res.append({"vector": v, "stream": 13 + v, "pass": not bad_rows,
                    "mismatching_rows": len(bad_rows), "first_rows": bad_rows[:MAXREC]})
    return res


def verify(rundir, method=None, threads=4):
    t0 = time.time()
    pr = load_params(rundir)
    w, n = pr["w"], pr["n"]
    mm, fname = open_C(rundir, w, n)
    if method is None:
        method = "exhaustive-exact" if n <= 1024 else "freivalds+rows"
    notes = []
    config_ok = True
    cmin = c_min_A(w, n)
    if pr["candidate"] == "A2":
        if pr["c"] != cmin:
            config_ok = False
            notes.append("A2 c=%d differs from the SPEC 4 minimum c=%s" % (pr["c"], cmin))
    elif pr["c"] is not None:
        notes.append("c given for a non-A2 candidate (ignored)")
    bad_total = 0
    recs = []
    compared = 0
    frv = None
    threads = max(1, min(4, threads))
    if method == "exhaustive-exact":
        Bcls = xe.from_int64(gen.trackA_B_rows(w, np.arange(n), n))
        rb = 128

        def job(r0):
            rows = np.arange(r0, min(n, r0 + rb))
            Ce = exact_rows(w, n, rows, Bcls=Bcls)
            Ch = C_cls(mm, rows)
            bad = ~xe.equal(Ch, Ce)
            return int(bad.sum()), (records(bad, rows, Ch, Ce) if bad.any() else []), bad.size
        with ThreadPoolExecutor(max_workers=threads) as ex:
            for nb, rc, sz in ex.map(job, range(0, n, rb)):
                bad_total += nb
                recs.extend(rc)
                compared += sz
    else:
        frv = freivalds(w, n, mm)
        R16 = np.asarray(gen.R16(n))
        Ce = exact_rows(w, n, R16)
        Ch = C_cls(mm, R16)
        bad = ~xe.equal(Ch, Ce)
        bad_total = int(bad.sum())
        recs = records(bad, R16, Ch, Ce)
        compared = bad.size
    recs.sort(key=lambda r: (r["i"], r["j"]))
    exact_ok = bad_total == 0 and (frv is None or all(x["pass"] for x in frv))
    return {
        "schema": "atlas.x1.verify_a.v1",
        "run_dir": os.path.basename(os.path.abspath(rundir)),
        "params": pr,
        "file": fname,
        "method": method,
        "exact": "PASS" if exact_ok else "FAIL",
        "config": "PASS" if config_ok else "FAIL",
        "config_notes": notes,
        "verdict": "PASS" if (exact_ok and config_ok) else "FAIL",
        "c_min_spec4": cmin,
        "mismatches": bad_total,
        "entries_compared_exactly": int(compared),
        "first_mismatches": recs[:MAXREC],
        "freivalds": frv,
        "verifier_sha256": tool_hashes(["verify_a.py", "verify_c.py", "xexact.py", "gen.py"]),
        "cpu_wall_s": round(time.time() - t0, 2),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("rundir")
    ap.add_argument("out")
    ap.add_argument("--method", choices=["exhaustive-exact", "freivalds+rows"])
    ap.add_argument("--threads", type=int, default=4)
    a = ap.parse_args()
    try:
        res = verify(a.rundir, a.method, a.threads)
    except Malformed as e:
        with open(a.out, "w") as f:
            json.dump({"schema": "atlas.x1.verify_a.v1", "error": "malformed input: %s" % e}, f, indent=1)
        print("MALFORMED:", e, file=sys.stderr)
        sys.exit(2)
    with open(a.out, "w") as f:
        json.dump(res, f, indent=1)
    print("verdict=%s exact=%s config=%s method=%s mismatches=%d (%.1f s)" % (
        res["verdict"], res["exact"], res["config"], res["method"], res["mismatches"], res["cpu_wall_s"]))
    sys.exit(0)


if __name__ == "__main__":
    main()
