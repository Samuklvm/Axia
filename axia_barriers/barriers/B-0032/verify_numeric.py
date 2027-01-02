#!/usr/bin/env python3
"""B-0032 L3 — mpmath >=100 dps + interval + dual path for the zRAM CPU ceiling."""
from __future__ import annotations
import struct
import sys
from fractions import Fraction
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "capacidade": 4648840715353194496,
    "ciclos": 4675862313117417472,
    "taxa": 4638144666238189568,
    "deficit": 4594314991293244562,
    "razao_max": 4610720961364379940,
    "tempo_lote": 4576190812696114395,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0032:L3_numeric")
    with mp.workdps(100):
        f = mp.mpf("1200000000")
        D = mp.mpf("140000000")
        P = mp.mpf(4096)
        r = mp.mpf("2.5")
        ram = mp.mpf(256)
        work = mp.mpf(640)
        c = P * (5 + 2 * r)
        taxa = f / (5 + 2 * r) / mp.mpf(1000000)
        cap = ram * r
        U = D * (5 + 2 * r) / f
        deficit = (U - 1) / U
        Rmax = (f / D - 5) / 2
        tempo = 256 * c / f

        log.add(mv.dual_numeric("capacidade logica 256*2.5 vs 640", lambda: ram * r, lambda: mp.mpf(640), tol="1e-95"))
        log.add(mv.dual_numeric("ciclos/pagina P*(5+2r) vs 40960", lambda: c, lambda: mp.mpf(40960), tol="1e-95"))
        log.add(mv.dual_numeric("taxa f/(5+2r)/1e6 vs 120 MB/s", lambda: taxa, lambda: mp.mpf(120), tol="1e-95"))
        log.add(mv.dual_numeric("utilizacao U vs 7/6", lambda: U, lambda: mp.mpf(7) / 6, tol="1e-95"))
        log.add(mv.dual_numeric("deficit 1-1/U vs 1/7", lambda: deficit, lambda: mp.mpf(1) / 7, tol="1e-95"))
        log.add(mv.dual_numeric("Rmax=(f/D-5)/2 vs 25/14", lambda: Rmax, lambda: mp.mpf(25) / 14, tol="1e-95"))
        frac = Fraction(256 * 40960, 1200000000)
        log.add(mv.dual_numeric(
            "tempo lote via Fraction vs mpmath",
            lambda: mp.mpf(frac.numerator) / mp.mpf(frac.denominator),
            lambda: tempo,
            tol="1e-95",
        ))
        log.add(mv.interval_bracket(
            "tempo do lote em intervalo",
            lambda ctx: ctx.mpf(256) * ctx.mpf(4096) * (ctx.mpf(5) + ctx.mpf(2) * ctx.mpf("2.5")) / ctx.mpf(1200000000),
            lambda: tempo,
            tol="1e-30", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "Rmax em intervalo",
            lambda ctx: (ctx.mpf(1200000000) / ctx.mpf(140000000) - ctx.mpf(5)) / ctx.mpf(2),
            lambda: Rmax,
            tol="1e-30", iv_dps=60,
        ))

        refs = {
            "capacidade": cap,
            "ciclos": c,
            "taxa": taxa,
            "deficit": deficit,
            "razao_max": Rmax,
            "tempo_lote": tempo,
        }
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-12"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste Axia conferem com referencias de 100 digitos", "rel_errors": rel, "passed": True})
        log.add(mv.numeric_close("Rmax < 2.5 (razao necessaria)", mp.mpf(1) if Rmax < r else mp.mpf(0), mp.mpf(1), tol="1e-90"))
        log.add(mv.numeric_close("U > 1 (CPU saturada)", mp.mpf(1) if U > 1 else mp.mpf(0), mp.mpf(1), tol="1e-90"))
        log.add(mv.numeric_close("capacidade cobre 640 MiB", mp.mpf(1) if cap == work else mp.mpf(0), mp.mpf(1), tol="1e-90"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
