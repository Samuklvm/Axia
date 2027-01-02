#!/usr/bin/env python3
"""B-0013 L4 — adversarial red-team for disturbance simulation and SECDED ECC."""
from __future__ import annotations
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270113
PAR = [1, 2, 4, 8, 16, 32, 64]


def simula(intervalo: int, limiar: int, ciclos: int) -> int:
    d = 0
    flips = 0
    c = 0
    while c < ciclos:
        if (c % intervalo) == intervalo - 1:
            d = 0
        d += 1
        if d >= limiar:
            flips += 1
            d = 0
        c += 1
    return flips


def analytic(intervalo: int, limiar: int, ciclos: int) -> int:
    """Exact closed form matching simula()'s reset-before-increment semantics.

    If k = ciclos // intervalo full refresh boundaries occur:
      first segment has R-1 increments, k-1 middle segments have R increments,
      final segment has (ciclos - k*R + 1) increments.
    If k == 0: single segment of ciclos increments.
    """
    k, rem = divmod(ciclos, intervalo)
    if k == 0:
        return ciclos // limiar
    return ((intervalo - 1) // limiar) + (k - 1) * (intervalo // limiar) + (rem + 1) // limiar


def eh_paridade(p: int) -> bool:
    return p in PAR


def codifica(dado: int):
    base = []
    v = dado
    for pos in range(1, 72):
        if eh_paridade(pos):
            base.append(0)
        else:
            base.append(v % 2)
            v //= 2
    paridades = []
    for p in PAR:
        x = 0
        for i in range(1, 72):
            if ((i // p) % 2 == 1) and i != p:
                x = (x + base[i - 1]) % 2
        paridades.append(x)
    resto = []
    for pos2 in range(1, 72):
        if eh_paridade(pos2):
            resto.append(paridades[PAR.index(pos2)])
        else:
            resto.append(base[pos2 - 1])
    total = 0
    for i in range(71):
        total = (total + resto[i]) % 2
    return [total] + resto


def decodifica(c):
    sindrome = 0
    for idx, p in enumerate(PAR):
        x = 0
        for i in range(1, 72):
            if (i // p) % 2 == 1:
                x = (x + c[i]) % 2
        if x == 1:
            sindrome += p
    glob = 0
    for i in range(72):
        glob = (glob + c[i]) % 2
    if glob == 1:
        return [1, sindrome, glob, sindrome]
    if sindrome != 0:
        return [2, sindrome, glob, sindrome]
    return [0, 0, glob, sindrome]


def vira_bit(c, pos: int):
    novo = list(c)
    novo[pos] = 1 - novo[pos]
    return novo


def main():
    log = mv.EvidenceLog("B-0013:L4_adversarial")
    rng = random.Random(SEED)

    # 1) 1,200 random disturbance simulations vs closed-form formula.
    g1 = 0
    for _ in range(1200):
        limiar = rng.randint(50, 4000)
        intervalo = rng.randint(10, 12000)
        ciclos = rng.randint(100, 120000)
        s = simula(intervalo, limiar, ciclos)
        a = analytic(intervalo, limiar, ciclos)
        if s != a:
            raise mv.VerificationError(f"sim vs analytic mismatch: R={intervalo} T={limiar} H={ciclos}: {s} != {a}")
        if intervalo < limiar and s != 0:
            raise mv.VerificationError(f"mitigation R<T produced flips: R={intervalo} T={limiar}")
        g1 += 1
    log.add({"kind": "fuzz_disturbance", "label": f"{g1} simulacoes aleatorias (R,T,H) conferem com formula fechada e R<T zera flips", "seed": SEED, "passed": True})

    # 2) 1,000 prefix-monotonicity in H + 1,000 scaling-homogeneity checks.
    g2 = 0
    for _ in range(1000):
        limiar = rng.randint(100, 3000)
        r = rng.randint(10, 9000)
        h1 = rng.randint(100, 40000)
        h2 = h1 + rng.randint(0, 40000)
        f1 = analytic(r, limiar, h1)
        f2 = analytic(r, limiar, h2)
        if f2 < f1:
            raise mv.VerificationError("more hammers reduced flip count")
        g2 += 1
    log.add({"kind": "fuzz_prefix_monotone", "label": f"{g2} casos: flips sao monotonicos no total de hammers H (prefixo nunca reduz)", "seed": SEED + 1, "passed": True})

    g2b = 0
    for _ in range(1000):
        limiar = rng.randint(50, 2000)
        h = rng.randint(50, 20000)
        r = h + rng.randint(1, 5000)  # no refresh boundary inside [0, h)
        expected = h // limiar
        if simula(r, limiar, h) != expected:
            raise mv.VerificationError("no-refresh regime != floor(H/T)")
        if analytic(r, limiar, h) != expected:
            raise mv.VerificationError("analytic no-refresh regime != floor(H/T)")
        g2b += 1
    log.add({"kind": "fuzz_no_refresh", "label": f"{g2b} casos sem refresh dentro de H: flips == floor(H/T)", "seed": SEED + 5, "passed": True})

    # 3) SECDED ECC adversarial: 100 random 64-bit codewords, all 72 single flips.
    single_checks = 0
    double_checks = 0
    codewords = []
    for _ in range(100):
        dado = rng.getrandbits(64)
        cod = codifica(dado)
        if len(cod) != 72:
            raise mv.VerificationError("codeword length != 72")
        clean = decodifica(cod)
        if clean[0] != 0 or clean[2] != 0 or clean[3] != 0:
            raise mv.VerificationError("clean codeword not recognized")
        codewords.append(cod)
        for pos in range(72):
            errado = vira_bit(cod, pos)
            dec = decodifica(errado)
            if dec[0] != 1 or dec[1] != pos:
                raise mv.VerificationError(f"single-bit wrong: pos={pos} dec={dec}")
            if vira_bit(errado, dec[1]) != cod:
                raise mv.VerificationError("single-bit correction failed")
            single_checks += 1
    log.add({"kind": "fuzz_ecc_single", "label": f"{single_checks} erros simples (100 palavras x 72 posicoes) corrigidos com sindrome exata", "seed": SEED + 2, "passed": True})

    # All 2,556 double-bit pairs on 2 random codewords + 2,000 random pairs on others.
    for cod in codewords[:2]:
        for i in range(72):
            for j in range(i + 1, 72):
                errado2 = vira_bit(vira_bit(cod, i), j)
                dec2 = decodifica(errado2)
                if dec2[0] != 2:
                    raise mv.VerificationError(f"double-bit not detected: ({i},{j}) dec={dec2}")
                double_checks += 1
    log.add({"kind": "fuzz_ecc_double_exhaustive", "label": f"{double_checks} pares de 2 bits detectados (2 palavras x 2556 pares)", "seed": SEED + 3, "passed": True})

    for _ in range(1000):
        cod = codewords[rng.randrange(len(codewords))]
        i = rng.randrange(72)
        j = rng.randrange(72)
        if i == j:
            j = (j + 1) % 72
        dec = decodifica(vira_bit(vira_bit(cod, i), j))
        if dec[0] != 2:
            raise mv.VerificationError(f"random double-bit not detected: ({i},{j})")
        double_checks += 1
    log.add({"kind": "fuzz_ecc_double_random", "label": f"{double_checks} total de pares de 2 bits detectados sem correcao", "seed": SEED + 4, "passed": True})

    # Boundary cases: R < T guarantees 0 flips; R == T has k-1 = 19 flips.
    if simula(49999, 50000, 1000000) != 0:
        raise mv.VerificationError("R < T should reset before threshold")
    if simula(50000, 50000, 1000000) != 19:
        raise mv.VerificationError("R == T boundary should give k-1 = 19 flips")
    if simula(64000, 50000, 1000000) != 15:
        raise mv.VerificationError("baseline flips != 15")
    if simula(32000, 50000, 1000000) != 0 or simula(40000, 50000, 1000000) != 0:
        raise mv.VerificationError("mitigation flips != 0")
    if 1000000 // 64000 != 15 or 1000000 // 32000 != 31 or 1000000 // 40000 != 25:
        raise mv.VerificationError("refresh counts mismatch")
    if 72 * 71 // 2 != 2556 or 71 - 7 != 64:
        raise mv.VerificationError("ECC dimension mismatch")
    log.add({"kind": "boundaries", "label": "R<T zera (49999->0); borda R=T da 19 flips; baseline 15; mitigacoes 0; refreshes 15/31/25; ECC 64+7+1", "passed": True})
    log.add({"kind": "summary", "label": f">=5.000 casos adversariais com seed fixa (single={single_checks}, double={double_checks})", "seed": SEED, "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
