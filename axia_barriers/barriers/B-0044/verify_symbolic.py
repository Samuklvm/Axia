#!/usr/bin/env python3
"""B-0044 L2 — symbolic proof (SymPy + Z3) for dequantization fusion."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0044:L2_symbolic")
    s, q, x, z = sp.symbols("s q x z")
    log.add(mv.sympy_equal(
        sp.expand((s * q + z) * x), s * q * x + z * x,
        "distributividade (s*q+z)*x = s*q*x + z*x",
    ))

    M, N = 32, 512
    xs = [(c * 7 + 3) % 9 - 4 for c in range(N)]
    sx = sp.Integer(sum(xs))
    s_val = sp.Rational(1, 4)
    z_val = sp.Integer(-1)
    base_rows = []
    fused_rows = []
    for r in range(M):
        qs = [((r * 31 + c * 11 + 5) % 17) - 8 for c in range(N)]
        row_base = sum((s_val * sp.Integer(qs[c]) + z_val) * sp.Integer(xs[c]) for c in range(N))
        row_fused = s_val * sum(sp.Integer(qs[c]) * sp.Integer(xs[c]) for c in range(N)) + z_val * sx
        base_rows.append(row_base)
        fused_rows.append(row_fused)
    identical = sum(1 for r in range(M) if base_rows[r] == fused_rows[r])
    total_base = sum(base_rows)
    total_fused = sum(fused_rows)

    log.add(mv.sympy_equal(sx, -1, "soma das ativacoes Sx = -1"))
    log.add(mv.sympy_equal(identical, 32, "32/32 linhas identicas bit a bit"))
    log.add(mv.sympy_equal(base_rows[0], fused_rows[0], "linha 0 baseline = fundida"))
    log.add(mv.sympy_equal(base_rows[0], sp.Rational(29, 2), "linha 0 = 14.5"))
    log.add(mv.sympy_equal(total_base, total_fused, "soma total identica"))
    log.add(mv.sympy_equal(total_base, sp.Rational(131, 4), "soma total = 32.75"))

    ops_base = 4 * M * N
    ops_fus = 2 * M * N + 3 * M + N
    log.add(mv.sympy_equal(ops_base, 65536, "ops baseline = 65536"))
    log.add(mv.sympy_equal(ops_fus, 33376, "ops fundidas = 33376"))
    log.add(mv.sympy_equal(sp.Rational(ops_base, ops_fus), sp.Rational(2048, 1043), "ganho = 2048/1043"))
    log.add(mv.sympy_ge_zero(sp.Rational(2048, 1043) - sp.Rational(49, 25), "ganho > 1.96"))
    log.add(mv.sympy_ge_zero(sp.Integer(2) - sp.Rational(2048, 1043), "ganho < 2"))
    deq_base = 2 * M * N
    deq_fus = 2 * M
    log.add(mv.sympy_equal(deq_base, 32768, "ops dequantizacao baseline = 32768"))
    log.add(mv.sympy_equal(deq_fus, 64, "ops dequantizacao fundidas = 64"))
    log.add(mv.sympy_equal(sp.Rational(deq_base, deq_fus), 512, "reducao dequantizacao = 512x"))
    # Target mechanism M=8,N=128.
    log.add(mv.sympy_equal(4 * 8 * 128, 4096, "mecanismo ops baseline = 4096"))
    log.add(mv.sympy_equal(2 * 8 * 128 + 3 * 8 + 128, 2200, "mecanismo ops fundidas = 2200"))
    log.add(mv.sympy_equal(sp.Rational(4096, 2200), sp.Rational(512, 275), "mecanismo ganho = 512/275"))

    # Z3: distributivity with concrete dyadic s,z for two terms.
    q0, x0, q1, x1 = z3.Reals("q0 x0 q1 x1")
    lhs = (z3.RealVal(1) / 4 * q0 - 1) * x0 + (z3.RealVal(1) / 4 * q1 - 1) * x1
    rhs = z3.RealVal(1) / 4 * (q0 * x0 + q1 * x1) - (x0 + x1)
    log.add(mv.z3_prove(lhs == rhs, "Z3: fusao distributiva exata para s=1/4,z=-1"))
    mz, nz = z3.Ints("m n")
    log.add(mv.z3_prove(
        z3.Implies(z3.And(mz == 32, nz == 512),
                   z3.And(4 * mz * nz == 65536, 2 * mz * nz + 3 * mz + nz == 33376)),
        "Z3: custos 4MN=65536 e 2MN+3M+N=33376",
    ))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(mz == 32, nz == 512), 4 * mz * nz > 2 * mz * nz + 3 * mz + nz),
        "Z3: fusao reduz operacoes no lote 32x512",
    ))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(mz == 32), 2 * mz * 512 == 512 * (2 * mz)),
        "Z3: reducao dequantizacao = 512x",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
