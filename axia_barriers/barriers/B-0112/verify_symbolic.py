#!/usr/bin/env python3
"""B-0112 L2 — symbolic proof (SymPy + Z3) for physics island sleep hysteresis."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0112:L2_symbolic")
    I, b, A, Ts, K = sp.symbols("I b A Ts K", positive=True, integer=True)
    W_base = I * b * K
    W_mec = A * b * K + (I - A) * b * Ts
    gain = W_base / W_mec
    log.add(mv.sympy_equal(W_base - (A * b * K + (I - A) * b * K), 0,
                           "decomposicao baseline: ativas + inativas"))
    log.add(mv.sympy_equal(W_base - W_mec, (I - A) * b * (K - Ts),
                           "diferenca exata = (I-A)*b*(K-Ts)"))
    log.add(mv.sympy_equal(I * b, A * b + (I - A) * b, "corpos totais"))
    log.add(mv.sympy_equal(W_base / (I * b), K, "W_base/(I*b)=K"))
    log.add(mv.sympy_equal(I * b / (A * b), I / A, "ganho em regime = I/A"))

    vals = {I: 64, b: 16, A: 4, Ts: 30, K: 600}
    total = (I * b).subs(vals)
    wb = W_base.subs(vals)
    wm = W_mec.subs(vals)
    g = gain.subs(vals)
    asleep = ((I - A) * b).subs(vals)
    log.add(mv.sympy_equal(total, 1024, "1024 corpos"))
    log.add(mv.sympy_equal(wb, 614400, "W_base = 614400 body-ticks"))
    log.add(mv.sympy_equal(wm, 67200, "W_mec = 67200 body-ticks"))
    log.add(mv.sympy_equal(g, sp.Rational(64, 7), "ganho = 64/7"))
    log.add(mv.sympy_equal(asleep, 960, "960 corpos dormindo"))
    log.add(mv.sympy_equal((I / A).subs(vals), 16, "ganho em regime = 16"))
    log.add(mv.sympy_equal(wb - wm, 547200, "economia = 547200 body-ticks"))
    log.add(mv.sympy_equal(((I - A) * b * (K - Ts)).subs(vals), 60 * 16 * 570, "60*16*570"))
    log.add(mv.sympy_positive(g - 9, "ganho > 9"))
    log.add(mv.sympy_positive(10 - g, "ganho < 10"))

    # Z3: for positive parameters and K > Ts, baseline strictly exceeds mechanism.
    Iz, bz, Az, Tsz, Kz = z3.Reals("Iz bz Az Tsz Kz")
    claim = z3.Implies(
        z3.And(Iz > 0, bz > 0, Az > 0, Tsz > 0, Kz > Tsz, Iz > Az),
        Iz * bz * Kz > Az * bz * Kz + (Iz - Az) * bz * Tsz,
    )
    log.add(mv.z3_prove(claim, "Z3: W_base > W_mec quando I>A e K>Ts"))
    log.add(mv.z3_prove(
        z3.RealVal(614400) == z3.RealVal(4) * 16 * 600 + z3.RealVal(60) * 16 * 600,
        "Z3: 614400 = 4*16*600 + 60*16*600",
    ))
    log.add(mv.z3_prove(
        z3.RealVal(67200) == z3.RealVal(4) * 16 * 600 + z3.RealVal(60) * 16 * 30,
        "Z3: 67200 = 4*16*600 + 60*16*30",
    ))
    log.add(mv.z3_prove(
        z3.RealVal(614400) / z3.RealVal(67200) == z3.RealVal(64) / 7,
        "Z3: 614400/67200 = 64/7",
    ))
    # Z3: sleeping bodies identity and active lower bound.
    log.add(mv.z3_prove(
        z3.RealVal(60) * 16 == 960,
        "Z3: 60 ilhas * 16 corpos = 960 dormindo",
    ))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(Iz >= 4, bz >= 1, Kz >= 1),
                   z3.RealVal(4) * bz * Kz >= 4 * Kz),
        "Z3: piso de body-ticks >= A*K",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
