#!/usr/bin/env python3
"""B-0099 L4 - adversarial red-team for RGBA8 expansion vs compressed blocks (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270099


def ceil_div(a: int, b: int) -> int:
    return (a + b - 1) // b


def block_bytes(w: int, h: int, bw: int, bh: int, bb: int) -> int:
    return ceil_div(w, bw) * ceil_div(h, bh) * bb


def main():
    log = mv.EvidenceLog("B-0099:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1200
    for _ in range(cases):
        w = rng.randint(1, 8192)
        h = rng.randint(1, 8192)
        rgba8 = w * h * 4
        astc = block_bytes(w, h, 8, 8, 16)
        etc2 = block_bytes(w, h, 4, 4, 8)
        bc7 = block_bytes(w, h, 4, 4, 16)
        if not (astc > 0 and etc2 > 0 and bc7 > 0 and rgba8 > 0):
            raise mv.VerificationError("non-positive bytes")
        r_astc = rgba8 / astc
        r_etc = rgba8 / etc2
        r_bc7 = rgba8 / bc7
        if r_astc > 16 + 1e-12 or r_etc > 8 + 1e-12 or r_bc7 > 4 + 1e-12:
            raise mv.VerificationError("compression ratio exceeds theoretical bound")
        if w % 8 == 0 and h % 8 == 0 and abs(r_astc - 16) > 1e-12:
            raise mv.VerificationError("aligned ASTC ratio must be 16")
        if w % 4 == 0 and h % 4 == 0:
            if abs(r_etc - 8) > 1e-12 or abs(r_bc7 - 4) > 1e-12:
                raise mv.VerificationError("aligned ETC2/BC7 ratio mismatch")
        # Padding waste is monotone in alignment slack.
        astc_blocks = ceil_div(w, 8) * ceil_div(h, 8)
        waste_px = astc_blocks * 64 - w * h
        if waste_px < 0:
            raise mv.VerificationError("negative padding")
        if waste_px > 0 and r_astc >= 16:
            raise mv.VerificationError("padding should strictly reduce ratio")
        # Upload time scales linearly in bytes and inversely in bandwidth.
        bw = 10 ** rng.uniform(math.log10(2e9), math.log10(3e10))
        t16_exp = 16 * rgba8 / bw * 1000
        t16_comp = 16 * astc / bw * 1000
        if not (t16_exp > t16_comp > 0):
            raise mv.VerificationError("upload not reduced")
        if abs(t16_exp / t16_comp / (rgba8 / astc) - 1.0) > 1e-9:
            raise mv.VerificationError("upload scale mismatch")
        # Decode under budget for random screen pixels.
        P = rng.randint(320 * 240, 3840 * 2160)
        c_b = rng.randint(50, 500)
        freq = rng.uniform(5e8, 4e9)
        dec_blocks = ceil_div(P, 64)
        if dec_blocks * 64 < P:
            raise mv.VerificationError("decode block coverage insufficient")
        dec_s = dec_blocks * c_b / freq
        if not (dec_s > 0 and math.isfinite(dec_s)):
            raise mv.VerificationError("invalid decode time")
    log.add({"kind": "fuzz_expansion", "label": f"{cases} random textures/screens: ratios <=16/8/4, alignment exact, padding waste, upload/decode scaling",
             "seed": SEED, "passed": True})

    # Boundary dimensions.
    for (w, h, exp_ratio) in [(1, 1, 4 / 16), (8, 8, 16.0), (7, 9, (7 * 9 * 4) / (1 * 2 * 16)),
                             (4096, 4096, 16.0), (8192, 8192, 16.0), (4095, 4095, None)]:
        rgba8 = w * h * 4
        astc = block_bytes(w, h, 8, 8, 16)
        r = rgba8 / astc
        if exp_ratio is not None and abs(r - exp_ratio) > 1e-12:
            raise mv.VerificationError(f"boundary {w}x{h} ratio {r} != {exp_ratio}")
        if w % 8 != 0 or h % 8 != 0:
            if r >= 16:
                raise mv.VerificationError("unaligned dimension must lose ratio")
    log.add({"kind": "boundaries", "label": "1x1, 8x8, 7x9, 4096x4096, 8192x8192, 4095x4095 conferidos", "passed": True})

    # Budget thresholds per channel: 16 textures 4096x4096.
    rgba_total = 16 * 4096 * 4096 * 4
    astc_total = 16 * block_bytes(4096, 4096, 8, 8, 16)
    etc_total = 16 * block_bytes(4096, 4096, 4, 4, 8)
    bc7_total = 16 * block_bytes(4096, 4096, 4, 4, 16)
    if not (astc_total * 16 == rgba_total and etc_total * 8 == rgba_total and bc7_total * 4 == rgba_total):
        raise mv.VerificationError("total budget ratios wrong")
    if not (rgba_total > 256 * 1024 * 1024 > astc_total):
        raise mv.VerificationError("256 MiB budget crossing wrong")
    log.add({"kind": "budget", "label": "16 texturas: 1 GiB vs 64 MiB (ASTC), 128 MiB (ETC2), 256 MiB (BC7); corte de 256 MiB", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
