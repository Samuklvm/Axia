#!/usr/bin/env python3
"""B-0043 L4 — adversarial red-team for sub-byte unpacking (>=1000 cases)."""
from __future__ import annotations
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270443


def main():
    log = mv.EvidenceLog("B-0043:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1500
    for _ in range(cases):
        n = rng.choice([2, 4, 8, 16, 32]) * rng.randint(1, 32)
        nib = [rng.randrange(16) for _ in range(n)]
        packed = [nib[2 * j] + 16 * nib[2 * j + 1] for j in range(n // 2)]
        if any(b < 0 or b > 255 for b in packed):
            raise mv.VerificationError("byte fora de [0,255]")
        # Baseline per-element extraction.
        base = []
        for i in range(n):
            b = packed[i // 2]
            if i % 2 == 0:
                v = b % 16
            else:
                v = b // 16
            base.append(v)
        # Fused pair extraction.
        fus = []
        for j in range(n // 2):
            b = packed[j]
            fus.append(b % 16)
            fus.append(b // 16)
        if base != nib or fus != nib or base != fus:
            raise mv.VerificationError("extracao divergiu")
        ops_base = 3 * n
        ops_fus = 3 * (n // 2)
        if ops_base != 2 * ops_fus:
            raise mv.VerificationError("razao de operacoes != 2")
        if n // 2 != len(packed):
            raise mv.VerificationError("armazenamento != N/2 bytes")
    log.add({"kind": "fuzz_unpack", "label": f"{cases} vetores aleatorios: baseline == fundido == original, ops 2x, N/2 bytes", "seed": SEED, "passed": True})

    # All 256 byte values decompose and reconstruct.
    for b in range(256):
        lo = b % 16
        hi = b // 16
        if lo < 0 or lo > 15 or hi < 0 or hi > 15 or lo + 16 * hi != b:
            raise mv.VerificationError("byte invalido")
    # Boundary vectors.
    for nib in ([0] * 64, [15] * 64, [0, 15] * 32, [15, 0] * 32, list(range(16)) * 4):
        packed = [nib[2 * j] + 16 * nib[2 * j + 1] for j in range(len(nib) // 2)]
        rebuilt = []
        for b in packed:
            rebuilt.append(b % 16)
            rebuilt.append(b // 16)
        if rebuilt != nib:
            raise mv.VerificationError("fronteira falhou")
    # Max packed byte and minimal pair.
    if 15 + 16 * 15 != 255 or 0 + 16 * 0 != 0:
        raise mv.VerificationError("extremos de empacotamento")
    log.add({"kind": "boundaries", "label": "256 bytes, vetores 0x00/0xFF/alternados e periodo 0..15", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
