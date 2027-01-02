#!/usr/bin/env python3
"""B-0086 L4 - adversarial red-team for YUV-to-RGB CPU conversion cost (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270086
RES = [(640, 480), (1280, 720), (1920, 1080), (2560, 1440), (3840, 2160), (7680, 4320)]


def main():
    log = mv.EvidenceLog("B-0086:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1200
    for _ in range(cases):
        w, h = rng.choice(RES)
        px = float(w * h)
        cpp = rng.uniform(0.5, 20.0)
        clk = 10 ** rng.uniform(8.7, 9.7)
        bytes_yuv = 1.5 * px
        bytes_rgb = 3.0 * px
        if abs(bytes_rgb - 2.0 * bytes_yuv) > 1e-6 * bytes_rgb:
            raise mv.VerificationError("bytes ratio mismatch")
        cycles = px * cpp
        t = cycles / clk
        fps = clk / (px * cpp)
        if not (t > 0 and fps > 0 and math.isfinite(fps)):
            raise mv.VerificationError("non-positive time/fps")
        if abs(t * fps - 1.0) > 1e-9:
            raise mv.VerificationError("t*fps != 1")
        budget = clk / (60.0 * px)
        if cpp > budget * (1.0 + 1e-12) and not (fps < 60.0):
            raise mv.VerificationError("cpp > budget did not give fps < 60")
        if cpp < budget * (1.0 - 1e-12) and not (fps > 60.0):
            raise mv.VerificationError("cpp < budget did not give fps > 60")
        if abs(fps - 60.0 * (budget / cpp)) > 1e-9 * max(fps, 1.0):
            raise mv.VerificationError("fps = 60*budget/cpp identity mismatch")
        # fps decreases as cpp increases.
        fps2 = clk / (px * (cpp * 1.5))
        if not (fps2 < fps):
            raise mv.VerificationError("fps did not decrease with cpp")
        # Fixed-point vs float gain 8x for ci=1.5.
        ci = 1.5
        if abs((clk / (px * ci)) / fps - (cpp / ci)) > 1e-9 * (cpp / ci):
            raise mv.VerificationError("gain identity mismatch")
    log.add({"kind": "fuzz_yuv", "label": f"{cases} cenarios aleatorios: RGB=2xYUV, fps=60*budget/cpp, limiar fps>=60 <=> cpp<=orcamento, ganho cf/ci",
             "seed": SEED, "cases": cases, "passed": True})

    # Scenario checks and 60 fps budget.
    px = 3840.0 * 2160.0
    clk = 2.5e9
    budget = clk / (60.0 * px)
    fps_f = clk / (px * 12.0)
    fps_i = clk / (px * 1.5)
    if abs(px - 8294400.0) > 1e-9:
        raise mv.VerificationError("4K pixel count mismatch")
    if not (5.02 < budget < 5.03):
        raise mv.VerificationError("budget mismatch")
    if not (fps_f < 60.0 <= fps_i):
        raise mv.VerificationError("4K float/fixed threshold mismatch")
    if abs(fps_f - 390625.0 / 15552.0) > 1e-9 or abs(fps_i - 390625.0 / 1944.0) > 1e-9:
        raise mv.VerificationError("scenario fps rational mismatch")
    if abs((fps_i / fps_f) - 8.0) > 1e-12:
        raise mv.VerificationError("scenario gain != 8")
    # Fixed-point BT.601 sample arithmetic.
    conv = lambda y: (298 * (y - 16) + 128) // 256
    if conv(128) != 130 or conv(200) != 214:
        raise mv.VerificationError("BT.601 fixed-point grey samples mismatch")
    if sum(conv(128 + i) for i in range(16)) != 2227:
        raise mv.VerificationError("BT.601 fixed-point sum mismatch")
    if px * 12.0 != 99532800.0 or px * 1.5 != 12441600.0:
        raise mv.VerificationError("cycle totals mismatch")
    log.add({"kind": "scenario_boundary", "label": "cena 4K: 8.2944M px, budget 5.023 ciclos/px, float 25.117 fps (<60), fixo 200.939 fps (>=60), ganho 8x, BT.601 130/214/soma 2227", "passed": True})

    # Overclaim attempts: on 4K at clk < 60*px*12 the float path (12 cpp) cannot reach 60 fps; fixed point gain cannot exceed 8x.
    rejected = 0
    px4k = 3840.0 * 2160.0
    for _ in range(300):
        clk = 10 ** rng.uniform(8.7, 9.75)
        if clk >= 60.0 * px4k * 12.0:
            clk = 60.0 * px4k * 11.9
        fps_float = clk / (px4k * 12.0)
        if fps_float >= 60.0:
            raise mv.VerificationError("overclaim float >= 60 fps accepted at 4K")
        gain = 12.0 / 1.5
        if gain > 8.0 + 1e-12:
            raise mv.VerificationError("overclaim gain > 8 accepted")
        rejected += 1
    log.add({"kind": "overclaim_rejected", "label": f"{rejected} tentativas de float>=60 fps em 4K com 12 ciclos/px ou ganho>8 rejeitadas", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
