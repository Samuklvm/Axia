#!/usr/bin/env python3
"""B-0091 L2 — symbolic proof (SymPy + Z3) for Mojo/IPC serialization overhead."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0091:L2_symbolic")
    n, b, cf, cs, g, ch = sp.symbols("n b cf cs g ch", positive=True)
    t_msg = cf + b * cs
    T_base = n * t_msg
    T_batch = (n / g) * cf + n * b * cs
    T_shm = (n / g) * (cf + ch)
    log.add(mv.sympy_equal(T_base - T_batch, n * cf - (n / g) * cf, "economia de lote = fixo evitado"))
    log.add(mv.sympy_ge_zero(n ** 2 * b * cs / g, "parcela de copia permanece no lote"))
    log.add(mv.sympy_equal(sp.diff(T_batch, g), -n * cf / g**2, "dT_batch/dg = -n*cf/g^2 < 0"))

    vals = {n: 3000, b: 4096, cf: sp.Rational(5, 2), cs: sp.Rational(1, 1250), g: 50, ch: sp.Rational(1, 2)}
    msg = sp.simplify(t_msg.subs(vals))
    base = sp.simplify(T_base.subs(vals))
    batch = sp.simplify(T_batch.subs(vals))
    shm = sp.simplify(T_shm.subs(vals))
    budget = sp.Rational(1000000, 60)
    log.add(mv.sympy_equal(msg, sp.Rational(7221, 1250), "t_msg = 5.7768 us"))
    log.add(mv.sympy_equal(base, sp.Rational(86652, 5), "T_base = 17330.4 us"))
    log.add(mv.sympy_positive(base - budget, "baseline 17.3304 ms > 16.6667 ms"))
    log.add(mv.sympy_equal(batch, sp.Rational(49902, 5), "T_batch = 9980.4 us"))
    log.add(mv.sympy_ge_zero(budget - batch, "lote 9.9804 ms cabe em 60 fps"))
    log.add(mv.sympy_equal(shm, 180, "T_shm = 180 us = 0.18 ms"))
    log.add(mv.sympy_positive(batch - shm, "SHM < lote < baseline"))
    log.add(mv.sympy_equal(base / batch, sp.Rational(14442, 8317), "ganho lote = 14442/8317"))
    log.add(mv.sympy_equal(base / shm, sp.Rational(2407, 25), "ganho SHM = 2407/25 = 96.28"))
    log.add(mv.sympy_equal(3000 * sp.Rational(5, 2) - 60 * sp.Rational(5, 2), 7350, "fixo economizado 7350 us"))

    # Z3: exact integer cross-multiplications for all bounds and gains.
    log.add(mv.z3_prove(3 * 86652 > 5 * 50000, "Z3: 86652/5 > 50000/3 (baseline estoura orcamento)"))
    log.add(mv.z3_prove(3 * 49902 <= 5 * 50000, "Z3: 49902/5 <= 50000/3 (lote cabe)"))
    log.add(mv.z3_prove(900 < 49902, "Z3: 180 < 49902/5 (SHM < lote)"))
    log.add(mv.z3_prove(86652 * 8317 == 49902 * 14442, "Z3: ganho lote = 14442/8317"))
    log.add(mv.z3_prove(86652 * 5 == 180 * 2407, "Z3: ganho SHM = 2407/25"))
    log.add(mv.z3_prove(3000 * 5 == 60 * 5 + 7350 * 2, "Z3: economia fixa = 7350 us"))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
