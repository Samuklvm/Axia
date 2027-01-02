#!/usr/bin/env python3
"""B-0071 L2 — symbolic proof (SymPy + Z3): Fragmentação de Buffers de Ativação sob Comprimentos Dinâmicos."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0071:L2_symbolic")

    lengths = [1 + ((i * 73 + 19) % 512) for i in range(256)]
    sum_len = sum(lengths)
    useful = 32 * sum_len
    log.add(mv.sympy_equal(sum_len, 64_896, "soma dos comprimentos = 64.896 tokens"))
    log.add(mv.sympy_equal(useful, 2_076_672, "bytes uteis = 2.076.672 B"))
    base = sum(1 << (32 * L - 1).bit_length() for L in lengths)
    log.add(mv.sympy_equal(base, 2_798_944, "buddy/potencia-de-2 = 2.798.944 B"))
    pages = 0
    used = 0
    ok_pages = True
    for L in lengths:
        s = 32 * L
        if used == 0 or used + s > 65536:
            pages += 1
            used = s
        else:
            used += s
        if used > 65536:
            ok_pages = False
    axia = pages * 65536
    log.add(mv.sympy_equal(ok_pages, True, "next-fit nunca excede 64 KiB"))
    log.add(mv.sympy_equal(pages, 34, "next-fit usa 34 paginas"))
    log.add(mv.sympy_equal(axia, 2_228_224, "arena = 34*65.536 = 2.228.224 B"))
    log.add(mv.sympy_equal(base - useful, 722_272, "lixo baseline = 722.272 B"))
    log.add(mv.sympy_equal(axia - useful, 151_552, "lixo Axia = 151.552 B"))
    log.add(mv.sympy_equal(sp.Rational(useful, base), sp.Rational(64_896, 87_467), "utilizacao baseline = 64896/87467"))
    log.add(mv.sympy_equal(sp.Rational(useful, axia), sp.Rational(507, 544), "utilizacao Axia = 507/544"))
    log.add(mv.sympy_equal(sp.Rational(base, axia), sp.Rational(87_467, 69_632), "ganho memoria = 87467/69632"))
    log.add(mv.sympy_equal(sp.Rational(base - useful, axia - useful), sp.Rational(22_571, 4736), "razao de desperdicio = 22571/4736"))
    log.add(mv.sympy_equal(4 * base, 11_195_776, "4 passos baseline = 11.195.776 B"))
    log.add(mv.sympy_equal(4 * axia, 8_912_896, "4 passos Axia = 8.912.896 B"))

    # Z3: limite de utilizacao e invariante da pagina.
    log.add(mv.z3_prove(74 * z3.IntVal(2798944) < 100 * z3.IntVal(2076672), "Z3: util_base > 0,74"))
    log.add(mv.z3_prove(100 * z3.IntVal(2076672) < 75 * z3.IntVal(2798944), "Z3: util_base < 0,75"))
    log.add(mv.z3_prove(93 * z3.IntVal(2228224) < 100 * z3.IntVal(2076672), "Z3: util_axia > 0,93"))
    log.add(mv.z3_prove(100 * z3.IntVal(2076672) < 94 * z3.IntVal(2228224), "Z3: util_axia < 0,94"))
    log.add(mv.z3_prove(125 * z3.IntVal(2228224) < 100 * z3.IntVal(2798944), "Z3: ganho > 1,25"))
    log.add(mv.z3_prove(100 * z3.IntVal(2798944) < 126 * z3.IntVal(2228224), "Z3: ganho < 1,26"))
    log.add(mv.z3_prove(476 * z3.IntVal(151552) < 100 * z3.IntVal(722272), "Z3: razao lixo > 4,76"))
    log.add(mv.z3_prove(100 * z3.IntVal(722272) < 477 * z3.IntVal(151552), "Z3: razao lixo < 4,77"))
    usedz, sz = z3.Ints("used s")
    pagez = 65536
    fits = z3.If(
        z3.Or(usedz == 0, usedz + sz > pagez),
        sz <= pagez,
        usedz + sz <= pagez,
    )
    log.add(mv.z3_prove(
        z3.Implies(z3.And(0 <= usedz, usedz <= pagez, 0 < sz, sz <= pagez), fits),
        "Z3: next-fit mantem used <= pagina quando cada request cabe na pagina",
    ))

    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
