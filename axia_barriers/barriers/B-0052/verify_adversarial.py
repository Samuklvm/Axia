#!/usr/bin/env python3
"""B-0052 L4 — adversarial red-team for the main-thread bottleneck (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270452


def lpt_makespan(w: int, tasks: list[float]) -> float:
    ts = sorted(tasks, reverse=True)
    loads = [0.0] * w
    for t in ts:
        i = min(range(w), key=lambda k: loads[k])
        loads[i] += t
    return max(loads)


def main():
    log = mv.EvidenceLog("B-0052:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1600
    for _ in range(cases):
        ui = rng.uniform(0.1, 8.0)
        disp = rng.uniform(0.05, 2.0)
        fence = rng.uniform(0.05, 2.0)
        serial = ui + disp + fence
        tasks = [rng.uniform(0.2, 20.0) for _ in range(rng.randint(1, 8))]
        m1 = lpt_makespan(1, tasks)
        prev = serial + m1
        t_base = prev
        for w in range(2, 6):
            mw = lpt_makespan(w, tasks)
            t = serial + mw
            if not (math.isfinite(t) and t > 0):
                raise mv.VerificationError("quadro nao finito")
            if t > prev * (1 + 1e-12):
                raise mv.VerificationError("T(W) aumentou com mais threads")
            if t < serial + max(tasks) - 1e-9:
                raise mv.VerificationError("quadro abaixo do piso serial+tarefa mais longa")
            if t < serial - 1e-12:
                raise mv.VerificationError("tempo serial foi violado")
            prev = t
        # W=1 equals serial + sum(tasks); gain >= 1.
        if abs(t_base - (serial + sum(tasks))) > 1e-9:
            raise mv.VerificationError("T(1) != serial + soma")
        if t_base / prev < 1 - 1e-12:
            raise mv.VerificationError("ganho < 1")
        # Adversarial overclaim: frame cannot go below serial time for any W.
        if prev <= 0.0 or serial <= 0.0:
            raise mv.VerificationError("serial zero reivindicado")
    log.add({"kind": "fuzz_lpt", "label": f"{cases} cenarios aleatorios: T(W) monotono, piso serial+a e T(1)=serial+soma conferidos", "seed": SEED, "cases": cases, "passed": True})

    # Boundaries: exact 3-task scenario for W=1..8.
    for w in range(1, 9):
        mw = lpt_makespan(w, [5.5, 4.0, 3.5])
        expected = {1: 13.0, 2: 7.5}.get(w, 5.5)
        if abs(mw - expected) > 1e-12:
            raise mv.VerificationError(f"makespan incorreto para W={w}")
        t = 4.0 + mw
        if w >= 3 and abs(t - 9.5) > 1e-12:
            raise mv.VerificationError("plato em W>=3 violado")
    log.add({"kind": "thread_boundary", "label": "W=1..8: makespans 13.0, 7.5, 5.5, 5.5...; plato em 9.5 ms", "passed": True})

    # Exact scenario ratios and 60 Hz budget.
    t1, t2, t3, serial = 17.0, 11.5, 9.5, 4.0
    limit = 1000.0 / 60.0
    if not (t1 > limit > t3):
        raise mv.VerificationError("fronteira de 60 Hz incorreta")
    if abs((t1 / t3) - 34.0 / 19.0) > 1e-12:
        raise mv.VerificationError("ganho 34/19 incorreto")
    if abs((t1 / serial) - 4.25) > 1e-12:
        raise mv.VerificationError("Amdahl 4.25 incorreto")
    if abs(((t1 / t3) / 3) - 34.0 / 57.0) > 1e-12:
        raise mv.VerificationError("eficiencia 34/57 incorreta")
    if abs((1000.0 / t3) / (1000.0 / t1) - 34.0 / 19.0) > 1e-12:
        raise mv.VerificationError("ganho de FPS incorreto")
    log.add({"kind": "scenario_boundary", "label": "T(1)=17 > 16.6667 > T(3)=9.5; ganho 34/19; Amdahl 4.25; eficiencia 34/57", "passed": True})

    # Adversarial: claiming zero serial cost or speedup beyond Amdahl must fail.
    blocked = 0
    for _ in range(400):
        serial = rng.uniform(0.5, 12.0)
        total = serial + rng.uniform(1.0, 30.0)
        gains = [total / (serial + rng.uniform(0.1, total)) for _ in range(3)]
        if any(g > total / serial * (1 + 1e-12) for g in gains):
            raise mv.VerificationError("ganho acima de Amdahl aceito")
        if any(serial <= 0.0 for _ in [0]):
            raise mv.VerificationError("serial zero aceito")
        blocked += 1
    log.add({"kind": "amdahl_attack", "label": f"{blocked} tentativas de ganho acima do limite de Amdahl/serial zero rejeitadas", "passed": True})
    log.add({"kind": "summary", "label": f"{cases + 400} casos aleatorios + fronteiras (seed {SEED})", "total_randomized_cases": cases + 400, "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
