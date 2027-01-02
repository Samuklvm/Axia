#!/usr/bin/env python3
"""B-0038 L2 — symbolic proof of double-buffer RAM overhead and pipeline speedup."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0038:L2_symbolic")
    L, B, N, tio, tcpu = sp.symbols("L B N tio tcpu", positive=True)
    ram_dupla = 2 * L
    ram_tripla = 3 * L
    overhead = (ram_dupla - L) / L
    T1 = N * (tio + tcpu)
    T2_io = N * tio + tcpu          # regime limitado por I/O: tio >= tcpu
    T2_cpu = tio + N * tcpu         # regime limitado por CPU: tcpu >= tio
    G = T1 / T2_io
    rho = tcpu / tio
    Lmax = B / 2

    log.add(mv.sympy_equal(sp.simplify(overhead - 1), 0, "(2L - L)/L = 100% de overhead"))
    log.add(mv.sympy_equal(sp.simplify(ram_tripla - ram_dupla), L, "terceiro buffer adiciona L"))
    log.add(mv.sympy_equal(sp.simplify((2 * Lmax) - B), 0, "2*L_max = B"))
    log.add(mv.sympy_equal(sp.simplify(T1 - T2_io - (N - 1) * tcpu), 0, "T1 - T2(IO) = (N-1)*tcpu"))
    log.add(mv.sympy_equal(sp.simplify(T1 - T2_cpu - (N - 1) * tio), 0, "T1 - T2(CPU) = (N-1)*tio >= 0"))
    log.add(mv.sympy_equal(sp.simplify(G - T1 / T2_io), 0, "G = N(tio+tcpu)/(N*tio+tcpu)"))
    log.add(mv.sympy_equal(sp.simplify(sp.diff(G, tcpu) - N * (N - 1) * tio / T2_io ** 2), 0, "dG/dtcpu = N(N-1)tio/T2^2 > 0"))
    log.add(mv.sympy_equal(sp.simplify(sp.diff(G, tio) + N * (N - 1) * tcpu / T2_io ** 2), 0, "dG/dtio = -N(N-1)tcpu/T2^2 < 0"))
    log.add(mv.sympy_equal(sp.simplify(sp.diff(T2_io, tcpu) - 1), 0, "dT2/dtcpu = 1"))
    log.add(mv.sympy_equal(sp.simplify(sp.diff(T2_io, tio) - N), 0, "dT2/dtio = N no regime I/O"))
    m = sp.Symbol("m", nonnegative=True)
    log.add(mv.sympy_ge_zero(sp.simplify((T1 - T2_io).subs(N, 1 + m)), "T1 >= T2 para N = 1+m, tcpu > 0"))
    log.add(mv.sympy_ge_zero(sp.simplify((G - 1).subs(N, 1 + m)), "G >= 1"))
    log.add(mv.sympy_equal(sp.simplify(N - G - (N * (N * tio + tcpu) - N * (tio + tcpu)) / T2_io), 0, "N - G fecha algebricamente"))
    log.add(mv.sympy_ge_zero(sp.simplify((N * (N * tio + tcpu) - N * (tio + tcpu)).subs(N, 1 + m)), "G <= N"))
    delta = sp.Symbol("delta", positive=True)
    log.add(mv.sympy_positive(sp.simplify((ram_tripla - B).subs(L, B / 2 + delta)), "L = B/2 + delta => buffer triplo > B"))
    log.add(mv.sympy_ge_zero(sp.simplify((B - ram_dupla).subs(L, B / 2 - delta)), "L = B/2 - delta => folga positiva"))

    # Cena exata.
    sc = {
        L: sp.Integer(100663296), B: sp.Integer(268435456), N: 24,
        tio: sp.Rational(100663296, 500000000), tcpu: sp.Rational(15, 100),
    }
    log.add(mv.sympy_equal(sp.simplify(T1.subs(sc)), sp.Rational(8431838208, 1000000000), "T1 = 8.431838208 s"))
    log.add(mv.sympy_equal(sp.simplify(T2_io.subs(sc)), sp.Rational(4981838208, 1000000000), "T2 = 4.981838208 s"))
    log.add(mv.sympy_positive(sp.simplify(tcpu.subs(sc)), "tcpu positivo"))
    log.add(mv.sympy_equal(sp.simplify((tio - tcpu).subs(sc)), sp.Rational(51326592, 1000000000), "tio > tcpu (regime I/O)"))
    log.add(mv.sympy_equal(sp.simplify(ram_dupla.subs(sc)), 201326592, "RAM dupla = 201326592 B (192 MiB)"))
    log.add(mv.sympy_equal(sp.simplify((B - ram_dupla).subs(sc)), 67108864, "folga = 67108864 B (64 MiB)"))
    log.add(mv.sympy_equal(sp.simplify(ram_tripla.subs(sc)), 301989888, "RAM tripla = 301989888 B (288 MiB)"))
    log.add(mv.sympy_positive(sp.simplify((ram_tripla - B).subs(sc)), "triplo excede o orcamento em 32 MiB"))
    log.add(mv.sympy_equal(sp.simplify(Lmax.subs(sc)), 134217728, "L_max = 134217728 B (128 MiB)"))
    log.add(mv.sympy_equal(sp.simplify(rho.subs(sc)), sp.Rational(75000000, 100663296), "rho = tcpu/tio"))
    log.add(mv.sympy_positive(sp.simplify((G.subs(sc) - sp.Rational(1692, 1000))), "G > 1.692"))
    log.add(mv.sympy_positive(sp.simplify((sp.Rational(1693, 1000) - G.subs(sc))), "G < 1.693"))
    log.add(mv.sympy_ge_zero(sp.simplify((Lmax - L).subs(sc)), "L=96 MiB cabe em L_max=128 MiB"))

    Lz, Bz, Nz, tioz, tcuz, T1z, T2z = z3.Reals("Lz Bz Nz tioz tcuz T1z T2z")
    log.add(mv.z3_prove(
        z3.Implies(z3.And(Bz > 0, Lz > 0), (2 * Lz <= Bz) == (Lz <= Bz / 2)),
        "Z3: 2L <= B sse L <= B/2 (viabilidade do buffer duplo)",
    ))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(Bz >= 0, Lz > Bz / 2), 3 * Lz > Bz),
        "Z3: se o duplo nao cabe (L>B/2), o triplo tambem nao cabe",
    ))
    log.add(mv.z3_prove(
        z3.Implies(
            z3.And(Nz >= 1, tcuz >= 0, tioz > 0, T1z == Nz * (tioz + tcuz), T2z == Nz * tioz + tcuz),
            z3.And(T1z >= T2z, T1z <= Nz * T2z),
        ),
        "Z3: regime I/O: T2 <= T1 e G <= N",
    ))
    log.add(mv.z3_prove(
        z3.Implies(
            z3.And(Nz > 1, tcuz > 0, tioz > 0, T1z == Nz * (tioz + tcuz), T2z == Nz * tioz + tcuz),
            T1z > T2z,
        ),
        "Z3: N>1 e tcpu>0 => speedup estritamente maior que 1",
    ))
    log.add(mv.z3_prove(
        z3.Implies(Lz > 0, (2 * Lz - Lz) / Lz == 1),
        "Z3: overhead de RAM = (2L-L)/L = 1",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
