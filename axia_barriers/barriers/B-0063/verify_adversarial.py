#!/usr/bin/env python3
"""B-0063 L4 — adversarial red-team for GC micro-stutter vs per-frame arena (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270463


def main():
    log = mv.EvidenceLog("B-0063:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1300
    for i in range(cases):
        H0 = rng.randint(1024 * 1024, 256 * 1024 * 1024)
        A = rng.randint(32 * 1024, 4 * 1024 * 1024)
        F = rng.randint(60, 2400)
        t_nom = rng.uniform(0.005, 0.016)
        t0 = rng.uniform(1e-5, 5e-3)
        Lv = rng.randint(1024 * 1024, 64 * 1024 * 1024)
        Rs = rng.uniform(1e9, 8e9)
        tr = rng.uniform(1e-7, 1e-5)
        budget = 1.0 / 60.0
        P = (H0 + A - 1) // A
        K = F // P
        if not (P >= 1 and 0 <= K <= F):
            raise mv.VerificationError(f"invalid period/collections #{i}")
        # Direct frame-loop simulation for the collected frames.
        alloc = 0
        sim_k = 0
        for _ in range(F):
            alloc += A
            if alloc >= H0:
                alloc = 0
                sim_k += 1
        if sim_k != K:
            raise mv.VerificationError(f"simulated collections {sim_k} != floor(F/P) {K} #{i}")
        Tg = t0 + Lv / Rs
        gc_frame = t_nom + Tg
        arena_frame = t_nom + tr
        if not (math.isfinite(Tg) and Tg > 0 and gc_frame > t_nom):
            raise mv.VerificationError(f"bad GC pause #{i}")
        if gc_frame <= t_nom:
            raise mv.VerificationError(f"GC pause not added #{i}")
        if arena_frame < t_nom or arena_frame <= 0:
            raise mv.VerificationError(f"bad arena frame #{i}")
        stutters = K if (gc_frame > budget and t_nom <= budget) else 0
        stutter_frac = stutters / F
        if not (0.0 <= stutter_frac <= 1.0):
            raise mv.VerificationError(f"stutter fraction out of range #{i}")
        total_pause = K * Tg
        if total_pause < 0 or total_pause > F * gc_frame + 1e-12:
            raise mv.VerificationError(f"pause total out of range #{i}")
        total_reset = F * tr
        if total_reset < 0 or total_reset > F * max(arena_frame, 1e-30):
            raise mv.VerificationError(f"reset total out of range #{i}")
        if arena_frame <= budget and stutters > 0 and t_nom <= budget:
            # Arena is strictly cheaper per frame than GC collection frame.
            if arena_frame > gc_frame:
                raise mv.VerificationError(f"arena slower than GC frame #{i}")
        # Doubling A cannot increase P; doubling H0 cannot decrease P.
        P2 = (H0 + 2 * A - 1) // (2 * A)
        if P2 > P:
            raise mv.VerificationError(f"P not monotone in A #{i}")
        P3 = (2 * H0 + A - 1) // A
        if P3 < P:
            raise mv.VerificationError(f"P not monotone in H0 #{i}")
        # Arena fits peak allocation.
        M = A + rng.randint(0, A)
        if M < A:
            raise mv.VerificationError(f"arena smaller than allocation #{i}")
        if H0 / M <= 0.0 or not math.isfinite(H0 / M):
            raise mv.VerificationError(f"invalid heap/arena ratio #{i}")
    log.add({"kind": "fuzz_gc", "label": f"{cases} cenarios: simulacao quadro-a-quadro == floor(F/ceil(H0/A)), pausas e fracoes consistentes, monotonia",
             "seed": SEED, "passed": True})

    # Period and collection boundaries.
    boundaries = 0
    for H0 in [1024, 4096, 100000, 25165824]:
        for A, expect_p in [(H0, 1), (H0 // 2, 2), (H0 // 2 + 1, 2), (H0 + 1, 1), (1, H0)]:
            if A <= 0:
                continue
            P = (H0 + A - 1) // A
            if P != expect_p:
                raise mv.VerificationError(f"period boundary wrong H0={H0} A={A}: {P} != {expect_p}")
            boundaries += 1
    H0, A = 25165824, 786432
    P = (H0 + A - 1) // A
    if P != 32:
        raise mv.VerificationError("scenario period must be 32")
    for F in [32 * 18 - 1, 32 * 18, 32 * 18 + 31, 32 * 19]:
        K = F // P
        if K != F // 32:
            raise mv.VerificationError("collection boundary mismatch")
        boundaries += 1
    if 600 // P != 18 or 599 // P != 18 or 575 // P != 17 or 576 // P != 18:
        raise mv.VerificationError("scenario frame boundaries wrong")
    log.add({"kind": "period_boundaries", "label": f"{boundaries} fronteiras de P=ceil(H0/A) e K=floor(F/P) conferidas (600/32=18)", "passed": True})

    # Frame-time boundary around 1/60 with exact pause.
    Tg = 0.0015 + 8388608 / 4e9
    if not (0.0145 + Tg > 1 / 60 and 0.0145 < 1 / 60 and 0.0145 + 2e-6 < 1 / 60):
        raise mv.VerificationError("scenario frame-time cliff wrong")
    if abs(Tg - 0.003597152) > 1e-15:
        raise mv.VerificationError("scenario pause mismatch")
    log.add({"kind": "frame_boundary", "label": "14.5 ms cabe; 14.5+3.597152=18.097152 ms estoura; arena 14.502 ms cabe", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
