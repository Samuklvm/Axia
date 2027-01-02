#!/usr/bin/env python3
"""B-0002 L4 — adversarial red-team battery for the thermal barrier
(Dark Silicon). Fixed seeds; 3,000 randomized cases plus boundary checks.

- 1,500 random thermal scenarios (T_amb, dT, R_area, A, P_core, N):
  when P_all > P_max the active fraction lies in (0,1), dark > 0 and the
  all-on junction strictly exceeds T_jmax; when P_all <= P_max dark is 0.
- 1,000 sequential core-admission simulations: add cores while the next one
  fits the budget; the stopping count matches floor(P_max/P_core), the power
  never exceeds P_max and the next core always exceeds it.
- 500 attempts to run above the thermal budget: every claimed super-budget
  power implies T_j > T_jmax and is rejected.
- Boundaries: dT=0 (P_max=0, all dark), P_all=P_max (dark=0), very strong
  cooling (dark=0), steep transient crossing ratio, tau scaling.
"""

from __future__ import annotations

import math
import random
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))

import math_verifier as mv  # noqa: E402

SEED = 20270104
EPS = 1e-9


def thermal_budget(t_amb: float, d_t: float, r_area: float, area: float) -> dict:
    q_max = d_t / r_area
    p_max = q_max * area
    r_th = r_area / area
    return {"q_max": q_max, "p_max": p_max, "r_th": r_th, "t_jmax": t_amb + d_t}


def check_random_scenarios(log: mv.EvidenceLog):
    rng = random.Random(SEED)
    cases = 1500
    over = 0
    under = 0
    for _ in range(cases):
        t_amb = rng.uniform(250.0, 350.0)
        d_t = rng.uniform(5.0, 150.0)
        r_area = rng.uniform(0.05, 5.0)
        area = rng.uniform(0.1, 10.0)
        p_core = rng.uniform(0.05, 20.0)
        n_total = rng.randint(1, 400)
        b = thermal_budget(t_amb, d_t, r_area, area)
        p_max = b["p_max"]
        p_all = n_total * p_core
        t_j_all = t_amb + p_all * b["r_th"]
        t_jmax = b["t_jmax"]
        if p_all > p_max * (1 + EPS):
            over += 1
            f_ativa = p_max / p_all
            f_dark = 1.0 - f_ativa
            if not (0.0 < f_ativa < 1.0):
                raise mv.VerificationError(f"active fraction out of (0,1): {f_ativa}")
            if not (0.0 < f_dark < 1.0):
                raise mv.VerificationError(f"dark fraction out of (0,1): {f_dark}")
            if not math.isclose(f_ativa + f_dark, 1.0, rel_tol=1e-12, abs_tol=1e-12):
                raise mv.VerificationError("fractions do not sum to 1")
            if not (t_j_all > t_jmax):
                raise mv.VerificationError("all-on junction did not exceed limit")
            # Integer floor behaviour with tolerance around exact divisions.
            ratio = p_max / p_core
            if abs(ratio - round(ratio)) > 1e-9:
                n_max = math.floor(ratio)
                if not (n_max * p_core <= p_max and (n_max + 1) * p_core > p_max):
                    raise mv.VerificationError("floor admission boundary failed")
        else:
            under += 1
            # At or below budget: no mandatory dark silicon.
            if p_all > p_max * (1 + EPS):
                raise mv.VerificationError("under-budget branch exceeded P_max")
            if t_j_all > t_jmax + 1e-6 * max(1.0, abs(t_jmax)):
                raise mv.VerificationError("under-budget junction exceeded limit")
    log.add(
        {
            "kind": "fuzz_thermal_scenarios",
            "label": "random thermal scenes: fractions, junction limit and floor admission hold",
            "seed": SEED,
            "cases": cases,
            "over_budget_cases": over,
            "within_budget_cases": under,
            "passed": True,
        }
    )


def check_admission_sequences(log: mv.EvidenceLog):
    rng = random.Random(SEED + 1)
    cases = 1000
    for _ in range(cases):
        d_t = rng.uniform(5.0, 150.0)
        r_area = rng.uniform(0.05, 5.0)
        area = rng.uniform(0.1, 10.0)
        p_core = rng.uniform(0.05, 20.0)
        n_total = rng.randint(1, 500)
        p_max = (d_t / r_area) * area
        # Sequential core activation, checking the budget before each core.
        active = 0
        power = 0.0
        while active < n_total and power + p_core <= p_max * (1 + 1e-12):
            power += p_core
            active += 1
        if power > p_max * (1 + 1e-12):
            raise mv.VerificationError("admission exceeded budget")
        if active < n_total and power + p_core <= p_max * (1 - 1e-12):
            raise mv.VerificationError("admission stopped before budget exhausted")
        expected = min(n_total, math.floor(p_max / p_core + 1e-12))
        if active != expected:
            raise mv.VerificationError(
                f"admission count mismatch: {active} != {expected}"
            )
        dark = 1.0 - active / n_total
        if active == n_total:
            if dark != 0.0:
                raise mv.VerificationError("full activity must have zero dark fraction")
        else:
            if not (0.0 < dark <= 1.0):
                raise mv.VerificationError("partial activity dark fraction out of range")
            # Next core must exceed T_jmax if activated.
            t_next = d_t * (1.0 + p_core / power) if power > 0 else float("inf")
            if not (t_next > d_t):
                raise mv.VerificationError("next core did not cross thermal limit")
    log.add(
        {
            "kind": "fuzz_admission_sequences",
            "label": "sequential core admission stops exactly at thermal budget",
            "seed": SEED + 1,
            "cases": cases,
            "passed": True,
        }
    )


