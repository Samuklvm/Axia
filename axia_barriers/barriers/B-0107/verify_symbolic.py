#!/usr/bin/env python3
"""B-0107 L2 — symbolic proof (SymPy + Z3) for instancing breakage by material divergence."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0107:L2_symbolic")
    R, cd, cs, N, M = sp.symbols("R cd cs N M", positive=True)

    # Cost of R runs (draw batches): C(R) = R*cd + (R-1)*cs.
    C = R * cd + (R - 1) * cs
    log.add(mv.sympy_equal(C, (cd + cs) * R - cs, "C(R) = (cd+cs)R - cs"))
    log.add(mv.sympy_equal(sp.diff(C, R), cd + cs, "custo marginal = cd+cs > 0 (estritamente crescente)"))
    log.add(mv.sympy_equal(C.subs(R, R + 1) - C, cd + cs, "C(R+1)-C(R) = cd+cs"))
    log.add(mv.sympy_equal(sp.simplify(C - C.subs(R, R - 1)), cd + cs, "diferenca de um draw"))

    # Scenario: N=2000, M=8, cd=20 us, cs=10 us, budget 1000000/60 us per frame.
    vals = {cd: 20, cs: 10}
    C_orig = sp.simplify(C.subs(vals).subs(R, 2000))
    C_ord = sp.simplify(C.subs(vals).subs(R, 8))
    log.add(mv.sympy_equal(C_orig, sp.Integer(59990), "C(2000) = 59.990 us"))
    log.add(mv.sympy_equal(C_ord, sp.Integer(230), "C(8) = 230 us"))
    log.add(mv.sympy_equal(C.subs(vals).subs(R, 1), sp.Integer(20), "C(1) = 20 us"))
    log.add(mv.sympy_equal(C.subs(vals).subs(R, 0), sp.Integer(-10), "formula estendida C(0) = -10 (dominio R>=1)"))

    # Runs: unsorted cyclic sequence with M>=2 has R=N; sorted has R=M.
    log.add(mv.sympy_equal(sp.Integer(1) + (N - 1), N, "R = 1 + (N-1) transicoes = N na sequencia ciclica"))
    log.add(mv.sympy_equal(sp.Integer(2000) / sp.Integer(8), sp.Integer(250), "reducao de draws = N/M = 250x"))
    ratio = sp.simplify(C_orig / C_ord)
    log.add(mv.sympy_equal(ratio, sp.Rational(5999, 23), "razao de custo = 5999/23"))
    log.add(mv.sympy_equal(sp.Rational(5999, 23), sp.Rational(59990, 230), "5999/23 = 59990/230"))
    log.add(mv.sympy_positive(ratio - 260, "razao > 260"))
    log.add(mv.sympy_positive(261 - ratio, "razao < 261"))

    # 60 fps budget in microseconds: 1e6/60 us per frame; compare C*60 <= 1e6.
    budget_us = sp.Rational(1000000, 60)
    log.add(mv.sympy_equal(C_orig * 60, sp.Integer(3599400), "59990*60 = 3.599.400"))
    log.add(mv.sympy_equal(C_ord * 60, sp.Integer(13800), "230*60 = 13.800"))
    log.add(mv.sympy_positive(C_orig - budget_us, "C(2000) excede 16.666,67 us"))
    log.add(mv.sympy_positive(budget_us - C_ord, "C(8) cabe em 16.666,67 us"))

    # Max runs within budget: (30R-10)*60 <= 1e6 -> R <= 5003/9.
    budget_expr = sp.simplify(C.subs(vals) * 60)
    log.add(mv.sympy_equal(budget_expr, 1800 * R - 600, "C(R)*60 = 1800R - 600"))
    log.add(mv.sympy_equal(sp.solve(sp.Eq(budget_expr, 1000000), R)[0], sp.Rational(5003, 9), "R_max continuo = 5003/9 ~ 555.89"))
    log.add(mv.sympy_ge_zero(1000000 - budget_expr.subs(R, 555), "C(555)*60 = 998.400 <= 1e6"))
    log.add(mv.sympy_equal(budget_expr.subs(R, 555), sp.Integer(998400), "C(555)*60 = 998.400"))
    log.add(mv.sympy_positive(budget_expr.subs(R, 556) - 1000000, "C(556)*60 = 1.000.200 > 1e6"))

    # FPS limits (CPU-bound) and batch sizes.
    fps_orig = sp.simplify(sp.Integer(1000000) / C_orig)
    fps_ord = sp.simplify(sp.Integer(1000000) / C_ord)
    log.add(mv.sympy_equal(fps_orig, sp.Rational(100000, 5999), "fps original = 100000/5999 ~ 16.669"))
    log.add(mv.sympy_equal(fps_ord, sp.Rational(100000, 23), "fps ordenado = 100000/23 ~ 4347.83"))
    log.add(mv.sympy_equal(sp.Integer(2000) / sp.Integer(8), sp.Integer(250), "lote medio ordenado = 250"))
    folga = sp.simplify(sp.Rational(1000, 60) - sp.Rational(230, 1000))
    log.add(mv.sympy_equal(folga, sp.Rational(4931, 300), "folga = 4931/300 ms ~ 16.4367"))

    # Z3: monotonicity in R, budget boundary, exact ratio arithmetic.
    Rz = z3.Int("Rz")
    log.add(mv.z3_prove(
        z3.Implies(Rz >= 1, (30 * (Rz + 1) - 10) - (30 * Rz - 10) == 30),
        "Z3: C(R+1)-C(R) = 30 us para todo R>=1",
    ))
    log.add(mv.z3_prove(
        z3.And(
            (30 * 555 - 10) * 60 <= 1000000,
            (30 * 556 - 10) * 60 > 1000000,
            (30 * 2000 - 10) * 60 > 1000000,
            (30 * 8 - 10) * 60 <= 1000000,
        ),
        "Z3: fronteira R_max=555; R=2000 colapsa e R=8 cabe",
    ))
    log.add(mv.z3_prove(
        z3.And(
            59990 * 23 == 5999 * 230,
            2000 == 250 * 8,
        ),
        "Z3: 59990/230 = 5999/23 e 2000/8 = 250",
    ))
    Rs, Ro = z3.Ints("Rs Ro")
    log.add(mv.z3_prove(
        z3.Implies(z3.And(Rs >= 1, Rs <= Ro), (30 * Rs - 10) <= (30 * Ro - 10)),
        "Z3: ordenar reduz runs (Rs<=Ro) nunca aumenta o custo",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
