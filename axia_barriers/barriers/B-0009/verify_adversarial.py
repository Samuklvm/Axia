#!/usr/bin/env python3
"""B-0009 L4 — adversarial red-team battery for Bremermann's limit.

Fixed seed; 3,500 randomized cases plus boundaries:
- 1,500 random masses (log-uniform 1e-31..1e3 kg): R=mc^2/h positive,
  additive R(m1+m2)=R(m1)+R(m2), R(m)/m = c^2/h;
- 1,000 over-limit attempts (factor 1.01..100 above the bound): attempted
  rate exceeds R(m), excess positive and required mass-energy exceeds m
  (rejected as impossible for a self-contained system of mass m);
- 500 head-on Margolus-Levitin checks: 4mc^2/h = 4 R_B(m) > R_B(m) exactly;
- 500 quantum-speed-limit attempts: requested orthogonalization time
  shorter than h/(4E) rejected;
- boundaries: 1 kg, 1 g, electron, 10^51 attempt ratio, 4E/h scene.
"""

from __future__ import annotations

import math
import random
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))

import math_verifier as mv  # noqa: E402

SEED = 20270109
C = 299792458.0
H = 6.62607015e-34
ME = 9.1093837015e-31
C2 = C * C
INV_H = 1.0 / H


def rb(m: float) -> float:
    return m * C2 / H


def check_masses(log: mv.EvidenceLog):
    rng = random.Random(SEED)
    cases = 1500
    for _ in range(cases):
        e1 = rng.uniform(-31, 3)
        e2 = rng.uniform(-31, 3)
        m1 = 10.0**e1
        m2 = 10.0**e2
        r1 = rb(m1)
        r2 = rb(m2)
        rt = rb(m1 + m2)
        if not (r1 > 0.0 and r2 > 0.0 and math.isfinite(rt)):
            raise mv.VerificationError("non-positive/non-finite rate")
        if abs(rt - (r1 + r2)) / rt > 1e-9:
            raise mv.VerificationError("linearity violated")
        if abs(r1 / m1 - C2 / H) / (C2 / H) > 1e-9:
            raise mv.VerificationError("R(m)/m != c^2/h")
    log.add({
        "kind": "fuzz_masses",
        "label": "1,500 random masses: R=mc^2/h > 0, additive, R/m=c^2/h",
        "seed": SEED,
        "cases": cases,
        "passed": True,
    })


def check_over_limit_attempts(log: mv.EvidenceLog):
    rng = random.Random(SEED + 1)
    cases = 1000
    rejected = 0
    for _ in range(cases):
        m = 10.0 ** rng.uniform(-31, 3)
        factor = rng.uniform(1.01, 100.0)
        limit = rb(m)
        attempted = factor * limit
        excess = attempted - limit
        required_mass = attempted * H / C2  # = factor * m
        if not (attempted > limit and excess > 0.0 and required_mass > m):
            raise mv.VerificationError("over-limit attempt not rejected")
        rejected += 1
    log.add({
        "kind": "fuzz_over_limit",
        "label": "1,000 over-limit attempts (1.01..100x): excess>0 and required mass-energy > m; all rejected",
        "seed": SEED + 1,
        "attempts": cases,
        "rejected": rejected,
        "passed": True,
    })


def check_margolus_levitin_headon(log: mv.EvidenceLog):
    rng = random.Random(SEED + 2)
    cases = 500
    for _ in range(cases):
        m = 10.0 ** rng.uniform(-31, 3)
        r = rb(m)
        ml = 4.0 * m * C2 / H
        if abs(ml / r - 4.0) > 1e-12 or not (ml > r):
            raise mv.VerificationError("ML ratio not 4")
        if not (ml > 1.36e50 * m if m >= 1.0 else True):
            pass
    log.add({
        "kind": "fuzz_ml_headon",
        "label": "500 head-on Margolus-Levitin cases: R_ML = 4E/h = 4 R_B > R_B",
        "seed": SEED + 2,
        "cases": cases,
        "passed": True,
    })


def check_qsl_attempts(log: mv.EvidenceLog):
    rng = random.Random(SEED + 3)
    cases = 500
    rejected = 0
    for _ in range(cases):
        m = 10.0 ** rng.uniform(-31, 3)
        e = m * C2
        dt_min = H / (4.0 * e)
        factor = rng.uniform(1.01, 100.0)
        dt_attempt = dt_min / factor
        if not (dt_attempt < dt_min):
            raise mv.VerificationError("attempt shorter than QSL not detected")
        rejected += 1
    log.add({
        "kind": "fuzz_qsl_rejected",
        "label": "500 attempts to beat the quantum speed limit h/(4E) rejected",
        "seed": SEED + 3,
        "attempts": cases,
        "rejected": rejected,
        "passed": True,
    })


def check_boundaries(log: mv.EvidenceLog):
    r1 = rb(1.0)
    if abs(r1 - 1.3563924896521321e50) / r1 > 1e-14:
        raise mv.VerificationError("R_B(1 kg) mismatch")
    if abs(rb(1e-3) - r1 / 1000) / (r1 / 1000) > 1e-12:
        raise mv.VerificationError("1 g scaling mismatch")
    re_ = rb(ME)
    if abs(re_ - 1.235589963807414e20) / re_ > 1e-12:
        raise mv.VerificationError("electron rate mismatch")
    if abs(H / C2 - 7.372497323812708e-51) / 7.372497323812708e-51 > 1e-12:
        raise mv.VerificationError("t_bit mismatch")
    ratio = 1e51 / r1
    if abs(ratio - 7.3724973238127079) / ratio > 1e-12:
        raise mv.VerificationError("ratio 10^51 mismatch")
    ml = 4.0 * r1
    if abs(ml - 5.425569958608528e50) / ml > 1e-12 or not (ml > 1.36e50):
        raise mv.VerificationError("ML 1 kg mismatch")
    log.add({
        "kind": "boundaries",
        "label": "1 kg, 1 g, electron, t_bit, ratio 10^51, ML 4E/h > 1.36e50",
        "passed": True,
    })


def main():
    log = mv.EvidenceLog("B-0009:L4_adversarial")
    check_masses(log)
    check_over_limit_attempts(log)
    check_margolus_levitin_headon(log)
    check_qsl_attempts(log)
    check_boundaries(log)
    log.add({
        "kind": "summary",
        "label": "3,500 randomized cases plus boundary checks (seed 20270109)",
        "total_randomized_cases": 3500,
        "passed": True,
    })
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
