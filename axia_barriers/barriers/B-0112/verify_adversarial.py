#!/usr/bin/env python3
"""B-0112 L4 — adversarial red-team for island sleep hysteresis (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270412


def simula_direto(I, b, A, Ts, K):
    """Simulacao tick a tick real de todas as ilhas (retorna body-ticks)."""
    total_base = 0
    total_mec = 0
    dormindo = 0
    for ilha in range(I):
        timer = 0
        dorme = False
        for _ in range(K):
            if ilha < A:
                timer = 0
                dorme = False
                # ativa: baseline e mecanismo acordam
                total_base += b
                total_mec += b
            else:
                # baseline: halo global reseta sempre
                total_base += b
                if not dorme:
                    total_mec += b
                    timer += 1
                    if timer >= Ts:
                        dorme = True
        if dorme:
            dormindo += 1
    return total_base, total_mec, dormindo


def main():
    log = mv.EvidenceLog("B-0112:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1300
    for i in range(cases):
        I = rng.randint(2, 256)
        b = rng.randint(1, 64)
        A = rng.randint(1, I - 1)
        Ts = rng.randint(1, 200)
        K = rng.randint(1, 2500)
        W_base = I * b * K
        W_mec = A * b * K + (I - A) * b * min(K, Ts)
        gain_regime = I / A
        if W_base != I * b * K or W_mec < A * b * K:
            raise mv.VerificationError("formula invalida")
        if W_mec > W_base:
            raise mv.VerificationError("mecanismo pior que baseline")
        if W_mec <= 0 or not math.isfinite(float(W_mec)):
            raise mv.VerificationError("W_mec nao positivo")
        if gain_regime <= 1.0:
            raise mv.VerificationError("ganho de regime <= 1")
        if K >= Ts:
            if W_base - W_mec != (I - A) * b * (K - Ts):
                raise mv.VerificationError("diferenca analitica divergente")
            if W_base <= W_mec:
                raise mv.VerificationError("ganho deveria ser > 1")
        else:
            if W_mec != W_base:
                raise mv.VerificationError("sem tempo de dormir, W_mec deve igualar baseline")
        # Sano overclaim: awake mechanism >= active bodies * K.
        if W_mec < A * b * K:
            raise mv.VerificationError("piso ativo violado")
    log.add({"kind": "fuzz_islands", "label": f"{cases} cenarios aleatorios (I 2..256, b 1..64, A<I, Ts, K): formulas, piso ativo e ganho", "seed": SEED, "passed": True})

    # Direct tick simulation cross-check against analytic formula (220 cases).
    checked = 0
    for _ in range(220):
        I = rng.randint(2, 10)
        b = rng.randint(1, 4)
        A = rng.randint(1, I - 1)
        Ts = rng.randint(1, 8)
        K = rng.randint(1, 24)
        sb, sm, sd = simula_direto(I, b, A, Ts, K)
        wb = I * b * K
        wm = A * b * K + (I - A) * b * min(K, Ts)
        sleep_expect = (I - A) if K >= Ts else 0
        if (sb, sm, sd) != (wb, wm, sleep_expect):
            raise mv.VerificationError(f"simulacao direta diverge: {(sb, sm, sd)} vs {(wb, wm, sleep_expect)}")
        checked += 1
    log.add({"kind": "direct_sim", "label": f"{checked} configs: simulacao direta tick a tick coincide com a formula", "passed": True})

    # Exact boundary cases: K<Ts, K==Ts, Ts=1, A=1, A=I-1.
    boundaries = [
        (64, 16, 4, 30, 600, 614400, 67200, 60),
        (64, 16, 4, 30, 29, 1024 * 29, 1024 * 29, 0),
        (64, 16, 4, 30, 30, 1024 * 30, 1024 * 30, 60),
        (8, 4, 1, 5, 60, 1920, 380, 7),
        (4, 1, 1, 1, 1, 4, 4, 3),
        (5, 3, 4, 2, 10, 150, 4 * 3 * 10 + 1 * 3 * 2, 1),
    ]
    for I, b, A, Ts, K, wb, wm, sd in boundaries:
        sb, sm, sdo = simula_direto(I, b, A, Ts, K)
        if (sb, sm, sdo) != (wb, wm, sd):
            raise mv.VerificationError(f"fronteira falhou para {(I, b, A, Ts, K)}: {(sb, sm, sdo)}")
        if sm > sb:
            raise mv.VerificationError("fronteira com ganho < 1")
    log.add({"kind": "boundary", "label": "fronteiras K<Ts, K=Ts, Ts=1, A=1, A=I-1 conferidas por simulacao direta", "passed": True})

    # Monotonicity in K and in Ts for scenario parameters.
    prev = -1
    for K in range(1, 400):
        wm = 4 * 16 * K + 60 * 16 * min(K, 30)
        if wm < prev:
            raise mv.VerificationError("W_mec nao monotono em K")
        prev = wm
    prev = 0
    for Ts in range(1, 80):
        wm = 4 * 16 * 600 + 60 * 16 * min(600, Ts)
        if wm < prev:
            raise mv.VerificationError("W_mec nao monotono em Ts")
        prev = wm
    log.add({"kind": "monotone", "label": "W_mec nao decresce em K nem em Ts (K=1..399, Ts=1..79)", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
