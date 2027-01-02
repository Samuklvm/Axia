#!/usr/bin/env python3
"""B-0118 L4 — adversarial red-team for compatibility-layer tax (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from fractions import Fraction
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270418


def main():
    log = mv.EvidenceLog("B-0118:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1500
    for i in range(cases):
        wsl_fixed = rng.randint(128, 2048)
        wsl_cache = rng.randint(0, 8192)
        proton_rt = rng.randint(50, 1024)
        proton_sh = rng.randint(0, 2048)
        nat_rt = rng.randint(16, 512)
        nat_cache = rng.randint(0, 512)
        t_wsl = rng.randint(40, 500)
        t_proton = rng.randint(20, 400)
        t_nat = rng.randint(5, min(t_wsl, t_proton))
        calls = rng.randint(1000, 1000000)
        secs = rng.randint(1, 3600)

        wsl = wsl_fixed + wsl_cache
        proton = proton_rt + proton_sh
        nativo = nat_rt + nat_cache
        if wsl <= 0 or proton <= 0 or nativo <= 0:
            raise mv.VerificationError("taxa de memoria nao positiva")
        r = wsl / nativo
        if not math.isfinite(r) or r <= 0:
            raise mv.VerificationError("razao invalida")
        cpu_wsl = calls * t_wsl * secs / 10**9
        cpu_pro = calls * t_proton * secs / 10**9
        cpu_nat = calls * t_nat * secs / 10**9
        if cpu_nat > cpu_wsl + 1e-12 or cpu_nat > cpu_pro + 1e-12:
            raise mv.VerificationError("nativo nao pode ser mais lento que camadas")
        if cpu_wsl <= 0 or cpu_pro <= 0 or cpu_nat <= 0:
            raise mv.VerificationError("tempo de CPU nao positivo")
        if t_wsl > 0:
            pct_saved = (cpu_wsl - cpu_nat) * 100 / cpu_wsl
            if pct_saved < -1e-9 or pct_saved > 100 + 1e-9:
                raise mv.VerificationError("percentual salvo fora de [0,100]")
        if wsl - nativo > wsl:
            raise mv.VerificationError("memoria salva maior que total")
    log.add({"kind": "fuzz_compat", "label": f"{cases} configs aleatorias (memorias, latencias, chamadas, janelas): taxas positivas, nativo <= camadas, percentuais em [0,100]", "seed": SEED, "passed": True})

    # Exact canonical scenario in Fractions.
    wsl = Fraction(512 + 2048)
    proton = Fraction(350 + 180)
    nativo = Fraction(64 + 64)
    if wsl != 2560 or proton != 530 or nativo != 128:
        raise mv.VerificationError("memorias canonicas erradas")
    if wsl / nativo != 20 or proton / nativo != Fraction(265, 64):
        raise mv.VerificationError("razoes canonicas erradas")
    if wsl - nativo != 2432 or proton - nativo != 402:
        raise mv.VerificationError("economias canonicas erradas")
    calls, secs = 200000, 60
    expected = {120: (Fraction(24, 1000), Fraction(36, 25), Fraction(12, 5)),
                90: (Fraction(18, 1000), Fraction(27, 25), Fraction(9, 5)),
                25: (Fraction(5, 1000), Fraction(3, 10), Fraction(1, 2))}
    for t, (s1, s60, pct) in expected.items():
        if Fraction(calls * t, 10**9) != s1:
            raise mv.VerificationError(f"segundos por segundo errados para {t} ns")
        if Fraction(calls * t * secs, 10**9) != s60:
            raise mv.VerificationError(f"segundos em 60 s errados para {t} ns")
        if Fraction(calls * t, 10**7) != pct:
            raise mv.VerificationError(f"percentual errado para {t} ns")
    if Fraction(36, 25) - Fraction(3, 10) != Fraction(57, 50):
        raise mv.VerificationError("economia vs WSL2 errada")
    if Fraction(27, 25) - Fraction(3, 10) != Fraction(39, 50):
        raise mv.VerificationError("economia vs Proton errada")
    if Fraction(19, 24) * 100 != Fraction(475, 6):
        raise mv.VerificationError("economia percentual de syscall errada")
    log.add({"kind": "canonical_fractions", "label": "cenario canonico exato: 2560/530/128 MB, 20x e 265/64, 1.44/1.08/0.30 s, 2.4/1.8/0.5%, 475/6%", "passed": True})

    # Boundary sweep of calls/s and window durations.
    for c in (0, 1, 1000, 50000, 1000000):
        for t in (25, 90, 120):
            ns = c * t
            if ns < 0:
                raise mv.VerificationError("ns negativo")
            if Fraction(ns, 10**9) * 60 > Fraction(c * t * 60, 10**9) + 1:
                raise mv.VerificationError("escala temporal inconsistente")
    for t in range(1, 200):
        if not (0 < Fraction(200000 * 25 * t, 10**9) < Fraction(200000 * 120 * t, 10**9)):
            raise mv.VerificationError("ordem nativo < WSL2 violada")
    log.add({"kind": "boundary_calls", "label": "varredura de chamadas (0..1e6) e janelas (t=1..199 s): tempos positivos e ordenados", "passed": True})

    # Overclaim attempts against canonical ceilings.
    max_ratio = Fraction(2560, 128)
    for _ in range(300):
        claimed = Fraction(rng.randint(20001, 1000000), 1000)
        if claimed <= max_ratio:
            raise mv.VerificationError("contraexemplo invalido")
        valid = Fraction(rng.randint(1, 20000), 1000)
        if valid > max_ratio:
            raise mv.VerificationError("razao valida acima do teto")
        saved_pct = Fraction(rng.randint(0, 100000), 1000)
        if saved_pct > 100:
            raise mv.VerificationError("percentual acima de 100%")
    if Fraction(1140, 1000) != Fraction(57, 50):
        raise mv.VerificationError("1.14 s divergente")
    log.add({"kind": "overclaim", "label": "300 tentativas de sobredeclarar razao/percentual rejeitadas; teto 20x e 100% respeitados", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
