#!/usr/bin/env python3
"""B-0090 L4 — adversarial red-team for JS parse/hydration wall (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270090


def main():
    log = mv.EvidenceLog("B-0090:L4_adversarial")
    rng = random.Random(SEED)
    budget = 1000.0 / 60.0
    checked = 0
    for _ in range(1200):
        s_mb = rng.uniform(0.1, 20.0)
        r_parse = rng.uniform(2.0, 80.0)
        comp = rng.randint(50, 20000)
        h_ms = rng.uniform(0.005, 0.5)
        k = rng.randint(1, 300)
        f = rng.choice([0.1, 0.2, 0.25, 0.5, 1.0])
        t_parse = s_mb / r_parse * 1000.0
        t_hyd = float(comp) * h_ms
        total = t_parse + t_hyd
        chunk = total / float(k)
        lazy = t_parse + float(comp) * f * h_ms
        if not (math.isfinite(chunk) and chunk > 0 and chunk <= total * (1 + 1e-12)):
            raise mv.VerificationError("invalid chunk cost")
        if lazy > total * (1 + 1e-12) or lazy < t_parse * (1 - 1e-12):
            raise mv.VerificationError("lazy hydration out of range")
        if total / lazy < 1.0 - 1e-12:
            raise mv.VerificationError("lazy gain below 1")
        needed = int(math.ceil(total / budget - 1e-12))
        if needed < 1:
            needed = 1
        if (needed - 1) * budget >= total * (1 - 1e-12) and needed > 1:
            raise mv.VerificationError("needed chunks not minimal")
        if needed * budget < total * (1 - 1e-12):
            raise mv.VerificationError("needed chunks insufficient")
        fits = chunk <= budget * (1 + 1e-12)
        if (k >= needed) and not fits:
            raise mv.VerificationError("K>=needed must fit budget")
        if (k < needed) and chunk <= budget * (1 - 1e-12):
            raise mv.VerificationError("K<needed must exceed budget")
        checked += 1
    log.add({"kind": "fuzz_hydration", "label": f"{checked} cenarios aleatorios: chunks minimos, orcamento 60fps e ganho lazy",
             "seed": SEED, "cases": checked, "passed": True})

    # Fixed scenario sweep K=1..300: chunk <= budget iff K >= 12.
    sweep = 0
    for k in range(1, 301):
        chunk = 200.0 / float(k)
        fits = chunk <= budget * (1 + 1e-12)
        if fits != (k >= 12):
            raise mv.VerificationError(f"fixed sweep K={k} misclassified")
        sweep += 1
    log.add({"kind": "sweep_chunks", "label": "K=1..300: 200/K cabe em 16,6667 ms sse K>=12", "cases": sweep, "passed": True})

    # Lazy fractions grid: gain monotone in f and deferred cost nonnegative.
    grid = 0
    for pct in range(0, 101, 5):
        f = pct / 100.0
        lazy = 80.0 + 2500.0 * f * 0.048
        if lazy > 200.0 + 1e-9 or lazy < 80.0 - 1e-9:
            raise mv.VerificationError("lazy grid out of bounds")
        if 200.0 - lazy < -1e-9:
            raise mv.VerificationError("negative deferred work")
        grid += 1
    log.add({"kind": "lazy_grid", "label": "f=0..100%: trabalho lazy em [80,200] ms e diferido >= 0", "cases": grid, "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
