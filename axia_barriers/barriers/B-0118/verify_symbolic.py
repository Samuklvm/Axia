#!/usr/bin/env python3
"""B-0118 L2 — symbolic proof (SymPy + Z3) for compatibility-layer tax."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0118:L2_symbolic")
    wsl = 512 + 2048
    proton = 350 + 180
    nativo = 64 + 64
    log.add(mv.sympy_equal(wsl, 2560, "WSL2 = 512 + 2048 = 2560 MB"))
    log.add(mv.sympy_equal(proton, 530, "Proton = 350 + 180 = 530 MB"))
    log.add(mv.sympy_equal(nativo, 128, "nativo = 64 + 64 = 128 MB"))
    log.add(mv.sympy_equal(sp.Rational(wsl, nativo), 20, "razao WSL2/nativo = 20"))
    log.add(mv.sympy_equal(sp.Rational(proton, nativo), sp.Rational(265, 64), "razao Proton/nativo = 265/64"))
    log.add(mv.sympy_equal(sp.Rational(530, 128), sp.Rational(265, 64), "530/128 = 265/64 = 4.140625"))
    log.add(mv.sympy_equal(wsl - nativo, 2432, "economia WSL2 = 2432 MB"))
    log.add(mv.sympy_equal(proton - nativo, 402, "economia Proton = 402 MB"))
    log.add(mv.sympy_positive(sp.Rational(proton, nativo) - 4, "razao Proton > 4"))
    log.add(mv.sympy_positive(sp.Rational(530, 128) - sp.Rational(4, 1), "530/128 > 4"))

    N, T = 200000, 60
    calls_total = N * T
    log.add(mv.sympy_equal(calls_total, 12000000, "12.000.000 chamadas em 60 s"))
    for name, t in (("WSL2", 120), ("Proton", 90), ("nativo", 25)):
        ns_1s = N * t
        ms_1s = sp.Rational(ns_1s, 10**6)
        s_60 = sp.Rational(ns_1s * T, 10**9)
        pct = sp.Rational(ns_1s, 10**7)
        log.add(mv.sympy_equal(ms_1s, {120: 24, 90: 18, 25: 5}[t], f"{name}: ms/s"))
        log.add(mv.sympy_equal(s_60, {120: sp.Rational(36, 25), 90: sp.Rational(27, 25), 25: sp.Rational(3, 10)}[t], f"{name}: s em 60 s"))
        log.add(mv.sympy_equal(pct, {120: sp.Rational(12, 5), 90: sp.Rational(9, 5), 25: sp.Rational(1, 2)}[t], f"{name}: % de 1 nucleo"))
    log.add(mv.sympy_equal(sp.Rational(36, 25) - sp.Rational(3, 10), sp.Rational(57, 50), "economia vs WSL2 = 57/50 s/min = 1.14 s"))
    log.add(mv.sympy_equal(sp.Rational(27, 25) - sp.Rational(3, 10), sp.Rational(39, 50), "economia vs Proton = 39/50 s/min = 0.78 s"))
    log.add(mv.sympy_equal(sp.Rational(19, 24) * 100, sp.Rational(475, 6), "economia de syscall WSL2 = 475/6 % = 79.1667%"))
    log.add(mv.sympy_positive(sp.Rational(475, 6) - 79, "economia > 79%"))
    log.add(mv.sympy_positive(80 - sp.Rational(475, 6), "economia < 80%"))

    # Z3: concrete identities and general inequalities.
    log.add(mv.z3_prove(z3.RealVal(2560) / z3.RealVal(128) == 20, "Z3: 2560/128 = 20"))
    log.add(mv.z3_prove(z3.RealVal(530) / z3.RealVal(128) == z3.RealVal(265) / 64, "Z3: 530/128 = 265/64"))
    log.add(mv.z3_prove(z3.RealVal(200000) * 120 * 60 == z3.RealVal(1440000000), "Z3: 1.44e9 ns = 1.44 s"))
    log.add(mv.z3_prove(z3.RealVal(200000) * 25 * 60 == z3.RealVal(300000000), "Z3: 0.30e9 ns = 0.30 s"))
    log.add(mv.z3_prove(z3.RealVal(1440000000) - z3.RealVal(300000000) == z3.RealVal(1140000000),
                        "Z3: economia = 1.14 s por minuto"))
    log.add(mv.z3_prove(z3.RealVal(19000000) * 100 / z3.RealVal(24000000) == z3.RealVal(475) / 6,
                        "Z3: economia de syscall = 475/6 %"))
    # General: if WSL2 > native in memory and latency, reductions are positive.
    mw, mn, tw, tn = z3.Reals("mw mn tw tn")
    log.add(mv.z3_prove(
        z3.Implies(z3.And(mw > mn, mn > 0), mw / mn > 1),
        "Z3: MWSL2 > Mnativo implica razao > 1",
    ))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(tw > tn, tn > 0), z3.RealVal(200000) * tw > z3.RealVal(200000) * tn),
        "Z3: tw > tn implica mais tempo de CPU no WSL2",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
