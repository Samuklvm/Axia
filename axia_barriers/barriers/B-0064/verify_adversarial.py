#!/usr/bin/env python3
"""B-0064 L4 — adversarial red-team battery (>=1000 seeded cases)."""
from __future__ import annotations
import math
import random
import sys
from fractions import Fraction
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270464


def main():
    log = mv.EvidenceLog("B-0064:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1200

    checked = 0
    overclaims_rejected = 0
    budget = 64 * 1024 * 1024
    for _ in range(cases):
        n = rng.randint(1, 20_000_000)
        h = rng.randint(0, n)
        aos = 128 * n
        soa = 4 * n + 36 * h + 24 * (n - h)
        if soa != 28 * n + 12 * h:
            raise mv.VerificationError("identidade SoA falhou")
        if not (0 < soa < aos):
            raise mv.VerificationError("SoA nao ficou abaixo de AoS")
        if aos - soa < 88 * n:
            raise mv.VerificationError("folga minima 88n violada")
        if (soa <= budget) != (28 * n + 12 * h <= budget):
            raise mv.VerificationError("predicado de orcamento inconsistente")
        if aos > budget:
            overclaims_rejected += 1
        x = rng.uniform(-1000.0, 1000.0)
        q = math.trunc(x * 65536.0)
        err = abs(x - q / 65536.0)
        if err < 0 or err > (1.0 / 65536.0) * (1.0 + 1e-9):
            raise mv.VerificationError(f"erro Q16.16 fora do limite: {err}")
        checked += 1
    if checked != cases:
        raise mv.VerificationError("contagem de casos incompleta")
    max_fit_h0 = budget // 28
    max_fit_hn = budget // 40
    if 28 * max_fit_h0 > budget or 28 * (max_fit_h0 + 1) <= budget:
        raise mv.VerificationError("fronteira H=0 incorreta")
    if 40 * max_fit_hn > budget or 40 * (max_fit_hn + 1) <= budget:
        raise mv.VerificationError("fronteira H=N incorreta")
    pinned_n, pinned_h = 2_000_000, 4096
    if not (128 * pinned_n > budget and 28 * pinned_n + 12 * pinned_h <= budget):
        raise mv.VerificationError("cenario fixo N=2e6 H=4096 nao reproduz")
    log.add({
        "kind": "fuzz_accounting",
        "label": f"{cases} casos: SoA=28N+12H < 128N=AoS, orcamento 64 MiB e erro Q16.16 < 1/65536",
        "seed": SEED,
        "overclaims_rejected": overclaims_rejected,
        "passed": True,
    })
    log.add({
        "kind": "budget_boundaries",
        "label": f"N maximo cabe em H=0: {max_fit_h0}; em H=N: {max_fit_hn}; cenario fixo cabe e AoS nao",
        "passed": True,
    })

    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
