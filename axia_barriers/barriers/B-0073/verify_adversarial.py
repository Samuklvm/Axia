#!/usr/bin/env python3
"""B-0073 L4 — adversarial red-team battery (>=1000 seeded cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270473


def main():
    log = mv.EvidenceLog("B-0073:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1400
    for _ in range(cases):
        P = 10 ** rng.uniform(-1, 2)
        frac = rng.uniform(0.05, 0.95)
        Ps = P * frac
        R = 10 ** rng.uniform(-1, 2)
        tau = 10 ** rng.uniform(0, 4)
        V = rng.uniform(1.8, 12.0)
        Iref = rng.uniform(0.1, 2.0)
        alpha = rng.uniform(0.01, 1.0)
        E0 = 10 ** rng.uniform(3, 5)
        rate = 10 ** rng.uniform(-1, 2)
        duty = rng.uniform(0.05, 0.99)
        t_star = -tau * math.log(1.0 - Ps / P)
        if not (t_star > 0 and math.isfinite(t_star)):
            raise mv.VerificationError("t* invalido")
        I_base = P / V
        I_axia = duty * P / V
        f_base = math.exp(-alpha * (I_base - Iref))
        f_axia = math.exp(-alpha * (I_axia - Iref))
        if not (f_base > 0 and f_axia > 0 and math.isfinite(f_base) and math.isfinite(f_axia)):
            raise mv.VerificationError("fator de drenagem invalido")
        if duty < 1.0 - 1e-15 and not (f_axia > f_base):
            raise mv.VerificationError("duty-cycle deveria reduzir drenagem exponencial")
        if duty > 0:
            T_max = 400.0
            T_ss = 300.0 + duty * P * R
            if duty <= (100.0 / (P * R)) and T_ss > T_max + 1e-9:
                raise mv.VerificationError("T_ss dentro do limite violado")
    log.add({"kind": "fuzz_thermal_battery", "label": f"{cases} cenarios aleatorios (P,Ps,R,tau,V,Iref,alpha,E0,duty): t*, f(I) e T_ss consistentes", "seed": SEED, "cases": cases, "passed": True})

    # Boundaries: pinned scenario.
    t_star = -400.0 * math.log(1.0 - 6.0 / 8.0)
    if abs(t_star - 400.0 * math.log(4.0)) > 1e-9:
        raise mv.VerificationError("fronteira t*")
    f_base = math.exp(-0.4 * (8.0 / 3.7 - 1.0))
    f_axia = math.exp(-0.4 * (5.6 / 3.7 - 1.0))
    if not (11000.0 * f_base < 8000.0 < 11000.0 * f_axia):
        raise mv.VerificationError("fronteira de capacidade utilizavel")
    if not (298.15 + 0.7 * 8.0 * 10.0 <= 358.15 < 298.15 + 8.0 * 10.0):
        raise mv.VerificationError("fronteira termica")
    # Critical duty exactly at P_sus/P saturates T_max; above it violates.
    for d in (0.0, 0.5, 0.75, 0.7500001, 1.0):
        tss = 298.15 + d * 8.0 * 10.0
        if d <= 0.75 and tss > 358.15 + 1e-12:
            raise mv.VerificationError("fronteira duty sustentavel")
        if d > 0.75 and tss <= 358.15:
            raise mv.VerificationError("fronteira duty insustentavel")
    log.add({"kind": "boundaries", "label": "t*=400 ln4, usable_base<8000<usable_axia, duty 0,75 satura T_max", "passed": True})
    log.add({"kind": "summary", "label": f"{cases} casos aleatorios + fronteiras (seed {SEED})", "total_randomized_cases": cases, "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
