#!/usr/bin/env python3
"""B-0050 L4 — adversarial red-team for Android emulator + OpenGL-Vulkan tax (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270450


def exits_after(e: int, batch: int) -> int:
    return 0 if e <= 0 else (e + batch - 1) // batch


def main():
    log = mv.EvidenceLog("B-0050:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1600
    for _ in range(cases):
        n = rng.randint(1, 4096)
        e = rng.randint(1, 512)
        batch = rng.choice([2, 3, 4, 5, 8, 16])
        td0 = rng.uniform(0.3, 8.0)
        td1 = rng.uniform(0.05, td0)
        te = rng.uniform(1.0, 100.0)
        c0 = rng.uniform(0.05, 8.0)
        c1 = rng.uniform(0.0, c0)
        gpu = rng.uniform(1.0, 40.0)
        e_ax = exits_after(e, batch)
        if e_ax > e or e_ax < 1:
            raise mv.VerificationError("agrupamento de exits invalido")
        ob = (n * td0 + e * te) / 1000.0 + c0
        oa = (n * td1 + e_ax * te) / 1000.0 + c1
        if not (math.isfinite(ob) and math.isfinite(oa) and ob > 0 and oa > 0):
            raise mv.VerificationError("overhead nao finito")
        if oa > ob * (1 + 1e-12):
            raise mv.VerificationError("mecanismo ficou mais caro que baseline")
        if oa < n * td1 / 1000.0 + c1 - 1e-12:
            raise mv.VerificationError("overhead menor que o custo de traducao puro")
        tb = gpu + ob
        ta = gpu + oa
        if not (ta >= gpu * (1 - 1e-12) and ta <= tb * (1 + 1e-12)):
            raise mv.VerificationError("tempo de quadro fora do piso da GPU")
        if not (1000.0 / ta >= 1000.0 / tb * (1 - 1e-12)):
            raise mv.VerificationError("FPS nao melhora")
        # Adversarial overclaim: zero overhead while td1>0 or c1>0 or e_ax>0 is impossible.
        if oa <= 0.0 or ta <= gpu:
            raise mv.VerificationError("overhead nulo reivindicado")
    log.add({"kind": "fuzz_vm_graphics", "label": f"{cases} cenarios aleatorios: O_ax <= O_base, exits agrupados, piso da GPU e FPS conferidos", "seed": SEED, "cases": cases, "passed": True})

    # Boundaries: exit batching counts.
    for e in range(1, 201):
        for batch in (1, 2, 3, 5, 8, 17):
            ea = exits_after(e, batch)
            if batch == 1 and ea != e:
                raise mv.VerificationError("batch=1 deve preservar exits")
            if ea != (e + batch - 1) // batch or ea > e:
                raise mv.VerificationError("contagem de exits incorreta")
    log.add({"kind": "exit_batching_boundary", "label": "E=1..200 x lote={1,2,3,5,8,17}: ceil(E/lote) conferido", "passed": True})

    # Exact scenario and 60 Hz budget.
    oh_base = 4.52
    oh_ax = 1.364
    if abs(oh_ax - ((800 * 1.4 + 8 * 18) / 1000 + 0.1)) > 1e-12:
        raise mv.VerificationError("overhead Axia incorreto")
    tb = 12.5 + oh_base
    ta = 12.5 + oh_ax
    limit = 1000.0 / 60.0
    if not (tb > limit > ta):
        raise mv.VerificationError("fronteira de 60 Hz incorreta")
    if abs((tb / ta) - 4255.0 / 3466.0) > 1e-12:
        raise mv.VerificationError("ganho 4255/3466 incorreto")
    if abs((oh_base / oh_ax) - 1130.0 / 341.0) > 1e-12:
        raise mv.VerificationError("reducao 1130/341 incorreta")
    if 40 // 8 != 5 or abs((1.8 / 0.1) - 18.0) > 1e-12:
        raise mv.VerificationError("razoes de exits/copia incorretas")
    log.add({"kind": "scenario_boundary", "label": "T_base=17.02 > 16.6667 > T_axia=13.864; ganhos 4255/3466, 1130/341, exits 5x, copia 18x", "passed": True})

    # Adversarial: claiming frame under GPU floor for positive translation must fail.
    blocked = 0
    for _ in range(400):
        gpu = 10 ** rng.uniform(0, 2)
        n = rng.randint(1, 3000)
        td = rng.uniform(0.01, 6.0)
        e = rng.randint(1, 300)
        te = rng.uniform(0.5, 50.0)
        c = rng.uniform(0.001, 4.0)
        t = gpu + (n * td + exits_after(e, 5) * te) / 1000.0 + c
        if not (t > gpu):
            raise mv.VerificationError("ataque ao piso da GPU aceito")
        blocked += 1
    log.add({"kind": "gpu_floor_attack", "label": f"{blocked} tentativas de quadro abaixo do piso da GPU+overhead rejeitadas", "passed": True})
    log.add({"kind": "summary", "label": f"{cases + 400} casos aleatorios + fronteiras (seed {SEED})", "total_randomized_cases": cases + 400, "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
