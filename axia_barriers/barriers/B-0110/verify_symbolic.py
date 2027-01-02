#!/usr/bin/env python3
"""B-0110 L2 — symbolic proof (SymPy + Z3) for mediump FP16 precision instability."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0110:L2_symbolic")
    e, x = sp.symbols("e x", real=True)

    # Binary16 format: 10 explicit mantissa bits.
    step_unit = sp.Rational(1, 2**10)
    u = sp.Rational(1, 2**11)
    log.add(mv.sympy_equal(step_unit, sp.Rational(1, 1024), "passo em [1,2) = 2^-10 = 1/1024"))
    log.add(mv.sympy_equal(u, sp.Rational(1, 2048), "erro de arredondamento unitario u = 2^-11"))
    log.add(mv.sympy_equal(sp.Rational(1, 1024) / 2, u, "u = passo/2"))
    # Max finite = (2 - 2^-10) * 2^15.
    max_fp16 = (sp.Integer(2) - sp.Rational(1, 1024)) * sp.Integer(2**15)
    log.add(mv.sympy_equal(max_fp16, sp.Integer(65504), "maior finito FP16 = 65504"))

    # Spacing model: for x = 2^e * m, m in [1,2), spacing = 2^(e-10) = x / m / 1024.
    spacing = sp.Integer(2) ** e / 1024
    log.add(mv.sympy_equal(spacing.subs(e, 12), sp.Integer(4), "passo em 4096 (e=12) = 4 m"))
    log.add(mv.sympy_equal(spacing.subs(e, 13), sp.Integer(8), "passo em 10000 (e=13) = 8 m"))
    log.add(mv.sympy_equal(spacing.subs(e, -2), sp.Rational(1, 4096), "passo em 0,25 (e=-2) = 2^-12 = 1/4096"))
    log.add(mv.sympy_equal(spacing.subs(e, -1), sp.Rational(1, 2048), "passo em 0,5 (e=-1) = 2^-11"))
    # Collapse condition: offset delta=1/4 collapses when delta < spacing/2 (round-to-nearest).
    log.add(mv.sympy_positive(spacing.subs(e, 12) / 2 - sp.Rational(1, 4), "em 4096: 0,25 < passo/2 = 2 -> colapso"))
    log.add(mv.sympy_positive(spacing.subs(e, 13) / 2 - sp.Rational(1, 4), "em 10000: 0,25 < passo/2 = 4 -> colapso"))
    log.add(mv.sympy_positive(spacing.subs(e, 10) / 2 - sp.Rational(1, 4), "em 1024: 0,25 < passo/2 = 0,5 -> colapso"))
    # Local 0.25 is an exact multiple of the local spacing 1/4096 -> no collapse.
    log.add(mv.sympy_equal(sp.Rational(1, 4) / spacing.subs(e, -2), sp.Integer(1024), "0,25 / (1/4096) = 1024 passos exatos"))

    # Spacing ratios world/local.
    ratio4096 = sp.simplify(spacing.subs(e, 12) / spacing.subs(e, -2))
    ratio10k = sp.simplify(spacing.subs(e, 13) / spacing.subs(e, -2))
    log.add(mv.sympy_equal(ratio4096, sp.Integer(16384), "razao de passos 4 / 2^-12 = 16384"))
    log.add(mv.sympy_equal(ratio10k, sp.Integer(32768), "razao de passos 8 / 2^-12 = 32768"))

    # Max absolute error u*x.
    log.add(mv.sympy_equal(u * 4096, sp.Integer(2), "erro maximo em 4096 = 2 m"))
    log.add(mv.sympy_equal(u * sp.Rational(1, 4), sp.Rational(1, 8192), "erro maximo local = 1/8192 = 0,0001220703125"))
    log.add(mv.sympy_equal(sp.simplify((u * 4096) / (u * sp.Rational(1, 4))), sp.Integer(16384), "erro 16384x menor em camera-relative"))

    # Overflow boundary.
    log.add(mv.sympy_positive(sp.Integer(256) ** 2 - max_fp16, "256^2 = 65536 > 65504 (overflow/infinito)"))
    log.add(mv.sympy_equal(sp.Integer(256) ** 2, sp.Integer(65536), "256^2 = 65536"))
    v_lo = sp.Rational(2047, 8)  # 255.875, representavel
    v_hi = sp.Rational(4095, 16)  # 255.9375
    log.add(mv.sympy_equal(v_lo**2, sp.Rational(4190209, 64), "255,875^2 = 4190209/64 = 65472,015625"))
    log.add(mv.sympy_ge_zero(max_fp16 - v_lo**2, "255,875^2 <= 65504 (finito)"))
    log.add(mv.sympy_positive(v_hi**2 - max_fp16, "255,9375^2 = 65504,0039 > 65504 (estoura)"))
    log.add(mv.sympy_equal(v_hi**2, sp.Rational(16769025, 256), "255,9375^2 = 16769025/256"))
    log.add(mv.sympy_equal(v_hi**2 - max_fp16, sp.Rational(1, 256), "margem de 1/256 = 0,00390625 acima do maximo"))

    # Z3: integer/rational boundary checks.
    log.add(mv.z3_prove(
        z3.And(
            256 * 256 == 65536,
            256 * 256 > 65504,
            z3.RealVal(2047 * 2047) / z3.RealVal(64) <= z3.RealVal(65504),
            z3.RealVal(4095 * 4095) / z3.RealVal(256) > z3.RealVal(65504),
            z3.RealVal(65504) == (z3.RealVal(2048) - z3.RealVal(1)) * z3.RealVal(32),
        ),
        "Z3: fronteira de overflow 255,875 finito / 255,9375 e 256 estouram; max=65504",
    ))
    log.add(mv.z3_prove(
        z3.And(
            z3.RealVal(4) / (z3.RealVal(1) / 4096) == 16384,
            z3.RealVal(8) * 4096 == 32768,
            z3.RealVal(65504) / z3.RealVal(32) == 2047,
        ),
        "Z3: razoes 16384/32768 e max_fp16 = 2047*32",
    ))
    # Monotonicity: u*x grows linearly with x.
    log.add(mv.sympy_positive(sp.diff(u * x, x), "d(u*x)/dx = u > 0: erro absoluto cresce com |x|"))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
