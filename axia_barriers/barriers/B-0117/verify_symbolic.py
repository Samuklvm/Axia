#!/usr/bin/env python3
"""B-0117 L2 — symbolic proof (SymPy + Z3) for PLT/GOT relocation bloat."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0117:L2_symbolic")
    S, S_ext = sp.symbols("S S_ext", positive=True, integer=True)
    c = 16 + 8 + 24
    h = 3 * 8 + 16
    log.add(mv.sympy_equal(c, 48, "PLT 16 + GOT 8 + RELA 24 = 48 B"))
    log.add(mv.sympy_equal(h, 40, "cabecalho PLT0 16 + GOT reservado 24 = 40 B"))
    B = lambda n: c * n + h
    P = lambda b: sp.ceiling(sp.Rational(b, 4096))
    log.add(mv.sympy_equal(B(S), 48 * S + 40, "B(S)=48S+40"))
    log.add(mv.sympy_equal(B(S) - B(S_ext), 48 * (S - S_ext), "economia linear = 48*(S-S')"))

    vals = {S: 2048, S_ext: 512}
    base = B(S).subs(vals)
    mec = B(S_ext).subs(vals)
    log.add(mv.sympy_equal(base, 98344, "baseline = 98344 B"))
    log.add(mv.sympy_equal(mec, 24616, "mecanismo = 24616 B"))
    log.add(mv.sympy_equal(base - mec, 73728, "economia = 73728 B = 1536*48"))
    log.add(mv.sympy_equal(base % 4096, 40, "sobra 40 B na 25a pagina"))
    log.add(mv.sympy_equal(mec % 4096, 40, "sobra 40 B na 7a pagina"))
    log.add(mv.sympy_equal(base, 24 * 4096 + 40, "98344 = 24 paginas + 40 B"))
    log.add(mv.sympy_equal(mec, 6 * 4096 + 40, "24616 = 6 paginas + 40 B"))

    pg_base = P(base)
    pg_mec = P(mec)
    log.add(mv.sympy_equal(pg_base, 25, "ceil(98344/4096) = 25 paginas"))
    log.add(mv.sympy_equal(pg_mec, 7, "ceil(24616/4096) = 7 paginas"))
    res_base = pg_base * 4096
    res_mec = pg_mec * 4096
    log.add(mv.sympy_equal(res_base, 102400, "residente baseline = 102400 B"))
    log.add(mv.sympy_equal(res_mec, 28672, "residente mecanismo = 28672 B"))
    r_bytes = sp.Rational(base, mec)
    r_pages = sp.Rational(res_base, res_mec)
    log.add(mv.sympy_equal(r_pages, sp.Rational(25, 7), "razao de paginas = 25/7"))
    log.add(mv.sympy_equal(r_bytes, sp.Rational(12293, 3077), "razao de bytes = 12293/3077"))
    log.add(mv.sympy_equal(sp.Rational(2048, 512), 4, "razao de simbolos = 4"))
    log.add(mv.sympy_positive(r_bytes - sp.Rational(399, 100), "razao bytes > 3.99"))
    log.add(mv.sympy_positive(4 - r_bytes, "razao bytes < 4"))
    log.add(mv.sympy_positive(r_pages - sp.Rational(357, 100), "razao paginas > 3.57"))
    log.add(mv.sympy_positive(sp.Rational(358, 100) - r_pages, "razao paginas < 3.58"))

    # Z3: page boundaries and overflow due to the 40 B header.
    log.add(mv.z3_prove(z3.And(24 * 4096 < 98344, 98344 <= 25 * 4096), "Z3: 98344 ocupa 25 paginas"))
    log.add(mv.z3_prove(z3.And(6 * 4096 < 24616, 24616 <= 7 * 4096), "Z3: 24616 ocupa 7 paginas"))
    log.add(mv.z3_prove(z3.Not(24 * 4096 >= 98344), "Z3: 24 paginas nao bastam para 98344 B"))
    log.add(mv.z3_prove(z3.Not(6 * 4096 >= 24616), "Z3: 6 paginas nao bastam para 24616 B"))
    log.add(mv.z3_prove(z3.RealVal(102400) / z3.RealVal(28672) == z3.RealVal(25) / 7,
                        "Z3: 102400/28672 = 25/7"))
    log.add(mv.z3_prove(z3.RealVal(98344) - z3.RealVal(24616) == z3.RealVal(1536) * 48,
                        "Z3: economia = 1536*48 = 73728"))
    # Z3: linear savings for any S >= S_ext.
    sz, ez = z3.Ints("sz ez")
    log.add(mv.z3_prove(
        z3.Implies(z3.And(sz >= ez, ez >= 0),
                   (48 * sz + 40) - (48 * ez + 40) == 48 * (sz - ez)),
        "Z3: B(S)-B(S') = 48*(S-S')",
    ))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(sz >= 1), 48 * sz + 40 > 0),
        "Z3: qualquer biblioteca com simbolos ocupa > 0 B",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
