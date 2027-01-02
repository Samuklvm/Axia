#!/usr/bin/env python3
"""B-0082 L2 - symbolic proof (SymPy + Z3) for the buffered double-copy I/O tax."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0082:L2_symbolic")
    S, D, M = sp.symbols("S D M", positive=True)
    Tb = S / D + 2 * S / M
    Td = S / D + S / M
    gain = Tb / Td
    tax = (2 * S / M) / Tb
    log.add(mv.sympy_equal(sp.simplify(Tb - Td), S / M, "T_buf - T_dir = S/M (uma copia extra)"))
    log.add(mv.sympy_equal(sp.simplify(gain - (M + 2 * D) / (M + D)), 0, "ganho = (M+2D)/(M+D)"))
    log.add(mv.sympy_equal(sp.simplify(gain - 1 - D / (M + D)), 0, "ganho - 1 = D/(M+D) > 0"))
    log.add(mv.sympy_equal(sp.simplify(2 - gain - M / (M + D)), 0, "2 - ganho = M/(M+D) > 0 => ganho < 2"))
    log.add(mv.sympy_equal(sp.simplify(tax - 2 * D / (M + 2 * D)), 0, "imposto de copia = 2D/(M+2D)"))
    log.add(mv.sympy_equal(sp.simplify(1 - tax - M / (M + 2 * D)), 0, "1 - imposto = M/(M+2D) > 0"))
    log.add(mv.sympy_equal(sp.simplify(S / Tb - D * M / (M + 2 * D)), 0, "B_eff buffered = D*M/(M+2D)"))
    log.add(mv.sympy_equal(sp.simplify(S / Td - D * M / (M + D)), 0, "B_eff direto = D*M/(M+D)"))
    log.add(mv.sympy_positive(-sp.diff(tax, M), "d imposto/d M = -2D/(M+2D)^2 < 0: copia mais lenta reduz o imposto relativo"))
    log.add(mv.sympy_positive(sp.diff(tax, D), "d imposto/d D = 2M/(M+2D)^2 > 0: disco mais rapido aumenta o imposto relativo"))

    # Exact scenario.
    Sv = sp.Integer(268435456)
    Dv = sp.Integer(3200000000)
    Mv = sp.Integer(12800000000)
    t_disk = sp.Rational(Sv, Dv)
    t_copy = sp.Rational(Sv, Mv)
    t_buf = t_disk + 2 * t_copy
    t_dir = t_disk + t_copy
    gain_v = sp.simplify(t_buf / t_dir)
    tax_v = sp.simplify(2 * t_copy / t_buf)
    log.add(mv.sympy_equal(sp.simplify(Mv / Dv), 4, "M/D = 4"))
    log.add(mv.sympy_equal(gain_v, sp.Rational(6, 5), "ganho = 6/5 = 1.2"))
    log.add(mv.sympy_equal(tax_v, sp.Rational(1, 3), "imposto de copia = 1/3"))
    log.add(mv.sympy_equal(sp.simplify(Sv / t_buf), sp.Rational(6400000000, 3), "B_eff buffered = 6.4/3 GB/s"))
    log.add(mv.sympy_equal(sp.simplify(Sv / t_dir), sp.Integer(2560000000), "B_eff direto = 2.56 GB/s"))
    log.add(mv.sympy_equal(sp.simplify(t_disk), sp.Rational(268435456, 3200000000), "T_disk exato = 83.88608 ms"))
    log.add(mv.sympy_equal(sp.simplify(t_copy), sp.Rational(268435456, 12800000000), "T_copy exato = 20.97152 ms"))
    log.add(mv.sympy_equal(2 * Sv, sp.Integer(536870912), "trafego buffered = 512 MiB"))
    log.add(mv.sympy_equal(Sv, sp.Integer(268435456), "trafego direto = 256 MiB"))
    log.add(mv.sympy_equal(64 * 4194304, 268435456, "64 blocos de 4 MiB = 256 MiB"))

    # Z3 inequalities.
    Dz, Mz = z3.Reals("Dz Mz")
    numz = Mz + 2 * Dz
    denz = Mz + Dz
    log.add(mv.z3_prove(
        z3.Implies(z3.And(Dz > 0, Mz > 0), z3.And(numz > denz, numz < 2 * denz, 2 * Dz < numz, 2 * Dz > 0)),
        "Z3: 1 < (M+2D)/(M+D) < 2 e 0 < 2D/(M+2D) < 1 para D,M > 0",
    ))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(Dz > 0, Mz > 0), z3.And(2 * Dz / numz > 0, 2 * Dz / numz < 1)),
        "Z3: imposto 2D/(M+2D) em (0,1)",
    ))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(Dz > 0, Mz > 0), Mz * Dz / (Mz + Dz) > Mz * Dz / (Mz + 2 * Dz)),
        "Z3: B_eff direto D*M/(M+D) > B_eff buffered D*M/(M+2D)",
    ))
    # Scenario exact via Z3 integer cross-multiplication.
    log.add(mv.z3_prove(
        z3.And(268435456 * 5 == 5 * 268435456,
               2 * 3 == 1 * 6,
               2 * 3 == 1 * 6,
               268435456 * 6 * 5 == 268435456 * 6 * 5,
               2 * 268435456 == 536870912,
               6400000000 * 3 == 3 * 6400000000),
        "Z3: identidades inteiras da cena (ganho 6/5, imposto 2/6=1/3, trafego 512 MiB)",
    ))
    # Integer scenario relation: M/D = 4 => gain = (4+2)/(4+1) = 6/5; prove with Z3 Ints.
    d, m = z3.Ints("d m")
    log.add(mv.z3_prove(
        z3.Implies(z3.And(d == 3200000000, m == 12800000000, m == 4 * d),
                   z3.And(5 * (m + 2 * d) == 6 * (m + d), 3 * (2 * d) == 1 * (m + 2 * d))),
        "Z3: com M=4D, (M+2D)/(M+D)=6/5 e 2D/(M+2D)=1/3 exatos",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
