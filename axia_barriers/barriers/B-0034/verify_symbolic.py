#!/usr/bin/env python3
"""B-0034 L2 — symbolic proof of 4 KiB sector amplification and packed layout."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0034:L2_symbolic")
    S, b, N = sp.symbols("S b N", positive=True)
    payload = N * b
    lidos_esp = N * S
    amp = lidos_esp / payload
    setores_emp = sp.ceiling(payload / S)
    lidos_emp = setores_emp * S
    amp_emp = lidos_emp / payload

    log.add(mv.sympy_equal(sp.simplify(amp - S / b), 0, "A_esparso = (N*S)/(N*b) = S/b"))
    log.add(mv.sympy_equal(sp.simplify(lidos_emp - setores_emp * S), 0, "bytes empacotados = ceil(Nb/S)*S"))
    delta = sp.Symbol("delta", positive=True)
    log.add(mv.sympy_positive(sp.simplify((amp - 1).subs(S, b + delta)), "A_esparso >= 1 para S = b + delta"))
    log.add(mv.sympy_positive(sp.diff(amp, S), "dA/dS = 1/b > 0"))
    log.add(mv.sympy_equal(sp.simplify(amp / (S / b)), 1, "razao A/A = 1"))

    # Cena do teste.
    sc = {S: 4096, b: 2, N: 4096}
    log.add(mv.sympy_equal(payload.subs(sc), 8192, "payload 8192 B"))
    log.add(mv.sympy_equal(lidos_esp.subs(sc), 16777216, "16 MiB lidos no esparso"))
    log.add(mv.sympy_equal(amp.subs(sc), 2048, "amplificacao 2048x"))
    log.add(mv.sympy_equal(setores_emp.subs(sc), 2, "2 setores empacotados"))
    log.add(mv.sympy_equal(lidos_emp.subs(sc), 8192, "8192 B lidos no empacotado"))
    log.add(mv.sympy_equal(amp_emp.subs(sc), 1, "amplificacao 1x"))
    log.add(mv.sympy_equal(amp.subs(sc) / amp_emp.subs(sc), 2048, "ganho 2048x"))

    # Cena do mecanismo.
    mc = {S: 4096, b: 2, N: 2048}
    log.add(mv.sympy_equal(payload.subs(mc), 4096, "mecanismo payload 4096 B"))
    log.add(mv.sympy_equal(lidos_esp.subs(mc), 8388608, "mecanismo esparso 8 MiB"))
    log.add(mv.sympy_equal(setores_emp.subs(mc), 1, "mecanismo 1 setor"))
    log.add(mv.sympy_equal(lidos_emp.subs(mc), 4096, "mecanismo 4 KiB"))
    log.add(mv.sympy_equal(amp.subs(mc), 2048, "mecanismo amplificacao esparsa 2048x"))
    log.add(mv.sympy_equal(amp_emp.subs(mc), 1, "mecanismo amplificacao compacta 1x"))
    log.add(mv.sympy_equal(lidos_esp.subs(mc) / lidos_emp.subs(mc), 2048, "mecanismo reducao 2048x"))

    # Fronteira: quando U = k*S, o bloco empacotado tem k setores e A = 1.
    k = sp.Symbol("k", positive=True, integer=True)
    log.add(mv.sympy_equal((k * S) / (k * S), 1, "bloco alinhado k setores tem A=1"))
    log.add(mv.sympy_equal(sp.ceiling(k * S / S), k, "ceil(kS/S) = k"))

    # Z3: 4096-setor esparso le 2048x o payload de 2 B por peso.
    Nz, iz = z3.Ints("Nz iz")
    log.add(mv.z3_prove(
        z3.Implies(Nz >= 1, 4096 * Nz == 2048 * (2 * Nz)),
        "Z3: 4096*N = 2048*(2*N) => A=2048x",
    ))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(Nz >= 1, iz >= 0, iz < Nz), (iz * 4096) / 4096 == iz),
        "Z3: offset i*4096 cai no setor i (setores distintos)",
    ))
    log.add(mv.z3_prove(
        z3.Implies(Nz >= 1, 4096 * Nz >= 2 * Nz),
        "Z3: bytes lidos >= payload para todo N>=1",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
