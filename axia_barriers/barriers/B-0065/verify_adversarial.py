#!/usr/bin/env python3
"""B-0065 L4 — adversarial red-team battery (>=1000 seeded cases)."""
from __future__ import annotations
import math
import random
import sys
from fractions import Fraction
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270465


def main():
    log = mv.EvidenceLog("B-0065:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1200

    checked = 0
    unstable_cases = 0
    for _ in range(cases):
        num = rng.randint(1, 500)
        den = rng.randint(100, 500)
        u = Fraction(num, den)
        tr = 2 - u * u
        # Matriz simpletica canonica [[1-u^2, u], [-u, 1]].
        m00, m01, m10, m11 = 1 - u * u, u, -u, Fraction(1)
        det = m00 * m11 - m01 * m10
        if det != 1 or m00 + m11 != tr:
            raise mv.VerificationError("det/traco da matriz simpletica falharam")
        if (abs(tr) > 2) != (u > 2):
            raise mv.VerificationError("criterio |tr|>2 != u>2")
        if abs(tr) > 2:
            unstable_cases += 1
        # Midpoint implicito no mesmo referencial canonico.
        den_mid = 1 + u * u / 4
        q00 = (1 - u * u / 4) / den_mid
        q01 = u / den_mid
        q10 = -u / den_mid
        q11 = q00
        if q00 * q11 - q01 * q10 != 1:
            raise mv.VerificationError("det do midpoint != 1")
        x0 = Fraction(rng.randint(-50, 50), rng.randint(1, 25))
        p0 = Fraction(rng.randint(-50, 50), rng.randint(1, 25))
        x1 = q00 * x0 + q01 * p0
        p1 = q10 * x0 + q11 * p0
        if x1 * x1 + p1 * p1 != x0 * x0 + p0 * p0:
            raise mv.VerificationError("midpoint nao preservou energia exata")
        checked += 1
    if checked != cases:
        raise mv.VerificationError("contagem de casos incompleta")
    for u in (Fraction(0), Fraction(1), Fraction(1999, 1000), Fraction(2), Fraction(2001, 1000)):
        tr = 2 - u * u
        if (abs(tr) > 2) != (u > 2):
            raise mv.VerificationError(f"fronteira de estabilidade falhou em u={u}")
    u_pin = Fraction(10, 3)
    tr_pin = 2 - u_pin * u_pin
    if tr_pin != Fraction(-82, 9):
        raise mv.VerificationError("traco fixo != -82/9")
    roots = (Fraction(-9), Fraction(-1, 9))
    for lam in roots:
        if lam * lam - tr_pin * lam + 1 != 0:
            raise mv.VerificationError("raiz caracteristica fixa invalida")
    if max(abs(r) for r in roots) != 9:
        raise mv.VerificationError("raio espectral != 9")
    log.add({
        "kind": "fuzz_stability",
        "label": f"{cases} casos racionais: det=1, tr=2-u^2, instavel sse u>2 ({unstable_cases} instaveis), midpoint preserva x^2+p^2 exatamente",
        "seed": SEED,
        "passed": True,
    })
    log.add({
        "kind": "stability_boundaries",
        "label": "u=2 e vizinhos conferidos; u=10/3 -> tr=-82/9, autovalores -9 e -1/9, raio 9",
        "passed": True,
    })

    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
