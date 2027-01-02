#!/usr/bin/env python3
"""B-0091 L4 — adversarial red-team for IPC serialization overhead (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270091


def main():
    log = mv.EvidenceLog("B-0091:L4_adversarial")
    rng = random.Random(SEED)
    checked = 0
    for _ in range(1300):
        n = rng.randint(1, 20000)
        b = rng.randint(1, 65536)
        cf = rng.uniform(0.1, 20.0)
        cs = 10 ** rng.uniform(-5, -2.3)
        g = rng.randint(1, n)
        lotes = (n + g - 1) // g
        per_msg = cf + float(b) * cs
        base = float(n) * per_msg
        copy_us = float(n) * float(b) * cs
        batch = float(lotes) * cf + copy_us
        fixed_base = float(n) * cf
        fixed_batch = float(lotes) * cf
        savings = base - batch
        if not (math.isfinite(base) and math.isfinite(batch) and per_msg > 0):
            raise mv.VerificationError("non-finite cost")
        if not (1 <= lotes <= n):
            raise mv.VerificationError("bad batch count")
        if savings < -1e-6 * max(1.0, base):
            raise mv.VerificationError("batching increased cost")
        if abs(savings - (fixed_base - fixed_batch)) > 1e-6 * max(1.0, abs(savings)):
            raise mv.VerificationError("fixed saving identity violated")
        if g == 1 and abs(savings) > 1e-9 * max(1.0, base):
            raise mv.VerificationError("g=1 must not save")
        if g >= n and lotes != 1:
            raise mv.VerificationError("g>=n must coalesce to 1")
        # Shared memory with handle half the per-message copy cost.
        ch = float(b) * cs * 0.5
        shm = float(lotes) * (cf + ch)
        if not (shm <= batch * (1 + 1e-9) and shm > 0):
            raise mv.VerificationError("shm must beat batch when ch <= copy/msg")
        checked += 1
    log.add({"kind": "fuzz_ipc", "label": f"{checked} cenarios aleatorios: lote<=baseline, identidade de fixo e SHM<=lote",
             "seed": SEED, "cases": checked, "passed": True})

    # Fixed scenario: group sweep g=1..100.
    sweep = 0
    prev_batch = None
    for g in range(1, 101):
        lotes = (3000 + g - 1) // g
        batch_us = float(lotes) * 2.5 + float(3000 * 4096) * 0.0008
        if prev_batch is not None and batch_us > prev_batch + 1e-9:
            raise mv.VerificationError("batch cost not nonincreasing in g")
        prev_batch = batch_us
        if batch_us > 17330.4 + 1e-9:
            raise mv.VerificationError("batch above baseline")
        if g == 50 and abs(batch_us - 9980.4) > 1e-6:
            raise mv.VerificationError("g=50 expected 9980.4 us")
        sweep += 1
    log.add({"kind": "group_sweep", "label": "g=1..100: custo de lote nao cresce e g=50 = 9980,4 us", "cases": sweep, "passed": True})

    # Frame budget boundaries for divisible group sizes.
    budget_us = 1000000.0 / 60.0
    boundary = 0
    for g in range(1, 151):
        lotes = (3000 + g - 1) // g
        batch_us = float(lotes) * 2.5 + 9830.4
        fits = batch_us <= budget_us
        needed = math.ceil((17330.4 - budget_us) / 2.5)
        # Each saved message saves 2.5 us of fixed cost.
        if (3000 - lotes) < needed and fits:
            raise mv.VerificationError("insufficient fixed saving but fits")
        if lotes == 1 and not fits:
            raise mv.VerificationError("single batch must fit budget")
        boundary += 1
    log.add({"kind": "budget_boundary", "label": "g=1..150: pelo menos ceil(663,733/2,5)=266 mensagens fixas evitadas para caber",
             "cases": boundary, "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
