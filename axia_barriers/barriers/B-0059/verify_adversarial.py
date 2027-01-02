#!/usr/bin/env python3
"""B-0059 L4 — adversarial red-team for transparency overdraw / early-Z (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270459


def t_total(P, L, R, Bm, blend_b, t_op):
    return t_op + max(P * L / R, P * L * blend_b / Bm)


def shaded_layers(L, a):
    s = 0.0
    trans = 1.0
    for _ in range(L):
        s += trans
        trans *= (1.0 - a)
    return s, trans


def main():
    log = mv.EvidenceLog("B-0059:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1300
    for i in range(cases):
        P = rng.uniform(1e4, 1e7)
        L = rng.randint(1, 64)
        R = 10 ** rng.uniform(8, 10)
        Bm = 10 ** rng.uniform(9, 11)
        blend_b = rng.choice([4.0, 8.0, 16.0])
        t_op = rng.uniform(0.0005, 0.012)
        a = rng.uniform(0.05, 0.95)
        Hz = rng.choice([30, 60, 90, 120, 144, 240])
        budget = 1.0 / Hz
        R_eff = min(R, Bm / blend_b)
        t = t_total(P, L, R, Bm, blend_b, t_op)
        if not (math.isfinite(t) and t > 0):
            raise mv.VerificationError(f"non-finite frame time #{i}")
        if abs(t - (t_op + P * L / R_eff)) > 1e-9 * t:
            raise mv.VerificationError(f"R_eff formula mismatch #{i}")
        lmax_real = (budget - t_op) * R_eff / P
        if lmax_real >= 1.0:
            lf = int(math.floor(lmax_real))
            t_f = t_total(P, lf, R, Bm, blend_b, t_op)
            t_f1 = t_total(P, lf + 1, R, Bm, blend_b, t_op)
            if t_f > budget * (1 + 1e-9) + 1e-15:
                raise mv.VerificationError(f"floor lmax exceeds budget #{i}")
            if t_f1 <= budget * (1 - 1e-9):
                raise mv.VerificationError(f"floor+1 should exceed budget #{i}")
            if (t <= budget) and L > lf + 1:
                raise mv.VerificationError(f"misclassified layer count #{i}")
        # Early-Z accumulation.
        s_loop, trans_loop = shaded_layers(L, a)
        s_closed = (1.0 - (1.0 - a) ** L) / a
        if abs(s_loop - s_closed) > 1e-9 * max(s_closed, 1e-30):
            raise mv.VerificationError(f"closed form mismatch #{i}")
        if not (s_closed > 0.0 and s_closed <= L + 1e-9):
            raise mv.VerificationError(f"shaded out of (0,L] #{i}")
        if s_closed > 1.0 / a + 1e-9:
            raise mv.VerificationError(f"shaded exceeds geometric bound 1/a #{i}")
        if not (0.0 <= trans_loop <= 1.0):
            raise mv.VerificationError(f"transmittance out of [0,1] #{i}")
        reduction = L / s_closed
        if reduction < 1.0 - 1e-12:
            raise mv.VerificationError(f"early-Z increased layers #{i}")
        t_eff = t_op + P * s_closed / R_eff
        if t_eff > t + 1e-9 * max(t, 1e-30):
            raise mv.VerificationError(f"early-Z slower than baseline #{i}")
        # More layers cannot reduce shaded total.
        if L > 1:
            s_prev, _ = shaded_layers(L - 1, a)
            if s_closed + 1e-12 < s_prev:
                raise mv.VerificationError(f"shaded not monotone in L #{i}")
    log.add({"kind": "fuzz_overdraw", "label": f"{cases} cenarios aleatorios: penhasco por R_eff, L_max, serie fechada e early-Z",
             "seed": SEED, "passed": True})

    # Boundary sweep around the 1080p cliff.
    P = 2073600.0
    R = 1.2e9
    Bm = 12.8e9
    t_op = 0.004
    budget = 1.0 / 60.0
    boundaries = 0
    for L in range(1, 17):
        t = t_total(P, L, R, Bm, 8.0, t_op)
        if (t <= budget) != (L <= 7):
            raise mv.VerificationError(f"1080p cliff misclassified at L={L}")
        boundaries += 1
    for L in [1, 2, 4, 8, 16, 32, 64]:
        for a in [0.1, 0.25, 0.5, 0.75, 0.9]:
            s, tr = shaded_layers(L, a)
            if abs(s - (1 - tr) / a) > 1e-9 * max(s, 1e-30):
                raise mv.VerificationError("boundary series mismatch")
            if s > 1.0 / a + 1e-9 or s < 1.0 - 1e-12:
                raise mv.VerificationError("boundary bound mismatch")
            boundaries += 1
    log.add({"kind": "boundary_cliff", "label": f"{boundaries} fronteiras de L e alpha conferidas (L<=7 cabe, L>=8 estoura)", "passed": True})

    # Exact memorization bonds: alpha=0.5, L=8, 16, 32.
    if abs(shaded_layers(8, 0.5)[0] - 1.9921875) > 1e-15:
        raise mv.VerificationError("8-layer shaded must be 1.9921875")
    for L in [8, 16, 32]:
        s, tr = shaded_layers(L, 0.5)
        if abs(tr - 0.5 ** L) > 1e-15:
            raise mv.VerificationError("transmittance power mismatch")
        if s >= 2.0:
            raise mv.VerificationError("alpha=0.5 shaded must stay below 2")
    log.add({"kind": "alpha_half_bounds", "label": "alpha=0.5: shaded < 2 para L=8,16,32; trans = 2^-L", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
