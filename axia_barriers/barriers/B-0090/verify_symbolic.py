#!/usr/bin/env python3
"""B-0090 L2 — symbolic proof (SymPy + Z3) for JS bundle parse/hydration wall."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0090:L2_symbolic")
    S, R, C, h, K, f = sp.symbols("S R C h K f", positive=True)
    t_parse = 1000 * S / R
    t_hyd = C * h
    T0 = t_parse + t_hyd
    chunk = T0 / K
    log.add(mv.sympy_positive(-sp.diff(chunk, K), "d(T0/K)/dK = -T0/K^2 < 0 (mais chunks, menor tarefa)"))
    log.add(mv.sympy_equal(sp.diff(chunk, K), -T0 / K**2, "derivada exata negativa"))

    vals = {S: 2, R: 25, C: 2500, h: sp.Rational(48, 1000), K: 20}
    tp = sp.simplify(t_parse.subs(vals))
    th = sp.simplify(t_hyd.subs(vals))
    tot = sp.simplify(T0.subs(vals))
    budget = sp.Rational(1000, 60)
    ch = sp.simplify(chunk.subs(vals))
    log.add(mv.sympy_equal(tp, 80, "parse = 80 ms"))
    log.add(mv.sympy_equal(th, 120, "hidratacao = 120 ms"))
    log.add(mv.sympy_equal(tot, 200, "total = 200 ms"))
    log.add(mv.sympy_equal(tot / budget, 12, "12 quadros de 60 fps bloqueados"))
    log.add(mv.sympy_equal(ch, 10, "chunk K=20 = 10 ms"))
    log.add(mv.sympy_ge_zero(budget - ch, "chunk de 10 ms cabe em 16,6667 ms"))
    log.add(mv.sympy_positive(tot / 11 - budget, "11 chunks nao bastam: 18,18 ms > 16,67 ms"))
    log.add(mv.sympy_equal(sp.simplify(tot / 11), sp.Rational(200, 11), "11 chunks = 200/11 ms"))
    log.add(mv.sympy_equal(sp.simplify(tot / 12), budget, "12 chunks = 16,6667 ms == orcamento"))

    lazy = sp.simplify((t_parse + C * sp.Rational(1, 5) * h).subs(vals))
    gain = sp.simplify((T0 / (t_parse + C * sp.Rational(1, 5) * h)).subs(vals))
    log.add(mv.sympy_equal(lazy, 104, "lazy f=1/5: 80 + 24 = 104 ms"))
    log.add(mv.sympy_equal(gain, sp.Rational(25, 13), "ganho TTI = 25/13"))
    log.add(mv.sympy_equal(tot - lazy, 96, "96 ms diferidos"))

    # Z3: minimum integer chunk count for 200 ms under 50/3 ms budget is 12.
    kz = z3.Int("K")
    log.add(mv.z3_prove(z3.Implies(z3.And(kz >= 1, 50 * kz >= 600), kz >= 12),
                        "Z3: 50K >= 600 e K>=1 => K >= 12 chunks"))
    log.add(mv.z3_prove(z3.And(z3.Not(50 * 11 >= 600), 50 * 12 >= 600),
                        "Z3: 11 chunks falham, 12 chunks atingem o orcamento"))
    log.add(mv.z3_prove(200 * 13 == 25 * 104, "Z3: 200/104 = 25/13"))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
