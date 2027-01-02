#!/usr/bin/env python3
"""B-0074 L2 — symbolic proof (SymPy + Z3)."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))

import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0074:L2_symbolic")
    beat, freq, a, burst = sp.symbols("b f a B", positive=True)
    cap1 = beat * freq / (a + 1)
    capB = beat * freq * burst / (a + burst)
    log.add(mv.sympy_equal(sp.simplify(capB / cap1 - burst * (a + 1) / (a + burst)), 0, "capB/cap1 = B(a+1)/(a+B)"))
    log.add(mv.sympy_equal(sp.simplify(cap1.subs(a, 1)), beat * freq / 2, "a=1: cap1 = b*f/2"))
    log.add(mv.sympy_equal(sp.simplify(capB.subs({a: 1, burst: 4})), sp.Rational(4, 5) * beat * freq, "a=1,B=4: capB = 4/5 b f"))
    log.add(mv.sympy_equal(sp.simplify(capB.subs(a, 1) / cap1.subs(a, 1)), 2 * burst / (1 + burst), "a=1: razao = 2B/(1+B)"))
    log.add(mv.sympy_positive(sp.diff(capB, burst), "capB cresce com B"))
    vals = {beat: sp.Integer(64), freq: sp.Integer(10**9), a: sp.Integer(1), burst: sp.Integer(4)}
    c1 = sp.simplify(cap1.subs(vals))
    cB = sp.simplify(capB.subs(vals))
    D = sp.Integer(48) * 10**9
    log.add(mv.sympy_equal(c1, sp.Integer(32) * 10**9, "cap1 = 32 GB/s"))
    log.add(mv.sympy_equal(cB, sp.Integer(512) * 10**8, "capB = 51.2 GB/s"))
    log.add(mv.sympy_equal(sp.simplify(D / c1), sp.Rational(3, 2), "utilizacao baseline = 3/2"))
    log.add(mv.sympy_equal(sp.simplify(D / cB), sp.Rational(15, 16), "utilizacao Axia = 15/16"))
    log.add(mv.sympy_equal(sp.simplify(D / beat.subs(vals)), sp.Integer(750) * 10**6, "tx_base = 750e6/s"))
    log.add(mv.sympy_equal(sp.simplify(D / (beat.subs(vals) * 4)), sp.Integer(1875) * 10**5, "tx_axia = 187.5e6/s"))
    log.add(mv.sympy_equal(sp.simplify((D / beat.subs(vals)) / (D / (beat.subs(vals) * 4))), 4, "4x menos transacoes"))
    log.add(mv.sympy_equal(sp.simplify((D - c1) * sp.Rational(1, 1000)), sp.Integer(16) * 10**6, "backlog 16 MB em 1 ms"))
    log.add(mv.sympy_equal(sp.simplify(cB - D), sp.Integer(32) * 10**8, "folga 3.2 GB/s"))
    log.add(mv.sympy_positive(cB - D, "folga positiva"))
    log.add(mv.sympy_positive(D - c1, "excesso baseline positivo"))
    bz, fz, az, dz = z3.Reals("b f a B")
    cap1z = bz * fz / (az + 1)
    capBz = bz * fz * dz / (az + dz)
    log.add(mv.z3_prove(z3.Implies(z3.And(bz > 0, fz > 0, az > 0, dz > 1), capBz > cap1z), "Z3: B>1 => capB > cap1"))
    log.add(mv.z3_prove(z3.Implies(z3.And(bz > 0, fz > 0, az > 0, dz > 0), capBz < bz * fz), "Z3: capB < largura bruta b*f"))
    log.add(mv.z3_prove(z3.And(z3.RealVal(4) * z3.RealVal(64) * z3.RealVal(1000000000) == z3.RealVal(5) * z3.RealVal(51200000000), z3.RealVal(48) * z3.RealVal(1000000000) * z3.RealVal(16) == z3.RealVal(15) * z3.RealVal(51200000000)), "Z3: capacidades e utilizacao 15/16 exatas"))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
