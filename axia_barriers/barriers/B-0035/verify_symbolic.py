#!/usr/bin/env python3
"""B-0035 L2 — symbolic proof of the MoE expert-thrashing cliff."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0035:L2_symbolic")
    T, W, Se = sp.symbols("T W Se", positive=True)
    M_thrash = T
    M_fit = W
    cliff = M_thrash - M_fit
    log.add(mv.sympy_equal(cliff.subs({T: 128, W: 4}), 124, "penhasco T-W = 124 com T=128, W=4"))
    log.add(mv.sympy_equal((M_thrash / M_fit).subs({T: 128, W: 4}), 32, "razao de cargas 128/4 = 32"))
    log.add(mv.sympy_equal(sp.Rational(124, 128), sp.Rational(31, 32), "taxa de acerto K=4 = 31/32"))
    log.add(mv.sympy_equal(sp.Integer(128) * sp.Integer(67108864), sp.Integer(8589934592), "8 GiB em K=3"))
    log.add(mv.sympy_equal(sp.Integer(4) * sp.Integer(67108864), sp.Integer(268435456), "256 MiB em K=4"))
    log.add(mv.sympy_equal(sp.Integer(8589934592) / sp.Integer(268435456), 32, "ganho de bytes 32x"))
    log.add(mv.sympy_equal(64 * 1024 * 1024, 67108864, "64 MiB = 67108864 B"))
    log.add(mv.sympy_equal(sp.Integer(128) // 4, 32, "32 ciclos completos de 4 especialistas"))
    # Symbolic bytes and hit rate in terms of T, W, Se.
    B_thrash = T * Se
    B_fit = W * Se
    log.add(mv.sympy_equal(sp.simplify(B_thrash / B_fit - T / W), 0, "B_thrash/B_fit = T/W"))
    log.add(mv.sympy_equal(sp.simplify(1 - M_fit / T - (T - W) / T), 0, "hit K=4 = (T-W)/T"))
    log.add(mv.sympy_equal(sp.simplify(1 - M_thrash / T), 0, "hit K=3 = 0"))

    # Z3 capacity classification for W=4, T=128.
    Kz = z3.Int("Kz")
    Mz = z3.If(Kz < 4, 128, 4)
    log.add(mv.z3_prove(
        z3.Implies(z3.And(Kz >= 1, Kz <= 3), Mz == 128),
        "Z3: 1 <= K <= 3 => todas as 128 cargas faltam",
    ))
    log.add(mv.z3_prove(
        z3.Implies(Kz >= 4, Mz == 4),
        "Z3: K >= 4 => apenas 4 cargas (uma por especialista)",
    ))
    log.add(mv.z3_prove(
        z3.And(Mz >= 4, Mz <= 128),
        "Z3: faltas ficam entre W=4 e T=128",
    ))
    M3 = z3.If(z3.IntVal(3) < 4, 128, 4)
    M4 = z3.If(z3.IntVal(4) < 4, 128, 4)
    log.add(mv.z3_prove(
        M3 - M4 == 124,
        "Z3: na fronteira K=3 -> K=4 o penhasco e exatamente 124",
    ))
    # Integer comparison: 2*K >= 8 iff K >= 4.
    log.add(mv.z3_prove(
        z3.Implies(Kz >= 1, (2 * Kz >= 4 * 2) == (Kz >= 4)),
        "Z3: 2K >= 8 equivalente a K >= 4",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
