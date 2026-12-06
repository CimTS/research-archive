#!/usr/bin/env python3
"""Project Atlas X1 -- independent verifier: SPEC 3.3 planner for class G.

Usage:  python3 -I plan_g.py [--n 1024 --n 4096] [--d 2 --d 8] [--outdir out]
Writes out/g_plan.json.

B = min( max|X| * prod_{k<=d} ||M_k||_1 , ||X||_inf * prod_{k<=d} ||M_k||_inf ),
||.||_1 = max column absolute sum, ||.||_inf = max row absolute sum, all exact Python
integers computed from the actual generated operators (gen.py). c_min = smallest c in
8..20 with B <= P_c/2 - 1 (ADMITTED-F for C1 and C2). The prefix bounds B_j (j < d) are
reported too; each is <= B_d because every norm is >= 1, which is asserted.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ["OPENBLAS_NUM_THREADS"] = "4"
os.environ["OMP_NUM_THREADS"] = "4"

import argparse
import json
import math
import time

import numpy as np

import gen


def operator_facts(j, n):
    M = gen.g_operator(j, n)
    sig = gen.g_sigma(j, n)
    D = gen.g_D(j, n)
    absM = np.abs(M)
    col = absM.sum(axis=0)        # int64: <= 127*n, exact
    row = absM.sum(axis=1)
    facts = {
        "j": j,
        "norm1_max_col_abs_sum": int(col.max()),
        "norminf_max_row_abs_sum": int(row.max()),
        "min": int(M.min()), "max": int(M.max()),
        "nonzero_fraction": float((M != 0).mean()),
        "sigma_is_permutation": bool(np.array_equal(np.sort(sig), np.arange(n))),
        "D_abs_range": [int(np.abs(D).min()), int(np.abs(D).max())],
        "sha256_int8_rowmajor": gen.sha256_le(M, "i1"),
    }
    return facts


def c_min_for(B):
    for c in range(8, 21):
        if B <= gen.P_of(c) // 2 - 1:
            return c
    return None


def plan(ns, ds):
    out = {"schema": "atlas.x1.verifier.g_plan.v1", "spec_section": "SPEC 3.3", "seed": 1,
           "log2_P_over_2": {str(c): math.log2(gen.P_of(c) // 2) for c in range(8, 21)},
           "points": [], "operators": {}}
    for n in ns:
        t0 = time.time()
        X = gen.dense_X_rows(np.arange(n), n)
        maxX = int(np.abs(X).max())
        normX_inf = int(np.abs(X).sum(axis=1).max())
        facts = [operator_facts(j, n) for j in range(1, max(ds) + 1)]
        ok_range = all(f["min"] >= -127 and f["max"] <= 127 and f["sigma_is_permutation"] for f in facts)
        out["operators"][str(n)] = {"X_max_abs": maxX, "X_norminf": normX_inf,
                                    "X_sha256_int8_rowmajor": gen.sha256_le(X, "i1"),
                                    "entries_in_[-127,127]_and_sigma_permutation": ok_range,
                                    "per_operator": facts,
                                    "cpu_wall_s": round(time.time() - t0, 2)}
        for d in ds:
            p1, pinf = 1, 1
            prefix = []
            for f in facts[:d]:
                assert f["norm1_max_col_abs_sum"] >= 1 and f["norminf_max_row_abs_sum"] >= 1
                p1 *= f["norm1_max_col_abs_sum"]
                pinf *= f["norminf_max_row_abs_sum"]
                Bj = min(maxX * p1, normX_inf * pinf)
                prefix.append(Bj)
            B = prefix[-1]
            assert all(b <= B for b in prefix)
            cm = c_min_for(B)
            out["points"].append({
                "n": n, "d": d,
                "bound_col": str(maxX * p1), "bound_row": str(normX_inf * pinf),
                "B": str(B), "log2_B": math.log2(B),
                "c_min": cm,
                "label_at_c_min": "ADMITTED-F" if cm else "UNCERTIFIED (fast path)",
                "c_points": sorted({cm, 20}) if cm else [20],
                "log2_P_over_2_at_c_min": math.log2(gen.P_of(cm) // 2) if cm else None,
                "margin_bits_at_c_min": (math.log2(gen.P_of(cm) // 2) - math.log2(B)) if cm else None,
                "fits_at_c_min_minus_1": (B <= gen.P_of(cm - 1) // 2 - 1) if cm and cm > 8 else None,
                "prefix_log2_B": [math.log2(b) for b in prefix],
            })
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, action="append")
    ap.add_argument("--d", type=int, action="append")
    ap.add_argument("--outdir", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"))
    a = ap.parse_args()
    ns = a.n or [1024, 4096]
    ds = a.d or [2, 8]
    t0 = time.time()
    res = plan(ns, ds)
    res["cpu_wall_s"] = round(time.time() - t0, 2)
    os.makedirs(a.outdir, exist_ok=True)
    path = os.path.join(a.outdir, "g_plan.json")
    with open(path, "w") as f:
        json.dump(res, f, indent=1)
    for p in res["points"]:
        print("n=%d d=%d log2 B=%.3f c_min=%s c points=%s" % (p["n"], p["d"], p["log2_B"], p["c_min"], p["c_points"]))
    print("wrote", path, "(%.1f s)" % res["cpu_wall_s"])


if __name__ == "__main__":
    main()
