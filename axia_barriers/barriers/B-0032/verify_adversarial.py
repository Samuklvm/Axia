#!/usr/bin/env python3
"""B-0032 L4 — adversarial red-team for the zRAM CPU ceiling (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270432


def main():
    log = mv.EvidenceLog("B-0032:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1500
    for _ in range(cases):
        P = rng.choice([2048.0, 4096.0, 8192.0, 16384.0])
        f = 10 ** rng.uniform(7, 10)
        D = 10 ** rng.uniform(6, 9.2)
        r = rng.uniform(1.0, 8.0)
        c = P * (5.0 + 2.0 * r)
        T = f / (5.0 + 2.0 * r)
        U = D * (5.0 + 2.0 * r) / f
        if not (math.isfinite(c) and c > 0 and math.isfinite(T) and T > 0):
            raise mv.VerificationError("non-positive cost or throughput")
        if abs(T * c / P - f) > 1e-6 * f:
            raise mv.VerificationError("T*P/c diverges from f")
        if abs(U - D / T) > 1e-9 * max(1.0, U):
            raise mv.VerificationError("U != D/T")
        if U <= 1.0:
            if T + 1e-9 * D < D:
                raise mv.VerificationError("U<=1 but throughput below demand")
        else:
            if T >= D:
                raise mv.VerificationError("U>1 but throughput meets demand")
        Rmax = (f / D - 5.0) / 2.0
        if f >= 7.0 * D:
            if not (Rmax >= 1.0):
                raise mv.VerificationError("Rmax below 1 despite r=1 feasible")
            # U(r)<=1 iff r <= Rmax
            if (U <= 1.0 + 1e-12) != (r <= Rmax + 1e-12):
                raise mv.VerificationError("Rmax boundary mismatch")
        else:
            if U <= 1.0:
                raise mv.VerificationError("even r=1 should saturate when f<7D")
        # Raising compression ratio can only raise CPU cost and reduce throughput.
        r2 = r + rng.uniform(0.01, 1.0)
        T2 = f / (5.0 + 2.0 * r2)
        if not (T2 < T):
            raise mv.VerificationError("throughput not decreasing in r")
    log.add({"kind": "fuzz_zram", "label": f"{cases} cenarios aleatorios: custo, vazao, U, Rmax e monotonicidade", "seed": SEED, "passed": True})

    # Exact scenario boundaries.
    f = 1200000000.0
    D = 140000000.0
    P = 4096.0
    r_req = 640.0 / 256.0
    if P * (5.0 + 2.0 * r_req) != 40960.0:
        raise mv.VerificationError("scenario cost")
    if f / (5.0 + 2.0 * r_req) != 120000000.0:
        raise mv.VerificationError("scenario throughput")
    if abs(D / (f / (5.0 + 2.0 * r_req)) - 7.0 / 6.0) > 1e-15:
        raise mv.VerificationError("scenario utilization")
    log.add({"kind": "boundary_scenario", "label": "cena 256 MiB/640 MiB: U=7/6, taxa=120 MB/s, Rmax=25/14", "passed": True})

    # Batch of 256 pages: slower than arrival for every r >= 2.5.
    for _ in range(500):
        r = rng.uniform(2.5, 8.0)
        ciclos = 256.0 * P * (5.0 + 2.0 * r)
        tempo = ciclos / f
        chegada = 256.0 * P / D
        if tempo <= chegada:
            raise mv.VerificationError("batch finished before arrival at r>=2.5")
    log.add({"kind": "batch_backlog", "label": "500 razoes r>=2.5: lote de 256 paginas sempre atrasa", "passed": True})

    # Threshold sweep: r below Rmax passes, above fails.
    for k in range(1, 200):
        r = 1.0 + k * 0.01
        U = D * (5.0 + 2.0 * r) / f
        if (U <= 1.0) != (r <= (f / D - 5.0) / 2.0 + 1e-12):
            raise mv.VerificationError("threshold sweep mismatch")
    log.add({"kind": "threshold_sweep", "label": "199 pontos em r=1.00..2.99 conferem contra Rmax", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
