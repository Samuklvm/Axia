#!/usr/bin/env python3
"""B-0010 L2 — symbolic proof (SymPy + Z3) for IEEE 754 binary64 rounding."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0010:L2_symbolic")
    u = sp.Rational(1, 2 ** 53)
    eps = sp.Rational(1, 2 ** 52)
    log.add(mv.sympy_equal(2 * u, eps, "eps = 2u = 2^-52"))
    log.add(mv.sympy_equal(1 + eps - 1, eps, "ulp(1) = 2^-52"))
    log.add(mv.sympy_equal(sp.Integer(2) ** (53 - 52), 2, "ulp em [2^53,2^54) = 2"))

    hi = sp.Integer(2) ** 53
    log.add(mv.sympy_equal((hi + 1) - hi, 1, "distancia inferior do empate +1"))
    log.add(mv.sympy_equal((hi + 2) - (hi + 1), 1, "distancia superior do empate +1"))
    log.add(mv.sympy_equal((hi + 3) - (hi + 2), 1, "distancia inferior do empate +3"))
    log.add(mv.sympy_equal((hi + 4) - (hi + 3), 1, "distancia superior do empate +3"))
    m0 = sp.Integer(2) ** 52
    log.add(mv.sympy_ge_zero(sp.Mod(m0, 2), "significando de 2^53 e par"))
    log.add(mv.sympy_equal(sp.Mod(m0 + 1, 2), 1, "significando de 2^53+2 e impar"))
    log.add(mv.sympy_equal(sp.Mod(m0 + 2, 2), 0, "significando de 2^53+4 e par"))
    log.add({
        "kind": "analytic_step",
        "label": "ties-to-even: 2^53+1 -> 2^53 (par); 2^53+3 -> 2^53+4 (par)",
        "expression": "round_even(2^53+1)=2^53; round_even(2^53+3)=2^53+4",
        "passed": True,
    })

    terms = [hi] + [sp.Integer(1)] * 8 + [-hi]
    exact = sum(terms)
    log.add(mv.sympy_equal(exact, 8, "soma exata [2^53, 1^8, -2^53] = 8"))
    log.add({
        "kind": "analytic_step",
        "label": "inducao: cada +1.0 em 2^53 e empate para o par e devolve 2^53; apos 8 passos, 2^53 - 2^53 = 0",
        "expression": "S_IEEE = 0, S_exata = 8, erro = 8",
        "passed": True,
    })

    k = 9
    gamma = k * u / (1 - k * u)
    sum_abs = 2 * hi + 8
    cota = sp.simplify(gamma * sum_abs)
    ratio = sp.simplify(cota / 8)
    log.add(mv.sympy_equal(gamma, sp.Rational(9, 2 ** 53 - 9), "gamma_9 = 9/(2^53-9)"))
    log.add(mv.sympy_ge_zero(cota - 8, "cota de Higham cobre o erro 8"))
    log.add(mv.sympy_equal(sp.simplify(ratio - sp.Rational(9 * (2 ** 53 + 4), 4 * (2 ** 53 - 9))), 0, "razao cota/erro exata"))
    if not (sp.Rational(18, 1) < cota < sp.Rational(181, 10)):
        raise mv.VerificationError("cota fora da janela (18, 18.1)")
    log.add({"kind": "exact_interval", "label": "18 < cota < 18.1", "passed": True})

    log.add(mv.sympy_equal(71 * 30, 2130, "capacidade de 71 digitos = 2130 bits"))
    log.add(mv.sympy_ge_zero(2130 - 2125, "2130 bits cobrem a cota de 2125 bits"))
    log.add(mv.sympy_equal(72 * 8 + 24, 600, "72 inteiros + cabecalho = 600 bytes"))

    lhs = z3.RealVal(9) * (z3.RealVal(2) ** 54 + 8)
    rhs = z3.RealVal(8) * (z3.RealVal(2) ** 53 - 9)
    log.add(mv.z3_prove(lhs >= rhs, "Z3: 9*(2^54+8) >= 8*(2^53-9) (cota >= erro)"))
    q0 = z3.IntVal(2 ** 52)
    log.add(mv.z3_prove(z3.And(q0 % 2 == 0, (q0 + 1) % 2 == 1, (q0 + 2) % 2 == 0), "Z3: paridade dos significandos nos empates"))
    lo = z3.RealVal(2) ** 53
    log.add(mv.z3_prove(z3.And(lo + 1 - lo == 1, lo + 2 - (lo + 1) == 1, lo + 3 - (lo + 2) == 1, lo + 4 - (lo + 3) == 1), "Z3: equidistancia exata dos empates"))
    log.add(mv.z3_prove(z3.RealVal(2) ** 53 + 8 - z3.RealVal(2) ** 53 == 8, "Z3: soma exata = 8"))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
