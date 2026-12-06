#!/usr/bin/env python3
"""Calibrate the CPU cost of an exact FP64 dot-product reference (stdlib only, CPU only).

Method: every finite double is m * 2^e exactly (float.as_integer_ratio); a dot product
of K pairs is summed exactly as an integer scaled by 2^(emin), then rounded once to the
nearest double with Fraction -> float (correct rounding).  Measures us per multiply-add
for (a) narrow exponent range, (b) wide exponent range (~2^-300..2^300).
Usage: python3 -I calibrate_reference_cost.py
"""
import math
import random
import time
from fractions import Fraction


def exact_dot(xs, ys):
    terms = []
    for x, y in zip(xs, ys):
        nx, dx = x.as_integer_ratio()
        ny, dy = y.as_integer_ratio()
        terms.append((nx * ny, (dx * dy).bit_length() - 1))   # denominators are powers of two
    emax = max(e for _, e in terms)
    s = sum(n << (emax - e) for n, e in terms)
    return Fraction(s, 1 << emax)


def run(K, reps, wide, seed):
    rnd = random.Random(seed)
    def gen():
        v = rnd.uniform(-1, 1)
        return math.ldexp(v, rnd.randint(-300, 300)) if wide else v
    data = [([gen() for _ in range(K)], [gen() for _ in range(K)]) for _ in range(reps)]
    t0 = time.perf_counter()
    for xs, ys in data:
        float(exact_dot(xs, ys))
    dt = time.perf_counter() - t0
    return dt / (K * reps) * 1e6


for wide in (False, True):
    for K in (256, 4096):
        us = run(K, 64 if K == 256 else 8, wide, 20261205)
        print(f"exponent range {'wide (2^+-300)' if wide else 'narrow [-1,1]'}  K={K:5d}: {us:.3f} us per exact multiply-add")
# self-check: exact_dot agrees with math.fsum-of-products where products are exact (small ints)
xs = [float(i) for i in range(-50, 50)]
assert float(exact_dot(xs, xs)) == sum(i * i for i in range(-50, 50))
print("self-check ok; CPU only, single core, CPython", __import__('sys').version.split()[0])
