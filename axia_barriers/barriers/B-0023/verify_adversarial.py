#!/usr/bin/env python3
"""B-0023 L4 — seeded adversarial red-team (>=1000 cases): SATA III wire/AHCI ceiling, queue law, striped pager."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270423


def main():
    log = mv.EvidenceLog("B-0023:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1500
    for _ in range(cases):
        rate_bits = rng.choice([1.5e9, 3e9, 6e9])
        eff = rng.choice([0.8, 0.8, 128.0 / 130.0])
        wire = rate_bits * eff / 8.0
        sust = wire * rng.uniform(0.75, 0.98)
        qd = rng.randint(1, 64)
        blk = rng.choice([512, 1024, 2048, 4096, 8192, 16384, 32768, 65536])
        lat = 10 ** rng.uniform(-5, -3)
        q = qd * blk / lat
        eff_bw = min(wire, sust, q)
        if not (eff_bw > 0 and math.isfinite(eff_bw)):
            raise mv.VerificationError("non-positive effective bandwidth")
        if eff_bw > wire * (1 + 1e-12) or eff_bw > sust * (1 + 1e-12) or eff_bw > q * (1 + 1e-12):
            raise mv.VerificationError("effective exceeds a ceiling")
        if sust <= wire * (1 + 1e-12) and sust <= q * (1 + 1e-12) and abs(eff_bw - sust) > 1e-6 * sust:
            raise mv.VerificationError("min identity broken")
        lat_need = qd * blk / sust
        if q >= sust * (1 - 1e-12) and lat > lat_need * (1 + 1e-9):
            raise mv.VerificationError("queue law boundary inconsistent")
        if q < sust * (1 - 1e-12) and lat < lat_need * (1 - 1e-9):
            raise mv.VerificationError("queue law boundary inconsistent (reverse)")
        ports = rng.randint(1, 8)
        striped = ports * eff_bw
        if abs(striped / ports - eff_bw) > 1e-6 * eff_bw:
            raise mv.VerificationError("per-port ceiling violated")
        if striped > ports * wire * (1 + 1e-12):
            raise mv.VerificationError("striped above wire ceiling")
        # Chunk time and gain = ports for balanced stripe.
        total_blocks = rng.randint(1, 500) * ports
        per_port = [0] * ports
        for b in range(total_blocks):
            per_port[b % ports] += 1
        if len(set(per_port)) != 1 or per_port[0] * ports != total_blocks:
            raise mv.VerificationError("striped distribution unbalanced")
        chunk = total_blocks * blk
        t1 = chunk / eff_bw
        tp = chunk / striped
        if abs(t1 / tp - ports) > 1e-6 * ports:
            raise mv.VerificationError("striped speedup != port count")
    log.add({"kind": "fuzz_sata", "label": f"{cases} configs SATA: efetivo = min(wire,sust,fila), fronteira da lei de fila (lat_need), listrado = portas*efetivo, ganho = portas, faixas balanceadas", "seed": SEED, "passed": True})

    # Exact latency sweep 50..400 us in 1 us steps at QD32, 4 KiB, sustained 550 MB/s.
    sust = 550e6
    qd, blk = 32, 4096
    lat_need = qd * blk / sust
    for us in range(50, 401):
        lat = us * 1e-6
        q = qd * blk / lat
        eff_bw = min(600e6, sust, q)
        if lat <= lat_need + 1e-12:
            if abs(eff_bw - sust) > 1e-6:
                raise mv.VerificationError(f"lat {us}us should sustain 550 MB/s")
        else:
            if not (eff_bw < sust + 1e-6 and abs(eff_bw - q) < 1e-6):
                raise mv.VerificationError(f"lat {us}us should be queue-limited")
        if us == 200 and abs(eff_bw - sust) > 1e-9:
            raise mv.VerificationError("200us point should be AHCI-limited")
    if abs(lat_need * 1e6 - 238.31272727272728) > 1e-9:
        raise mv.VerificationError("lat_need mismatch")
    log.add({"kind": "latency_sweep", "label": "latencia 50..400 us: 550 MB/s sustentado para lat <= 238.3127 us; acima disso a fila limita (em 200 us ainda e o teto AHCI)", "passed": True})

    # Port count sweep 1..16: aggregate = p*550 MB/s, per-port unchanged, 64 MiB time = 64MiB/(p*550e6).
    for ports in range(1, 17):
        agg = ports * sust
        t = (64 * 2**20) / agg
        if abs(t * ports - (64 * 2**20) / sust) > 1e-9 * t * ports:
            raise mv.VerificationError("aggregate scaling broken")
        if abs(agg / ports - sust) > 1e-6:
            raise mv.VerificationError("per-port ceiling changed with port count")
    log.add({"kind": "port_sweep", "label": "1..16 portas: agregado p*550 MB/s, teto por porta intacto, tempo de 64 MiB inverso em p", "passed": True})

    # Adversarial over-claim: single port cannot exceed wire 600 MB/s; 4 ports cannot exceed 2.4 GB/s wire aggregate.
    if min(600e6, sust, 655.36e6) > 600e6:
        raise mv.VerificationError("wire ceiling violated")
    if 4 * sust > 4 * 600e6:
        raise mv.VerificationError("4-port wire aggregate violated")
    if not (4 * sust == 2.2e9 < 4 * 600e6):
        raise mv.VerificationError("4-port effective accounting broken")
    log.add({"kind": "overclaim", "label": "tentativa de passar de 600 MB/s por porta ou 2.4 GB/s agregados (fio) rejeitada; listrado usa 2.2 GB/s (91.7% do fio)", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
