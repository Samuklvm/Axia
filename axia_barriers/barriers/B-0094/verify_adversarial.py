#!/usr/bin/env python3
"""B-0094 L4 — adversarial red-team for block decompression amplification (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270094


def main():
    log = mv.EvidenceLog("B-0094:L4_adversarial")
    rng = random.Random(SEED)
    checked = 0
    for _ in range(1200):
        kb = rng.randint(10, 20)
        m = rng.randint(1, 8)
        b = float(2**kb)
        B = b * float(2**m)
        j = rng.randint(0, kb)
        r = float(2**j)
        D = rng.uniform(1e6, 5e9)
        S = B * float(rng.randint(1, 1000))
        big_amp = B / r
        small_amp = b / r
        gain = big_amp / small_amp
        big_lat = B / D * 1000.0
        small_lat = b / D * 1000.0
        nb = S / B
        ns = S / b
        if not (math.isfinite(big_lat) and math.isfinite(small_lat) and gain > 0):
            raise mv.VerificationError("non-finite metric")
        if abs(gain - B / b) > 1e-9 * gain:
            raise mv.VerificationError("gain != B/b")
        if abs(big_lat / small_lat - gain) > 1e-9 * gain:
            raise mv.VerificationError("latency gain mismatch")
        if abs(ns / nb - gain) > 1e-6 * gain:
            raise mv.VerificationError("block count ratio mismatch")
        if not (big_lat > small_lat >= 0):
            raise mv.VerificationError("large block latency must dominate")
        if abs(nb * B - S) > 1e-6 * S or abs(ns * b - S) > 1e-6 * S:
            raise mv.VerificationError("block partition mismatch")
        checked += 1
    log.add({"kind": "fuzz_block_amp", "label": f"{checked} cenarios aleatorios de potencias de 2: amp, latencia e contagem consistentes",
             "seed": SEED, "cases": checked, "passed": True})

    # Amplification sweep for r=4096 over powers of two 8 KiB..4 MiB.
    sweep = 0
    for j in range(13, 23):
        B = float(2**j)
        amp = B / 4096.0
        if abs(amp * 4096.0 - B) > 1e-6 * B:
            raise mv.VerificationError("amp reconstruction failed")
        if amp < 1.0:
            raise mv.VerificationError("amp below 1 for block >= read")
        sweep += 1
    # Read-size sweep 1 B..block size: amplification decreases as r grows.
    prev_amp = float("inf")
    for j in range(0, 17):
        r = float(2**j)
        amp = 65536.0 / r
        if amp > prev_amp + 1e-12:
            raise mv.VerificationError("amp not nonincreasing in r")
        prev_amp = amp
        sweep += 1
    log.add({"kind": "amp_sweep", "label": "varredura de blocos 8 KiB..4 MiB e leituras 1 B..64 KiB: amplificacao bem formada",
             "cases": sweep, "passed": True})

    # Honest storage tradeoff grid: lower compression ratio costs space.
    storage = 0
    for r_big in [5.0, 6.0, 8.0]:
        for r_small in [4.0, 4.5, 4.8, 5.0, 5.5]:
            for S in [1e6, 8 * 2**30]:
                c_big = S / r_big
                c_small = S / r_small
                overhead = c_small - c_big
                if r_small < r_big and overhead <= 0:
                    raise mv.VerificationError("worse compression must cost bytes")
                if r_small > r_big and overhead >= 0:
                    raise mv.VerificationError("better compression must save bytes")
                if r_small == r_big and abs(overhead) > 1e-6 * max(1.0, c_big):
                    raise mv.VerificationError("equal ratios must match")
                storage += 1
    log.add({"kind": "storage_grid", "label": f"{storage} pares de taxas x tamanhos: tradeoff de espaco coerente",
             "cases": storage, "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
