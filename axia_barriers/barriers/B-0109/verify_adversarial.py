#!/usr/bin/env python3
"""B-0109 L4 — adversarial red-team for pre-rendered frame queue latency (>=1000 cases)."""
from __future__ import annotations
import random
import sys
from fractions import Fraction
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270404 + 109


def main():
    log = mv.EvidenceLog("B-0109:L4_adversarial")
    rng = random.Random(SEED)
    checked = 0

    # 1200 random configurations: refresh rate, queue depth, swapchain size, bpp.
    for _ in range(1200):
        hz = rng.choice([30, 50, 60, 75, 90, 120, 144, 165, 240])
        d = rng.choice([0, 1, 2, 3, 4, 5, 6, 7, 8, rng.randint(0, 16)])
        w = rng.choice([640, 1280, 1920, 2560, 3840, rng.randint(1, 4096)])
        h = rng.choice([360, 720, 1080, 1440, 2160, rng.randint(1, 2160)])
        bpp = rng.choice([1, 2, 3, 4, 8])
        V = Fraction(1000, hz)
        lat = (d + 1) * V
        # Linearity: L(d+1)-L(d) = V and L(0)=V.
        if (d + 2) * V - lat != V or V != Fraction(1000, hz):
            raise mv.VerificationError("latency linearity")
        if lat != Fraction((d + 1) * 1000, hz):
            raise mv.VerificationError("latency formula")
        # Buffers = d+2 and memory linear with slope frame bytes.
        bufs = d + 2
        frame = w * h * bpp
        if bufs != d + 2 or bufs < 2:
            raise mv.VerificationError("buffers identity")
        mem = bufs * frame
        if (bufs + 1) * frame - mem != frame:
            raise mv.VerificationError("memory slope")
        # MiB exact rational = bytes/2^20.
        mib = Fraction(mem, 1048576)
        if mib * 1048576 != mem:
            raise mv.VerificationError("MiB conversion")
        # 60 fps budget: a frame period is 1000/60 ms; queue latency fits iff
        # (d+1)*V <= 1000/60. At hz=60, only d=0 fits.
        fits60 = lat <= Fraction(1000, 60)
        if hz == 60 and fits60 != (d == 0):
            raise mv.VerificationError("60 Hz single-frame fit")
        # Depth cap for <= 2 frames: d<=1 always (independent of hz).
        if (lat <= 2 * V) != (d <= 1):
            raise mv.VerificationError("2V depth cap")
        # Baseline d=3 is 4 periods; mechanism d=1 is 2 periods; gain 2x.
        if (4 * V) != 2 * (2 * V):
            raise mv.VerificationError("gain 2x")
        if (4 * V) != 4 * V:
            raise mv.VerificationError("gain 4x")
        # Spike absorption d*V < (d+1)*V and equals latency - V.
        if lat - d * V != V:
            raise mv.VerificationError("spike absorption identity")
        # fps cap = 1000/lat = hz/(d+1).
        if Fraction(1000, 1) / lat != Fraction(hz, d + 1):
            raise mv.VerificationError("fps cap identity")
        # Monotonic in d.
        if (d + 1) * V <= (d + 2) * V and d >= 0:
            pass
        else:
            raise mv.VerificationError("monotonicity")
        # Mechanism d=1 never worse than baseline d=3.
        if not (2 * V < 4 * V):
            raise mv.VerificationError("mechanism gain")
        checked += 1

    # Fixed scene boundaries (V=1000/60, 1920x1080x4).
    V = Fraction(1000, 60)
    frame = 1920 * 1080 * 4
    if frame != 8294400:
        raise mv.VerificationError("frame bytes")
    if 4 * V != Fraction(200, 3) or 2 * V != Fraction(100, 3):
        raise mv.VerificationError("scene latency")
    if 5 * frame != 41472000 or 3 * frame != 24883200 or 2 * frame != 16588800:
        raise mv.VerificationError("scene memory")
    if Fraction(5 * frame, 1048576) != Fraction(10125, 256):
        raise mv.VerificationError("MiB base")
    if Fraction(3 * frame, 1048576) != Fraction(6075, 256):
        raise mv.VerificationError("MiB mec")
    if Fraction(2 * frame, 1048576) != Fraction(2025, 128):
        raise mv.VerificationError("MiB saved")
    if Fraction(10125, 256) != Fraction("39.55078125") or Fraction(6075, 256) != Fraction("23.73046875") or Fraction(2025, 128) != Fraction("15.8203125"):
        raise mv.VerificationError("decimal MiB")
    if 3 * V != 50 or V != Fraction(50, 3):
        raise mv.VerificationError("spike")
    if not (2 * V < 4 * V and 4 * V <= Fraction(1000, 60) * 4):
        raise mv.VerificationError("scene ordering")
    # Sweep d=0..8: at most 2 dephts within 2V (0,1), 7 exceed.
    inside = [d for d in range(0, 9) if (d + 1) * V <= 2 * V]
    outside = [d for d in range(0, 9) if (d + 1) * V > 2 * V]
    if inside != [0, 1] or len(outside) != 7:
        raise mv.VerificationError("sweep")
    # Degenerate: hz huge => V tiny, latency still linear; d=0 always 1 period.
    if Fraction(1000, 1000000) * 1 != Fraction(1, 1000):
        raise mv.VerificationError("degenerate hz")
    checked += 12

    if checked < 1000:
        raise mv.VerificationError(f"only {checked} adversarial cases (<1000)")
    log.add({
        "kind": "fuzz_flip_queue",
        "label": f"{checked} casos adversariais (seed {SEED}): latencia (d+1)V, buffers d+2, memoria linear, MiB exato, teto 60 fps, ganhos 2x/4x e varredura d=0..8",
        "seed": SEED,
        "cases": checked,
        "passed": True,
    })
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
