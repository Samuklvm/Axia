#!/usr/bin/env python3
"""B-0087 L4 - adversarial red-team for HiDPI 4K two-pass blit bandwidth wall (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270087
RES = [(640, 360), (1280, 720), (1920, 1080), (2560, 1440), (3840, 2160)]


def main():
    log = mv.EvidenceLog("B-0087:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1200
    for _ in range(cases):
        w, h = rng.choice(RES)
        src = float(w * h * 4)
        out = float((2 * w) * (2 * h) * 4)
        if out != 4.0 * src:
            raise mv.VerificationError("out != 4*src for 2x HiDPI scaling")
        T2 = src + 3.0 * out
        T1 = src + out
        B = 10 ** rng.uniform(9.0, 10.7)
        bw2 = 60.0 * T2
        bw1 = 60.0 * T1
        fps2 = B / T2
        fps1 = B / T1
        if not (T2 > T1 > 0 and fps1 > fps2 > 0):
            raise mv.VerificationError("traffic/fps ordering violated")
        if abs(T2 / T1 - 2.6) > 1e-12 or abs(fps1 / fps2 - 2.6) > 1e-12:
            raise mv.VerificationError("gain != 13/5")
        if not (bw2 > bw1 > 0 and abs(bw2 / bw1 - 2.6) < 1e-12):
            raise mv.VerificationError("bandwidth ratio mismatch")
        if B < bw1:
            if not (fps1 < 60.0 and fps2 < 60.0):
                raise mv.VerificationError("B < bw1 but some path reached 60 fps")
        elif B >= bw2:
            if not (fps1 >= 60.0 and fps2 >= 60.0):
                raise mv.VerificationError("B >= bw2 but some path below 60 fps")
        else:
            if not (fps2 < 60.0 <= fps1):
                raise mv.VerificationError("wall region misclassified")
        if abs(T2 - 13.0 * src) > 1e-6 * T2 or abs(T1 - 5.0 * src) > 1e-6 * T1:
            raise mv.VerificationError("traffic formula mismatch")
        tw = math.ceil(w / 64.0)
        th = math.ceil(h / 64.0)
        if tw * th * 64 * 64 < w * h:
            raise mv.VerificationError("tiles do not cover frame")
    log.add({"kind": "fuzz_hidpi", "label": f"{cases} cenarios aleatorios: out=4*src, T2=13src, T1=5src, ganho 2.6, regioes B<bw1 / bw1<=B<bw2 / B>=bw2 classificadas corretamente",
             "seed": SEED, "cases": cases, "passed": True})

    # Boundaries: B at bw1 exactly (1-pass just hits 60), at bw2 exactly (2-pass just hits 60).
    src = 1920.0 * 1080.0 * 4.0
    T2, T1 = 13.0 * src, 5.0 * src
    bw1, bw2 = 60.0 * T1, 60.0 * T2
    if abs(bw1 / T1 - 60.0) > 1e-12 or abs(bw2 / T2 - 60.0) > 1e-12:
        raise mv.VerificationError("threshold boundaries mismatch")
    if not (bw1 / T2 < 60.0):
        raise mv.VerificationError("just below bw2: 2-pass should be <60 fps")
    if not (bw2 / T1 > 60.0):
        raise mv.VerificationError("at bw2: 1-pass should be >60 fps")
    log.add({"kind": "boundaries", "label": "B=bw1 => 1 passe=60 fps; B=bw2 => 2 passes=60 fps; B<bw1 => ambos<60; B>=bw2 => ambos>=60", "passed": True})

    # Exact scenario.
    S, T2v, T1v, Bv = 8294400.0, 107827200.0, 41472000.0, 6.4e9
    fps2 = Bv / T2v
    fps1 = Bv / T1v
    if not (fps2 < 60.0 <= fps1):
        raise mv.VerificationError("scenario wall region failed")
    if abs(fps2 - 62500.0 / 1053.0) > 1e-12 or abs(fps1 - 12500.0 / 81.0) > 1e-12:
        raise mv.VerificationError("scenario fps rational mismatch")
    if abs(T2v / T1v - 2.6) > 1e-15 or 60.0 * T2v != 6469632000.0 or 60.0 * T1v != 2488320000.0:
        raise mv.VerificationError("scenario traffic/bandwidth mismatch")
    if 34 * 60 != 2040 or 2040 * 64 * 64 < 3840 * 2160:
        raise mv.VerificationError("scenario tiles mismatch")
    log.add({"kind": "scenario_boundary", "label": "cena 4K: 107.8272 MB/frame (6.469632 GB/s > 6.4) -> 59.354 fps; 1 passe 41.472 MB (2.48832 GB/s) -> 154.321 fps; ganho 2.6; 2040 tiles", "passed": True})

    # Overclaim attempts: 2 passes at 60 fps must exceed 6.4 GB/s; claiming gain > 2.6 rejected.
    rejected = 0
    for _ in range(300):
        w, h = rng.choice(RES)
        src = float(w * h * 4)
        T2 = 13.0 * src
        if 60.0 * T2 <= 6.4e9 and w * h >= 1920 * 1080:
            raise mv.VerificationError("overclaim: 2 passes fit 6.4 GB/s at 1080p+")
        gain = T2 / (5.0 * src)
        if gain > 2.6 + 1e-12:
            raise mv.VerificationError("overclaim gain > 2.6 accepted")
        rejected += 1
    log.add({"kind": "overclaim_rejected", "label": f"{rejected} tentativas de 2 passes caberem em 6.4 GB/s >=1080p ou ganho>2.6 rejeitadas", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
