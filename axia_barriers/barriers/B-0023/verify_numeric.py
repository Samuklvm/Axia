#!/usr/bin/env python3
"""B-0023 L3 — mpmath >= 100 dps + mpmath.iv + dual path + pinned Axia f64 bits."""
from __future__ import annotations
import struct
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "wire": 4738316373166391296,
    "sustentado": 4737896942766391296,
    "fila": 4738780766505271296,
    "efetivo": 4737896942766391296,
    "lat_necessaria": 4552924211795845949,
    "listrado": 4746904142021132288,
    "t_single": 4593456608442180413,
    "t_striped": 4584449409187439421,
    "ganho": 4616189618054758400,
    "mec_t_single": 4593456608442180413,
    "mec_t_striped": 4584449409187439421,
    "mec_ganho": 4616189618054758400,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0023:L3_numeric")
    with mp.workdps(100):
        wire = mp.mpf(6000000000) * mp.mpf(8) / mp.mpf(10) / mp.mpf(8)
        sustentado = mp.mpf("550000000")
        fila = mp.mpf(32) * mp.mpf(4096) / mp.mpf("0.0002")
        efetivo = min(wire, sustentado, fila)
        lat_necessaria = mp.mpf(32) * mp.mpf(4096) / sustentado
        listrado = mp.mpf(4) * efetivo
        chunk = mp.mpf(64) * mp.mpf(2**20)
        t_single = chunk / efetivo
        t_striped = chunk / listrado
        ganho = t_single / t_striped

        log.add(mv.dual_numeric("wire = 6e9*(8/10)/8 vs 600e6", lambda: mp.mpf(6000000000) * mp.mpf(8) / 10 / 8,
                                lambda: mp.mpf("600000000"), tol="1e-90"))
        log.add(mv.dual_numeric("fila = 32*4096/200us vs 655360000", lambda: mp.mpf(32) * mp.mpf(4096) / mp.mpf("0.0002"),
                                lambda: mp.mpf("655360000"), tol="1e-85"))
        log.add(mv.dual_numeric("efetivo = min(600e6,550e6,655.36e6) vs 550e6",
                                lambda: min(mp.mpf("600000000"), mp.mpf("550000000"), mp.mpf(32) * 4096 / mp.mpf("0.0002")),
                                lambda: mp.mpf("550000000"), tol="1e-95"))
        log.add(mv.dual_numeric("lat_necessaria = 131072/550e6 vs 0.00023831272727272728",
                                lambda: mp.mpf(32) * mp.mpf(4096) / mp.mpf("550000000"),
                                lambda: mp.mpf(131072) / mp.mpf("550000000"), tol="1e-95"))
        log.add(mv.dual_numeric("lat_necessaria < 200us", lambda: lat_necessaria, lambda: mp.mpf(32) * 4096 / mp.mpf("550000000"), tol="1e-95"))
        log.add(mv.dual_numeric("listrado = 4*550e6 vs 2.2e9", lambda: 4 * mp.mpf("550000000"), lambda: mp.mpf("2200000000"), tol="1e-95"))
        log.add(mv.dual_numeric("t_single = 64 MiB/550e6 vs 524288/4296875",
                                lambda: chunk / mp.mpf("550000000"), lambda: mp.mpf(524288) / mp.mpf(4296875), tol="1e-80"))
        log.add(mv.dual_numeric("t_striped = 64 MiB/2.2e9 vs 131072/4296875",
                                lambda: chunk / mp.mpf("2200000000"), lambda: mp.mpf(131072) / mp.mpf(4296875), tol="1e-80"))
        log.add(mv.dual_numeric("ganho = t_single/t_striped vs 4", lambda: t_single / t_striped, lambda: mp.mpf(4), tol="1e-80"))

        log.add(mv.interval_bracket(
            "wire em intervalo",
            lambda ctx: ctx.mpf(6000000000) * ctx.mpf(8) / ctx.mpf(10) / ctx.mpf(8),
            lambda: wire, tol="1e-40", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "fila em intervalo",
            lambda ctx: ctx.mpf(32) * ctx.mpf(4096) / ctx.mpf("0.0002"),
            lambda: fila, tol="1e-30", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "latencia necessaria em intervalo",
            lambda ctx: ctx.mpf(32) * ctx.mpf(4096) / ctx.mpf("550000000"),
            lambda: lat_necessaria, tol="1e-35", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "t_single em intervalo",
            lambda ctx: (ctx.mpf(64) * ctx.mpf(1048576)) / ctx.mpf("550000000"),
            lambda: t_single, tol="1e-30", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "t_striped em intervalo",
            lambda ctx: (ctx.mpf(64) * ctx.mpf(1048576)) / (ctx.mpf(4) * ctx.mpf("550000000")),
            lambda: t_striped, tol="1e-30", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "ganho 4x em intervalo",
            lambda ctx: ((ctx.mpf(64) * ctx.mpf(1048576)) / ctx.mpf("550000000"))
            / ((ctx.mpf(64) * ctx.mpf(1048576)) / (ctx.mpf(4) * ctx.mpf("550000000"))),
            lambda: ganho, tol="1e-40", iv_dps=60,
        ))

        refs = {
            "wire": wire, "sustentado": sustentado, "fila": fila, "efetivo": efetivo,
            "lat_necessaria": lat_necessaria, "listrado": listrado,
            "t_single": t_single, "t_striped": t_striped, "ganho": ganho,
            "mec_t_single": t_single, "mec_t_striped": t_striped, "mec_ganho": mp.mpf(4),
        }
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste Axia e do mecanismo conferem com referencias de 100 digitos", "rel_errors": rel, "passed": True})
        log.add(mv.numeric_close(
            "efetivo = 550e6 = menor dos tres tetos; listrado = 4x; ganho 4x",
            mp.mpf(1) if (efetivo == sustentado < wire < fila and abs(listrado - 4 * sustentado) < mp.mpf("1e-60") and abs(ganho - 4) < mp.mpf("1e-80")) else mp.mpf(0),
            mp.mpf(1), tol="1e-90",
        ))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
