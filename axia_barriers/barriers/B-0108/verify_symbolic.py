#!/usr/bin/env python3
"""B-0108 L2 — symbolic proof (SymPy + Z3) for GPU-to-CPU sync stall on occlusion queries."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0108:L2_symbolic")
    Q, G, l, B = sp.symbols("Q G l B", positive=True)

    T = G + Q * l
    log.add(mv.sympy_equal(T, G + l * Q, "T_sync(Q) = G + Q*l"))
    log.add(mv.sympy_equal(sp.diff(T, Q), l, "dT/dQ = l > 0: cada query sincrona adiciona l"))
    log.add(mv.sympy_positive(sp.diff(T, Q), "stall cresce estritamente com Q"))
    log.add(mv.sympy_equal(T - G, Q * l, "stall total = Q*l"))
    log.add(mv.sympy_equal(sp.simplify(T.subs({G: 9, l: sp.Rational(5, 4), Q: 12})), sp.Integer(24), "T_sync(12) = 24 ms"))
    log.add(mv.sympy_equal(sp.simplify((T - Q * l).subs({G: 9, l: sp.Rational(5, 4), Q: 12})), sp.Integer(9), "T_async = G = 9 ms"))

    budget = sp.Rational(1000, 60)
    log.add(mv.sympy_equal(budget, sp.Rational(50, 3), "orcamento 60 fps = 50/3 ms"))
    fps_sync = sp.simplify(1000 / sp.Integer(24))
    fps_async = sp.simplify(1000 / sp.Integer(9))
    log.add(mv.sympy_equal(fps_sync, sp.Rational(125, 3), "fps sincrono = 125/3 ~ 41,667"))
    log.add(mv.sympy_equal(fps_async, sp.Rational(1000, 9), "fps assincrono = 1000/9 ~ 111,111"))
    log.add(mv.sympy_positive(sp.Rational(24) - budget, "sync 24 ms excede 50/3 ms"))
    log.add(mv.sympy_positive(budget - sp.Integer(9), "async 9 ms cabe em 50/3 ms"))
    log.add(mv.sympy_equal(sp.simplify(sp.Integer(24) / 9), sp.Rational(8, 3), "speedup = 24/9 = 8/3"))
    log.add(mv.sympy_equal(sp.simplify(sp.Integer(24) - budget), sp.Rational(22, 3), "excesso = 22/3 ms"))
    log.add(mv.sympy_equal(sp.simplify(sp.Rational(15, 1) / 24), sp.Rational(5, 8), "idle = 15/24 = 5/8 = 0.625"))
    log.add(mv.sympy_equal(sp.simplify(sp.Integer(9) / 24), sp.Rational(3, 8), "utilizacao GPU = 9/24 = 3/8 = 0.375"))
    log.add(mv.sympy_equal(sp.Rational(5, 8) + sp.Rational(3, 8), sp.Integer(1), "idle + util = 1"))

    # Q_max: G + Q*l <= 50/3 -> Q <= (50/3 - 9)/(5/4) = 92/15 ~ 6.133.
    qstar = sp.simplify((budget - 9) / sp.Rational(5, 4))
    log.add(mv.sympy_equal(qstar, sp.Rational(92, 15), "Q_max continuo = 92/15"))
    log.add(mv.sympy_positive(qstar - 6, "Q_max >= 6"))
    log.add(mv.sympy_positive(7 - qstar, "Q_max < 7"))
    t6 = sp.simplify(T.subs({G: 9, l: sp.Rational(5, 4), Q: 6}))
    t7 = sp.simplify(T.subs({G: 9, l: sp.Rational(5, 4), Q: 7}))
    log.add(mv.sympy_equal(t6, sp.Rational(33, 2), "T(6) = 16,5 ms"))
    log.add(mv.sympy_equal(t7, sp.Rational(71, 4), "T(7) = 17,75 ms"))
    log.add(mv.sympy_ge_zero(budget - t6, "T(6) <= 50/3"))
    log.add(mv.sympy_positive(t7 - budget, "T(7) > 50/3"))
    log.add(mv.sympy_equal(sp.simplify(T.subs({G: 9, l: sp.Rational(5, 4), Q: 12})), sp.Integer(24), "T(12) = 24"))

    # Z3: exact rational inequalities and monotonicity.
    Qz = z3.Int("Qz")
    log.add(mv.z3_prove(
        z3.Implies(Qz >= 0, z3.RealVal(9) + z3.RealVal("5/4") * Qz >= z3.RealVal(9)),
        "Z3: T_sync(Q) >= G para Q>=0 (stall nunca negativo)",
    ))
    log.add(mv.z3_prove(
        z3.And(
            z3.RealVal(9) + z3.RealVal("5/4") * z3.RealVal(6) <= z3.RealVal("50/3"),
            z3.RealVal(9) + z3.RealVal("5/4") * z3.RealVal(7) > z3.RealVal("50/3"),
            z3.RealVal(9) + z3.RealVal("5/4") * z3.RealVal(12) > z3.RealVal("50/3"),
            z3.RealVal(9) < z3.RealVal("50/3"),
        ),
        "Z3: Q=6 cabe, Q=7 e Q=12 estouram, async=9 cabe",
    ))
    log.add(mv.z3_prove(
        z3.And(
            z3.RealVal(15) / z3.RealVal(24) == z3.RealVal("5/8"),
            z3.RealVal(9) / z3.RealVal(24) == z3.RealVal("3/8"),
            z3.RealVal(24) / z3.RealVal(9) == z3.RealVal("8/3"),
        ),
        "Z3: fracoes exatas 5/8, 3/8 e 8/3",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
