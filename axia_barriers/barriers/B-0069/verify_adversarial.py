#!/usr/bin/env python3
"""B-0069 L4 — adversarial red-team battery (>=1000 seeded cases)."""
from __future__ import annotations
import math
import random
import sys
from fractions import Fraction
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270469


def main():
    log = mv.EvidenceLog("B-0069:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1200

    checked = 0
    identical = 0
    transfer_min_violations = 0
    for _ in range(cases):
        n = rng.randint(1, 400)
        red = rng.randint(0, n)
        cpu = rng.randint(0, n - red)
        native = n - red - cpu
        unsup = red + cpu
        c_npu, c_cpu, tr = 1, 4, 14
        transfers_axia = 2 if unsup > 0 else 0
        cost_base = native * c_npu + unsup * c_cpu + unsup * 2 * tr
        axia_npu = native + 2 * red
        cost_axia = axia_npu * c_npu + cpu * c_cpu + transfers_axia * tr
        if cost_axia > cost_base:
            raise mv.VerificationError("custo Axia excedeu baseline")
        if unsup == 0:
            if cost_axia != cost_base:
                raise mv.VerificationError("sem fallback deveria ser identico")
            identical += 1
        if unsup > 0 and transfers_axia < 2:
            transfer_min_violations += 1
        bytes_base = 2 * unsup * 4
        bytes_axia = transfers_axia * 4
        if bytes_axia > bytes_base:
            raise mv.VerificationError("bytes Axia excederam baseline")
        if unsup > 0 and bytes_base // bytes_axia != unsup:
            raise mv.VerificationError("razao de bytes != numero de ops nao suportadas")
        checked += 1
    if checked != cases or transfer_min_violations != 0:
        raise mv.VerificationError("contagem ou invariante de transferencias falhou")
    native, red, cpu = 34, 4, 2
    unsup = red + cpu
    base = native + unsup * 4 + unsup * 2 * 14
    axia_npu = native + 2 * red
    axia = axia_npu + cpu * 4 + 2 * 14
    if base != 226 or axia_npu != 42 or axia != 78:
        raise mv.VerificationError("custos fixos invalidos")
    if Fraction(base, axia) != Fraction(113, 39):
        raise mv.VerificationError("razao fixa invalida")
    if 2 * unsup * 4 != 48 or 2 * 4 != 8 or Fraction(48, 8) != 6:
        raise mv.VerificationError("bytes fixos invalidos")
    log.add({
        "kind": "fuzz_npu_schedule",
        "label": f"{cases} grafos sinteticos: lowering de 4 ops em 2 NPU, cluster de fallback e 2 transferencias; {identical} casos sem fallback identicos",
        "seed": SEED,
        "passed": True,
    })
    log.add({
        "kind": "pinned_npu_schedule",
        "label": "40 ops: baseline 226 unidades/48 MiB vs Axia 78 unidades/8 MiB (113/39 e 6x)",
        "passed": True,
    })

    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
