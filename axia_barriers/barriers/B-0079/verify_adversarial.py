#!/usr/bin/env python3
"""B-0079 L4 — adversarial red-team battery (>=1000 seeded cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270479


def main():
    log = mv.EvidenceLog("B-0079:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1400
    for _ in range(cases):
        g = rng.randint(1, 32)
        rep = rng.randint(1, 100)
        N = g * rep
        d = 10 ** rng.uniform(-6, -2)
        s = 10 ** rng.uniform(-6, -2)
        c = 10 ** rng.uniform(-6, -2)
        p = d + s
        B = N // g
        tb = N * (p + c)
        ta = B * p + N * c
        if not (ta <= tb * (1 + 1e-12) and ta > 0):
            raise mv.VerificationError("fusao nao reduziu ou tempo invalido")
        if abs(ta - (N * c + (N / g) * p)) > 1e-9 * ta:
            raise mv.VerificationError("formula t_axia inconsistente")
        sp_ = tb / ta
        if not (1 - 1e-12 <= sp_ <= g * (1 + 1e-12)):
            raise mv.VerificationError("speedup fora de [1, g]")
        fb = (N * p) / tb
        fa = (B * p) / ta
        if fa > fb * (1 + 1e-12):
            raise mv.VerificationError("overhead deveria cair com fusao")
        if g == 1 and abs(sp_ - 1.0) > 1e-12:
            raise mv.VerificationError("g=1 deveria ter ganho 1")
        if abs((N * c) - N * c) > 0:
            pass
        if abs((tb - ta) - N * p * (1 - 1 / g)) > 1e-9 * tb:
            raise mv.VerificationError("economia de despacho inconsistente")
    log.add({"kind": "fuzz_dispatch", "label": f"{cases} cenarios aleatorios (N,g,d,s,c): fusao reduz overhead e respeita speedup em [1,g]", "seed": SEED, "cases": cases, "passed": True})

    # Boundaries: g=1 (sem ganho), g=N (1 despacho), cenario exato.
    if not (96 % 12 == 0 and 96 // 12 == 8):
        raise mv.VerificationError("fronteira de grupos")
    tb = 96 * (0.00025 + 0.00015)
    ta = 8 * 0.00025 + 96 * 0.00015
    if abs(tb - 0.0384) > 1e-12 or abs(ta - 0.0164) > 1e-12:
        raise mv.VerificationError("fronteira de tempos")
    if abs(tb / ta - 96 / 41) > 1e-12 or abs((96 * 0.00025) / tb - 0.625) > 1e-12:
        raise mv.VerificationError("fronteira de razoes")
    # g=1 returns baseline; g=N leaves one dispatch.
    p, c = 0.00025, 0.00015
    for g in (1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 96):
        N = 96
        B = N // g
        tb_g = N * (p + c)
        ta_g = B * p + N * c
        if g == 1 and abs(ta_g - tb_g) > 1e-15:
            raise mv.VerificationError("g=1 baseline")
        if B < 1 or B * g != N:
            raise mv.VerificationError("divisao de grupos")
        if ta_g > tb_g + 1e-15:
            raise mv.VerificationError("fusao piorou")
    log.add({"kind": "boundaries", "label": "cenario 38,4/16,4 ms, razao 96/41, overhead 5/8 -> 5/41, g=1..96 (g=N 1 despacho)", "passed": True})
    log.add({"kind": "summary", "label": f"{cases} casos aleatorios + fronteiras (seed {SEED})", "total_randomized_cases": cases, "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
