#!/usr/bin/env python3
"""B-0068 L2 — symbolic proof (SymPy + Z3): Encerramento por Falta de Memória em Sistemas Móveis (LMK / Jetsam Ceiling)."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0068:L2_symbolic")

    t = sp.Symbol("t", integer=True, nonnegative=True)
    tr = sp.Symbol("t_real", real=True)
    fb = 1800 + sp.Rational(3, 25) * t
    lim = 2048
    tstar = sp.solve(sp.Eq(fb.subs(t, tr), lim), tr)[0]
    log.add(mv.sympy_equal(tstar, sp.Rational(6200, 3), "cruzamento baseline em t*=6200/3 = 2066,666..."))
    log.add(mv.sympy_equal(sp.floor(tstar), 2066, "token seguro maximo = floor(t*) = 2066"))
    log.add(mv.sympy_equal(fb.subs(t, 2066), sp.Rational(51_198, 25), "fb(2066)=2047,92 MiB"))
    log.add(mv.sympy_equal(fb.subs(t, 2067), sp.Rational(51_201, 25), "fb(2067)=2048,04 MiB"))
    log.add(mv.sympy_ge_zero(lim - fb.subs(t, 2066), "2066 cabe no teto"))
    log.add(mv.sympy_positive(fb.subs(t, 2067) - lim, "2067 excede o teto"))
    log.add(mv.sympy_ge_zero(fb.subs(t, 4096) - lim, "4096 excede o teto"))

    fa = 574 + sp.Min(sp.Rational(3, 25) * t, 96)
    log.add(mv.sympy_equal(sp.Rational(3, 25) * 800, 96, "KV satura em t=800 (0,12*800=96)"))
    log.add(mv.sympy_equal(350 + 160 + 64, 574, "base Axia = 574 MiB"))
    log.add(mv.sympy_equal(fa.subs(t, 800), 670, "fa(800)=670 MiB"))
    log.add(mv.sympy_equal(fa.subs(t, 4096), 670, "fa(4096)=670 MiB"))
    log.add(mv.sympy_equal(lim - 670, 1378, "folga = 1378 MiB"))
    log.add(mv.sympy_equal(sp.Rational(670, 2048), sp.Rational(335, 1024), "ocupacao = 335/1024"))
    log.add(mv.sympy_ge_zero(lim - 830, "estresse 830 MiB cabe no teto"))
    log.add(mv.sympy_equal(670 + 160, 830, "estresse = pico + workspace"))

    tz = z3.Int("t")
    fbz = z3.RealVal(1800) + (z3.RealVal(3) / z3.RealVal(25)) * z3.ToReal(tz)
    log.add(mv.z3_prove(z3.Implies(tz >= 2067, fbz > z3.RealVal(2048)), "Z3: baseline t>=2067 excede 2048"))
    log.add(mv.z3_prove(z3.Implies(z3.And(0 <= tz, tz <= 2066), fbz <= z3.RealVal(2048)), "Z3: baseline t<=2066 seguro"))
    faz = z3.If(
        z3.ToReal(tz) <= z3.RealVal(800),
        z3.RealVal(574) + (z3.RealVal(3) / z3.RealVal(25)) * z3.ToReal(tz),
        z3.RealVal(670),
    )
    log.add(mv.z3_prove(
        z3.Implies(z3.And(0 <= tz, tz <= 4096), z3.And(faz >= 574, faz <= 670, faz <= 2048)),
        "Z3: pegada Axia fica em [574, 670] <= 2048 para 0<=t<=4096",
    ))
    log.add(mv.z3_prove(
        z3.And(z3.RealVal(2048) - z3.RealVal(670) == 1378, z3.RealVal(670) / z3.RealVal(2048) == z3.RealVal(335) / z3.RealVal(1024)),
        "Z3: folga e ocupacao exatas",
    ))

    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
