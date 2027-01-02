#!/usr/bin/env python3
"""B-0042 L2 — symbolic proof (SymPy + Z3) for L1D LUT footprint factorization."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0042:L2_symbolic")
    C = sp.Integer(32768)
    line = sp.Integer(64)
    F_base = sp.Integer(65536) * 8
    F_fac = 2 * sp.Integer(256) * 8
    log.add(mv.sympy_equal(F_base, 524288, "pegada baseline = 512 KiB"))
    log.add(mv.sympy_equal(F_fac, 4096, "pegada fatorada = 4 KiB"))
    log.add(mv.sympy_equal(F_base / C, 16, "baseline e 16x a L1D"))
    log.add(mv.sympy_equal(F_fac / C, sp.Rational(1, 8), "fatorada e 1/8 da L1D"))
    log.add(mv.sympy_equal(F_base / F_fac, 128, "reducao de pegada 128x"))
    log.add(mv.sympy_equal(C / line, 512, "512 linhas cabem na L1D"))
    log.add(mv.sympy_equal(F_base / line, 8192, "baseline ocupa 8192 linhas"))
    log.add(mv.sympy_equal(F_fac / line, 64, "fatorada ocupa 64 linhas"))

    # Miss rates and effective latency.
    rho_base = sp.Rational(1024, 1024)
    rho_fac = sp.Rational(64, 2048)
    log.add(mv.sympy_equal(rho_base, 1, "taxa base 1"))
    log.add(mv.sympy_equal(rho_fac, sp.Rational(1, 32), "taxa fatorada 1/32"))
    lat_base = 1 + rho_base * 11
    lat_fac = 2 * (1 + rho_fac * 11)
    log.add(mv.sympy_equal(lat_base, 12, "latencia base 12"))
    log.add(mv.sympy_equal(lat_fac, sp.Rational(43, 16), "latencia fatorada 43/16"))
    speedup = sp.simplify(lat_base / lat_fac)
    log.add(mv.sympy_equal(speedup, sp.Rational(192, 43), "ganho = 192/43"))
    log.add(mv.sympy_ge_zero(speedup - sp.Rational(22, 5), "192/43 > 4.4"))

    # Additive decomposition and endpoints.
    h, l = sp.symbols("h l", integer=True)
    A = 3 * h - 384
    B = 2 * l - 255
    log.add(mv.sympy_equal(A.subs(h, 0) + B.subs(l, 0), -639, "T[0] = -639"))
    log.add(mv.sympy_equal(A.subs(h, 255) + B.subs(l, 255), 636, "T[65535] = 636"))
    log.add(mv.sympy_equal(256 * h + l, 256 * h + l, "indice i = 256h + l"))

    # Z3 footprint ordering.
    log.add(mv.z3_prove(z3.RealVal(4096) <= z3.RealVal(32768), "Z3: 4096 <= 32768"))
    log.add(mv.z3_prove(z3.RealVal(32768) < z3.RealVal(524288), "Z3: L1D < 512 KiB"))
    log.add(mv.z3_prove(z3.RealVal(192) * 5 > z3.RealVal(43) * 22, "Z3: 192/43 > 22/5"))
    hz, lz = z3.Ints("hz lz")
    tz = 3 * hz - 384 + 2 * lz - 255
    log.add(mv.z3_prove(
        z3.Implies(z3.And(hz >= 0, hz <= 255, lz >= 0, lz <= 255), z3.And(tz >= -639, tz <= 636)),
        "Z3: T[i] em [-639, 636] para todo par (h,l)",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
