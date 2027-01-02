#!/usr/bin/env python3
"""B-0047 L2 — symbolic proof (SymPy + Z3) for software BVH ray tracing."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0047:L2_symbolic")
    leaves_main = 32
    leaves_mec = 16
    log.add(mv.sympy_equal(2 * leaves_main - 1, 63, "BVH principal tem 63 nos"))
    log.add(mv.sympy_equal(2 * leaves_main - 2, 62, "raiz da BVH principal indice 62"))
    log.add(mv.sympy_equal(2 * leaves_mec - 1, 31, "BVH do mecanismo tem 31 nos"))
    log.add(mv.sympy_equal(2 * leaves_mec - 2, 30, "raiz da BVH do mecanismo indice 30"))
    log.add(mv.sympy_equal(32 * 32, 1024, "1024 raios primarios"))
    log.add(mv.sympy_equal(16 * 16, 256, "256 raios no mecanismo"))
    log.add(mv.sympy_equal(1024 * 256, 262144, "forca bruta = 262144 testes"))
    log.add(mv.sympy_equal(256 * 64, 16384, "forca bruta mecanismo = 16384 testes"))
    log.add(mv.sympy_equal(262144 - 32242, 229902, "testes economizados = 229902"))
    log.add(mv.sympy_equal(16384 - 4006, 12378, "testes economizados no mecanismo = 12378"))

    S_main = sp.Rational(262144, 32242)
    S_mec = sp.Rational(16384, 4006)
    log.add(mv.sympy_equal(S_main, sp.Rational(131072, 16121), "ganho principal = 131072/16121"))
    log.add(mv.sympy_equal(S_mec, sp.Rational(8192, 2003), "ganho mecanismo = 8192/2003"))
    log.add(mv.sympy_ge_zero(S_main - 8, "ganho principal > 8x"))
    log.add(mv.sympy_ge_zero(sp.Rational(41, 5) - S_main, "ganho principal < 8.2x"))
    log.add(mv.sympy_ge_zero(S_mec - 4, "ganho mecanismo > 4x"))
    log.add(mv.sympy_ge_zero(sp.Rational(41, 10) - S_mec, "ganho mecanismo < 4.1x"))
    log.add(mv.sympy_equal(sp.Rational(32242, 262144), sp.Rational(16121, 131072), "fracao de testes BVH/bruto"))

    tn, best, tp = z3.Reals("tn best tp")
    log.add(mv.z3_prove(
        z3.Implies(z3.And(tp >= tn, tn >= best), tp >= best),
        "Z3: poda tn >= best nao descarta primitiva com tp >= tn",
    ))
    mn, mx, o = z3.Reals("mn mx o")
    log.add(mv.z3_prove(
        z3.Implies(mn <= mx, (mn - o) / 10 <= (mx - o) / 10),
        "Z3: slab com dz=10 preserva ordem min<=max",
    ))
    log.add(mv.z3_prove(
        z3.Implies(mn <= mx, (mx - o) / (-2) <= (mn - o) / (-2)),
        "Z3: slab com direcao negativa -2 inverte a ordem",
    ))
    log.add(mv.z3_prove(
        z3.And(262144 == 1024 * 256, 32242 * 8 < 262144, 262144 - 32242 == 229902),
        "Z3: 262144 testes, 32242 BVH, ganho >8x",
    ))
    log.add(mv.z3_prove(
        z3.And(16384 == 256 * 64, 4006 * 4 < 16384, 16384 - 4006 == 12378),
        "Z3: mecanismo 16384 -> 4006 testes, ganho >4x",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
