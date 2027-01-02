#!/usr/bin/env python3
"""B-0081 L2 - symbolic proof (SymPy + Z3) for 4 KiB mmap page alignment waste."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0081:L2_symbolic")
    P, f, N = sp.symbols("P f N", positive=True)
    k = sp.Symbol("k", integer=True, positive=True)
    # General fragment: mapped = k*P (k = ceil(f/P)), waste fraction = 1 - f/(k*P).
    Mgen = N * k * P
    Wgen = Mgen - N * f
    frac_gen = Wgen / Mgen
    log.add(mv.sympy_equal(sp.simplify(frac_gen - (1 - f / (k * P))), 0, "fracao de desperdicio = 1 - f/(k*P)"))
    # Small-fragment regime f <= P: k = 1, M = N*P, frac = 1 - f/P.
    frac_small = 1 - f / P
    log.add(mv.sympy_equal(sp.simplify(frac_small.subs(f, P) - 0), 0, "f = P => desperdicio 0"))
    log.add(mv.sympy_positive(-sp.diff(frac_small, f), "d(1-f/P)/df = -1/P < 0 (menor fragmento, maior desperdicio)"))
    Msmall = N * P
    Wsmall = Msmall - N * f
    log.add(mv.sympy_equal(sp.simplify(Wsmall / Msmall - frac_small), 0, "W/M = 1 - f/P no regime f<=P"))

    # Exact scenario: 64 x 1500 B, P=4096.
    Pv, fv, Nv = sp.Integer(4096), sp.Integer(1500), sp.Integer(64)
    U = Nv * fv
    M = Nv * Pv
    W = M - U
    frac = sp.simplify(W / M)
    pages_A = sp.ceiling(U / Pv)
    MA = pages_A * Pv
    WA = MA - U
    fracA = sp.simplify(WA / MA)
    red_mapa = sp.simplify(M / MA)
    red_desp = sp.simplify(W / WA)
    log.add(mv.sympy_equal(U, 96000, "U = 64*1500 = 96000 B uteis"))
    log.add(mv.sympy_equal(M, 262144, "M = 64*4096 = 262144 B mapeados"))
    log.add(mv.sympy_equal(W, 166144, "W = 166144 B desperdicados"))
    log.add(mv.sympy_equal(frac, sp.Rational(649, 1024), "w = 649/1024 = 0.6337890625"))
    log.add(mv.sympy_equal(pages_A, 24, "ceil(96000/4096) = 24 paginas na arena"))
    log.add(mv.sympy_equal(MA, 98304, "arena mapeia 98304 B"))
    log.add(mv.sympy_equal(WA, 2304, "arena desperdica 2304 B"))
    log.add(mv.sympy_equal(fracA, sp.Rational(3, 128), "w_A = 3/128 = 0.0234375"))
    log.add(mv.sympy_equal(red_mapa, sp.Rational(8, 3), "reducao de mapeamento = 8/3"))
    log.add(mv.sympy_equal(red_desp, sp.Rational(649, 9), "reducao de desperdicio = 649/9 = 72.111..."))
    log.add(mv.sympy_positive(W - WA, "arena desperdica menos"))
    log.add(mv.sympy_positive(M - MA, "arena mapeia menos"))
    # 10000-byte file case.
    log.add(mv.sympy_equal(sp.ceiling(sp.Integer(10000) / Pv) * Pv - 10000, 2288, "10000 B: 3 paginas, 2288 B de cauda"))
    log.add(mv.sympy_equal(sp.ceiling(sp.Integer(4096) / Pv) * Pv - 4096, 0, "4096 B: desperdicio zero"))

    # Z3 generic theorems.
    Pz, fz, Nz = z3.Reals("Pz fz Nz")
    fracz = (Nz * Pz - Nz * fz) / (Nz * Pz)
    log.add(mv.z3_prove(
        z3.Implies(z3.And(Pz > 0, Nz > 0, fz > 0, fz <= Pz),
                   z3.And(fracz == 1 - fz / Pz, fracz >= 0, fracz < 1)),
        "Z3: para 0 < f <= P, fracao de desperdicio = 1 - f/P em [0,1)",
    ))
    p, n, fi, Pi = z3.Ints("p n fi Pi")
    log.add(mv.z3_prove(
        z3.Implies(z3.And(Pi > 0, n >= 1, fi >= 1, fi <= Pi, p * Pi >= n * fi, (p - 1) * Pi < n * fi), p <= n),
        "Z3: com f<=P, paginas da arena ceil(Nf/P) <= N <= paginas do mmap separado",
    ))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(Pi > 0, fi >= 1, fi <= Pi, p >= 1, p * Pi >= fi, (p - 1) * Pi < fi), p == 1),
        "Z3: fragmento unico f<=P ocupa exatamente 1 pagina",
    ))
    log.add(mv.z3_prove(
        z3.And(64 * 4096 == 262144, 64 * 1500 == 96000, 262144 - 96000 == 166144,
               24 * 4096 == 98304, 98304 - 96000 == 2304),
        "Z3: aritmetica inteira exata da cena",
    ))
    log.add(mv.z3_prove(
        z3.And(166144 * 1024 == 649 * 262144, 2304 * 128 == 3 * 98304,
               262144 * 3 == 8 * 98304, 166144 * 9 == 649 * 2304),
        "Z3: fracoes exatas 649/1024, 3/128, 8/3 e 649/9",
    ))
    log.add(mv.z3_prove(
        z3.And(2304 * 262144 < 166144 * 98304, 98304 < 262144),
        "Z3: fracao de desperdicio da arena < separada (WA*M < W*MA) e mapeamento da arena < separado",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
