#!/usr/bin/env python3
"""B-0049 L2 — symbolic proof (SymPy + Z3) for binary ISA translation overhead."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0049:L2_symbolic")
    K, b, e0, e1, d0, d1, g = sp.symbols("K b e0 e1 d0 d1 g", positive=True)
    I = K * b
    C0 = I * e0 + K * d0
    C1 = I * e1 + (K / g) * d1
    log.add(mv.sympy_equal(C0, K * (b * e0 + d0), "C0 = K*(b*e0+d0)"))
    log.add(mv.sympy_equal(C1, K * (b * e1 + d1 / g), "C1 = K*(b*e1+d1/g)"))
    log.add(mv.sympy_equal(C0 - C1, K * (b * (e0 - e1) + d0 - d1 / g), "C0-C1 = K*(b*(e0-e1)+d0-d1/g)"))
    log.add(mv.sympy_equal(C1 / I, e1 + d1 / (b * g), "taxa tau1 = e1 + d1/(b*g)"))
    log.add(mv.sympy_equal(C0 / I, e0 + d0 / b, "taxa tau0 = e0 + d0/b"))

    # Scenario exact values.
    vals = {K: sp.Integer(64), b: sp.Integer(16), e0: sp.Rational(23, 20), e1: sp.Rational(27, 25), d0: sp.Integer(4), d1: sp.Integer(4), g: sp.Integer(8)}
    c0 = sp.simplify(C0.subs(vals))
    c1 = sp.simplify(C1.subs(vals))
    log.add(mv.sympy_equal(c0, sp.Rational(7168, 5), "C0 = 7168/5 = 1433.6"))
    log.add(mv.sympy_equal(c1, sp.Rational(28448, 25), "C1 = 28448/25 = 1137.92"))
    log.add(mv.sympy_equal(c0 - c1, sp.Rational(7392, 25), "economia = 7392/25 = 295.68"))
    compile_cycles = sp.Integer(64) * 800
    log.add(mv.sympy_equal(compile_cycles, 51200, "compile = 51200 ciclos"))
    be = sp.simplify(compile_cycles / (c0 - c1))
    log.add(mv.sympy_equal(be, sp.Rational(1280000, 7392), "break-even = 1280000/7392"))
    log.add(mv.sympy_positive(be - 173, "173 iteracoes ainda perdem"))
    log.add(mv.sympy_positive(174 - be, "174 iteracoes ja ganham"))
    log.add(mv.sympy_positive(173 * (c0 - c1) * 0 + (compile_cycles - 173 * (c0 - c1)), "compile > 173*economia"))
    log.add(mv.sympy_positive(174 * (c0 - c1) - compile_cycles, "174*economia > compile"))
    tax0 = sp.simplify(c0 / 1024)
    tax1 = sp.simplify(c1 / 1024)
    log.add(mv.sympy_equal(tax0, sp.Rational(7, 5), "tau0 = 7/5 = 1.4"))
    log.add(mv.sympy_equal(tax1, sp.Rational(889, 800), "tau1 = 889/800 = 1.11125"))
    gain = sp.simplify(c0 / c1)
    log.add(mv.sympy_equal(gain, sp.Rational(35840, 28448), "ganho = 35840/28448"))
    total_ax_1m = sp.Integer(1000000) * c1 + compile_cycles
    total_base_1m = sp.Integer(1000000) * c0
    log.add(mv.sympy_equal(total_ax_1m, 1137971200, "total Axia em 1e6 = 1,137,971,200"))
    log.add(mv.sympy_equal(total_base_1m, 1433600000, "total baseline em 1e6 = 1,433,600,000"))
    log.add(mv.sympy_positive(total_base_1m - total_ax_1m, "Axia vence em 1e6 iteracoes"))
    ax100 = sp.Integer(100) * c1 + compile_cycles
    base100 = sp.Integer(100) * c0
    log.add(mv.sympy_equal(ax100, 164992, "total Axia em 100 = 164,992"))
    log.add(mv.sympy_equal(base100, 143360, "total baseline em 100 = 143,360"))
    log.add(mv.sympy_positive(ax100 - base100, "em 100 iteracoes o custo a frio ainda perde"))
    log.add(mv.sympy_equal(ax100 / base100, sp.Rational(164992, 143360), "razao a frio = 164992/143360"))

    # Z3: linear cold-start boundary and block scaling.
    Nz = z3.Real("N")
    save = z3.RealVal(7392) / z3.RealVal(25)
    comp = z3.RealVal(51200)
    log.add(mv.z3_prove(
        z3.Implies(z3.And(Nz >= 0, Nz <= 173), Nz * save < comp),
        "Z3: N<=173 iteracoes nao pagam os 51200 ciclos de traducao",
    ))
    log.add(mv.z3_prove(
        z3.Implies(Nz >= 174, Nz * save > comp),
        "Z3: N>=174 iteracoes pagam a traducao a frio",
    ))
    Kz, bk = z3.Reals("Kz bk")
    x0, x1 = z3.Reals("x0 x1")
    log.add(mv.z3_prove(
        z3.Implies(z3.And(Kz > 0, x1 > 0, x0 > x1), Kz * x1 < Kz * x0),
        "Z3: se o custo por bloco cai (x1<x0), K*x1 < K*x0",
    ))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(Kz > 0, bk > 0, x1 > 0, x0 > x1), Kz * bk * x1 < Kz * bk * x0),
        "Z3: cadeia de blocos preserva a reducao",
    ))
    log.add(mv.z3_prove(
        z3.And(
            z3.RealVal(1433600000) > z3.RealVal(1137971200),
            z3.RealVal(164992) > z3.RealVal(143360),
            z3.RealVal(164992) / z3.RealVal(143360) > z3.RealVal(1),
            z3.RealVal(889) / z3.RealVal(800) > z3.RealVal(1),
            z3.RealVal(7) / z3.RealVal(5) > z3.RealVal(889) / z3.RealVal(800),
        ),
        "Z3: cenario 1e6/100 iteracoes e taxas 1.4 > 1.11125 > 1",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
