#!/usr/bin/env python3
"""B-0048 L4 — adversarial red-team for the graphics API translation tax (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270448


def batches(n: int, b: int) -> int:
    return 0 if n <= 0 else (n + b - 1) // b


def main():
    log = mv.EvidenceLog("B-0048:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1600
    for _ in range(cases):
        n = rng.randint(1, 8192)
        b = rng.choice([2, 3, 4, 8, 16, 32, 64])
        cc = rng.uniform(0.05, 3.0)
        cs = rng.uniform(0.1, 5.0)
        cb = rng.uniform(0.05, 2.0)
        gpu = rng.uniform(1.0, 33.0)
        nb = batches(n, b)
        if nb != (n + b - 1) // b or nb < 1:
            raise mv.VerificationError("lote inteiro incorreto")
        o_base = n * (cc + cs + cb)
        o_ax = n * cc + nb * (cs + cb)
        if not (math.isfinite(o_base) and math.isfinite(o_ax) and o_base > 0 and o_ax > 0):
            raise mv.VerificationError("imposto nao finito/positivo")
        if o_ax > o_base * (1 + 1e-12):
            raise mv.VerificationError("mecanismo ficou mais caro que baseline")
        if o_ax < n * cc * (1 - 1e-12):
            raise mv.VerificationError("custo por chamada sumiu")
        # Bounds replacing N/b by integer ceil(N/b): (N/b)*(cs+cb) <= nb*(cs+cb) < (N/b+1)*(cs+cb)
        lower = n * cc + (n / b) * (cs + cb)
        upper = n * cc + (n / b + 1) * (cs + cb)
        if not (lower - 1e-9 <= o_ax <= upper + 1e-9):
            raise mv.VerificationError("limites de lotes violados")
        t_base = gpu + o_base / 1000.0
        t_ax = gpu + o_ax / 1000.0
        if not (t_ax >= gpu * (1 - 1e-12) and t_ax <= t_base * (1 + 1e-12)):
            raise mv.VerificationError("tempo de quadro fora do piso da GPU")
        if not (math.isfinite(1000.0 / t_ax) and 1000.0 / t_ax > 0):
            raise mv.VerificationError("FPS invalido")
        # Adversarial overclaim: tax-free frame is impossible for positive costs.
        if o_ax <= 0.0 or t_ax <= gpu:
            raise mv.VerificationError("imposto zero reivindicado")
    log.add({"kind": "fuzz_cache_batch", "label": f"{cases} cenarios aleatorios: O_ax com ceil(N/b) <= O_base, piso da GPU respeitado", "seed": SEED, "cases": cases, "passed": True})

    # Boundaries: b=1 means no batching -> exact equality; b>1 lowers overhead.
    for n in range(1, 201):
        for b in (1, 2, 3, 8, 17, 64):
            nb = batches(n, b)
            if b == 1 and nb != n:
                raise mv.VerificationError("b=1 deve ter N lotes")
            if b > 1 and nb > n:
                raise mv.VerificationError("lotes excedem chamadas")
    log.add({"kind": "batch_boundary", "label": "N=1..200 x b={1,2,3,8,17,64}: contagem de lotes conferida", "passed": True})

    # Exact scenario budget boundaries and pipeline cache.
    o_base = 5000.0
    o_ax = 2025.0
    if abs(o_ax - (2000 * 0.8 + 250 * (1.2 + 0.5))) > 1e-9:
        raise mv.VerificationError("cenario O_ax incorreto")
    t_base = 12.0 + o_base / 1000.0
    t_ax = 12.0 + o_ax / 1000.0
    limit = 1000.0 / 60.0
    if not (t_base > limit > t_ax):
        raise mv.VerificationError("fronteira de 60 Hz incorreta")
    if abs((t_base / t_ax) - 40.0 / 33.0) > 1e-12:
        raise mv.VerificationError("ganho 40/33 incorreto")
    if abs((o_base / o_ax) - 200.0 / 81.0) > 1e-12:
        raise mv.VerificationError("reducao 200/81 incorreta")
    if (64 * 9.5) / (8 * 9.5) != 8.0:
        raise mv.VerificationError("cache de pipelines nao da 8x")
    log.add({"kind": "scenario_boundary", "label": "T_base=17 > 16.6667 > T_ax=14.025; ganhos 40/33 e 200/81; pipeline 8x", "passed": True})

    # Adversarial attack: batching claim cannot beat GPU floor for any sampled cost.
    blocked = 0
    for _ in range(400):
        gpu = 10 ** rng.uniform(0, 2)
        n = rng.randint(1, 5000)
        b = rng.choice([2, 4, 8, 16, 64])
        cc = rng.uniform(0.01, 5)
        cs = rng.uniform(0.01, 5)
        cb = rng.uniform(0.01, 5)
        t_ax = gpu + (n * cc + batches(n, b) * (cs + cb)) / 1000.0
        if not (t_ax > gpu):
            raise mv.VerificationError("ataque ao piso da GPU aceito")
        blocked += 1
    log.add({"kind": "gpu_floor_attack", "label": f"{blocked} tentativas de quadro abaixo do piso da GPU rejeitadas", "passed": True})
    log.add({"kind": "summary", "label": f"{cases + 400} casos aleatorios + fronteiras (seed {SEED})", "total_randomized_cases": cases + 400, "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
