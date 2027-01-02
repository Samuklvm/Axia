#!/usr/bin/env python3
"""B-0005 L4 — adversarial red-team for Amdahl's law bounds (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270505


def main():
    log = mv.EvidenceLog("B-0005:L4_adversarial")
    rng = random.Random(SEED)

    # 1,500 random (f, p): strict bounds and monotonicity.
    for _ in range(1500):
        f = rng.uniform(1e-9, 1.0 - 1e-9)
        s = 1.0 - f
        p = rng.randint(1, 4096)
        S = 1.0 / (s + f / p)
        lim = 1.0 / s
        if not (math.isfinite(S) and S > 0):
            raise mv.VerificationError("speedup nao finito/positivo")
        if S > p * (1 + 1e-12) or S > lim * (1 + 1e-12):
            raise mv.VerificationError("S excedeu min(p, 1/s)")
        if S < 1.0 - 1e-12:
            raise mv.VerificationError("S < 1")
        if p < 4096:
            S_next = 1.0 / (s + f / (p + 1))
            if S_next < S - 1e-12:
                raise mv.VerificationError("S nao monotono em p")
        # Equivalent form p/(s p + f) must match.
        S_alt = p / (s * p + f)
        if abs(S - S_alt) > 1e-9 * max(1.0, S):
            raise mv.VerificationError("formas algebricas divergem")
    log.add({"kind": "fuzz_amdahl", "label": "1.500 cenarios aleatorios: 1<=S<=min(p,1/s), monotono, formas coincidem",
             "seed": SEED, "cases": 1500, "passed": True})

    # 600 inverse/roundtrip cases with target below the asymptote.
    for _ in range(600):
        f = rng.uniform(0.01, 0.999)
        s = 1.0 - f
        p = rng.randint(1, 2048)
        S = 1.0 / (s + f / p)
        target = S * rng.uniform(0.5, 0.999) if S > 1.0 else 1.0
        if target < 1.0:
            target = 1.0
        if target >= 1.0 / s:
            continue
        p_star = target * f / (1.0 - target * s)
        S_back = 1.0 / (s + f / p_star)
        if abs(S_back - target) > 1e-8 * max(1.0, target):
            raise mv.VerificationError("inversa p(T) nao reproduz T")
        if p_star < 1.0 - 1e-9:
            raise mv.VerificationError("p(T)<1 para T>=1")
    log.add({"kind": "fuzz_inverse", "label": "600 casos de inversa p(T): S(p(T))=T com erro <1e-8",
             "seed": SEED + 1, "cases": 600, "passed": True})

    # Boundary cases f->0, f->1, p=1, p huge.
    for f, p, exp_lo, exp_hi in [
        (1e-12, 1024, 1.0, 1.000001),
        (0.999999999999, 1024, 900.0, 1024.0),
        (0.5, 1, 1.0, 1.0),
        (0.99, 1000000, 99.9, 100.0),
    ]:
        S = 1.0 / ((1.0 - f) + f / p)
        if not (exp_lo - 1e-9 <= S <= exp_hi + 1e-9):
            raise mv.VerificationError(f"fronteira falhou f={f} p={p} S={S}")
    log.add({"kind": "boundaries", "label": "fronteiras f->0, f->1, p=1, p=1e6 conferidas", "passed": True})
    log.add({"kind": "summary", "label": "2.100 casos aleatorios + fronteiras (seed 20270505)",
             "total_randomized_cases": 2100, "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
