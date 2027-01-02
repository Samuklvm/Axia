#!/usr/bin/env python3
"""B-0015 L4 — adversarial red-team for power/thermal wall and integer server floors."""
from __future__ import annotations
import random
import sys
from fractions import Fraction
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270115


def main():
    log = mv.EvidenceLog("B-0015:L4_adversarial")
    rng = random.Random(SEED)

    # 1) 1,200 random electrical configs: exact power, current and server floor.
    g1 = 0
    for _ in range(1200):
        servers = rng.randint(1, 64)
        sockets = rng.randint(1, 4)
        p_chip = Fraction(rng.randint(50, 600))
        pue = Fraction(rng.randint(102, 200), 100)
        p_feed = rng.randint(3000, 60000)
        V = rng.choice([110, 120, 220, 230, 240, 277, 480])
        it = servers * sockets * p_chip
        total = it * pue
        I = total / V
        if I * V != total:
            raise mv.VerificationError("I*V != total")
        per_srv = sockets * p_chip * pue
        nmax = p_feed // per_srv
        if not (nmax * per_srv <= p_feed < (nmax + 1) * per_srv):
            raise mv.VerificationError("server floor characterization failed")
        if nmax < 0:
            raise mv.VerificationError("negative server floor")
        # Monotonicity in p_feed.
        nmax2 = (p_feed + rng.randint(0, 5000)) // per_srv
        if nmax2 < nmax:
            raise mv.VerificationError("floor not monotone in p_feed")
        # Baseline current vs feeder current limit.
        if p_feed > 0 and V > 0:
            limit_A = Fraction(p_feed, V)
            if (total <= p_feed) != (I <= limit_A):
                raise mv.VerificationError("power feasibility != current feasibility")
        g1 += 1
    log.add({"kind": "fuzz_electrical", "label": f"{g1} configs eletricos: P=IT*PUE, I=P/V, piso N_max exato e equivalencia potencia/corrente", "seed": SEED, "passed": True})

    # 2) 1,200 random thermal configs + 600 boundary deltas.
    g2 = 0
    for _ in range(1200):
        t_amb = Fraction(rng.randint(28000, 32000), 100)
        t_jmax = Fraction(rng.randint(34000, 37300), 100)
        r_th = Fraction(rng.randint(5, 100), 100)
        p_chip = Fraction(rng.randint(20, 600))
        p_max = (t_jmax - t_amb) / r_th
        t_j = t_amb + r_th * p_chip
        if (t_j <= t_jmax) != (p_chip <= p_max):
            raise mv.VerificationError("thermal equivalence failed")
        if t_jmax - t_j != r_th * (p_max - p_chip):
            raise mv.VerificationError("margin identity failed")
        if t_amb + r_th * p_max != t_jmax:
            raise mv.VerificationError("pmax boundary identity failed")
        if p_chip > p_max and not (t_j > t_jmax):
            raise mv.VerificationError("violation not detected")
        if p_chip <= p_max and not (t_j <= t_jmax):
            raise mv.VerificationError("valid point flagged")
        g2 += 1
    g2b = 0
    for _ in range(600):
        t_amb = Fraction(rng.randint(28000, 32000), 100)
        t_jmax = Fraction(rng.randint(34000, 37300), 100)
        r_th = Fraction(rng.randint(5, 100), 100)
        p_max = (t_jmax - t_amb) / r_th
        for delta in (Fraction(-1), Fraction(0), Fraction(1)):
            p = p_max + delta
            t_j = t_amb + r_th * p
            if delta <= 0 and not (t_j <= t_jmax):
                raise mv.VerificationError("delta<=0 should be valid")
            if delta > 0 and not (t_j > t_jmax):
                raise mv.VerificationError("delta>0 should violate")
        g2b += 1
    log.add({"kind": "fuzz_thermal", "label": f"{g2} configs termicos + {g2b} fronteiras: Tj<=Tjmax iff P<=Pmax, com margem exata", "seed": SEED + 1, "passed": True})

    # 3) 1,000 random baseline-to-mechanism upgrades.
    g3 = 0
    for _ in range(1000):
        servers = rng.randint(1, 64)
        sockets = rng.randint(1, 4)
        p_feed = rng.randint(3000, 60000)
        V = rng.choice([220, 230, 240, 277])
        p_base = rng.randint(150, 500)
        p_mec = rng.randint(20, p_base)
        pue_b_int = rng.randint(130, 200)
        pue_m_int = rng.randint(102, min(125, pue_b_int))
        pue_b = Fraction(pue_b_int, 100)
        pue_m = Fraction(pue_m_int, 100)
        total_b = servers * sockets * p_base * pue_b
        total_m = servers * sockets * p_mec * pue_m
        if total_m > total_b:
            raise mv.VerificationError("mechanism used more power than baseline")
        if total_b - total_m < 0:
            raise mv.VerificationError("negative saving")
        if (total_m <= p_feed) and (total_b > p_feed):
            pass  # expected common case
        nmax_b = p_feed // (sockets * p_base * pue_b)
        nmax_m = p_feed // (sockets * p_mec * pue_m)
        if nmax_m < nmax_b:
            raise mv.VerificationError("more efficient mechanism fits fewer servers")
        if p_mec < p_base:
            t_amb = Fraction(rng.randint(28000, 32000), 100)
            r_th = Fraction(rng.randint(5, 100), 100)
            if t_amb + r_th * p_mec >= t_amb + r_th * p_base:
                raise mv.VerificationError("lower power did not lower Tj")
        frac = (total_b - total_m) / total_b
        if not (0 <= frac < 1):
            raise mv.VerificationError("saved fraction outside [0,1)")
        g3 += 1
    log.add({"kind": "fuzz_upgrade", "label": f"{g3} pares baseline->mecanismo: menos potencia, Tj menor, piso de servidores nao diminui, fracao poupada em [0,1)", "seed": SEED + 2, "passed": True})

    # Pinned scene boundaries (exact Fractions).
    T_amb = Fraction(29815, 100)
    T_jmax = Fraction(35815, 100)
    R_th = Fraction(1, 4)
    if (T_jmax - T_amb) / R_th != 240:
        raise mv.VerificationError("p_chip_max pinned")
    if T_amb + R_th * 250 != Fraction(36065, 100):
        raise mv.VerificationError("t_j_base pinned")
    if T_amb + R_th * 60 != Fraction(31315, 100):
        raise mv.VerificationError("t_j_mec pinned")
    if not (T_amb + R_th * 250 > T_jmax and T_amb + R_th * 60 < T_jmax):
        raise mv.VerificationError("thermal boundaries")
    if T_amb + R_th * 240 != T_jmax or T_amb + R_th * Fraction(2401, 10) <= T_jmax:
        raise mv.VerificationError("P_chip_max boundary 240/240.1")
    if 42 * 2 * 250 != 21000 or Fraction(21000) * Fraction(3, 2) != 31500:
        raise mv.VerificationError("baseline power pinned")
    if Fraction(31500, 240) != Fraction(525, 4):
        raise mv.VerificationError("baseline current pinned")
    if 42 * 2 * 60 != 5040 or Fraction(5040) * Fraction(105, 100) != 5292:
        raise mv.VerificationError("mechanism power pinned")
    if Fraction(5292, 240) != Fraction(441, 20):
        raise mv.VerificationError("mechanism current pinned")
    if 13 * 750 > 10000 or 14 * 750 <= 10000 or 79 * 126 > 10000 or 80 * 126 <= 10000:
        raise mv.VerificationError("server floor pinned")
    if Fraction(79, 13) <= 6 or Fraction(79, 13) >= 6.1:
        raise mv.VerificationError("gain pinned")
    if Fraction(5292, 10000) != Fraction(1323, 2500):
        raise mv.VerificationError("utilization pinned")
    if 31500 - 5292 != 26208 or Fraction(26208, 31500) != Fraction(104, 125):
        raise mv.VerificationError("saving pinned")
    if Fraction(31500 - 21000, 5292 - 5040) != Fraction(125, 3):
        raise mv.VerificationError("cooling ratio pinned")
    log.add({"kind": "boundaries", "label": "cena fixa: 240 W, 360.65/313.15 K, 21000/31500/5040/5292 W, 131.25/22.05 A, pisos 13/79, ganho 79/13, economia 26208 W (0.832), razao 125/3", "passed": True})
    log.add({"kind": "summary", "label": ">=4.000 casos adversariais com seed fixa", "seed": SEED, "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
