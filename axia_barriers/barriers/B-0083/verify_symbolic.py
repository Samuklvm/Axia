#!/usr/bin/env python3
"""B-0083 L2 - symbolic proof (SymPy + Z3) for APST NVMe state exit latency amortization."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0083:L2_symbolic")
    t_io, L, K = sp.symbols("t_io L K", positive=True)
    latK = t_io + L / K
    lat1 = t_io + L
    tax = (L / K) / latK
    Kstar = L / t_io
    gain = lat1 / latK

    log.add(mv.sympy_positive(-sp.diff(latK, K), "d L(K)/dK = -L/K^2 < 0: lote maior amortiza a saida"))
    log.add(mv.sympy_equal(sp.simplify(Kstar * t_io - L), 0, "K* = L / t_io"))
    log.add(mv.sympy_equal(sp.simplify(latK.subs(K, Kstar) - 2 * t_io), 0, "L(K*) = t_io + t_io = 2 t_io"))
    log.add(mv.sympy_equal(sp.simplify(tax.subs(K, Kstar) - sp.Rational(1, 2)), 0, "imposto em K* = 1/2"))
    log.add(mv.sympy_equal(sp.simplify(gain.subs(K, Kstar) - (Kstar + 1) / 2), 0, "ganho em K* = (K*+1)/2"))
    log.add(mv.sympy_equal(sp.simplify(tax - L / (K * t_io + L)), 0, "imposto(K) = L/(K t_io + L)"))
    log.add(mv.sympy_equal(sp.simplify(sp.Rational(1, 2) - tax - (K * t_io - L) / (2 * (K * t_io + L))), 0,
                           "1/2 - imposto = (K t_io - L)/(2(K t_io + L)): imposto <= 1/2 sse K >= K*"))
    log.add(mv.sympy_positive(sp.diff(latK, L), "dL(K)/dL = 1/K > 0"))

    # Exact scenario.
    tio_v = sp.Rational(1, 10000)
    Lv = sp.Rational(12, 1000)
    Kstar_v = sp.simplify(Lv / tio_v)
    lat1_v = sp.simplify((t_io + L).subs({t_io: tio_v, L: Lv}))
    lat120_v = sp.simplify((t_io + L / 120).subs({t_io: tio_v, L: Lv}))
    lat119_v = sp.simplify((t_io + L / 119).subs({t_io: tio_v, L: Lv}))
    tax1_v = sp.simplify((L / lat1).subs({t_io: tio_v, L: Lv}))
    tax120_v = sp.simplify(((L / 120) / (t_io + L / 120)).subs({t_io: tio_v, L: Lv}))
    gain_v = sp.simplify(lat1_v / lat120_v)
    log.add(mv.sympy_equal(Kstar_v, 120, "K* = 12 ms / 100 us = 120"))
    log.add(mv.sympy_equal(lat1_v, sp.Rational(121, 10000), "lat(1) = 12.1 ms"))
    log.add(mv.sympy_equal(lat120_v, sp.Rational(1, 5000), "lat(120) = 200 us"))
    log.add(mv.sympy_equal(lat119_v, tio_v + Lv / 119, "lat(119) = 100 us + 12 ms/119"))
    log.add(mv.sympy_equal(gain_v, sp.Rational(121, 2), "ganho = 121/2 = 60.5x"))
    log.add(mv.sympy_equal(tax1_v, sp.Rational(120, 121), "imposto N=1 = 120/121 = 0.9917355..."))
    log.add(mv.sympy_equal(tax120_v, sp.Rational(1, 2), "imposto K=120 = 1/2"))
    log.add(mv.sympy_positive(sp.Rational(12, 119) - sp.Rational(1, 10), "L/119 > t_io (12/119 ms > 1/10 ms): K=119 nao atinge 50%"))
    log.add(mv.sympy_equal(sp.simplify(1 / lat1_v), sp.Rational(10000, 121), "IOPS N=1 = 10000/121 = 82.6446"))
    log.add(mv.sympy_equal(sp.simplify(1 / lat120_v), 5000, "IOPS K=120 = 5000"))

    # Z3 proofs.
    tz, Lz, Kz = z3.Reals("tz Lz Kz")
    log.add(mv.z3_prove(
        z3.Implies(z3.And(tz > 0, Lz > 0, Kz > 0), z3.And(Lz / Kz > 0, Lz / Kz < tz + Lz / Kz)),
        "Z3: 0 < imposto = (L/K)/(t_io+L/K) < 1",
    ))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(tz > 0, Lz > 0, Kz > 0), Lz * Kz < Lz * (Kz + 1)),
        "Z3: lat(K+1) < lat(K) para L>0,K>0 (amortizacao estrita)",
    ))
    k = z3.Int("k")
    log.add(mv.z3_prove(
        z3.Implies(k >= 1, (12 * 10000 <= k * 1000) == (k >= 120)),
        "Z3: com L=12 ms e t_io=100 us, L/k <= t_io sse k >= 120",
    ))
    log.add(mv.z3_prove(
        z3.And(119 * 1000 < 12 * 10000, 120 * 1000 == 12 * 10000, 121 * 1000 > 12 * 10000),
        "Z3: k=119 nao atinge 1/2; k=120 atinge exatamente; k=121 supera",
    ))
    log.add(mv.z3_prove(
        z3.And(121 * 5000 * 2 == 121 * 10000, 121 * 2 == 242, 120 * 121 == 14520),
        "Z3: aritmetica racional exata do ganho 121/2 e do imposto 120/121",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
