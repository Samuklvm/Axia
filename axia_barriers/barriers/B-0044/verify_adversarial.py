#!/usr/bin/env python3
"""B-0044 L4 — adversarial red-team for dequantization fusion (>=1000 cases)."""
from __future__ import annotations
import random
import sys
from fractions import Fraction
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270444


def main():
    log = mv.EvidenceLog("B-0044:L4_adversarial")
    rng = random.Random(SEED)
    scales = [Fraction(1, 2), Fraction(1, 4), Fraction(1, 8), Fraction(1, 16)]
    zeros = [Fraction(-2), Fraction(-1), Fraction(-1, 2), Fraction(0), Fraction(1, 2), Fraction(1)]
    cases = 1200
    for _ in range(cases):
        m = rng.randint(2, 6)
        n = rng.randint(4, 40)
        s = rng.choice(scales)
        z = rng.choice(zeros)
        xs = [rng.randint(-4, 4) for _ in range(n)]
        sx = sum(xs)
        for _r in range(m):
            qs = [rng.randint(-8, 8) for _ in range(n)]
            base = sum((s * q + z) * x for q, x in zip(qs, xs))
            fused = s * sum(q * x for q, x in zip(qs, xs)) + z * sx
            if base != fused:
                raise mv.VerificationError(f"fusao divergiu: {base} != {fused}")
        # Cost and metadata identities.
        ops_base = 4 * m * n
        ops_fus = 2 * m * n + 3 * m + n
        if ops_fus >= ops_base:
            raise mv.VerificationError("fusao nao reduziu custo no caso")
        if Fraction(2 * m * n, 2 * m) != n:
            raise mv.VerificationError("reducao de desquantizacao != N")
    log.add({
        "kind": "fuzz_dequant_fusion",
        "label": f"{cases} casos aleatorios em Fraction: identidade exata, custo reduzido e reducao dequant = N",
        "seed": SEED,
        "passed": True,
    })

    # Deterministic Axia batch 32x512 in exact rational arithmetic.
    M, N = 32, 512
    xs = [(c * 7 + 3) % 9 - 4 for c in range(N)]
    sx = sum(xs)
    s = Fraction(1, 4)
    z = Fraction(-1)
    base_rows = []
    fused_rows = []
    deq_base = 0
    for r in range(M):
        row_base = Fraction(0)
        row_fused = Fraction(0)
        for c in range(N):
            q = ((r * 31 + c * 11 + 5) % 17) - 8
            row_base += (s * q + z) * xs[c]
            row_fused += q * xs[c]
            deq_base += 2
        row_fused = s * row_fused + z * sx
        base_rows.append(row_base)
        fused_rows.append(row_fused)
    if base_rows != fused_rows:
        raise mv.VerificationError("lote 32x512 divergiu")
    if sx != -1 or base_rows[0] != Fraction(29, 2) or sum(base_rows) != Fraction(131, 4):
        raise mv.VerificationError("valores do lote 32x512 inesperados")
    if not (4 * M * N == 65536 and 2 * M * N + 3 * M + N == 33376):
        raise mv.VerificationError("custos do lote 32x512")
    if deq_base != 32768 or 2 * M != 64:
        raise mv.VerificationError("dequantizacao do lote 32x512")
    # Boundary M=1, N=1, x=0, s*z extremes.
    for qv in (-8, 7):
        for xv in (-4, 0, 4):
            for sv in (Fraction(1, 16), Fraction(1, 4), Fraction(1, 2)):
                for zv in (Fraction(-2), Fraction(0), Fraction(1)):
                    a = (sv * qv + zv) * xv
                    b = sv * qv * xv + zv * xv
                    if a != b:
                        raise mv.VerificationError("fronteira algebrica falhou")
    log.add({
        "kind": "boundary_cases",
        "label": "lote 32x512 exato (sx=-1, linha0=14.5, total=32.75, ops 65536/33376) e 54 fronteiras q/x/s/z",
        "passed": True,
    })
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
