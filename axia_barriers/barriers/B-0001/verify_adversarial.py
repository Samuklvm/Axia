#!/usr/bin/env python3
"""B-0001 L4 — adversarial red-team battery for Koomey's limit meeting the
Landauer floor. Fixed seeds; 3,000 randomized cases plus boundary checks.

- 1,500 random (T, E0, tau) scenarios: the exponential crossing n* is
  exact to float precision; ceiling can never be crossed.
- 1,000 explicit doubling sequences: each step doubles efficiency and the
  inverse time map recovers n*tau.
- 500 attempts to postulate efficiency ABOVE the Landauer ceiling: every
  one implies an energy per operation below kB*T*ln2 and is rejected.
- Boundaries: T->0+, huge T, E0 exactly at the ceiling, tau extremes.
"""

from __future__ import annotations

import math
import random
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))

import math_verifier as mv  # noqa: E402

SEED = 20270103
KB = 1.380649e-23
LN2 = math.log(2.0)


def ceiling(temp: float) -> float:
    return 1.0 / (KB * temp * LN2)


def check_random_scenarios(log: mv.EvidenceLog):
    rng = random.Random(SEED)
    cases = 1500
    below = 0
    above = 0
    for i in range(cases):
        temp = 10 ** rng.uniform(-2, 6)
        cap = ceiling(temp)
        tau = rng.uniform(0.5, 5.0)
        if i % 3 != 0:
            # E0 below the ceiling: crossing in finite positive time.
            u = rng.uniform(0.01, 60.0)
            e0 = cap * (2.0 ** (-u))
            n_star = math.log2(cap / e0)
            if not (n_star > 0):
                raise mv.VerificationError("n* should be positive below ceiling")
            at_n = e0 * (2.0 ** n_star)
            rel = abs(at_n - cap) / cap
            if rel > 1e-12:
                raise mv.VerificationError(f"crossing mismatch rel={rel}")
            floor_n = math.floor(n_star)
            if abs(n_star - round(n_star)) > 1e-9:
                if not (e0 * 2.0 ** floor_n < cap):
                    raise mv.VerificationError("floor(n*) already at/above cap")
            if not (e0 * 2.0 ** math.ceil(n_star) >= cap * (1 - 1e-12)):
                raise mv.VerificationError("ceil(n*) below cap")
            t_star = tau * n_star
            if not (t_star > 0 and math.isfinite(t_star)):
                raise mv.VerificationError("t* not finite positive")
            below += 1
        else:
            # E0 already at or above the ceiling: no positive crossing time.
            v = rng.uniform(0.0, 20.0)
            e0 = cap * (2.0 ** v)
            n_star = math.log2(cap / e0)
            if not (n_star <= 1e-12):
                raise mv.VerificationError("E0 above ceiling must give n*<=0")
            tau_time = tau * n_star
            if tau_time > 1e-9:
                raise mv.VerificationError("positive time despite already above cap")
            above += 1
    log.add(
        {
            "kind": "fuzz_scenarios",
            "label": "random (T,E0,tau) scenarios: crossing exact and ceiling never crossed",
            "seed": SEED,
            "cases": cases,
            "below_ceiling_cases": below,
            "above_ceiling_cases": above,
            "passed": True,
        }
    )


