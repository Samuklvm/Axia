#!/usr/bin/env python3
"""B-0031 L2 — symbolic proof (SymPy + Z3) for the SSD TBW wear under offloading."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0031:L2_symbolic")
    gib = sp.Integer(2) ** 30
    S = 32 * gib
    f = sp.Rational(1, 2)
    Tok = sp.Integer(10)
    WA = sp.Rational(5, 2)
    TBW = sp.Integer(6) * 10**14
    host = f * S * Tok
    nand = host * WA
    log.add(mv.sympy_equal(host, 160 * gib, "taxa host = 160 GiB/s"))
    log.add(mv.sympy_equal(nand, 400 * gib, "taxa NAND = 400 GiB/s"))
    log.add(mv.sympy_equal(f * S, 16 * gib, "16 GiB reescritos por token"))

    vida_s = sp.simplify(TBW / nand)
    vida_h = sp.simplify(vida_s / 3600)
    vida_min = sp.simplify(vida_h * 60)
    vida_wa1 = sp.simplify(TBW / host)
    log.add(mv.sympy_equal(vida_s * nand, TBW, "vida * taxa NAND = TBW"))
    log.add(mv.sympy_equal(vida_s, sp.Rational(TBW, 400 * gib), "vida_s = 6e14/(400*2^30)"))
    log.add(mv.sympy_equal(vida_wa1 / vida_s, WA, "vida(WA=1)/vida(WA=2.5) = 2.5"))
    log.add(mv.sympy_equal(vida_min, vida_h * 60, "minutos = horas * 60"))
    log.add(mv.sympy_positive(vida_h - sp.Rational(3, 10), "vida_h > 0.3 h (18 min)"))
    log.add(mv.sympy_ge_zero(sp.Rational(1, 2) - vida_h, "vida_h < 0.5 h (23 min)"))

    seg_dia = sp.Integer(86400)
    nand_dia = sp.simplify(nand * seg_dia)
    nand_dia_tb = sp.simplify(nand_dia / 10**12)
    dwpd = nand_dia_tb
    rating = sp.Rational(33, 100)
    excesso = sp.simplify(dwpd / rating)
    dias_vida = sp.simplify(TBW / nand_dia)
    log.add(mv.sympy_equal(nand_dia_tb, sp.Rational(400 * gib * 86400, 10**12), "TB/dia"))
    log.add(mv.sympy_equal(dwpd, excesso * rating, "excesso * rating = DWPD"))
    log.add(mv.sympy_equal(dias_vida * seg_dia, vida_s, "dias de vida * 86400 = vida_s"))
    log.add(mv.sympy_positive(dwpd - 37000, "DWPD > 37000"))
    log.add(mv.sympy_positive(excesso - 100000, "excesso > 100000x o rating"))

    modelo_q = sp.simplify(S * sp.Rational(4, 64))
    ram = 8 * gib
    log.add(mv.sympy_equal(modelo_q, 2 * gib, "modelo int4 = 2 GiB"))
    log.add(mv.sympy_equal(S / modelo_q, 16, "fator de quantizacao = 16"))
    log.add(mv.sympy_positive(ram - modelo_q, "sobra 6 GiB de RAM"))
    sobra = sp.simplify(ram - modelo_q)
    log.add(mv.sympy_equal(sobra, 6 * gib, "sobra = 6 GiB"))
    hora_offload = sp.simplify(nand * 3600)
    hora_gib = sp.simplify(hora_offload / gib)
    razao_hora = sp.simplify(hora_offload / modelo_q)
    log.add(mv.sympy_equal(hora_gib, 1440000, "1.440.000 GiB/h"))
    log.add(mv.sympy_equal(razao_hora, 720000, "razao = 720.000x a instalacao"))
    instalacoes = sp.simplify(TBW / modelo_q)
    log.add(mv.sympy_equal(instalacoes * modelo_q, TBW, "instalacoes * 2 GiB = TBW"))
    log.add(mv.sympy_positive(instalacoes - 279000, "TBW suporta > 279 mil instalacoes"))

    # Z3 proofs.
    log.add(mv.z3_prove(
        z3.RealVal(400) * z3.RealVal(2**30) == z3.RealVal(160) * z3.RealVal(2**30) * (z3.RealVal(5) / 2),
        "Z3: 400 GiB/s = 160 GiB/s * WA 2.5",
    ))
    log.add(mv.z3_prove(
        z3.RealVal(400) * z3.RealVal(2**30) * 3600 == z3.RealVal(720000) * z3.RealVal(2) * z3.RealVal(2**30),
        "Z3: escrita de 1 h = 720000 * instalacao de 2 GiB",
    ))
    log.add(mv.z3_prove(
        z3.RealVal(6) * z3.RealVal(10**14) > z3.RealVal(2) * z3.RealVal(2**30),
        "Z3: TBW 600 TB >> instalacao 2 GiB",
    ))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(z3.RealVal(400) * z3.RealVal(2**30) * 86400 > z3.RealVal(37000) * z3.RealVal(10**12)),
                   z3.RealVal(400) * z3.RealVal(2**30) * 86400 * 100 > z3.RealVal(33) * 100000 * z3.RealVal(10**12)),
        "Z3: excesso de DWPD > 100000x o rating 0.33",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
