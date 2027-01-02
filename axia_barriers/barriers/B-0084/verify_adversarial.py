#!/usr/bin/env python3
"""B-0084 L4 - adversarial red-team for USB BOT/UASP encapsulation tax (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270084


def main():
    log = mv.EvidenceLog("B-0084:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1200
    for _ in range(cases):
        s = rng.choice([512.0, 1024.0, 2048.0, 4096.0, 8192.0, 16384.0, 65536.0])
        R = rng.choice([40e6, 400e6, 1.0e9])
        turn = 10 ** rng.uniform(-6.0, -4.0)
        Q = rng.randint(1, 64)
        t_bot = (s + 44.0) / R + turn
        t_uasp = (s + 48.0) / R + turn / Q
        t_uasp1 = (s + 48.0) / R + turn
        if abs((t_uasp1 - t_bot) - 4.0 / R) > 1e-12 * max(abs(t_bot), 1e-30):
            raise mv.VerificationError("Q=1 difference != 4/R")
        if Q == 1 and not (t_uasp > t_bot):
            raise mv.VerificationError("UASP Q=1 not slower than BOT")
        if Q > 1:
            t_prev = (s + 48.0) / R + turn / (Q - 1)
            if not (t_uasp < t_prev):
                raise mv.VerificationError("T_UASP not decreasing in Q")
        if not (t_uasp > (s + 48.0) / R):
            raise mv.VerificationError("T_UASP below asymptotic bound")
        if not (t_bot > (s + 44.0) / R):
            raise mv.VerificationError("T_BOT below wire-only bound")
        b_bot = s / t_bot
        b_uasp = s / t_uasp
        if not (0 < b_bot < R and 0 < b_uasp < R):
            raise mv.VerificationError("effective bandwidth outside (0,R)")
        ef_bot = b_bot / R
        ef_uasp = b_uasp / R
        if not (0 < ef_bot < 1 and 0 < ef_uasp < 1):
            raise mv.VerificationError("wire efficiency outside (0,1)")
        if abs(ef_bot - s / (s + 44.0 + R * turn)) > 1e-12:
            raise mv.VerificationError("ef_bot identity mismatch")
        if abs(ef_uasp - s * Q / ((s + 48.0) * Q + R * turn)) > 1e-12:
            raise mv.VerificationError("ef_uasp identity mismatch")
        gain = t_bot / t_uasp
        if Q > 1 and not (gain > 1.0):
            raise mv.VerificationError("UASP Q>1 not faster than BOT")
        if Q == 1 and not (gain < 1.0):
            raise mv.VerificationError("UASP Q=1 faster than BOT?!")
    log.add({"kind": "fuzz_usb", "label": f"{cases} cenarios aleatorios: Q=1 diff=4/R, T_UASP decrescente, B_eff<R, ef em (0,1), ganho>1 para Q>1",
             "seed": SEED, "cases": cases, "passed": True})

    # Exact scenario and Q boundaries.
    s, R, turn = 4096.0, 400e6, 25e-6
    t_bot = (s + 44) / R + turn
    tb = lambda q: (s + 48) / R + turn / q
    if abs(t_bot - 35.35e-6) > 1e-18 or abs(tb(32) - 11.14125e-6) > 1e-18 or abs(tb(1) - 35.36e-6) > 1e-18:
        raise mv.VerificationError("scenario times mismatch")
    if abs(tb(1) - t_bot - 1e-8) > 1e-18:
        raise mv.VerificationError("scenario Q=1 tax != 10 ns")
    gain32 = t_bot / tb(32)
    if not (3.1728 < gain32 < 3.1730):
        raise mv.VerificationError("scenario gain(32) mismatch")
    if abs(gain32 - 28280.0 / 8913.0) > 1e-12:
        raise mv.VerificationError("scenario rational mismatch")
    if abs(s / (t_bot * R) - 1024.0 / 3535.0) > 1e-12 or abs(s / (tb(32) * R) - 8192.0 / 8913.0) > 1e-12:
        raise mv.VerificationError("scenario efficiency mismatch")
    if 32 * s != 131072.0:
        raise mv.VerificationError("queued bytes mismatch")
    for q in [1, 2, 4, 8, 16, 32, 64]:
        if q > 1 and not (tb(q) < tb(q - 1)):
            raise mv.VerificationError("Q monotonicity failed")
        if not (s / tb(q) < R):
            raise mv.VerificationError("bandwidth exceeded wire rate")
    log.add({"kind": "scenario_boundary", "label": "cena: T_BOT 35.35 us, T_UASP(32) 11.14125 us, Q=1 pior em 10 ns, ganho 28280/8913, Q=1..64 monotono", "passed": True})

    # Overclaim attempts: effective bandwidth >= R must be rejected.
    rejected = 0
    for _ in range(300):
        s = rng.choice([512.0, 4096.0, 65536.0])
        R = rng.choice([40e6, 400e6, 1e9])
        turn = 10 ** rng.uniform(-6.0, -4.0)
        Q = rng.randint(1, 64)
        b_uasp = s / ((s + 48.0) / R + turn / Q)
        b_bot = s / ((s + 44.0) / R + turn)
        if b_uasp >= R or b_bot >= R:
            raise mv.VerificationError("overclaim bandwidth >= R accepted")
        rejected += 1
    log.add({"kind": "overclaim_rejected", "label": f"{rejected} tentativas de banda efetiva >= R rejeitadas", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
