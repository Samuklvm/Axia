#!/usr/bin/env python3
"""B-0080 L2 - symbolic proof (SymPy + Z3) for scatter-gather DMA descriptor overhead."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0080:L2_symbolic")
    S, seg, cd, B = sp.symbols("S seg cd B", positive=True)
    N = S / seg
    tp = S / B
    td = N * cd
    rho = td / tp
    eta = rho / (1 + rho)
    beff = S / (tp + td)
    r = sp.Symbol("r", positive=True)

    log.add(mv.sympy_equal(sp.simplify(rho - cd * B / seg), 0, "rho = N*cd/(S/B) = cd*B/seg"))
    log.add(mv.sympy_equal(sp.simplify(eta - td / (tp + td)), 0, "eta = rho/(1+rho) = T_desc/T_total"))
    log.add(mv.sympy_equal(sp.simplify(eta - r / (1 + r)).subs(r, rho), 0, "eta(r) = r/(1+r)"))
    log.add(mv.sympy_equal(sp.simplify(1 - eta - 1 / (1 + rho)), 0, "1 - eta = 1/(1+rho)"))
    log.add(mv.sympy_equal(sp.simplify(beff - B / (1 + rho)), 0, "B_eff = B/(1+rho)"))
    log.add(mv.sympy_positive(sp.diff(r / (1 + r), r), "d eta/d rho = 1/(1+rho)^2 > 0"))
    t0, cdl = sp.symbols("t0 cdl", positive=True)
    mm = sp.Symbol("m", nonnegative=True)
    nn = mm + 1
    gain = (t0 + nn * cdl) / (t0 + cdl)
    log.add(mv.sympy_equal(sp.simplify(gain - 1 - mm * cdl / (t0 + cdl)), 0, "ganho - 1 = (N-1)cd/(tp+cd)"))
    log.add(mv.sympy_positive(mm * cdl / (t0 + cdl) + 1, "ganho >= 1 para N >= 1"))

    # Exact scenario.
    Sv, segv = sp.Integer(1048576), sp.Integer(4096)
    Bv = sp.Integer(6400000000)
    cdv = sp.Rational(48, 10**9)
    Nv = sp.simplify(N.subs({S: Sv, seg: segv}))
    log.add(mv.sympy_equal(Nv, 256, "N = 1 MiB / 4 KiB = 256 descritores"))
    rho_v = sp.simplify((cd * B / seg).subs({cd: cdv, B: Bv, seg: segv}))
    log.add(mv.sympy_equal(rho_v, sp.Rational(3, 40), "rho = 3/40 = 0.075"))
    eta_v = sp.simplify(rho_v / (1 + rho_v))
    log.add(mv.sympy_equal(eta_v, sp.Rational(3, 43), "eta = 3/43 = 0.06976744..."))
    tp_v = sp.simplify((S / B).subs({S: Sv, B: Bv}))
    td_v = sp.simplify(Nv * cdv)
    tt_v = tp_v + td_v
    tc_v = tp_v + cdv
    beff_v = sp.simplify((B / (1 + rho)).subs({B: Bv, rho: rho_v}))
    gain_v = sp.simplify(tt_v / tc_v)
    log.add(mv.sympy_equal(tp_v, sp.Rational(16384, 100000000), "T_payload = 163.84 us"))
    log.add(mv.sympy_equal(td_v, sp.Rational(12288, 10**9), "T_desc = 12.288 us"))
    log.add(mv.sympy_equal(beff_v, Bv * sp.Rational(40, 43), "B_eff = 6.4 GB/s * 40/43 = 5.953488372093023 GB/s"))
    log.add(mv.sympy_equal(sp.simplify(gain_v - tt_v / tc_v), 0, "ganho = T_total/T_coalescido"))
    log.add(mv.sympy_positive(gain_v - 1, "ganho > 1"))
    log.add(mv.sympy_equal(sp.Integer(16) * Nv, sp.Integer(4096), "16 B x 256 = 4096 B de descritores"))

    # Z3 bounds and integer coverage.
    Sz, segz, cdz, Bz = z3.Reals("Sz segz cdz Bz")
    Nz = Sz / segz
    tdz = Nz * cdz
    tpz = Sz / Bz
    etaz = tdz / (tpz + tdz)
    log.add(mv.z3_prove(
        z3.Implies(z3.And(Sz > 0, segz > 0, cdz > 0, Bz > 0), z3.And(etaz > 0, etaz < 1)),
        "Z3: 0 < eta = T_desc/T_total < 1 para parametros positivos",
    ))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(Sz > 0, segz > 0, cdz > 0, Bz > 0), Sz / (tpz + tdz) == Bz / (1 + cdz * Bz / segz)),
        "Z3: S/(S/B + N*cd) = B/(1 + cd*B/seg)",
    ))
    t0z, cdz2, nz = z3.Reals("t0z cdz2 nz")
    gz = (t0z + nz * cdz2) / (t0z + cdz2)
    log.add(mv.z3_prove(
        z3.Implies(z3.And(t0z > 0, cdz2 > 0, nz >= 1), z3.And(gz >= 1, nz - gz >= 0)),
        "Z3: 1 <= ganho de coalescencia <= N",
    ))
    n = z3.Int("n")
    log.add(mv.z3_prove(z3.Implies(z3.And(n >= 0, n * 4096 >= 1048576), n >= 256), "Z3: cobrir 1 MiB com 4 KiB exige >= 256 descritores"))
    log.add(mv.z3_prove(z3.And(256 * 4096 == 1048576, 256 * 16 == 4096), "Z3: 256*4096 = 1048576 e 256*16 = 4096"))
    log.add(mv.z3_prove(
        z3.And(z3.RealVal(3) / z3.RealVal(43) < z3.RealVal(1) / z3.RealVal(14),
               z3.RealVal(40) / z3.RealVal(43) < z3.RealVal(1)),
        "Z3: 3/43 < 1/14 e 40/43 < 1",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
