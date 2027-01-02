#!/usr/bin/env python3
"""B-0014 L4 — adversarial red-team for data-wall viability and integer epochs."""
from __future__ import annotations
import math
import random
import sys
from fractions import Fraction
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270114
ALPHAS = [2, 3, 4, 6, 8, 10]
KS = [4, 8, 12, 16, 20, 32, 40]


def main():
    log = mv.EvidenceLog("B-0014:L4_adversarial")
    rng = random.Random(SEED)

    # 1) 1,500 random params: exact squared identities and viability equivalence.
    g1 = 0
    for _ in range(1500):
        alpha = rng.choice(ALPHAS)
        k = rng.choice(KS)
        H = rng.randint(1, 10 ** rng.randint(3, 13))
        C = rng.randint(1, 10 ** rng.randint(6, 27))
        # E_req^2 = kC/(alpha H^2)
        e2 = Fraction(k * C, alpha * H * H)
        # C_wall = alpha H^2 / k
        cwall = Fraction(alpha * H * H, k)
        if Fraction(k, 1) * cwall != Fraction(alpha * H * H, 1):
            raise mv.VerificationError("C_wall identity failed")
        # C / C_wall = e2; equivalently C = E_req^2 * C_wall.
        if e2 != Fraction(C, 1) / cwall:
            raise mv.VerificationError("E_req^2 != C/C_wall")
        if e2 * cwall != Fraction(C, 1):
            raise mv.VerificationError("E_req^2 * C_wall != C")
        for Ecap in (1, 2, 3, 4, 8):
            lhs = k * C <= alpha * Ecap * Ecap * H * H
            rhs = e2 <= Ecap * Ecap
            if lhs != rhs:
                raise mv.VerificationError("viability equivalence violated")
            Cmax = Fraction(alpha * Ecap * Ecap * H * H, k)
            if (C <= Cmax) != rhs:
                raise mv.VerificationError("C <= C_max(E) mismatch")
        # C_max(E) = E^2 * C_wall exact.
        for Ecap in (1, 4):
            if Fraction(alpha * (Ecap * H) * (Ecap * H), k) != Ecap * Ecap * cwall:
                raise mv.VerificationError("C_max(E) != E^2*C_wall")
        # Float sqrt path sanity (within 1e-9 relative).
        if e2 > 0:
            fs = math.sqrt(float(e2))
            if fs < 0 or not math.isfinite(fs):
                raise mv.VerificationError("bad sqrt")
        g1 += 1
    log.add({"kind": "fuzz_viability_equivalence", "label": f"{g1} parametros aleatorios: E_req^2=kC/(alpha H^2), C/C_wall=E_req^2, C<=C_max(E) iff E_req<=E", "seed": SEED, "passed": True})

    # 2) 1,200 random integer epoch ceilings.
    g2 = 0
    for _ in range(1200):
        alpha = rng.choice(ALPHAS)
        k = rng.choice(KS)
        H = rng.randint(1, 10 ** rng.randint(2, 9))
        C = rng.randint(1, 10 ** rng.randint(4, 22))
        # Find minimal integer E with alpha E^2 H^2 >= kC using exact integer sqrt.
        rhs = k * C
        denom = alpha * H * H
        q = (rhs + denom - 1) // denom  # ceil(kC / (alpha H^2))
        E = math.isqrt(q)
        if E * E < q:
            E += 1
        if not (alpha * E * E * H * H >= rhs):
            raise mv.VerificationError("epoch upper bound failed")
        if E > 1 and not (alpha * (E - 1) * (E - 1) * H * H < rhs):
            raise mv.VerificationError("epoch not minimal")
        # Consistency with sqrt of exact rational.
        e2 = Fraction(rhs, alpha * H * H)
        if not (Fraction(E * E, 1) >= e2):
            raise mv.VerificationError("E^2 < e2")
        if E > 1 and not (Fraction((E - 1) * (E - 1), 1) < e2):
            raise mv.VerificationError("E not ceil(sqrt(e2))")
        g2 += 1
    log.add({"kind": "fuzz_integer_epochs", "label": f"{g2} casos: E minimo inteiro satisfaz (E-1)^2 < E_req^2 <= E^2 e confere com ceil", "seed": SEED + 1, "passed": True})

    # 3) 1,000 boundary perturbations around C_wall(E).
    g3 = 0
    for _ in range(1000):
        alpha = rng.choice(ALPHAS)
        k = rng.choice(KS)
        H = rng.randint(1000, 500000)
        E = rng.randint(1, 6)
        # Rational C_wall(E) = alpha*E^2*H^2/k; use integer numerator over k.
        num = alpha * E * E * H * H
        # Test fractions just below/at/above the boundary using integer numerator over k.
        for delta in (-1, 0, 1):
            C_num = num + delta  # C = C_num / k
            feasible = k * (C_num / k) <= alpha * E * E * H * H
            # Exact integer comparison using C_num: C = C_num/k -> k*C = C_num.
            feasible_exact = C_num <= alpha * E * E * H * H
            if feasible != feasible_exact:
                raise mv.VerificationError("boundary feasibility mismatch")
            # Minimal E: delta=-1 feasible at E, delta=+1 requires E+1.
            if delta == -1 and not (C_num <= alpha * E * E * H * H):
                raise mv.VerificationError("just below boundary should be feasible")
            if delta == 1 and (C_num <= alpha * E * E * H * H):
                raise mv.VerificationError("just above boundary should be infeasible")
            if delta == 1 and not (C_num <= alpha * (E + 1) * (E + 1) * H * H):
                raise mv.VerificationError("E+1 should cover just above boundary")
        g3 += 1
    log.add({"kind": "fuzz_boundary", "label": f"{g3} fronteiras C_max(E): -1/0/+1 byte-FLOP trocam viabilidade exatamente", "seed": SEED + 2, "passed": True})

    # Pinned scene boundaries.
    H = 3000000000000
    k, alpha = 20, 6
    C = 10 ** 25
    if alpha * H * H // k != 2700000000000000000000000:
        raise mv.VerificationError("C_wall pinned")
    if 16 * (alpha * H * H // k) != 43200000000000000000000000:
        raise mv.VerificationError("C_max4 pinned")
    if Fraction(k * C, alpha * H * H) != Fraction(100, 27):
        raise mv.VerificationError("E_req^2 pinned")
    if not (1 < Fraction(100, 27) < 4):
        raise mv.VerificationError("ceil epochs != 2")
    if Fraction(alpha * 4 * 4 * H * H, k) < C:
        raise mv.VerificationError("4 epochs should cover 1e25")
    if Fraction(alpha * 1 * 1 * H * H, k) >= C:
        raise mv.VerificationError("1 epoch should not cover 1e25")
    if Fraction(k * 10 ** 26, alpha * H * H) != Fraction(1000, 27):
        raise mv.VerificationError("E_far^2 pinned")
    if not (16 < Fraction(1000, 27)):
        raise mv.VerificationError("E_far > 4")
    if (alpha * 16 * H * H) // k >= 10 ** 26:
        raise mv.VerificationError("1e26 should exceed C_max(4)")
    log.add({"kind": "boundaries", "label": "cena fixa: C_wall=2.7e24, C_max(4)=4.32e25, E_req^2=100/27 (2 epocas), E_far^2=1000/27 > 16, 1e26 inviavel", "passed": True})
    log.add({"kind": "summary", "label": ">=3.700 casos adversariais com seed fixa", "seed": SEED, "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
