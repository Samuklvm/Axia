#!/usr/bin/env python3
"""B-0058 L2 — symbolic proof (SymPy + Z3): TBDR tile buffer spill to DRAM."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0058:L2_symbolic")
    T, C, b, W, H, Bd = sp.symbols("T C b W H Bd", positive=True)
    ws = T**2 * b
    b_max = C / T**2
    log.add(mv.sympy_equal(ws - C, T**2 * (b - b_max), "T^2*b - C = T^2*(b - b_max)"))
    log.add(mv.sympy_equal(b_max * T**2, C, "b_max*T^2 = C"))
    log.add(mv.sympy_positive(sp.diff(ws, b), "d(ws)/db = T^2 > 0"))
    log.add(mv.sympy_zero(sp.diff(b_max, b), "b_max independe de b"))

    # Cenario: T=32, C=131072, b=256, W=1920, H=1080, Bd=25e9.
    T0, C0, b0 = sp.Integer(32), sp.Integer(131072), sp.Integer(256)
    vals = {T: T0, C: C0, b: b0}
    bmax0 = sp.simplify(b_max.subs(vals))
    ov0 = sp.simplify((ws - C).subs(vals))
    tx = sp.ceiling(sp.Integer(1920) / T0)
    ty = sp.ceiling(sp.Integer(1080) / T0)
    tiles = sp.simplify(tx * ty)
    spill = sp.simplify(tiles * ov0)
    dram = sp.simplify(2 * spill)
    t_spill = sp.simplify(dram / (sp.Integer(25) * 10**9))
    color = sp.Integer(1920 * 1080 * 4)
    t_color = sp.simplify(color / (sp.Integer(25) * 10**9))
    t_setup = sp.simplify(sp.Integer(4080) * sp.Rational(20, 10**9))
    t_fit = sp.simplify(t_color + t_setup)
    gain = sp.simplify(dram / color)
    log.add(mv.sympy_equal(bmax0, sp.Integer(128), "b_max = 128 B/px"))
    log.add(mv.sympy_equal(ov0, sp.Integer(131072), "overflow = 131.072 B/tile"))
    log.add(mv.sympy_equal(tx, sp.Integer(60), "60 tiles em X"))
    log.add(mv.sympy_equal(ty, sp.Integer(34), "34 tiles em Y"))
    log.add(mv.sympy_equal(tiles, sp.Integer(2040), "2040 tiles"))
    log.add(mv.sympy_equal(spill, sp.Integer(267386880), "spill = 267.386.880 B"))
    log.add(mv.sympy_equal(dram, sp.Integer(534773760), "trafego DRAM = 534.773.760 B"))
    log.add(mv.sympy_equal(t_spill, sp.Rational(534773760, 25 * 10**9), "t_spill = 21.3909504 ms"))
    log.add(mv.sympy_equal(t_color, sp.Rational(8294400, 25 * 10**9), "t_color = 0.331776 ms"))
    log.add(mv.sympy_equal(t_setup, sp.Rational(4080 * 20, 10**9), "t_setup = 0.0816 ms"))
    log.add(mv.sympy_equal(t_fit, sp.Rational(413376, 10**9), "t_fit = 0.413376 ms"))
    log.add(mv.sympy_ge_zero(t_spill - sp.Rational(1, 60), "t_spill > 1/60 s (estoura 60 Hz)"))
    log.add(mv.sympy_ge_zero(sp.Rational(1, 60) - t_fit, "t_fit < 1/60 s (cabe em 60 Hz)"))
    log.add(mv.sympy_ge_zero(gain - 64, "ganho DRAM > 64x"))
    log.add(mv.sympy_ge_zero(sp.Rational(129, 2) - gain, "ganho DRAM < 64.5x"))
    # 2 passes: b/2 = 128 = b_max -> working set = C exato.
    two_pass = sp.simplify((ws / 2).subs(vals))
    log.add(mv.sympy_equal(two_pass, C0, "2 passes: working set = C exatamente"))
    log.add(mv.sympy_equal(sp.ceiling(b0 / bmax0), sp.Integer(2), "passes minimos = 2"))
    # Limite de spill para caber em 1/60 s: spill_max = B/(120).
    spill_max = sp.simplify((sp.Integer(25) * 10**9 / 120))
    log.add(mv.sympy_ge_zero(spill - spill_max, "spill 267.386.880 > teto 208.333.333,3 B"))

    # Z3: equivalencias lineares do limiar de capacidade e passes minimos.
    bz = z3.Real("b")
    log.add(mv.z3_prove(
        (bz <= z3.RealVal(128)) == (z3.RealVal(1024) * bz <= z3.RealVal(131072)),
        "Z3: b <= b_max <==> T^2*b <= C",
    ))
    log.add(mv.z3_prove(
        z3.Implies(bz > z3.RealVal(128), z3.RealVal(1024) * bz - z3.RealVal(131072) > 0),
        "Z3: b > b_max => overflow > 0",
    ))
    log.add(mv.z3_prove(
        z3.RealVal(1024) * z3.RealVal(128) == z3.RealVal(131072),
        "Z3: 2 passes de 128 B/px ocupam exatamente 131072 B",
    ))
    pz = z3.Int("p")
    log.add(mv.z3_prove(
        z3.Implies(z3.And(pz >= 1, pz * 128 >= 256, (pz - 1) * 128 < 256), pz == 2),
        "Z3: 256 B/px exige exatamente 2 passes de 128 B/px",
    ))
    txz = z3.Int("tx")
    log.add(mv.z3_prove(
        z3.Implies(z3.And(txz * 32 >= 1920, (txz - 1) * 32 < 1920), txz == 60),
        "Z3: ceil(1920/32) = 60",
    ))
    log.add(mv.z3_prove(
        z3.RealVal(534773760) / z3.RealVal(25 * 10**9) > z3.RealVal(1) / z3.RealVal(60),
        "Z3: t_spill > 1/60 s",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
