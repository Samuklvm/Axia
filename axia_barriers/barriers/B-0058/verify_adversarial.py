#!/usr/bin/env python3
"""B-0058 L4 — adversarial red-team for TBDR tile capacity / spill (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270458


def main():
    log = mv.EvidenceLog("B-0058:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1300
    for i in range(cases):
        T = rng.choice([8, 16, 32, 64])
        C = rng.choice([32768, 65536, 98304, 131072, 196608, 262144, 524288, 1048576])
        W = rng.choice([320, 640, 1280, 1366, 1920, 2560, 3840, 7680])
        H = rng.choice([240, 480, 720, 1080, 1440, 2160, 4320])
        b = float(rng.randint(1, 1024))
        Bd = 10 ** rng.uniform(9, 12)
        px = T * T
        b_max = C / px
        ws = px * b
        overflow = max(0.0, ws - C)
        if (overflow > 0.0) != (ws > C):
            raise mv.VerificationError(f"overflow threshold mismatch #{i}")
        if b <= b_max and overflow > 1e-9 * C:
            raise mv.VerificationError(f"b<=b_max produced spill #{i}")
        if b > b_max and overflow <= 0.0:
            raise mv.VerificationError(f"b>b_max produced no spill #{i}")
        tx = -(-W // T)
        ty = -(-H // T)
        if not ((tx - 1) * T < W <= tx * T and (ty - 1) * T < H <= ty * T):
            raise mv.VerificationError(f"tile ceiling wrong #{i}")
        tiles = tx * ty
        spill = tiles * overflow
        dram = 2 * spill
        if dram < spill or spill < 0:
            raise mv.VerificationError(f"negative spill #{i}")
        if tiles < 1:
            raise mv.VerificationError(f"zero tiles #{i}")
        passes = 1 if b <= b_max else int(math.ceil(b / b_max))
        if passes * b_max + 1e-9 * b_max < b:
            raise mv.VerificationError(f"passes do not cover b #{i}")
        if passes > 1 and (passes - 1) * b_max >= b:
            raise mv.VerificationError(f"passes not minimal #{i}")
        if px * (b / passes) > C * (1 + 1e-9):
            raise mv.VerificationError(f"split pass does not fit tile SRAM #{i}")
        t_spill = dram / Bd
        if not (math.isfinite(t_spill) and t_spill >= 0):
            raise mv.VerificationError(f"bad time #{i}")
    log.add({"kind": "fuzz_tile_capacity", "label": f"{cases} cenarios aleatorios: overflow>0 <=> T^2*b>C, passes minimos cabem em C",
             "seed": SEED, "passed": True})

    # Boundary sweep around b_max for many (T, C).
    boundaries = 0
    for T in [8, 16, 32, 64]:
        for C in [32768, 65536, 131072, 262144, 1048576]:
            b_max = C / (T * T)
            for b in [b_max * 0.5, b_max, math.nextafter(b_max, math.inf), b_max * 1.0000001, b_max * 2.0]:
                px = T * T
                overflow = max(0.0, px * b - C)
                if b <= b_max and overflow > 1e-9 * C:
                    raise mv.VerificationError(f"boundary fits but spilled T={T} C={C} b={b}")
                if b > b_max * (1 + 1e-12) and overflow <= 0:
                    raise mv.VerificationError(f"boundary over capacity but no spill T={T} C={C}")
                boundaries += 1
    log.add({"kind": "capacity_boundary", "label": f"{boundaries} fronteiras de b_max=C/T^2 conferidas", "passed": True})

    # Frame-budget classification boundary: spill time vs 1/60 s.
    budget = 1.0 / 60.0
    for k in range(200):
        tiles = rng.randint(100, 10000)
        ov = rng.randint(1, 500000)
        Bd = 10 ** rng.uniform(9, 11)
        t = 2 * tiles * ov / Bd
        spill_max = Bd * budget / 2
        if (t <= budget) != (tiles * ov <= spill_max * (1 + 1e-12)):
            raise mv.VerificationError(f"budget classification mismatch #{k}")
        if abs(t - 2 * tiles * ov / Bd) > 1e-12 * max(t, 1e-30):
            raise mv.VerificationError(f"spill time formula mismatch #{k}")
    log.add({"kind": "budget_boundary", "label": "200 fronteiras de tempo de spill contra 1/60 s conferidas", "passed": True})

    # Splitting always eliminates spill; verify across random configs.
    for _ in range(300):
        T = rng.choice([8, 16, 32])
        C = rng.choice([32768, 65536, 131072])
        b = rng.uniform(1.0, 2000.0)
        px = T * T
        passes = 1 if px * b <= C else int(math.ceil(px * b / C))
        per_pass = px * b / passes
        if per_pass > C * (1 + 1e-12):
            raise mv.VerificationError("split overflow remains")
        if passes > 1 and px * b / (passes - 1) <= C * (1 - 1e-12):
            raise mv.VerificationError("split not minimal (extra pass)")
    log.add({"kind": "split_check", "label": "300 divisoes em passes: spill zero e numero minimo de passes", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
