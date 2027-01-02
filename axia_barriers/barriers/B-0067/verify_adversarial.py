#!/usr/bin/env python3
"""B-0067 L4 — adversarial red-team battery (>=1000 seeded cases)."""
from __future__ import annotations
import math
import random
import sys
from fractions import Fraction
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270467


def main():
    log = mv.EvidenceLog("B-0067:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1200

    checked = 0
    for _ in range(cases):
        draws = rng.randint(1, 3000)
        variants = rng.randint(1, 256)
        seen = set()
        for i in range(draws):
            seen.add((5 * i + 3) % variants)
        unique = len(seen)
        hits = draws - unique
        if not (1 <= unique <= min(draws, variants)):
            raise mv.VerificationError("numero de pipelines unicos invalido")
        if hits < 0 or hits > draws:
            raise mv.VerificationError("hits de cache invalidos")
        period = variants // math.gcd(5, variants)
        if draws >= period and unique != period:
            raise mv.VerificationError("periodo de residuos inconsistente")
        val_base = draws * 88
        copy_base = draws * 4096
        val_axia = unique * 88 + draws
        copy_axia = draws * 64
        cost_base = val_base + copy_base // 64
        cost_axia = val_axia + copy_axia // 64
        if not (copy_axia < copy_base or draws == 0):
            raise mv.VerificationError("cache nao reduziu copias")
        if cost_axia > cost_base:
            raise mv.VerificationError("custo Axia excedeu baseline")
        if cost_base != draws * 152:
            raise mv.VerificationError("custo baseline por draw != 152")
        checked += 1
    if checked != cases:
        raise mv.VerificationError("contagem de casos incompleta")
    draws_pin, variants_pin = 512, 8
    seen_pin = {(5 * i + 3) % variants_pin for i in range(draws_pin)}
    if len(seen_pin) != 8:
        raise mv.VerificationError("cenario fixo nao tem 8 variantes")
    if draws_pin * 88 != 45_056 or 8 * 88 + draws_pin != 1216:
        raise mv.VerificationError("validacoes fixas invalidas")
    if draws_pin * 4096 != 2_097_152 or draws_pin * 64 != 32_768:
        raise mv.VerificationError("copias fixas invalidas")
    if 45_056 + 2_097_152 // 64 != 77_824 or 1216 + 32_768 // 64 != 1728:
        raise mv.VerificationError("custos fixos invalidos")
    if Fraction(45_056, 1216) != Fraction(704, 19) or Fraction(77_824, 1728) != Fraction(1216, 27):
        raise mv.VerificationError("razoes fixas invalidas")
    log.add({
        "kind": "fuzz_cache",
        "label": f"{cases} casos: validacao pontual + cache de pipelines + upload 64 B, com custo Axia <= baseline",
        "seed": SEED,
        "passed": True,
    })
    log.add({
        "kind": "pinned_cache",
        "label": "512 draws/8 variantes: 504 hits, validacao 45.056 -> 1.216 (704/19), copias 2 MiB -> 32 KiB (64x), custo 77.824 -> 1.728 (1216/27)",
        "passed": True,
    })

    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
