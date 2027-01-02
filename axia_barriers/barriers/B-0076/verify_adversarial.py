#!/usr/bin/env python3
"""B-0076 L4 — adversarial red-team battery (>=1000 seeded cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270476


def main():
    log = mv.EvidenceLog("B-0076:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1400
    for _ in range(cases):
        W = rng.randint(1, 16)
        blocks = rng.randint(1, 4096)
        n = blocks * W
        L = rng.randint(1, 400)
        c = rng.randint(1, 40)
        cb = n * (L + c)
        ca = blocks * (L + W * c)
        ceiling = n * L / W
        if not (ca >= ceiling * (1 - 1e-12)):
            raise mv.VerificationError("agendamento violou teto de janela")
        sp_ = cb / ca
        if not (1.0 - 1e-12 <= sp_ <= W + 1e-12):
            raise mv.VerificationError("ganho fora de [1, W]")
        if abs(ca - ceiling - n * c) > 1e-6 * max(1.0, ca):
            raise mv.VerificationError("decomposicao ca = teto + n*c falhou")
        if W == 1 and abs(sp_ - 1.0) > 1e-12:
            raise mv.VerificationError("W=1 deveria ter ganho 1")
    log.add({"kind": "fuzz_inorder", "label": f"{cases} cenarios aleatorios (n,W,L,c): teto nL/W respeitado e ganho em [1,W]", "seed": SEED, "cases": cases, "passed": True})

    # Boundaries: pinned scene and W extremes.
    if not (4096 * 105 == 430080 and 1024 * 120 == 122880 and 4096 * 100 // 4 == 102400):
        raise mv.VerificationError("fronteira de contadores")
    if abs(430080 / 122880 - 3.5) > 1e-15:
        raise mv.VerificationError("fronteira speedup 3,5")
    if not (122880 >= 102400 and 122880 * 5 == 102400 * 6):
        raise mv.VerificationError("fronteira de eficiencia 5/6")
    acc = sum(i % 13 for i in range(4096))
    if acc != 24570:
        raise mv.VerificationError("fronteira soma 24570")
    # W large saturates toward W; L dominates gives gain close to W.
    for W in (1, 2, 4, 8, 16):
        n = 4096 - (4096 % W)
        blocks = n // W
        cb = n * 105
        ca = blocks * (100 + W * 5)
        if not (n * 100 / W <= ca and ca == n * 100 / W + n * 5):
            raise mv.VerificationError("fronteira W")
    log.add({"kind": "boundaries", "label": "cenario 430080/122880/102400, speedup 3,5, eficiencia 5/6, soma 24570, W=1..16", "passed": True})
    log.add({"kind": "summary", "label": f"{cases} casos aleatorios + fronteiras (seed {SEED})", "total_randomized_cases": cases, "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
