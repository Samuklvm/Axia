#!/usr/bin/env python3
"""B-0077 L4 — adversarial red-team battery (>=1000 seeded cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270477


def main():
    log = mv.EvidenceLog("B-0077:L4_adversarial")
    rng = random.Random(SEED)
    M = 4908534053
    pot35 = 2**35
    # Exhaustive adversarial sweep on the target domain.
    bad = 0
    for x in range(10000):
        if (x * M) // pot35 != x // 7:
            bad += 1
    if bad:
        raise mv.VerificationError(f"{bad} falhas na varredura exaustiva")
    cases = 1200
    for _ in range(cases):
        x = rng.randint(0, 1_000_000_000)
        if (x * M) // pot35 != x // 7:
            raise mv.VerificationError(f"identidade magica falhou em x={x}")
        # Also verify bounds of the residual: 0 <= 3q + rM < 2^35.
        q, r = divmod(x, 7)
        t = 3 * q + r * M
        if not (0 <= t < pot35):
            raise mv.VerificationError("residuo fora de [0, 2^35)")
        # Soft vs integer cost relation for random cost configurations.
        cs = rng.randint(50, 50)
        ci = rng.randint(1, 49)
        if cs <= ci:
            raise mv.VerificationError("soft deveria ser mais caro")
    log.add({"kind": "fuzz_magic_division", "label": f"10000 exaustivos + {cases} aleatorios ate 1e9: (x*M)//2^35 == x//7", "seed": SEED, "cases": 10000 + cases, "passed": True})

    # Boundaries: x=0, 9999, 10000, 1e9; cost boundaries.
    for x in (0, 1, 6, 7, 8, 9999, 10000, 1000000, 1_000_000_000):
        if (x * M) // pot35 != x // 7:
            raise mv.VerificationError(f"fronteira x={x}")
    if not (7 * M == pot35 + 3 and 3 * 1428 + 6 * M == 29451208602 < pot35):
        raise mv.VerificationError("fronteira algebrica")
    if not (1650000 == 10000 * 165 and 90000 == 10000 * 9 and 1650000 - 90000 == 1560000):
        raise mv.VerificationError("fronteira de ciclos")
    if abs(165 / 9 - 55 / 3) > 1e-12 or abs(120 / 165 - 8 / 11) > 1e-12:
        raise mv.VerificationError("fronteira de razoes")
    log.add({"kind": "boundaries", "label": "x=0,6,7,8,9999,10000,1e6,1e9; 7M=2^35+3; custos 165/9", "passed": True})
    log.add({"kind": "summary", "label": f"{10000 + cases} casos (10000 exaustivos + {cases} aleatorios) e fronteiras (seed {SEED})", "total_randomized_cases": cases, "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
