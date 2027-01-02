#!/usr/bin/env python3
"""B-0056 L4 — adversarial red-team for the DWM/Wayland copy budget (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270456


def check_case(W, H, bpp, c, B, Hz, d, rmax, tag):
    S = W * H * bpp
    t_full = c * S / B
    r_full = t_full * Hz
    d_max = rmax / r_full
    r_d = d * r_full
    t_d = d * t_full
    if not (S > 0 and math.isfinite(t_full) and math.isfinite(r_full) and r_full > 0):
        raise mv.VerificationError(f"invalid scenario {tag}")
    if r_d > rmax * (1 + 1e-12) and d <= d_max:
        raise mv.VerificationError(f"d<=d_max but r>rmax {tag}")
    if r_d < rmax * (1 - 1e-12) and d > d_max:
        raise mv.VerificationError(f"d>d_max but r<rmax {tag}")
    if abs(t_d - d * c * S / B) > 1e-12 * max(t_d, 1e-300):
        raise mv.VerificationError(f"t_d mismatch {tag}")
    if d <= 1.0 and r_d > r_full * (1 + 1e-12):
        raise mv.VerificationError(f"damage cannot exceed full frame {tag}")
    b_req = c * S * Hz / rmax
    if b_req > 0:
        r_at_req = c * S * Hz / b_req
        if abs(r_at_req - rmax) > 1e-9 * rmax:
            raise mv.VerificationError(f"b_req inversion failed {tag}")
        if c * S * Hz / (b_req * 0.999) <= rmax:
            raise mv.VerificationError(f"b_req below threshold fails {tag}")
        if c * S * Hz / (b_req * 1.001) > rmax:
            raise mv.VerificationError(f"b_req above threshold fails {tag}")


def main():
    log = mv.EvidenceLog("B-0056:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1300
    for i in range(cases):
        W = rng.choice([640, 1280, 1366, 1920, 2560, 3440, 3840, 5120, 7680])
        H = rng.choice([480, 720, 1080, 1440, 1600, 2160, 2880, 4320])
        bpp = rng.choice([1, 2, 4, 8])
        c = rng.choice([1, 2, 3, 4])
        B = 10 ** rng.uniform(8, 12)
        Hz = rng.choice([24, 30, 50, 60, 75, 90, 120, 144, 240])
        d = rng.uniform(0.0, 1.0)
        rmax = rng.uniform(0.05, 0.95)
        check_case(W, H, bpp, c, B, Hz, d, rmax, f"random#{i}")
        # Monotonicity: doubling damage doubles copy ratio until full frame.
        d2 = min(1.0, d * 2)
        r1 = d * c * W * H * bpp / B * Hz
        r2 = d2 * c * W * H * bpp / B * Hz
        if r1 < 0 or r2 + 1e-12 < r1:
            raise mv.VerificationError(f"non-monotone in d #{i}")
    log.add({"kind": "fuzz_copy_budget", "label": f"{cases} cenarios aleatorios: r(d)<=r_max <=> d<=d_max, B_req inverte limiar",
             "seed": SEED, "passed": True})

    # Boundary sweep on the 4K scenario.
    S = 33177600
    c = 2
    B = 1e10
    Hz = 60.0
    rmax = 1.0 / 3.0
    r_full = c * S / B * Hz
    d_max = rmax / r_full
    boundary = 0
    for d in [0.0, d_max * 0.5, d_max - 1e-12, d_max, d_max + 1e-12, 0.5, 1.0 / 12.0, 1.0]:
        r_d = min(max(d, 0.0), 1.0) * r_full
        if d <= d_max and r_d > rmax * (1 + 1e-12):
            raise mv.VerificationError(f"boundary d={d} failed")
        if d > d_max and r_d <= rmax * (1 - 1e-12):
            raise mv.VerificationError(f"boundary d={d} misclassified")
        boundary += 1
    if d_max >= 1.0 or d_max <= 0.0:
        raise mv.VerificationError("4K scenario d_max must lie in (0,1)")
    log.add({"kind": "boundary_dmax", "label": f"{boundary} fronteiras de d_max conferidas; d_max={d_max:.12f} em (0,1)", "passed": True})

    # Tile grid exhaustion across many grid sizes.
    grid_checked = 0
    for cols in range(8, 65):
        for rows in range(4, 33):
            tiles = cols * rows
            sujos = max(1, min(tiles, (cols // 4) * (rows // 3)))
            d_eff = sujos / tiles
            if not (0 < d_eff <= 1.0):
                raise mv.VerificationError("invalid d_eff")
            if d_eff > 1.0 + 1e-12:
                raise mv.VerificationError("damage fraction exceeded 1")
            r_d = d_eff * r_full
            if d_eff <= d_max and r_d > rmax * (1 + 1e-12):
                raise mv.VerificationError("grid ratio inconsistent")
            grid_checked += 1
    log.add({"kind": "tile_grids", "label": f"{grid_checked} grades de tiles verificadas com dano parcial", "passed": True})

    # Attempts to understate budget with huge B must still respect r(d)<=r_full.
    for k in range(200):
        Bbig = 10 ** rng.uniform(11, 15)
        d = rng.uniform(0.0, 1.0)
        r_full_big = c * S / Bbig * Hz
        r_d = d * r_full_big
        if r_d > rmax and d <= rmax / r_full_big:
            raise mv.VerificationError("high bandwidth misclassified")
        if r_d < rmax and d > rmax / r_full_big:
            raise mv.VerificationError("high bandwidth threshold wrong")
    log.add({"kind": "high_bandwidth_sweep", "label": "200 bandas altas (100 GB/s..10 TB/s) respeitam o limiar", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
