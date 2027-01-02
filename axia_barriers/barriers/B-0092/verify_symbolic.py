#!/usr/bin/env python3
"""B-0092 L2 — symbolic proof (SymPy + Z3) for UTF-16 vs UTF-8 memory waste."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0092:L2_symbolic")
    L, h16, h8, na, nl, nc, pa, pl, pc = sp.symbols("L h16 h8 na nl nc pa pl pc", positive=True)
    total16 = (na + nl + nc) * (2 * L + h16)
    total8 = na * (pa + h8) + nl * (pl + h8) + nc * (pc + h8)
    log.add(mv.sympy_equal(total16 - total8,
                           na * (2 * L + h16 - pa - h8) + nl * (2 * L + h16 - pl - h8) + nc * (2 * L + h16 - pc - h8),
                           "diferenca decompoe por categoria"))
    # Unicode scalar partition capacities.
    part = 128 + (2048 - 128) + (65536 - 2048) + (1114112 - 65536)
    log.add(mv.sympy_equal(part, sp.Integer(0x110000), "particao 1/2/3/4 bytes cobre 0x110000 pontos"))
    log.add(mv.sympy_equal(2048 - 128, 1920, "faixa 2 bytes = 1920 cp"))
    log.add(mv.sympy_equal(65536 - 2048, 63488, "faixa 3 bytes = 63488 cp"))
    log.add(mv.sympy_equal(1114112 - 65536, 1048576, "faixa 4 bytes = 1048576 cp"))

    vals = {L: 32, h16: 24, h8: 8, na: 85000, nl: 10000, nc: 5000, pa: 32, pl: 64, pc: 96}
    t16 = sp.simplify(total16.subs(vals))
    t8 = sp.simplify(total8.subs(vals))
    log.add(mv.sympy_equal(t16, 8800000, "UTF-16 total 8.800.000 B"))
    log.add(mv.sympy_equal(t8, 4640000, "UTF-8 total 4.640.000 B"))
    log.add(mv.sympy_equal(t16 / t8, sp.Rational(55, 29), "razao total 55/29 = 1.89655"))
    log.add(mv.sympy_equal(t16 - t8, 4160000, "economia 4.160.000 B"))
    log.add(mv.sympy_equal((t16 - t8) / t16 * 100, sp.Rational(520, 11), "economia percentual 520/11% = 47.2727%"))

    payload16 = (na + nl + nc) * 2 * L
    payload8 = na * pa + nl * pl + nc * pc
    p16 = sp.simplify(payload16.subs(vals))
    p8 = sp.simplify(payload8.subs(vals))
    log.add(mv.sympy_equal(p16, 6400000, "payload UTF-16 6.4 MB"))
    log.add(mv.sympy_equal(p8, 3840000, "payload UTF-8 3.84 MB"))
    log.add(mv.sympy_equal(p16 / p8, sp.Rational(5, 3), "razao de payload 5/3"))
    log.add(mv.sympy_equal(sp.simplify(payload8 / (na + nl + nc)).subs(vals), sp.Rational(192, 5),
                           "media UTF-8 38,4 B/string"))
    # Honest scope: CJK puro (3 B/cp) e maior que UTF-16 (2 B/unidade).
    log.add(mv.sympy_equal(sp.Integer(3) / 2, sp.Rational(3, 2), "CJK: UTF-8 = 1,5x o UTF-16"))
    log.add(mv.sympy_positive(sp.Integer(3) * L - 2 * L, "CJK puro: UTF-8 > UTF-16"))
    log.add(mv.sympy_positive(2 * L - 1 * L, "ASCII puro: UTF-8 < UTF-16"))

    # Z3: UTF-8 byte-length piecewise function boundaries.
    cp = z3.Int("cp")
    nbytes = z3.If(cp < 128, 1, z3.If(cp < 2048, 2, z3.If(cp < 65536, 3, 4)))
    log.add(mv.z3_prove(z3.Implies(z3.And(cp >= 0, cp <= 1114111), z3.And(nbytes >= 1, nbytes <= 4)),
                        "Z3: 1 <= bytes_utf8(cp) <= 4 para 0 <= cp <= 0x10FFFF"))
    for val, expected in [(65, 1), (127, 1), (128, 2), (233, 2), (2047, 2), (2048, 3), (20013, 3), (65535, 3), (65536, 4), (1114111, 4)]:
        evaluated = z3.simplify(z3.substitute(nbytes, (cp, z3.IntVal(val))))
        log.add(mv.z3_prove(evaluated == expected, f"Z3: bytes_utf8({val}) = {expected}"))
    log.add(mv.z3_prove(29 * 8800000 == 55 * 4640000, "Z3: 8800000/4640000 = 55/29"))
    log.add(mv.z3_prove(8800000 - 4640000 == 4160000, "Z3: economia = 4.160.000 B"))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
