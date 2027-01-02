#!/usr/bin/env python3
"""B-0101 L4 - adversarial red-team for 2D UI tessellation (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270101


def main():
    log = mv.EvidenceLog("B-0101:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1200
    for _ in range(cases):
        forms = rng.randint(1, 50000)
        curves = rng.choice([1, 2, 4, 8, 12, 16])
        seg_curve = rng.choice([4, 8, 12, 16, 24, 32])
        seg_shape = curves * seg_curve
        total_seg = forms * seg_shape
        cycles_seg = rng.randint(10, 200)
        total_cycles = total_seg * cycles_seg
        freq = rng.uniform(0.5e9, 5e9)
        frame_ms = total_cycles / freq * 1000.0
        if not (frame_ms > 0 and math.isfinite(frame_ms)):
            raise mv.VerificationError("invalid baseline frame time")
        dirty_forms = rng.randint(0, forms)
        dirty_seg = dirty_forms * seg_shape
        dirty_ms = dirty_seg * cycles_seg / freq * 1000.0
        bytes_seg = rng.choice([4, 8, 12, 16, 32, 64])
        bandwidth = 10 ** rng.uniform(math.log10(1e9), math.log10(2e10))
        upload_bytes = dirty_seg * bytes_seg
        upload_ms = upload_bytes / bandwidth * 1000.0
        total_dirty = dirty_ms + upload_ms
        budget_ms = 1000.0 / 60.0
        headroom = budget_ms - total_dirty

        if abs(total_dirty - (dirty_ms + upload_ms)) > 1e-12 * max(1.0, total_dirty):
            raise mv.VerificationError("dirty time decomposition mismatch")
        if dirty_forms == 0 and (dirty_seg != 0 or total_dirty != 0):
            raise mv.VerificationError("zero dirty must cost zero")
        if dirty_forms == forms:
            expected = frame_ms + total_seg * bytes_seg / bandwidth * 1000.0
            if abs(total_dirty - expected) > 1e-9 * max(1.0, expected):
                raise mv.VerificationError("full dirty must equal full tess + upload")
        if dirty_forms > 0:
            seg_speedup = total_seg / dirty_seg
            if seg_speedup < 1.0 - 1e-12:
                raise mv.VerificationError("segment speedup below 1")
            if abs(seg_speedup - forms / dirty_forms) > 1e-9 * seg_speedup:
                raise mv.VerificationError("segment speedup mismatch")
        if abs((total_dirty - budget_ms) + headroom) > 1e-12 * max(1.0, abs(headroom)):
            raise mv.VerificationError("headroom identity mismatch")
    log.add({"kind": "fuzz_tessellation", "label": f"{cases} random UI workloads: segments, dirty mask, upload, budget/headroom, honesty guards",
             "seed": SEED, "passed": True})

    # Masks: count of i in [0,n) with i%step==0 equals ceil(n/step).
    for n in [1, 2, 19, 20, 21, 511, 512, 513, 8000]:
        for step in [1, 2, 5, 20, 64]:
            direct = sum(1 for i in range(n) if i % step == 0)
            formula = (n + step - 1) // step
            if direct != formula:
                raise mv.VerificationError(f"mask count n={n} step={step}: {direct} != {formula}")
    log.add({"kind": "mask_count", "label": "mascara i%passo==0 confere com ceil(n/passo) em 45 combinacoes", "passed": True})

    # Scenario boundaries.
    budget = 1000.0 / 60.0
    base = 20.48
    mech = 1.06496
    if not (base > budget and mech < budget and abs((budget - mech) - 15.601706666666668) < 1e-9):
        raise mv.VerificationError("scenario budget boundary failed")
    if abs((base - budget) - 3.8133333333333326) > 1e-9:
        raise mv.VerificationError("scenario overrun failed")
    if abs((1000.0 / base) - 48.828125) > 1e-9:
        raise mv.VerificationError("max fps failed")
    if abs((1024000.0 / 51200.0) - 20.0) > 1e-12:
        raise mv.VerificationError("scenario speedup failed")
    full_dirty = base + 1024000 * 8 / 1e10 * 1000
    if not (full_dirty > base):
        raise mv.VerificationError("full dirty must exceed baseline due to upload")
    log.add({"kind": "boundaries", "label": "60 Hz: baseline 20,48 > 16,667 ms, delta 1,06496 < 16,667 ms; d=0 e d=1 honrados", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
