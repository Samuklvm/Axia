#!/usr/bin/env python3
"""B-0038 L4 — adversarial double-buffer pipeline and RAM-budget cases (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270438


def main():
    log = mv.EvidenceLog("B-0038:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1500
    for _ in range(cases):
        N = rng.randint(1, 200)
        L = rng.randint(1, 200_000_000)
        B = rng.randint(1, 2_000_000_000)
        R = 10 ** rng.uniform(5, 10)
        tcpu = rng.uniform(0.0, 2.0)
        tio = L / R
        T1 = N * (tio + tcpu)
        passo = max(tio, tcpu)
        T2 = tio + (N - 1) * passo + tcpu
        T2_io = N * tio + tcpu
        T2_cpu = tio + N * tcpu
        if not all(math.isfinite(x) and x > 0 for x in (tio, T1, T2)):
            raise mv.VerificationError("non-finite or non-positive time")
        if abs(T2 - (T2_io if tio >= tcpu else T2_cpu)) > 1e-9 * T2:
            raise mv.VerificationError("pipeline formula regime mismatch")
        if T2 > T1 + 1e-9 * T1:
            raise mv.VerificationError("double buffer slower than serial")
        G = T1 / T2
        if G < 1.0 - 1e-12 or G > N + 1e-12:
            raise mv.VerificationError(f"gain {G} outside [1, N={N}]")
        if N == 1 and abs(T2 - T1) > 1e-9 * T1:
            raise mv.VerificationError("N=1 must have no overlap gain")
        if tcpu == 0.0 and abs(T2 - T1) > 1e-9 * T1:
            raise mv.VerificationError("tcpu=0 must have no gain")
        # RAM feasibility and fallback ordering.
        fit_double = 2 * L <= B
        fit_triple = 3 * L <= B
        if fit_triple and not fit_double:
            raise mv.VerificationError("triple fit without double fit")
        if fit_double and not (L <= B / 2):
            raise mv.VerificationError("double fit != L <= B/2")
        if L > B and (fit_double or fit_triple):
            raise mv.VerificationError("fit despite L > B")
        overhead = (2 * L - L) / L
        if abs(overhead - 1.0) > 1e-15:
            raise mv.VerificationError("overhead != 100%")
        # Monotonic: more CPU time cannot lower T2; more I/O time cannot lower T2.
        T2b = tio + (N - 1) * max(tio, tcpu + 0.01) + (tcpu + 0.01)
        if T2b < T2 - 1e-9:
            raise mv.VerificationError("T2 not monotone in tcpu")
        T2c = tio * 1.01 + (N - 1) * max(tio * 1.01, tcpu) + tcpu
        if T2c < T2 - 1e-9:
            raise mv.VerificationError("T2 not monotone in tio")
    log.add({"kind": "fuzz_double_buffer", "label": f"{cases} cenarios aleatorios: N, L, B, R, tcpu; T1, T2, ganho em [1,N], viabilidade e overhead", "seed": SEED, "passed": True})

    # Exact scenario.
    L, B, N, R, tcpu = 100663296.0, 268435456.0, 24, 500000000.0, 0.15
    tio = L / R
    T1 = N * (tio + tcpu)
    T2 = tio + (N - 1) * max(tio, tcpu) + tcpu
    if tio != 0.201326592 or T1 != 8.431838208 or T2 != 4.981838208:
        raise mv.VerificationError("exact scenario timing")
    if 2 * L != 201326592.0 or B - 2 * L != 67108864.0 or 3 * L != 301989888.0 or 3 * L <= B:
        raise mv.VerificationError("exact scenario RAM")
    if B / 2 != 134217728.0 or abs(tcpu / tio - 0.7450580596923828) > 1e-15:
        raise mv.VerificationError("exact scenario rho/Lmax")
    G = T1 / T2
    if not (1.6925 < G < 1.6926):
        raise mv.VerificationError("exact scenario gain")
    log.add({"kind": "boundary_scenario", "label": "96 MiB x 24 camadas, 256 MiB: T1=8.431838208 s, T2=4.981838208 s, G=1.692515x, RAM 192 MiB, folga 64 MiB, triplo 288 MiB rejeitado", "passed": True})

    # Layer-size sweep against the 256 MiB budget.
    B = 268435456.0
    Lmax = B / 2
    for mib in (32, 64, 96, 128, 128.000001, 129, 160, 256, 512):
        L = mib * 1048576.0
        if mib <= 128:
            if not (2 * L <= B):
                raise mv.VerificationError("should fit double")
        else:
            if 2 * L <= B:
                raise mv.VerificationError("should not fit double")
        if mib >= 256 and 3 * L <= B:
            raise mv.VerificationError("triple fit boundary")
    if abs(Lmax - 134217728.0) > 1e-9:
        raise mv.VerificationError("Lmax")
    log.add({"kind": "layer_budget_sweep", "label": "32..512 MiB: fronteira exata em 128 MiB (2L<=256 MiB); 128.000001+ MiB rejeitado", "passed": True})

    # N sweep and CPU-time extremes.
    for N in range(1, 65):
        tio, tcpu = 0.201326592, 0.15
        T1 = N * (tio + tcpu)
        T2 = tio + (N - 1) * max(tio, tcpu) + tcpu
        if N == 1 and abs(T1 - T2) > 1e-15:
            raise mv.VerificationError("N=1 gain not 1")
        if N > 1 and not (T2 < T1):
            raise mv.VerificationError("N>1 must gain")
        if T1 / T2 < 1.0 or T1 / T2 > N:
            raise mv.VerificationError("gain bounds")
    for tcpu in (0.0, 1e-9, 0.15, 0.201326592, 0.5, 10.0):
        tio, N = 0.201326592, 24
        T1 = N * (tio + tcpu)
        T2 = tio + (N - 1) * max(tio, tcpu) + tcpu
        if not (1.0 <= T1 / T2 <= N + 1e-12):
            raise mv.VerificationError("tcpu extreme")
    log.add({"kind": "n_and_cpu_sweep", "label": "N=1..64 e tcpu=0..10 s: N=1 e tcpu=0 dao ganho 1; caso tcpu=tio na fronteira", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
