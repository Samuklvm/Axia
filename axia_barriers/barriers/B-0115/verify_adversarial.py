#!/usr/bin/env python3
"""B-0115 L4 — adversarial red-team for MSI-X contention model (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270415


def espera(rho, s):
    if rho >= 1.0:
        return None
    return s * (1.0 + rho / (2.0 * (1.0 - rho)))


def main():
    log = mv.EvidenceLog("B-0115:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1400
    stable_n = 0
    unstable_n = 0
    for i in range(cases):
        C = rng.choice([1, 2, 3, 4, 8])
        lam = 10 ** rng.uniform(2.5, 6.5)
        s = rng.choice([1e-6, 2e-6, 4e-6, 8e-6, 1e-5])
        K = rng.choice([1, 2, 4, 8, 16])
        rho_base = lam * s
        if rho_base >= 1.0:
            unstable_n += 1
            if espera(rho_base, s) is not None:
                raise mv.VerificationError("rho>=1 deveria ser instavel")
            continue
        stable_n += 1
        w_base = espera(rho_base, s)
        # Steering across C cores.
        lam_bal = lam / C
        w_bal = espera(lam_bal * s, s)
        # Coalescing K (with or without steering).
        w_mec = espera(lam / C / K * s, s)
        if w_base is None or w_bal is None or w_mec is None:
            raise mv.VerificationError("estabilidade inesperada")
        if not (math.isfinite(w_base) and math.isfinite(w_bal) and math.isfinite(w_mec)):
            raise mv.VerificationError("latencia nao finita")
        if w_base < s - 1e-15 or w_bal < s - 1e-15 or w_mec < s - 1e-15:
            raise mv.VerificationError("latencia abaixo do servico s")
        if w_bal > w_base + 1e-12 * w_base:
            raise mv.VerificationError("balanceamento piorou a espera")
        if w_mec > w_bal + 1e-12 * w_bal:
            raise mv.VerificationError("coalescencia piorou a espera")
        if w_mec > w_base + 1e-12 * w_base:
            raise mv.VerificationError("mecanismo piorou o baseline")
        if K > 1 and w_mec >= w_base:
            raise mv.VerificationError("coalescencia deveria reduzir a espera")
    log.add({"kind": "fuzz_queue", "label": f"{cases} configs M/D/1 ({stable_n} estaveis, {unstable_n} sobrecarga): W>=s, steering e coalescencia nunca pioram", "seed": SEED, "passed": True})

    # Vector round-robin distribution across C cores: max-min <= 1.
    for Q in (1, 7, 32, 64, 128, 257):
        for C in (1, 2, 3, 4, 8):
            loads = [0] * C
            for v in range(Q):
                loads[v % C] += 1
            if max(loads) - min(loads) > 1 or sum(loads) != Q:
                raise mv.VerificationError(f"distribuicao desbalanceada Q={Q} C={C}")
    log.add({"kind": "vector_rr", "label": "round-robin de 1..257 vetores em 1..8 nucleos: diferenca de carga <= 1", "passed": True})

    # Exact canonical boundaries.
    s = 4.0
    canonical = [
        (200000.0, 1, 1, 0.8, 12.0),
        (200000.0, 2, 1, 0.4, 16.0 / 3.0),
        (200000.0, 1, 4, 0.2, 4.5),
        (200000.0, 2, 4, 0.1, 38.0 / 9.0),
    ]
    for lam, C, K, rho_exp, w_exp in canonical:
        rho = lam / C / K * s / 1e6
        w = espera(rho, s)
        if abs(rho - rho_exp) > 1e-12 or abs(w - w_exp) > 1e-9:
            raise mv.VerificationError(f"cenario canonico divergiu: {(lam, C, K)}")
        if w < s:
            raise mv.VerificationError("W < s")
    # Overload boundary exactly at rho=1.
    if espera(1.0, s) is not None or espera(1.000001, s) is not None:
        raise mv.VerificationError("rho>=1 deveria ser rejeitado")
    limite = s * (1 + 0.999999 / (2 * 0.000001))
    if abs(espera(0.999999, s) - limite) > 1e-9 * limite:
        raise mv.VerificationError("limite rho->1 divergente")
    log.add({"kind": "boundary_rho", "label": "fronteiras rho=0.8/0.4/0.2/0.1 exatas e rejeicao de rho>=1 (sobrecarga)", "passed": True})

    # Monotonicity in lambda and K for canonical parameters.
    prev = -1.0
    for k in range(1, 100):
        rho = k * 1000.0 * s / 1e6
        w = espera(rho, s)
        if w < prev:
            raise mv.VerificationError("W nao monotono em lambda")
        prev = w
    prev = 1e18
    for K in (1, 2, 3, 4, 5, 8, 16, 32):
        rho = 200000.0 / 2 / K * s / 1e6
        w = espera(rho, s)
        if w > prev + 1e-12:
            raise mv.VerificationError("W nao decresce com K")
        prev = w
    log.add({"kind": "monotone", "label": "W cresce com lambda (1000..99000/s) e decresce com K=1..32", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
