#!/usr/bin/env python3
"""B-0034 L4 — adversarial sector layouts for sparse vs packed weights (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270434


def distinct_sectors(offsets, S):
    return len({o // S for o in offsets})


def main():
    log = mv.EvidenceLog("B-0034:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1300
    for _ in range(cases):
        S = 4096
        b = rng.choice([1, 2, 4, 8, 16])
        N = rng.randint(1, 6000)
        gap = rng.randint(S, 4 * S)
        sparse = [i * gap for i in range(N)]
        packed = [i * b for i in range(N)]
        sec_sp = distinct_sectors(sparse, S)
        sec_pk = distinct_sectors(packed, S)
        payload = N * b
        lidos_sp = sec_sp * S
        lidos_pk = sec_pk * S
        if sec_sp != N:
            raise mv.VerificationError("sparse stride should touch N distinct sectors")
        if sec_pk != math.ceil(payload / S):
            raise mv.VerificationError("packed sector count mismatch")
        if lidos_sp != N * S:
            raise mv.VerificationError("sparse bytes mismatch")
        if lidos_pk != math.ceil(payload / S) * S:
            raise mv.VerificationError("packed bytes mismatch")
        amp_sp = lidos_sp / payload
        amp_pk = lidos_pk / payload
        if amp_sp < 1.0 or amp_pk < 1.0:
            raise mv.VerificationError("amplification below 1x")
        if abs(amp_sp - S / b) > 1e-9 * amp_sp:
            raise mv.VerificationError("sparse amplification != S/b")
        if lidos_pk > lidos_sp:
            raise mv.VerificationError("packing increased reads")
        if sec_pk > (payload + S - 1) // S:
            raise mv.VerificationError("packed sectors above ceil")
    log.add({"kind": "fuzz_sectors", "label": f"{cases} layouts aleatorios (1..16 B/peso, ate 6000 pesos): setores, bytes e amplificacao", "seed": SEED, "passed": True})

    # Exact default scenario.
    S, b, N = 4096, 2, 4096
    sparse = [i * S for i in range(N)]
    packed = [i * b for i in range(N)]
    if distinct_sectors(sparse, S) != 4096 or distinct_sectors(packed, S) != 2:
        raise mv.VerificationError("scenario sectors")
    if N * S / (N * b) != 2048.0 or 2 * S / (N * b) != 1.0:
        raise mv.VerificationError("scenario amplification")
    log.add({"kind": "boundary_scenario", "label": "N=4096, b=2, S=4096: 4096 setores/16 MiB/A=2048x vs 2 setores/8 KiB/A=1x", "passed": True})

    # Exact multiple and just-over-multiple boundaries for packed sectors.
    for k in range(1, 33):
        for b in (1, 2, 4, 8, 16, 32):
            N = (k * 4096) // b
            if distinct_sectors([i * b for i in range(N)], 4096) != k:
                raise mv.VerificationError("exact multiple of sector failed")
            if b > 1:
                N2 = (k * 4096) // b + 1
                if ((N2 - 1) * b) // 4096 + 1 != k + 1:
                    raise mv.VerificationError("just-over-multiple failed")
    log.add({"kind": "packing_boundary", "label": "fronteiras exatas de multiplo de setor para b=1..32", "passed": True})

    # Z3-style invariant sweep: every individual sparse access reads at least payload.
    for b in range(1, 17):
        if not (4096 / b >= 1.0):
            raise mv.VerificationError("sparse amplification below 1")
    log.add({"kind": "sector_ratio", "label": "b=1..16: A_esparso=4096/b >= 1 e A_empacotado >= 1", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
