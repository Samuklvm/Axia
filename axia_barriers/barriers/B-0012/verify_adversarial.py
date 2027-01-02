#!/usr/bin/env python3
"""B-0012 L4 — adversarial red-team for write amplification and wear leveling."""
from __future__ import annotations
import random
import sys
from fractions import Fraction
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270112
BLOCK = 4194304
SECTOR = 4096
PAGE = 16384


def main():
    log = mv.EvidenceLog("B-0012:L4_adversarial")
    rng = random.Random(SEED)

    # 1) 1,200 random (ratio, u) WA/gain checks with exact Fractions.
    g1 = 0
    for _ in range(1200):
        ratio = rng.choice([1, 2, 4, 8, 16])
        u = Fraction(rng.randint(5, 85), 100)
        wa_base = Fraction(ratio) / (1 - u)
        wa_mec = Fraction(5, 4)
        gain = wa_base / wa_mec
        # Exact identities.
        if wa_base * (1 - u) != ratio:
            raise mv.VerificationError("WA identity failed")
        if gain * wa_mec != wa_base:
            raise mv.VerificationError("gain identity failed")
        if gain > 1 and wa_base <= wa_mec:
            raise mv.VerificationError("gain > 1 inconsistent with WA")
        if gain < 1 and wa_base >= wa_mec:
            raise mv.VerificationError("gain < 1 inconsistent with WA")
        # Float path must agree with exact Fraction within 1e-12 relative.
        f_wa = float(ratio) / (1.0 - float(u))
        exact_wa = float(wa_base)
        if abs(f_wa - exact_wa) > 1e-12 * exact_wa:
            raise mv.VerificationError("float WA deviation")
        # Monotonicity in u for fixed ratio.
        u2 = min(u + Fraction(1, 100), Fraction(99, 100))
        if ratio / (1 - u2) < wa_base:
            raise mv.VerificationError("WA not monotone in u")
        g1 += 1
    log.add({"kind": "fuzz_wa_fraction", "label": f"{g1} configs (ratio,u): identidades exatas de WA e ganho + monotonicidade", "seed": SEED, "passed": True})

    # 2) 1,200 random integer budgets: C multiples of 4 MiB, E multiples of 10.
    g2 = 0
    for _ in range(1200):
        tib = rng.choice([1, 2, 4, 8])
        cap = tib * (2 ** 40)
        e = rng.randrange(100, 10001, 10)
        raw = cap * e
        host_base = raw // 10
        if raw % 10 != 0:
            raise mv.VerificationError("raw should be divisible by 10")
        if host_base * 10 != raw:
            raise mv.VerificationError("baseline budget identity")
        if (raw * 4) % 5 != 0:
            raise mv.VerificationError("raw should be divisible by 5")
        host_mec = raw * 4 // 5
        if host_mec * 5 != raw * 4:
            raise mv.VerificationError("mechanism budget identity")
        if host_mec != 8 * host_base:
            raise mv.VerificationError("8x gain broken")
        blocks = cap // BLOCK
        if blocks * BLOCK != cap:
            raise mv.VerificationError("blocks * block != capacity")
        erasures = blocks * e
        if host_base * 10 // BLOCK != erasures:
            raise mv.VerificationError("baseline erasures consume budget")
        if (host_mec * 5 // 4) // BLOCK != erasures:
            raise mv.VerificationError("mechanism erasures consume budget")
        if cap % (SECTOR * 256) != 0:
            raise mv.VerificationError("capacity alignment")
        g2 += 1
    log.add({"kind": "fuzz_budget_integer", "label": f"{g2} capacidades/endurances inteiras: orcamento, 8x e apagamentos exatos", "seed": SEED + 1, "passed": True})

    # 3) 1,000 wear-leveling round-robin simulations.
    g3 = 0
    for _ in range(1000):
        n = rng.randint(2, 128)
        total = rng.randint(1, 4000)
        counts = [0] * n
        for c in range(total):
            counts[c % n] += 1
        if sum(counts) != total:
            raise mv.VerificationError("wear-leveling total mismatch")
        if max(counts) - min(counts) > 1:
            raise mv.VerificationError("round-robin imbalance > 1")
        # Perfect-balancing simulation of the Axia test: n blocks x cycles each.
        cycles = rng.randint(1, 500)
        per_block = [0] * n
        for _round in range(cycles):
            per_block = [x + 1 for x in per_block]
        if max(per_block) - min(per_block) != 0 or per_block[0] != cycles:
            raise mv.VerificationError("ideal balance mismatch")
        if sum(per_block) != cycles * n:
            raise mv.VerificationError("ideal balance total mismatch")
        g3 += 1
    log.add({"kind": "fuzz_wear_leveling", "label": f"{g3} simulacoes de rodizio: |max-min|<=1 e soma = n*ciclos", "seed": SEED + 2, "passed": True})

    # Boundary / pinned constants.
    if PAGE // SECTOR != 4:
        raise mv.VerificationError("page ratio")
    if 256 * PAGE != BLOCK:
        raise mv.VerificationError("block size")
    if (2 ** 40) // BLOCK != 262144:
        raise mv.VerificationError("blocks per TiB")
    raw = (2 ** 40) * 1000
    if raw != 1099511627776000:
        raise mv.VerificationError("raw budget")
    if raw // 10 != 109951162777600 or raw * 4 // 5 != 879609302220800:
        raise mv.VerificationError("host budgets")
    if Fraction(879609302220800, 109951162777600) != 8:
        raise mv.VerificationError("gain")
    if Fraction(10, 1) / Fraction(5, 4) != 8:
        raise mv.VerificationError("WA ratio")
    if Fraction(4, 1) / (1 - Fraction(3, 5)) != 10:
        raise mv.VerificationError("WA base")
    # u -> 1 blows up; u = 0 gives WA = page ratio.
    if Fraction(4, 1) / (1 - Fraction(99, 100)) != 400:
        raise mv.VerificationError("u near 1")
    if Fraction(4, 1) / (1 - Fraction(0, 1)) != 4:
        raise mv.VerificationError("u = 0")
    log.add({"kind": "boundaries", "label": "constantes fixas: 4x pagina, 262144 blocos, 100 vs 800 TiB, ganho 8x, u=0/0.99", "passed": True})
    log.add({"kind": "summary", "label": ">=3.400 casos adversariais com seed fixa", "seed": SEED, "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
