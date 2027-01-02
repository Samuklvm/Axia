#!/usr/bin/env python3
"""B-0060 L2 — symbolic proof (SymPy + Z3): mipmap chain, VRAM residency, thrashing."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0060:L2_symbolic")
    k = sp.Symbol("k", integer=True, nonnegative=True)
    S0 = sp.Integer(2) ** 26
    chain_sum = sp.summation(S0 / sp.Integer(4) ** k, (k, 0, 12))
    chain_closed = sp.Rational(4, 3) * (S0 - 1)
    log.add(mv.sympy_equal(chain_sum, sp.Integer(89478484), "soma dos 13 niveis = 89.478.484 B"))
    log.add(mv.sympy_equal(chain_sum, chain_closed, "soma = (4/3)(S0 - 1) com S0=2^26"))
    tail = sp.Integer(89478484 - 67108864)
    log.add(mv.sympy_equal(tail, sp.Integer(22369620), "cauda = 22.369.620 B"))
    log.add(mv.sympy_equal(sp.Integer(67108864) + tail, sp.Integer(89478484), "base + cauda = cadeia"))

    V = sp.Integer(536870912)
    N = sp.Integer(12)
    base = sp.Integer(67108864)
    # Limites de capacidade: 6 cadeias completas, 4 bases apos fixar caudas.
    log.add(mv.sympy_ge_zero(V - 6 * chain_sum, "6 cadeias cabem em 512 MiB"))
    log.add(mv.sympy_ge_zero(7 * chain_sum - V - 1, "7 cadeias excedem 512 MiB"))
    tails = N * tail
    log.add(mv.sympy_equal(tails, sp.Integer(268435440), "12 caudas = 268.435.440 B"))
    log.add(mv.sympy_ge_zero(V - tails, "caudas cabem"))
    rest = V - tails
    log.add(mv.sympy_equal(rest, sp.Integer(268435472), "restante = 268.435.472 B"))
    log.add(mv.sympy_ge_zero(rest - 4 * base, "4 bases cabem no restante"))
    log.add(mv.sympy_equal(rest - 4 * base, sp.Integer(16), "folga exata de 16 B"))
    log.add(mv.sympy_ge_zero(5 * base - rest - 1, "5a base nao cabe"))

    # Tempos de recarga e troca.
    B = sp.Integer(8) * 10**9
    t_reload = N * chain_sum / B
    ratio = t_reload * 60
    swap = base / B
    log.add(mv.sympy_equal(t_reload, sp.Rational(1073741808, 8 * 10**9), "t_reload = 134.217726 ms"))
    log.add(mv.sympy_ge_zero(ratio - 8, "t_reload > 8 quadros (60 Hz)"))
    log.add(mv.sympy_ge_zero(sp.Rational(1, 60) - swap, "troca de base (8.39 ms) cabe no quadro"))
    log.add(mv.sympy_equal(N * tail / N - tail, sp.Integer(0), "cauda media = tail"))

    # Z3: os floors de capacidade sao 6 e 4, e o thrashing excede o quadro.
    cap = z3.Int("cap")
    ch = 89478484
    log.add(mv.z3_prove(
        z3.Implies(z3.And(cap * ch <= 536870912, (cap + 1) * ch > 536870912), cap == 6),
        "Z3: floor(512 MiB / cadeia) = 6",
    ))
    slots = z3.Int("slots")
    log.add(mv.z3_prove(
        z3.Implies(z3.And(268435440 + slots * 67108864 <= 536870912,
                          268435440 + (slots + 1) * 67108864 > 536870912), slots == 4),
        "Z3: floor((V - 12*cauda)/base) = 4",
    ))
    log.add(mv.z3_prove(
        12 * 89478484 * 60 > 8 * 10**9,
        "Z3: 12 cadeias por quadro excedem a banda de um quadro (60 Hz)",
    ))
    log.add(mv.z3_prove(
        12 * 22369620 <= 536870912,
        "Z3: as 12 caudas fixadas cabem em 512 MiB",
    ))
    log.add(mv.z3_prove(
        268435440 + 4 * 67108864 + 16 == 536870912,
        "Z3: caudas + 4 bases + 16 B = 512 MiB exatos",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
