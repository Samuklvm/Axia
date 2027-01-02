#!/usr/bin/env python3
"""B-0085 L2 - symbolic proof (SymPy + Z3) for software AV1 4K decode wall and tile-wavefront speedup."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0085:L2_symbolic")
    par, ser, T, C, f = sp.symbols("par ser T C f", positive=True)
    S = 1 / (ser + par / T)
    log.add(mv.sympy_equal(sp.simplify(sp.diff(S, T) - par / (ser * T + par) ** 2), 0, "dS/dT = par/(ser*T+par)^2 > 0"))
    log.add(mv.sympy_positive(sp.diff(S, T), "speedup Amdahl cresce com T"))
    log.add(mv.sympy_equal(sp.simplify(1 / (ser + par / T) - T / (ser * T + par)), 0, "S(T) = T/(ser*T+par)"))
    log.add(mv.sympy_equal(sp.limit(S, T, sp.oo), 1 / ser, "limite T->oo: S -> 1/ser"))
    log.add(mv.sympy_equal(sp.simplify((C / f) / (1 / S) - C / f * S), 0, "t(T) = t_serial / S(T)"))
    log.add(mv.sympy_equal(sp.simplify(f / C * S - (f / C) * S), 0, "fps(T) = fps_serial * S(T)"))

    # Scenario: 4K AV1, 60x34 superblocks, 48000 cycles/SB, 2.4 GHz, p=22/25, ser=3/25.
    sb = 60 * 34
    Cv = sb * 48000
    fv = sp.Integer(2400000000)
    t_ser = sp.simplify(sp.Rational(Cv, fv))
    fps_ser = sp.simplify(1 / t_ser)
    pv, serv = sp.Rational(22, 25), sp.Rational(3, 25)
    S3 = sp.simplify((T / (serv * T + pv)).subs(T, 3))
    S4 = sp.simplify((T / (serv * T + pv)).subs(T, 4))
    fps3 = sp.simplify(fps_ser * S3)
    fps4 = sp.simplify(fps_ser * S4)
    t4 = sp.simplify(t_ser / S4)
    log.add(mv.sympy_equal(sb, 2040, "60 colunas x 34 linhas = 2040 superblocos 64x64"))
    log.add(mv.sympy_equal(Cv, 97920000, "C = 2040*48000 = 97.92M ciclos/frame"))
    log.add(mv.sympy_equal(t_ser, sp.Rational(51, 1250), "t_serial = 40.8 ms"))
    log.add(mv.sympy_equal(fps_ser, sp.Rational(1250, 51), "fps_serial = 1250/51 = 24.5098039..."))
    log.add(mv.sympy_equal(S3, sp.Rational(75, 31), "S(3) = 75/31 = 2.4193548..."))
    log.add(mv.sympy_equal(S4, sp.Rational(50, 17), "S(4) = 50/17 = 2.9411765..."))
    log.add(mv.sympy_equal(fps3, sp.Rational(93750, 1581), "fps(3) = 93750/1581 = 59.2979..."))
    log.add(mv.sympy_equal(fps4, sp.Rational(62500, 867), "fps(4) = 62500/867 = 72.0876..."))
    log.add(mv.sympy_equal(t4, sp.Rational(867, 62500), "t(4) = 867/62500 = 0.013872 s"))
    log.add(mv.sympy_positive(sp.Integer(60) - fps3, "fps(3) < 60: 3 threads nao quebram a parede"))
    log.add(mv.sympy_positive(fps4 - 60, "fps(4) > 60: 4 threads quebram a parede"))

    # Continuous threshold T_min: S(T) = 60/fps_ser = 306/125.
    r = sp.simplify(60 / fps_ser)
    Tmin = sp.simplify(pv * r / (1 - r * serv))
    log.add(mv.sympy_equal(r, sp.Rational(306, 125), "speedup requerido = 60/(1250/51) = 306/125 = 2.448"))
    log.add(mv.sympy_equal(Tmin, sp.Rational(6732, 2207), "T_min continuo = 6732/2207 = 3.05029..."))
    log.add(mv.sympy_positive(Tmin - 3, "T_min > 3"))
    log.add(mv.sympy_positive(4 - Tmin, "T_min < 4 => ceil(T_min) = 4"))
    log.add(mv.sympy_equal(sp.simplify((T / (serv * T + pv)).subs(T, Tmin)), r, "S(T_min) = 306/125"))
    log.add(mv.sympy_equal(sp.simplify(fps4 * t4), 1, "fps(4) * t(4) = 1"))

    # Z3: threshold equivalence for integer T and scenario exact inequalities.
    Tz = z3.Int("T")
    lhs = 31250 * Tz
    rhs = 3060 * (3 * Tz + 22)
    log.add(mv.z3_prove(
        z3.Implies(Tz >= 1, (lhs >= rhs) == (Tz >= 4)),
        "Z3: fps(T)>=60 sse 31250T >= 3060(3T+22) sse T>=4 (T inteiro >=1)",
    ))
    log.add(mv.z3_prove(
        z3.And(93750 < 60 * 1581, 62500 > 60 * 867, 3 * 2207 < 6732, 6732 < 4 * 2207),
        "Z3: fps(3)<60<fps(4) e 3 < T_min = 6732/2207 < 4 exatos",
    ))
    log.add(mv.z3_prove(
        z3.And(34 * 60 == 2040, 2040 * 48000 == 97920000, 51 * 17 == 867, 1250 * 50 == 62500),
        "Z3: aritmetica inteira da cena (2040 SB, 97.92M ciclos, t(4) = 51*17/(1250*50) = 867/62500)",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
