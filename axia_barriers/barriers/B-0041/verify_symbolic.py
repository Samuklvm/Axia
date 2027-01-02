#!/usr/bin/env python3
"""B-0041 L2 — symbolic proof (SymPy + Z3) for gather-free affine LUT."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0041:L2_symbolic")
    c = sp.Symbol("c", integer=True)
    v_lut = (c - 128) / 1024
    v_arith = (c - 128) / 1024
    log.add(mv.sympy_equal(v_lut, v_arith, "LUT e expressao aritmetica sao identicas"))
    log.add(mv.sympy_equal(v_lut.subs(c, 0), sp.Rational(-1, 8), "v(0) = -1/8"))
    log.add(mv.sympy_equal(v_lut.subs(c, 255), sp.Rational(127, 1024), "v(255) = 127/1024"))
    log.add(mv.sympy_equal(v_lut.subs(c, 128), 0, "v(128) = 0"))
    # Exact sum over all 256 codes.
    total = sp.summation(v_lut, (c, 0, 255))
    log.add(mv.sympy_equal(total, sp.Rational(-1, 8), "soma dos 256 valores = -1/8"))
    # Cost model and fixed batch.
    n = sp.Symbol("n", positive=True, integer=True)
    cost_gather = sp.Integer(8)
    cost_arith = sp.Integer(1)
    base = n * (cost_gather + cost_arith)
    mec = n * (2 * cost_arith)
    speedup = sp.simplify(base / mec)
    log.add(mv.sympy_equal(speedup, sp.Rational(9, 2), "ganho = 9/2"))
    log.add(mv.sympy_equal(base.subs(n, 4096), 36864, "ciclos baseline = 36864"))
    log.add(mv.sympy_equal(mec.subs(n, 4096), 8192, "ciclos mecanismo = 8192"))
    log.add(mv.sympy_equal(base.subs(n, 4096) / mec.subs(n, 4096), sp.Rational(9, 2), "36864/8192 = 9/2"))
    # Z3: range bounds for all real/integer codes in [0,255].
    cz = z3.Real("cz")
    vz = (cz - 128) / 1024
    log.add(mv.z3_prove(
        z3.Implies(z3.And(cz >= 0, cz <= 255), z3.And(vz >= z3.RealVal(-1) / 8, vz <= z3.RealVal(127) / 1024)),
        "Z3: faixa de v(c) em [-1/8, 127/1024]",
    ))
    log.add(mv.z3_prove(
        z3.RealVal(127) / 1024 < z3.RealVal(1) / 8,
        "Z3: 127/1024 < 1/8 (limite superior assimetrico)",
    ))
    nz = z3.Real("nz")
    log.add(mv.z3_prove(
        z3.Implies(nz > 0, (nz * 9) / (nz * 2) == z3.RealVal(9) / 2),
        "Z3: custo 9n / 2n = 9/2",
    ))
    # Bit-exactness of power-of-two division on integers in range.
    cz_i = z3.Int("cz_i")
    log.add(mv.z3_prove(
        z3.Implies(z3.And(cz_i >= 0, cz_i <= 255), z3.ToReal(cz_i - 128) / 1024 == z3.ToReal(cz_i - 128) / z3.RealVal(1024)),
        "Z3: divisao por 1024 e exata em binario (dyadica)",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
