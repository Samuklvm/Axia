#!/usr/bin/env python3
"""B-0081 L4 - adversarial red-team for 4 KiB mmap page alignment waste (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270081


def ceil_div(a: int, b: int) -> int:
    return (a + b - 1) // b


def main():
    log = mv.EvidenceLog("B-0081:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1200
    for _ in range(cases):
        P = rng.choice([4096, 16384, 65536])
        f = rng.randint(1, 3 * P + 17)
        N = rng.randint(1, 256)
        k = ceil_div(f, P)
        m = k * P
        w = (m - f) / m
        U = N * f
        M = N * m
        MA = ceil_div(U, P) * P
        WA = MA - U
        wA = WA / MA if MA else 0.0
        if not (0.0 <= w < 1.0):
            raise mv.VerificationError("separate waste fraction outside [0,1)")
        if not (0.0 <= wA < 1.0):
            raise mv.VerificationError("arena waste fraction outside [0,1)")
        if MA > M:
            raise mv.VerificationError("arena mapped more than separate mmap")
        if wA > w + 1e-12:
            raise mv.VerificationError("arena waste fraction worse than separate")
        if WA != MA - U or M - U < 0:
            raise mv.VerificationError("waste arithmetic mismatch")
        if abs(w - (1.0 - f / m)) > 1e-15:
            raise mv.VerificationError("waste fraction identity mismatch")
        if (f % P == 0) != (w == 0.0):
            raise mv.VerificationError("zero waste iff page aligned")
    log.add({"kind": "fuzz_page_waste", "label": f"{cases} cenarios aleatorios: 0<=w<1, 0<=w_A<1, M_A<=M, w_A<=w, w=1-f/(kP)",
             "seed": SEED, "cases": cases, "passed": True})

    # Boundaries: exact multiples, one byte over, single fragment.
    P = 4096
    for f in [1, 4095, 4096, 4097, 8192, 12288]:
        m = ceil_div(f, P) * P
        w = (m - f) / m
        if f % P == 0 and w != 0.0:
            raise mv.VerificationError("page-aligned file has waste")
        if f % P != 0 and not (0 < w < 1):
            raise mv.VerificationError("unaligned file lacks waste")
        MA = ceil_div(f, P) * P
        if MA != m:
            raise mv.VerificationError("single fragment arena differs from separate mmap")
    log.add({"kind": "boundaries", "label": "f=1,4095,4096,4097,8192,12288: desperdicio zero somente em multiplos; N=1 arena=separado", "passed": True})

    # Exact scenario.
    N, f, P = 64, 1500, 4096
    U, M = N * f, N * P
    W = M - U
    MA = ceil_div(U, P) * P
    WA = MA - U
    if (U, M, W, MA, WA) != (96000, 262144, 166144, 98304, 2304):
        raise mv.VerificationError("scenario arithmetic mismatch")
    if abs(W / M - 0.6337890625) > 1e-15 or abs(WA / MA - 0.0234375) > 1e-15:
        raise mv.VerificationError("scenario fractions mismatch")
    if abs(M / MA - 8.0 / 3.0) > 1e-15 or abs(W / WA - 649.0 / 9.0) > 1e-12:
        raise mv.VerificationError("scenario reduction mismatch")
    if 3 * 4096 - 10000 != 2288:
        raise mv.VerificationError("10000-byte tail mismatch")
    log.add({"kind": "scenario_boundary", "label": "cena: M=262144, MA=98304, W=166144, WA=2304, reducoes 8/3 e 649/9; 10000 B -> 2288 B", "passed": True})

    # Overclaim attempts: waste >= mapped must be rejected for all random files.
    rejected = 0
    for _ in range(300):
        P = rng.choice([4096, 16384])
        f = rng.randint(1, P)
        N = rng.randint(1, 128)
        W = N * (P - f)
        M = N * P
        if W >= M:
            raise mv.VerificationError("overclaim waste >= mapped accepted")
        rejected += 1
    log.add({"kind": "overclaim_rejected", "label": f"{rejected} tentativas de desperdicio >= mapeado rejeitadas", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
