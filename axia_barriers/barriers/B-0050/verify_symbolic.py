#!/usr/bin/env python3
"""B-0050 L2 — symbolic proof (SymPy + Z3) for Android emulator virtualization + GL->Vulkan tax."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0050:L2_symbolic")
    N, E, td0, td1, te, c0, c1, tg = sp.symbols("N E td0 td1 te c0 c1 tg", positive=True)
    f = sp.Integer(5)
    Ob = (N * td0 + E * te) / 1000 + c0
    Oa = (N * td1 + E / f * te) / 1000 + c1
    log.add(mv.sympy_equal(Ob - Oa, (N * (td0 - td1) + E * (1 - 1 / f) * te) / 1000 + (c0 - c1), "O_base - O_axia = reducoes de draw, exits e copia"))
    d = sp.Symbol("d", positive=True)
    red = (N * (td0 - td1) + E * (1 - 1 / f) * te) / 1000 + (c0 - c1)
    log.add(mv.sympy_positive(sp.expand(red.subs({td0: td1 + d, c0: c1 + d})), "reducao positiva quando td0>td1 e c0>c1"))
    log.add(mv.sympy_equal(sp.simplify(Ob - Oa - ((N * (td0 - td1) + 4 * E * te / 5) / 1000 + c0 - c1)), 0, "identidade com 4/5 dos exits"))
    log.add(mv.sympy_equal((tg + Ob) - (tg + Oa), Ob - Oa, "T_base - T_axia = O_base - O_axia"))

    # Exact scenario values.
    vals = {N: sp.Integer(800), E: sp.Integer(40), td0: sp.Rational(5, 2), td1: sp.Rational(7, 5), te: sp.Integer(18), c0: sp.Rational(9, 5), c1: sp.Rational(1, 10), tg: sp.Rational(25, 2)}
    Ob_v = sp.simplify(Ob.subs(vals))
    Oa_v = sp.simplify(Oa.subs(vals))
    log.add(mv.sympy_equal(Ob_v, sp.Rational(113, 25), "O_base = 113/25 = 4.52 ms"))
    log.add(mv.sympy_equal(Oa_v, sp.Rational(341, 250), "O_axia = 341/250 = 1.364 ms"))
    Tb = sp.simplify((tg + Ob).subs(vals))
    Ta = sp.simplify((tg + Oa).subs(vals))
    log.add(mv.sympy_equal(Tb, sp.Rational(851, 50), "T_base = 851/50 = 17.02 ms"))
    log.add(mv.sympy_equal(Ta, sp.Rational(1733, 125), "T_axia = 1733/125 = 13.864 ms"))
    log.add(mv.sympy_equal(Tb / Ta, sp.Rational(4255, 3466), "ganho de quadro = 4255/3466"))
    log.add(mv.sympy_equal(Ob_v / Oa_v, sp.Rational(1130, 341), "reducao de overhead = 1130/341"))
    log.add(mv.sympy_equal(sp.Rational(9, 5) / sp.Rational(1, 10), sp.Integer(18), "reducao de copia = 18x"))
    log.add(mv.sympy_equal(sp.Integer(40) / sp.Integer(8), sp.Integer(5), "exits 40 -> 8 = 5x"))
    fps_b = sp.Integer(1000) / Tb
    fps_a = sp.Integer(1000) / Ta
    log.add(mv.sympy_equal(fps_a / fps_b, sp.Rational(4255, 3466), "ganho de FPS = 4255/3466"))
    limit = sp.Rational(1000, 60)
    log.add(mv.sympy_positive(Tb - limit, "T_base > 1000/60 (perde 60 Hz)"))
    log.add(mv.sympy_positive(limit - Ta, "T_axia < 1000/60 (cabe em 60 Hz)"))
    log.add(mv.sympy_equal(sp.Rational(25, 2) + sp.Rational(113, 25), Tb, "12.5 + 4.52 = 17.02"))
    log.add(mv.sympy_equal(sp.Rational(25, 2) + sp.Rational(341, 250), Ta, "12.5 + 1.364 = 13.864"))

    # Z3: linear real arithmetic for reduction; exact scenario budget.
    Nz, Ez, t0, t1, tez, cz0, cz1, tgz = z3.Reals("Nz Ez t0 t1 tez cz0 cz1 tgz")
    obz = (Nz * t0 + Ez * tez) / 1000 + cz0
    oaz = (Nz * t1 + (Ez / 5) * tez) / 1000 + cz1
    log.add(mv.z3_prove(
        z3.Implies(z3.And(Nz > 0, Ez > 0, t0 > t1, t1 > 0, tez > 0, cz0 > cz1, cz1 >= 0), oaz < obz),
        "Z3: O_axia < O_base se t_draw e copia caem e exits sao 5:1",
    ))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(Nz > 0, Ez > 0, t0 > t1, t1 > 0, tez > 0, cz0 > cz1, cz1 >= 0, tgz >= 0), tgz + oaz < tgz + obz),
        "Z3: T_axia < T_base para qualquer GPU >= 0",
    ))
    log.add(mv.z3_prove(
        z3.And(
            z3.RealVal(851) / z3.RealVal(50) > z3.RealVal(50) / z3.RealVal(3),
            z3.RealVal(1733) / z3.RealVal(125) < z3.RealVal(50) / z3.RealVal(3),
            z3.RealVal(4255) / z3.RealVal(3466) > z3.RealVal(1),
            z3.RealVal(1130) / z3.RealVal(341) > z3.RealVal(3),
        ),
        "Z3: 17.02 ms perde 60 Hz, 13.864 ms cabe; ganhos 4255/3466 > 1 e 1130/341 > 3",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
