#!/usr/bin/env python3
"""B-0074 L4 — adversarial red-team battery (>=1000 seeded cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270474


def main():
    log = mv.EvidenceLog("B-0074:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1400
    for _ in range(cases):
        masters = rng.randint(1, 16)
        per_master = 10 ** rng.uniform(6, 11)
        beat = rng.choice([16.0, 32.0, 64.0, 128.0])
        freq = 10 ** rng.uniform(7, 10)
        a = rng.randint(1, 4)
        burst = rng.randint(1, 16)
        demand = masters * per_master
        cap1 = beat * freq / (a + 1)
        capb = beat * freq * burst / (a + burst)
        if burst > 1 and not (capb > cap1):
            raise mv.VerificationError("rajada deveria superar beat unico")
        if burst == 1 and abs(capb - cap1) > 1e-6 * cap1:
            raise mv.VerificationError("burst=1 deveria igualar baseline")
        if not (capb < beat * freq * (1 + 1e-12)):
            raise mv.VerificationError("capacidade efetiva excedeu largura bruta")
        if abs((demand / beat) / (demand / (beat * burst)) - burst) > 1e-9:
            raise mv.VerificationError("reducao de transacoes != burst")
        rho = demand / capb
        delivered = demand if rho <= 1 else capb
        if delivered > demand * (1 + 1e-12) or delivered > capb * (1 + 1e-12):
            raise mv.VerificationError("vazao entregue excede demanda ou capacidade")
        if rho <= 1 and delivered != demand:
            raise mv.VerificationError("regime nao saturado deveria entregar demanda")
        if rho > 1 and delivered != capb:
            raise mv.VerificationError("regime saturado deveria entregar capacidade")
    log.add({"kind": "fuzz_fabric", "label": f"{cases} cenarios aleatorios (masters, beat, freq, addr, burst): capacidades, saturacao e coalescencia", "seed": SEED, "cases": cases, "passed": True})

    # Boundaries for the pinned scenario.
    cap1 = 64.0 * 1e9 / 2.0
    capb = 64.0 * 1e9 * 4.0 / 5.0
    demand = 48e9
    if not (cap1 == 32e9 and capb == 51.2e9 and demand > cap1 and demand < capb):
        raise mv.VerificationError("fronteira de capacidades")
    if abs(demand / cap1 - 1.5) > 1e-15 or abs(demand / capb - 0.9375) > 1e-15:
        raise mv.VerificationError("fronteira de utilizacao")
    if abs((demand - cap1) * 1e-3 - 16e6) > 1e-9:
        raise mv.VerificationError("fronteira de backlog")
    # Burst=1 boundary reproduces baseline; burst=3 ratio = 1.5; burst grows to raw.
    ratios = []
    for b in range(1, 65):
        r = (b * (1 + 1)) / (1 + b)
        ratios.append(r)
        if b == 1 and abs(r - 1.0) > 1e-12:
            raise mv.VerificationError("b=1 ratio")
        if r >= 2.0:
            raise mv.VerificationError("razao deveria ser < 2")
    if any(ratios[i + 1] <= ratios[i] for i in range(len(ratios) - 1)):
        raise mv.VerificationError("razao nao monotona em B")
    log.add({"kind": "boundaries", "label": "32/51,2 GB/s, rho 1,5/0,9375, backlog 16 MB, burst 1..64 monotono < 2", "passed": True})
    log.add({"kind": "summary", "label": f"{cases} casos aleatorios + fronteiras (seed {SEED})", "total_randomized_cases": cases, "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
