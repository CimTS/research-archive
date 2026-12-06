#!/usr/bin/env python3
"""Project Atlas X1 -- independent verifier: SPEC 3.2 class W (certified negative control).

Usage:  python3 -I expected_w.py [--n 1024] [--c 8] [--d 4] [--outdir out]
Writes out/w_expected_n<n>_c<c>_d<d>.json with
  * the exact value Y_d = (-128)^(d+1) * n^d (closed form), confirmed by an exact chain
    computation of one row through the generated all-(-128) operators;
  * d_max = largest d with Y_d in [-P_c/2, P_c/2 - 1];
  * the interval representative of Y_d mod P_c (what a correct residue pipeline decodes),
    its int192 limbs, and its centred residues per channel;
  * the certification that Y_d lies outside the interval (CERTIFIED-NEGATIVE).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ["OPENBLAS_NUM_THREADS"] = "4"
os.environ["OMP_NUM_THREADS"] = "4"

import argparse
import json
import math

import numpy as np

import gen
import xexact as xe


def rep_mod(v, P):
    """The unique value in [-P/2, P/2 - 1] congruent to v mod P (P even)."""
    return (v + P // 2) % P - P // 2


def centred(v, m):
    r = v % m
    lo = -128 if m == 256 else -((m - 1) // 2)
    if r > (127 if m == 256 else (m - 1) // 2):
        r -= m
    assert lo <= r
    return r


def i192_limbs(v):
    assert -(1 << 191) <= v < (1 << 191)
    u = v & ((1 << 192) - 1)
    l0 = u & ((1 << 64) - 1)
    l1 = (u >> 64) & ((1 << 64) - 1)
    l2 = u >> 128
    if l2 >= (1 << 63):
        l2 -= 1 << 64
    return l0, l1, l2


def closed_form(n, d):
    return (-128) ** (d + 1) * n ** d


def d_max(n, c):
    P = gen.P_of(c)
    d = 0
    while True:
        y = closed_form(n, d + 1)
        if not (-(P // 2) <= y <= P // 2 - 1):
            return d
        d += 1


def expected(n=1024, c=8, d=4):
    P = gen.P_of(c)
    half = P // 2
    steps = []
    # exact chain on one row through the generated operators (all rows of W are identical)
    Y = xe.from_int64(gen.w_X_rows([0], n))
    W = gen.w_operator(n)
    chain_ok = True
    for j in range(1, d + 1):
        Y = xe.matmul_small(Y, W, 128)
        cf = closed_form(n, j)
        vals = {xe.to_int(Y, (0, col)) for col in range(n)}
        chain_ok = chain_ok and vals == {cf}
        steps.append({"step": j, "exact": str(cf), "log2_abs": math.log2(abs(cf)),
                      "in_interval": bool(-half <= cf <= half - 1),
                      "representative": str(rep_mod(cf, P))})
    Yd = closed_form(n, d)
    r = rep_mod(Yd, P)
    l0, l1, l2 = i192_limbs(r)
    dm = d_max(n, c)
    outside = not (-half <= Yd <= half - 1)
    cert = {
        "exact_outside_interval": outside,
        "representative_in_interval": -half <= r <= half - 1,
        "representative_congruent": (Yd - r) % P == 0,
        "representative_differs_from_exact": r != Yd,
        "closed_form_confirmed_by_exact_row_chain": chain_ok,
        "d_equals_d_max_plus_1": d == dm + 1,
    }
    status = "CERTIFIED-NEGATIVE" if all(cert.values()) else ("ADMITTED-F" if not outside else "CHECK FAILED")
    return {
        "schema": "atlas.x1.verifier.w_expected.v1", "spec_section": "SPEC 3.2",
        "n": n, "c": c, "d": d, "P_c": str(P), "log2_P_over_2": math.log2(half),
        "d_max": dm,
        "exact_final_Y_d": str(Yd), "exact_final_expr": "(-128)^%d * %d^%d" % (d + 1, n, d),
        "log2_abs_exact": math.log2(abs(Yd)),
        "decoded_representative": str(r),
        "decoded_representative_hex": ("-" if r < 0 else "") + hex(abs(r)),
        "representative_log2_abs": math.log2(abs(r)) if r else None,
        "representative_int192_limbs": {"l0_u64": str(l0), "l1_u64": str(l1), "l2_i64": str(l2),
                                        "l0_hex": hex(l0), "l1_hex": hex(l1)},
        "exact_minus_representative_over_P": str((Yd - r) // P),
        "centred_residues_of_exact": {str(m): centred(Yd, m) for m in gen.MODULI[:c]},
        "steps": steps,
        "certificate": cert,
        "status": status,
        "note": "Every entry of Y_d has the same value. Steps 1..d_max are in the interval (C1 materialises "
                "them exactly: MIE applies); the final step is outside, so FRE must fail (flagged).",
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=1024)
    ap.add_argument("--c", type=int, default=8)
    ap.add_argument("--d", type=int, default=4)
    ap.add_argument("--outdir", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"))
    a = ap.parse_args()
    rec = expected(a.n, a.c, a.d)
    os.makedirs(a.outdir, exist_ok=True)
    path = os.path.join(a.outdir, "w_expected_n%d_c%d_d%d.json" % (a.n, a.c, a.d))
    with open(path, "w") as f:
        json.dump(rec, f, indent=1)
    print("exact Y_%d = %s (2^%.3f), d_max = %d" % (a.d, rec["exact_final_Y_d"], rec["log2_abs_exact"], rec["d_max"]))
    print("decoded representative = %s" % rec["decoded_representative"])
    print("status:", rec["status"], "->", path)
    sys.exit(0 if rec["status"] == "CERTIFIED-NEGATIVE" else 1)


if __name__ == "__main__":
    main()
