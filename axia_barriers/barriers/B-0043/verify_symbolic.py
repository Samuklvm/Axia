#!/usr/bin/env python3
"""B-0043 L2 — symbolic proof (SymPy + Z3) for sub-byte bit-unpacking tax."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0043:L2_symbolic")
    N = sp.Integer(4096)
    ops_base = 3 * N
    ops_fus = 3 * (N / 2)
    log.add(mv.sympy_equal(ops_base, 12288, "operacoes baseline = 12288"))
    log.add(mv.sympy_equal(ops_fus, 6144, "operacoes fundidas = 6144"))
    log.add(mv.sympy_equal(ops_base / ops_fus, 2, "reducao do imposto = 2"))
    log.add(mv.sympy_equal(ops_fus / N, sp.Rational(3, 2), "residuo 1.5 op/valor"))
    log.add(mv.sympy_equal(N / 2, 2048, "2048 bytes para 4096 nibbles"))
    log.add(mv.sympy_equal(sp.Rational(4, 8), sp.Rational(1, 2), "4 bits = meio byte"))
    # Nibble pattern period 16: sum of one period 0..15.
    v = sp.Symbol("v", integer=True)
    log.add(mv.sympy_equal(sp.summation(v, (v, 0, 15)), 120, "soma de um periodo de nibbles"))
    log.add(mv.sympy_equal(120 * (4096 // 16), 30720, "soma total dos 4096 nibbles"))

    # Z3: pack/unpack roundtrip for every byte.
    lo, hi = z3.Ints("lo hi")
    b = lo + 16 * hi
    log.add(mv.z3_prove(
        z3.Implies(z3.And(lo >= 0, lo <= 15, hi >= 0, hi <= 15),
                   z3.And(b >= 0, b <= 255, b % 16 == lo, b / 16 == hi)),
        "Z3: b = lo + 16*hi cabe em byte e recupera lo/hi",
    ))
    # Z3: byte-to-nibbles for any byte in [0,255].
    bz = z3.Int("bz")
    loz = bz % 16
    hiz = bz / 16
    log.add(mv.z3_prove(
        z3.Implies(z3.And(bz >= 0, bz <= 255),
                   z3.And(loz >= 0, loz <= 15, hiz >= 0, hiz <= 15, loz + 16 * hiz == bz)),
        "Z3: todo byte decompoe em dois nibbles validos",
    ))
    # Z3: operation ratio for even n and n=4096.
    nz = z3.Real("nz")
    log.add(mv.z3_prove(
        z3.Implies(nz > 0, (3 * nz) / (3 * nz / 2) == 2),
        "Z3: (3N)/(3N/2) = 2",
    ))
    log.add(mv.z3_prove(
        z3.RealVal(12288) == z3.RealVal(3) * z3.RealVal(4096),
        "Z3: 3*4096 = 12288",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
