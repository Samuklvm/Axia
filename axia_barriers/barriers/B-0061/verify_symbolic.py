#!/usr/bin/env python3
"""B-0061 L2 — symbolic proof (SymPy + Z3): BAR chunk transfer overhead."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0061:L2_symbolic")
    S, B, L, alpha = sp.symbols("S B L alpha", positive=True)
    n = sp.Symbol("n", positive=True)
    dma = S / B
    T = dma + n * L
    overhead = n * L / T
    eff = dma / T
    x = n * L * B / S
    log.add(mv.sympy_equal(overhead + eff, sp.Integer(1), "overhead + eficiencia = 1"))
    log.add(mv.sympy_equal(overhead, x / (1 + x), "overhead = x/(1+x), x = nLB/S"))
    log.add(mv.sympy_equal(eff, 1 / (1 + x), "eficiencia = 1/(1+x)"))
    r = sp.Symbol("r", positive=True)  # alpha = 1/(1+r)
    over_x = x / (1 + x)
    log.add(mv.sympy_equal(
        sp.simplify(over_x - 1 / (1 + r) - (x * r - 1) / ((1 + x) * (1 + r))), 0,
        "overhead<=alpha <==> x<=1/r = alpha/(1-alpha)",
    ))
    log.add(mv.sympy_positive(sp.diff(T, n), "T'(n) = L > 0"))
    log.add(mv.sympy_positive(sp.diff(overhead, n), "overhead cresce com n"))
    log.add(mv.sympy_positive(sp.diff(eff, n) * (-1), "eficiencia decresce com n"))
    # ReBAR: n=1 nao tem chunking; T_rebar = T(1).
    log.add(mv.sympy_equal(T.subs(n, 1), dma + L, "T_rebar = S/B + L"))
    log.add(mv.sympy_equal(T - T.subs(n, 1), (n - 1) * L, "T(n) - T_rebar = (n-1)L"))

    # Cenario: S=2^30, B=6.4e9, L=8e-6.
    vals = {S: sp.Integer(2)**30, B: sp.Rational(64, 10) * 10**9, L: sp.Rational(8, 10**6)}
    dma0 = sp.simplify(dma.subs(vals))
    T64 = sp.simplify(T.subs(vals).subs(n, 16384))
    T4m = sp.simplify(T.subs(vals).subs(n, 256))
    T1m = sp.simplify(T.subs(vals).subs(n, 1024))
    T512 = sp.simplify(T.subs(vals).subs(n, 2048))
    Trebar = sp.simplify(T.subs(vals).subs(n, 1))
    log.add(mv.sympy_equal(dma0, sp.Rational(16777216, 10**8), "S/B = 167.77216 ms"))
    log.add(mv.sympy_equal(T64, sp.Rational(29884416, 10**8), "T(64 KiB) = 298.84416 ms"))
    log.add(mv.sympy_equal(T4m, sp.Rational(16982016, 10**8), "T(4 MiB) = 169.82016 ms"))
    log.add(mv.sympy_equal(T1m, sp.Rational(17596416, 10**8), "T(1 MiB) = 175.96416 ms"))
    log.add(mv.sympy_equal(T512, sp.Rational(18415616, 10**8), "T(512 KiB) = 184.15616 ms"))
    log.add(mv.sympy_equal(Trebar, sp.Rational(16778016, 10**8), "T_rebar = 167.78016 ms"))
    ov4 = sp.simplify(overhead.subs(vals).subs(n, 256))
    ov1 = sp.simplify(overhead.subs(vals).subs(n, 1024))
    ov512 = sp.simplify(overhead.subs(vals).subs(n, 2048))
    log.add(mv.sympy_ge_zero(sp.Rational(1, 50) - ov4, "overhead(4 MiB) < 2%"))
    log.add(mv.sympy_ge_zero(sp.Rational(1, 20) - ov1, "overhead(1 MiB) < 5%"))
    log.add(mv.sympy_ge_zero(ov512 - sp.Rational(1, 20), "overhead(512 KiB) > 5%"))
    log.add(mv.sympy_equal(ov1 + sp.simplify(eff.subs(vals).subs(n, 1024)), 1, "eff(1 MiB)+over(1 MiB)=1"))
    log.add(mv.sympy_ge_zero(T4m - Trebar, "ReBAR e mais rapido que 4 MiB (256 handshakes)"))
    log.add(mv.sympy_ge_zero(T64 - T4m, "4 MiB mais rapido que 64 KiB"))

    # Fronteira de 5%: n_max = floor(S/(19*L*B)).
    arg = sp.simplify(vals[S] / (sp.Integer(19) * vals[L] * vals[B]))
    log.add(mv.sympy_equal(sp.floor(arg), sp.Integer(1103), "n_max = floor(2^30/(19*L*B)) = 1103"))
    log.add(mv.sympy_ge_zero(arg - 1103, "arg > 1103"))
    log.add(mv.sympy_ge_zero(1104 - arg, "arg < 1104"))
    c_min = sp.ceiling(vals[S] / 1103)
    log.add(mv.sympy_equal(c_min, sp.ceiling(sp.Integer(2)**30 / 1103), "c_min = ceil(S/1103)"))

    # Z3: equivalentes lineares (sem divisao por variavel).
    N = z3.Int("N")
    xz = z3.RealVal(25) / z3.RealVal(524288)  # L*B/S
    log.add(mv.z3_prove(
        z3.Implies(N >= 1, (z3.ToReal(N) * xz <= z3.RealVal(1) / z3.RealVal(19)) == (N <= 1103)),
        "Z3: overhead(N)<=5% <==> N<=1103",
    ))
    for C, expect in [(65536, 16384), (4194304, 256), (1048576, 1024), (524288, 2048)]:
        log.add(mv.z3_prove(
            z3.Implies(z3.And((N - 1) * C < 2**30, N * C >= 2**30), N == expect),
            f"Z3: ceil(2^30/{C}) = {expect}",
        ))
    log.add(mv.z3_prove(
        z3.RealVal(1073741824) / z3.RealVal(6400000000) + z3.RealVal(256) * z3.RealVal(8) / z3.RealVal(10**6)
        < z3.RealVal(1073741824) / z3.RealVal(6400000000) + z3.RealVal(16384) * z3.RealVal(8) / z3.RealVal(10**6),
        "Z3: T(4 MiB) < T(64 KiB)",
    ))
    log.add(mv.z3_prove(
        z3.RealVal(1073741824) / z3.RealVal(6400000000) + z3.RealVal(8) / z3.RealVal(10**6)
        < z3.RealVal(1073741824) / z3.RealVal(6400000000) + z3.RealVal(256) * z3.RealVal(8) / z3.RealVal(10**6),
        "Z3: T_rebar < T(4 MiB)",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
