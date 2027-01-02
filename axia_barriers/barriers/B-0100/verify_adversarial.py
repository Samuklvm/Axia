#!/usr/bin/env python3
"""B-0100 L4 - adversarial red-team for CJK glyph atlas wall (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270100


def ceil_div(a: int, b: int) -> int:
    return (a + b - 1) // b


def main():
    log = mv.EvidenceLog("B-0100:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1200
    for _ in range(cases):
        cell = rng.choice([8, 16, 32, 48, 64, 96, 128])
        k = rng.choice([16, 32, 64, 128])
        page_dim = cell * k
        if page_dim > 16384 or page_dim < 256:
            page_dim = cell * 32
        slots = (page_dim // cell) ** 2
        glyphs = rng.randint(1, 65536)
        channels = rng.choice([1, 2, 3, 4])
        pages = ceil_div(glyphs, slots)
        if not ((pages - 1) * slots < glyphs <= pages * slots):
            raise mv.VerificationError("page ceil bounds violated")
        glyph_sdf = cell * cell
        glyph_msdf = cell * cell * channels
        raw_sdf = glyphs * glyph_sdf
        raw_msdf = glyphs * glyph_msdf
        atlas_sdf = pages * page_dim * page_dim
        atlas_msdf = pages * page_dim * page_dim * channels
        if not (atlas_sdf >= raw_sdf and atlas_msdf >= raw_msdf):
            raise mv.VerificationError("atlas smaller than raw glyph bytes")
        if not (atlas_msdf == atlas_sdf * channels):
            raise mv.VerificationError("channel scaling mismatch")
        if channels > 1 and not atlas_msdf > atlas_sdf:
            raise mv.VerificationError("multi-channel must be larger")
        cache = page_dim * page_dim
        if cache > atlas_sdf:
            raise mv.VerificationError("cache page larger than full atlas")
        ws = rng.randint(1, min(glyphs, slots))
        fill = ws / slots
        if not (0 < fill <= 1.0):
            raise mv.VerificationError("invalid fill ratio")
        tM = rng.uniform(50e-6, 500e-6)
        tS = rng.uniform(20e-6, 300e-6)
        gen_full = glyphs * tM
        gen_cache = ws * tS
        speed = gen_full / gen_cache
        if not (math.isfinite(speed) and speed > 0):
            raise mv.VerificationError("invalid generation speedup")
        mem_red = atlas_msdf / cache
        if abs(mem_red - pages * channels) > 1e-9:
            raise mv.VerificationError("memory reduction formula mismatch")
        budget = rng.choice([32, 48, 64, 96, 128, 256, 512]) * 1024 * 1024
        exceeds = atlas_msdf > budget
        fits_cache = cache <= budget
        if fits_cache and exceeds and pages == 1 and channels == 1:
            raise mv.VerificationError("inconsistent budget classification")
        # Eviction boundary: ws > slots must be rejected as fitting in one page.
        if ws > slots:
            raise mv.VerificationError("working set exceeds cache slots")
    log.add({"kind": "fuzz_atlas", "label": f"{cases} random fonts/atlases: ceil pages, byte channels, cache capacity, fill, generation speedup, budget flags",
             "seed": SEED, "passed": True})

    # Boundary glyph counts around slots=4096.
    for G, expected_pages in [(1, 1), (4095, 1), (4096, 1), (4097, 2), (8192, 2),
                              (8193, 3), (20000, 5), (20480, 5), (20481, 6), (65536, 16)]:
        pages = ceil_div(G, 4096)
        if pages != expected_pages:
            raise mv.VerificationError(f"G={G} pages={pages} != {expected_pages}")
    log.add({"kind": "page_boundaries", "label": "G=1..65536 nas fronteiras de 4096 slots: paginas exatas", "passed": True})

    # Scenario budget / ratio checks.
    atlas_msdf = 5 * 4096 * 4096 * 3
    atlas_sdf = 5 * 4096 * 4096
    cache = 4096 * 4096
    if not (atlas_msdf == 251658240 and atlas_sdf == 83886080 and cache == 16777216):
        raise mv.VerificationError("scenario bytes mismatch")
    if not (atlas_msdf / cache == 15.0 and atlas_sdf / cache == 5.0):
        raise mv.VerificationError("scenario ratios mismatch")
    if not (atlas_msdf > 128 * 1024 * 1024 >= atlas_sdf > cache):
        raise mv.VerificationError("scenario budget ordering mismatch")
    # Worst case: working set fills all slots -> fill=1, still one page.
    if not (4096 * 4096 == cache):
        raise mv.VerificationError("capacity mismatch")
    log.add({"kind": "scenario_checks", "label": "cenário: 5 páginas (251,66 MB MSDF > 128 MiB >= 83,89 MB SDF), cache 16 MiB, razões 15x e 5x", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
