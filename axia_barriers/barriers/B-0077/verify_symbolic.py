#!/usr/bin/env python3
"""B-0077 L2 — symbolic proof (SymPy + Z3)."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))

import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0077:L2_symbolic")
    M = 4908534053
    pot35 = 2**35
    log.add(mv.sympy_equal(7 * M, pot35 + 3, "7*M = 2^35 + 3"))
    log.add(mv.sympy_equal(M, sp.floor(sp.Rational(pot35, 7)) + 1, "M = floor(2^35/7)+1"))
    log.add(mv.sympy_equal(sp.Rational(M, pot35) - sp.Rational(1, 7) - sp.Rational(3, 7 * pot35), 0, "M/2^35 = 1/7 + 3/(7*2^35)"))
    q, r = sp.symbols("q r", integer=True, nonnegative=True)
    x = 7 * q + r
    log.add(mv.sympy_equal(sp.expand(x * M - (q * pot35 + (3 * q + r * M))), 0, "x*M = q*2^35 + (3q + rM) para x=7q+r"))
    log.add(mv.sympy_equal(3 * 1428 + 6 * M, 29451208602, "cota maxima 3q+rM = 29451208602"))
    if not (29451208602 < pot35):
        raise mv.VerificationError("cota 3q+rM deveria ser < 2^35")
    log.add({"kind": "exact_inequality", "label": "0 <= 3q+rM <= 29451208602 < 2^35 para x<=9999", "passed": True})
    ok = sum(1 for val in range(10000) if (val * M) // pot35 == val // 7)
    log.add(mv.sympy_equal(ok, 10000, "10000/10000 divisoes exatas"))
    Cs = 40 + 120 + 5
    Ci = 3 + 1 + 1 + 4
    log.add(mv.sympy_equal(Cs, 165, "custo soft = 165"))
    log.add(mv.sympy_equal(Ci, 9, "custo inteiro = 9"))
    log.add(mv.sympy_equal(10000 * Cs, 1650000, "T_base = 1650000"))
    log.add(mv.sympy_equal(10000 * Ci, 90000, "T_Axia = 90000"))
    log.add(mv.sympy_equal(sp.Rational(1650000, 90000), sp.Rational(55, 3), "ganho = 55/3"))
    log.add(mv.sympy_equal(sp.Rational(120, 165), sp.Rational(8, 11), "fracao da divisao = 8/11"))
    log.add(mv.sympy_equal(1650000 - 90000, 1560000, "economia = 1560000"))
    log.add(mv.sympy_equal(sp.simplify((7 * M - 3) / pot35), 1, "(7M-3)/2^35 = 1"))
    qz, rz = z3.Ints("q r")
    log.add(mv.z3_prove(z3.Implies(z3.And(qz >= 0, qz <= 1428, rz >= 0, rz <= 6), z3.And(3 * qz + rz * M >= 0, 3 * qz + rz * M < pot35)), "Z3: 0 <= 3q+rM < 2^35 para q<=1428, r<=6"))
    log.add(mv.z3_prove(z3.And(7 * M == pot35 + 3, 3 * 1428 + 6 * M == 29451208602, 29451208602 < pot35), "Z3: identidade 7M = 2^35+3 e cota"))
    log.add(mv.z3_prove(z3.RealVal(165) / z3.RealVal(9) == z3.RealVal(55) / z3.RealVal(3), "Z3: 165/9 = 55/3"))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