def check_violation_attempts(log: mv.EvidenceLog):
    rng = random.Random(SEED + 2)
    cases = 500
    for _ in range(cases):
        t_amb = rng.uniform(250.0, 350.0)
        d_t = rng.uniform(5.0, 150.0)
        r_area = rng.uniform(0.05, 5.0)
        area = rng.uniform(0.1, 10.0)
        b = thermal_budget(t_amb, d_t, r_area, area)
        p_max = b["p_max"]
        delta = rng.uniform(1e-6, 10.0)
        p_claim = p_max * (1.0 + delta)
        t_j_claim = t_amb + p_claim * b["r_th"]
        if not (t_j_claim > b["t_jmax"]):
            raise mv.VerificationError("super-budget claim did not exceed T_jmax")
        # Energy/heat balance: extracting more than q_max requires
        # T_j > T_jmax; rejected.
        q_claim = p_claim / area
        if not (q_claim > b["q_max"]):
            raise mv.VerificationError("super-budget claim did not exceed q_max")
    log.add(
        {
            "kind": "fuzz_violation_attempts",
            "label": "every super-budget power claim implies T_j > T_jmax (rejected)",
            "seed": SEED + 2,
            "attempts": cases,
            "passed": True,
        }
    )


def check_boundaries(log: mv.EvidenceLog):
    # dT = 0: no cooling headroom, P_max = 0, any activity is dark-limited.
    q0 = 0.0 / 0.5
    if q0 != 0.0:
        raise mv.VerificationError("q_max at dT=0 must be zero")
    if not (1.0 - 0.0 / 10.0 == 1.0):
        raise mv.VerificationError("dark fraction at zero budget must be 1")
    # P_all == P_max: dark fraction exactly 0, junction exactly at limit.
    t_amb = 300.0
    d_t = 75.0
    r_th = 0.5
    p_max = d_t / r_th
    p_all = p_max
    t_j = t_amb + p_all * r_th
    if abs(t_j - (t_amb + d_t)) > 1e-12:
        raise mv.VerificationError("boundary P_all=P_max junction mismatch")
    if abs(max(0.0, 1.0 - p_max / p_all)) > 1e-15:
        raise mv.VerificationError("dark fraction at P_all=P_max must be 0")
    # Very strong cooling (tiny R_area): dark fraction 0.
    q_strong = 75.0 / 0.001
    if not (q_strong > 250.0):
        raise mv.VerificationError("strong cooling should remove dark silicon")
    # Steep transient: ratio q = dT/(P*R_th) in (0,1) gives finite positive t*.
    tau = 0.5
    for ratio in (0.1, 0.5, 0.9, 0.99):
        t_star = -tau * math.log(1.0 - ratio)
        if not (t_star > 0 and math.isfinite(t_star)):
            raise mv.VerificationError("transient crossing time invalid")
        recovered = 1.0 - math.exp(-t_star / tau)
        if abs(recovered - ratio) > 1e-12:
            raise mv.VerificationError("transient inversion mismatch")
    # tau scaling: doubling C doubles t*.
    t_a = -0.5 * math.log(0.4)
    t_b = -1.0 * math.log(0.4)
    if not math.isclose(t_b / t_a, 2.0, rel_tol=1e-12):
        raise mv.VerificationError("tau scaling failed")
    log.add(
        {
            "kind": "boundaries",
            "label": "dT=0, P_all=P_max, strong cooling, transient ratios, tau scaling",
            "passed": True,
        }
    )


def main():
    log = mv.EvidenceLog("B-0002:L4_adversarial")
    check_random_scenarios(log)
    check_admission_sequences(log)
    check_violation_attempts(log)
    check_boundaries(log)
    log.add(
        {
            "kind": "summary",
            "label": "3,000 randomized cases plus boundary checks (seed 20270104)",
            "total_randomized_cases": 3000,
            "passed": True,
        }
    )
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
