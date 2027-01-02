#!/usr/bin/env python3
"""B-0048 L2 — symbolic proof (SymPy + Z3) for the graphics API translation tax."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0048:L2_symbolic")
    N, c_call, c_state, c_batch, T_gpu = sp.symbols("N c_call c_state c_batch T_gpu", positive=True)
    b = sp.Symbol("b", positive=True)
    O_base = N * (c_call + c_state + c_batch)
    O_ax = N * c_call + (N / b) * (c_state + c_batch)
    expected_diff = N * (b - 1) / b * (c_state + c_batch)
    log.add(mv.sympy_equal(O_base - O_ax, expected_diff, "O_base - O_ax = N*(b-1)/b*(c_state+c_batch)"))
    d = sp.Symbol("d", positive=True)
    log.add(mv.sympy_positive(sp.simplify((O_base - O_ax).subs(b, 1 + d)), "imposto estritamente menor para b=1+d > 1"))
    log.add(mv.sympy_equal(sp.simplify(O_ax / O_base), (b * c_call + c_state + c_batch) / (b * (c_call + c_state + c_batch)), "razao O_ax/O_base"))
    T_base = T_gpu + O_base / 1000
    T_ax = T_gpu + O_ax / 1000
    log.add(mv.sympy_equal(sp.simplify(T_base - T_ax - (O_base - O_ax) / 1000), 0, "T_base - T_ax = (O_base-O_ax)/1000"))
    log.add(mv.sympy_equal(sp.simplify(O_ax.subs(b, 1 + d) - O_base), sp.simplify(-expected_diff.subs(b, 1 + d)), "identidade do ganho"))

    # Exact scenario values.
    vals = {N: sp.Integer(2000), c_call: sp.Rational(4, 5), c_state: sp.Rational(6, 5), c_batch: sp.Rational(1, 2), b: sp.Integer(8), T_gpu: sp.Integer(12)}
    o_base = sp.simplify(O_base.subs(vals))
    o_ax = sp.simplify(O_ax.subs(vals))
    log.add(mv.sympy_equal(o_base, sp.Integer(5000), "O_base = 5000 us"))
    log.add(mv.sympy_equal(o_ax, sp.Integer(2025), "O_ax = 2025 us"))
    t_base = sp.simplify(T_base.subs(vals))
    t_ax = sp.simplify(T_ax.subs(vals))
    log.add(mv.sympy_equal(t_base, sp.Integer(17), "T_base = 17 ms"))
    log.add(mv.sympy_equal(t_ax, sp.Rational(561, 40), "T_ax = 561/40 = 14.025 ms"))
    log.add(mv.sympy_equal(t_base / t_ax, sp.Rational(40, 33), "ganho de quadro = 40/33"))
    log.add(mv.sympy_equal(o_base / o_ax, sp.Rational(200, 81), "reducao do imposto = 200/81"))
    fps_base = sp.Integer(1000) / t_base
    fps_ax = sp.Integer(1000) / t_ax
    log.add(mv.sympy_equal(fps_ax / fps_base, sp.Rational(40, 33), "ganho de FPS = 40/33"))
    limite = sp.Rational(1000, 60)
    log.add(mv.sympy_positive(t_base - limite, "T_base > 1000/60 (baseline perde 60 Hz)"))
    log.add(mv.sympy_positive(limite - t_ax, "T_ax < 1000/60 (mecanismo cabe em 60 Hz)"))
    log.add(mv.sympy_equal(sp.Rational(64) * sp.Rational(19, 2), sp.Integer(608), "hitch base = 64*9.5 = 608 ms"))
    log.add(mv.sympy_equal(sp.Rational(64, 8) * sp.Rational(19, 2), sp.Integer(76), "hitch cache = 8*9.5 = 76 ms"))
    log.add(mv.sympy_equal(sp.Integer(608) / sp.Integer(76), sp.Integer(8), "cache de pipelines 8x"))

    # Z3: linear real arithmetic for the batching gain (fixed b=8), plus exact scenario.
    Nz, cc, cs, cb, tg = z3.Reals("Nz cc cs cb tg")
    bz = z3.RealVal(8)
    o_base_z = Nz * (cc + cs + cb)
    o_ax_z = Nz * cc + (Nz / bz) * (cs + cb)
    log.add(mv.z3_prove(
        z3.Implies(z3.And(Nz > 0, cc > 0, cs > 0, cb > 0), o_ax_z < o_base_z),
        "Z3: para N>0 e custos positivos, O_ax(b=8) < O_base",
    ))
    t_base_z = tg + o_base_z / 1000
    t_ax_z = tg + o_ax_z / 1000
    log.add(mv.z3_prove(
        z3.Implies(z3.And(Nz > 0, cc > 0, cs > 0, cb > 0, tg >= 0), t_ax_z < t_base_z),
        "Z3: T_ax < T_base para qualquer T_gpu >= 0",
    ))
    log.add(mv.z3_prove(
        z3.And(
            z3.RealVal(17) / z3.RealVal(14025) * z3.RealVal(1000) > z3.RealVal(1),
            z3.RealVal(40) / z3.RealVal(33) > z3.RealVal(1),
            z3.RealVal(200) / z3.RealVal(81) > z3.RealVal(2),
            z3.RealVal(17) * z3.RealVal(60) > z3.RealVal(1000),
            z3.RealVal(14025) / z3.RealVal(1000) * z3.RealVal(60) < z3.RealVal(1000),
        ),
        "Z3: cenario 17 ms perde 60 Hz; 14.025 ms cabe; ganhos 40/33 e 200/81 > 2",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
