#!/usr/bin/env python3
"""B-0089 L4 — adversarial red-team for layout thrashing (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270089


def main():
    log = mv.EvidenceLog("B-0089:L4_adversarial")
    rng = random.Random(SEED)
    checked = 0
    for _ in range(1200):
        nodes = rng.randint(100, 5000)
        c_l = rng.randint(1, 1000)
        layout = nodes * c_l
        n = rng.randint(1, 2000)
        s = rng.randint(0, 500)
        p = rng.randint(0, 500)
        r = rng.randint(0, 500)
        thrash = n * (layout + s + p + r)
        batch = n * s + layout + n * p + n * r
        if not (math.isfinite(float(thrash)) and thrash > 0):
            raise mv.VerificationError("non-positive cost")
        if thrash - batch != (n - 1) * layout:
            raise mv.VerificationError("difference identity violated")
        if batch > thrash:
            raise mv.VerificationError("batch slower than interleaved")
        if n == 1 and thrash != batch:
            raise mv.VerificationError("N=1 must have zero extra reflows")
        if n > 1 and layout > 0 and not (thrash > batch):
            raise mv.VerificationError("N>1 must save reflows")
        per_iter = layout + s + p + r
        budget_ns = 10**9 / 60.0
        max_upd = int(budget_ns // per_iter)
        if max_upd * per_iter > budget_ns * (1 + 1e-12):
            raise mv.VerificationError("max_upd exceeds budget")
        if (max_upd + 1) * per_iter <= budget_ns * (1 - 1e-12):
            raise mv.VerificationError("max_upd not maximal")
        checked += 1
    log.add({"kind": "fuzz_layout_thrash", "label": f"{checked} cenarios aleatorios: identidade (N-1)L, lote<=intercalado, fronteira de quadro",
             "seed": SEED, "cases": checked, "passed": True})

    # Boundary sweep N=1..200 with the fixed scenario costs.
    sweep = 0
    for n in range(1, 201):
        thrash = n * 500320
        batch = n * 50 + 500000 + n * 250 + n * 20
        if thrash - batch != (n - 1) * 500000:
            raise mv.VerificationError(f"sweep identity failed N={n}")
        if n == 1 and thrash != batch:
            raise mv.VerificationError("sweep N=1")
        if n > 1 and thrash <= batch:
            raise mv.VerificationError("sweep monotonicity")
        sweep += 1
    log.add({"kind": "sweep_N", "label": "N=1..200: diferenca = (N-1)*500000 ns exata", "cases": sweep, "passed": True})

    # Zero-cost edges and huge costs must stay finite and ordered.
    edges = 0
    for nodes, c_l, n, s, p, r in [
        (1, 1, 1, 0, 0, 0), (1000, 500, 1, 50, 250, 20), (1000, 500, 400, 0, 0, 0),
        (1, 10**6, 10**5, 1, 1, 1), (10000, 500, 10000, 50, 250, 20), (1000, 500, 400, 10**6, 0, 0),
    ]:
        layout = nodes * c_l
        thrash = n * (layout + s + p + r)
        batch = n * s + layout + n * p + n * r
        if thrash - batch != (n - 1) * layout:
            raise mv.VerificationError("edge identity")
        if batch > thrash or batch <= 0:
            raise mv.VerificationError("edge order")
        edges += 1
    log.add({"kind": "edges", "label": f"{edges} fronteiras degeneradas (N=1, custos nulos/grandes) consistentes",
             "cases": edges, "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
