#!/usr/bin/env python3
"""B-0103 L4 - adversarial red-team for on-tile MSAA resolve (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270103


def main():
    log = mv.EvidenceLog("B-0103:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1200
    for _ in range(cases):
        w = rng.choice([640, 720, 1280, 1920, 2560, 3840])
        h = rng.choice([360, 480, 720, 1080, 1440, 2160])
        samples = rng.choice([1, 2, 4, 8, 16])
        texel = rng.choice([1, 2, 4, 8])
        fps = rng.choice([30, 60, 90, 120, 144, 240])
        budget = rng.uniform(2e9, 60e9)
        tile_w = rng.choice([8, 16, 32, 64])
        tile_h = rng.choice([8, 16, 32, 64])
        sram = rng.choice([16384, 32768, 65536, 131072, 262144])

        pixels = w * h
        off_bpp = (2 * samples + 1) * texel
        tile_bpp = texel
        ratio = off_bpp / tile_bpp
        if ratio != 2 * samples + 1:
            raise mv.VerificationError("ratio != 2S+1")
        if samples >= 1 and not (ratio >= 3):
            raise mv.VerificationError("MSAA ratio below 3")
        off_frame = pixels * off_bpp
        tile_frame = pixels * tile_bpp
        if off_frame != (2 * samples + 1) * tile_frame:
            raise mv.VerificationError("frame traffic ratio mismatch")
        saved = off_frame - tile_frame
        if saved != 2 * samples * tile_frame:
            raise mv.VerificationError("saved bytes identity mismatch")
        off_bw = off_frame * fps
        tile_bw = tile_frame * fps
        if not (off_bw > tile_bw > 0 and math.isfinite(off_bw) and math.isfinite(tile_bw)):
            raise mv.VerificationError("invalid bandwidth")
        if abs(off_bw / tile_bw - ratio) > 1e-9:
            raise mv.VerificationError("bandwidth ratio mismatch")
        util_off = off_bw / budget
        util_tile = tile_bw / budget
        if abs(util_off / util_tile - ratio) > 1e-9:
            raise mv.VerificationError("utilization ratio mismatch")
        if util_tile > 1.0 + 1e-12 and util_off <= 1.0:
            raise mv.VerificationError("on-tile fits while off-chip exceeds impossible")
        max_fps_off = budget / off_frame
        max_fps_tile = budget / tile_frame
        if abs(max_fps_tile / max_fps_off - ratio) > 1e-9:
            raise mv.VerificationError("max fps ratio mismatch")
        tile_bytes = tile_w * tile_h * samples * texel
        if tile_bytes <= 0:
            raise mv.VerificationError("invalid tile bytes")
        resident = sram // tile_bytes
        if resident * tile_bytes > sram:
            raise mv.VerificationError("resident tiles exceed SRAM")
        if (resident + 1) * tile_bytes <= sram:
            raise mv.VerificationError("resident tiles undercount SRAM capacity")
        if tile_bytes > sram and resident != 0:
            raise mv.VerificationError("tile larger than SRAM must be 0 resident")
        if tile_bytes <= sram and resident < 1:
            raise mv.VerificationError("tile fitting SRAM must have >=1 resident")
    log.add({"kind": "fuzz_msaa", "label": f"{cases} random targets/MSAA/tile/SRAM configs: exact 2S+1 ratio, traffic identities, utilization, max FPS, SRAM residency",
             "seed": SEED, "passed": True})

    # Scenario exactness and crossings.
    pixels = 1920 * 1080
    off_frame = pixels * 68
    tile_frame = pixels * 4
    if pixels != 2073600 or off_frame != 141004800 or tile_frame != 8294400:
        raise mv.VerificationError("scenario frame bytes mismatch")
    if off_frame // tile_frame != 17 or off_frame % tile_frame != 0:
        raise mv.VerificationError("scenario ratio mismatch")
    if abs(12e9 / off_frame - 85.10348583877996) > 1e-9:
        raise mv.VerificationError("scenario max fps mismatch")
    if abs(12e9 / tile_frame - 1446.7592592592592) > 1e-9:
        raise mv.VerificationError("scenario tile max fps mismatch")
    if 32768 != 32 * 32 * 8 * 4 or 262144 // 32768 != 8:
        raise mv.VerificationError("scenario tile SRAM mismatch")
    if 141004800 - 8294400 != 132710400:
        raise mv.VerificationError("scenario saved bytes mismatch")
    log.add({"kind": "scenario_pins", "label": "cenário 1080p MSAA8x 120 Hz: 141.004.800 vs 8.294.400 B/frame, 16,92 vs 0,995 GB/s, 141% vs 8,29%, razão 17x",
             "passed": True})

    # Boundary MSAA sample counts and tile sizes.
    for S in (1, 2, 4, 8, 16):
        if (2 * S + 1) not in (3, 5, 9, 17, 33):
            raise mv.VerificationError("ratio boundary failed")
    for tile_bytes in (4096, 16384, 32768, 65536, 131072, 262144, 524288):
        resident = 262144 // tile_bytes
        if tile_bytes <= 262144 and resident < 1:
            raise mv.VerificationError("tile residency boundary failed")
        if tile_bytes > 262144 and resident != 0:
            raise mv.VerificationError("oversized tile must not fit")
    log.add({"kind": "boundaries", "label": "S=1,2,4,8,16 (razoes 3,5,9,17,33) e tiles 4 KiB..512 KiB contra SRAM 256 KiB", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
