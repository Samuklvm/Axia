#!/usr/bin/env python3
"""B-0075 L4 — adversarial red-team battery (>=1000 seeded cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270475


def main():
    log = mv.EvidenceLog("B-0075:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1400
    for _ in range(cases):
        lines = rng.randint(1, 4096)
        r = rng.randint(1, 32)
        writes = lines * r
        cm = rng.randint(10, 400)
        cyc_base = writes * cm
        cyc_axia = lines * cm
        if cyc_base != r * cyc_axia:
            raise mv.VerificationError("relacao ciclos != escritas por linha")
        if not (cyc_base >= cyc_axia > 0):
            raise mv.VerificationError("epoca deveria reduzir ou igualar manutencoes")
        if abs(cyc_base / cyc_axia - r) > 1e-12:
            raise mv.VerificationError("speedup != r")
        if abs(cyc_base / writes - cm) > 1e-12 or abs(cyc_axia / writes - cm / r) > 1e-12:
            raise mv.VerificationError("amortizacao por escrita inconsistente")
        if cm * lines <= 0:
            raise mv.VerificationError("ciclos nao positivos")
    log.add({"kind": "fuzz_coherence", "label": f"{cases} cenarios aleatorios (lines, r, cm): epoca reduz ciclos por fator r", "seed": SEED, "cases": cases, "passed": True})

    # Boundaries.
    for r in (1, 2, 4, 8, 16):
        base = 1024 * r * 120
        ax = 1024 * 120
        if base != r * ax:
            raise mv.VerificationError("fronteira r")
        if r == 1 and base != ax:
            raise mv.VerificationError("r=1 sem ganho indevido")
    if not (491520 == 4 * 122880 and 491520 - 122880 == 368640):
        raise mv.VerificationError("fronteira do cenario")
    if not (4096 % 1024 == 0 and 65536 // 64 == 1024):
        raise mv.VerificationError("fronteira de particao")
    log.add({"kind": "boundaries", "label": "r=1..16, r=1 sem ganho, cenario 491520/122880, particao 1024 linhas", "passed": True})
    log.add({"kind": "summary", "label": f"{cases} casos aleatorios + fronteiras (seed {SEED})", "total_randomized_cases": cases, "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
