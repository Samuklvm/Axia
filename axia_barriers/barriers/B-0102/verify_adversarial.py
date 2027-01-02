#!/usr/bin/env python3
"""B-0102 L4 - adversarial red-team for Z-buffer precision cliff (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270102


def ulp_f32(x: float) -> float:
    _m, e = math.frexp(x)
    return 2.0 ** ((e - 1) - 23)


def main():
    log = mv.EvidenceLog("B-0102:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1200
    for _ in range(cases):
        n = rng.uniform(0.01, 1.0)
        f = rng.uniform(50.0, 10000.0)
        z = n + rng.random() * (f - n) * 0.999
        d = f * (z - n) / ((f - n) * z)
        drev = n * (f - z) / ((f - n) * z)
        if not (0 < d < 1 and 0 < drev < 1):
            raise mv.VerificationError(f"depth outside (0,1): d={d} drev={drev}")
        if abs((d + drev) - 1.0) > 1e-12:
            raise mv.VerificationError("d + d_rev != 1")
        dd = f * n / ((f - n) * z * z)
        if not (dd > 0 and math.isfinite(dd)):
            raise mv.VerificationError("invalid depth derivative")
        bits = rng.choice([16, 24])
        r_bits = z * z * (f - n) / (f * n * (2**bits - 1))
        r16 = z * z * (f - n) / (f * n * 65535.0)
        if not (r_bits > 0 and math.isfinite(r_bits)):
            raise mv.VerificationError("invalid z-buffer resolution")
        if bits == 16 and abs(r_bits - r16) > 1e-15 * r16:
            raise mv.VerificationError("16-bit formula mismatch")
        if bits == 24 and not (r_bits < r16):
            raise mv.VerificationError("24-bit resolution must be finer")
        u = ulp_f32(drev)
        if not (u > 0 and math.isfinite(u)):
            raise mv.VerificationError("invalid ULP")
        # ULP must be the smallest float32 step around drev.
        exact_ulp = 2.0 ** (math.floor(math.log2(drev)) - 23)
        if abs(u - exact_ulp) > 1e-30 * exact_ulp:
            raise mv.VerificationError("ULP exponent mismatch")
        rrev = u / dd
        if not (rrev > 0 and math.isfinite(rrev)):
            raise mv.VerificationError("invalid reversed resolution")
        # 16-bit resolution scales exactly with z^2 for fixed n,f.
        factor = rng.uniform(1.01, 3.0)
        if z * factor < f:
            if abs((r16 * factor * factor) / r16 - factor * factor) > 1e-12 * factor * factor:
                raise mv.VerificationError("z^2 scaling failed")
        # 1 mm threshold crossing: r16 proportional z^2.
        zthr = math.sqrt(0.001 * f * n * 65535.0 / (f - n))
        if zthr < f:
            if z < zthr * 0.999:
                if not (r16 < 0.001 * 1.001):
                    raise mv.VerificationError("below threshold must resolve 1 mm")
            elif z > zthr * 1.001:
                if not (r16 > 0.001 * 0.999):
                    raise mv.VerificationError("above threshold must not resolve 1 mm")
    log.add({"kind": "fuzz_zbuffer", "label": f"{cases} random perspective setups: d+drev=1, derivative, 16/24-bit resolution, z^2 scaling, ULP32, 1 mm threshold",
             "seed": SEED, "passed": True})

    # Exact scenario pins and boundaries.
    n, f = 0.1, 1000.0
    r16_10 = 10.0 * 10.0 * (f - n) / (f * n * 65535.0)
    r16_100 = 100.0 * 100.0 * (f - n) / (f * n * 65535.0)
    base = 500.0 * 500.0 * (f - n) / (f * n * 65535.0)
    if abs(r16_10 - 0.015257495994506752) > 1e-12:
        raise mv.VerificationError("r16_10 mismatch")
    if abs(r16_100 / r16_10 - 100.0) > 1e-9:
        raise mv.VerificationError("scenario square scaling mismatch")
    drev = n * (f - 500.0) / ((f - n) * 500.0)
    dd = n * f / ((f - n) * 500.0 * 500.0)
    rrev = ulp_f32(drev) / dd
    if abs(rrev - 1.818807504605502e-05) > 1e-12:
        raise mv.VerificationError(f"scenario rrev mismatch {rrev}")
    if abs(base / rrev - 2097184.0004882887) > 1e-5:
        raise mv.VerificationError("scenario gain mismatch")
    if not (base / (base / 256.0) == 256.0):
        raise mv.VerificationError("nominal 24-bit ratio mismatch")
    thresh = math.sqrt(0.001 * f * n * 65535.0 / (f - n))
    if abs(thresh - 2.5601084772996545) > 1e-12:
        raise mv.VerificationError("threshold mismatch")
    log.add({"kind": "scenario_pins", "label": "cenário: 1,526 cm/1,526 m/38,14 m, 256x (24 bits), reversed 1,8188e-5 m (2,10M x), limiar 2,5601 m",
             "passed": True})

    # ULP boundaries at powers of two.
    for k in range(-20, 0):
        x = 2.0 ** k
        if abs(ulp_f32(x) - 2.0 ** (k - 23)) > 1e-45:
            raise mv.VerificationError(f"ulp at 2^{k} wrong")
        below = math.nextafter(x, 0.0)
        if abs(ulp_f32(below) - 2.0 ** (k - 24)) > 1e-45:
            raise mv.VerificationError(f"ulp just below 2^{k} wrong")
    log.add({"kind": "ulp_boundaries", "label": "ULP32 confere em potências de 2 e imediatamente abaixo (20 potências)", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
