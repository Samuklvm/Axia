#!/usr/bin/env python3
"""B-0113 L2 — symbolic proof (SymPy + Z3) for polyphase audio resampling."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0113:L2_symbolic")
    L, caval = sp.symbols("L caval", positive=True)
    C_ing = L * caval + 2 * L
    C_poly = 2 * L
    speedup = sp.simplify(C_ing / C_poly)
    log.add(mv.sympy_equal(speedup, caval / 2 + 1, "S = c_aval/2 + 1"))
    log.add(mv.sympy_equal(speedup.subs(caval, 16), 9, "S(16) = 9"))
    log.add(mv.sympy_equal(C_ing.subs({L: 32, caval: 16}), 576, "ingenuo = 576 FLOPs/amostra/canal"))
    log.add(mv.sympy_equal(C_poly.subs(L, 32), 64, "polifase = 64 FLOPs/amostra/canal"))
    log.add(mv.sympy_equal(C_ing - C_poly, L * caval, "diferenca = L*c_aval"))
    log.add(mv.sympy_positive(C_ing - C_poly, "ingenuo > polifase"))

    log.add(mv.sympy_equal(sp.Rational(48000, 44100), sp.Rational(160, 147), "48000/44100 = 160/147"))
    log.add(mv.sympy_equal(sp.gcd(147, 160), 1, "gcd(147,160)=1"))
    log.add(mv.sympy_equal(160 * 44100, 147 * 48000, "produto cruzado exato"))
    log.add(mv.sympy_equal(sp.Rational(159 * 160, 2), 12720, "soma das 160 fases = 12720"))
    log.add(mv.sympy_equal(160 * 300, 48000, "48000 = 300*160"))
    log.add(mv.sympy_equal(147 * 300, 44100, "44100 = 300*147"))

    naive_s = 48000 * 2 * 576
    poly_s = 48000 * 2 * 64
    tab = 160 * 32 * 16
    poly_10 = poly_s * 10 + tab
    naive_10 = naive_s * 10
    log.add(mv.sympy_equal(naive_s, 55296000, "ingenuo stereo = 55.296M FLOP/s"))
    log.add(mv.sympy_equal(poly_s, 6144000, "polifase stereo = 6.144M FLOP/s"))
    log.add(mv.sympy_equal(tab, 81920, "tabela = 81920 FLOPs"))
    log.add(mv.sympy_equal(poly_10, 61521920, "polifase 10 s + tabela = 61521920"))
    log.add(mv.sympy_equal(sp.Rational(naive_10, poly_10), sp.Rational(6750, 751), "ganho 10 s = 6750/751"))
    log.add(mv.sympy_positive(sp.Rational(naive_10, poly_10) - 8, "ganho 10 s > 8"))

    # Z3: phase walk injectivity mod 160 and concrete identities.
    k1, k2 = z3.Ints("k1 k2")
    log.add(mv.z3_prove(
        z3.Implies(
            z3.And(k1 >= 0, k1 < 160, k2 >= 0, k2 < 160,
                   (147 * k1) % 160 == (147 * k2) % 160),
            k1 == k2,
        ),
        "Z3: fase(k)=(147k mod 160) e injetiva em 0..159",
    ))
    log.add(mv.z3_prove(z3.RealVal(48000) == z3.RealVal(300) * 160, "Z3: 48000=300*160"))
    log.add(mv.z3_prove(z3.RealVal(44100) == z3.RealVal(300) * 147, "Z3: 44100=300*147"))
    log.add(mv.z3_prove(z3.RealVal(55296000) / z3.RealVal(6144000) == 9, "Z3: 55.296M/6.144M = 9"))
    log.add(mv.z3_prove(z3.RealVal(1024) * 1000 / z3.RealVal(48000) == z3.RealVal(64) / 3,
                        "Z3: latencia PipeWire = 64/3 ms"))
    log.add(mv.z3_prove(z3.RealVal(480) * 100 == z3.RealVal(48000), "Z3: WASAPI 480 frames = 10 ms"))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
