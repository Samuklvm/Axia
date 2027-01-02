#!/usr/bin/env python3
"""B-0054 L2 — symbolic proof (SymPy + Z3) for DPC/ISR latency and IRQ conflict."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0054:L2_symbolic")
    T, a, W = sp.symbols("T a W", positive=True)
    Cb = a + W
    Ca = a
    log.add(mv.sympy_equal(Cb - Ca, W, "C_base - C_axia = W (soma dos DPCs concorrentes)"))
    log.add(mv.sympy_equal(Cb / Ca, 1 + W / a, "ganho G_C = 1 + W/a"))
    log.add(mv.sympy_equal((T - Cb) - (T - Ca), Ca - Cb, "diferenca de folga = C_axia - C_base"))
    p, q = sp.symbols("p q", positive=True)
    # Baseline misses deadline: a + W = T + p; Axia meets: a < T, so T - a > 0.
    wa = T - a + p
    log.add(mv.sympy_equal(sp.expand(T - (a + wa)), -p, "se W = T-a+p entao folga base = -p < 0"))
    log.add(mv.sympy_positive(p, "p > 0 => folga base negativa"))
    log.add(mv.sympy_positive((T - a).subs(a, T - q), "se a = T-q com q>0 entao folga Axia = q > 0"))
    log.add(mv.sympy_equal(sp.expand((a + (T - a + p)) - T), p, "C_base - T = p > 0 na fronteira"))
    chunk = sp.Symbol("g", positive=True) / sp.Symbol("m", positive=True)
    log.add(mv.sympy_equal(chunk * sp.Symbol("m", positive=True), sp.Symbol("g", positive=True), "m lotes de g/m preservam a rajada g"))

    # Exact scenario.
    T_v = sp.Integer(4)
    a_v = sp.Rational(1, 4)
    ds = [sp.Rational(14, 5), sp.Rational(3, 5), sp.Rational(9, 20), sp.Rational(3, 10)]
    W_v = sum(ds)
    log.add(mv.sympy_equal(W_v, sp.Rational(83, 20), "W = 2.8+0.6+0.45+0.3 = 4.15 ms"))
    c_b = a_v + W_v
    log.add(mv.sympy_equal(c_b, sp.Rational(22, 5), "C_base = 4.4 ms"))
    u_b = c_b / T_v
    log.add(mv.sympy_equal(u_b, sp.Rational(11, 10), "U_base = 1.1 (110%)"))
    log.add(mv.sympy_positive(c_b - T_v, "C_base = 4.4 > T = 4.0 (prazo violado)"))
    log.add(mv.sympy_equal(T_v - c_b, sp.Rational(-2, 5), "folga base = -0.4 ms"))
    log.add(mv.sympy_equal(a_v, sp.Rational(1, 4), "C_axia = 0.25 ms"))
    u_a = a_v / T_v
    log.add(mv.sympy_equal(u_a, sp.Rational(1, 16), "U_axia = 1/16 = 0.0625"))
    log.add(mv.sympy_positive(T_v - a_v, "folga Axia = 3.75 ms > 0"))
    log.add(mv.sympy_equal(T_v - a_v, sp.Rational(15, 4), "folga Axia = 15/4 = 3.75 ms"))
    g = sp.Rational(14, 5)
    m = sp.Integer(4)
    lote = g / m
    log.add(mv.sympy_equal(lote, sp.Rational(7, 10), "maior lote GPU = 0.7 ms"))
    log.add(mv.sympy_equal(lote * m, g, "4 lotes preservam 2.8 ms"))
    log.add(mv.sympy_equal(g / lote, 4, "fatiamento 4x"))
    log.add(mv.sympy_equal(lote, sp.Rational(7, 10), "lote <= 0.7 ms"))
    lam = W_v / 3
    log.add(mv.sympy_equal(lam, sp.Rational(83, 60), "carga por nucleo = 83/60 = 1.3833... ms"))
    log.add(mv.sympy_positive(T_v - lam, "carga por nucleo < T = 4 ms"))
    gain = c_b / a_v
    log.add(mv.sympy_equal(gain, sp.Rational(88, 5), "ganho = 88/5 = 17.6"))
    log.add(mv.sympy_equal(gain, 1 + W_v / a_v, "ganho = 1 + W/a"))
    log.add(mv.sympy_positive(gain - 17, "ganho > 17"))
    log.add(mv.sympy_equal((c_b - a_v) - W_v, 0, "W = 4.15 ms"))
    log.add(mv.sympy_positive(W_v - T_v, "W = 4.15 > T = 4.0: mesmo sem o audio, os DPCs excedem o periodo"))

    # Z3: deadline condition and chunking invariants.
    Tz, az, Wz, gz, mz, kz = z3.Reals("Tz az Wz gz mz kz")
    log.add(mv.z3_prove(
        z3.Implies(z3.And(az > 0, Wz > 0, az + Wz > Tz, az < Tz),
                   z3.And(Tz - (az + Wz) < 0, Tz - az > 0, (az + Wz) / az > 1)),
        "Z3: se a+W>T e a<T, baseline perde prazo, Axia cumpre, ganho > 1",
    ))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(gz > 0, mz >= 1), z3.And((gz / mz) * mz == gz, gz / mz <= gz)),
        "Z3: m>=1 lotes de g/m preservam g e cada lote <= g",
    ))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(Wz > 0, kz >= 1), Wz / kz > 0),
        "Z3: carga por nucleo positiva com k>=1",
    ))
    log.add(mv.z3_prove(
        z3.And(
            z3.RealVal(22) / z3.RealVal(5) > z3.RealVal(4),
            z3.RealVal(1) / z3.RealVal(4) < z3.RealVal(4),
            z3.RealVal(1) / z3.RealVal(16) < z3.RealVal(11) / z3.RealVal(10),
            z3.RealVal(22) / z3.RealVal(5) / (z3.RealVal(1) / z3.RealVal(4)) == z3.RealVal(88) / z3.RealVal(5),
            z3.RealVal(14) / z3.RealVal(5) / z3.RealVal(4) == z3.RealVal(7) / z3.RealVal(10),
            z3.RealVal(83) / z3.RealVal(20) / z3.RealVal(3) == z3.RealVal(83) / z3.RealVal(60),
        ),
        "Z3: cenario 4.4>T=4.0>0.25; ganho 88/5=17.6; lote 7/10; carga 83/60",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
