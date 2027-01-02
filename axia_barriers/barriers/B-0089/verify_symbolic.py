#!/usr/bin/env python3
"""B-0089 L2 — symbolic proof (SymPy + Z3) for DOM layout thrashing."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0089:L2_symbolic")
    N, L, s, p, r = sp.symbols("N L s p r", positive=True)
    T_thrash = N * (L + s + p + r)
    T_batch = N * s + L + N * p + N * r
    log.add(mv.sympy_equal(T_thrash - T_batch, (N - 1) * L, "T_thrash - T_batch = (N-1)*L"))
    m = sp.Symbol("m", nonnegative=True)
    log.add(mv.sympy_ge_zero((T_thrash - T_batch).subs(N, 1 + m), "lote nunca e mais lento que intercalado para N>=1"))

    vals = {N: 400, L: 500000, s: 50, p: 250, r: 20}
    thrash = sp.simplify(T_thrash.subs(vals))
    batch = sp.simplify(T_batch.subs(vals))
    log.add(mv.sympy_equal(thrash, 200128000, "T_thrash = 200.128.000 ns"))
    log.add(mv.sympy_equal(batch, 628000, "T_batch = 628.000 ns"))
    log.add(mv.sympy_equal(thrash - batch, 199500000, "diferenca = 399 * 500.000 ns"))
    log.add(mv.sympy_equal(thrash / batch, sp.Rational(50032, 157), "ganho = 50032/157"))

    budget_ns = sp.Rational(10**9, 60)
    per_iter = 500320
    log.add(mv.sympy_ge_zero(budget_ns - 33 * per_iter, "33 iteracoes cabem em 16,6667 ms"))
    log.add(mv.sympy_positive(34 * per_iter - budget_ns, "34 iteracoes estouram o quadro"))
    log.add(mv.sympy_equal(33 * per_iter * 60, 990633600, "33*500320*60 = 990.633.600 ns <= 1e9"))
    log.add(mv.sympy_positive(34 * per_iter * 60 - 10**9, "34*500320*60 = 1.020.652.800 ns > 1e9"))

    # Z3: integer budget boundary and exact gain rational identity.
    nz = z3.Int("N")
    log.add(mv.z3_prove(z3.Implies(nz >= 1, nz * 500000 - 500000 >= 0),
                        "Z3: (N-1)*L >= 0 para N>=1, L=500000"))
    log.add(mv.z3_prove(33 * 500320 * 60 <= 1000000000,
                        "Z3: 33 iteracoes intercaladas cabem em 1e9/60 ns"))
    log.add(mv.z3_prove(z3.Not(34 * 500320 * 60 <= 1000000000),
                        "Z3: 34 iteracoes nao cabem em 1e9/60 ns"))
    log.add(mv.z3_prove(200128000 * 157 == 50032 * 628000,
                        "Z3: ganho exato 200128000/628000 = 50032/157"))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
