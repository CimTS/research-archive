#!/usr/bin/env python3
"""Track B accuracy protocol, section (h): CPU-hour projection, MEASURED and ASSUMED terms kept separate.

Reads (read-only) the measured rates of the Q1C feasibility experiment:  Q1C/trackB/out/analysis.json
Usage (from the Atlas directory):  python3 -I Q1D/trackB/scripts/cost_projection.py > Q1D/trackB/out/cost_projection.out

Every term is labelled:
  MEASURED  rate measured on the shared host in Q1C (CPU time), or the Q1C projection's measured part
  EXACT     a count that follows from this protocol's definitions
  ASSUMED   not measured; its effect is shown separately
"""
import json
import os
import resource
import statistics as st

ATLAS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
A = json.load(open(os.path.join(ATLAS, "Q1C", "trackB", "out", "analysis.json")))

KS = (256, 1024, 16384, 131072, 262144)
QCLASSES = ("phi0.5", "phi1", "phi2", "phi4", "normal", "cancellation", "wide-exponent",
            "adversarial-truncation", "subnormal-output")
tmac = {tuple([c, int(k)]): v for key, v in A["E2"]["t_mac_median_max"].items() for c, k in [key.split("|")]}
t_gen_max = A["E3"]["t_gen_max_ns"]
t_gen_mean = A["E3"]["t_gen_mean_ns"]
t_cmp_max = A["E45"]["t_cmp_max_ns"]
t_cmp_med = A["E45"]["t_cmp_median_ns"]
kappa_max = A["contention"]["kappa_max"]
kappa_med = A["contention"]["kappa_median"] if "kappa_median" in A["contention"] else 1.0265704677520455
m_err = A["E45"]["model_ratio"][2]


def kmac(cls, K, which):
    if K in KS:
        return tmac[(cls, K)][which]
    lo = max(k for k in KS if k < K)
    hi = min(k for k in KS if k > K)
    return max(tmac[(cls, lo)][which], tmac[(cls, hi)][which])


SQUARE = (256, 512, 1024, 4096, 8192, 16384)
KB = (131072, 131073, 262144)
B_BOUNDARY = 2 + 254 / 128          # EXACT: boundary set of section (e) = 2n + 254*(2n/256) entries = 3.984375 n


def shape_counts():
    out = []
    for n in SQUARE:
        if n <= 1024:
            out.append((f"{n}^3 exhaustive", n, n ** 3, 2 * n * n, n * n, 2 * 8 * n * n))
        else:
            e = 4096 + 8 * n + B_BOUNDARY * n           # upper bound (overlaps not subtracted)
            out.append((f"{n}^3 sampled", n, e * n, 2 * n * n + (4096 + 260 + 4) * n, e, 2 * 8 * n * n))
    for k in KB:
        out.append((f"32x32x{k}", k, 32 * 32 * k, 64 * k, 1024, 2 * 8 * 32 * k))
    return out


def ref_cpu_h(families, outputs_per_entry, scen):
    tot = 0.0
    for name, K, mac, gen, ent, _ in shape_counts():
        cmp_ = outputs_per_entry * ent
        if scen == "central":
            s = st.mean(mac * kmac(c, K, 0) for c in QCLASSES) + gen * t_gen_mean + cmp_ * t_cmp_med
        else:
            s = max(mac * kmac(c, K, 1) for c in QCLASSES) + gen * t_gen_max + cmp_ * t_cmp_max
        tot += s * 1e-9 / 3600
    k = kappa_med if scen == "central" else kappa_max * m_err
    return families * tot * k


