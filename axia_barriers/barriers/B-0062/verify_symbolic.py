#!/usr/bin/env python3
"""B-0062 L2 — symbolic proof (SymPy + Z3): shader cache explosion & IR specialization."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0062:L2_symbolic")
    N, Bv, r, Bir = sp.symbols("N Bv r Bir", positive=True)
    bruto = N * Bv
    compacto = Bir + N * r
    ratio = bruto / compacto
    saving = 1 - compacto / bruto
    log.add(mv.sympy_equal(1 / ratio, r / Bv + Bir / (N * Bv), "1/ratio = r/Bv + Bir/(N*Bv)"))
    log.add(mv.sympy_equal(saving, 1 - r / Bv - Bir / (N * Bv), "economia = 1 - r/Bv - Bir/(N*Bv)"))
    log.add(mv.sympy_equal(compacto - bruto, Bir - N * (Bv - r), "compacto - bruto = Bir - N*(Bv-r)"))
    log.add(mv.sympy_positive(sp.diff(ratio, N), "ratio cresce com N"))
    log.add(mv.sympy_positive(sp.diff(compacto, r), "compacto cresce com r"))
    log.add(mv.sympy_equal(ratio, Bv / (r + Bir / N), "ratio = Bv/(r + Bir/N)"))

    # Cenario: N=2^20, Bv=49152 (48 KiB), r=128, Bir=65536 (64 KiB), U=4096.
    N0, Bv0, r0, Bir0, U0 = sp.Integer(1048576), sp.Integer(49152), sp.Integer(128), sp.Integer(65536), sp.Integer(4096)
    vals = {N: N0, Bv: Bv0, r: r0, Bir: Bir0}
    br0 = sp.simplify(bruto.subs(vals))
    co0 = sp.simplify(compacto.subs(vals))
    ra0 = sp.simplify(ratio.subs(vals))
    sv0 = sp.simplify(saving.subs(vals))
    log.add(mv.sympy_equal(br0, sp.Integer(51539607552), "bruto = 48 GiB = 51.539.607.552 B"))
    log.add(mv.sympy_equal(co0, sp.Integer(134283264), "compacto = 134.283.264 B"))
    log.add(mv.sympy_equal(sp.simplify(co0 / sp.Integer(2)**20), sp.Rational(2049, 16), "compacto = 128,0625 MiB"))
    log.add(mv.sympy_equal(sp.simplify(br0 / sp.Integer(2)**30), sp.Integer(48), "bruto = 48 GiB"))
    log.add(mv.sympy_ge_zero(ra0 - 383, "ratio > 383"))
    log.add(mv.sympy_ge_zero(sp.Integer(384) - ra0, "ratio < 384"))
    log.add(mv.sympy_ge_zero(sv0 - sp.Rational(997, 1000), "economia > 99,7%"))
    log.add(mv.sympy_ge_zero(sp.Rational(998, 1000) - sv0, "economia < 99,8%"))
    hot_b = U0 * Bv0
    hot_c = Bir0 + U0 * r0
    log.add(mv.sympy_equal(hot_b, sp.Integer(201326592), "quente bruto = 192 MiB"))
    log.add(mv.sympy_equal(hot_c, sp.Integer(589824), "quente compacto = 576 KiB"))
    log.add(mv.sympy_equal(sp.Rational(hot_b, hot_c), sp.Rational(1024, 3), "ratio quente = 1024/3"))
    log.add(mv.sympy_equal(hot_b * 3, 1024 * hot_c, "3*hot_b = 1024*hot_c"))
    # Crossover N=1 e N=2.
    n1c = Bir0 + r0
    n1b = Bv0
    n2c = Bir0 + 2 * r0
    n2b = 2 * Bv0
    log.add(mv.sympy_equal(n1c, sp.Integer(65664), "N=1 compacto = 65.664 B"))
    log.add(mv.sympy_equal(n1c - n1b, sp.Integer(16512), "overhead N=1 = 16.512 B"))
    log.add(mv.sympy_ge_zero(n1c - n1b, "N=1: compacto > bruto (custo honesto)"))
    log.add(mv.sympy_equal(n2c, sp.Integer(65792), "N=2 compacto = 65.792 B"))
    log.add(mv.sympy_ge_zero(n2b - n2c, "N=2: compacto < bruto"))
    log.add(mv.sympy_equal(Bv0 - r0, sp.Integer(49024), "Bv - r = 49.024 B"))
    log.add(mv.sympy_ge_zero(N0 * (Bv0 - r0) - Bir0, "N=2^20 satisfaz crossover"))
    log.add(mv.sympy_ge_zero(Bir0 - 1 * (Bv0 - r0), "N=1 nao satisfaz crossover"))

    # Z3: crossover inteiro N>=2 e identidades do cenario.
    nz = z3.Int("N")
    log.add(mv.z3_prove(
        z3.Implies(nz >= 1, (z3.RealVal(65536) + z3.ToReal(nz) * 128 < z3.ToReal(nz) * 49152) == (nz >= 2)),
        "Z3: compacto < bruto <==> N >= 2",
    ))
    log.add(mv.z3_prove(
        z3.RealVal(65536) + z3.RealVal(128) > z3.RealVal(49152),
        "Z3: N=1 compacto 65664 > 49152",
    ))
    log.add(mv.z3_prove(
        z3.RealVal(51539607552) / z3.RealVal(134283264) > z3.RealVal(300),
        "Z3: ratio > 300",
    ))
    log.add(mv.z3_prove(
        z3.RealVal(51539607552) - z3.RealVal(134283264) > z3.RealVal(99) * z3.RealVal(51539607552) / z3.RealVal(100),
        "Z3: economia > 99%",
    ))
    log.add(mv.z3_prove(
        z3.RealVal(3) * z3.RealVal(201326592) == z3.RealVal(1024) * z3.RealVal(589824),
        "Z3: razão quente exata = 1024/3",
    ))
    log.add(mv.z3_prove(
        z3.RealVal(1048576) * z3.RealVal(49152) / z3.RealVal(2**20) == z3.RealVal(48) * z3.RealVal(2**10),
        "Z3: 48 GiB = 49152 MiB",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
