#!/usr/bin/env python3
"""B-0045 L4 — adversarial red-team for group quant metadata (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270445


def quantize_float(weights, g, dqt):
    n = len(weights)
    scales = []
    for gi in range(0, n, g):
        mx = max(abs(weights[i]) for i in range(gi, gi + g))
        scales.append(mx / 1.5)
    if dqt:
        ss = max(scales)
        reused = []
        for s in scales:
            code = int(s / ss * 255.0 + 0.5)
            if code < 1:
                code = 1
            if code > 255:
                code = 255
            shat = ss * float(code) / 255.0
            if not (0.0 < shat <= ss * (1.0 + 1e-12)):
                raise mv.VerificationError("escala dupla fora de (0,ss]")
            if abs(shat - s) > ss / 255.0 + 1e-12:
                raise mv.VerificationError("erro de quantizacao de escala > 1 LSB")
            reused.append(shat)
        scales = reused
    mse = 0.0
    for gi in range(0, n, g):
        s = scales[gi // g]
        for i in range(gi, gi + g):
            wi = weights[i]
            u = wi / s + 1.5
            if u < 0.0:
                u = 0.0
            if u > 3.0:
                u = 3.0
            k = int(u + 0.5)
            if k > 3:
                k = 3
            rec = (float(k) - 1.5) * s
            e = wi - rec
            mse += e * e
    return mse / n


def main():
    log = mv.EvidenceLog("B-0045:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1200
    for _ in range(cases):
        g = rng.choice([4, 8, 16, 32])
        repeats = rng.randint(1, 8)
        n = g * repeats
        w = [rng.uniform(-2.0, 2.0) for _ in range(n)]
        if max(abs(v) for v in w) == 0.0:
            w[0] = 1.0
        m_base = quantize_float(w, g, False)
        m_dqt = quantize_float(w, g, True)
        if not (math.isfinite(m_base) and math.isfinite(m_dqt)):
            raise mv.VerificationError("MSE nao finito")
        if m_base < 0.0 or m_dqt < 0.0:
            raise mv.VerificationError("MSE negativo")
        bpe_base = 2.0 + 64.0 / float(g)
        bpe_dqt = 2.0 + 64.0 / float(n) + 8.0 / float(g)
        if not (bpe_base > 2.0 and bpe_dqt > 2.0):
            raise mv.VerificationError("bpe invalido")
        if abs((2.0 + 64.0 / float(g)) - bpe_base) > 1e-12:
            raise mv.VerificationError("formula bpe baseline")
    log.add({
        "kind": "fuzz_group_quant",
        "label": f"{cases} casos aleatorios: MSE finito/nao-negativo, codigos de escala em [1,255], erro <= 1 LSB e formulas de bpe",
        "seed": SEED,
        "passed": True,
    })

    # Deterministic 512-weight vector and feasibility selection at B=3.125.
    n = 512
    w = [((i % 64) - 31.5) / 32.0 + 0.25 * float((i * 7) % 11 - 5) / 5.0 for i in range(n)]
    budget = 3.125
    gs = [4, 8, 16, 32, 64, 128]
    feasible_base = []
    feasible_dqt = []
    best_base = None
    best_dqt = None
    for g in gs:
        bpe_b = 2.0 + 64.0 / g
        bpe_d = 2.0 + 64.0 / n + 8.0 / g
        if bpe_b <= budget:
            feasible_base.append(g)
            m = quantize_float(w, g, False)
            if best_base is None or m < best_base[0]:
                best_base = (m, g, bpe_b)
        if bpe_d <= budget:
            feasible_dqt.append(g)
            m = quantize_float(w, g, True)
            if best_dqt is None or m < best_dqt[0]:
                best_dqt = (m, g, bpe_d)
    if feasible_base != [64, 128] or feasible_dqt != [8, 16, 32, 64, 128]:
        raise mv.VerificationError(f"conjuntos viaveis inesperados: {feasible_base} / {feasible_dqt}")
    if best_base is None or best_base[1] != 64 or abs(best_base[2] - 3.0) > 1e-12:
        raise mv.VerificationError("baseline deveria escolher g=64 com 3.0 bpe")
    if best_dqt is None or best_dqt[1] != 8 or abs(best_dqt[2] - 3.125) > 1e-12:
        raise mv.VerificationError("dqt deveria escolher g=8 com 3.125 bpe")
    if not (best_base[0] / best_dqt[0] > 2.0):
        raise mv.VerificationError("razao de MSE deveria exceder 2x")

    # Clamp boundaries: one group dominates, the other clips to code=1.
    w_b = [1.0] * 4 + [1e-6] * 4
    m_b = quantize_float(w_b, 4, True)
    if not (math.isfinite(m_b) and m_b >= 0.0):
        raise mv.VerificationError("clamp code=1 falhou")
    # Constant groups (raw scales equal -> all codes 255).
    w_eq = [0.75] * 32
    m_eq = quantize_float(w_eq, 8, True)
    if not (math.isfinite(m_eq) and m_eq >= 0.0):
        raise mv.VerificationError("grupos constantes falharam")
    log.add({
        "kind": "boundary_selection",
        "label": "512 pesos deterministicos: viaveis base={64,128}, dqt={8,16,32,64,128}; escolhas g=64/3.0 e g=8/3.125; razao MSE >2; clamps code=1/255",
        "passed": True,
    })
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