def main():
    print("PART 1. The Q1C projection (P_hi = 3.41 CPU-h), measured and assumed portions (owner section 4)")
    pd = A["projection_default"]
    # per_shape_* in analysis.json are before the contention and model-error factors (Q1C analyze.py, project())
    ref_hi = sum(pd["per_shape_conservative"].values()) * kappa_max * m_err
    ref_c = sum(pd["per_shape_central"].values()) * kappa_med
    print(f"   reference + generation + comparison, conservative: {ref_hi:.3f} CPU-h  [MEASURED rates x EXACT counts,")
    print(f"      x kappa_max {kappa_max:.3f} (MEASURED snapshot) x m_err {m_err:.3f} (MEASURED)]; central {ref_c:.3f}")
    print(f"   x 1.01 production recheck: +{0.01 * ref_hi:.3f} CPU-h  [design factor, rate MEASURED]")
    print(f"   H_gpu harness CPU during 13,122 GPU calls: {pd['H_gpu_assumed']:.3f} CPU-h  [ASSUMED]")
    print(f"   P_hi = {1.01 * ref_hi + pd['H_gpu_assumed']:.3f} CPU-h: MEASURED part {1.01 * ref_hi:.3f} "
          f"({100 * 1.01 * ref_hi / pd['P_hi_cpu_h']:.0f}%), ASSUMED part {pd['H_gpu_assumed']:.3f} "
          f"({100 * pd['H_gpu_assumed'] / pd['P_hi_cpu_h']:.0f}%)")
    print("   Inside the MEASURED part, three inputs were assumed design readings, not measurements: b = 4 boundary")
    print("   entries per n, e_ev = 1 evaluation seed, and Q1C's own class generators (5 of 9 used libm).")
    print("   Not in P_hi at all: matrix hashing (+0.1-0.3 CPU-h ASSUMED in Q1C), session overheads (unmeasured).")

    # cross-check: this script's cost function reproduces Q1C's own reference term (F = 81, 18 outputs, b = 4)
    global B_BOUNDARY
    keep, B_BOUNDARY = B_BOUNDARY, 4
    chk = ref_cpu_h(81, 18, "hi")
    B_BOUNDARY = keep
    print(f"   cross-check: this script with Q1C's choices (81 families, 18 outputs, b = 4) gives {chk:.3f} CPU-h "
          f"(Q1C: {ref_hi:.3f})")

    print("\nPART 2. This protocol (section h)")
    S_CAL, E_EV, N_SUP, N_STRESS, S_STRESS, N_WIT = 29, 29, 9, 6, 8, 5
    F_sup = N_SUP * (S_CAL + E_EV)
    F_stress = N_STRESS * S_STRESS
    F = F_sup + F_stress + N_WIT
    OUT = 20      # EXACT: 18 GEMMul8 (mode, N) outputs + 1 native FP64 output + 1 faithful-direction check per entry
    print(f"   families [EXACT]: supported {N_SUP} classes x ({S_CAL} cal + {E_EV} eval) = {F_sup}; stress "
          f"{N_STRESS} classes x {S_STRESS} seeds = {F_stress}; witnesses {N_WIT} (W1 x 4 spreads, W2); total {F}")
    print(f"   per-entry comparisons [EXACT]: {OUT}; boundary entries b = {B_BOUNDARY} per n [EXACT]")
    r_hi = ref_cpu_h(F, OUT, "hi")
    r_c = ref_cpu_h(F, OUT, "central")
    print(f"   R  reference+generation+comparison: conservative {r_hi:.2f} CPU-h, central {r_c:.2f} CPU-h")
    print(f"      [MEASURED Q1C rates (t_mac worst/median per K, t_gen {t_gen_max:.1f}/{t_gen_mean:.1f} ns, t_cmp "
          f"{t_cmp_max:.0f}/{t_cmp_med:.0f} ns, kappa, m_err) x EXACT counts]")
    print("      ASSUMED within R: (i) the new integer-only generators cost <= the measured Q1C generator rates")
    print("      (they do strictly fewer operations than the libm classes; not timed); (ii) the kernel rate measured on")
    print("      Q1C classes transfers to the new classes (Q1C measured rate independent of class and exponent spread).")
    V = 0.01 * r_hi
    print(f"   V  1% permuted-order recheck: {V:.2f} CPU-h  [design factor on MEASURED R]")
    gpu_calls = F * len(shape_counts()) * 19 + 8 * 19            # + X-special at n = 256 only
    h_call = 2.0 * 3600 / 13122
    H = gpu_calls * h_call / 3600
    print(f"   H  harness CPU during GPU calls: {gpu_calls} calls [EXACT] x {h_call:.3f} CPU-s/call [ASSUMED, Q1C's "
          f"2.0 h / 13,122 calls] = {H:.2f} CPU-h  [ASSUMED]")
    hbytes = F * sum(x[5] for x in shape_counts())
    Hh = hbytes / 1.5e9 / 3600
    print(f"   Y  sha256 of every A and B: {hbytes / 1e12:.2f} TB [EXACT] at 1.5 GB/s [ASSUMED] = {Hh:.2f} CPU-h  "
          f"[ASSUMED]")
    meas = r_hi + V
    ass = H + Hh
    print(f"   P_hi = R + V + H + Y = {meas:.2f} (MEASURED-rate part) + {ass:.2f} (ASSUMED part) = {meas + ass:.2f} CPU-h")
    print(f"   central = {r_c * 1.01:.2f} + {ass:.2f} = {r_c * 1.01 + ass:.2f} CPU-h")
    print("   Sensitivity of the ASSUMED part:")
    for hc in (0.1, 0.549, 2.0):
        print(f"      H at {hc:5.3f} CPU-s/call: H = {gpu_calls * hc / 3600:6.2f}, P_hi = {meas + gpu_calls * hc / 3600 + Hh:6.2f} CPU-h")
    for k in (2.0, 3.0):
        print(f"      contention kappa = {k} (G3 limit 3) instead of {kappa_max:.3f}: R x {k / kappa_max:.2f} -> "
              f"P_hi = {meas * k / kappa_max + ass:.2f} CPU-h")
    print("   Scaling: each supported seed (all 9 classes) adds "
          f"{ref_cpu_h(N_SUP, OUT, 'hi') * 1.01:.3f} CPU-h MEASURED-rate + "
          f"{N_SUP * 9 * 19 * h_call / 3600:.3f} CPU-h ASSUMED (H)")
    print(f"   For (q, confidence) = (0.95, 0.95): s_cal = e_ev = 59 -> P_hi = "
          f"{ref_cpu_h(N_SUP * 118 + F_stress + N_WIT, OUT, 'hi') * 1.01 + ((N_SUP * 118 + F_stress + N_WIT) * 9 * 19 + 152) * h_call / 3600 + (N_SUP * 118 + F_stress + N_WIT) * sum(x[5] for x in shape_counts()) / 1.5e9 / 3600:.2f} CPU-h")
    print(f"   GPU calls (not CPU; reported for planning): {gpu_calls} [EXACT], of which "
          f"{F * 19} at n = 16384")
    ru = resource.getrusage(resource.RUSAGE_SELF)
    print(f"\nCPU: user {ru.ru_utime:.3f} s, sys {ru.ru_stime:.3f} s")


if __name__ == "__main__":
    main()
