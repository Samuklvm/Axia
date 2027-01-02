#!/usr/bin/env python3
"""B-0039 L4 — adversarial CPU/decode scenarios and codec selector (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270439
KCODES = (0.8, 2.0, 2.5)
RCODES = (2.1, 3.5, 3.0)


def selector(target, ips_mb, costs=KCODES, ratios=RCODES):
    best = 0.0
    for k, r in zip(costs, ratios):
        ceiling = ips_mb / k
        if ceiling >= target and r > best:
            best = r
    return best


def main():
    log = mv.EvidenceLog("B-0039:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1200
    for _ in range(cases):
        c = rng.randint(1, 64)
        f = 10 ** rng.uniform(8, 10.5)
        ipc = rng.uniform(0.05, 4.0)
        k = rng.uniform(0.1, 12.0)
        r = rng.uniform(1.0, 20.0)
        R = 10 ** rng.uniform(4, 10.5)
        I = c * f * ipc
        Tdec = I / k
        U = R * k / I
        creq = R * k / (f * ipc)
        Rc = R / r
        if not all(math.isfinite(x) and x > 0 for x in (I, Tdec, U, creq, Rc)):
            raise mv.VerificationError("non-finite or non-positive quantity")
        if abs(U - R / Tdec) > 1e-9 * max(1.0, U):
            raise mv.VerificationError("U != R/T_dec")
        if abs(creq - c * U) > 1e-9 * max(1.0, creq):
            raise mv.VerificationError("c_req != c*U")
        if abs(Rc * r - R) > 1e-9 * max(1.0, R):
            raise mv.VerificationError("R_c*r != R")
        # Pass conditions must be equivalent.
        pass_u = U <= 1.0 + 1e-12
        pass_t = Tdec >= R * (1.0 - 1e-12)
        pass_c = creq <= c * (1.0 + 1e-12)
        if not (pass_u == pass_t == pass_c):
            raise mv.VerificationError("pass conditions disagree")
        # Larger k worsens utilization and ceiling.
        k2 = k * rng.uniform(1.01, 2.0)
        if not (Tdec / k2 * k < Tdec and (R * k2 / I) > U):
            raise mv.VerificationError("monotonic in k failed")
    log.add({"kind": "fuzz_decode", "label": f"{cases} cenarios aleatorios: nucleos, freq, IPC, k, r, alvo; equivalencia das 3 condicoes de passe e monotonicidade", "seed": SEED, "passed": True})

    # Exact scenario: 900 MB/s, only LZ4 passes; c_req and compressed rates.
    ips_mb = 1500.0
    ceilings = [ips_mb / k for k in KCODES]
    if ceilings != [1875.0, 750.0, 600.0]:
        raise mv.VerificationError("ceilings")
    us = [900.0 * k / ips_mb for k in KCODES]
    if us != [0.48, 1.2, 1.5]:
        raise mv.VerificationError("utilizations")
    creqs = [900.0 * k / 750.0 for k in KCODES]
    if creqs != [0.96, 2.4, 3.0]:
        raise mv.VerificationError("c_req")
    comps = [900.0 / r for r in RCODES]
    if abs(comps[0] - 900.0 / 2.1) > 1e-12 or abs(comps[1] - 900.0 / 3.5) > 1e-12 or comps[2] != 300.0:
        raise mv.VerificationError("compressed rates")
    if selector(900.0, ips_mb) != 2.1:
        raise mv.VerificationError("selector at 900")
    if selector(500.0, ips_mb) != 3.5:
        raise mv.VerificationError("selector at 500")
    if selector(1900.0, ips_mb) != 0.0:
        raise mv.VerificationError("selector at 1900")
    log.add({"kind": "boundary_scenario", "label": "900 MB/s: tetos 1875/750/600, U 0.48/1.2/1.5, c_req 0.96/2.4/3.0; seletor 900->2.1, 500->3.5, 1900->0", "passed": True})

    # Sweep targets 1..2200 MHz in 1 MB/s steps: selector changes on ceilings and picks max ratio.
    prev = None
    for target in range(1, 2201):
        got = selector(float(target), ips_mb)
        allowed = []
        for k, r in zip(KCODES, RCODES):
            if ips_mb / k >= target:
                allowed.append(r)
        expect = max(allowed) if allowed else 0.0
        if got != expect:
            raise mv.VerificationError(f"selector sweep mismatch at {target}")
        if target > 1875 and got != 0.0:
            raise mv.VerificationError("above max ceiling should be unavailable")
        if 751 <= target <= 1875 and got != 2.1:
            raise mv.VerificationError("only LZ4 in 751..1875")
        if 601 <= target <= 750 and got != 3.5:
            raise mv.VerificationError("Zstd should win in 601..750")
        if target <= 600 and got != 3.5:
            raise mv.VerificationError("Zstd wins all <=600")
    log.add({"kind": "selector_sweep", "label": "alvo 1..2200 MB/s: 751..1875 LZ4, 601..750 Zstd, <=600 Zstd, >1875 nenhum", "passed": True})

    # Zero/edge targets and k extremes.
    if selector(0.0, ips_mb) != 3.5:
        raise mv.VerificationError("target 0 should pick max ratio Zstd")
    if selector(750.0, ips_mb) != 3.5 or selector(750.0001, ips_mb) != 2.1:
        raise mv.VerificationError("exact 750 boundary")
    if selector(1875.0, ips_mb) != 2.1 or selector(1875.0001, ips_mb) != 0.0:
        raise mv.VerificationError("exact 1875 boundary")
    for c in (1, 2, 4, 8, 16):
        for f in (1e9, 1.5e9, 3e9):
            for ipc in (0.25, 0.5, 1.0, 2.0):
                I = c * f * ipc / 1e6
                for R in (100.0, 500.0, 900.0, 2000.0):
                    for k in (0.5, 0.8, 2.0, 2.5, 4.0):
                        U = R * k / I
                        if not (0.0 < U < float("inf")):
                            raise mv.VerificationError("extreme grid")
                        if (U <= 1.0) != (I / k >= R * (1 - 1e-12)):
                            raise mv.VerificationError("grid pass equivalence")
    log.add({"kind": "grid_boundary", "label": "grade 5x3x4x4x5 de c/f/IPC/alvo/k: equivalencia U<=1 sse teto>=alvo", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
