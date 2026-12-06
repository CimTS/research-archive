"""Exact contract evaluation (TRACKB-ACCURACY-PROTOCOL §1): rho = |C - Ch| / (u S); FAITH: Ch in {RD(C), RU(C)} (= C if representable)."""
import math
from fractions import Fraction as Fr
U = Fr(1, 2**53)
def rd_ru(C):
    x = float(C)                                     # nearest (correctly rounded from Fraction)
    if Fr(x) == C: return x, x
    lo, hi = (x, math.nextafter(x, math.inf)) if Fr(x) < C else (math.nextafter(x, -math.inf), x)
    return lo, hi
def evaluate(Ch, C, S, K):
    if S == 0: ok = Ch == 0.0; return {"rho": Fr(0) if ok else None, "FAITH": ok, "CW2": ok, "CWG": ok}
    if not math.isfinite(Ch): return {"rho": None, "FAITH": False, "CW2": False, "CWG": False}
    rho = abs(C - Fr(Ch)) / (U * S); lo, hi = rd_ru(C)
    return {"rho": rho, "FAITH": Ch in (lo, hi), "CW2": rho <= 2, "CWG": rho <= Fr(K) / (1 - K * U)}
