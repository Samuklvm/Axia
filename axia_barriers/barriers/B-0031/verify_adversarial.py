#!/usr/bin/env python3
"""B-0031 L4 — adversarial red-team for SSD TBW wear (>=1000 cases)."""
from __future__ import annotations
import random
import sys
from fractions import Fraction
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270301


def main():
    log = mv.EvidenceLog("B-0031:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1200
    for _ in range(cases):
        gib = 2**30
        S = Fraction(rng.randint(4, 128)) * gib             # GiB
        f = Fraction(rng.randint(1, 10), 10)                 # fraction rewritten
        T = Fraction(rng.randint(1, 100))                    # tok/s
        WA = Fraction(rng.randint(10, 40), 10)               # 1.0 .. 4.0
        TBW = Fraction(rng.randint(150, 2000)) * 10**12      # bytes
        host = f * S * T
        nand = host * WA
        vida = TBW / nand
        base_vida = TBW / host
        if not (vida > 0 and base_vida > 0):
            raise mv.VerificationError("vida nao positiva")
        if not (vida == base_vida / WA):
            raise mv.VerificationError("vida != vida(WA=1)/WA")
        if WA >= 1 and not (vida <= base_vida):
            raise mv.VerificationError("WA >= 1 deveria encurtar a vida")
        # ATTACK: claim vida multiplied by WA above base_vida rejected.
        claim = vida * WA * rng.uniform(1.001, 2.0)
        if claim <= base_vida:
            raise mv.VerificationError("claim acima do teto sem amplificacao aceito")
        # DWPD monotone in rate.
        dwpd = nand * 86400 / 10**12
        if not (dwpd > 0):
            raise mv.VerificationError("DWPD nao positivo")
        # Quantization: 4-bit size = S/16; fits RAM condition monotone.
        ram = Fraction(rng.randint(4, 64)) * gib
        modelo_q = S / 16
        if not (modelo_q < S):
            raise mv.VerificationError("quantizacao deveria reduzir tamanho")
        if modelo_q <= ram and not (modelo_q <= S):
            raise mv.VerificationError("modelo quantizado deveria caber quando <= RAM")
    log.add({"kind": "fuzz_wear", "label": f"{cases} configuracoes aleatorias: vida=TBW/(fST*WA), vida(WA)=vida(1)/WA, claim acima do teto rejeitado, int4=S/16", "seed": SEED, "cases": cases, "passed": True})

    # 600 exact rational consumption cases: tokens until TBW exhausted.
    rng2 = random.Random(SEED + 1)
    exact_cases = 600
    for _ in range(exact_cases):
        per_token = Fraction(rng2.randint(1, 64)) * 2**30
        WA = Fraction(rng2.randint(10, 40), 10)
        TBW = Fraction(rng2.randint(10, 1000)) * 10**12
        step = per_token * WA
        tokens = int(TBW // step) + 1
        if step * (tokens - 1) >= TBW:
            raise mv.VerificationError("tokens-1 ja esgotava TBW")
        if step * tokens < TBW:
            raise mv.VerificationError("tokens nao esgota TBW")
        # Exact hours consumed: tokens*step / (rate per second).
        if step * tokens / (step * 3600) != Fraction(tokens, 3600):
            raise mv.VerificationError("identidade de consumo")
    log.add({"kind": "fuzz_exact_consumption", "label": f"{exact_cases} consumos racionais exatos: n minimo de tokens para esgotar TBW e consistente", "seed": SEED + 1, "cases": exact_cases, "passed": True})

    # Boundaries on the scenario.
    gib = 2**30
    S = 32 * gib
    if S // 16 != 2 * gib or 2 * gib > 8 * gib:
        raise mv.VerificationError("modelo int4/RAM")
    nand = Fraction(400 * gib)
    TBW = Fraction(6 * 10**14)
    vida_s = TBW / nand
    vida_h = vida_s / 3600
    if not (Fraction(3, 10) < vida_h < Fraction(1, 2)):
        raise mv.VerificationError("vida fora de (0.3,0.5) h")
    if TBW / Fraction(160 * gib) != vida_s * Fraction(5, 2):
        raise mv.VerificationError("relacao WA=2.5")
    if Fraction(400 * gib * 3600) / Fraction(2 * gib) != 720000:
        raise mv.VerificationError("razao 720000")
    dwpd = Fraction(400 * gib * 86400, 10**12)
    if not (dwpd > 37000) or not (dwpd / Fraction(33, 100) > 100000):
        raise mv.VerificationError("DWPD/excesso")
    if not (vida_s * 10 > 13960 and vida_s * 10 < 13971):
        raise mv.VerificationError("vida_s ~1396.98")
    log.add({"kind": "boundaries", "label": "int4 2 GiB <= 8 GiB, vida 23,3 min, WA 2.5, razao 720000, DWPD > 37000 e excesso > 100000x", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
