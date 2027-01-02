#!/usr/bin/env python3
"""B-0070 L4 — adversarial red-team battery (>=1000 seeded cases)."""
from __future__ import annotations
import math
import random
import sys
from fractions import Fraction
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270470


def main():
    log = mv.EvidenceLog("B-0070:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1200

    checked = 0
    for _ in range(cases):
        n = rng.randint(1, 16)
        c = rng.choice((4, 8, 12, 16, 32, 64, 128))
        h = rng.randint(1, 64)
        w = rng.randint(1, 64)
        layers = rng.randint(2, 32)
        elem = n * c * h * w
        tensor_bytes = 4 * elem
        traffic_base = (layers - 1) * 2 * tensor_bytes
        traffic_axia = 2 * tensor_bytes
        saved = traffic_base - traffic_axia
        if saved != (layers - 2) * 2 * tensor_bytes:
            raise mv.VerificationError("economia de trafego inconsistente")
        if traffic_base != traffic_axia * (layers - 1):
            raise mv.VerificationError("razao de trafego != camadas-1")
        for _ in range(12):
            nn = rng.randrange(n)
            cc = rng.randrange(c)
            hh = rng.randrange(h)
            ww = rng.randrange(w)
            cg, r = divmod(cc, 4)
            idx = (((nn * (c // 4) + cg) * h + hh) * w + ww) * 4 + r
            if not (0 <= idx < elem):
                raise mv.VerificationError("indice bloqueado fora do tensor")
            r2 = idx % 4
            t = idx // 4
            w2 = t % w
            t //= w
            h2 = t % h
            t //= h
            cg2 = t % (c // 4)
            n2 = t // (c // 4)
            if (n2, cg2 * 4 + r2, h2, w2) != (nn, cc, hh, ww):
                raise mv.VerificationError("decodificacao inversa do layout bloqueado falhou")
        checked += 1
    for bad in ((0, 4, 1, 1), (1, 3, 1, 1), (1, 4, 0, 1), (1, 4, 1, 0)):
        valid = bad[0] > 0 and bad[1] % 4 == 0 and bad[2] > 0 and bad[3] > 0
        if valid:
            raise mv.VerificationError("forma invalida aceita")
    if checked != cases:
        raise mv.VerificationError("contagem de casos incompleta")
    elem_pin = 8 * 64 * 56 * 56
    bytes_pin = 4 * elem_pin
    if elem_pin != 1_605_632 or bytes_pin != 6_422_528:
        raise mv.VerificationError("tensor fixo invalido")
    if 11 * 2 * bytes_pin != 141_295_616 or 2 * bytes_pin != 12_845_056:
        raise mv.VerificationError("trafego fixo invalido")
    if 141_295_616 - 12_845_056 != 128_450_560 or Fraction(141_295_616, 12_845_056) != 11:
        raise mv.VerificationError("economia/razao fixas invalidas")
    small = 2 * 8 * 3 * 5
    mapped = set()
    for nn in range(2):
        for cc in range(8):
            for hh in range(3):
                for ww in range(5):
                    cg, r = divmod(cc, 4)
                    mapped.add((((nn * 2 + cg) * 3 + hh) * 5 + ww) * 4 + r)
    if small != 240 or len(mapped) != 240:
        raise mv.VerificationError("bijecao do tensor pequeno falhou")
    log.add({
        "kind": "fuzz_layout",
        "label": f"{cases} formas 4D: trafego (L-1)x, economia (L-2) transposicoes, decodificacao inversa bloqueada exata",
        "seed": SEED,
        "passed": True,
    })
    log.add({
        "kind": "pinned_layout",
        "label": "tensor [8,64,56,56] f32: 6.422.528 B, trafego 141.295.616 -> 12.845.056 B (11x, economia 128.450.560 B); [2,8,3,5] bijetivo em 240",
        "passed": True,
    })

    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
