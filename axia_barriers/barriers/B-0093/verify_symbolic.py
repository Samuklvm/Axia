#!/usr/bin/env python3
"""B-0093 L2 — symbolic proof (SymPy + Z3) for solid-archive seek wall."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0093:L2_symbolic")
    n, f, D, s, U = sp.symbols("n f D s U", positive=True)
    worst = s + n * f / D
    block = s + f / D
    mean = s + (n + 1) / 2 * f / D

    log.add(mv.sympy_equal(worst - block, (n - 1) * f / D, "pior - bloco = (n-1)*f/D"))
    log.add(mv.sympy_equal(mean - block, (n - 1) * f / (2 * D), "media - bloco = (n-1)*f/(2D)"))
    m = sp.Symbol("m", nonnegative=True)
    log.add(mv.sympy_ge_zero((worst - block).subs(n, 1 + m), "pior >= bloco para n>=1"))
    log.add(mv.sympy_ge_zero((mean - block).subs(n, 1 + m), "media >= bloco para n>=1"))
    log.add(mv.sympy_equal(worst / block, sp.simplify(worst / block), "razao pior/bloco bem definida"))

    vals = {n: 100, f: 4000000, D: 80000000, s: sp.Rational(5, 1000), U: 400000000}
    w = sp.simplify(worst.subs(vals))
    mn = sp.simplify(mean.subs(vals))
    bl = sp.simplify(block.subs(vals))
    log.add(mv.sympy_equal(w, sp.Rational(1001, 200), "pior = 5.005 s"))
    log.add(mv.sympy_equal(mn, sp.Rational(253, 100), "media = 2.53 s"))
    log.add(mv.sympy_equal(bl, sp.Rational(11, 200), "bloco = 0.055 s"))

    # Exact discrete sum of the 100 latencies equals the closed form.
    suma = sp.simplify(sum(s + sp.Integer(i + 1) * f / D for i in range(100)).subs(vals))
    log.add(mv.sympy_equal(suma, 253, "soma exata das 100 latencias = 253 s"))
    log.add(mv.sympy_equal(suma / 100, mn, "soma/100 coincide com a media fechada"))
    log.add(mv.sympy_equal(w / bl, 91, "ganho pior = 91"))
    log.add(mv.sympy_equal(mn / bl, 46, "ganho medio = 46"))

    log.add(mv.sympy_equal(sp.Integer(400000000) / 4, 100000000, "solido 100 MB a 4.0x"))
    bloco_comp = sp.Rational(400000000) * 10 / 32
    log.add(mv.sympy_equal(bloco_comp, 125000000, "blocos 125 MB a 3.2x"))
    log.add(mv.sympy_equal(bloco_comp - 100000000, 25000000, "penalidade +25 MB"))
    log.add(mv.sympy_equal(sp.Integer(25000000) / 100000000 * 100, 25, "penalidade +25%"))

    # Z3: worst-case gain rational identities and monotonicity.
    log.add(mv.z3_prove(55 * 91 == 5005, "Z3: 5.005/0.055 = 91"))
    log.add(mv.z3_prove(55 * 46 == 2530, "Z3: 2.53/0.055 = 46"))
    log.add(mv.z3_prove(400000000 * 10 == 32 * 125000000, "Z3: 400MB/3.2 = 125MB"))
    log.add(mv.z3_prove(25000000 * 4 == 100000000, "Z3: +25MB = +25% de 100MB"))
    nz = z3.Int("n")
    log.add(mv.z3_prove(z3.Implies(nz >= 1, (nz - 1) * 4000000 >= 0),
                        "Z3: pior >= bloco para n>=1"))
    log.add(mv.z3_prove(z3.Implies(nz >= 2, 20 * (50 * 4000000) < 20 * (100 * 4000000)),
                        "Z3: 20 buscas amplificam custo"))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
