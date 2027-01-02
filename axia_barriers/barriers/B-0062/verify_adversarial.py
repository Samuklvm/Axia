#!/usr/bin/env python3
"""B-0062 L4 — adversarial red-team for shader permutation cache (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270462


def main():
    log = mv.EvidenceLog("B-0062:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1300
    for i in range(cases):
        n_axes = rng.randint(1, 20)
        axes = [rng.randint(2, 6) for _ in range(n_axes)]
        N = 1
        for a in axes:
            N *= a
        Bv = rng.choice([8192, 16384, 32768, 49152, 65536, 131072])
        r = rng.choice([64, 96, 128, 192, 256])
        if r >= Bv:
            r = Bv // 2
        Bir = rng.choice([16384, 32768, 65536, 131072, 262144])
        U = rng.randint(1, N)
        bruto = N * Bv
        compacto = Bir + N * r
        if (compacto < bruto) != (Bir < N * (Bv - r)):
            raise mv.VerificationError(f"crossover identity mismatch #{i}")
        if compacto <= 0 or bruto <= 0:
            raise mv.VerificationError(f"non-positive size #{i}")
        ratio = bruto / compacto
        if ratio < 1.0 and compacto < bruto:
            raise mv.VerificationError(f"ratio < 1 despite compacto<bruto #{i}")
        saving = 1.0 - compacto / bruto
        if compacto < bruto:
            if not (0.0 < saving < 1.0):
                raise mv.VerificationError(f"saving out of (0,1) #{i}")
        else:
            if not (saving <= 0.0):
                raise mv.VerificationError(f"expected non-positive saving #{i}")
        hot_b = U * Bv
        hot_c = Bir + U * r
        if hot_c <= 0:
            raise mv.VerificationError(f"bad hot cache #{i}")
        hot_ratio = hot_b / hot_c
        if hot_ratio > ratio + 1e-9 * ratio:
            raise mv.VerificationError(f"hot ratio exceeded total ratio #{i}")
        # Ratio strictly increases with N when Bir>0.
        ratio2 = (2 * N * Bv) / (Bir + 2 * N * r)
        if ratio2 <= ratio:
            raise mv.VerificationError(f"ratio not increasing in N #{i}")
        # Savings increases with N.
        saving2 = 1.0 - (Bir + 2 * N * r) / (2 * bruto)
        if saving2 <= saving:
            raise mv.VerificationError(f"saving not increasing in N #{i}")
        # Minimal crossover N0.
        if Bv > r and Bir % (Bv - r) != 0:
            n0 = (Bir + (Bv - r) - 1) // (Bv - r)
            if (Bir + n0 * r >= n0 * Bv) or (Bir + (n0 - 1) * r < (n0 - 1) * Bv):
                raise mv.VerificationError(f"minimal N0 wrong #{i}")
    log.add({"kind": "fuzz_shader_cache", "label": f"{cases} cenarios: crossover exato, ratio/saving monotonos em N, hot_ratio<=ratio",
             "seed": SEED, "passed": True})

    # Scenario and crossover boundaries.
    Bv, r, Bir = 49152, 128, 65536
    if not (Bir + r > Bv and Bir + 2 * r < 2 * Bv):
        raise mv.VerificationError("scenario crossover must be at N=2")
    boundaries = 0
    for Bv in [8192, 16384, 32768, 49152, 131072]:
        for r in [64, 128, 192]:
            for Bir in [16384, 65536, 262144]:
                step = Bv - r
                n0 = (Bir + step - 1) // step
                for n in [n0 - 1, n0, n0 + 1]:
                    if n < 1:
                        continue
                    cmp = Bir + n * r < n * Bv
                    if n == n0 and not cmp:
                        raise mv.VerificationError("crossover boundary n0 failed")
                    if n < n0 and cmp:
                        raise mv.VerificationError("crossover below n0 passed")
                    if n > n0 and not cmp:
                        raise mv.VerificationError("crossover above n0 failed")
                    boundaries += 1
    log.add({"kind": "crossover_boundaries", "label": f"{boundaries} fronteiras de N0=ceil(Bir/(Bv-r)) conferidas", "passed": True})

    # Scenario exact numbers.
    Bv, r, Bir = 49152, 128, 65536
    N = 1048576
    bruto = N * Bv
    compacto = Bir + N * r
    if not (bruto == 51539607552 and compacto == 134283264):
        raise mv.VerificationError("scenario sizes mismatch")
    if not (compacto / (1024 * 1024) == 128.0625 and bruto / (1024 ** 3) == 48.0):
        raise mv.VerificationError("scenario MiB/GiB mismatch")
    if not (383.8 < bruto / compacto < 383.9):
        raise mv.VerificationError("scenario ratio out of expected range")
    if not (Bir + 4096 * r == 589824 and 4096 * Bv == 201326592):
        raise mv.VerificationError("hot set mismatch")
    log.add({"kind": "scenario_exact", "label": "48 GiB -> 128,0625 MiB; quente 192 MiB -> 576 KiB; custo N=1 = 16.512 B", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
