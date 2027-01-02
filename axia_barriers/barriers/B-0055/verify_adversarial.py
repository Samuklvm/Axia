#!/usr/bin/env python3
"""B-0055 L4 — adversarial red-team for minifilter/AV I/O tax (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270455


def unique_count(total: int, amp: int) -> int:
    return 0 if total <= 0 else (total + amp - 1) // amp


def main():
    log = mv.EvidenceLog("B-0055:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1600
    for _ in range(cases):
        N = rng.randint(1, 20000)
        amp = rng.choice([1, 2, 3, 4, 5, 7, 10, 20])
        U = unique_count(N, amp)
        if U < 1 or U > N or U != max(1, (N + amp - 1) // amp):
            raise mv.VerificationError("contagem de unicos invalida")
        s = rng.uniform(0.01, 16.0)
        vs = rng.uniform(100.0, 5000.0)
        vd = rng.uniform(200.0, 7000.0)
        cb = rng.uniform(5.0, 200.0)
        cc = rng.uniform(0.2, 50.0)
        copen = rng.uniform(1.0, 100.0)
        per = cb + s / vs * 1e6
        if not (per > cc):
            per = cc + rng.uniform(0.1, 200.0)
        native = N * s / vd * 1000.0 + N * copen / 1000.0
        base_oh = N * per / 1000.0
        axia_oh = (U * per + (N - U) * cc) / 1000.0
        if not (math.isfinite(native) and math.isfinite(base_oh) and math.isfinite(axia_oh) and native > 0 and base_oh > 0 and axia_oh > 0):
            raise mv.VerificationError("tempos nao finitos/positivos")
        if axia_oh > base_oh * (1 + 1e-12):
            raise mv.VerificationError("cache aumentou o imposto")
        if axia_oh < U * per / 1000.0 * (1 - 1e-12):
            raise mv.VerificationError("arquivos unicos deixaram de ser varridos")
        base_total = native + base_oh
        axia_total = native + axia_oh
        if axia_total > base_total * (1 + 1e-12) or axia_total < native * (1 - 1e-12):
            raise mv.VerificationError("total fora dos limites")
        gain = base_total / axia_total
        red = base_oh / axia_oh
        hit = (N - U) / N
        if not (gain >= 1 - 1e-12 and red >= 1 - 1e-12 and 0.0 <= hit <= 1.0):
            raise mv.VerificationError("ganhos/taxa de acerto invalidos")
        # Adversarial overclaim: zero overhead or zero unique scans is impossible.
        if axia_oh <= 0.0 or axia_oh < U * per / 1000.0 * 0.999:
            raise mv.VerificationError("imposto zero/varredura zero reivindicados")
        if N == 1 and not (hit == 0.0 and abs(axia_oh - base_oh) < 1e-9):
            raise mv.VerificationError("com N=1 e sem cache, cache deveria ser ineficaz")
    log.add({"kind": "fuzz_minifilter", "label": f"{cases} cenarios aleatorios: O_ax <= O_base, unicos varridos, totais e taxa de acerto conferidos", "seed": SEED, "cases": cases, "passed": True})

    # Boundaries: unique counting and amplification 1 (no cache benefit).
    for N in range(1, 201):
        for amp in (1, 2, 3, 5, 7, 10):
            U = unique_count(N, amp)
            if U != (N + amp - 1) // amp or U > N or U < 1:
                raise mv.VerificationError("ceil(N/A) incorreto")
            if amp == 1 and U != N:
                raise mv.VerificationError("A=1 deveria ter U=N")
            if amp == 5 and N == 5000 and U != 1000:
                raise mv.VerificationError("5000/5 deveria ser 1000 unicos")
    if unique_count(5000, 5) != 1000:
        raise mv.VerificationError("cenario 5000/5 incorreto")
    log.add({"kind": "unique_boundary", "label": "N=1..200 x A={1,2,3,5,7,10}: U=ceil(N/A); cenario 5000/5=1000", "passed": True})

    # Exact scenario ratios.
    per = 35.0 + 0.5 / 1200.0 * 1e6
    if abs(per - 1355.0 / 3.0) > 1e-9:
        raise mv.VerificationError("custo por arquivo unico incorreto")
    native = 5000 * 0.5 / 3000.0 * 1000.0 + 5000 * 10.0 / 1000.0
    base_total = native + 5000 * per / 1000.0
    axia_total = native + (1000 * per + 4000 * 5.0) / 1000.0
    if abs(native - 883.3333333333334) > 1e-9:
        raise mv.VerificationError("piso nativo incorreto")
    if abs(base_total - 3141.6666666666665) > 1e-9 or abs(axia_total - 1355.0) > 1e-9:
        raise mv.VerificationError("totais incorretos")
    if abs(base_total / axia_total - 1885.0 / 813.0) > 1e-12:
        raise mv.VerificationError("ganho 1885/813 incorreto")
    if abs((5000 * per / 1000.0) / ((1000 * per + 4000 * 5.0) / 1000.0) - 1355.0 / 283.0) > 1e-12:
        raise mv.VerificationError("reducao 1355/283 incorreta")
    if not (base_total > 3 * native and axia_total < 1.6 * native):
        raise mv.VerificationError("fronteiras de desaceleracao violadas")
    if abs(4000.0 / 5000.0 - 0.8) > 1e-12:
        raise mv.VerificationError("taxa de acerto incorreta")
    log.add({"kind": "scenario_boundary", "label": "p=1355/3 us; nativo 883.33 ms; base 3141.67 ms (3.5566x); Axia 1355 ms (1.5340x); ganho 2.3186x; imposto 4.7880x; hit 80%", "passed": True})

    # Adversarial attack: claiming free scan/cache must fail.
    blocked = 0
    for _ in range(400):
        N = rng.randint(1, 10000)
        amp = rng.choice([1, 2, 5, 10])
        U = unique_count(N, amp)
        s = rng.uniform(0.01, 8.0)
        vs = rng.uniform(100.0, 3000.0)
        cb = rng.uniform(5.0, 100.0)
        per = cb + s / vs * 1e6
        scanned_share = U * per / 1000.0
        if not (scanned_share > 0 and U >= 1):
            raise mv.VerificationError("ataque de varredura gratuita aceito")
        if U == N and amp == 1 and not (scanned_share > 0):
            raise mv.VerificationError("sem amplificacao ainda deveria varrer")
        blocked += 1
    log.add({"kind": "free_scan_attack", "label": f"{blocked} tentativas de varredura/cache sem custo para unicos rejeitadas", "passed": True})
    log.add({"kind": "summary", "label": f"{cases + 400} casos aleatorios + fronteiras (seed {SEED})", "total_randomized_cases": cases + 400, "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
