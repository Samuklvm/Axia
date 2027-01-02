#!/usr/bin/env python3
"""B-0094 L2 — symbolic proof (SymPy + Z3) for block decompression amplification."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0094:L2_symbolic")
    B, b, r, D, S = sp.symbols("B b r D S", positive=True)
    big_amp = B / r
    small_amp = b / r
    gain = big_amp / small_amp
    big_lat = B / D * 1000
    small_lat = b / D * 1000
    log.add(mv.sympy_equal(gain, B / b, "ganho de amplificacao = B/b"))
    log.add(mv.sympy_equal(big_lat / small_lat, B / b, "ganho de latencia = B/b"))
    log.add(mv.sympy_equal(big_lat - small_lat, (B - b) * 1000 / D, "diferenca de latencia = (B-b)*1000/D"))

    vals = {B: 134217728, b: 65536, r: 4096, D: 500000000, S: 8589934592}
    log.add(mv.sympy_equal(B.subs(vals), 2**27, "B = 2^27 = 128 MiB"))
    log.add(mv.sympy_equal(b.subs(vals), 2**16, "b = 2^16 = 64 KiB"))
    log.add(mv.sympy_equal(r.subs(vals), 2**12, "r = 2^12 = 4 KiB"))
    log.add(mv.sympy_equal(S.subs(vals), 2**33, "S = 2^33 = 8 GiB"))
    log.add(mv.sympy_equal(sp.simplify(big_amp.subs(vals)), 32768, "amplificacao grande = 32768x"))
    log.add(mv.sympy_equal(sp.simplify(small_amp.subs(vals)), 16, "amplificacao micro-bloco = 16x"))
    log.add(mv.sympy_equal(sp.simplify(gain.subs(vals)), 2048, "ganho = 2048x"))
    log.add(mv.sympy_equal(sp.simplify(big_lat.subs(vals)), sp.Rational(4194304, 15625), "latencia grande = 268.435456 ms"))
    log.add(mv.sympy_equal(sp.simplify(small_lat.subs(vals)), sp.Rational(2048, 15625), "latencia micro = 0.131072 ms"))

    nb = sp.simplify((S / B).subs(vals))
    ns = sp.simplify((S / b).subs(vals))
    log.add(mv.sympy_equal(nb, 64, "8 GiB / 128 MiB = 64 blocos"))
    log.add(mv.sympy_equal(ns, 131072, "8 GiB / 64 KiB = 131.072 micro-blocos"))
    log.add(mv.sympy_equal(ns / nb, 2048, "ns/nb = 2048"))

    comp_big = sp.simplify((S / 5).subs(vals))
    comp_small = sp.simplify((S * 5 / 24).subs(vals))
    overhead = sp.simplify(comp_small - comp_big)
    pct = sp.simplify(overhead / comp_big * 100)
    log.add(mv.sympy_equal(comp_big, sp.Rational(8589934592, 5), "compressao 5.0x = 8,589934592/5 GB"))
    log.add(mv.sympy_equal(comp_small, sp.Rational(5368709120, 3), "compressao 4.8x = 5*S/24"))
    log.add(mv.sympy_equal(overhead, sp.Rational(8589934592, 120), "overhead = S/120"))
    log.add(mv.sympy_equal(pct, sp.Rational(25, 6), "overhead percentual = 25/6 % = 4,1667%"))
    log.add(mv.sympy_equal(sp.simplify(S / 120 - (S / (sp.Rational(24, 5)) - S / 5)), 0,
                           "identidade simbolica overhead = S/120"))

    # Z3: exact integer power identities and frame-latency scaling.
    log.add(mv.z3_prove(z3.And(134217728 == 32768 * 4096, 65536 == 16 * 4096), "Z3: B/r=32768 e b/r=16"))
    log.add(mv.z3_prove(z3.And(8589934592 == 64 * 134217728, 8589934592 == 131072 * 65536),
                        "Z3: contagens exatas de blocos"))
    log.add(mv.z3_prove(131072 == 2048 * 64, "Z3: 131072/64 = 2048"))
    log.add(mv.z3_prove(134217728 * 1000 * 1000000 == 500000000 * 268435456,
                        "Z3: latencia grande 268,435456 ms"))
    log.add(mv.z3_prove(65536 * 1000 * 1000000 == 500000000 * 131072,
                        "Z3: latencia micro 0,131072 ms"))
    log.add(mv.z3_prove(24 * 25 == 6 * 100, "Z3: percentual 100/24 = 25/6"))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
