#!/usr/bin/env python3
"""B-0005 L2 — symbolic proof (SymPy + Z3) for Amdahl's law."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0005:L2_symbolic")
    p = sp.Symbol("p", positive=True)
    s = sp.Symbol("s", positive=True)
    f = 1 - s
    S = 1 / (s + f / p)

    # Equivalent algebraic forms and derivative.
    log.add(mv.sympy_equal(S, p / (1 + (p - 1) * s), "S = p/(1+(p-1)s)"))
    log.add(mv.sympy_equal(S, p / (s * p + f), "S = p/(s p + f)"))
    log.add(mv.sympy_equal(sp.diff(S, p), f / (s * p + f) ** 2, "dS/dp = f/(s p + f)^2 > 0"))
    log.add(mv.sympy_equal(
        sp.diff(S, p, 2),
        -2 * f * s / (s * p + f) ** 3,
        "d2S/dp2 = -2 f s / (s p + f)^3 < 0",
    ))
    log.add(mv.sympy_equal(sp.limit(S, p, sp.oo), 1 / s, "lim p->oo S(p) = 1/s"))
    T = sp.Symbol("T", positive=True)
    p_inv = T * f / (1 - T * s)
    log.add(mv.sympy_equal(sp.cancel(S.subs(p, p_inv) - T), 0, "S(T(1-s)/(1-Ts)) = T"))
    log.add(mv.sympy_equal(p_inv.subs([(f, sp.Rational(19, 20)), (s, sp.Rational(1, 20)), (T, 19)]),
                           sp.Integer(361), "alvo 19x com f=0.95 exige p=361"))

    # Exact scene rationals.
    fv = sp.Rational(19, 20)
    sv = sp.Rational(1, 20)
    Sv = 1 / (sv + fv / p)
    log.add(mv.sympy_equal(Sv.subs(p, 16), sp.Rational(64, 7), "S(16) = 64/7"))
    log.add(mv.sympy_equal(Sv.subs(p, 64), sp.Rational(1280, 83), "S(64) = 1280/83"))
    log.add(mv.sympy_equal(Sv.subs(p, 256), sp.Rational(1024, 55), "S(256) = 1024/55"))
    log.add(mv.sympy_equal(1 / sv, sp.Integer(20), "limite 1/s = 20"))
    log.add(mv.sympy_equal(Sv.subs(p, 16) / 16, sp.Rational(4, 7), "E(16) = 4/7"))
    log.add(mv.sympy_equal(Sv.subs(p, 361), sp.Integer(19), "S(361) = 19"))
    log.add(mv.sympy_positive(Sv.subs(p, 361) - Sv.subs(p, 360), "S(361) > S(360)"))

    # Z3: bounds S(p) <= p and S(p) <= 1/s, plus required-p threshold.
    sz, pz = z3.Reals("sz pz")
    denom = sz + (1 - sz) / pz
    log.add(mv.z3_prove(
        z3.Implies(z3.And(sz > 0, sz < 1, pz >= 1),
                   z3.And(1 <= pz * sz + (1 - sz), sz <= denom)),
        "Z3: 0<s<1,p>=1 => S(p)<=p e S(p)<=1/s",
    ))
    k = z3.Int("k")
    claim = z3.Implies(
        z3.And(k >= 1, z3.RealVal(20) * z3.ToReal(k) >= z3.RealVal(19) * (z3.ToReal(k) + 19)),
        k >= 361,
    )
    log.add(mv.z3_prove(claim, "Z3: S(k)>=19 => k>=361"))
    log.add(mv.z3_prove(
        z3.RealVal(20) * z3.RealVal(361) == z3.RealVal(19) * (z3.RealVal(361) + 19),
        "Z3: S(361)=19 exato",
    ))
    log.add(mv.sympy_ge_zero(Sv.subs(p, 2) - Sv.subs(p, 1), "S(2) >= S(1)"))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
