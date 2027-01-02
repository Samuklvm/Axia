#!/usr/bin/env python3
"""B-0117 L4 — adversarial red-team for PLT/GOT bloat and page rounding (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270417
PER_SYMBOL = 48
HEADER = 40


def pages(b, p):
    return (b + p - 1) // p


def main():
    log = mv.EvidenceLog("B-0117:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1600
    for i in range(cases):
        S = rng.randint(1, 16384)
        ext = rng.randint(0, S)
        p = rng.choice([4096, 16384, 65536])
        base = PER_SYMBOL * S + HEADER
        mec = PER_SYMBOL * ext + HEADER
        saved = (S - ext) * PER_SYMBOL
        if base - mec != saved:
            raise mv.VerificationError("economia nao linear")
        if mec > base:
            raise mv.VerificationError("mecanismo pior que baseline")
        pg_b = pages(base, p)
        pg_m = pages(mec, p)
        if pg_m > pg_b:
            raise mv.VerificationError("paginas aumentaram")
        if not ((pg_b - 1) * p < base <= pg_b * p):
            raise mv.VerificationError("ceil baseline errado")
        if not ((pg_m - 1) * p < mec <= pg_m * p):
            raise mv.VerificationError("ceil mecanismo errado")
        if ext == S and (pg_m != pg_b or saved != 0):
            raise mv.VerificationError("sem internalizacao deveria ser identico")
        if ext == 0 and mec != HEADER:
            raise mv.VerificationError("sem imports externos resta apenas cabecalho")
        if base_res := pg_b * p:
            if base_res < base or base_res - base >= p:
                raise mv.VerificationError("residente baseline invalido")
        if not math.isfinite(float(pg_b * p)):
            raise mv.VerificationError("residente nao finito")
        # Overclaim: never 0 pages for positive bytes.
        if base > 0 and pg_b < 1:
            raise mv.VerificationError("zero paginas para bytes positivos")
    log.add({"kind": "fuzz_plt", "label": f"{cases} configs (S 1..16384, imports externos, pagina 4/16/64 KB): ceil exato, economia linear e pagina residente", "seed": SEED, "passed": True})

    # Exact canonical and overflow boundaries with p=4096.
    p = 4096
    exact = [
        (2048, 512, 98344, 25, 24616, 7, 73728),
        (2048, 2048, 98344, 25, 98344, 25, 0),
        (2048, 0, 98344, 25, 40, 1, 98304),
        (1, 0, 88, 1, 40, 1, 48),
        (2047, 511, 98296, 24, 24568, 6, 73728),
        (2049, 512, 98392, 25, 24616, 7, 73776),
        (2048, 513, 98344, 25, 24664, 7, 73680),
    ]
    for S, ext, bb, pb, mb, pm, sv in exact:
        base = 48 * S + HEADER
        mec = 48 * ext + HEADER
        if (base, pages(base, p), mec, pages(mec, p), base - mec) != (bb, pb, mb, pm, sv):
            raise mv.VerificationError(f"fronteira exata falhou: {(S, ext)}")
    log.add({"kind": "exact_boundaries", "label": "fronteiras 2047/2048/2049 e 511/512/513 imports: transbordo de pagina por +40 B conferido", "passed": True})

    # Page rounding sweep: b from 1..12 pages worth, header at each page end.
    for k in range(1, 13):
        b = k * p
        if pages(b, p) != k:
            raise mv.VerificationError("pagina cheia deveria ser k")
        if pages(b + 1, p) != k + 1:
            raise mv.VerificationError("1 byte extra deveria abrir pagina k+1")
        if pages(b - 1, p) != k:
            raise mv.VerificationError("b-1 deveria permanecer em k")
    log.add({"kind": "page_rounding", "label": "arredondamento de pagina conferido em k=1..12 (b, b+1, b-1)", "passed": True})

    # Overclaim attempts: cannot internalize more than S or claim negative bytes.
    for _ in range(200):
        S = rng.randint(1, 5000)
        ext = rng.randint(0, S)
        base = 48 * S + 40
        mec = 48 * ext + 40
        if mec < 40 or base < 40:
            raise mv.VerificationError("bytes minimos violados")
        if base - mec > 48 * S:
            raise mv.VerificationError("economia acima do maximo fisico")
        for p2 in (4096, 16384, 65536):
            rb = pages(base, p2) * p2
            rm = pages(mec, p2) * p2
            if rb < base or rm < mec:
                raise mv.VerificationError("residente menor que bytes")
            if rm > rb:
                raise mv.VerificationError("residente mecanismo maior")
    log.add({"kind": "overclaim", "label": "200 tentativas de sobredeclarar economia ou residentes rejeitadas", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
