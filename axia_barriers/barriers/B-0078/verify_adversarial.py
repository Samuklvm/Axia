#!/usr/bin/env python3
"""B-0078 L4 — adversarial red-team battery (>=1000 seeded cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270478


def main():
    log = mv.EvidenceLog("B-0078:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1400
    for _ in range(cases):
        exp_n = rng.randint(4, 10)
        n = 2 ** exp_n
        exp_t = rng.randint(0, exp_n)
        T = 2 ** exp_t
        e = rng.choice([1, 2, 4, 8])
        S = 2 ** rng.randint(12, 22)
        t_max = math.isqrt(S // (2 * e))
        ws = 2 * e * T * T
        if (ws <= S) != (T <= t_max):
            raise mv.VerificationError("equivalencia capacidade <-> T_max falhou")
        if ws <= S + 2 * e * (2 * T + 1) and ws > S:
            # feasible check passed above; skip
            pass
        if T <= t_max:
            naive = 2 * e * n**3
            tiles = n // T
            traffic = (tiles ** 3) * (2 * T * T * e)
            if traffic * T != naive:
                raise mv.VerificationError("trafego tiled != naive/T")
            if traffic > naive:
                raise mv.VerificationError("tiling aumentou trafego")
            if ws > S:
                raise mv.VerificationError("tile deveria caber no scratchpad")
        else:
            if ws <= S:
                raise mv.VerificationError("tile acima de T_max nao deveria caber")
    log.add({"kind": "fuzz_scratchpad", "label": f"{cases} cenarios aleatorios (n,T,e,S): equivalencia capacidade/T_max e trafego naive/T", "seed": SEED, "cases": cases, "passed": True})

    # Boundaries: T_max = 90 for S=64KiB, e=4; T=90 fits, 91 doesn't; T=64 gives 64x.
    S, e = 65536, 4
    if math.isqrt(S // (2 * e)) != 90:
        raise mv.VerificationError("fronteira T_max=90")
    if not (2 * 90 * 90 * 4 <= S < 2 * 91 * 91 * 4):
        raise mv.VerificationError("fronteira 90/91")
    if 2 * 64 * 64 * 4 != 32768 or 2 * 64 * 64 * 4 > S:
        raise mv.VerificationError("fronteira T=64")
    if not (134217728 // 64 == 2097152 and 524288 == 8 * 65536):
        raise mv.VerificationError("fronteira de trafego")
    for T in (1, 2, 4, 8, 16, 32, 64, 90):
        ws = 2 * e * T * T
        if ws > S:
            raise mv.VerificationError("tile valido nao cabe")
    log.add({"kind": "boundaries", "label": "T_max=90 (8100<=8192<8281), T=64 32KiB cabe, 512KiB=8x64KiB", "passed": True})
    log.add({"kind": "summary", "label": f"{cases} casos aleatorios + fronteiras (seed {SEED})", "total_randomized_cases": cases, "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
