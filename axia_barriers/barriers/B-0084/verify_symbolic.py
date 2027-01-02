#!/usr/bin/env python3
"""B-0084 L2 - symbolic proof (SymPy + Z3) for USB BOT/UASP encapsulation tax."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0084:L2_symbolic")
    s, R, turn, Q = sp.symbols("s R turn Q", positive=True)
    TB = (s + 44) / R + turn
    TU = (s + 48) / R + turn / Q
    TU1 = TU.subs(Q, 1)
    log.add(mv.sympy_equal(sp.simplify(TU1 - TB), 4 / R, "T_UASP(1) - T_BOT = 4/R > 0 (UASP tem 4 B de encapsulamento a mais)"))
    log.add(mv.sympy_positive(4 / R, "UASP em Q=1 e estritamente mais lento que BOT"))
    log.add(mv.sympy_equal(sp.simplify(sp.diff(TU, Q) + turn / Q**2), 0, "d T_UASP/dQ = -turn/Q^2 < 0"))
    log.add(mv.sympy_positive(-sp.diff(TU, Q), "T_UASP decresce com a profundidade da fila Q"))
    lim = sp.limit(TU, Q, sp.oo)
    log.add(mv.sympy_equal(sp.simplify(lim - (s + 48) / R), 0, "limite Q->oo: T_UASP -> (s+48)/R"))
    log.add(mv.sympy_equal(sp.simplify(TB - (s + 44) / R - turn), 0, "T_BOT = (s+44)/R + turn"))
    log.add(mv.sympy_equal(sp.simplify(s / TB - s * R / (s + 44 + R * turn)), 0, "B_eff BOT = s*R/(s+44+R*turn)"))
    gain = TB / TU
    log.add(mv.sympy_equal(sp.simplify(gain - ((s + 44) * Q + R * turn * Q) / ((s + 48) * Q + R * turn)), 0,
                           "ganho(Q) = ((s+44)Q + R*turn*Q)/((s+48)Q + R*turn)"))
    log.add(mv.sympy_positive(sp.diff(gain, Q), "ganho cresce estritamente com Q"))
    log.add(mv.sympy_equal(sp.simplify(s / (TB * R) - s / (s + 44 + R * turn)), 0, "eficiencia de fio BOT = s/(s+44+R*turn)"))
    log.add(mv.sympy_equal(sp.simplify(s / (TU * R) - s * Q / ((s + 48) * Q + R * turn)), 0, "eficiencia de fio UASP = sQ/((s+48)Q+R*turn)"))

    # Exact scenario.
    sv, Rv, turnv = sp.Integer(4096), sp.Integer(400000000), sp.Rational(25, 10**6)
    TBv = sp.simplify(TB.subs({s: sv, R: Rv, turn: turnv}))
    TU32 = sp.simplify(TU.subs({s: sv, R: Rv, turn: turnv, Q: 32}))
    TU1v = sp.simplify(TU1.subs({s: sv, R: Rv, turn: turnv}))
    log.add(mv.sympy_equal(TBv, sp.Rational(3535, 10**8), "T_BOT = 35.35 us"))
    log.add(mv.sympy_equal(TU32, sp.Rational(1114125, 10**11), "T_UASP(32) = 11.14125 us"))
    log.add(mv.sympy_equal(TU1v, sp.Rational(3536, 10**8), "T_UASP(1) = 35.36 us"))
    log.add(mv.sympy_equal(sp.simplify(TU1v - TBv), sp.Rational(1, 10**8), "diferenca Q=1 = 10 ns = 4/R"))
    gainv = sp.simplify(TBv / TU32)
    log.add(mv.sympy_equal(gainv, sp.Rational(28280, 8913), "ganho(32) = 28280/8913 = 3.1728935..."))
    log.add(mv.sympy_positive(gainv - 3, "ganho(32) > 3"))
    log.add(mv.sympy_positive(4 - gainv, "ganho(32) < 4"))
    ef_bot_v = sp.simplify(sv / (TBv * Rv))
    ef_uasp_v = sp.simplify(sv / (TU32 * Rv))
    log.add(mv.sympy_equal(ef_bot_v, sp.Rational(1024, 3535), "eficiencia BOT = 1024/3535 = 0.2896747"))
    log.add(mv.sympy_equal(ef_uasp_v, sp.Rational(8192, 8913), "eficiencia UASP = 8192/8913 = 0.9191069"))
    log.add(mv.sympy_positive(ef_uasp_v - ef_bot_v, "UASP tem eficiencia de fio maior apesar dos 4 B extras"))
    log.add(mv.sympy_equal(sp.simplify(sv / TBv), sp.Rational(4096 * 10**8, 3535), "B_eff BOT = 4096e8/3535 bytes/s"))
    log.add(mv.sympy_equal(sp.simplify(sv / TU32), sp.Rational(4096 * 10**11, 1114125), "B_eff UASP = 4096e11/1114125 bytes/s"))
    log.add(mv.sympy_equal(32 * sv, 131072, "32 comandos de 4 KiB em voo = 131072 B"))

    # Z3 proofs.
    sz, Rz, tz, Qz = z3.Reals("sz Rz tz Qz")
    Tbz = (sz + 44) / Rz + tz
    Tuz = (sz + 48) / Rz + tz / Qz
    TR = z3.Real("TR")
    log.add(mv.z3_prove(
        z3.Implies(z3.And(sz > 0, Qz > 1, TR > 0, TR * (Qz - 1) > 4 * Qz),
                   ((sz + 44) * Qz + TR * Qz) > ((sz + 48) * Qz + TR)),
        "Z3: quando turn*R*(Q-1) > 4Q, T_UASP(Q) < T_BOT (pipeline supera os 4 B extras)",
    ))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(sz > 0, Rz > 0, tz > 0), (sz + 48) / Rz + tz > (sz + 44) / Rz + tz),
        "Z3: T_UASP(1) > T_BOT (4/R > 0)",
    ))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(sz > 0, Rz > 0, tz > 0, Qz > 0), z3.And(sz / Tbz < Rz, sz / Tuz < Rz)),
        "Z3: banda efetiva sempre < R (protocolo consome fio)",
    ))
    q = z3.Int("q")
    log.add(mv.z3_prove(
        z3.Implies(q >= 1, z3.And(28280 > 3 * 8913, 28280 < 4 * 8913, 14140 * 2 == 28280, 4456 * 2 + 1 == 8913)),
        "Z3: cena inteira: 14140/4456.5 = 28280/8913 em (3,4)",
    ))
    log.add(mv.z3_prove(
        z3.And(4096 + 31 + 13 == 4140, 4096 + 32 + 16 == 4144, 4144 - 4140 == 4),
        "Z3: encapsulamento BOT 44 B vs UASP 48 B (diferenca 4 B)",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
