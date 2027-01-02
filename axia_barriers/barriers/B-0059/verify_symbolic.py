#!/usr/bin/env python3
"""B-0059 L2 — symbolic proof (SymPy + Z3): transparency overdraw cliff & early-Z."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0059:L2_symbolic")
    P, R, Bm, b, t_op, Hz, a = sp.symbols("P R Bm b t_op Hz a", positive=True)
    L = sp.Symbol("L", positive=True)
    t_frag = P * L / R
    t_mem = P * L * b / Bm
    # Taxa efetiva de camadas: min(R, Bm/b).
    ratio = sp.simplify(t_frag / t_mem)
    log.add(mv.sympy_equal(ratio, Bm / (R * b), "t_frag/t_mem = Bm/(R*b)"))

    # Cenario 1080p: P=2073600, R=1.2e9, Bm=12.8e9, b=8, t_op=0.004, Hz=60.
    vals = {P: sp.Integer(2073600), R: sp.Integer(12) * 10**8, Bm: sp.Integer(128) * 10**8,
            b: sp.Integer(8), t_op: sp.Rational(4, 1000), Hz: sp.Integer(60)}
    log.add(mv.sympy_equal(sp.simplify((t_frag / t_mem).subs(vals)), sp.Rational(4, 3),
                           "cenario: fragmento e 4/3 da memoria (frag limita)"))
    tf8 = sp.simplify(t_frag.subs(vals).subs(L, 8))
    tm8 = sp.simplify(t_mem.subs(vals).subs(L, 8))
    log.add(mv.sympy_equal(tf8, sp.Rational(13824, 10**6), "t_frag(8) = 13.824 ms"))
    log.add(mv.sympy_equal(tm8, sp.Rational(10368, 10**6), "t_mem(8) = 10.368 ms"))
    budget = sp.Rational(1, 60)
    t8 = sp.simplify(t_op.subs(vals) + tf8)
    t7 = sp.simplify(t_op.subs(vals) + t_frag.subs(vals).subs(L, 7))
    log.add(mv.sympy_equal(t8, sp.Rational(17824, 10**6), "t(8) = 17.824 ms"))
    log.add(mv.sympy_equal(t7, sp.Rational(16096, 10**6), "t(7) = 16.096 ms"))
    log.add(mv.sympy_ge_zero(budget - t7, "t(7) <= 1/60"))
    log.add(mv.sympy_ge_zero(t8 - budget, "t(8) > 1/60 (penhasco)"))
    lmax_real = sp.simplify((budget - t_op.subs(vals)) * (R.subs(vals)) / P.subs(vals))
    log.add(mv.sympy_ge_zero(lmax_real - 7, "L_max real > 7"))
    log.add(mv.sympy_ge_zero(8 - lmax_real, "L_max real < 8"))
    log.add(mv.sympy_equal(sp.floor(lmax_real), sp.Integer(7), "floor(L_max) = 7"))

    # Serie geometrica das camadas visiveis: recorrencia exata.
    x, n = sp.symbols("x n")
    S = (1 - x**n) / (1 - x)
    log.add(mv.sympy_equal(S.subs(n, 1), sp.Integer(1), "S_1 = 1"))
    log.add(mv.sympy_equal(sp.simplify(S.subs(n, n + 1) - S - x**n), 0, "S_{n+1} = S_n + x^n"))
    shaded = sp.simplify(((1 - (1 - a) ** 8) / a).subs(a, sp.Rational(1, 2)))
    trans = sp.simplify(((1 - a) ** 8).subs(a, sp.Rational(1, 2)))
    log.add(mv.sympy_equal(shaded, sp.Rational(255, 128), "L_eff = 255/128 = 1.9921875"))
    log.add(mv.sympy_equal(trans, sp.Rational(1, 256), "transmissividade = 1/256"))
    log.add(mv.sympy_equal(sp.Rational(8, 1) / shaded, sp.Rational(1024, 255), "reducao = 1024/255"))
    t_eff = sp.simplify(t_op.subs(vals) + P.subs(vals) * shaded / R.subs(vals))
    log.add(mv.sympy_equal(t_eff, sp.Rational(2977, 400000), "t_eff = 7.4425 ms"))
    log.add(mv.sympy_ge_zero(budget - t_eff, "t_eff <= 1/60"))
    log.add(mv.sympy_ge_zero(sp.Integer(8) - shaded, "early-Z soma menos que 8"))

    # Z3: limiar inteiro L<=7 no cenario e desigualdades lineares.
    lz = z3.Int("L")
    t_op_z = z3.RealVal(4) / z3.RealVal(1000)
    Pz = z3.RealVal(2073600)
    Rz = z3.RealVal("1.2e9")
    bz = z3.RealVal(8)
    Bmz = z3.RealVal("12.8e9")
    budget_z = z3.RealVal(1) / z3.RealVal(60)
    log.add(mv.z3_prove(
        z3.Implies(z3.And(lz >= 1, lz <= 64),
                   (t_op_z + Pz * z3.ToReal(lz) / Rz <= budget_z) == (lz <= 7)),
        "Z3: t(L)<=1/60 <==> L<=7 (fragmento domina)",
    ))
    log.add(mv.z3_prove(
        z3.Implies(lz >= 1, Pz * z3.ToReal(lz) * bz / Bmz < Pz * z3.ToReal(lz) / Rz),
        "Z3: t_mem < t_frag para todo L>=1 no cenario",
    ))
    log.add(mv.z3_prove(
        z3.Implies(lz == 8, t_op_z + Pz * z3.ToReal(lz) / Rz > budget_z),
        "Z3: L=8 estoura 1/60 s",
    ))
    log.add(mv.z3_prove(
        z3.RealVal(255) / z3.RealVal(128) < z3.RealVal(8),
        "Z3: 255/128 camadas efetivas < 8",
    ))
    log.add(mv.z3_prove(
        t_op_z + Pz * (z3.RealVal(255) / z3.RealVal(128)) / Rz < budget_z,
        "Z3: early-Z L=8 cabe no quadro",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
