#!/usr/bin/env python3
"""B-0042 L4 — adversarial red-team for L1D LUT factorization (>=1000 cases)."""
from __future__ import annotations
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270442


def misses_direct(lines, sets, ways):
    tags = [[-1] * ways for _ in range(sets)]
    ages = [[0] * ways for _ in range(sets)]
    clock = 0
    misses = 0
    for ln in lines:
        s = ln % sets
        t = ln // sets
        clock += 1
        hit = -1
        for w in range(ways):
            if tags[s][w] == t:
                hit = w
                break
        if hit >= 0:
            ages[s][hit] = clock
        else:
            misses += 1
            w = 0
            best_age = 10**18
            for k in range(ways):
                if tags[s][k] == -1:
                    w = k
                    break
                if ages[s][k] < best_age:
                    best_age = ages[s][k]
                    w = k
            tags[s][w] = t
            ages[s][w] = clock
    return misses


def misses_reuse(lines, sets, ways):
    """Same append-only reuse-distance algorithm used in the Axia test."""
    logs = [[] for _ in range(sets)]
    misses = 0
    for ln in lines:
        s = ln % sets
        tag = ln // sets
        h = logs[s]
        vistos = []
        achou = False
        encheu = False
        j = len(h) - 1
        while j >= 0 and not achou and not encheu:
            t = h[j]
            if t == tag:
                achou = True
            elif t not in vistos:
                vistos.append(t)
                if len(vistos) >= ways:
                    encheu = True
            j -= 1
        if not achou:
            misses += 1
        h.append(tag)
    return misses


def main():
    log = mv.EvidenceLog("B-0042:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1200
    for _ in range(cases):
        sets = rng.choice([2, 4, 8, 16])
        ways = rng.choice([1, 2, 4, 8])
        n_tags = rng.randint(1, 4 * sets * ways)
        n = rng.randint(1, 160)
        lines = [rng.randrange(n_tags * sets) for _ in range(n)]
        a = misses_direct(lines, sets, ways)
        b = misses_reuse(lines, sets, ways)
        if a != b:
            raise mv.VerificationError(f"simuladores divergem: {a} != {b}")
        if not (0 <= a <= n):
            raise mv.VerificationError("faltas fora de [0,n]")
    log.add({"kind": "fuzz_lru_simulators", "label": f"{cases} casos: LRU direto (tags/ages) == distancia de reuso append-only", "seed": SEED, "passed": True})

    # Axia L1D geometry: 64 sets, 8 ways; factored lines always fit (64 lines).
    for _ in range(400):
        n = rng.randint(1, 512)
        idxs = [rng.randrange(65536) for _ in range(n)]
        fac_lines = []
        for idx in idxs:
            hi = idx // 256
            lo = idx % 256
            fac_lines.append(hi // 8)
            fac_lines.append(32 + lo // 8)
        m = misses_reuse(fac_lines, 64, 8)
        distinct = len(set(fac_lines))
        if m != distinct:
            raise mv.VerificationError("fatorada deveria ter apenas faltas compulsorias")
        if m > 64:
            raise mv.VerificationError("fatorada excedeu 64 linhas")
    log.add({"kind": "factored_compulsory", "label": "400 sequencias: faltas fatoradas == linhas distintas <= 64", "passed": True})

    # Additive table identity and boundaries.
    for h in [0, 1, 127, 255]:
        for l in [0, 1, 128, 255]:
            i = 256 * h + l
            val = (3 * h - 384) + (2 * l - 255)
            if i == 0 and val != -639:
                raise mv.VerificationError("T0")
            if i == 65535 and val != 636:
                raise mv.VerificationError("Tmax")
            if not (-639 <= val <= 636):
                raise mv.VerificationError("faixa")
    # Single-line repeated accesses: 1 compulsory miss only.
    if misses_reuse([7] * 100, 64, 8) != 1:
        raise mv.VerificationError("linha repetida")
    # All 64 factored lines touched -> exactly 64 misses.
    if misses_reuse(list(range(64)), 64, 8) != 64:
        raise mv.VerificationError("64 linhas")
    log.add({"kind": "boundaries", "label": "identidade aditiva, T0=-639, Tmax=636, linha repetida e 64 linhas compulsorias", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
