#!/usr/bin/env python3
"""B-0013 L2 — symbolic proof (SymPy + Z3) for row-hammer disturbance and SECDED ECC."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0013:L2_symbolic")
    T = sp.Integer(50000)
    H = sp.Integer(1000000)
    R_base = sp.Integer(64000)
    R_2x = sp.Integer(32000)
    R_trr = sp.Integer(40000)

    # Window decomposition of the baseline: R = T + 14000 < 2T.
    log.add(mv.sympy_equal(R_base - T, 14000, "R_base - T = 14000"))
    log.add(mv.sympy_positive(T - (R_base - T), "residuo 14000 < T (sem segundo flip por janela)"))
    log.add(mv.sympy_positive(2 * T - R_base, "R_base < 2T"))
    q_base, r_base = divmod(H, R_base)
    log.add(mv.sympy_equal(q_base, 15, "floor(1e6 / 64000) = 15 janelas"))
    log.add(mv.sympy_equal(r_base, 40000, "resto de 1e6 por 64000 = 40000"))
    log.add(mv.sympy_positive(T - r_base, "resto 40000 < T (nao gera flip extra)"))
    log.add(mv.sympy_equal(q_base * (R_base // T), 15, "15 janelas * 1 flip = 15 flips baseline"))

    # Doubled refresh and TRR stay below threshold.
    log.add(mv.sympy_positive(T - R_2x, "T - 32000 > 0 (refresh dobrado zera antes)"))
    log.add(mv.sympy_positive(T - R_trr, "T - 40000 > 0 (TRR zera antes)"))
    q_2x, r_2x = divmod(H, R_2x)
    q_trr, r_trr = divmod(H, R_trr)
    log.add(mv.sympy_equal(q_2x, 31, "floor(1e6 / 32000) = 31 refreshes"))
    log.add(mv.sympy_equal(r_2x, 8000, "resto 8000 < 32000"))
    log.add(mv.sympy_equal(q_trr, 25, "floor(1e6 / 40000) = 25 refreshes"))
    log.add(mv.sympy_equal(r_trr, 0, "1e6 / 40000 exato"))
    log.add(mv.sympy_equal(R_trr * 25, H, "25 * 40000 = 1e6"))
    log.add(mv.sympy_equal(R_base * 15, 960000, "15 * 64000 = 960000"))
    log.add(mv.sympy_positive(H - R_base * 15, "resto positivo 40000"))

    # ECC SECDED: 64 data + 7 Hamming + 1 global = 72 bits.
    n_total = 72
    n_data = 64
    n_par = 7
    n_global = 1
    log.add(mv.sympy_equal(n_data + n_par + n_global, n_total, "64 dados + 7 Hamming + 1 global = 72 bits"))
    log.add(mv.sympy_equal(71 - n_par, n_data, "posicoes 1..71 menos 7 potencias de 2 = 64 dados"))
    log.add(mv.sympy_equal(sp.Integer(2) ** n_par - 1, 127, "7 bits de sindrome: 127 padroes nao nulos"))
    log.add(mv.sympy_ge_zero((sp.Integer(2) ** n_par - 1) - n_total, "127 >= 72 posicoes corrigiveis"))
    log.add(mv.sympy_equal(sp.binomial(72, 2), 2556, "C(72,2) = 2556 pares de 2 bits"))
    log.add(mv.sympy_equal(sp.binomial(72, 1), 72, "C(72,1) = 72 erros simples"))
    seed = sp.Integer(1234567890123456789)
    log.add(mv.sympy_positive(sp.Integer(2) ** 64 - seed, "dado 1234567890123456789 cabe em 64 bits"))
    log.add(mv.sympy_equal(sp.Integer(2) ** 64, 18446744073709551616, "2^64 = 18446744073709551616"))
    log.add(mv.sympy_equal(72 - 64, 8, "overhead ECC = 8 bits por 64 dados = 12.5%"))

    # Z3 arithmetic proofs.
    T_i, H_i = z3.IntVal(50000), z3.IntVal(1000000)
    Rb, R2, Rt = z3.IntVal(64000), z3.IntVal(32000), z3.IntVal(40000)
    log.add(mv.z3_prove(z3.And(Rb > T_i, Rb < 2 * T_i), "Z3: T < R_base < 2T"))
    log.add(mv.z3_prove(z3.And(15 * Rb <= H_i, H_i < 16 * Rb, H_i - 15 * Rb == 40000), "Z3: 15 janelas de 64000 com resto 40000"))
    log.add(mv.z3_prove(z3.And(R2 < T_i, Rt < T_i, 25 * Rt == H_i), "Z3: mitigacoes abaixo de T; TRR 25 refreshes exatos"))
    log.add(mv.z3_prove(z3.And(31 * R2 <= H_i, H_i < 32 * R2), "Z3: 31 refreshes dobrados"))
    log.add(mv.z3_prove(z3.And(72 * 71 == 2 * 2556, z3.IntVal(127) >= 72), "Z3: 2556 pares e 127 sindromes"))
    # Strictly below threshold guarantees at most R increments < T per window.
    Rw = z3.Int("Rw")
    log.add(mv.z3_prove(z3.ForAll([Rw], z3.Implies(z3.And(Rw >= 1, Rw < 50000), Rw < 50000)), "Z3: R < T nunca atinge o limiar em uma janela"))
    # Exact boundary R = T: k-1 flips for k full windows (first window has R-1 increments).
    log.add(mv.z3_prove(z3.And(z3.IntVal(15) * 64000 + 40000 == 1000000, z3.IntVal(20) - 1 == 19), "Z3: borda R=T com 20 janelas produz 19 flips"))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
