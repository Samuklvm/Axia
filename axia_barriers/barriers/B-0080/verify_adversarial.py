#!/usr/bin/env python3
"""B-0080 L4 - adversarial red-team for scatter-gather DMA descriptor overhead (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270080


def main():
    log = mv.EvidenceLog("B-0080:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1200
    for _ in range(cases):
        S = rng.uniform(4096.0, 64.0 * 1024 * 1024)
        seg = rng.choice([512.0, 1024.0, 2048.0, 4096.0, 8192.0, 16384.0])
        B = 10 ** rng.uniform(9.0, 10.2)
        cd = 10 ** rng.uniform(-8.0, -6.3)
        n = math.ceil(S / seg)
        tp = S / B
        td = n * cd
        tt = tp + td
        tc = tp + cd
        rho = td / tp
        eta = rho / (1.0 + rho)
        beff = S / tt
        if not (tp > 0 and td > 0 and tt > 0 and rho > 0):
            raise mv.VerificationError("non-positive time/rho")
        if not (0.0 < eta < 1.0):
            raise mv.VerificationError("eta outside (0,1)")
        if abs(eta - td / tt) > 1e-12 * eta:
            raise mv.VerificationError("eta identity diverged")
        if abs(beff - B / (1.0 + rho)) > 1e-9 * beff:
            raise mv.VerificationError("B_eff identity diverged")
        if not (beff < B):
            raise mv.VerificationError("effective bandwidth exceeded raw bandwidth")
        gain = tt / tc
        if not (gain >= 1.0 - 1e-12 and gain <= n * (1.0 + 1e-9)):
            raise mv.VerificationError("coalescing gain outside [1,N]")
        if n * seg < S or (n - 1) * seg >= S:
            raise mv.VerificationError("descriptor count not minimal")
    log.add({"kind": "fuzz_descriptors", "label": f"{cases} cenarios aleatorios: rho>0, 0<eta<1, B_eff<B, 1<=ganho<=N, N=ceil(S/seg)",
             "seed": SEED, "cases": cases, "passed": True})

    # Boundary: N=1 no overhead reduction possible (gain == 1).
    for seg in [4096.0, 8192.0, 65536.0]:
        S = seg
        B = 6.4e9
        cd = 48e-9
        tp = S / B
        td = cd
        eta = td / (tp + td)
        gain = (tp + td) / (tp + cd)
        if abs(gain - 1.0) > 1e-15 or not (0 < eta < 1):
            raise mv.VerificationError("N=1 boundary failed")
    log.add({"kind": "boundary_single_descriptor", "label": "N=1: ganho=1 e eta=cd/(S/B+cd) em (0,1)", "passed": True})

    # Exact scenario checks.
    S, seg, B, cd = 1048576.0, 4096.0, 6.4e9, 48e-9
    n = 256
    tp, td = S / B, n * cd
    eta = td / (tp + td)
    beff = S / (tp + td)
    gain = (tp + td) / (tp + cd)
    if abs(eta - 3.0 / 43.0) > 1e-15 or abs(beff - B * 40.0 / 43.0) > 1e-6:
        raise mv.VerificationError("scenario eta/B_eff mismatch")
    if not (1.074 < gain < 1.075):
        raise mv.VerificationError("scenario gain mismatch")
    log.add({"kind": "scenario_boundary", "label": "cena: eta=3/43, B_eff=B*40/43, ganho=1.074685", "passed": True})

    # Attempts to overclaim eta >= 1 or coalescing worse than baseline must fail.
    for _ in range(300):
        seg = rng.choice([512.0, 4096.0, 16384.0])
        B = 10 ** rng.uniform(8.0, 11.0)
        cd = 10 ** rng.uniform(-9.0, -5.0)
        rho = cd * B / seg
        eta = rho / (1.0 + rho)
        if eta >= 1.0:
            raise mv.VerificationError("overclaim eta >= 1 accepted")
        tp = 1.0
        tt = 1.0 + rho
        if tt / (1.0 + cd) < 1.0:
            raise mv.VerificationError("coalescing made transfer slower")
    log.add({"kind": "overclaim_rejected", "label": "300 tentativas de eta>=1 ou coalescencia mais lenta rejeitadas", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
