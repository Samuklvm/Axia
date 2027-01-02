#!/usr/bin/env python3
"""B-0116 L4 — adversarial red-team for mobile compute stack depth (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270416


def main():
    log = mv.EvidenceLog("B-0116:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1500
    for i in range(cases):
        T = rng.choice([4, 8, 16, 32, 64, 128])
        words = rng.choice([1, 2, 3, 4, 6, 8])
        F = words * 4
        L = rng.choice([8192, 16384, 32768, 65536, 131072])
        D_hw = rng.choice([4, 8, 12, 16, 24, 32])
        cap = L // (T * F)
        if cap * T * F > L:
            raise mv.VerificationError("capacidade excedeu L")
        if (cap + 1) * T * F <= L:
            raise mv.VerificationError("capacidade nao maximal")
        if cap < 1:
            raise mv.VerificationError("config sem capacidade")
        D = rng.randint(1, min(cap, 4096))
        mem = D * T * F
        if mem > L:
            raise mv.VerificationError("memoria excedeu L")
        if (cap + 1) * T * F - L <= 0:
            raise mv.VerificationError("cap+1 deveria exceder L")
        S = D * (D + 1) // 2
        if S != sum(range(1, D + 1)):
            raise mv.VerificationError("soma fechada diverge")
        if T * S <= 0 or not math.isfinite(float(T * S)):
            raise mv.VerificationError("trabalho invalido")
        ratio = cap / D_hw
        if ratio <= 0:
            raise mv.VerificationError("razao invalida")
    log.add({"kind": "fuzz_stack", "label": f"{cases} configs aleatorias (T, palavras/frame, L, D_hw, D): capacidade floor exata, memoria e soma", "seed": SEED, "passed": True})

    # Canonical boundary: 32768 B, 32 threads, 16 B/frame -> capacity 64.
    T, F, L, D_hw = 32, 16, 32768, 8
    if L // (T * F) != 64:
        raise mv.VerificationError("capacidade canonica != 64")
    if 64 * T * F != 32768 or 65 * T * F != 33280 or 65 * T * F - L != 512:
        raise mv.VerificationError("fronteira 64/65 incorreta")
    if 64 * F != 1024 or 64 * 65 // 2 != 2080 or 2080 * 32 != 66560:
        raise mv.VerificationError("valores canonicos incorretos")
    if 8 * 9 // 2 != 36:
        raise mv.VerificationError("baseline hardware incorreto")
    if D_hw * 8 != 64:
        raise mv.VerificationError("razao 8x incorreta")
    log.add({"kind": "canonical", "label": "cenario canonico: capacidade 64, 32768 B exatos, 65 -> 33280 (+512), S=2080, total 66560", "passed": True})

    # Depth sweep 1..200: memory linear and only D<=64 fits; sum strictly increasing.
    prev_s = 0
    for D in range(1, 201):
        mem = D * T * F
        if (mem <= L) != (D <= 64):
            raise mv.VerificationError(f"limite de memoria errado em D={D}")
        s = D * (D + 1) // 2
        if s <= prev_s:
            raise mv.VerificationError("soma nao crescente")
        prev_s = s
        if D == 64 and s != 2080:
            raise mv.VerificationError("S(64) divergente")
        if D == 65 and s != 2145:
            raise mv.VerificationError("S(65) divergente")
    log.add({"kind": "depth_sweep", "label": "D=1..200: apenas D<=64 cabe em 32768 B; S(D) estritamente crescente", "passed": True})

    # Adversarial attempts to fit deeper stacks by shrinking frame or threads.
    for D in (65, 96, 128, 256, 512):
        for T2 in (1, 2, 4, 8, 16, 32):
            F2 = 16
            if D * T2 * F2 <= L:
                # Only allowed if effective capacity really >= D.
                if L // (T2 * F2) < D:
                    raise mv.VerificationError("alegacao de caber sem capacidade")
        if D * T * F <= L:
            raise mv.VerificationError("profundidade > 64 caberia no workgroup canonico")
    # Claimed capacity larger than floor must exceed memory.
    for D in range(65, 400):
        if D * T * F <= L:
            raise mv.VerificationError("overclaim de capacidade")
    log.add({"kind": "overclaim_depth", "label": "alegacoes D=65..399 no workgroup canonico rejeitadas: memoria sempre > 32768 B", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
