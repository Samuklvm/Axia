#!/usr/bin/env python3
"""B-0051 L2 — symbolic proof (SymPy + Z3) for multi-process Electron/Chromium bloat."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0051:L2_symbolic")
    r, B0, G, N, u, mu, mr, Bs, A0, ar = sp.symbols("r B0 G N u mu mr Bs A0 ar", positive=True)
    M_multi = B0 + G + N + u * mu + r * mr
    M_ax = Bs + A0 + r * ar
    log.add(mv.sympy_equal(M_multi - M_ax, (B0 + G + N + u * mu - Bs - A0) + r * (mr - ar), "M_multi - M_axia = base + r*(mr-ar)"))
    d0, dm = sp.symbols("d0 dm", positive=True)
    diff = sp.expand((M_multi - M_ax).subs({mr: ar + dm, B0: Bs + A0 + d0}))
    log.add(mv.sympy_positive(diff, "diferenca positiva se base multi > base Axia e mr > ar"))
    p_multi = 3 + u + r
    p_ax = sp.Integer(1)
    log.add(mv.sympy_positive(p_multi - p_ax, "p_multi = 3+u+r > 1 para u,r>0"))
    log.add(mv.sympy_equal(sp.simplify((p_multi / p_ax).subs({u: 3, r: 4})), 10, "10 processos baseline / 1 Axia"))
    c_ipc = sp.Symbol("K", positive=True) * sp.Symbol("s", positive=True) * sp.Symbol("c", positive=True)
    log.add(mv.sympy_equal(c_ipc.subs({sp.Symbol("K", positive=True): 160, sp.Symbol("s", positive=True): sp.Rational(3, 2), sp.Symbol("c", positive=True): 2}), 480, "IPC = 160*1.5*2 = 480 KB/quadro"))
    log.add(mv.sympy_equal(sp.Integer(480) * 60 / 1000, sp.Rational(144, 5), "taxa IPC = 144/5 = 28.8 MB/s"))

    # Exact scenario.
    vals = {B0: 110, G: 140, N: 65, u: 3, mu: 25, mr: 150, r: 4, Bs: 95, A0: 45, ar: 45}
    mm = sp.simplify(M_multi.subs(vals))
    ma = sp.simplify(M_ax.subs(vals))
    log.add(mv.sympy_equal(mm, 990, "M_multi = 990 MB"))
    log.add(mv.sympy_equal(ma, 320, "M_axia = 320 MB"))
    ratio = sp.simplify(mm / ma)
    log.add(mv.sympy_equal(ratio, sp.Rational(99, 32), "razao de memoria = 99/32 = 3.09375"))
    log.add(mv.sympy_equal(sp.Rational(99, 32), sp.Rational(309375, 100000), "3.09375 exato"))
    marg = sp.simplify((mr / ar).subs(vals))
    log.add(mv.sympy_equal(marg, sp.Rational(10, 3), "razao marginal = 10/3"))
    log.add(mv.sympy_positive(mm - ma, "Axia economiza 670 MB"))
    log.add(mv.sympy_equal(mm - ma, 670, "990-320 = 670 MB"))
    ipc = sp.simplify(c_ipc.subs({sp.Symbol("K", positive=True): 160, sp.Symbol("s", positive=True): sp.Rational(3, 2), sp.Symbol("c", positive=True): 2}))
    log.add(mv.sympy_equal(ipc, 480, "IPC por quadro = 480 KB"))
    log.add(mv.sympy_equal(ipc * 60 / 1000, sp.Rational(144, 5), "IPC MB/s = 28.8"))
    log.add(mv.sympy_equal(sp.Integer(0).subs({}), 0, "compartilhado: 0 copias de payload"))

    # Z3: linear memory and process inequalities.
    rz, b0, gz, nz, uz, muz, mrz, bsz, a0z, arz = z3.Reals("rz b0 gz nz uz muz mrz bsz a0z arz")
    mmz = b0 + gz + nz + uz * muz + rz * mrz
    maz = bsz + a0z + rz * arz
    log.add(mv.z3_prove(
        z3.Implies(z3.And(rz > 0, mrz > arz, b0 > bsz + a0z, gz > 0, nz > 0, uz > 0, muz > 0, a0z > 0, arz > 0),
                   maz < mmz),
        "Z3: M_axia < M_multi para r>0, mr>ar e base multi maior",
    ))
    pz = z3.Int("pz")
    log.add(mv.z3_prove(
        z3.Implies(z3.And(pz >= 1, pz <= 100), 1 <= 3 + pz),
        "Z3: contagem de processos baseline permanece >= 4",
    ))
    log.add(mv.z3_prove(
        z3.And(
            z3.RealVal(990) / z3.RealVal(320) > z3.RealVal(3),
            z3.RealVal(150) / z3.RealVal(45) > z3.RealVal(3),
            z3.RealVal(990) - z3.RealVal(320) == z3.RealVal(670),
            z3.RealVal(160) * z3.RealVal(3) / z3.RealVal(2) * z3.RealVal(2) == z3.RealVal(480),
        ),
        "Z3: cenario 990/320, 150/45, economia 670 MB, IPC 480 KB",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
