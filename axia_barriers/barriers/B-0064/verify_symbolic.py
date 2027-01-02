#!/usr/bin/env python3
"""B-0064 L2 — symbolic proof (SymPy + Z3): Parede de Memória de Entidades em Mundos Abertos Densos (Entity Memory Wall)."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0064:L2_symbolic")

    n = sp.Symbol("n", integer=True, positive=True)
    h = sp.Symbol("h", integer=True, nonnegative=True)
    aos = 128 * n
    soa = 4 * n + 36 * h + 24 * (n - h)
    log.add(mv.sympy_equal(soa, 28 * n + 12 * h, "S(n,h)=4n+36h+24(n-h)=28n+12h"))
    gap = sp.expand(aos - soa)
    log.add(mv.sympy_equal(gap, 100 * n - 12 * h, "AoS-SoA = 100n-12h"))
    log.add(mv.sympy_equal(gap.subs(h, n), 88 * n, "com h=n a folga ainda e 88n"))
    log.add(mv.sympy_positive(gap.subs(h, n), "AoS > SoA para todo n>0 e 0<=h<=n"))

    N, H, BUD = 2_000_000, 4096, 64 * 1024 * 1024
    base = int(aos.subs({n: N, h: H}))
    axia = int(soa.subs({n: N, h: H}))
    log.add(mv.sympy_equal(base, 256_000_000, "AoS(N)=256.000.000 B"))
    log.add(mv.sympy_equal(axia, 56_049_152, "SoA(N,H)=56.049.152 B"))
    log.add(mv.sympy_equal(BUD, 67_108_864, "orcamento = 64 MiB"))
    log.add(mv.sympy_ge_zero(base - BUD, "AoS excede o orcamento"))
    log.add(mv.sympy_ge_zero(BUD - axia, "SoA cabe no orcamento"))
    log.add(mv.sympy_equal(BUD - axia, 11_059_712, "folga = 11.059.712 B"))
    log.add(mv.sympy_equal(sp.Rational(base, axia), sp.Rational(500_000, 109_471), "razao AoS/SoA = 500000/109471"))
    log.add(mv.sympy_equal(sp.Rational(axia, BUD), sp.Rational(109_471, 131_072), "ocupacao = 109471/131072"))

    # Erro de quantizacao Q16.16: se q <= y < q+1 entao 0 <= (y-q)/65536 < 1/65536.
    qz = z3.Int("q")
    yz = z3.Real("y")
    E = z3.RealVal(65536)
    log.add(mv.z3_prove(
        z3.Implies(
            z3.And(z3.ToReal(qz) <= yz, yz < z3.ToReal(qz) + 1),
            z3.And(0 <= (yz - z3.ToReal(qz)) / E, (yz - z3.ToReal(qz)) / E < 1 / E),
        ),
        "Z3: erro de truncamento Q16.16 em [0, 1/65536)",
    ))
    # Cenario inteiro exato via Z3.
    nz, hz = z3.Ints("n h")
    az = 128 * nz
    sz = 4 * nz + 36 * hz + 24 * (nz - hz)
    log.add(mv.z3_prove(
        z3.Implies(
            z3.And(nz == 2000000, hz == 4096),
            z3.And(az == 256000000, sz == 56049152, az > 67108864, sz <= 67108864),
        ),
        "Z3: cenario N=2e6, H=4096, orcamento 64 MiB",
    ))
    log.add(mv.z3_prove(456 * 56049152 < 100 * 256000000, "Z3: razao AoS/SoA > 4,56"))
    log.add(mv.z3_prove(100 * 256000000 < 457 * 56049152, "Z3: razao AoS/SoA < 4,57"))

    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
