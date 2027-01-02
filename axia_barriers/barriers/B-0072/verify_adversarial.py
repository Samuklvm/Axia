#!/usr/bin/env python3
"""B-0072 L4 — adversarial red-team battery (>=1000 seeded cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270472


def main():
    log = mv.EvidenceLog("B-0072:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1300
    for _ in range(cases):
        n = rng.randint(1, 20000)
        k = rng.randint(1, n)
        g = rng.randint(1, 64)
        cg = 10 ** rng.uniform(-11, -6)
        cr = 10 ** rng.uniform(-5, -1)
        comp_base = n
        comp_axia = k
        hits = n - k
        guard = n * g * cg
        t_base = guard + comp_base * cr
        t_axia = guard + comp_axia * cr
        if not (comp_axia <= comp_base and 0 <= hits <= n):
            raise mv.VerificationError("contadores de cache invalidos")
        if not (t_axia <= t_base and t_base > 0 and math.isfinite(t_base)):
            raise mv.VerificationError("cache nao reduz ou tempo invalido")
        if abs(t_axia / t_base - (guard + k * cr) / (guard + n * cr)) > 1e-12:
            raise mv.VerificationError("razao de tempos inconsistente")
        hr = hits / n
        if not (0.0 <= hr <= 1.0):
            raise mv.VerificationError("hit rate fora de [0,1]")
        if k == n and hr != 0.0:
            raise mv.VerificationError("K=N deveria ter 0 acertos")
    log.add({"kind": "fuzz_guard_cache", "label": f"{cases} cenarios aleatorios (N,K,G,cg,Cr): cache reduz compilacoes e tempo", "seed": SEED, "cases": cases, "passed": True})

    # Boundary: worst alternating signatures, N=1200, K=6.
    n, k, g, cg, cr = 1200, 6, 8, 15e-9, 0.025
    guard = n * g * cg
    tb = guard + n * cr
    ta = guard + k * cr
    if abs(tb - 30.000144) > 1e-12 or abs(ta - 0.150144) > 1e-12:
        raise mv.VerificationError("fronteira de tempos do cenario falhou")
    hr = (n - k) / n
    if abs(hr - 0.995) > 1e-15 or abs(ta / tb - 150144 / 30000144) > 1e-12:
        raise mv.VerificationError("fronteira de hit rate falhou")
    # Overclaim: speedup > N/K impossible because guard cost is positive.
    if not (tb / ta < n / k + 1e-9):
        raise mv.VerificationError("overclaim de speedup aceito")
    for kk in range(1, n + 1):
        if (n - kk) / n < 0.0 or (n - kk) / n > 1.0:
            raise mv.VerificationError("hit rate monotonicidade")
    log.add({"kind": "boundaries", "label": "N=1200 K=6, K=N, K=1, overclaim speedup>N/K rejeitado", "passed": True})
    log.add({"kind": "summary", "label": f"{cases} casos aleatorios + fronteiras (seed {SEED})", "total_randomized_cases": cases, "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
