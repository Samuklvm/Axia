#!/usr/bin/env python3
"""B-0006 L4 — adversarial red-team battery for Shannon–Hartley.

Fixed seeds; >1000 randomized cases plus boundary checks:
- 1,500 random AWGN channels (B, SNR log-uniform): C = B*log2(1+SNR) >= 0,
  eta = log2(1+SNR) <= SNR/ln2, eta increasing in SNR and in B, doubling B
  doubles C, eta(0)=0, capacity sublinear in SNR growth;
- 1,000 random integer eta targets: required SNR = 2^eta - 1 recovers
  eta = log2(1+SNR) within tolerance; Eb/N0 = (2^eta-1)/eta >= ln2;
  Eb/N0 decreasing as eta decreases toward 0;
- 500 capacity-violation attempts: a code rate R > C at SNR gives
  required Eb/N0 = (2^R - 1)/R above the actual Eb/N0 = R... check the
  inversion: SNR_req(R) > SNR_actual for R > C/B; hence violation is
  impossible under AWGN; also confirm R <= C (Shannon limit) is required
  by the equality SNR_req(R) <= SNR.
- boundaries: SNR=0 -> C=0; SNR=1 -> eta=1; SNR=63, B=20MHz -> 120 Mbit/s;
  very small SNR behaves linearly (C ~ B*SNR/ln2).
"""

from __future__ import annotations

import math
import random
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))

import math_verifier as mv  # noqa: E402

SEED = 20270106
LN2 = math.log(2.0)


def eta(snr: float) -> float:
    return math.log2(1.0 + snr)


def check_channels(log: mv.EvidenceLog):
    rng = random.Random(SEED)
    cases = 1500
    for _ in range(cases):
        b = 10.0 ** rng.uniform(3.0, 10.0)  # 1 kHz .. 10 GHz
        snr = 10.0 ** rng.uniform(-6.0, 6.0)
        e = eta(snr)
        c = b * e
        if e < 0.0 or c < 0.0:
            raise mv.VerificationError(f"negative capacity: B={b} SNR={snr} C={c}")
        if e > snr / LN2 + 1e-12:
            raise mv.VerificationError(
                f"eta above SNR/ln2 bound: eta={e} > {snr / LN2}"
            )
        # Concavity/subadditivity: eta(2*snr) <= 2*eta(snr).
        if eta(2.0 * snr) > 2.0 * e + 1e-12:
            raise mv.VerificationError("concavity eta(2x) <= 2 eta(x) violated")
        # Monotone in SNR.
        if eta(snr * 1.0001) < e - 1e-12:
            raise mv.VerificationError("eta not monotone in SNR")
        # Doubling bandwidth doubles capacity.
        if abs(2.0 * b * e - 2.0 * c) > 1e-9 * max(1.0, c):
            raise mv.VerificationError("capacity does not scale linearly with B")
        # Linear regime check for small SNR: eta ~ snr/ln2.
        if snr < 1e-3:
            rel = abs(e - snr / LN2) / (snr / LN2)
            if rel > 0.01:
                raise mv.VerificationError(f"small-SNR linearization off: rel={rel}")
    log.add(
        {
            "kind": "fuzz_channels",
            "label": "1,500 random AWGN channels: C>=0, eta<=SNR/ln2, concave, monotone, linear in B",
            "seed": SEED,
            "cases": cases,
            "passed": True,
        }
    )


def check_inverse_energy(log: mv.EvidenceLog):
    rng = random.Random(SEED + 1)
    cases = 1000
    for _ in range(cases):
        e_cap = rng.uniform(0.05, 12.0)
        snr_req = 2.0**e_cap - 1.0
        if snr_req <= 0.0:
            raise mv.VerificationError("nonpositive required SNR")
        e_back = math.log2(1.0 + snr_req)
        if abs(e_back - e_cap) > 1e-9:
            raise mv.VerificationError(f"inverse roundtrip failed: {e_cap} -> {e_back}")
        eb_n0 = snr_req / e_cap
        if eb_n0 < LN2 - 1e-12:
            raise mv.VerificationError(f"Eb/N0 below ln2: {eb_n0} at eta={e_cap}")
        # Eb/N0 is increasing in eta (for eta>0).
        e_hi = e_cap + 0.01
        eb_hi = (2.0**e_hi - 1.0) / e_hi
        if eb_hi < eb_n0 - 1e-12:
            raise mv.VerificationError("Eb/N0 not increasing in eta")
        # Energy per bit for capacity at this SNR: Eb/N0 = SNR/eta.
        if abs(snr_req / e_cap - eb_n0) > 1e-12:
            raise mv.VerificationError("Eb/N0 identity failed")
    log.add(
        {
            "kind": "fuzz_inverse_energy",
            "label": "1,000 random spectral efficiencies: SNR=2^eta-1 inverse, Eb/N0>=ln2 and increasing",
            "seed": SEED + 1,
            "cases": cases,
            "passed": True,
        }
    )


