#!/usr/bin/env python3
"""B-0049 L4 — adversarial red-team for binary ISA translation overhead (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270449


def superblocks(k: int, g: int) -> int:
    return 0 if k <= 0 else (k + g - 1) // g


def main():
    log = mv.EvidenceLog("B-0049:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1600
    for _ in range(cases):
        k = rng.randint(1, 512)
        b = rng.choice([4, 8, 16, 32, 64])
        e0 = rng.uniform(1.05, 1.8)
        e1 = rng.uniform(1.01, e0 * 0.99)
        d0 = rng.uniform(1.0, 16.0)
        d1 = rng.uniform(0.5, d0)
        g = rng.choice([1, 2, 4, 8, 16])
        c_tr = rng.uniform(100.0, 2000.0)
        n = int(10 ** rng.uniform(0, 8))
        c0 = k * b * e0 + k * d0
        nb = superblocks(k, g)
        c1 = k * b * e1 + nb * d1
        if not (math.isfinite(c0) and math.isfinite(c1) and c0 > 0 and c1 > 0):
            raise mv.VerificationError("ciclos nao finitos")
        if c1 > c0 * (1 + 1e-12):
            raise mv.VerificationError("superbloco ficou mais caro que baseline")
        if c1 < k * b * e1 * (1 - 1e-12):
            raise mv.VerificationError("expansao minima violada")
        if nb > k:
            raise mv.VerificationError("mais superblocos que blocos")
        compile_cycles = k * c_tr
        save = c0 - c1
        total_base = n * c0
        total_ax = n * c1 + compile_cycles
        if save > 1e-12:
            be = compile_cycles / save
            if n > be * (1 + 1e-9) and not (total_ax < total_base):
                raise mv.VerificationError("N acima do break-even deveria ganhar")
            if n < be * (1 - 1e-9) and not (total_ax > total_base):
                raise mv.VerificationError("N abaixo do break-even deveria perder")
        if total_ax <= 0 or total_base <= 0:
            raise mv.VerificationError("totais invalidos")
        # Adversarial: translation cannot vanish while e1>0 or c_tr>0.
        if c1 <= k * b or compile_cycles <= 0:
            raise mv.VerificationError("imposto nulo reivindicado")
    log.add({"kind": "fuzz_superblock", "label": f"{cases} cenarios aleatorios: C1<=C0, contagem de superblocos e break-even conferidos", "seed": SEED, "cases": cases, "passed": True})

    # Boundaries: superblock counting for non-multiples of g.
    for k in range(1, 201):
        for g in (1, 2, 3, 8, 17, 64):
            nb = superblocks(k, g)
            if nb != (k + g - 1) // g or nb > k or nb < 1:
                raise mv.VerificationError("contagem de superblocos incorreta")
    log.add({"kind": "superblock_boundary", "label": "K=1..200 x g={1,2,3,8,17,64}: ceil(K/g) conferido", "passed": True})

    # Exact scenario: cold start 173 vs 174, and 100/1e6 iterations.
    c0 = 1433.6
    c1 = 1137.92
    compile_cycles = 51200.0
    save = c0 - c1
    if not (173 * save < compile_cycles < 174 * save):
        raise mv.VerificationError("fronteira 173/174 violada")
    if not (100 * c1 + compile_cycles > 100 * c0):
        raise mv.VerificationError("100 iteracoes deveria perder")
    if not (1000000 * c1 + compile_cycles < 1000000 * c0):
        raise mv.VerificationError("1e6 iteracoes deveria ganhar")
    if abs((100 * c1 + compile_cycles) / (100 * c0) - 164992.0 / 143360.0) > 1e-12:
        raise mv.VerificationError("razao a frio incorreta")
    if abs((c0 / 1024) - 1.4) > 1e-12 or abs((c1 / 1024) - 1.11125) > 1e-12:
        raise mv.VerificationError("taxa sobre nativo incorreta")
    log.add({"kind": "scenario_boundary", "label": "break-even 173.16: 173 perde, 174 ganha; 100 perde 1.1509x; 1e6 ganha 1.2598x", "passed": True})

    # Adversarial attack: claiming a hot loop beats native (tau < 1) must be rejected.
    blocked = 0
    for _ in range(400):
        k = rng.randint(1, 256)
        b = rng.choice([4, 8, 16, 32])
        e1 = rng.uniform(1.01, 1.7)
        d1 = rng.uniform(0.5, 12)
        g = rng.choice([1, 2, 4, 8, 16])
        nb = superblocks(k, g)
        tax1 = (k * b * e1 + nb * d1) / (k * b)
        if not (tax1 > 1.0):
            raise mv.VerificationError("ataque tau<1 aceito")
        if abs(tax1 - (e1 + nb * d1 / (k * b))) > 1e-9:
            raise mv.VerificationError("formula da taxa divergiu")
        blocked += 1
    log.add({"kind": "native_tax_attack", "label": f"{blocked} tentativas de imposto abaixo de 1x o nativo rejeitadas", "passed": True})
    log.add({"kind": "summary", "label": f"{cases + 400} casos aleatorios + fronteiras (seed {SEED})", "total_randomized_cases": cases + 400, "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
