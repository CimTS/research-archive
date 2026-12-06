#!/usr/bin/env python3
"""Project Atlas A2A - resource estimates for the proposed hardware qualification.

Standard library only; arithmetic only (no GPU, no runtime query).
GEMMul8 workspace = a line-by-line Python port of the pinned source (commit d8d39012):
  src/oz2/core/worksize.hpp           core::workSize   (lines 10-63)
  src/oz2/core/product_workspace.hpp  product_workspace::bytes/required (lines 8-73)
  src/oz2/common/crt_group_plan.hpp   use_grouped_crt / crt_group_end (lines 6-27)
  src/oz2/common/common.hpp           PAD_SIZE=256, padding()          (lines 17-23)
  src/oz2/common/template_type.hpp    INT8 backend: low=int8, mid=int8, hi=int32 (lines 95-106)
Only the INT8 / real / GEMM / non-pointer-array case is ported (the case Track B uses on HIP).
Cross-check: arXiv 2603.10634 eq. (18) W = (mk + kn + 5mn)N + 2(m+n) bytes (different
accounting; printed side by side, differences are expected and reported, not hidden).

Usage: python3 -I atlas_resource_estimate.py
"""
import math

PAD = 256
MODULI_INT8 = [256, 255, 253, 251, 247, 241, 239, 233, 229, 227, 223, 217, 211, 199, 197, 193, 191, 181, 179, 173]
LWORK_BLAS = 32 << 20
GiB = 1 << 30


def padding(n):
    return PAD * ((n + PAD - 1) // PAD)


def use_grouped_crt(sizeC):
    return sizeC <= 8192 * 8192


def crt_group_end(n, first):
    end, p = first, 1
    while end < n and end < first + 4 and p * MODULI_INT8[end] <= 0xFFFFFFFF:
        p *= MODULI_INT8[end]
        end += 1
    return end


def pw_required(n, i, count, sizeC, blas):          # INT8 real: mid=int8 (1B), hi=int32 (4B), planes=count
    mid = 1 * sizeC
    gap = max(0 + blas, mid if i + 1 < n else 0)
    return i * mid + gap + 4 * sizeC * count


def pw_bytes(n, sizeC, blas, fastmode):
    result = 0 if fastmode else 4 * sizeC * 1 + blas    # norm_bytes (real: 1 plane of hi_t) + blas
    grouped = min(sizeC, 8192 * 8192)
    group_bytes = 4 * 1 * grouped
    i, g = 0, 0
    while i < n:
        end = crt_group_end(n, i)
        gap = max(group_bytes, 0 + blas)
        result = max(result, g * group_bytes + gap + 4 * grouped * (end - i))
        i = end
        g += 1
    if use_grouped_crt(sizeC):
        return result
    for i in range(n):
        result = max(result, pw_required(n, i, 1, sizeC, blas))
    return result


def gemmul8_worksize(m, n, k, N, skipA=False, skipB=False, fastmode=True):
    m_pad, n_pad, k_pad = padding(m), padding(n), padding(k)
    sizeA, sizeB, sizeC = k_pad * m_pad, k_pad * n, m_pad * n
    numA = N + (1 if (skipA and not fastmode) else 0)
    numB = N + (1 if (skipB and not fastmode) else 0)
    tA = PAD - 1 + 1 * sizeA * numA + 2 * m_pad * (2 if (skipA and not fastmode) else 1)
    tB = PAD - 1 + 1 * sizeB * numB + 2 * n_pad * (2 if (skipB and not fastmode) else 1)
    tC = PAD - 1 + pw_bytes(N, sizeC, LWORK_BLAS, fastmode)
    return tA + tB + tC, tA, tB, tC


def eq18(m, n, k, N):
    return (m * k + k * n + 5 * m * n) * N + 2 * (m + n)


def fmt(b):
    return f"{b / GiB:8.3f} GiB"


print("GEMMul8 INT8 real GEMM workspace (port of pinned source) vs arXiv 2603.10634 eq.(18)")
print(f"{'m=n=k':>6} {'N':>3} {'mode':>5} | {'workSize':>14} {'(A part)':>12} {'(B part)':>12} {'(C part)':>12} | {'eq18':>12}")
for s in (1024, 2048, 4096, 8192, 16384):
    for N in (12, 14, 16, 20):
        for fm in (True, False):
            tot, a, b, c = gemmul8_worksize(s, s, s, N, fastmode=fm)
            print(f"{s:>6} {N:>3} {'fast' if fm else 'accu':>5} | {fmt(tot)} {fmt(a)} {fmt(b)} {fmt(c)} | {fmt(eq18(s, s, s, N))}")

print("\nDevice memory for one FP64 GEMM test point (inputs+output FP64 + GEMMul8 workspace), vs 32 GB R9700")
print("(budget rule: keep >= 20% VRAM headroom -> usable <= 0.8 * 32e9 bytes = 25.6e9 B; vendor '32 GB')")
VRAM = 32e9
for s in (1024, 2048, 4096, 8192, 12288, 16384):
    for N in (14, 16, 20):
        tot, *_ = gemmul8_worksize(s, s, s, N, fastmode=True)
        io = 8 * (3 * s * s)
        need = tot + io
        print(f"  n={s:>6} N={N:>2}: io {io/1e9:7.3f} GB + work {tot/1e9:7.3f} GB = {need/1e9:7.3f} GB  "
              f"({need/VRAM*100:5.1f}% of 32 GB) {'OK' if need <= 0.8*VRAM else 'EXCEEDS 80% budget'}")

print("\nTrack A exact-integer GEMM memory (device): int8 A,B + int32 C per pass; limb planes for wider ints")
for s in (1024, 4096, 8192):
    for w, limbs in ((16, 2), (32, 4), (64, 8)):
        planes_in = limbs * 2 * s * s                     # int8 limb planes for A and B
        out = 4 * s * s * (2 * limbs - 1)                 # int32 anti-diagonal partial sums (schoolbook)
        wide = 16 * s * s                                 # 128-bit accumulated output (2w+log2 K fits <= 138 bits -> 3x64 for w=64)
        print(f"  n={s:>5} int{w:<2} as {limbs} int8 limbs: limb inputs {planes_in/1e9:6.3f} GB, int32 diagonals"
              f" {out/1e9:6.3f} GB, 128-bit output {wide/1e9:6.3f} GB")

print("\nCPU reference cost (exact / high-precision references, Python stdlib; rough model)")
print("  exact rational FP64 GEMM reference: each output = K exact products of dyadic rationals;")
print("  CPython big-int multiply-add ~0.3-1 us at these widths -> time ~ m*n*K * 0.3-1 us (single core)")
for (m, n, K) in ((64, 64, 64), (256, 256, 256), (512, 512, 512), (1024, 1024, 1024)):
    ops = m * n * K
    print(f"  {m}x{n}x{K}: {ops:.2e} mult-adds -> {ops*0.3e-6/60:8.1f} .. {ops*1e-6/60:8.1f} min single-core")
print("  => full exact references only up to ~512^3; for 4096^3+ check a seeded random sample of")
print("     output entries (e.g. 4096 entries x K=4096 = 1.7e7 ops, ~0.1-0.3 min) plus all of a few rows.")

print("\nHost RAM for a 16384^2 FP64 test (A,B,C + reference copy + sample buffers):",
      f"{8*4*16384**2/1e9:.1f} GB; research host has ~64 GB (documented from /proc/meminfo, not the target host)")