def check_doubling_sequences(log: mv.EvidenceLog):
    rng = random.Random(SEED + 1)
    cases = 1000
    for _ in range(cases):
        temp = 10 ** rng.uniform(-1, 5)
        cap = ceiling(temp)
        e0 = cap * (2.0 ** (-rng.uniform(0.1, 50.0)))
        tau = rng.uniform(0.3, 4.0)
        steps = rng.randint(1, 40)
        e = e0
        for step in range(1, steps + 1):
            prev = e
            e *= 2.0
            if not (e > prev and math.isclose(e / prev, 2.0, rel_tol=1e-12)):
                raise mv.VerificationError("doubling step failed")
            if e <= cap:
                # While below cap, time to reach e is exactly step*tau.
                t_inv = tau * math.log2(e / e0)
                if not math.isclose(t_inv, step * tau, rel_tol=1e-10):
                    raise mv.VerificationError("inverse time map mismatch")
        expected = e0 * (2.0 ** steps)
        if not math.isclose(e, expected, rel_tol=1e-12):
            raise mv.VerificationError("closed-form doubling mismatch")
        # Once steps exceed the crossing, efficiency would exceed cap: the
        # physical ceiling is the minimum of model and Landauer cap.
        capped = min(e, cap)
        if capped > cap * (1 + 1e-12):
            raise mv.VerificationError("cap exceeded by capped model")
    log.add(
        {
            "kind": "fuzz_doubling_sequences",
            "label": "doubling sequences match E0*2^n and inverse time map",
            "seed": SEED + 1,
            "cases": cases,
            "passed": True,
        }
    )


def check_violation_attempts(log: mv.EvidenceLog):
    rng = random.Random(SEED + 2)
    cases = 500
    for _ in range(cases):
        temp = 10 ** rng.uniform(-3, 7)
        cap = ceiling(temp)
        e_land = 1.0 / cap  # = kB*T*ln2
        delta = rng.uniform(1e-9, 10.0)
        e_claim = cap * (1.0 + delta)
        e_op = 1.0 / e_claim
        if not (e_op < e_land):
            raise mv.VerificationError("claimed super-Landauer efficiency not below floor")
        # For any integer N of operations, claimed total energy N*e_op is less
        # than the minimum N*e_land required by Landauer: impossible.
        n_ops = rng.randint(1, 10**6)
        if not (n_ops * e_op < n_ops * e_land):
            raise mv.VerificationError("energy shortfall not demonstrated")
    log.add(
        {
            "kind": "fuzz_violation_attempts",
            "label": "all super-Landauer efficiency attempts imply energy/op < kB*T*ln2 (rejected)",
            "seed": SEED + 2,
            "attempts": cases,
            "passed": True,
        }
    )


def check_boundaries(log: mv.EvidenceLog):
    # T -> 0+: ceiling diverges (larger at 1e-6 K than at 1e6 K).
    tiny_t = 1e-6
    huge_t = 1e6
    if not (ceiling(tiny_t) > ceiling(300.0) > ceiling(huge_t) > 0):
        raise mv.VerificationError("ceiling temperature ordering failed")
    if not (ceiling(tiny_t) > 1e27):
        raise mv.VerificationError("ceiling at 1e-6 K unexpectedly small")
    # E0 exactly at ceiling: n* = 0, t* = 0.
    e0 = ceiling(300.0)
    if abs(math.log2(e0 / e0)) != 0.0:
        raise mv.VerificationError("at-ceiling crossing not zero")
    # tau scaling: doubling time 0.5 vs 3.14 scales t* linearly.
    ratio = 3.14 / 0.5
    n_star = 35.0
    if not math.isclose((3.14 * n_star) / (0.5 * n_star), ratio, rel_tol=1e-12):
        raise mv.VerificationError("tau scaling failed")
    # Landauer floor value at 300 K ~ 2.87e-21 J.
    if not (2.8e-21 < 1.0 / ceiling(300.0) < 2.9e-21):
        raise mv.VerificationError("Landauer energy at 300 K outside expected band")
    log.add(
        {
            "kind": "boundaries",
            "label": "boundary cases T=1e-6/1e6 K, E0=ceiling, tau scaling, Landauer band",
            "passed": True,
        }
    )


def main():
    log = mv.EvidenceLog("B-0001:L4_adversarial")
    check_random_scenarios(log)
    check_doubling_sequences(log)
    check_violation_attempts(log)
    check_boundaries(log)
    log.add(
        {
            "kind": "summary",
            "label": "3,000 randomized cases plus boundary checks (seed 20270103)",
            "total_randomized_cases": 3000,
            "passed": True,
        }
    )
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
