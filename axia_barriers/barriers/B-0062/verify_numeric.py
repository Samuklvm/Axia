#!/usr/bin/env python3
"""B-0062 L3 — mpmath >= 100 dps + intervals + dual path for shader cache."""
from __future__ import annotations
import struct
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "ratio": 4645459718707609984,
    "economia": 4607158951098712064,
    "quente_ratio": 4644712415694771541,
    "quente_saving": 4607156030520950784,
    "compacto_mib": 4638709815214866432,
    "disk_gib": 4631952216750555136,
    "ratio_n1": 4608695346799837184,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0062:L3_numeric")
    with mp.workdps(100):
        N = mp.mpf(1048576)
        Bv = mp.mpf(49152)
        r = mp.mpf(128)
        Bir = mp.mpf(65536)
        U = mp.mpf(4096)
        bruto = N * Bv
        compacto = Bir + N * r
        ratio = bruto / compacto
        economia = 1 - compacto / bruto
        hot_b = U * Bv
        hot_c = Bir + U * r
        quente_ratio = hot_b / hot_c
        quente_saving = 1 - hot_c / hot_b
        compacto_mib = compacto / (1024.0 * 1024.0)
        disk_gib = bruto / (1024.0 * 1024.0 * 1024.0)
        ratio_n1 = (Bir + r) / Bv

        log.add(mv.dual_numeric("ratio via bruto/compacto vs 51539607552/134283264", lambda: ratio,
                                lambda: mp.mpf(51539607552) / mp.mpf(134283264), tol="1e-80"))
        log.add(mv.dual_numeric("economia via 1-compacto/bruto vs (bruto-compacto)/bruto", lambda: economia,
                                lambda: (bruto - compacto) / bruto, tol="1e-95"))
        log.add(mv.dual_numeric("quente_ratio via hot_b/hot_c vs 1024/3", lambda: quente_ratio,
                                lambda: mp.mpf(1024) / 3, tol="1e-80"))
        log.add(mv.dual_numeric("quente_saving via 1-hot_c/hot_b vs 1-3/1024", lambda: quente_saving,
                                lambda: 1 - mp.mpf(3) / 1024, tol="1e-95"))
        log.add(mv.dual_numeric("compacto_mib vs 128,0625", lambda: compacto_mib,
                                lambda: mp.mpf("128.0625"), tol="1e-95"))
        log.add(mv.dual_numeric("disk_gib vs 48", lambda: disk_gib, lambda: mp.mpf(48), tol="1e-95"))
        log.add(mv.dual_numeric("ratio_n1 via (Bir+r)/Bv vs 65664/49152", lambda: ratio_n1,
                                lambda: mp.mpf(65664) / 49152, tol="1e-95"))
        log.add(mv.interval_bracket(
            "ratio em intervalo mpmath.iv",
            lambda ctx: (ctx.mpf(1048576) * ctx.mpf(49152)) / (ctx.mpf(65536) + ctx.mpf(1048576) * ctx.mpf(128)),
            lambda: ratio, tol="1e-25", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "quente_ratio em intervalo mpmath.iv",
            lambda ctx: (ctx.mpf(4096) * ctx.mpf(49152)) / (ctx.mpf(65536) + ctx.mpf(4096) * ctx.mpf(128)),
            lambda: quente_ratio, tol="1e-30", iv_dps=60,
        ))
        refs = {"ratio": ratio, "economia": economia, "quente_ratio": quente_ratio,
                "quente_saving": quente_saving, "compacto_mib": compacto_mib,
                "disk_gib": disk_gib, "ratio_n1": ratio_n1}
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste Axia conferem com referencias de 100 digitos",
                 "rel_errors": rel, "passed": True})
        log.add(mv.dual_numeric("overhead N=1: 65664/49152 vs 171/128", lambda: ratio_n1,
                                lambda: mp.mpf(171) / 128, tol="1e-95"))
        log.add(mv.numeric_close("N=1 pior, N=2 melhor",
                                 mp.mpf(1) if (ratio_n1 > 1 and (Bir + 2 * r) < 2 * Bv) else mp.mpf(0),
                                 mp.mpf(1), tol="1e-90"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
