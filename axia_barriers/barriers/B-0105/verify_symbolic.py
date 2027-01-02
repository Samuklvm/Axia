#!/usr/bin/env python3
"""B-0105 L2 — symbolic proof (SymPy + Z3) for volumetric particle fill-rate collapse."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0105:L2_symbolic")
    d = sp.Symbol("d", positive=True)
    r, H, N, R, FPS = sp.symbols("r H N R FPS", positive=True)

    # Projected billboard area and fragment count (square quads, 60 deg FOV => tan=1/sqrt(3)).
    side = r * H * sp.sqrt(3) / d
    area = sp.simplify(side**2)
    log.add(mv.sympy_equal(area, 3 * r**2 * H**2 / d**2, "area(d) = 3 r^2 H^2 / d^2"))
    F = N * area
    log.add(mv.sympy_equal(F, 3 * N * r**2 * H**2 / d**2, "F(d) = 3 N r^2 H^2 / d^2 (lei do inverso do quadrado)"))
    log.add(mv.sympy_equal(F * d**2, 3 * N * r**2 * H**2, "F(d)*d^2 constante"))
    log.add(mv.sympy_positive(-sp.diff(F, d), "dF/dd = -2C/d^3 < 0: aproximar a camera aumenta fragmentos"))
    lim_val = sp.limit(F, d, 0, dir="+")
    if lim_val != sp.oo:
        raise mv.VerificationError(f"limite deveria ser +oo, obteve {lim_val}")
    log.add({"kind": "analytic_step", "label": "lim d->0+ F(d) = +oo (colapso de fill-rate)",
             "expression": "limit(3*N*r^2*H^2/d^2, d->0+) = oo", "passed": True})

    # Scenario numbers: r=1/16, H=1080, N=2000, d=1/2, R=2e9, FPS=60.
    vals = {r: sp.Rational(1, 16), H: sp.Integer(1080), N: sp.Integer(2000), R: sp.Integer(2) * 10**9, FPS: sp.Integer(60)}
    C = sp.simplify((3 * N * r**2 * H**2).subs(vals))
    log.add(mv.sympy_equal(C, sp.Integer(27337500), "C = 27.337.500 px*m^2"))
    log.add(mv.sympy_equal(F.subs(vals).subs(d, sp.Rational(1, 2)), sp.Integer(109350000), "F(0.5) = 109.350.000"))
    budget = sp.simplify((R / FPS).subs(vals))
    log.add(mv.sympy_equal(budget, sp.Rational(100000000, 3), "orcamento = 100.000.000/3 fragmentos"))
    log.add(mv.sympy_positive(F.subs(vals).subs(d, sp.Rational(1, 2)) - budget, "F(0.5) > orcamento"))
    log.add(mv.sympy_equal(F.subs(vals).subs(d, sp.Integer(1)), sp.Integer(27337500), "F(1) = 27.337.500"))
    log.add(mv.sympy_positive(budget - F.subs(vals).subs(d, sp.Integer(1)), "F(1) < orcamento"))

    # Critical distance d*: F(d*) = budget => d*^2 = C / budget.
    dstar2 = sp.simplify((C / budget))
    log.add(mv.sympy_equal(dstar2, sp.Rational(6561, 8000), "d*^2 = 6561/8000 = 0.820125"))
    log.add(mv.sympy_equal(sp.sqrt(dstar2), sp.Rational(81, 200) * sp.sqrt(5), "d* = 81*sqrt(5)/200"))
    log.add(mv.sympy_positive(dstar2 - sp.Rational(905, 1000) ** 2, "d* > 0.905"))
    log.add(mv.sympy_positive(sp.Rational(906, 1000) ** 2 - dstar2, "d* < 0.906"))

    # Clamp at Lmax=128 px: area <= 16384; N*16384 = 32.768.000 < budget.
    Lmax = sp.Integer(128)
    Fmax = sp.simplify((N * Lmax**2).subs(vals))
    log.add(mv.sympy_equal(Fmax, sp.Integer(32768000), "F_clamp_max = 2000*128^2 = 32.768.000"))
    log.add(mv.sympy_positive(budget - Fmax, "F_clamp_max < orcamento (margem 566.666,67)"))
    log.add(mv.sympy_equal(sp.simplify(Fmax * vals[FPS]), sp.Integer(1966080000), "F_clamp*60 = 1.966.080.000 < R = 2e9"))
    tempo_clamp = sp.simplify(Fmax / (vals[R]))
    log.add(mv.sympy_equal(tempo_clamp, sp.Rational(16384, 1000000), "tempo clamp = 16.384 ms"))
    log.add(mv.sympy_ge_zero(sp.Rational(1, 60) - tempo_clamp, "16.384 ms <= 16.667 ms (60 fps)"))
    log.add(mv.sympy_equal(sp.simplify(1 / tempo_clamp), sp.Rational(9765625, 160000), "fps clamp = 61.03515625"))

    # Engagement distance d_c: side(d_c) = 128.
    dc = sp.simplify((r * H * sp.sqrt(3) / Lmax).subs(vals))
    log.add(mv.sympy_equal(dc, sp.Rational(135, 256) * sp.sqrt(3), "d_c = 135*sqrt(3)/256"))
    log.add(mv.sympy_positive(dc - sp.sqrt(dstar2), "d* < d_c (colapso antes do clamp engajar)"))
    log.add(mv.sympy_positive(dc - sp.Rational(913, 1000), "d_c > 0.913"))
    log.add(mv.sympy_positive(sp.Rational(914, 1000) - dc, "d_c < 0.914"))

    # Gain at d=1/2 and overdraw.
    Flim = Fmax
    gain = sp.simplify(F.subs(vals).subs(d, sp.Rational(1, 2)) / Flim)
    log.add(mv.sympy_equal(gain, sp.Rational(54675, 16384), "ganho(0.5) = 54675/16384 = 3.33709716796875"))
    overdraw = sp.simplify(F.subs(vals).subs(d, sp.Rational(1, 2)) / (1920 * 1080))
    log.add(mv.sympy_equal(overdraw, sp.Rational(3375, 64), "overdraw(0.5) = 3375/64 = 52.734375"))
    gain025 = sp.simplify(F.subs(vals).subs(d, sp.Rational(1, 4)) / Flim)
    log.add(mv.sympy_equal(gain025, 4 * gain, "ganho(0.25) = 4*ganho(0.5) = 13.348388671875"))

    # Z3: exact integer inequalities for budget, clamp and boundary.
    log.add(mv.z3_prove(
        z3.And(
            z3.RealVal(2000) * z3.RealVal(128) * z3.RealVal(128) * z3.RealVal(60) < z3.RealVal(2000000000),
            z3.RealVal(109350000) * z3.RealVal(60) > z3.RealVal(2000000000),
            z3.RealVal(27337500) * z3.RealVal(60) < z3.RealVal(2000000000),
            z3.RealVal(16384) * z3.RealVal(60) < z3.RealVal(1000000),
        ),
        "Z3: clamp 32.768M cabe em R/60; baseline 109.35M excede; d=1 cabe; 16.384ms < 1/60s",
    ))
    dz = z3.Real("dz")
    log.add(mv.z3_prove(
        z3.Implies(dz > 0, z3.RealVal(27337500) / (dz * dz) > 0),
        "Z3: F(d) positiva para todo d>0",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
