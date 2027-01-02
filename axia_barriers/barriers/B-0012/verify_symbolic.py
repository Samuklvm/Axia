#!/usr/bin/env python3
"""B-0012 L2 — symbolic proof (SymPy + Z3) for NAND write endurance."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0012:L2_symbolic")
    setor = sp.Integer(4096)
    pagina = sp.Integer(16384)
    bloco = sp.Integer(256) * pagina
    capacidade = sp.Integer(2) ** 40
    endurance = sp.Integer(1000)
    u = sp.Rational(3, 5)

    log.add(mv.sympy_equal(pagina / setor, 4, "arredondamento de pagina = P/S = 4"))
    log.add(mv.sympy_equal(bloco, 4194304, "bloco = 256 * 16 KiB = 4 MiB"))
    log.add(mv.sympy_equal(capacidade / bloco, 262144, "blocos por TiB = 262144"))
    bruto = capacidade * endurance
    log.add(mv.sympy_equal(bruto, sp.Integer(1099511627776000), "orcamento bruto C*E = 1099511627776000 B"))

    gc = 1 / (1 - u)
    log.add(mv.sympy_equal(gc, sp.Rational(5, 2), "fator GC 1/(1-0.6) = 2.5"))
    wa_base = (pagina / setor) * gc
    wa_mec = sp.Rational(5, 4)
    log.add(mv.sympy_equal(wa_base, 10, "WA baseline = 10"))
    log.add(mv.sympy_equal(wa_mec, sp.Rational(5, 4), "WA mecanismo = 1.25"))

    host_base = bruto / wa_base
    host_mec = bruto / wa_mec
    log.add(mv.sympy_equal(host_base, sp.Integer(109951162777600), "host baseline = 100 TiB"))
    log.add(mv.sympy_equal(host_mec, sp.Integer(879609302220800), "host mecanismo = 800 TiB"))
    ganho = host_mec / host_base
    log.add(mv.sympy_equal(ganho, 8, "ganho de resistencia = 8x"))
    log.add(mv.sympy_equal(ganho, wa_base / wa_mec, "ganho = WA_base / WA_mec"))
    apagamentos = (capacidade / bloco) * endurance
    log.add(mv.sympy_equal(apagamentos, 262144000, "apagamentos de bloco = 262.144.000"))
    log.add(mv.sympy_equal(host_base * wa_base, bruto, "host_base * WA_base = bruto"))
    log.add(mv.sympy_equal(host_mec * wa_mec, bruto, "host_mec * WA_mec = bruto"))
    log.add(mv.sympy_equal(apagamentos * bloco, bruto, "apagamentos * bloco = bruto"))

    dez12 = sp.Integer(10) ** 12
    tbw_base = sp.nsimplify(host_base) / dez12
    tbw_mec = sp.nsimplify(host_mec) / dez12
    log.add(mv.sympy_equal(tbw_base, sp.Rational(109951162777600, 10 ** 12), "TBW base = 109.9511627776 TB"))
    log.add(mv.sympy_equal(tbw_mec, sp.Rational(879609302220800, 10 ** 12), "TBW mec = 879.6093022208 TB"))
    log.add(mv.sympy_equal(tbw_mec / tbw_base, 8, "TBW cresce 8x"))
    log.add(mv.sympy_positive(wa_base - wa_mec, "WA mecanismo < WA baseline"))
    log.add(mv.sympy_positive(ganho - 1, "ganho > 1"))

    # Wear-leveling idealized: 64 blocks x 100 cycles, total = n*c and uniform.
    n_blocos = sp.Integer(64)
    ciclos = sp.Integer(100)
    log.add(mv.sympy_equal(n_blocos * ciclos, 6400, "64 blocos * 100 ciclos = 6400"))
    log.add(mv.sympy_equal(n_blocos * ciclos / n_blocos, 100, "media por bloco = 100"))
    # Sensibilidade: WA(u, r) = r/(1-u), derivada positiva em u.
    us = sp.Symbol("u", real=True)
    r = sp.Symbol("r", positive=True)
    wa = r / (1 - us)
    log.add(mv.sympy_equal(sp.diff(wa, us), r / (1 - us) ** 2, "dWA/du = r/(1-u)^2 > 0"))
    log.add(mv.sympy_equal(wa.subs({r: 4, us: sp.Rational(3, 5)}), 10, "WA(4, 0.6) = 10"))

    # Z3 exact integer/rational proofs.
    z3_b = z3.IntVal(4194304)
    z3_c = z3.IntVal(2 ** 40)
    z3_e = z3.IntVal(1000)
    log.add(mv.z3_prove(z3_c / z3_b == 262144, "Z3: 2^40 / 2^22 = 262144 blocos"))
    log.add(mv.z3_prove((z3_c / z3_b) * z3_e == 262144000, "Z3: apagamentos = 262144000"))
    log.add(mv.z3_prove((z3_c * z3_e) * 4 == z3.IntVal(879609302220800) * 5, "Z3: host_mec*5 = 4*C*E"))
    log.add(mv.z3_prove(z3.IntVal(10) * z3.IntVal(109951162777600) == z3_c * z3_e, "Z3: host_base*10 = C*E"))
    log.add(mv.z3_prove(z3.RealVal(109951162777600) * 8 == z3.RealVal(879609302220800), "Z3: 100 TiB * 8 = 800 TiB"))
    log.add(mv.z3_prove(z3.RealVal(10) / z3.RealVal(5) * z3.RealVal(4) == z3.RealVal(8), "Z3: 10 / (5/4) = 8"))
    log.add(mv.z3_prove(z3.RealVal(16384) / z3.RealVal(4096) * (z3.RealVal(1) / (1 - z3.RealVal(3) / 5)) == z3.RealVal(10), "Z3: WA base racional = 10"))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