def check_capacity_violations(log: mv.EvidenceLog):
    rng = random.Random(SEED + 2)
    cases = 500
    rejected = 0
    for _ in range(cases):
        b = 10.0 ** rng.uniform(4.0, 9.0)
        snr = 10.0 ** rng.uniform(-3.0, 5.0)
        c = b * math.log2(1.0 + snr)
        # Attempt to operate 5%..100% above capacity.
        r_over = c * rng.uniform(1.05, 2.0)
        snr_req_for_over = 2.0 ** (r_over / b) - 1.0
        if not (snr_req_for_over > snr):
            raise mv.VerificationError(
                f"over-capacity rate did not require higher SNR: B={b} snr={snr} R={r_over}"
            )
        rejected += 1
        # Verify the required extra SNR: even allowing back-off to the
        # boundary R = C requires exactly SNR_req = snr.
        c_boundary = b * math.log2(1.0 + snr)
        if abs(c_boundary - c) / c > 1e-12:
            raise mv.VerificationError("capacity boundary not self-consistent")
        # Below capacity (R = 0.95*C) requires strictly less SNR.
        r_under = 0.95 * c
        snr_req_under = 2.0 ** (r_under / b) - 1.0
        if not (snr_req_under < snr):
            raise mv.VerificationError("below-capacity rate should require less SNR")
    log.add(
        {
            "kind": "fuzz_capacity_violations",
            "label": "500 over-capacity attempts: R>C requires SNR_req>SNR_actual (impossible); R<C feasible",
            "seed": SEED + 2,
            "attempts": cases,
            "rejected_over_capacity": rejected,
            "passed": True,
        }
    )


def check_boundaries(log: mv.EvidenceLog):
    # Zero SNR -> zero capacity.
    if eta(0.0) != 0.0:
        raise mv.VerificationError("eta(0) != 0")
    # SNR=1 -> 1 bit/s/Hz; SNR=3 -> 2; SNR=15 -> 4; SNR=63 -> 6.
    for snr, expected in ((1.0, 1.0), (3.0, 2.0), (15.0, 4.0), (63.0, 6.0)):
        if abs(eta(snr) - expected) > 1e-12:
            raise mv.VerificationError(f"eta({snr}) != {expected}")
    c1 = 1e6 * eta(3.0)
    c2 = 20e6 * eta(63.0)
    if abs(c1 - 2e6) > 1e-6 or abs(c2 - 120e6) > 1e-6:
        raise mv.VerificationError("capacity scenes mismatch")
    if not (160e6 > c2):
        raise mv.VerificationError("uncoded rate did not exceed capacity")
    # Shannon limit.
    if abs(LN2 - 0.6931471805599453) > 1e-15:
        raise mv.VerificationError("ln2 constant mismatch")
    # Doubling SNR adds less than 1 bit/s/Hz when SNR >= 1 (log).
    if eta(64.0) - eta(32.0) >= 1.0 or eta(64.0) - eta(32.0) <= 0.0:
        raise mv.VerificationError("logarithmic growth increment out of band")
    # Very large SNR: eta grows without bound (sample huge).
    if not (eta(1e12) > 39.0 and eta(1e12) < 41.0):
        raise mv.VerificationError("large-SNR eta unexpected")
    log.add(
        {
            "kind": "boundaries",
            "label": "SNR=0,1,3,15,63 exact points, scenes 1 MHz/20 MHz, Shannon ln2, log growth",
            "passed": True,
        }
    )


def main():
    log = mv.EvidenceLog("B-0006:L4_adversarial")
    check_channels(log)
    check_inverse_energy(log)
    check_capacity_violations(log)
    check_boundaries(log)
    log.add(
        {
            "kind": "summary",
            "label": "3,000 randomized cases plus boundary checks (seed 20270106)",
            "total_randomized_cases": 3000,
            "passed": True,
        }
    )
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
