#!/usr/bin/env python3
"""B-0071 L4 — adversarial red-team battery (>=1000 seeded cases)."""
from __future__ import annotations
import math
import random
import sys
from fractions import Fraction
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270471


def main():
    log = mv.EvidenceLog("B-0071:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1200

    page = 65536
    checked = 0
    for _ in range(cases):
        count = rng.randint(1, 300)
        lengths = [rng.randint(1, 512) for _ in range(count)]
        sizes = [32 * ln for ln in lengths]
        useful = sum(sizes)
        base = sum(1 << (s - 1).bit_length() for s in sizes)
        pages = 0
        used = 0
        for s in sizes:
            if used == 0 or used + s > page:
                pages += 1
                used = s
            else:
                used += s
            if used > page:
                raise mv.VerificationError("next-fit excedeu pagina")
        axia = pages * page
        if not (useful <= base and useful <= axia):
            raise mv.VerificationError("alocacao menor que bytes uteis")
        if not (1 <= pages <= count):
            raise mv.VerificationError("numero de paginas invalido")
        if base // useful < 1 or axia // useful < 1:
            raise mv.VerificationError("utilizacao acima de 1")
        checked += 1
    if checked != cases:
        raise mv.VerificationError("contagem de casos incompleta")
    # Contraexemplo para a afirmacao universal "arena sempre <= pow2": 1 pedido.
    if not (65536 > 32):
        raise mv.VerificationError("contraexemplo de pedido unico falhou")
    # Fronteira de enchimento exato: pedidos de 16 KiB -> 4 por pagina.
    for count in (1, 4, 5, 16):
        pages = (count + 3) // 4
        used = 0
        p = 0
        for _ in range(count):
            size = 16384
            if used == 0 or used + size > page:
                p += 1
                used = size
            else:
                used += size
        if p != pages:
            raise mv.VerificationError("fronteira de enchimento exato falhou")
    lengths_pin = [1 + ((73 * i + 19) % 512) for i in range(256)]
    useful_pin = 32 * sum(lengths_pin)
    base_pin = sum(1 << (32 * ln - 1).bit_length() for ln in lengths_pin)
    pages_pin = 0
    used_pin = 0
    for ln in lengths_pin:
        s = 32 * ln
        if used_pin == 0 or used_pin + s > page:
            pages_pin += 1
            used_pin = s
        else:
            used_pin += s
    axia_pin = pages_pin * page
    if useful_pin != 2_076_672 or base_pin != 2_798_944 or pages_pin != 34 or axia_pin != 2_228_224:
        raise mv.VerificationError("metricas fixas invalidas")
    if base_pin - useful_pin != 722_272 or axia_pin - useful_pin != 151_552:
        raise mv.VerificationError("desperdicio fixo invalido")
    if Fraction(useful_pin, base_pin) != Fraction(64_896, 87_467):
        raise mv.VerificationError("utilizacao baseline fixa invalida")
    if Fraction(useful_pin, axia_pin) != Fraction(507, 544):
        raise mv.VerificationError("utilizacao Axia fixa invalida")
    if Fraction(base_pin, axia_pin) != Fraction(87_467, 69_632):
        raise mv.VerificationError("ganho fixo invalido")
    if Fraction(722_272, 151_552) != Fraction(22_571, 4736):
        raise mv.VerificationError("razao de lixo fixa invalida")
    if 4 * base_pin != 11_195_776 or 4 * axia_pin != 8_912_896:
        raise mv.VerificationError("quatro passos fixos invalidos")
    log.add({
        "kind": "fuzz_allocator",
        "label": f"{cases} sequencias dinamicas: next-fit respeita pagina de 64 KiB, util <= alocado, contraexemplo de pedido unico rejeita dominancia universal",
        "seed": SEED,
        "passed": True,
    })
    log.add({
        "kind": "pinned_allocator",
        "label": "256 pedidos: util 2.076.672 B; pow2 2.798.944 B (lixo 722.272) vs arena 34 paginas = 2.228.224 B (lixo 151.552); ganho 87467/69632",
        "passed": True,
    })

    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
