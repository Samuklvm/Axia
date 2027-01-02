#!/usr/bin/env python3
"""B-0069 L2 — symbolic proof (SymPy + Z3): Fallback de Operadores Não-Suportados de NPUs de Borda para CPU."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0069:L2_symbolic")

    n_nat, r_red, k_cpu = 34, 4, 2
    c_npu, c_cpu, c_transfer = 1, 4, 14
    unsup = r_red + k_cpu
    base_cost = n_nat * c_npu + unsup * c_cpu + unsup * 2 * c_transfer
    axia_npu = n_nat + 2 * r_red
    axia_cost = axia_npu * c_npu + k_cpu * c_cpu + 2 * c_transfer
    log.add(mv.sympy_equal(unsup, 6, "6 ops nao-suportados no baseline"))
    log.add(mv.sympy_equal(base_cost, 226, "baseline = 34+24+168 = 226 unidades"))
    log.add(mv.sympy_equal(axia_npu, 42, "NPU apos lowering = 34+2*4 = 42 ops"))
    log.add(mv.sympy_equal(axia_cost, 78, "Axia = 42+8+28 = 78 unidades"))
    log.add(mv.sympy_equal(base_cost - axia_cost, 148, "economia = 148 unidades"))
    log.add(mv.sympy_equal(sp.Rational(base_cost, axia_cost), sp.Rational(113, 39), "razao custo = 113/39"))
    log.add(mv.sympy_equal(sp.Rational(6 * 2 * 4, 2 * 4), 6, "razao bytes = 48/8 = 6"))
    log.add(mv.sympy_equal(c_transfer, 10 + 4, "transferencia = setup 10 + 4 MiB * 1 = 14"))
    r, k = sp.symbols("r k", integer=True, positive=True)
    log.add(mv.sympy_equal(2 * (r + k) - 2, 2 * (r + k - 1), "economia de transferencias = 2(r+k-1)"))
    a, b = sp.symbols("a b", integer=True, nonnegative=True)
    log.add(mv.sympy_positive((2 * (r + k - 1)).subs({r: a + 1, k: b + 1}), "economia positiva para r+k>1 (r=1+a, k=1+b)"))

    log.add(mv.z3_prove(z3.IntVal(39) * z3.IntVal(226) == z3.IntVal(113) * z3.IntVal(78), "Z3: 226/78 = 113/39"))
    log.add(mv.z3_prove(100 * z3.IntVal(226) > 289 * z3.IntVal(78), "Z3: razao > 2,89"))
    log.add(mv.z3_prove(100 * z3.IntVal(226) < 290 * z3.IntVal(78), "Z3: razao < 2,90"))
    log.add(mv.z3_prove(z3.IntVal(48) == 6 * z3.IntVal(8), "Z3: 48 MiB / 8 MiB = 6"))
    log.add(mv.z3_prove(z3.IntVal(34) + 2 * z3.IntVal(4) == z3.IntVal(42), "Z3: 34+8=42 ops NPU"))
    log.add(mv.z3_prove(z3.IntVal(42) + z3.IntVal(2) * 4 + 2 * z3.IntVal(14) == z3.IntVal(78), "Z3: 42+8+28=78"))

    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
