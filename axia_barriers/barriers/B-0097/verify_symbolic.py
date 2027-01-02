#!/usr/bin/env python3
"""B-0097 L2 - symbolic proof (SymPy + Z3) for FUSE/OverlayFS context switches."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0097:L2_symbolic")
    N, F, q, b, tcs, Bw, tov, Lov, tovc = sp.symbols(
        "N F q b tcs Bw tov Lov tovc", positive=True)
    t_base = 2 * N * tcs + N * b / Bw + N * tov
    batches = sp.ceiling(N / Lov)
    t_mech = 2 * batches * tcs + N * tovc

    log.add(mv.sympy_equal(F * q * (2 * tcs + b / Bw + tov), t_base.subs(N, F * q),
                           "N = F*q no custo por operacao"))
    log.add(mv.sympy_equal(t_base / N - (2 * tcs + b / Bw + tov), 0, "custo por operacao baseline"))
    log.add(mv.sympy_positive(sp.diff(t_base, N), "T_base cresce com N"))
    log.add(mv.sympy_equal(sp.diff(t_base, b) - N / Bw, 0, "dT_base/db = N/Bw"))
    log.add(mv.sympy_equal(2 * N * tcs / t_base + (N * b / Bw) / t_base + (N * tov) / t_base, 1,
                           "decomposicao aditiva do baseline"))
    # Scenario exact rationals (microseconds -> seconds).
    vals = {F: sp.Integer(100000), q: sp.Integer(4), b: sp.Integer(4096),
            tcs: sp.Rational(3, 10**6), Bw: sp.Integer(10) * 10**9,
            tov: sp.Rational(15, 10**7), Lov: sp.Integer(64), tovc: sp.Rational(5, 10**8)}
    N_sc = sp.simplify((F * q).subs(vals))
    tcs_sc = sp.simplify((2 * N * tcs).subs(N, N_sc).subs(vals))
    copy_sc = sp.simplify((N * b / Bw).subs(N, N_sc).subs(vals))
    ovl_sc = sp.simplify((N * tov).subs(N, N_sc).subs(vals))
    base_sc = sp.simplify(t_base.subs(N, N_sc).subs(vals))
    batches_sc = sp.simplify(batches.subs(N, N_sc).subs(vals))
    sw_mech = sp.simplify((2 * batches).subs(N, N_sc).subs(vals))
    mech_sc = sp.simplify(t_mech.subs(N, N_sc).subs(vals))
    speed_sc = sp.simplify(base_sc / mech_sc)
    fps0 = sp.simplify((F / t_base).subs(N, N_sc).subs(vals))
    fps1 = sp.simplify((F / t_mech).subs(N, N_sc).subs(vals))
    ratio_sw = sp.simplify((2 * N / sw_mech).subs(N, N_sc))

    log.add(mv.sympy_equal(N_sc, 400000, "N = 400.000 operacoes"))
    log.add(mv.sympy_equal(tcs_sc, sp.Rational(12, 5), "trocas = 2,4 s"))
    log.add(mv.sympy_equal(copy_sc, sp.Rational(1024, 6250), "copia = 0,16384 s"))
    log.add(mv.sympy_equal(ovl_sc, sp.Rational(3, 5), "overlay = 0,6 s"))
    log.add(mv.sympy_equal(base_sc, sp.Rational(9887, 3125), "T_base = 3,16384 s"))
    log.add(mv.sympy_equal(batches_sc, 6250, "6250 lotes de 64"))
    log.add(mv.sympy_equal(sw_mech, 12500, "12.500 trocas no mecanismo"))
    log.add(mv.sympy_equal(ratio_sw, 64, "reducao de 64x nas trocas"))
    log.add(mv.sympy_equal(mech_sc, sp.Rational(23, 400), "T_mec = 0,0575 s"))
    log.add(mv.sympy_ge_zero(speed_sc - 55, "ganho >= 55"))
    log.add(mv.sympy_positive(sp.Rational(551, 10) - speed_sc, "ganho < 55,1"))
    log.add(mv.sympy_equal(2 * N_sc * sp.Rational(3, 10**6) + copy_sc + ovl_sc, base_sc, "soma baseline"))
    log.add(mv.sympy_positive(base_sc - mech_sc, "ganho positivo"))
    log.add(mv.sympy_positive(fps1 - fps0, "mecanismo entrega mais arquivos/s"))
    # Z3: ceil batch bounds for L=64 (linear integer arithmetic).
    n, nb = z3.Ints("n nb")
    log.add(mv.z3_prove(
        z3.Implies(z3.And(n >= 1, nb >= 0, (nb - 1) * 64 < n, n <= nb * 64), nb <= n),
        "Z3: ceil(n/64) <= n para n>=1"))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(n >= 1, n == 400000, nb == 6250),
                   z3.And((nb - 1) * 64 < n, n <= nb * 64, 64 * nb == n)),
        "Z3: 400.000 ops = 6250 lotes exatos"))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(n >= 1, nb >= 1, (nb - 1) * 64 < n, n <= nb * 64),
                   nb * 2 <= n * 2),
        "Z3: trocas em lote nunca excedem baseline"))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(n >= 1, n <= 64, nb >= 1, (nb - 1) * 64 < n, n <= nb * 64),
                   nb == 1),
        "Z3: n<=64 cabe em 1 lote"))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
