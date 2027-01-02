#!/usr/bin/env python3
"""B-0083 L4 - adversarial red-team for APST NVMe exit latency amortization (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270083


def main():
    log = mv.EvidenceLog("B-0083:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1200
    for _ in range(cases):
        t_io = 10 ** rng.uniform(-5.0, -3.0)
        kstar_target = rng.uniform(1.02, 500.0)
        L = t_io * kstar_target
        kstar = L / t_io
        # Strict decrease with batch size.
        lat_a = t_io + L / 1.0
        lat_b = t_io + L / 2.0
        lat_c = t_io + L / 10.0
        if not (lat_a > lat_b > lat_c > t_io):
            raise mv.VerificationError("latency not strictly decreasing / bounded below by t_io")
        tax = (L / kstar) / (t_io + L / kstar)
        if abs(tax - 0.5) > 1e-10:
            raise mv.VerificationError("tax at continuous K* is not 1/2")
        gain_star = (t_io + L) / (t_io + L / kstar)
        if abs(gain_star - (kstar + 1.0) / 2.0) > 1e-9 * gain_star:
            raise mv.VerificationError("gain at K* != (K*+1)/2")
        if not (0.0 < tax < 1.0):
            raise mv.VerificationError("tax outside (0,1)")
        # Minimal integer batch K with exit share <= 50% is ceil(K*).
        kmin = math.ceil(kstar - 1e-12)
        if kmin > 1:
            tax_prev = (L / (kmin - 1)) / (t_io + L / (kmin - 1))
            if not (tax_prev > 0.5):
                raise mv.VerificationError("previous batch already <= 50%")
        tax_min = (L / kmin) / (t_io + L / kmin)
        if tax_min > 0.5 + 1e-12:
            raise mv.VerificationError("minimal batch does not reach <= 50%")
        # Batch total = K*t_io + L.
        total = kmin * (t_io + L / kmin)
        if abs(total - (kmin * t_io + L)) > 1e-12 * total:
            raise mv.VerificationError("batch total mismatch")
    log.add({"kind": "fuzz_apst", "label": f"{cases} cenarios aleatorios: lat estritamente decrescente, imposto em (0,1), K*=L/t_io com imposto 1/2, K_min=ceil(K*)",
             "seed": SEED, "cases": cases, "passed": True})

    # Scenario boundaries.
    t_io = 0.0001
    L = 0.012
    lat = lambda k: t_io + L / k
    if abs(lat(1) - 0.0121) > 1e-15 or abs(lat(120) - 0.0002) > 1e-15:
        raise mv.VerificationError("scenario latency mismatch")
    if abs(lat(1) / lat(120) - 60.5) > 1e-9:
        raise mv.VerificationError("scenario gain mismatch")
    tax = lambda k: (L / k) / lat(k)
    if tax(119) <= 0.5 or abs(tax(120) - 0.5) > 1e-15 or tax(121) >= 0.5:
        raise mv.VerificationError("K=119/120/121 boundary mismatch")
    if abs(1 / lat(1) - 10000 / 121) > 1e-9 or abs(1 / lat(120) - 5000) > 1e-9:
        raise mv.VerificationError("scenario IOPS mismatch")
    log.add({"kind": "scenario_boundary", "label": "cena: K*=120; K=119 imposto>50%, K=120 =50%, K=121 <50%; ganho 60.5x; 5000 IOPS", "passed": True})

    # Overclaim attempts: tax >= 1 or K=119 meeting 50% must be rejected.
    rejected = 0
    for _ in range(300):
        t_io = 10 ** rng.uniform(-5.0, -3.0)
        L = t_io * rng.uniform(0.5, 200.0)
        for k in [1, 2, 3, 7, 119]:
            tax = (L / k) / (t_io + L / k)
            if tax >= 1.0:
                raise mv.VerificationError("overclaim tax >= 1 accepted")
            if k < L / t_io - 1e-12 and tax <= 0.5:
                raise mv.VerificationError("overclaim K < K* with tax <= 0.5 accepted")
            rejected += 1
    log.add({"kind": "overclaim_rejected", "label": f"{rejected} tentativas de imposto>=1 ou K<K* com imposto<=50% rejeitadas", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
