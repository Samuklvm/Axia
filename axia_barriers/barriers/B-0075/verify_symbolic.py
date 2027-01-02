#!/usr/bin/env python3
"""B-0075 L2 — symbolic proof (SymPy + Z3)."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))

import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0075:L2_symbolic")
    W, L, cm = sp.symbols("W L cm", positive=True)
    Cb = W * cm
    Ca = L * cm
    r = W / L
    log.add(mv.sympy_equal(sp.simplify(Cb / Ca - W / L), 0, "C_base/C_Axia = W/L = r"))
    log.add(mv.sympy_equal(sp.simplify(Cb - Ca), (W - L) * cm, "economia = (W-L)*cm"))
    log.add(mv.sympy_equal(sp.simplify(Ca / W - cm / r), 0, "custo por escrita Axia = cm/r"))
    log.add(mv.sympy_equal(sp.simplify(Cb / W), cm, "custo por escrita baseline = cm"))
    vals = {W: 4096, L: 1024, cm: 120}
    Cb_v = sp.simplify(Cb.subs(vals))
    Ca_v = sp.simplify(Ca.subs(vals))
    log.add(mv.sympy_equal(Cb_v, 491520, "C_base = 491520"))
    log.add(mv.sympy_equal(Ca_v, 122880, "C_Axia = 122880"))
    log.add(mv.sympy_equal(sp.simplify(Cb_v / Ca_v), 4, "ganho 4x"))
    log.add(mv.sympy_equal(sp.simplify(Cb_v - Ca_v), 368640, "economia 368640"))
    log.add(mv.sympy_equal(sp.simplify(Cb_v / 4096), 120, "120 ciclos/escrita baseline"))
    log.add(mv.sympy_equal(sp.simplify(Ca_v / 4096), 30, "30 ciclos/escrita Axia"))
    log.add(mv.sympy_equal(sp.simplify(65536 / 64), 1024, "64 KiB / 64 B = 1024 linhas"))
    log.add(mv.sympy_equal(sp.simplify(4096 / 1024), 4, "4 escritas por linha"))
    log.add(mv.sympy_equal(sp.simplify(4096 - 1024), 3072, "3072 manutencoes evitadas"))
    wz, lz, cz = z3.Reals("w l c")
    log.add(mv.z3_prove(z3.Implies(z3.And(wz == 4 * lz, lz > 0, cz > 0), wz * cz == 4 * (lz * cz)), "Z3: W=4L => C_base = 4 C_Axia"))
    log.add(mv.z3_prove(z3.Implies(z3.And(wz > 0, lz > 0, cz > 0, wz >= lz), wz * cz >= lz * cz), "Z3: W>=L => C_base >= C_Axia"))
    log.add(mv.z3_prove(z3.And(z3.RealVal(4096) * z3.RealVal(120) == z3.RealVal(491520), z3.RealVal(1024) * z3.RealVal(120) == z3.RealVal(122880), z3.RealVal(491520) == z3.RealVal(4) * z3.RealVal(122880)), "Z3: contadores exatos"))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
