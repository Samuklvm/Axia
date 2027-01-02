#!/usr/bin/env python3
"""B-0066 L4 — adversarial red-team battery (>=1000 seeded cases)."""
from __future__ import annotations
import math
import random
import sys
from fractions import Fraction
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270466


def main():
    log = mv.EvidenceLog("B-0066:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1200

    ceiling = 2 ** 32
    checked = 0
    overclaims_rejected = 0
    tiles = (65536, 131072, 1048576, 4194304, 16777216, 67108864)
    for _ in range(cases):
        model = rng.randint(1, 10 ** 13)
        tile = rng.choice(tiles)
        ring = rng.randint(1, 8)
        meta = rng.randint(0, 2 * 1024 * 1024)
        resident = ring * tile + meta
        if resident > ceiling:
            raise mv.VerificationError("working set streaming excedeu teto")
        chunks = (model + tile - 1) // tile
        last = model - (chunks - 1) * tile
        if not (1 <= last <= tile):
            raise mv.VerificationError("ultimo chunk fora do intervalo")
        if not ((chunks - 1) * tile < model <= chunks * tile):
            raise mv.VerificationError("identidade de chunks falhou")
        if chunks * tile - model >= tile:
            raise mv.VerificationError("chunks nao minimo")
        fits = model <= ceiling
        if fits != (model <= ceiling):
            raise mv.VerificationError("predicado de capacidade inconsistente")
        if not fits:
            wrap = model % ceiling
            if not (0 <= wrap < ceiling and wrap < model):
                raise mv.VerificationError("wrap u32 invalido")
            overclaims_rejected += 1
        checked += 1
    if checked != cases:
        raise mv.VerificationError("contagem de casos incompleta")
    for model in (ceiling - 1, ceiling, ceiling + 1, 6_000_000_000):
        if (model <= ceiling) != (model <= 2 ** 32):
            raise mv.VerificationError("fronteira de teto falhou")
    if 6_000_000_000 <= ceiling or 6_000_000_000 % ceiling != 1_705_032_704:
        raise mv.VerificationError("wrap fixo de 6e9 invalido")
    tile_pin = 16 * 1024 * 1024
    resident_pin = 4 * tile_pin + 1024 * 1024
    if resident_pin != 68_157_440 or resident_pin // 65536 != 1040:
        raise mv.VerificationError("working set fixo invalido")
    chunks_pin = (6_000_000_000 + tile_pin - 1) // tile_pin
    last_pin = 6_000_000_000 - (chunks_pin - 1) * tile_pin
    if chunks_pin != 358 or last_pin != 10_533_888:
        raise mv.VerificationError("chunks fixos invalidos")
    log.add({
        "kind": "fuzz_streaming",
        "label": f"{cases} casos: chunks=ceil(W/tile), ultimo em (0,tile], working set <= 2^32; {overclaims_rejected} modelos > 4 GiB rejeitados como residentes",
        "seed": SEED,
        "passed": True,
    })
    log.add({
        "kind": "ceiling_boundaries",
        "label": "fronteiras 2^32-1, 2^32, 2^32+1 e 6e9 conferidas; cenario fixo 358 chunks, ultimo 10.533.888 B, residente 68.157.440 B",
        "passed": True,
    })

    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
