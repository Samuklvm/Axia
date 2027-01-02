#!/usr/bin/env python3
"""B-0044 L3 — mpmath >=100 dps + interval + dual path for dequantization fusion."""
from __future__ import annotations
import struct
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "speedup": 4611521937137033082,
    "reducao_dequant": 4647714815446351872,
    "soma_fus": 4629805970053136384,
    "row0": 4624352392379367424,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def rows_mp(m: int, n: int):
    xs = [(c * 7 + 3) % 9 - 4 for c in range(n)]
    sx = mp.fsum(mp.mpf(v) for v in xs)
    base = []
    fused = []
    for r in range(m):
        qs = [((r * 31 + c * 11 + 5) % 17) - 8 for c in range(n)]
        b = mp.fsum((mp.mpf(1) / 4 * mp.mpf(qs[c]) - 1) * mp.mpf(xs[c]) for c in range(n))
        f = mp.mpf(1) / 4 * mp.fsum(mp.mpf(qs[c]) * mp.mpf(xs[c]) for c in range(n)) - sx
        base.append(b)
        fused.append(f)
    return xs, sx, base, fused


def main():
    log = mv.EvidenceLog("B-0044:L3_numeric")
    with mp.workdps(100):
        xs, sx, base, fused = rows_mp(32, 512)
        ops_base = mp.mpf(4 * 32 * 512)
        ops_fus = mp.mpf(2 * 32 * 512 + 3 * 32 + 512)
        deq_base = mp.mpf(2 * 32 * 512)
        deq_fus = mp.mpf(2 * 32)
        refs = {
            "speedup": ops_base / ops_fus,
            "reducao_dequant": deq_base / deq_fus,
            "soma_fus": mp.fsum(fused),
            "row0": fused[0],
        }
        if any(base[r] != fused[r] for r in range(32)):
            raise mv.VerificationError("linhas base/fundida divergem em alta precisao")
        if sx != -1:
            raise mv.VerificationError("Sx != -1")
        if refs["soma_fus"] != mp.mpf("32.75"):
            raise mv.VerificationError("soma total != 32.75")
        if refs["row0"] != mp.mpf("14.5"):
            raise mv.VerificationError("linha 0 != 14.5")
        if refs["reducao_dequant"] != 512:
            raise mv.VerificationError("reducao dequantizacao != 512")

        log.add(mv.dual_numeric(
            "linha 0 baseline vs fundida (100 dps)",
            lambda: base[0],
            lambda: fused[0],
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "speedup 65536/33376 vs 2048/1043",
            lambda: ops_base / ops_fus,
            lambda: mp.mpf(2048) / 1043,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "reducao dequantizacao 32768/64 vs 512",
            lambda: deq_base / deq_fus,
            lambda: mp.mpf(512),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "soma total das 32 linhas vs 32.75",
            lambda: mp.fsum(fused),
            lambda: mp.mpf("32.75"),
            tol="1e-95",
        ))
        log.add(mv.interval_bracket(
            "speedup 2048/1043 em intervalo",
            lambda ctx: ctx.mpf(2048) / ctx.mpf(1043),
            lambda: ops_base / ops_fus,
            tol="1e-30", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "linha 0 14.5 em intervalo",
            lambda ctx: ctx.mpf(29) / ctx.mpf(2),
            lambda: fused[0],
            tol="1e-30", iv_dps=60,
        ))
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({
            "kind": "axia_f64_bits",
            "label": "bits f64 do teste Axia conferem com referencias de 100 digitos",
            "rel_errors": rel,
            "passed": True,
        })
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
