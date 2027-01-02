#!/usr/bin/env python3
"""B-0053 L2 — symbolic proof (SymPy + Z3) for the VBS/HVCI virtualization security tax."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0053:L2_symbolic")
    sys_b, mem_b, code_b = sp.symbols("sys_b mem_b code_b", positive=True)
    b, h, q = sp.symbols("b h q", positive=True)
    T_base = sys_b + mem_b + code_b
    T_ax = sys_b / b + mem_b / h + code_b / q
    log.add(mv.sympy_equal(T_base - T_ax, sys_b * (b - 1) / b + mem_b * (h - 1) / h + code_b * (q - 1) / q, "T_base - T_axia = reducoes por componente"))
    db, dh, dq = sp.symbols("db dh dq", positive=True)
    red = (T_base - T_ax).subs({b: 1 + db, h: 1 + dh, q: 1 + dq})
    log.add(mv.sympy_equal(sp.simplify(red - (sys_b * db / (1 + db) + mem_b * dh / (1 + dh) + code_b * dq / (1 + dq))), 0, "T_base - T_axia = sys_b*db/(1+db)+mem_b*dh/(1+dh)+code_b*dq/(1+dq)"))
    log.add(mv.sympy_positive(sys_b * db / (1 + db), "componente syscall da reducao positivo"))
    log.add(mv.sympy_positive(mem_b * dh / (1 + dh), "componente SLAT da reducao positivo"))
    log.add(mv.sympy_positive(code_b * dq / (1 + dq), "componente HVCI da reducao positivo"))
    log.add(mv.sympy_positive(sp.expand(T_ax.subs({b: 4, h: 8, q: 5, sys_b: 24 * sp.Symbol("fb", positive=True), mem_b: 5 * sp.Symbol("fm", positive=True), code_b: sp.Rational(18, 5) * sp.Symbol("fc", positive=True)})), "componentes mitigados permanecem positivos: VBS/HVCI ativos"))

    # Exact scenario.
    S, cs = sp.Integer(80000), sp.Rational(6, 5)
    A, pf, tw = sp.Integer(2000000000), sp.Rational(1, 2000), sp.Integer(40)
    G, cg = sp.Integer(1500), sp.Integer(12)
    sys_base = S * cs / 1000
    mem_base = A * pf * tw / 10 ** 6
    code_base = G * cg / 1000
    tb = sys_base + mem_base + code_base
    ta = sys_base / 4 + mem_base / 8 + code_base / 5
    log.add(mv.sympy_equal(sys_base, 96, "sys_base = 80000*1.2/1000 = 96 ms/s"))
    log.add(mv.sympy_equal(mem_base, 40, "mem_base = 2e9*0.0005*40ns = 40 ms/s"))
    log.add(mv.sympy_equal(code_base, 18, "code_base = 1500*12/1000 = 18 ms/s"))
    log.add(mv.sympy_equal(tb, 154, "T_base = 154 ms/s"))
    log.add(mv.sympy_equal(ta, sp.Rational(163, 5), "T_axia = 163/5 = 32.6 ms/s"))
    log.add(mv.sympy_equal(sys_base / 4, 24, "sys_ax = 24 ms/s"))
    log.add(mv.sympy_equal(mem_base / 8, 5, "mem_ax = 5 ms/s"))
    log.add(mv.sympy_equal(code_base / 5, sp.Rational(18, 5), "code_ax = 3.6 ms/s"))
    log.add(mv.sympy_equal(tb / 10, sp.Rational(77, 5), "pct_base = 15.4%"))
    log.add(mv.sympy_equal(ta / 10, sp.Rational(163, 50), "pct_ax = 3.26%"))
    R = tb / ta
    log.add(mv.sympy_equal(R, sp.Rational(770, 163), "R = 770/163 = 4.723926..."))
    frame_b = 15 * (1 + tb / 1000)
    frame_a = 15 * (1 + ta / 1000)
    log.add(mv.sympy_equal(frame_b, sp.Rational(1731, 100), "frame_base = 17.31 ms"))
    log.add(mv.sympy_equal(frame_a, sp.Rational(15489, 1000), "frame_ax = 15.489 ms"))
    Gf = frame_b / frame_a
    log.add(mv.sympy_equal(Gf, sp.Rational(5770, 5163), "G_f = 5770/5163 = 1.117567..."))
    fps_b = sp.Integer(1000) / frame_b
    fps_a = sp.Integer(1000) / frame_a
    log.add(mv.sympy_equal(fps_b, sp.Rational(100000, 1731), "FPS base = 100000/1731"))
    log.add(mv.sympy_equal(fps_a, sp.Rational(1000000, 15489), "FPS ax = 1000000/15489"))
    log.add(mv.sympy_equal(fps_a / fps_b, sp.Rational(5770, 5163), "ganho de FPS = 5770/5163"))
    limit = sp.Rational(1000, 60)
    log.add(mv.sympy_positive(frame_b - limit, "frame_base > 1000/60 (perde 60 Hz)"))
    log.add(mv.sympy_positive(limit - frame_a, "frame_ax < 1000/60 (cabe em 60 Hz)"))
    log.add(mv.sympy_positive(R - 4, "R > 4"))
    log.add(mv.sympy_positive(sp.Rational(154) - ta * sp.Rational(472, 100), "32.6*4.72 = 153.872 < 154"))
    log.add(mv.sympy_positive(ta, "imposto mitigado ainda positivo (VBS/HVCI ativos)"))

    # Z3: component positivity and scenario bounds.
    s, m, c, bz, hz, qz = z3.Reals("s m c bz hz qz")
    log.add(mv.z3_prove(
        z3.Implies(z3.And(s > 0, m > 0, c > 0, bz > 1, hz > 1, qz > 1),
                   z3.And(s / bz + m / hz + c / qz < s + m + c, s / bz > 0, m / hz > 0, c / qz > 0)),
        "Z3: b,h,q>1 reduzem o imposto e mantem todos os componentes positivos",
    ))
    log.add(mv.z3_prove(
        z3.And(
            z3.RealVal(154) / z3.RealVal(32.6) > z3.RealVal(4.72),
            z3.RealVal(154) / z3.RealVal(32.6) < z3.RealVal(4.73),
            z3.RealVal(1731) / z3.RealVal(100) > z3.RealVal(1000) / z3.RealVal(60),
            z3.RealVal(15489) / z3.RealVal(1000) < z3.RealVal(1000) / z3.RealVal(60),
            z3.RealVal(154) / z3.RealVal(1000) > z3.RealVal(15) / z3.RealVal(100),
            z3.RealVal(32.6) / z3.RealVal(1000) < z3.RealVal(4) / z3.RealVal(100),
        ),
        "Z3: reducao ~4.724x, 15.4% -> 3.26%, 60 Hz atingido",
    ))
    log.add(mv.z3_prove(
        z3.RealVal(17310) / z3.RealVal(15489) == z3.RealVal(5770) / z3.RealVal(5163),
        "Z3: 17.31/15.489 = 5770/5163",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
