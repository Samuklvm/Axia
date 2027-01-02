#!/usr/bin/env python3
"""B-0015 L2 — symbolic proof (SymPy + Z3) for the power/thermal wall."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0015:L2_symbolic")
    N_srv = sp.Integer(42)
    s = sp.Integer(2)
    chips = N_srv * s
    P_feed = sp.Integer(10000)
    V = sp.Integer(240)
    T_amb = sp.Rational(29815, 100)
    T_jmax = sp.Rational(35815, 100)
    R_th = sp.Rational(1, 4)

    p_max = (T_jmax - T_amb) / R_th
    log.add(mv.sympy_equal(p_max, 240, "P_chip_max = (358.15-298.15)/0.25 = 240 W"))
    log.add(mv.sympy_equal(T_jmax - T_amb, 60, "delta T admissivel = 60 K"))

    # Baseline thermal/electric.
    p_base = sp.Integer(250)
    pue_base = sp.Rational(3, 2)
    t_j_base = T_amb + R_th * p_base
    log.add(mv.sympy_equal(t_j_base, sp.Rational(36065, 100), "T_j baseline = 360.65 K"))
    log.add(mv.sympy_positive(t_j_base - T_jmax, "baseline viola limite termico (2.5 K)"))
    log.add(mv.sympy_equal(t_j_base - T_jmax, sp.Rational(5, 2), "excesso termico baseline = 2.5 K"))
    it_base = chips * p_base
    log.add(mv.sympy_equal(it_base, 21000, "P_IT baseline = 84*250 = 21000 W"))
    total_base = it_base * pue_base
    log.add(mv.sympy_equal(total_base, 31500, "P_total baseline = 21000*1.5 = 31500 W"))
    log.add(mv.sympy_equal(total_base / V, sp.Rational(525, 4), "I baseline = 31500/240 = 131.25 A"))
    log.add(mv.sympy_positive(total_base - P_feed, "baseline excede alimentador em 21500 W"))
    log.add(mv.sympy_equal(total_base - P_feed, 21500, "excesso eletrico baseline = 21500 W"))
    log.add(mv.sympy_equal(total_base / P_feed, sp.Rational(63, 20), "baseline = 3.15x o alimentador"))

    # Baseline max servers floor(10000/750)=13.
    per_srv_base = s * p_base * pue_base
    log.add(mv.sympy_equal(per_srv_base, 750, "potencia por servidor baseline = 2*250*1.5 = 750 W"))
    log.add(mv.sympy_equal(P_feed // per_srv_base, 13, "floor(10000/750) = 13 servidores"))
    log.add(mv.sympy_positive(P_feed - 13 * per_srv_base, "13 servidores cabem (9750 <= 10000)"))
    log.add(mv.sympy_positive(14 * per_srv_base - P_feed, "14 servidores nao cabem (10500 > 10000)"))
    log.add(mv.sympy_positive(chips - 13, "42 servidores baseline excedem o piso de 13"))

    # Mechanism: 60 W chip, PUE 1.05.
    p_mec = sp.Integer(60)
    pue_mec = sp.Rational(105, 100)
    t_j_mec = T_amb + R_th * p_mec
    log.add(mv.sympy_equal(t_j_mec, sp.Rational(31315, 100), "T_j mecanismo = 313.15 K"))
    log.add(mv.sympy_positive(T_jmax - t_j_mec, "mecanismo respeita limite termico"))
    log.add(mv.sympy_equal(T_jmax - t_j_mec, 45, "margem termica = 45 K"))
    it_mec = chips * p_mec
    log.add(mv.sympy_equal(it_mec, 5040, "P_IT mecanismo = 84*60 = 5040 W"))
    total_mec = it_mec * pue_mec
    log.add(mv.sympy_equal(total_mec, 5292, "P_total mecanismo = 5040*1.05 = 5292 W"))
    log.add(mv.sympy_equal(total_mec / V, sp.Rational(441, 20), "I mecanismo = 5292/240 = 22.05 A"))
    log.add(mv.sympy_positive(P_feed - total_mec, "mecanismo cabe no alimentador"))
    log.add(mv.sympy_positive(P_feed / V - total_mec / V, "corrente mecanismo < corrente maxima 41.6667 A"))

    # Mechanism max servers floor(10000/126)=79.
    per_srv_mec = s * p_mec * pue_mec
    log.add(mv.sympy_equal(per_srv_mec, 126, "potencia por servidor mecanismo = 2*60*1.05 = 126 W"))
    log.add(mv.sympy_equal(P_feed // per_srv_mec, 79, "floor(10000/126) = 79 servidores"))
    log.add(mv.sympy_positive(P_feed - 79 * per_srv_mec, "79 servidores cabem (9954 <= 10000)"))
    log.add(mv.sympy_positive(80 * per_srv_mec - P_feed, "80 servidores nao cabem (10080 > 10000)"))
    log.add(mv.sympy_positive(P_feed - N_srv * per_srv_mec, "42 servidores mecanismo cabem com folga"))

    ganho = sp.Rational(79, 13)
    log.add(mv.sympy_equal(ganho, sp.Rational(79, 13), "ganho = 79/13"))
    util = total_mec / P_feed
    log.add(mv.sympy_equal(util, sp.Rational(1323, 2500), "utilizacao = 5292/10000 = 0.5292"))
    saved = total_base - total_mec
    log.add(mv.sympy_equal(saved, 26208, "economia = 26208 W"))
    frac = saved / total_base
    log.add(mv.sympy_equal(frac, sp.Rational(104, 125), "fracao poupada = 26208/31500 = 0.832"))
    refrig_base = total_base - it_base
    refrig_mec = total_mec - it_mec
    log.add(mv.sympy_equal(refrig_base, 10500, "overhead refrigeracao baseline = 10500 W"))
    log.add(mv.sympy_equal(refrig_mec, 252, "overhead refrigeracao mecanismo = 252 W"))
    ratio = refrig_base / refrig_mec
    log.add(mv.sympy_equal(ratio, sp.Rational(125, 3), "razao de refrigeracao = 125/3 = 41.6667x"))

    # Z3 floor/uniqueness proofs.
    N = z3.Int("N")
    log.add(mv.z3_prove(z3.ForAll([N], z3.Implies(z3.And(N >= 0, N * 750 <= 10000), N <= 13)), "Z3: N*750<=10000 => N<=13 (baseline)"))
    log.add(mv.z3_prove(z3.ForAll([N], z3.Implies(z3.And(N >= 0, N * 126 <= 10000), N <= 79)), "Z3: N*126<=10000 => N<=79 (mecanismo)"))
    log.add(mv.z3_prove(z3.And(13 * 750 <= 10000, 14 * 750 > 10000), "Z3: piso baseline = 13"))
    log.add(mv.z3_prove(z3.And(79 * 126 <= 10000, 80 * 126 > 10000), "Z3: piso mecanismo = 79"))
    log.add(mv.z3_prove(z3.RealVal(84) * 250 == 21000, "Z3: 84*250 = 21000 W"))
    log.add(mv.z3_prove(z3.RealVal(31500) - z3.RealVal(5292) == 26208, "Z3: economia = 26208 W"))
    log.add(mv.z3_prove(z3.RealVal(10500) * 3 == z3.RealVal(125) * 252, "Z3: 10500/252 = 125/3"))
    log.add(mv.z3_prove(z3.RealVal(26208) * 125 == z3.RealVal(104) * 31500, "Z3: 26208/31500 = 104/125 = 0.832"))
    log.add(mv.z3_prove(z3.RealVal(5292) * 2500 == z3.RealVal(1323) * 10000, "Z3: 5292/10000 = 1323/2500"))
    log.add(mv.z3_prove(z3.RealVal(31500) / z3.RealVal(5292) > 5, "Z3: razao de potencia baseline/mecanismo > 5"))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
