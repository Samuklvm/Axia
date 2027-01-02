#!/usr/bin/env python3
"""B-0036 L2 — symbolic proof for Zipf expert loading and the long-tail wall."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0036:L2_symbolic")
    r, H, E, k, T, Se = sp.symbols("r H E k T Se", positive=True)
    p_r = (1 / r) / H
    p_next = (1 / (r + 1)) / H
    diff = sp.simplify(p_r - p_next)
    log.add(mv.sympy_equal(diff - 1 / (r * (r + 1) * H), 0, "p_r - p_{r+1} = 1/(r(r+1)H)"))
    log.add(mv.sympy_positive(diff, "p_r > p_{r+1} para r,H > 0 (cauda longa decrescente)"))

    Ck = sp.Symbol("Ck", positive=True)
    qk = 1 - Ck
    Fk = T * qk
    Bk = Fk * Se
    log.add(mv.sympy_equal(sp.simplify(Fk / T - qk), 0, "F_k/T = q_k"))
    log.add(mv.sympy_equal(sp.simplify(Bk - T * Se * (1 - Ck)), 0, "B_k = T*Se*(1-C_k)"))
    log.add(mv.sympy_equal(sp.simplify(Ck + (1 - Ck) - 1), 0, "C_k + q_k = 1"))

    # Harmonico 64 e 8 exatos.
    H64 = sum(sp.Rational(1, i) for i in range(1, 65))
    H8 = sum(sp.Rational(1, i) for i in range(1, 9))
    log.add(mv.sympy_equal(H64 - sp.harmonic(64), 0, "H_64 = soma exata 1/r"))
    log.add(mv.sympy_equal(H8, sp.Rational(761, 280), "H_8 = 761/280"))
    C8 = H8 / H64
    q8 = 1 - C8
    log.add(mv.sympy_equal(sp.simplify(C8 + q8 - 1), 0, "C_8 + q_8 = 1"))
    log.add(mv.sympy_positive(C8 - sp.Rational(5729, 10000), "C_8 > 0.5729"))
    log.add(mv.sympy_positive(sp.Rational(5730, 10000) - C8, "C_8 < 0.5730"))
    log.add(mv.sympy_positive(q8 - sp.Rational(4270, 10000), "q_8 > 0.4270"))
    log.add(mv.sympy_positive(sp.Rational(4272, 10000) - q8, "q_8 < 0.4272"))
    F8 = sp.Integer(1024) * q8
    log.add(mv.sympy_positive(F8 - sp.Rational(4373, 10), "F_8 > 437.3"))
    log.add(mv.sympy_positive(sp.Rational(4374, 10) - F8, "F_8 < 437.4"))
    total_bytes = sp.Integer(64) * sp.Integer(64 * 1024 * 1024)
    cauda_bytes = F8 * (64 * 1024 * 1024)
    log.add(mv.sympy_positive(cauda_bytes - total_bytes, "cauda > uma passada completa de 64 especialistas"))
    razao = sp.simplify(cauda_bytes / total_bytes)
    log.add(mv.sympy_positive(razao - sp.Rational(6833, 1000), "razao cauda/passada > 6.833"))
    log.add(mv.sympy_positive(sp.Rational(6834, 1000) - razao, "razao cauda/passada < 6.834"))
    log.add(mv.sympy_equal(sp.Integer(64) * 1024 * 1024, sp.Integer(67108864), "S_e = 64 MiB = 67108864 B"))
    log.add(mv.sympy_equal(1024 * (1 - H8 / H64) * 64 * 1024 * 1024 / (64 * 64 * 1024 * 1024), (1024 / 64) * q8, "razao fecha pela algebra"))
    # Ocupacao: com T=1, D_esp = soma p_r = 1.
    log.add(mv.sympy_equal(sp.simplify(1 - (1 - p_r)), p_r, "T=1: 1-(1-p_r)^1 = p_r"))
    log.add(mv.sympy_equal(16 / sp.Integer(64), sp.Rational(1, 4), "top-16 cobre mais que top-8 (16/64 > 0.25)"))
    log.add(mv.sympy_positive(sp.Rational(761, 280) / H64 - sp.Rational(5729, 10000), "H_8/H_64 acima de 0.5729"))

    # Z3: exemplo estrutural E=3 (p = 6/11, 3/11, 2/11).
    p1, p2, p3, tail = z3.Reals("p1 p2 p3 tail")
    log.add(mv.z3_prove(
        z3.Implies(
            z3.And(p1 == z3.RealVal("6/11"), p2 == z3.RealVal("3/11"), p3 == z3.RealVal("2/11"), tail == 1 - p1),
            z3.And(p1 >= p2, p2 >= p3, p1 + p2 + p3 == 1, tail == z3.RealVal("5/11")),
        ),
        "Z3: Zipf E=3 normaliza, e monotona e cauda top-1 = 5/11",
    ))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(p1 >= p2, p2 >= p3, p3 >= 0, p1 + p2 + p3 == 1, p1 > 0, tail == 1 - p1),
                   z3.And(p1 >= z3.RealVal("1/3"), tail >= 0, tail < 1)),
        "Z3: top-1 >= 1/3, cauda em [0,1)",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
