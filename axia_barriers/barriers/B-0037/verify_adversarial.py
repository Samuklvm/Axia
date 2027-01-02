#!/usr/bin/env python3
"""B-0037 L4 — adversarial cold-load scenarios and boundaries (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270437


def main():
    log = mv.EvidenceLog("B-0037:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1500
    for _ in range(cases):
        S = rng.uniform(1e6, 5e11)
        L = rng.randint(1, 256)
        R = 10 ** rng.uniform(6, 10.5)
        o = rng.uniform(0.0, 0.2)
        k = rng.randint(1, L)
        Sl = S / L
        u = Sl / R + o
        total = L * u
        io = S / R
        first = k * u
        gain = total / first
        if not all(math.isfinite(x) and x >= 0 for x in (Sl, u, total, io, first, gain)):
            raise mv.VerificationError("non-finite or negative quantity")
        if abs(total - (io + L * o)) > 1e-9 * max(1.0, total):
            raise mv.VerificationError("T_cold != S/R + L*o")
        if abs(gain - L / k) > 1e-9 * max(1.0, gain):
            raise mv.VerificationError("gain != L/k")
        if io > total + 1e-9 * max(1.0, total):
            raise mv.VerificationError("floor S/R exceeded")
        if first > total + 1e-9 * max(1.0, total):
            raise mv.VerificationError("first token after full load")
        if k == L and abs(gain - 1.0) > 1e-12:
            raise mv.VerificationError("k=L should give gain 1")
        # Monotonicity: bigger o cannot decrease total; bigger R cannot increase total.
        o2 = o + rng.uniform(0.0, 0.05)
        total2 = L * (Sl / R + o2)
        if total2 < total - 1e-9 * max(1.0, total):
            raise mv.VerificationError("not monotone in overhead")
        R2 = R * rng.uniform(1.0, 2.0)
        total3 = L * (Sl / R2 + o)
        if total3 > total + 1e-9 * max(1.0, total):
            raise mv.VerificationError("not monotone decreasing in bandwidth")
        # Progressive delivery never lowers the physical floor.
        if first < 0.0 or total - io < -1e-9:
            raise mv.VerificationError("negative component")
    log.add({"kind": "fuzz_cold_load", "label": f"{cases} cenarios aleatorios: S, L, R, o, k; decomposicao, ganho, piso e monotonicidade", "seed": SEED, "passed": True})

    # Exact scenario.
    S, L, R, o, k = 7516192768.0, 32, 500000000.0, 0.012, 2
    Sl = S / L
    u = Sl / R + o
    total = L * u
    first = k * u
    if Sl != 234881024.0 or total != 15.416385536 or first != 0.963524096 or S / R != 15.032385536 or total / first != 16.0:
        raise mv.VerificationError("exact scenario mismatch")
    log.add({"kind": "boundary_scenario", "label": "7 GiB/32 camadas/500 MB/s/12 ms: total 15.416385536 s, primeiro 0.963524096 s, ganho 16x", "passed": True})

    # Zero overhead => total equals pure I/O; bandwidth doubling halves total.
    for L in (1, 2, 8, 32, 64, 128):
        S = 7 * 1024 * 1024 * 1024
        R = 500000000.0
        total0 = L * ((S / L) / R)
        if abs(total0 - S / R) > 1e-6:
            raise mv.VerificationError("o=0 should give pure I/O")
        total_double = L * ((S / L) / (2 * R))
        if abs(total_double * 2 - total0) > 1e-6:
            raise mv.VerificationError("doubling R should halve total")
    log.add({"kind": "edge_overhead_zero", "label": "o=0 => T_cold=S/R; dobrar R divide o total por 2 em L=1..128", "passed": True})

    # k sweep: gain L/k, first-token strict ordering for k<L.
    for L in range(1, 65):
        for k in range(1, L + 1):
            u = 0.5
            total = L * u
            first = k * u
            if first > total + 1e-15:
                raise mv.VerificationError("first > total")
            if k < L and not (first < total):
                raise mv.VerificationError("first not strictly below total")
            if abs(total / first - L / k) > 1e-12:
                raise mv.VerificationError("gain mismatch")
    log.add({"kind": "k_sweep", "label": "L=1..64 e k=1..L: ganho L/k e primeiro token <= total, estrito para k<L", "passed": True})

    # Tiny/huge bandwidth extremes remain finite and positive.
    for R in (1e5, 1e6, 1e8, 1e10, 1e12):
        S = 7516192768.0
        L = 32
        u = (S / L) / R + 0.012
        if not (u > 0 and math.isfinite(u * L)):
            raise mv.VerificationError("extreme bandwidth")
    log.add({"kind": "bandwidth_extremes", "label": "R de 100 kB/s a 1 TB/s: u e total finitos e positivos", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
