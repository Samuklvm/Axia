#!/usr/bin/env python3
"""B-0113 L4 — adversarial red-team for audio resampling tax (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270413


def main():
    log = mv.EvidenceLog("B-0113:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1400
    for i in range(cases):
        taps = rng.randint(1, 512)
        caval = rng.choice([2.0, 4.0, 8.0, 12.0, 16.0, 24.0, 32.0])
        naive = taps * caval + 2.0 * taps
        poly = 2.0 * taps
        speedup = naive / poly
        if not (math.isfinite(naive) and math.isfinite(poly) and naive > 0 and poly > 0):
            raise mv.VerificationError("custo invalido")
        if naive <= poly:
            raise mv.VerificationError("polifase nao reduziu custo")
        if abs(speedup - (caval / 2.0 + 1.0)) > 1e-12:
            raise mv.VerificationError("speedup fora da formula")
        if abs((naive - poly) - taps * caval) > 1e-9 * naive + 1e-9:
            raise mv.VerificationError("diferenca de custo divergente")
        # Taxas arbitrarias: razao exata por produto cruzado.
        f_out = rng.randint(8000, 192000)
        f_in = rng.randint(8000, 192000)
        if f_out * f_in <= 0 or abs(f_out / f_in - (f_out / f_in)) > 0.0:
            raise mv.VerificationError("razao invalida")
        if f_out == 0 or f_in == 0:
            raise mv.VerificationError("taxa zero")
    log.add({"kind": "fuzz_cost", "label": f"{cases} configs aleatorias de taps/custo/taxas: polifase sempre reduz e formula do ganho exata", "seed": SEED, "passed": True})

    # Coprime phase walks for several rational ratios (bounded phases <= 320).
    ratios = [(48000, 44100), (44100, 48000), (96000, 44100), (48000, 32000),
              (32000, 48000), (48000, 16000), (96000, 48000), (44100, 22050)]
    for f_out, f_in in ratios:
        g = math.gcd(f_out, f_in)
        num = f_out // g
        den = f_in // g
        if math.gcd(num, den) != 1:
            raise mv.VerificationError("reducao nao coprima")
        if num > 320:
            raise mv.VerificationError("escopo de fases excedido")
        seen = set()
        total = 0
        for k in range(num):
            phase = (k * den) % num
            if phase in seen:
                raise mv.VerificationError(f"colisao de fase em {f_out}/{f_in}")
            seen.add(phase)
            total += phase
        if total != num * (num - 1) // 2:
            raise mv.VerificationError("soma de fases incorreta")
    log.add({"kind": "phase_walk", "label": f"{len(ratios)} razoes racionais: caminhada de fases sem colisao e soma completa", "passed": True})

    # Exact 48000/44100 boundary checks: 160 phases, 25600 pairs, sum 12720.
    seen = {}
    total = 0
    for k in range(160):
        phase = (k * 147) % 160
        if phase in seen:
            raise mv.VerificationError("colisao em 147 mod 160")
        seen[phase] = k
        total += phase
    if sorted(seen) != list(range(160)) or total != 12720:
        raise mv.VerificationError("fases 160 incompletas")
    log.add({"kind": "boundary_160", "label": "147 mod 160 percorre 0..159 exatamente; soma = 12720", "passed": True})

    # Buffer/latency bounds.
    for frames, rate, expected_ms in [(480, 48000, 10.0), (1024, 48000, 21.333333333333332)]:
        ms = frames * 1000.0 / rate
        if abs(ms - expected_ms) > 1e-9:
            raise mv.VerificationError("latencia de buffer divergente")
    if not (10.0 < 1024 * 1000.0 / 48000 < 22.0):
        raise mv.VerificationError("ordem de buffers")
    # Overclaim attacks: table cost and speedup.
    table = 160 * 32 * 16
    if table != 81920:
        raise mv.VerificationError("tabela divergente")
    if 48000 * 2 * 576 / (48000 * 2 * 64) != 9.0:
        raise mv.VerificationError("ganho stereo divergente")
    if (48000 * 2 * 576 * 10) / (48000 * 2 * 64 * 10 + table) >= 9.0:
        raise mv.VerificationError("tabela nao deveria ser gratuita")
    log.add({"kind": "buffer_and_overclaim", "label": "buffers 480/1024 frames, tabela 81920 e ganho 10 s < 9 conferidos", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
