#!/usr/bin/env python3
"""B-0116 L2 — symbolic proof (SymPy + Z3) for mobile compute shader stack depth."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0116:L2_symbolic")
    D = sp.Symbol("D", positive=True, integer=True)
    k = sp.Symbol("k", positive=True, integer=True)
    S = D * (D + 1) / 2
    log.add(mv.sympy_equal(S - sp.summation(k, (k, 1, D)), 0, "S(D)=D(D+1)/2"))
    log.add(mv.sympy_equal(S.subs(D, 64), 2080, "S(64) = 2080"))
    log.add(mv.sympy_equal(S.subs(D, 8), 36, "S(8) = 36 (limite hardware)"))
    log.add(mv.sympy_equal(sp.summation(k, (k, 1, 64)), 2080, "soma explicita 1..64 = 2080"))
    log.add(mv.sympy_equal(S.subs(D, 65), 2145, "S(65) = 2145"))

    # Memory and capacity exact values.
    T, F, L = sp.Integer(32), sp.Integer(16), sp.Integer(32768)
    per_thread = L / T
    log.add(mv.sympy_equal(per_thread, 1024, "1024 B por invocacao"))
    log.add(mv.sympy_equal(L / (T * F), 64, "capacidade exata = 64 frames"))
    log.add(mv.sympy_equal(64 * T * F, 32768, "64 frames * 32 * 16 B = 32768 B"))
    log.add(mv.sympy_equal(65 * T * F, 33280, "65 frames * 32 * 16 B = 33280 B"))
    log.add(mv.sympy_equal(65 * T * F - L, 512, "excesso de 1 frame = 32*16 = 512 B"))
    log.add(mv.sympy_equal(sp.Rational(64, 8), 8, "razao de profundidade = 8x"))
    log.add(mv.sympy_equal(32 * S.subs(D, 64), 66560, "32 invocacoes * 2080 = 66560 adicoes"))
    log.add(mv.sympy_equal(4 * 4, 16, "4 palavras * 4 B = 16 B por frame"))
    log.add(mv.sympy_positive(L - 64 * T * F + 1, "64 cabe (e sobra 1 B de folga formal)"))
    log.add(mv.sympy_positive(65 * T * F - L, "65 nao cabe"))

    # Z3: integer capacity boundary and closed form.
    dz, tz, fz = z3.Ints("dz tz fz")
    log.add(mv.z3_prove(
        z3.Implies(z3.And(dz >= 1, dz <= 64, tz == 32, fz == 16), dz * tz * fz <= 32768),
        "Z3: qualquer D<=64 cabe em 32768 B",
    ))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(tz == 32, fz == 16), z3.Not(65 * tz * fz <= 32768)),
        "Z3: D=65 excede 32768 B",
    ))
    log.add(mv.z3_prove(z3.RealVal(32768) == z3.RealVal(64) * 32 * 16, "Z3: 32768 = 64*32*16"))
    log.add(mv.z3_prove(z3.RealVal(33280) == z3.RealVal(65) * 32 * 16, "Z3: 33280 = 65*32*16"))
    log.add(mv.z3_prove(z3.RealVal(64) * 65 / 2 == 2080, "Z3: S(64) = 2080"))
    log.add(mv.z3_prove(z3.RealVal(2080) * 32 == 66560, "Z3: total = 66560"))
    log.add(mv.z3_prove(z3.RealVal(64) / 8 == 8, "Z3: 64/8 = 8"))
    # Z3: 65*$frames cannot fit whenever capacity is exactly 64.
    log.add(mv.z3_prove(
        z3.Implies(z3.And(tz > 0, fz > 0, 64 * tz * fz == 32768), 65 * tz * fz > 32768),
        "Z3: se 64 frames enchem L entao 65 nao cabem",
    ))
    # Z3: chain sum strictly increasing.
    log.add(mv.z3_prove(
        z3.Implies(z3.And(dz >= 1), (dz + 1) * (dz + 2) / 2 > dz * (dz + 1) / 2),
        "Z3: S(D) estritamente crescente",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
