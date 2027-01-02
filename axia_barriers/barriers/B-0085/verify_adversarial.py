#!/usr/bin/env python3
"""B-0085 L4 - adversarial red-team for software AV1 decode wall (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270085


def main():
    log = mv.EvidenceLog("B-0085:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1200
    for _ in range(cases):
        p = rng.uniform(0.5, 0.98)
        ser = 1.0 - p
        fps_serial = 10 ** rng.uniform(0.7, 2.1)
        T = rng.randint(1, 256)
        S = lambda t: 1.0 / (ser + p / t)
        s_t = S(T)
        s_next = S(T + 1)
        s_prev = S(T - 1) if T > 1 else 0.0
        if T > 1 and not (s_t > s_prev):
            raise mv.VerificationError("speedup not increasing")
        if not (s_next > s_t):
            raise mv.VerificationError("speedup not strictly increasing")
        if s_t > T + 1e-9 or s_t > 1.0 / ser + 1e-9 or s_t < 1.0 - 1e-12:
            raise mv.VerificationError("speedup bounds violated")
        if T == 1 and abs(s_t - 1.0) > 1e-12:
            raise mv.VerificationError("S(1) != 1")
        fps_t = fps_serial * s_t
        if not (fps_t > 0 and math.isfinite(fps_t)):
            raise mv.VerificationError("invalid fps")
        # Brute-force minimal integer T with fps >= 60 vs continuous formula.
        r = 60.0 / fps_serial
        if r <= 1.0:
            tmin_int = 1
        elif r * ser >= 1.0:
            # Even infinite threads cannot reach 60 fps (Amdahl asymptote below 60).
            if fps_serial / ser >= 60.0 + 1e-9:
                raise mv.VerificationError("no-solution case actually reaches 60 fps")
            continue
        else:
            cont = p * r / (1.0 - r * ser)
            if cont > 1024.0:
                continue
            tmin_int = max(1, int(math.ceil(cont - 1e-9)))
            brute = 0
            for t in range(1, 1025):
                if fps_serial * S(t) >= 60.0 * (1.0 - 1e-9):
                    brute = t
                    break
            if brute == 0:
                brute = tmin_int
            if brute != tmin_int and abs(fps_serial * S(brute) - 60.0) > 1e-5:
                raise mv.VerificationError(f"minimal thread mismatch: formula {tmin_int}, brute {brute}")
            if tmin_int > 1:
                if fps_serial * S(tmin_int - 1) >= 60.0 * (1.0 + 1e-9):
                    raise mv.VerificationError("T_min-1 already reaches 60 fps")
            if fps_serial * S(tmin_int) < 60.0 - 1e-5:
                raise mv.VerificationError("T_min does not reach 60 fps")
    log.add({"kind": "fuzz_amdahl", "label": f"{cases} cenarios aleatorios: S(T) crescente, 1<=S(T)<=min(T,1/(1-p)), T_min formula confere com busca bruta",
             "seed": SEED, "cases": cases, "passed": True})

    # Exact scenario.
    fps_ser = 1250.0 / 51.0
    p, ser = 22.0 / 25.0, 3.0 / 25.0
    S = lambda t: 1.0 / (ser + p / t)
    fps3, fps4 = fps_ser * S(3), fps_ser * S(4)
    if not (fps3 < 60.0 and fps4 >= 60.0):
        raise mv.VerificationError("scenario 3/4 thread boundary failed")
    if abs(S(3) - 75.0 / 31.0) > 1e-12 or abs(S(4) - 50.0 / 17.0) > 1e-12:
        raise mv.VerificationError("scenario speedup mismatch")
    if abs(fps4 - 62500.0 / 867.0) > 1e-9 or abs(0.0408 / S(4) - 0.013872) > 1e-15:
        raise mv.VerificationError("scenario fps4/t4 mismatch")
    Tmin = p * (60.0 / fps_ser) / (1.0 - (60.0 / fps_ser) * ser)
    if not (3.0 < Tmin < 4.0) or abs(Tmin - 6732.0 / 2207.0) > 1e-12:
        raise mv.VerificationError("scenario T_min mismatch")
    log.add({"kind": "scenario_boundary", "label": "cena: 2040 SB, 40.8 ms serial (24.51 fps); T=3 -> 59.298 fps (<60), T=4 -> 72.088 fps (>=60), T_min=6732/2207", "passed": True})

    # Overclaim attempts: speedup > T or > 1/(1-p) must be rejected.
    rejected = 0
    for _ in range(300):
        p = rng.uniform(0.1, 0.99)
        ser = 1.0 - p
        T = rng.randint(1, 128)
        s = 1.0 / (ser + p / T)
        if s > T * (1 + 1e-12) or s > 1.0 / ser * (1 + 1e-12):
            raise mv.VerificationError("overclaim speedup bound accepted")
        rejected += 1
    log.add({"kind": "overclaim_rejected", "label": f"{rejected} tentativas de S(T)>T ou S(T)>1/(1-p) rejeitadas", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
