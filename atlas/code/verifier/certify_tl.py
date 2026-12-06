#!/usr/bin/env python3
"""Project Atlas X1 -- independent verifier: SPEC 3.1 pre-run certificate for class TL.

Usage:  python3 -I certify_tl.py [--n 1024] [--c 8 --c 20] [--outdir out]
Writes out/tl_certificate_n<n>_c<c>.json for each c. Exit status 0 if every requested
configuration is CERTIFIED, 1 if any is UNCERTIFIED.

Procedure (SPEC 3.1, "Choosing k"):
 1. carry the rows R4 of X exactly through M_1, M_2, ... (dense exact limb products, xexact.py);
 2. j0' = first j with max over R4 of |Y_j| >= 2^16 * P_c/2;  3. k = j0' + 1;
 4. require the R4 row maxima at steps k-1 and k to be >= 2^16 * P_c/2;
 5. (a) INT8 range of X, E_j, F_j and of the inverse blocks -E_j, -F_j (j <= k);
    (b) structure: each inverse operator equals I with the off-diagonal block negated
        (O(n^2) comparison), and exact products M_j * M_j^-1 = I on rows R4 and also in
        full (n^3, float64-exact because |entries| <= 127 and 127*127*n < 2^53).
Additionally (beyond the SPEC minimum) the R4 rows are carried through the whole chain
of d = 2k steps, the symmetry Y_{k+i} = Y_{k-i} and Y_d = X on R4 are checked, and the
forward half is recomputed with Python integers by the block formulas
    [Y1 Y2] T(E) = [Y1, Y1 E + Y2],   [Y1 Y2] L(F) = [Y1 + Y2 F, Y2]
as an independent cross-check of the dense limb arithmetic.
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
import xexact as xe

S_EXCESS = 16
H_HOLD = 1
J_MAX = 400


def _log2(v):
    return math.log2(v) if v > 0 else float("-inf")


def compute_k(n, c, keep=False):
    """Steps 1-3: returns (k, j0, forward list of exact maxima, forward CLS list if keep)."""
    if n % 2 or n < 4:
        raise ValueError("TL needs even n >= 4")
    P = gen.P_of(c)
    thr = (1 << S_EXCESS) * (P // 2)
    rows = gen.R4(n)
    Y = xe.from_int64(gen.tl_X_rows(rows, n))
    maxima, Ys = [], []
    j0 = None
    for j in range(1, J_MAX + 1):
        M = gen.tl_operator(j, n)
        Y = xe.matmul_small(Y, M, 127)
        mx = xe.max_abs(Y)
        maxima.append(mx)
        if keep:
            Ys.append(Y)
        if j0 is None and mx >= thr:
            j0 = j
        if j0 is not None and j >= j0 + H_HOLD:
            break
    if j0 is None:
        return None, None, maxima, Ys
    return j0 + H_HOLD, j0, maxima, Ys


def k_only(n, c):
    k, _, _, _ = compute_k(n, c)
    return k


def _pyint_forward(n, rows, k):
    """Python-int block-formula recomputation of R4 rows through M_1..M_k."""
    m = n // 2
    X = gen.tl_X_rows(rows, n)
    Y = np.array([[int(v) for v in r] for r in X.tolist()], dtype=object)
    out = []
    for j in range(1, k + 1):
        B = np.array(gen.tl_block(j, m).tolist(), dtype=object)
        Y1, Y2 = Y[:, :m], Y[:, m:]
        if j % 2 == 1:
            Y = np.concatenate([Y1, Y1.dot(B) + Y2], axis=1)
        else:
            Y = np.concatenate([Y1 + Y2.dot(B), Y2], axis=1)
        out.append(Y)
    return out


def certify(n, c, full_product=True, crosscheck=True):
    t0 = time.time()
    P = gen.P_of(c)
    half = P // 2
    thr = (1 << S_EXCESS) * half
    rows = gen.R4(n)
    m = n // 2
    rec = {
        "schema": "atlas.x1.verifier.tl_certificate.v1",
        "spec_section": "SPEC 3.1",
        "n": n, "m": m, "c": c, "S": S_EXCESS, "h": H_HOLD, "seed": 1,
        "moduli": gen.MODULI[:c],
        "P_c": str(P),
        "log2_P_over_2": _log2(half),
        "threshold_log2": _log2(thr),
        "R4": rows,
    }
    failures = []
    k, j0, fmax, Yfwd = compute_k(n, c, keep=True)
    if k is None:
        rec.update({"status": "UNCERTIFIED", "failures": ["threshold not reached within %d steps" % J_MAX]})
        return rec
    d = 2 * k
    rec.update({"j0_prime": j0, "k": k, "d": d})

    # ---- (a) INT8 range
    Xfull = gen.tl_X_rows(np.arange(n), n)
    int8 = {"X": [int(Xfull.min()), int(Xfull.max())],
            "X_contains_-128": bool((Xfull == -128).any()),
            "X00": int(Xfull[0, 0]), "X_last_row_all_-128": bool((Xfull[n - 1] == -128).all())}
    bmin, bmax, has127 = 127, -127, False
    for j in range(1, k + 1):
        Bk = gen.tl_block(j, m)
        bmin = min(bmin, int(Bk.min()), int((-Bk).min()))
        bmax = max(bmax, int(Bk.max()), int((-Bk).max()))
        has127 = has127 or bool((np.abs(Bk) == 127).any())
    int8.update({"blocks_and_negated_blocks": [bmin, bmax], "blocks_contain_+-127": has127})
    int8_ok = (int8["X"][0] >= -128 and int8["X"][1] <= 127 and bmin >= -128 and bmax <= 127
               and int8["X00"] == -128 and int8["X_last_row_all_-128"])
    int8["pass"] = bool(int8_ok)
    if not int8_ok:
        failures.append("INT8 range")
    rec["int8_range_check"] = int8

    # ---- (b) structural
    I = np.eye(n, dtype=np.int64)
    neg_ok, r4_ok, full_ok = True, True, True
    for j in range(1, k + 1):
        M = gen.tl_operator(j, n)
        Mi = gen.tl_operator(j, n, inverse=True)
        # inverse == I with the off-diagonal block negated (O(n^2))
        if not np.array_equal(Mi - I, -(M - I)):
            neg_ok = False
        # the off-diagonal block sits where T/L puts it, and the diagonal blocks are I
        if j % 2 == 1:
            okpos = np.array_equal(M[m:, :m], np.zeros((m, m), np.int64))
        else:
            okpos = np.array_equal(M[:m, m:], np.zeros((m, m), np.int64))
        okpos = okpos and np.array_equal(M[:m, :m], I[:m, :m]) and np.array_equal(M[m:, m:], I[m:, m:])
        neg_ok = neg_ok and okpos
        Mf, Mif = M.astype(np.float64), Mi.astype(np.float64)
        # exact: |entries| <= 127, sums <= 127*127*n < 2^53
        xe._assert_exact(127, 127, n)
        prod_r4 = (Mf[rows] @ Mif).astype(np.int64)
        if not np.array_equal(prod_r4, I[rows]):
            r4_ok = False
        if full_product:
            if not np.array_equal((Mf @ Mif).astype(np.int64), I):
                full_ok = False
    struct = {"inverse_is_negated_block": neg_ok,
              "product_identity_rows_R4": r4_ok,
              "product_identity_full": (full_ok if full_product else "not run")}
    struct["pass"] = bool(neg_ok and r4_ok and (full_ok or not full_product))
    if not struct["pass"]:
        failures.append("structural")
    rec["structural_check"] = struct

    # ---- window: carry R4 rows through the inverse half as well
    Y = Yfwd[-1]
    allmax = list(fmax)
    Yall = list(Yfwd)
    for (j, inv) in gen.tl_sequence(k)[k:]:
        Y = xe.matmul_small(Y, gen.tl_operator(j, n, inverse=inv), 127)
        allmax.append(xe.max_abs(Y))
        Yall.append(Y)
    sym_ok = all(bool(np.all(xe.equal(Yall[k - 1 + i], Yall[k - 1 - i]))) for i in range(1, k))
    final_ok = bool(np.all(xe.equal(Yall[d - 1], xe.from_int64(gen.tl_X_rows(rows, n)))))
    rec["row_maxima_log2_per_step"] = [{"step": j + 1, "log2_max_abs_R4": _log2(v),
                                        "excess_over_P_half_log2": _log2(v) - _log2(half),
                                        "outside_interval_rows_R4": bool(v > half)}
                                       for j, v in enumerate(allmax)]
    win = {}
    for s in (k - 1, k, k + 1):
        win[str(s)] = {"log2_max_abs_R4": _log2(allmax[s - 1]),
                       "ge_threshold": bool(allmax[s - 1] >= thr)}
    win_ok = allmax[k - 2] >= thr and allmax[k - 1] >= thr if k >= 2 else False
    rec["window"] = {"steps": [k - 1, k, k + 1], "per_step": win, "pass": bool(win_ok),
                     "min_excess_log2": min(_log2(allmax[s - 1]) - _log2(half) for s in (k - 1, k, k + 1))}
    if not win_ok:
        failures.append("window")
    rec["chain_rows_R4"] = {"symmetry_Y_k+i_eq_Y_k-i": sym_ok, "final_equals_X_rows": final_ok}
    if not (sym_ok and final_ok):
        failures.append("chain symmetry/final on R4")
    rec["peak_log2_max_abs_R4"] = _log2(max(allmax))

    # ---- independent Python-int cross-check of the forward half
    if crosscheck:
        py = _pyint_forward(n, rows, k)
        cc = True
        for j in range(k):
            ref = Yfwd[j]
            for r in range(len(rows)):
                for col in range(0, n, max(1, n // 64)):
                    if xe.to_int(ref, (r, col)) != int(py[j][r, col]):
                        cc = False
            mx = max(abs(int(v)) for v in py[j].ravel())
            if mx != fmax[j]:
                cc = False
        rec["pyint_block_formula_crosscheck"] = {"pass": cc, "steps": k,
                                                 "compared": "exact max per step on R4, and every (n/64)-th column"}
        if not cc:
            failures.append("pyint crosscheck")
    rec["failures"] = failures
    rec["status"] = "CERTIFIED (ADMITTED-S)" if not failures else "UNCERTIFIED"
    rec["certified"] = not failures
    rec["cpu_wall_s"] = round(time.time() - t0, 2)
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=1024)
    ap.add_argument("--c", type=int, action="append")
    ap.add_argument("--outdir", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"))
    a = ap.parse_args()
    cs = a.c or [8, 20]
    os.makedirs(a.outdir, exist_ok=True)
    allok = True
    for c in cs:
        rec = certify(a.n, c)
        path = os.path.join(a.outdir, "tl_certificate_n%d_c%d.json" % (a.n, c))
        with open(path, "w") as f:
            json.dump(rec, f, indent=1)
        allok = allok and rec.get("certified", False)
        print("n=%d c=%d: %s k=%s d=%s window min excess=%.2f bits peak=%.2f (%.1f s) -> %s" % (
            a.n, c, rec["status"], rec.get("k"), rec.get("d"),
            rec.get("window", {}).get("min_excess_log2", float("nan")),
            rec.get("peak_log2_max_abs_R4", float("nan")), rec.get("cpu_wall_s", 0), path))
    sys.exit(0 if allok else 1)


if __name__ == "__main__":
    main()
