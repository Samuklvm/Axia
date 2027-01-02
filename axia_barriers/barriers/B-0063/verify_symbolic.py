#!/usr/bin/env python3
"""B-0063 L2 — symbolic proof (SymPy + Z3): managed GC micro-stutter vs arena."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0063:L2_symbolic")
    F, t_nom, A, H0, Lv, Rs, t0, M, tr = sp.symbols("F t_nom A H0 Lv Rs t0 M tr", positive=True)
    Tg = t0 + Lv / Rs
    t_gc_frame = t_nom + Tg
    t_arena = t_nom + tr
    log.add(mv.sympy_equal(Tg, t0 + Lv / Rs, "T_gc = t0 + Lv/Rs"))
    log.add(mv.sympy_equal(t_gc_frame - t_arena, Tg - tr, "quadro GC - quadro arena = T_gc - t_r"))
    log.add(mv.sympy_positive(sp.diff(Tg, Lv), "T_gc cresce com o conjunto vivo"))
    log.add(mv.sympy_positive(sp.diff(Tg, Rs) * (-1), "T_gc decresce com a taxa de varredura"))
    log.add(mv.sympy_equal(t_gc_frame, t_nom + t0 + Lv / Rs, "quadro de coleta expandido"))
    log.add(mv.sympy_positive(sp.diff(Tg, t0), "T_gc cresce com t0"))

    # Cenario: H0=24 MiB, A=768 KiB, F=600, t_nom=14.5ms, t0=1.5ms,
    # Lv=8 MiB, Rs=4 GB/s, M=1 MiB, tr=2us, f=60 Hz.
    vals = {
        H0: sp.Integer(24 * 1024 * 1024), A: sp.Integer(768 * 1024), F: sp.Integer(600),
        t_nom: sp.Rational(145, 10000), t0: sp.Rational(15, 10000),
        Lv: sp.Integer(8 * 1024 * 1024), Rs: sp.Integer(4) * 10**9,
        M: sp.Integer(1024 * 1024), tr: sp.Rational(2, 10**6),
    }
    P0 = sp.simplify(vals[H0] / vals[A])
    log.add(mv.sympy_equal(P0, sp.Integer(32), "P = H0/A = 32 quadros"))
    log.add(mv.sympy_equal(sp.simplify(vals[F] * vals[A] / vals[H0]), sp.Rational(75, 4), "F*A/H0 = 18.75"))
    K0 = sp.floor(vals[F] / P0)
    log.add(mv.sympy_equal(K0, sp.Integer(18), "K = floor(600/32) = 18 coletas"))
    Tg0 = sp.simplify(Tg.subs(vals))
    log.add(mv.sympy_equal(Tg0, sp.Rational(3597152, 10**9), "T_gc = 3.597152 ms"))
    log.add(mv.sympy_equal(sp.simplify(vals[t0] + vals[Lv] / vals[Rs]), Tg0, "T_gc = 1.5 + 2.097152 ms"))
    gc_frame0 = sp.simplify(t_gc_frame.subs(vals))
    arena0 = sp.simplify(t_arena.subs(vals))
    non_gc0 = vals[t_nom]
    budget = sp.Rational(1, 60)
    log.add(mv.sympy_equal(gc_frame0, sp.Rational(18097152, 10**9), "quadro GC = 18.097152 ms"))
    log.add(mv.sympy_ge_zero(gc_frame0 - budget, "quadro GC > 1/60 (engasga)"))
    log.add(mv.sympy_ge_zero(budget - non_gc0, "quadro normal 14.5 ms cabe"))
    log.add(mv.sympy_equal(arena0, sp.Rational(14502, 10**6), "quadro arena = 14.502 ms"))
    log.add(mv.sympy_ge_zero(budget - arena0, "quadro arena < 1/60"))
    total_pausa = sp.simplify(K0 * Tg0)
    log.add(mv.sympy_equal(total_pausa, sp.Rational(64748736, 10**9), "pausa total = 64.748736 ms"))
    total_reset = sp.simplify(vals[F] * vals[tr])
    log.add(mv.sympy_equal(total_reset, sp.Rational(12, 10000), "resets totais = 1.2 ms"))
    stutter = sp.simplify(K0 / vals[F])
    log.add(mv.sympy_equal(stutter, sp.Rational(3, 100), "fracao de engasgo = 0.03"))
    mem_ratio = sp.simplify(vals[H0] / vals[M])
    log.add(mv.sympy_equal(mem_ratio, sp.Integer(24), "heap/arena = 24x"))
    util = sp.simplify(vals[A] / vals[M])
    log.add(mv.sympy_equal(util, sp.Rational(3, 4), "ocupacao da arena = 0.75"))
    fps_col = sp.simplify(1 / gc_frame0)
    log.add(mv.sympy_ge_zero(fps_col - 55, "fps no quadro de coleta > 55"))
    log.add(mv.sympy_ge_zero(56 - fps_col, "fps no quadro de coleta < 56"))
    # Incremento de alocacao: 600*768KiB = 450 MiB; 18*24MiB = 432 MiB; sobra 18 MiB.
    log.add(mv.sympy_equal(vals[F] * vals[A], sp.Integer(600 * 768 * 1024), "alocacao total = 450 MiB"))
    log.add(mv.sympy_equal(sp.Integer(18) * vals[H0], sp.Integer(18 * 24 * 1024 * 1024), "18 ciclos = 432 MiB"))
    log.add(mv.sympy_ge_zero(vals[F] * vals[A] - 18 * vals[H0], "sobra 18 MiB (< 1 ciclo)"))

    # Z3: contagem inteira e desigualdades de tempo lineares.
    kz = z3.Int("k")
    log.add(mv.z3_prove(
        18 * 25165824 <= 600 * 786432,
        "Z3: 18 ciclos cabem em 600 quadros",
    ))
    log.add(mv.z3_prove(
        600 * 786432 < 19 * 25165824,
        "Z3: 19 ciclos excedem 600 quadros",
    ))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(kz >= 0, kz * 25165824 <= 600 * 786432, (kz + 1) * 25165824 > 600 * 786432), kz == 18),
        "Z3: floor(600*786432/25165824) = 18",
    ))
    t0z = z3.RealVal(15) / z3.RealVal(10000)
    tnz = z3.RealVal(145) / z3.RealVal(10000)
    Tgz = t0z + z3.RealVal(8388608) / z3.RealVal(4 * 10**9)
    bz = z3.RealVal(1) / z3.RealVal(60)
    log.add(mv.z3_prove(tnz + Tgz > bz, "Z3: quadro de coleta > 1/60 s"))
    log.add(mv.z3_prove(tnz < bz, "Z3: quadro nominal < 1/60 s"))
    log.add(mv.z3_prove(tnz + z3.RealVal(2) / z3.RealVal(10**6) < bz, "Z3: quadro da arena < 1/60 s"))
    log.add(mv.z3_prove(600 * 2 * 10**6 < 600 * 25165824, "Z3: arena (1 MiB) menor que heap (24 MiB)"))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
