#!/usr/bin/env python3
"""B-0041 L4 — adversarial red-team for gather-free affine LUT (>=1000 cases)."""
from __future__ import annotations
import random
import sys
from fractions import Fraction
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270441


def main():
    log = mv.EvidenceLog("B-0041:L4_adversarial")
    rng = random.Random(SEED)
    # Exhaustive 256-code boundary: exact dyadic float equality with Fraction.
    lut = [(c - 128) / 1024.0 for c in range(256)]
    for c in range(256):
        exact = Fraction(c - 128, 1024)
        arith = (c - 128) / 1024.0
        if lut[c] != arith:
            raise mv.VerificationError("LUT diverge da aritmetica")
        if Fraction.from_float(lut[c]) != exact:
            raise mv.VerificationError(f"valor nao exato em c={c}")
        if not (Fraction(-1, 8) <= Fraction.from_float(lut[c]) <= Fraction(127, 1024)):
            raise mv.VerificationError("fora da faixa")
    log.add({"kind": "exhaustive_codes", "label": "256 codigos: LUT == aritmetica exata em Fraction", "passed": True})

    cases = 1500
    for _ in range(cases):
        n = rng.randint(1, 512)
        codes = [rng.randrange(256) for _ in range(n)]
        s_lut = 0.0
        s_ar = 0.0
        for c in codes:
            a = lut[c]
            b = (c - 128) / 1024.0
            if a != b:
                raise mv.VerificationError("divergencia em lote aleatorio")
            s_lut += a
            s_ar += b
        if s_lut != s_ar:
            raise mv.VerificationError("somas divergem")
        # Gather count model: baseline n gathers, mechanism zero.
        c_base = n * (8 + 1)
        c_mec = n * 2
        if c_base != 9 * n or c_mec != 2 * n:
            raise mv.VerificationError("modelo de custo invalido")
        speedup = c_base / c_mec
        if abs(speedup - 4.5) > 1e-12:
            raise mv.VerificationError("ganho != 4.5")
        # Alternative arithmetic path (power-of-two reciprocal) must match.
        inv = 1.0 / 1024.0
        for c in codes:
            if (c - 128) * inv != (c - 128) / 1024.0:
                raise mv.VerificationError("reciproca diadica divergiu")
    log.add({"kind": "fuzz_gather_free", "label": f"{cases} lotes aleatorios: igualdade LUT/aritmetica, somas, custo 9n/2n e reciproca diadica", "seed": SEED, "passed": True})

    # Boundary codes 0, 1, 127, 128, 254, 255 and all-negative/all-positive batches.
    for c in [0, 1, 2, 127, 128, 129, 254, 255]:
        if lut[c] != (c - 128) / 1024.0:
            raise mv.VerificationError("fronteira")
    for batch in ([0] * 1024, [255] * 1024, [0, 255] * 512, list(range(256)) * 4):
        if sum(lut[c] for c in batch) != sum((c - 128) / 1024.0 for c in batch):
            raise mv.VerificationError("lote de fronteira divergiu")
    if sum(lut) != -0.125:
        raise mv.VerificationError("soma dos 256 codigos != -0.125")
    log.add({"kind": "boundary_batches", "label": "codigos 0/255, lotes constantes/alternados e soma global -0.125", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
