#!/usr/bin/env python3
"""B-0023 L2 — symbolic proof (SymPy + Z3): SATA III wire, single AHCI queue and 4-port striping.

SATA III 6 Gb/s with 8b/10b -> wire = 6e9*(8/10)/8 = 600 MB/s.
Per-port sustained (AHCI/NAND) = 550 MB/s. Queue QD32 x 4 KiB / 200 us = 655.36 MB/s.
Effective per port = min(600, 550, 655.36) = 550 MB/s. To sustain 550 MB/s the queue
latency must be <= 32*4096/550e6 = 238.3127 us. Four striped ports sum to 4*550 = 2.2 GB/s:
64 MiB drops from 122.016 ms to 30.504 ms (4x), each port still under its 550 MB/s wall.
"""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0023:L2_symbolic")
    rate_bits, eff, qd, blk, lat = sp.symbols("rate_bits eff qd blk lat", positive=True)
    wire = rate_bits * eff / 8
    log.add(mv.sympy_equal(sp.simplify(wire / rate_bits), eff / 8, "wire = taxa_bits * eficiencia / 8"))
    wire_v = sp.simplify(wire.subs({rate_bits: sp.Integer(6) * 10**9, eff: sp.Rational(8, 10)}))
    log.add(mv.sympy_equal(wire_v, sp.Integer(600) * 10**6, "SATA III 8b/10b: wire = 600 MB/s"))

    q = qd * blk / lat
    log.add(mv.sympy_equal(sp.simplify(q.subs({qd: 32, blk: 4096, lat: sp.Rational(200, 10**6)})),
                           sp.Integer(655360000), "QD32*4096/200us = 655.36 MB/s"))
    log.add(mv.sympy_positive(sp.diff(q, lat) * -1, "fila decresce com a latencia"))
    lat_v = sp.simplify((32 * 4096 / sp.Integer(550) / 10**6))
    log.add(mv.sympy_equal(lat_v, sp.Rational(1024, 4296875), "latencia limite = 1024/4296875 s"))
    log.add(mv.sympy_equal(sp.simplify(lat_v * 550 * 10**6), sp.Integer(131072), "latencia_limite * 550 MB/s = 131072 B"))
    log.add(mv.sympy_positive(lat_v - sp.Rational(200, 10**6), "200 us < 238.31 us: fila nao limita"))

    sust = sp.Integer(550) * 10**6
    eff_v = sp.Min(wire_v, sp.Min(sust, sp.Integer(655360000)))
    log.add(mv.sympy_equal(eff_v, sust, "efetivo por porta = 550 MB/s (limite AHCI)"))
    ports = 4
    listrado = ports * sust
    log.add(mv.sympy_equal(listrado, sp.Integer(2200) * 10**6, "4 portas = 2.2 GB/s"))
    chunk = 64 * sp.Integer(2) ** 20
    t_single = sp.simplify(chunk / sust)
    t_striped = sp.simplify(chunk / listrado)
    log.add(mv.sympy_equal(t_single, sp.Rational(524288, 4296875), "t_single = 524288/4296875 s"))
    log.add(mv.sympy_equal(t_striped, sp.Rational(131072, 4296875), "t_striped = 131072/4296875 s"))
    log.add(mv.sympy_equal(sp.simplify(t_single / t_striped), 4, "ganho 4x no pager listrado"))
    blocks, bsize = 4096, 16384
    log.add(mv.sympy_equal(blocks * bsize, chunk, "4096 blocos de 16 KiB = 64 MiB"))
    log.add(mv.sympy_equal(sp.Integer(blocks) // ports, 1024, "1024 blocos por porta"))
    log.add(mv.sympy_equal(listrado / ports, sust, "por porta o agregado listrado respeita 550 MB/s"))

    # Z3 exact rational checks.
    wirez = z3.RealVal(6000000000) * z3.RealVal(8) / z3.RealVal(10) / z3.RealVal(8)
    qz = z3.RealVal(32) * z3.RealVal(4096) / z3.RealVal("0.0002")
    log.add(mv.z3_prove(wirez == z3.RealVal(600000000), "Z3: wire = 600 MB/s"))
    log.add(mv.z3_prove(qz == z3.RealVal(655360000), "Z3: fila QD32/200us = 655.36 MB/s"))
    log.add(mv.z3_prove(z3.And(z3.RealVal(550000000) < wirez, z3.RealVal(550000000) < qz),
                        "Z3: efetivo = 550 MB/s e o minimo dos tres"))
    latz = z3.RealVal(32) * z3.RealVal(4096) / z3.RealVal(550000000)
    log.add(mv.z3_prove(latz * z3.RealVal(550000000) == z3.RealVal(131072), "Z3: latencia limite * 550e6 = 131072"))
    log.add(mv.z3_prove(latz == z3.RealVal(1024) / z3.RealVal(4296875), "Z3: latencia limite = 1024/4296875 s"))
    log.add(mv.z3_prove(z3.RealVal("0.0002") < latz, "Z3: 200 us < latencia limite (238.31 us), fila nao limita"))
    log.add(mv.z3_prove(z3.RealVal(4) * z3.RealVal(550000000) == z3.RealVal(2200000000), "Z3: 4 portas = 2.2 GB/s"))
    log.add(mv.z3_prove(z3.RealVal(64 * 2**20) / z3.RealVal(2200000000) == z3.RealVal(131072) / z3.RealVal(4296875),
                        "Z3: t_striped = 131072/4296875 s"))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
