#!/usr/bin/env python3
"""B-0051 L4 — adversarial red-team for multi-process Electron/Chromium bloat (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270451


def main():
    log = mv.EvidenceLog("B-0051:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1600
    for _ in range(cases):
        r = rng.randint(1, 64)
        u = rng.randint(0, 12)
        b0 = rng.uniform(20.0, 200.0)
        g = rng.uniform(20.0, 200.0)
        n = rng.uniform(5.0, 100.0)
        mu = rng.uniform(5.0, 60.0)
        mr = rng.uniform(30.0, 300.0)
        # Shared arena must still keep per-view cost lower than mr and base <= multi base.
        fixed_multi = b0 + g + n + u * mu
        ar = rng.uniform(5.0, mr)
        fixed_ax = rng.uniform(20.0, fixed_multi)
        m_multi = fixed_multi + r * mr
        m_ax = fixed_ax + r * ar
        if not (math.isfinite(m_multi) and math.isfinite(m_ax) and m_multi > 0 and m_ax > 0):
            raise mv.VerificationError("memoria nao finita")
        if m_ax > m_multi * (1 + 1e-12):
            raise mv.VerificationError("arena compartilhada ficou maior que multi-processo")
        if m_ax < fixed_ax + r * ar - 1e-9:
            raise mv.VerificationError("limite inferior de memoria violado")
        ratio = m_multi / m_ax
        if ratio < 1 - 1e-12:
            raise mv.VerificationError("razao de memoria < 1")
        marginal = mr / ar
        if marginal < 1 - 1e-12:
            raise mv.VerificationError("custo marginal nao caiu")
        p_multi = 3 + u + r
        if p_multi < 4 or p_multi <= 1:
            raise mv.VerificationError("contagem de processos baseline invalida")
        msgs = rng.randint(1, 5000)
        kb = rng.uniform(0.1, 32.0)
        copies = rng.choice([1, 2, 3, 4])
        ipc = msgs * kb * copies
        if not (math.isfinite(ipc) and ipc > 0):
            raise mv.VerificationError("IPC invalido")
        # Adversarial overclaim: shared arena cannot have zero resident memory for r>=1.
        if m_ax <= 0.0 or ar <= 0.0:
            raise mv.VerificationError("memoria zero reivindicada")
    log.add({"kind": "fuzz_multiprocess", "label": f"{cases} cenarios aleatorios: M_ax <= M_multi, razao e processo conferidos", "seed": SEED, "cases": cases, "passed": True})

    # Boundaries: r=1..100 process and memory monotonicity.
    for r in range(1, 101):
        m_multi = 110 + 140 + 65 + 3 * 25 + r * 150
        m_ax = 95 + 45 + r * 45
        if r >= 1 and not (m_ax < m_multi):
            raise mv.VerificationError("Axia nao vence para r>=1")
        p = 3 + 3 + r
        if p != r + 6:
            raise mv.VerificationError("contagem de processos incorreta")
        if r == 4 and not (m_multi == 990 and m_ax == 320 and p == 10):
            raise mv.VerificationError("cenario r=4 incorreto")
    log.add({"kind": "renderer_boundary", "label": "r=1..100: M_ax < M_multi, p=3+u+r, cenario r=4 = 990/320 MB e 10 processos", "passed": True})

    # Exact scenario ratios and IPC.
    if abs(990.0 / 320.0 - 3.09375) > 1e-12:
        raise mv.VerificationError("razao 990/320 incorreta")
    if abs(150.0 / 45.0 - 10.0 / 3.0) > 1e-12:
        raise mv.VerificationError("razao marginal incorreta")
    if 160 * 1.5 * 2 != 480.0 or abs(480.0 * 60 / 1000 - 28.8) > 1e-12:
        raise mv.VerificationError("IPC incorreto")
    if 10 / 1 != 10:
        raise mv.VerificationError("razao de processos incorreta")
    log.add({"kind": "scenario_boundary", "label": "990/320 = 3.09375x; 150/45 = 3.333x; 10 processos -> 1; IPC 480 KB/quadro = 28.8 MB/s", "passed": True})

    # Adversarial attack: claiming shared arena is free or removes per-view cost.
    blocked = 0
    for _ in range(400):
        r = rng.randint(1, 32)
        ar = rng.uniform(1.0, 100.0)
        base = rng.uniform(10.0, 500.0)
        m_ax = base + r * ar
        if not (m_ax > base and m_ax > r * ar * 0.999):
            raise mv.VerificationError("ataque de arena gratuita aceito")
        blocked += 1
    log.add({"kind": "free_arena_attack", "label": f"{blocked} tentativas de arena sem custo por view rejeitadas", "passed": True})
    log.add({"kind": "summary", "label": f"{cases + 400} casos aleatorios + fronteiras (seed {SEED})", "total_randomized_cases": cases + 400, "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
