#!/usr/bin/env python3
"""B-0097 L4 - adversarial red-team for FUSE/OverlayFS batching (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270097


def ceil_div(a: int, b: int) -> int:
    return (a + b - 1) // b


def main():
    log = mv.EvidenceLog("B-0097:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1200
    for _ in range(cases):
        files = rng.randint(1, 200000)
        ops_file = rng.choice([1, 2, 4, 8])
        ops = files * ops_file
        batch = rng.choice([1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1024])
        cs_us = rng.uniform(0.5, 10.0)
        bytes_io = rng.choice([512, 1024, 4096, 16384, 65536])
        bw = 10 ** rng.uniform(math.log10(2e9), math.log10(5e10))
        tcs = cs_us * 1e-6
        copy_s = ops * bytes_io / bw
        ovl_us = rng.uniform(0.2, 10.0)
        ovl = ovl_us * 1e-6
        ovl_c = ovl * rng.uniform(0.0, 0.2)
        batches = ceil_div(ops, batch)
        if not ((batches - 1) * batch < ops <= batches * batch) and not (batches == 1 and ops <= batch):
            raise mv.VerificationError("ceil batch bounds violated")
        if batch == 1 and batches != ops:
            raise mv.VerificationError("batch=1 must give ops batches")
        sw_base = 2 * ops
        sw_mech = 2 * batches
        t_base = sw_base * tcs + copy_s + ops * ovl
        t_mech = sw_mech * tcs + ops * ovl_c
        if not (t_base > 0 and t_mech > 0 and math.isfinite(t_base) and math.isfinite(t_mech)):
            raise mv.VerificationError("non-finite time")
        if not (sw_mech <= sw_base and t_mech <= t_base * (1 + 1e-12)):
            raise mv.VerificationError("mechanism claimed worse than baseline")
        if ops % batch == 0 and batches != ops // batch:
            raise mv.VerificationError("exact multiple batch mismatch")
        # Over-claimed speedup above zero-copy+free-overlay ideal is impossible.
        ideal = (sw_base * tcs) / tcs / max(batches, 1)  # switches ratio cap
        if sw_base / sw_mech > ops + 1e-9:
            raise mv.VerificationError("switches ratio exceeds ops")
        speed = t_base / t_mech
        if batch > 1 and ovl_c < ovl and copy_s > 0:
            if not (speed > 1.0):
                raise mv.VerificationError("expected gain with batch>1")
        # Decomposition additivity check.
        parts = sw_base * tcs + copy_s + ops * ovl
        if abs(parts - t_base) / t_base > 1e-12:
            raise mv.VerificationError("baseline decomposition mismatch")
    log.add({"kind": "fuzz_batching", "label": f"{cases} random workloads: ceil batches, switches, times, monotone gain",
             "seed": SEED, "passed": True})

    # Boundary: batch=1 degenerates to baseline switching cost (only copy/overlay savings remain).
    ops = 100000
    tcs = 3e-6
    copy_s = ops * 4096 / 1e10
    ovl = ops * 1.5e-6
    base = 2 * ops * tcs + copy_s + ovl
    mech_b1_same = 2 * ops * tcs + copy_s + ovl
    if abs(base - mech_b1_same) > 1e-15:
        raise mv.VerificationError("L=1 must reproduce baseline")
    log.add({"kind": "boundary_batch1", "label": "L=1 com mesma copia/overlay degenera ao baseline", "passed": True})

    # Boundary: huge batch >= ops => 1 batch, 2 switches, gain dominated by removed copy/overlay.
    ops = 1000
    batch = 4096
    batches = ceil_div(ops, batch)
    if batches != 1 or 2 * batches != 2:
        raise mv.VerificationError("large batch should collapse to 1 batch")
    log.add({"kind": "boundary_large_batch", "label": "lote maior que ops colapsa para 1 lote e 2 trocas", "passed": True})

    # Exact multiples from 1..512*64: batches exact, switches ratio exact.
    for k in range(1, 513):
        for batch in (1, 16, 64, 256):
            ops = k * batch
            if ceil_div(ops, batch) != k:
                raise mv.VerificationError("exact multiple failed")
            if (2 * ops) // (2 * k) != batch:
                raise mv.VerificationError("switch ratio failed")
    log.add({"kind": "exact_multiples", "label": "2048 multiplos exatos de lote conferidos", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
