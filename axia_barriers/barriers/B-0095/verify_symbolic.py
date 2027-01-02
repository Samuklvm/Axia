#!/usr/bin/env python3
"""B-0095 L2 — symbolic proof (SymPy + Z3) for compression dictionary cache misses."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0095:L2_symbolic")
    N, K, C, cb, cl, d = sp.symbols("N K C cb cl d", positive=True)
    hit = C / K
    miss_rate = 1 - C / K
    misses = N * miss_rate
    base = N * cb + misses * cl
    pin = K * cl + N * cb
    log.add(mv.sympy_equal(hit + miss_rate, 1, "taxa de acerto + falha = 1"))
    log.add(mv.sympy_equal(sp.simplify(misses - N * (K - C) / K), 0, "falhas = N*(K-C)/K"))
    log.add(mv.sympy_equal(sp.simplify(base - pin), (misses - K) * cl, "base - pin = (falhas - K)*cl"))
    log.add(mv.sympy_equal(sp.simplify(sp.diff(base - pin, N)), (K - C) * cl / K, "derivada de base-pin em N positiva"))
    threshold = sp.solve(sp.Eq(misses, K), N)[0]
    log.add(mv.sympy_equal(sp.simplify(threshold - K**2 / (K - C)), 0, "limiar de N: pin vence sse N > K^2/(K-C)"))
    log.add(mv.sympy_equal(sp.simplify(threshold.subs({K: 32, C: 8})), sp.Rational(128, 3),
                           "limiar fixo = 128/3 = 42,6667 => N>=43"))

    vals = {N: 40000, K: 32, C: 8, cb: sp.Rational(5, 100), cl: sp.Rational(2, 10), d: 114688}
    h = sp.simplify(hit.subs(vals))
    ms = sp.simplify(misses.subs(vals))
    b = sp.simplify(base.subs(vals))
    p = sp.simplify(pin.subs(vals))
    log.add(mv.sympy_equal(h, sp.Rational(1, 4), "hit = 1/4"))
    log.add(mv.sympy_equal(ms, 30000, "falhas = 30.000"))
    log.add(mv.sympy_equal(b, 8000, "base = 8.000 ms"))
    log.add(mv.sympy_equal(p, sp.Rational(10032, 5), "pin = 2.006,4 ms"))
    log.add(mv.sympy_equal(b - p, sp.Rational(29968, 5), "economia = 5.993,6 ms"))
    log.add(mv.sympy_equal(sp.simplify(b / p), sp.Rational(2500, 627), "ganho = 2500/627 ~ 3,987x"))

    lb = sp.simplify((ms * d).subs(vals))
    lp = sp.simplify((K * d).subs(vals))
    log.add(mv.sympy_equal(lb, 3440640000, "load_base = 3.440.640.000 B"))
    log.add(mv.sympy_equal(lp, 3670016, "load_pin = 3.670.016 B"))
    log.add(mv.sympy_equal(sp.simplify(lb / lp), sp.Rational(1875, 2), "razao de carga = 937,5x"))
    log.add(mv.sympy_equal(sp.simplify((C * d).subs(vals)), 917504, "cache LRU C=8 = 896 KiB"))
    log.add(mv.sympy_equal(sp.simplify((lp - C * d).subs(vals)), 2752512, "custo extra de memoria = 2,625 MiB"))
    log.add(mv.sympy_equal(sp.simplify(((K - C) * d).subs(vals)) / (sp.Integer(1024) ** 2), sp.Rational(21, 8),
                           "2,625 MiB = 21/8 MiB"))

    # Z3: integer cost arithmetic, byte ratio and the N threshold.
    log.add(mv.z3_prove(4 * 8 == 32, "Z3: hit = 8/32 = 1/4"))
    log.add(mv.z3_prove(30000 * 4 == 3 * 40000, "Z3: falhas = 3/4 * 40.000 = 30.000"))
    log.add(mv.z3_prove(40000 * 50 + 30000 * 200 == 8000000, "Z3: base = 8.000.000 us"))
    log.add(mv.z3_prove(32 * 200 + 40000 * 50 == 2006400, "Z3: pin = 2.006.400 us"))
    log.add(mv.z3_prove(627 * 8000000 == 2500 * 2006400, "Z3: ganho = 2500/627"))
    log.add(mv.z3_prove(z3.And(30000 * 114688 == 3440640000, 32 * 114688 == 3670016),
                        "Z3: bytes de dicionario carregados"))
    log.add(mv.z3_prove(2 * 3440640000 == 1875 * 3670016, "Z3: razao de bytes = 937,5 = 1875/2"))
    nz = z3.Int("N")
    log.add(mv.z3_prove(z3.Implies(nz >= 43, 128 + nz < 4 * nz),
                        "Z3: N>=43 => pin (128+N) < base (4N) em unidades de 0,05 ms"))
    log.add(mv.z3_prove(z3.Implies(z3.And(nz >= 1, nz <= 42), 128 + nz >= 4 * nz),
                        "Z3: N<=42 => pin >= base"))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
