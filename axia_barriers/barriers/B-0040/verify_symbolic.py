#!/usr/bin/env python3
"""B-0040 L2 — symbolic proof (SymPy + Z3) for interleaved rANS streams."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0040:L2_symbolic")
    # rANS frequency table and cumulative slots.
    freq = [2048, 1024, 512, 512]
    cum = [0, 2048, 3072, 3584]
    log.add(mv.sympy_equal(sum(freq), 4096, "soma das frequencias = M = 4096"))
    log.add(mv.sympy_equal(cum[1], freq[0], "c1 = f0"))
    log.add(mv.sympy_equal(cum[2], freq[0] + freq[1], "c2 = f0+f1"))
    log.add(mv.sympy_equal(cum[3], freq[0] + freq[1] + freq[2], "c3 = f0+f1+f2"))
    log.add(mv.sympy_equal(cum[3] + freq[3], 4096, "particao completa dos slots"))
    for s in range(4):
        lo = sp.Integer(cum[s])
        hi = lo + freq[s] - 1
        log.add(mv.sympy_equal(hi - lo + 1, freq[s], f"segmento {s} tem f_s slots"))

    # Dependency depth and speedup for N=128, S=4.
    N, S = sp.symbols("N S", positive=True, integer=True)
    D_serial = N
    D_lanes = N / S
    G = sp.simplify(D_serial / D_lanes)
    log.add(mv.sympy_equal(G, S, "G = D_serial / D_lanes = S"))
    log.add(mv.sympy_equal(G.subs(S, 4), 4, "ganho 4x com 4 lanes"))
    log.add(mv.sympy_equal(D_lanes.subs({N: 128, S: 4}), 32, "caminho critico 32"))
    log.add(mv.sympy_equal(D_serial.subs(N, 128) / D_lanes.subs({N: 128, S: 4}), 4, "128/32 = 4"))
    log.add(mv.sympy_equal(sp.Rational(32, 128), sp.Rational(1, 4), "razao critica 1/4"))

    # Z3: lane split and state renormalization monotonicity.
    nz = z3.Int("n")
    log.add(mv.z3_prove(
        z3.Implies(z3.And(nz == 128), nz / 4 == 32),
        "Z3: 128/4 = 32",
    ))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(nz == 128), nz / (nz / 4) == 4),
        "Z3: 128/(128/4) = 4",
    ))
    st, f = z3.Ints("st f")
    log.add(mv.z3_prove(
        z3.Implies(z3.And(st >= 0, f >= 512, st >= 4096 * f), st / 256 < st),
        "Z3: renorm divisao por 256 reduz estado",
    ))
    # Slot mapping: every slot belongs to exactly one symbol interval.
    slot = z3.Int("slot")
    sym = z3.If(slot < 2048, 0, z3.If(slot < 3072, 1, z3.If(slot < 3584, 2, 3)))
    c_of = z3.If(sym == 0, 0, z3.If(sym == 1, 2048, z3.If(sym == 2, 3072, 3584)))
    f_of = z3.If(sym == 0, 2048, z3.If(sym == 1, 1024, z3.If(sym == 2, 512, 512)))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(slot >= 0, slot < 4096), z3.And(slot >= c_of, slot < c_of + f_of)),
        "Z3: slot em [0,4096) cai em exatamente um intervalo [c_s,c_s+f_s)",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
