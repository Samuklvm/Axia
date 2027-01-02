#!/usr/bin/env python3
"""B-0066 L2 — symbolic proof (SymPy + Z3): Limite de Heap de 4 GB em WASM32 e Runtimes de Navegador."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0066:L2_symbolic")

    page = 65536
    max_pages = 65536
    log.add(mv.sympy_equal(page * max_pages, 2**32, "65.536 paginas * 65.536 B = 2^32"))
    log.add(mv.sympy_equal(sp.Integer(2)**32, 4_294_967_296, "2^32 = 4.294.967.296 B"))
    log.add(mv.sympy_equal(sp.Integer(2)**32, 4 * sp.Integer(2)**30, "= 4 GiB"))
    W = 6_000_000_000
    log.add(mv.sympy_equal(sp.Mod(W, 2**32), 1_705_032_704, "6e9 mod 2^32 = 1.705.032.704"))
    log.add(mv.sympy_equal(W - 2**32, 1_705_032_704, "excesso = 1.705.032.704"))
    log.add(mv.sympy_positive(W - 2**32, "6e9 excede 4 GiB"))
    C = 16 * 1024 * 1024
    chunks = sp.ceiling(sp.Rational(W, C))
    last = W - (chunks - 1) * C
    log.add(mv.sympy_equal(chunks, 358, "ceil(6e9/16MiB)=358 chunks"))
    log.add(mv.sympy_equal(last, 10_533_888, "ultimo chunk = 10.533.888 B"))
    log.add(mv.sympy_equal((chunks - 1) * C + last, W, "soma dos chunks = 6e9"))
    resident = 4 * C + 1024 * 1024
    log.add(mv.sympy_equal(resident, 68_157_440, "residente = 68.157.440 B = 65 MiB"))
    log.add(mv.sympy_equal(sp.Rational(resident, page), 1040, "1.040 paginas de 64 KiB"))
    log.add(mv.sympy_ge_zero(2**32 - resident, "working set cabe no teto"))
    log.add(mv.sympy_equal(sp.Rational(2**32, resident), sp.Rational(4096, 65), "teto/residente = 4096/65"))
    log.add(mv.sympy_equal(sp.Rational(W, resident), sp.Rational(1_171_875, 13_312), "modelo/residente = 1171875/13312"))

    kz = z3.Int("k")
    log.add(mv.z3_prove(
        z3.Implies(z3.And(kz >= 1, kz * C >= W), kz >= 358),
        "Z3: qualquer numero de chunks que cobre 6e9 e >= 358",
    ))
    log.add(mv.z3_prove(357 * C < W, "Z3: 357 chunks nao cobrem 6e9"))
    log.add(mv.z3_prove(358 * C >= W, "Z3: 358 chunks cobrem 6e9"))
    log.add(mv.z3_prove(z3.IntVal(W) == 1 * z3.IntVal(2**32) + 1_705_032_704, "Z3: decomposicao do wrap u32"))
    log.add(mv.z3_prove(z3.IntVal(2**32) == 65536 * 65536, "Z3: teto = 65.536^2"))

    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
