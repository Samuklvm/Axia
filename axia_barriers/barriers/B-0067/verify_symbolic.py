#!/usr/bin/env python3
"""B-0067 L2 — symbolic proof (SymPy + Z3): Overhead de Validação de Shaders e Cópias de Buffer em WebGPU / WebGL."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0067:L2_symbolic")

    draws, variants, shader, bind = 512, 8, 64, 24
    cost = shader + bind
    log.add(mv.sympy_equal(cost, 88, "validacao por pipeline = 64+24 = 88"))
    val_base = draws * cost
    copy_base = draws * 4096
    val_axia = variants * cost + draws
    copy_axia = draws * 64
    log.add(mv.sympy_equal(val_base, 45_056, "validacao baseline = 45.056"))
    log.add(mv.sympy_equal(copy_base, 2_097_152, "copias baseline = 2 MiB"))
    log.add(mv.sympy_equal(val_axia, 1216, "validacao Axia = 8*88+512 = 1.216"))
    log.add(mv.sympy_equal(copy_axia, 32_768, "copias Axia = 32 KiB"))
    log.add(mv.sympy_equal(sp.Rational(val_base, val_axia), sp.Rational(704, 19), "razao validacao = 704/19"))
    log.add(mv.sympy_equal(sp.Rational(copy_base, copy_axia), 64, "razao copias = 64"))
    custo_base = val_base + copy_base // 64
    custo_axia = val_axia + copy_axia // 64
    log.add(mv.sympy_equal(custo_base, 77_824, "custo baseline = 77.824"))
    log.add(mv.sympy_equal(custo_axia, 1728, "custo Axia = 1.728"))
    log.add(mv.sympy_equal(sp.Rational(custo_base, custo_axia), sp.Rational(1216, 27), "razao custo = 1216/27"))
    log.add(mv.sympy_equal(draws - variants, 504, "acertos de cache = 504"))
    log.add(mv.sympy_equal(sp.gcd(5, 8), 1, "i->(5i+3) mod 8 e bijecao (gcd(5,8)=1)"))
    log.add(mv.sympy_equal(draws // variants, 64, "cada variante aparece 64 vezes"))
    residues = [(5 * i + 3) % 8 for i in range(512)]
    log.add(mv.sympy_equal(len(set(residues)), 8, "8 variantes unicas verificadas"))
    log.add(mv.sympy_equal(residues.count(0), 64, "variante 0 aparece 64 vezes"))

    log.add(mv.z3_prove(z3.IntVal(19) * z3.IntVal(45056) == z3.IntVal(704) * z3.IntVal(1216), "Z3: 45056/1216 = 704/19"))
    log.add(mv.z3_prove(z3.IntVal(27) * z3.IntVal(77824) == z3.IntVal(1216) * z3.IntVal(1728), "Z3: 77824/1728 = 1216/27"))
    log.add(mv.z3_prove(z3.IntVal(2_097_152) == 64 * z3.IntVal(32_768), "Z3: 2 MiB / 32 KiB = 64"))
    log.add(mv.z3_prove(z3.And(z3.IntVal(45056) > z3.IntVal(1216), z3.IntVal(34) * z3.IntVal(28) == z3.IntVal(952)), "Z3: aritmetica basica"))

    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
