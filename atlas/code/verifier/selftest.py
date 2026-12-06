#!/usr/bin/env python3
"""Project Atlas X1 -- independent verifier self-test suite.

Usage:  python3 -I selftest.py [--workdir DIR] [--perf] [--keep]
  default: unit tests + synthetic run directories (n <= 256) + negative controls.
  --perf : additionally the n = 1024 performance check (TL C1, c = 20, exhaustive) and
           cost estimates for the n = 4096 / 8192 paths (timed on partial work).
Exit 0 iff every test behaves as expected. Results: <workdir>/selftest_results.json
(and, with --perf, out/selftest_results.json under the verifier folder as well).

Correct outputs for the positive run directories come from a model of the residue
pipeline written here (independent of verify_c.py's reference): per channel centred
INT8 residues, residue GEMMs with exact integer accumulation, centred re-reduction,
Garner (mixed radix, 256 first) decoding to the interval [-P/2, P/2-1]; C1 decodes,
materialises and re-converts after every step. Track A outputs come from Python
big-integer products.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ["OPENBLAS_NUM_THREADS"] = "4"
os.environ["OMP_NUM_THREADS"] = "4"

import argparse
import json
import shutil
import subprocess
import tempfile
import time

import numpy as np

import gen
import xexact as xe
import verify_c
import verify_a
import certify_tl

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS = []


def record(name, ok, detail=""):
    RESULTS.append({"test": name, "ok": bool(ok), "detail": detail})
    print("%-4s %s %s" % ("ok" if ok else "FAIL", name, detail))


# ================================================================ unit tests
def unit_tests():
    rng = np.random.default_rng(7)
    # dgemm exactness at the bounds used by the verifier, against exact int64 matmul
    for (amax, bmax, K) in ((xe.LMASK, 128, 1024), (xe.LMASK, xe.LMASK, 1024), (xe.LMASK, 128, 8192)):
        a = rng.integers(-amax, amax + 1, (8, K), dtype=np.int64)
        a[0, :] = amax
        b = rng.integers(-bmax, bmax + 1, (K, 8), dtype=np.int64)
        b[:, 0] = bmax
        exact = a @ b                                    # numpy int64 matmul: exact (< 2^63)
        f = (a.astype(np.float64) @ b.astype(np.float64)).astype(np.int64)
        record("dgemm exact at bound %dx%dx%d" % (amax, bmax, K), np.array_equal(exact, f),
               "max |sum| = 2^%.1f" % np.log2(np.abs(exact).max()))
    # CLS round trips and arithmetic vs Python ints
    vals = [0, 1, -1, 65535, 65536, -65536, -65537, 2 ** 127, -2 ** 127, 2 ** 191 - 1, -2 ** 191,
            3 ** 100, -(5 ** 70)] + [int(x) for x in rng.integers(-2 ** 62, 2 ** 62, 20)]
    vals += [int.from_bytes(rng.bytes(23), "little") * (1 if i % 2 else -1) for i in range(20)]
    a = xe.from_pyints(vals)
    ok = all(xe.to_int(a, (i,)) == v for i, v in enumerate(vals))
    record("CLS from/to Python int", ok)
    b = xe.from_pyints(vals[::-1])
    s = xe.add(a, b)
    ok = all(xe.to_int(s, (i,)) == v + w for i, (v, w) in enumerate(zip(vals, vals[::-1])))
    ok &= all(xe.to_int(xe.neg(a), (i,)) == -v for i, v in enumerate(vals))
    record("CLS add/neg", ok)
    eqm = xe.equal(a, xe.from_pyints(list(vals)))
    neq = xe.equal(a, xe.from_pyints([v + 1 for v in vals]))
    record("CLS equal", bool(eqm.all()) and not bool(neq.any()))
    lo, hi = -(2 ** 100), 2 ** 100 - 1
    ii = xe.in_interval(a, lo, hi)
    record("CLS in_interval", all(bool(ii[i]) == (lo <= v <= hi) for i, v in enumerate(vals)))
    ok = True
    for m in gen.MODULI:
        r = xe.mod_small(a, m)
        ok &= all(int(r[i]) == v % m for i, v in enumerate(vals))
    record("CLS mod_small for every basis modulus", ok)
    fits = [v for v in vals if -2 ** 191 <= v < 2 ** 191]
    w = xe.to_words(xe.from_pyints(fits), 3)
    back = xe.from_words(w)
    ok = all(xe.to_int(back, (i,)) == v for i, v in enumerate(fits))
    ok &= all(int(w[i, 0]) + (int(w[i, 1]) << 64) + (int(w[i, 2].view(np.int64)) << 128) == v for i, v in enumerate(fits))
    try:
        xe.to_words(xe.from_pyints([2 ** 191]), 3)
        ok = False
    except OverflowError:
        pass
    record("int192 words round trip and overflow detection", ok)
    record("max_abs / bitlen_max", xe.max_abs(a) == max(abs(v) for v in vals) and
           xe.bitlen_max(a) == max(abs(v) for v in vals).bit_length())
    # matmul_small and matmul_big vs Python object products
    Yv = [[int.from_bytes(rng.bytes(20), "little") - 2 ** 159 for _ in range(24)] for _ in range(5)]
    M = rng.integers(-128, 128, (24, 7), dtype=np.int64)
    Ycls = np.stack([xe.extend(xe.from_pyints(r), 12) for r in Yv], axis=1)
    P1 = xe.matmul_small(Ycls, M)
    ref = np.array(Yv, dtype=object).dot(np.array(M.tolist(), dtype=object))
    record("matmul_small exact vs Python ints", all(xe.to_int(P1, (i, j)) == ref[i, j] for i in range(5) for j in range(7)))
    Bv = [[int.from_bytes(rng.bytes(9), "little") - 2 ** 71 for _ in range(7)] for _ in range(24)]
    Bcls = np.stack([xe.extend(xe.from_pyints(r), 6) for r in Bv], axis=1)
    P2 = xe.matmul_big(Ycls, Bcls)
    ref2 = np.array(Yv, dtype=object).dot(np.array(Bv, dtype=object))
    record("matmul_big exact vs Python ints", all(xe.to_int(P2, (i, j)) == ref2[i, j] for i in range(5) for j in range(7)))
    P3 = xe.matmul_left_small(M.T.copy(), Ycls.transpose(0, 2, 1).copy())
    record("matmul_left_small exact vs Python ints",
           all(xe.to_int(P3, (j, i)) == ref[i, j] for i in range(5) for j in range(7)))
    record("generator scalar/vector agreement", gen.scalar_vector_crosscheck(1000) == 0)
    kat = {k["expr"]: k["value"] for k in gen.kat_values()}
    record("splitmix64 anchor: RAW(1,0,0,0) = first splitmix64 output from state 0",
           kat["RAW(1, 0, 0, 0)"] == 0xE220A8397B1DCDAF)


# ================================================================ residue pipeline model
def centred_mod(x, m):
    r = np.mod(x, m)
    top = 127 if m == 256 else (m - 1) // 2
    return np.where(r > top, r - m, r)


def garner_decode(res, moduli, P):
    """res: list of centred residue arrays. Returns CLS of the value in [-P/2, P/2-1]."""
    c = len(moduli)
    r = [np.mod(x, m) for x, m in zip(res, moduli)]
    a = [r[0]]
    for i in range(1, c):
        t = r[i].copy()
        for k in range(i):
            t = np.mod((t - a[k]) * pow(moduli[k], -1, moduli[i]), moduli[i])
        a.append(t)
    V = xe.from_int64(a[c - 1])
    for i in range(c - 2, -1, -1):
        V = xe.add(xe.normalize(V * moduli[i]), xe.from_int64(a[i]))
    # V in [0, P): centre
    W = xe.add(V, xe.const(-P, V.ndim - 1))
    upper = ~xe.in_interval(V, 0, P // 2 - 1)
    T = max(xe.nlimbs(V), xe.nlimbs(W))
    return xe.trim(np.where(upper[None], xe.extend(W, T), xe.extend(V, T)))


def residue_pipeline(X, ops, c, arm):
    """X int64 (n, n); ops list of int64 (n, n). Returns (final CLS, [V_j CLS for C1])."""
    moduli = gen.MODULI[:c]
    P = gen.P_of(c)
    R = [centred_mod(X, m) for m in moduli]
    Rops = [[centred_mod(M, m).astype(np.float64) for m in moduli] for M in ops]
    steps = []
    d = len(ops)
    for j in range(d):
        new = []
        for ci, m in enumerate(moduli):
            # int32-range accumulation: |r| <= 128, so |sum| <= 2^14 n (exact in float64)
            acc = (R[ci].astype(np.float64) @ Rops[j][ci]).astype(np.int64)
            assert np.abs(acc).max() < 2 ** 31
            new.append(centred_mod(acc, m))
        R = new
        if arm == "C1" and j < d - 1:
            V = garner_decode(R, moduli, P)
            steps.append(V)
            R = [centred_mod(xe.mod_small(V, m), m) for m in moduli]
    return garner_decode(R, moduli, P), steps


# ================================================================ run directories
def write_i192(path, cls):
    xe.to_words(cls, 3).astype("<u8").tofile(path)


def ops_int(cls, n, d, k=None):
    if cls == "TL":
        return [gen.tl_operator(j, n, inverse=inv) for (j, inv) in gen.tl_sequence(k)]
    if cls == "W":
        return [gen.w_operator(n)] * d
    return [gen.g_operator(j, n) for j in range(1, d + 1)]


def X_int(cls, n):
    if cls == "TL":
        return gen.tl_X_rows(np.arange(n), n)
    if cls == "W":
        return gen.w_X_rows(np.arange(n), n)
    return gen.dense_X_rows(np.arange(n), n)


def make_c_run(root, name, cls, n, c, arm, d=None, k=None, layout="full", exact_final=False):
    path = os.path.join(root, name)
    os.makedirs(path, exist_ok=True)
    if cls == "TL":
        d = 2 * k
    X = X_int(cls, n)
    ops = ops_int(cls, n, d, k)
    F, steps = residue_pipeline(X, ops, c, arm)
    if exact_final:   # a "pipeline" that outputs the true value (only possible if it fits int192)
        Y = xe.from_int64(X)
        for M in ops:
            Y = xe.matmul_small(Y, M)
        F = Y
    write_i192(os.path.join(path, "final.i192"), F)
    R16 = gen.R16(n)
    for j, V in enumerate(steps, start=1):
        if layout == "full":
            write_i192(os.path.join(path, "step_%d.i192" % j), V)
        else:
            write_i192(os.path.join(path, "steprows_%d.i192" % j), V[:, R16, :])
    with open(os.path.join(path, "rows.txt"), "w") as f:
        f.write("\n".join(str(r) for r in R16) + "\n")
    p = {"track": "C", "class": cls, "n": n, "d": d, "c": c, "arm": arm, "seed": 1}
    if cls == "TL":
        p["k"] = k
    with open(os.path.join(path, "params.json"), "w") as f:
        json.dump(p, f)
    return path


def make_a_run(root, name, w, n, cand, c=None):
    path = os.path.join(root, name)
    os.makedirs(path, exist_ok=True)
    A = gen.trackA_A_rows(w, np.arange(n), n)
    B = gen.trackA_B_rows(w, np.arange(n), n)
    C = np.array(A.tolist(), dtype=object).dot(np.array(B.tolist(), dtype=object))
    if w == 16:
        np.array(C.tolist(), dtype=np.int64).astype("<i8").tofile(os.path.join(path, "C.i64"))
    else:
        buf = np.zeros((n, n, 2), dtype=np.uint64)
        for i in range(n):
            for j in range(n):
                v = int(C[i, j]) & ((1 << 128) - 1)
                buf[i, j, 0] = v & ((1 << 64) - 1)
                buf[i, j, 1] = v >> 64
        buf.astype("<u8").tofile(os.path.join(path, "C.i128"))
    p = {"track": "A", "w": w, "n": n, "candidate": cand, "seed": 1}
    if c is not None:
        p["c"] = c
    with open(os.path.join(path, "params.json"), "w") as f:
        json.dump(p, f)
    return path


def clone(src, dst):
    if os.path.exists(dst):
        shutil.rmtree(dst)
    shutil.copytree(src, dst)
    return dst


def mm(path, n_rows, n, W=3):
    return np.memmap(path, dtype="<u8", mode="r+", shape=(n_rows, n, W))


def run_tool(tool, rundir, extra=()):
    out = rundir.rstrip("/") + ".verdict.json"
    p = subprocess.run([sys.executable, "-I", os.path.join(HERE, tool), rundir, out] + list(extra),
                       capture_output=True, text=True)
    res = None
    if os.path.isfile(out):
        with open(out) as f:
            res = json.load(f)
    return p.returncode, res, p.stderr.strip()[-300:]


def expect(name, tool, rundir, extra=(), rc=0, **want):
    code, res, err = run_tool(tool, rundir, extra)
    ok = code == rc
    bad = []
    if res is not None and rc == 0:
        for k, v in want.items():
            if res.get(k) != v:
                ok = False
                bad.append("%s=%r (want %r)" % (k, res.get(k), v))
    if code != rc:
        bad.append("exit %d (want %d) %s" % (code, rc, err))
    detail = "; ".join(bad) if bad else ", ".join("%s=%s" % (k, res.get(k)) for k in want) if res else "exit %d" % code
    if res and rc == 0 and res.get("mismatches") is not None:
        detail += " | mismatches=%s" % (res["mismatches"],)
    record(name, ok, detail)
    return res


# ================================================================ suites
def track_c_suite(root):
    n = 64
    kc = certify_tl.k_only(n, 8)
    k20 = certify_tl.k_only(32, 20)
    # ---- positives (residue-pipeline model outputs)
    tl1 = make_c_run(root, "tl_c1", "TL", n, 8, "C1", k=kc)
    tl2 = make_c_run(root, "tl_c2", "TL", n, 8, "C2", k=kc)
    expect("TL C1 n=64 c=8 (pipeline model) PASS", "verify_c.py", tl1, verdict="PASS", fre="PASS", mie="PASS", dre="PASS", flagged=False)
    r = expect("TL C2 n=64 c=8 PASS", "verify_c.py", tl2, verdict="PASS", fre="PASS", mie="N/A", flagged=False)
    tl20 = make_c_run(root, "tl20_c1", "TL", 32, 20, "C1", k=k20)
    res = expect("TL C1 n=32 c=20 PASS", "verify_c.py", tl20, verdict="PASS", fre="PASS", mie="PASS", dre="PASS")
    if res:
        outside = sum(s["outside_interval"] for s in res["steps"])
        record("TL C1: intermediates outside the interval exist (positive control is non-trivial)", outside > 0,
               "%d step entries outside, MIE applicable %d" % (outside, res["entries_compared"]["mie_applicable"]))
    # the C1 model materialises wrong (non-true) intermediates exactly where Y_j is outside
    wn = 64
    # W: d_max at n = 64, c = 8
    import expected_w
    dm = expected_w.d_max(wn, 8)
    w_ok = make_c_run(root, "w_dmax_c1", "W", wn, 8, "C1", d=dm)
    expect("W n=64 d=d_max=%d C1 (ADMITTED-F) PASS" % dm, "verify_c.py", w_ok, verdict="PASS", fre="PASS", mie="PASS", flagged=False, admission="ADMITTED-F")
    for arm in ("C1", "C2"):
        wneg = make_c_run(root, "w_neg_" + arm, "W", wn, 8, arm, d=dm + 1)
        expect("W n=64 d=d_max+1 %s negative control: flagged, verdict PASS" % arm, "verify_c.py", wneg,
               verdict="PASS", fre="FAIL", flagged=True, final_representative="PASS", admission="CERTIFIED-NEGATIVE")
    wcheat = make_c_run(root, "w_neg_exact", "W", wn, 8, "C2", d=dm + 1, exact_final=True)
    expect("W negative control with the true (non-residue) value: NOT flagged -> verdict FAIL", "verify_c.py", wcheat,
           verdict="FAIL", fre="PASS", flagged=False)
    gn = 128
    plan = {}
    for d in (2, 8):
        Xf = gen.dense_X_rows(np.arange(gn), gn)
        p1 = pinf = 1
        for j in range(1, d + 1):
            Mg = np.abs(gen.g_operator(j, gn))
            p1 *= int(Mg.sum(axis=0).max())
            pinf *= int(Mg.sum(axis=1).max())
        B = min(int(np.abs(Xf).max()) * p1, int(np.abs(Xf).sum(axis=1).max()) * pinf)
        plan[d] = next(c for c in range(8, 21) if B <= gen.P_of(c) // 2 - 1)
    g8 = make_c_run(root, "g_d8_c1", "G", gn, plan[8], "C1", d=8)
    expect("G n=128 d=8 c=c_min=%d C1 PASS (exhaustive)" % plan[8], "verify_c.py", g8, verdict="PASS", fre="PASS", mie="PASS", dre="PASS")
    expect("G n=128 d=8 C1 PASS (freivalds+rows on full step files)", "verify_c.py", g8, ["--method", "freivalds+rows"],
           verdict="PASS", fre="PASS", mie="PASS", method="freivalds+rows")
    g8s = make_c_run(root, "g_d8_c1_steprows", "G", gn, plan[8], "C1", d=8, layout="steprows")
    expect("G n=128 d=8 C1 steprows layout + freivalds+rows PASS", "verify_c.py", g8s,
           ["--method", "freivalds+rows", "--force-steprows"], verdict="PASS", fre="PASS", mie="PASS", dre="PASS")
    g2 = make_c_run(root, "g_d2_c2", "G", gn, plan[2], "C2", d=2)
    expect("G n=128 d=2 C2 PASS", "verify_c.py", g2, verdict="PASS", fre="PASS")
    gbad = make_c_run(root, "g_d8_c_low", "G", gn, plan[8] - 1, "C2", d=8)
    expect("G with c = c_min - 1 (not admitted): config FAIL", "verify_c.py", gbad, verdict="FAIL", config="FAIL")

    # ---- negative controls
    d = 2 * kc
    # (1) single flipped bit in one entry of final.i192
    nc = clone(tl2, os.path.join(root, "neg_flip_final"))
    a = mm(os.path.join(nc, "final.i192"), n, n)
    a[5, 9, 0] ^= np.uint64(1 << 37)
    a.flush(); del a
    expect("NEG flipped bit (final, TL C2)", "verify_c.py", nc, verdict="FAIL", fre="FAIL", flagged=True)
    # flipped low bit (smallest possible change)
    nc = clone(tl2, os.path.join(root, "neg_flip_final_lsb"))
    a = mm(os.path.join(nc, "final.i192"), n, n)
    a[n - 1, n - 1, 0] ^= np.uint64(1)
    a.flush(); del a
    expect("NEG flipped LSB (final, last entry)", "verify_c.py", nc, verdict="FAIL", fre="FAIL")
    # flipped bit in a materialised step, at an entry inside the interval (step 1) and outside (step k)
    nc = clone(tl1, os.path.join(root, "neg_flip_step1"))
    a = mm(os.path.join(nc, "step_1.i192"), n, n)
    a[3, 4, 0] ^= np.uint64(1 << 3)
    a.flush(); del a
    expect("NEG flipped bit (C1 step 1, in-interval entry): MIE and DRE fail", "verify_c.py", nc, verdict="FAIL", mie="FAIL", dre="FAIL", fre="PASS")
    nc = clone(tl1, os.path.join(root, "neg_flip_stepk"))
    a = mm(os.path.join(nc, "step_%d.i192" % kc), n, n)
    a[7, 2, 1] ^= np.uint64(1 << 5)
    a.flush(); del a
    expect("NEG flipped bit (C1 step k, outside-interval entry): DRE fails", "verify_c.py", nc, verdict="FAIL", dre="FAIL", mie="PASS")
    # (2) off-by-P_c at an outside-interval entry of step k: congruent but outside the interval
    nc = clone(tl1, os.path.join(root, "neg_offP_stepk"))
    p = os.path.join(nc, "step_%d.i192" % kc)
    a = mm(p, n, n)
    V = xe.from_words(np.asarray(a[11:12, 6:7]))
    v = xe.to_int(V, (0, 0)) + gen.P_of(8)
    a[11, 6] = xe.to_words(xe.from_pyints([v]), 3)[0]
    a.flush(); del a
    cong = all((v - gen.P_of(8)) % m == v % m for m in gen.MODULI[:8])
    res = expect("NEG off-by-P_c (C1 step k): congruent residues, DRE fails", "verify_c.py", nc, verdict="FAIL", dre="FAIL", mie="PASS", fre="PASS")
    record("off-by-P_c value is congruent mod every m_i (a congruence-only check would pass)", cong)
    nc = clone(tl2, os.path.join(root, "neg_offP_final"))
    a = mm(os.path.join(nc, "final.i192"), n, n)
    a[0, 0] = xe.to_words(xe.from_pyints([-128 + gen.P_of(8)]), 3)[0]
    a.flush(); del a
    expect("NEG off-by-P_c (final)", "verify_c.py", nc, verdict="FAIL", fre="FAIL", final_representative="FAIL")
    # (3) wrong limb sign
    nc = clone(tl2, os.path.join(root, "neg_limbsign_zeroext"))
    a = mm(os.path.join(nc, "final.i192"), n, n)
    a[0, 0, 1] = np.uint64(0); a[0, 0, 2] = np.uint64(0)        # -128 zero-extended instead of sign-extended
    a.flush(); del a
    expect("NEG wrong limb sign (negative value zero-extended)", "verify_c.py", nc, verdict="FAIL", fre="FAIL")
    nc = clone(tl2, os.path.join(root, "neg_limbsign_top"))
    a = mm(os.path.join(nc, "final.i192"), n, n)
    a[n - 1, 3, 2] = np.uint64(1)                                 # top limb +1 instead of -1
    a.flush(); del a
    expect("NEG wrong limb sign (top limb sign flipped)", "verify_c.py", nc, verdict="FAIL", fre="FAIL")
    nc = clone(tl1, os.path.join(root, "neg_limbsign_step"))
    p = os.path.join(nc, "step_%d.i192" % kc)
    a = mm(p, n, n)
    l2 = int(np.asarray(a[2, 2, 2]).view(np.int64))
    a[2, 2, 2] = np.array([-l2 if l2 else 1], dtype=np.int64).view(np.uint64)[0]
    a.flush(); del a
    expect("NEG wrong limb sign (C1 step k, top limb negated)", "verify_c.py", nc, verdict="FAIL", dre="FAIL")
    # (4) swapped rows
    nc = clone(tl2, os.path.join(root, "neg_swap_rows"))
    a = mm(os.path.join(nc, "final.i192"), n, n)
    r1, r2 = np.asarray(a[1]).copy(), np.asarray(a[2]).copy()
    a[1], a[2] = r2, r1
    a.flush(); del a
    expect("NEG swapped rows (final)", "verify_c.py", nc, verdict="FAIL", fre="FAIL")
    nc = clone(g8, os.path.join(root, "neg_swap_rows_step"))
    a = mm(os.path.join(nc, "step_3.i192"), gn, gn)
    r1, r2 = np.asarray(a[10]).copy(), np.asarray(a[20]).copy()
    a[10], a[20] = r2, r1
    a.flush(); del a
    expect("NEG swapped rows (G C1 step 3)", "verify_c.py", nc, verdict="FAIL", mie="FAIL", dre="FAIL", fre="PASS")
    # (5) transposed output
    nc = clone(tl2, os.path.join(root, "neg_transpose"))
    a = mm(os.path.join(nc, "final.i192"), n, n)
    t = np.asarray(a).transpose(1, 0, 2).copy()
    a[:] = t
    a.flush(); del a
    expect("NEG transposed output (final)", "verify_c.py", nc, verdict="FAIL", fre="FAIL")
    # (6) wrong k
    wk = make_c_run(root, "neg_wrong_k", "TL", n, 8, "C1", k=kc - 1)
    res = expect("NEG wrong k (k = k_cert - 1, chain computed correctly for that k): config FAIL", "verify_c.py", wk,
                 verdict="FAIL", config="FAIL")
    nc = clone(tl1, os.path.join(root, "neg_wrong_k_data"))
    # data from the k-1 chain labelled with the certified k: rename files of the k-1 run
    for f in os.listdir(nc):
        if f.startswith("step_"):
            os.remove(os.path.join(nc, f))
    for f in os.listdir(wk):
        if f.startswith("step_") or f == "final.i192":
            shutil.copy(os.path.join(wk, f), os.path.join(nc, f))
    for j in range(2 * kc - 2, 2 * kc):
        shutil.copy(os.path.join(wk, "step_1.i192"), os.path.join(nc, "step_%d.i192" % j))
    expect("NEG chain of the wrong k under the certified k: MIE/DRE fail", "verify_c.py", nc, verdict="FAIL", dre="FAIL")
    # (7) Freivalds path catches a flip outside the R16 rows
    nc = clone(g8s, os.path.join(root, "neg_flip_freivalds"))
    nonr16 = next(i for i in range(gn) if i not in gen.R16(gn))
    a = mm(os.path.join(nc, "final.i192"), gn, gn)
    a[nonr16, 77, 0] ^= np.uint64(1 << 12)
    a.flush(); del a
    res = expect("NEG flipped bit outside R16, freivalds+rows", "verify_c.py", nc, ["--method", "freivalds+rows", "--force-steprows"],
                 verdict="FAIL", fre="FAIL")
    if res:
        record("Freivalds localises the flipped row", all(x["first_rows"] == [nonr16] for x in res["freivalds"]),
               str([x["first_rows"] for x in res["freivalds"]]))
    # (8) rows.txt mismatch
    nc = clone(g8s, os.path.join(root, "neg_rows_txt"))
    with open(os.path.join(nc, "rows.txt"), "w") as f:
        f.write("\n".join(str(r) for r in sorted(gen.R16(gn))) + "\n")
    expect("NEG rows.txt not in R16 order", "verify_c.py", nc, ["--method", "freivalds+rows", "--force-steprows"], verdict="FAIL", config="FAIL")
    # (9) malformed input -> exit 2
    nc = clone(tl2, os.path.join(root, "mal_size"))
    with open(os.path.join(nc, "final.i192"), "ab") as f:
        f.write(b"\0" * 24)
    expect("MALFORMED final.i192 wrong size -> exit 2", "verify_c.py", nc, rc=2)
    nc = clone(tl1, os.path.join(root, "mal_missing_step"))
    os.remove(os.path.join(nc, "step_2.i192"))
    expect("MALFORMED missing step file -> exit 2", "verify_c.py", nc, rc=2)
    nc = clone(tl2, os.path.join(root, "mal_params"))
    with open(os.path.join(nc, "params.json"), "w") as f:
        f.write('{"track":"C","class":"TL","n":64,"d":5,"c":8,"arm":"C2","seed":1,"k":3}')
    expect("MALFORMED d != 2k -> exit 2", "verify_c.py", nc, rc=2)


def track_a_suite(root):
    n = 96
    for w in (16, 32):
        cmin = verify_a.c_min_A(w, n)
        for cand in ("A0", "A1", "A2"):
            rd = make_a_run(root, "a_w%d_%s" % (w, cand), w, n, cand, c=(cmin if cand == "A2" else None))
            expect("A w=%d %s n=%d PASS (Python-int reference outputs)" % (w, cand, n), "verify_a.py", rd, verdict="PASS", exact="PASS")
        base = os.path.join(root, "a_w%d_A0" % w)
        expect("A w=%d n=%d PASS via freivalds+rows" % (w, n), "verify_a.py", base, ["--method", "freivalds+rows"], verdict="PASS", exact="PASS")
        fn = "C.i64" if w == 16 else "C.i128"
        W = 1 if w == 16 else 2
        # off-by-one in one entry
        nc = clone(base, base + "_neg_off1")
        a = mm(os.path.join(nc, fn), n, n, W)
        v = xe.to_int(xe.from_words(np.asarray(a[40:41, 50:51])), (0, 0)) + 1
        a[40, 50] = xe.to_words(xe.from_pyints([v]), W)[0]
        a.flush(); del a
        expect("NEG A w=%d off-by-one in one entry" % w, "verify_a.py", nc, verdict="FAIL", exact="FAIL", mismatches=1)
        expect("NEG A w=%d off-by-one, freivalds+rows" % w, "verify_a.py", nc, ["--method", "freivalds+rows"], verdict="FAIL", exact="FAIL")
        nc = clone(base, base + "_neg_flip")
        a = mm(os.path.join(nc, fn), n, n, W)
        a[3, 3, W - 1] ^= np.uint64(1 << 40)
        a.flush(); del a
        expect("NEG A w=%d flipped bit" % w, "verify_a.py", nc, verdict="FAIL", exact="FAIL", mismatches=1)
        nc = clone(base, base + "_neg_swap")
        a = mm(os.path.join(nc, fn), n, n, W)
        r1, r2 = np.asarray(a[0]).copy(), np.asarray(a[1]).copy()
        a[0], a[1] = r2, r1
        a.flush(); del a
        expect("NEG A w=%d swapped rows" % w, "verify_a.py", nc, verdict="FAIL", exact="FAIL")
        nc = clone(base, base + "_neg_transpose")
        a = mm(os.path.join(nc, fn), n, n, W)
        t = np.asarray(a).transpose(1, 0, 2).copy()
        a[:] = t
        a.flush(); del a
        expect("NEG A w=%d transposed" % w, "verify_a.py", nc, verdict="FAIL", exact="FAIL")
        if w == 32:
            nc = clone(base, base + "_neg_limbsign")
            a = mm(os.path.join(nc, fn), n, n, W)
            neg = np.argwhere(np.asarray(a[:, :, 1]).view(np.int64) == -1)[0]
            a[neg[0], neg[1], 1] = np.uint64(0)
            a.flush(); del a
            expect("NEG A w=32 wrong limb sign (hi word of a negative entry zeroed)", "verify_a.py", nc, verdict="FAIL", exact="FAIL", mismatches=1)
        a2 = os.path.join(root, "a_w%d_A2" % w)
        nc = clone(a2, a2 + "_wrong_c")
        with open(os.path.join(nc, "params.json")) as f:
            p = json.load(f)
        p["c"] = cmin + 1
        with open(os.path.join(nc, "params.json"), "w") as f:
            json.dump(p, f)
        expect("NEG A2 w=%d with c != SPEC minimum: config FAIL" % w, "verify_a.py", nc, verdict="FAIL", config="FAIL", exact="PASS")
    record("SPEC 4 claim: A2 c = 6 (w=16), 10 (w=32) at n = 1024 and 8192",
           [verify_a.c_min_A(16, 1024), verify_a.c_min_A(16, 8192), verify_a.c_min_A(32, 1024), verify_a.c_min_A(32, 8192)] == [6, 6, 10, 10])


# ================================================================ performance (n = 1024) and estimates
def timed(cmd):
    import resource
    r0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    t = time.time()
    p = subprocess.run(cmd, capture_output=True, text=True)
    r1 = resource.getrusage(resource.RUSAGE_CHILDREN)
    return p, time.time() - t, (r1.ru_utime - r0.ru_utime) + (r1.ru_stime - r0.ru_stime), r1.ru_maxrss / 1024


def perf(root):
    perf = {}
    n, c = 1024, 20
    k = certify_tl.k_only(n, c)
    d = 2 * k
    rd = os.path.join(root, "perf_tl_c1_n1024_c20")
    os.makedirs(rd, exist_ok=True)
    t = time.time()
    # correct outputs: exact chain, then the decode of its residues (= what a correct C1 materialises)
    moduli, P = gen.MODULI[:c], gen.P_of(c)
    Y = xe.from_int64(gen.tl_X_rows(np.arange(n), n))
    for j, (jj, inv) in enumerate(gen.tl_sequence(k), start=1):
        Y = xe.matmul_small(Y, gen.tl_operator(jj, n, inverse=inv), 127)
        res = [centred_mod(xe.mod_small(Y, m), m) for m in moduli]
        V = garner_decode(res, moduli, P)
        write_i192(os.path.join(rd, ("step_%d.i192" % j) if j < d else "final.i192"), V)
    with open(os.path.join(rd, "params.json"), "w") as f:
        json.dump({"track": "C", "class": "TL", "n": n, "d": d, "c": c, "arm": "C1", "seed": 1, "k": k}, f)
    with open(os.path.join(rd, "rows.txt"), "w") as f:
        f.write("\n".join(map(str, gen.R16(n))) + "\n")
    perf["tl_n1024_c20_output_generation_s"] = round(time.time() - t, 1)
    p, wall, cpu, rss = timed([sys.executable, "-I", os.path.join(HERE, "verify_c.py"), rd, rd + ".verdict.json"])
    with open(rd + ".verdict.json") as f:
        v = json.load(f)
    ok = v["verdict"] == "PASS" and v["mie"] == "PASS" and v["dre"] == "PASS" and v["fre"] == "PASS"
    record("PERF TL C1 n=1024 c=20 d=%d exhaustive PASS" % d, ok,
           "wall %.1f s, cpu %.1f s, maxrss %.0f MB, steps outside interval: %d" % (
               wall, cpu, rss, sum(1 for s in v["steps"] if s["outside_interval"])))
    perf["verify_c_TL_C1_n1024_c20"] = {"wall_s": round(wall, 1), "cpu_s": round(cpu, 1), "maxrss_MB": round(rss),
                                        "d": d, "verdict": v["verdict"],
                                        "outside_entries_total": sum(s["outside_interval"] for s in v["steps"]),
                                        "mie_applicable": v["entries_compared"]["mie_applicable"]}
    # negative at n = 1024: one off-by-P_c in a window step must fail
    a = mm(os.path.join(rd, "step_%d.i192" % k), n, n)
    vv = xe.to_int(xe.from_words(np.asarray(a[500:501, 600:601])), (0, 0)) - P
    a[500, 600] = xe.to_words(xe.from_pyints([vv]), 3)[0]
    a.flush(); del a
    p, wall2, cpu2, _ = timed([sys.executable, "-I", os.path.join(HERE, "verify_c.py"), rd, rd + ".neg.json"])
    with open(rd + ".neg.json") as f:
        v2 = json.load(f)
    record("PERF NEG n=1024 off-by-P_c in step k: DRE FAIL", v2["dre"] == "FAIL" and v2["mismatches"]["dre"] == 1 and v2["verdict"] == "FAIL",
           "dre mismatches=%d first=%s" % (v2["mismatches"]["dre"], v2["first_mismatches"].get("dre", [{}])[0].get("i")))
    shutil.rmtree(rd)
    return perf


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workdir")
    ap.add_argument("--perf", action="store_true")
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args()
    root = a.workdir or tempfile.mkdtemp(prefix="x1-verifier-selftest-")
    os.makedirs(root, exist_ok=True)
    t0 = time.time()
    unit_tests()
    track_c_suite(root)
    track_a_suite(root)
    perfres = perf(root) if a.perf else None
    nfail = sum(1 for r in RESULTS if not r["ok"])
    summary = {"schema": "atlas.x1.verifier.selftest.v1", "tests": len(RESULTS), "failed": nfail,
               "results": RESULTS, "perf": perfres, "wall_s": round(time.time() - t0, 1),
               "tool_sha256": verify_c.tool_hashes(["gen.py", "xexact.py", "certify_tl.py", "plan_g.py", "expected_w.py",
                                                    "verify_c.py", "verify_a.py", "selftest.py"])}
    with open(os.path.join(root, "selftest_results.json"), "w") as f:
        json.dump(summary, f, indent=1)
    if a.perf:
        with open(os.path.join(HERE, "out", "selftest_results.json"), "w") as f:
            json.dump(summary, f, indent=1)
    print("\n%d tests, %d failed (%.1f s)" % (len(RESULTS), nfail, summary["wall_s"]))
    if not a.keep and not a.workdir:
        shutil.rmtree(root)
    sys.exit(0 if nfail == 0 else 1)


if __name__ == "__main__":
    main()
