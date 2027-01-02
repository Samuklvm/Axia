#!/usr/bin/env python3
"""B-0013 L3 — mpmath >= 130 dps + interval + dual path for row-hammer model."""
from __future__ import annotations
import struct
import sys
from fractions import Fraction
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

BITS = [
    4677104761256804352,  # T = 50000
    4696837146684686336,  # H = 1e6
    4624633867356078080,  # flips_base = 15
    0,                    # flips_2x = 0
    0,                    # flips_trr = 0
    4624633867356078080,  # refreshes_base = 15
    4629418941960159232,  # refreshes_2x = 31
    4627730092099895296,  # refreshes_trr = 25
    4679028906605412352,  # R_base = 64000
    4674525306978041856,  # R_2x = 32000
    4675730371722084352,  # R_trr = 40000
]
NAMES = ["T", "H", "flips_base", "flips_2x", "flips_trr",
         "refreshes_base", "refreshes_2x", "refreshes_trr", "R_base", "R_2x", "R_trr"]


def b2f(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def simula(intervalo: int, limiar: int, ciclos: int) -> int:
    d = 0
    flips = 0
    for c in range(ciclos):
        if (c % intervalo) == intervalo - 1:
            d = 0
        d += 1
        if d >= limiar:
            flips += 1
            d = 0
    return flips


def main():
    log = mv.EvidenceLog("B-0013:L3_numeric")
    with mp.workdps(130):
        T, H = mp.mpf(50000), mp.mpf(1000000)
        Rb, R2, Rt = mp.mpf(64000), mp.mpf(32000), mp.mpf(40000)

        # Simulation (independent path) vs formula via floor.
        sim_base = simula(64000, 50000, 1000000)
        sim_2x = simula(32000, 50000, 1000000)
        sim_trr = simula(40000, 50000, 1000000)
        if (sim_base, sim_2x, sim_trr) != (15, 0, 0):
            raise mv.VerificationError(f"simulation mismatch: {(sim_base, sim_2x, sim_trr)}")

        log.add(mv.dual_numeric("flips base: simulacao vs floor(H/R_base)*floor(R_base/T)",
                                lambda: mp.mpf(simula(64000, 50000, 1000000)),
                                lambda: mp.floor(H / Rb) * mp.floor(Rb / T), tol="1e-100", dps=130))
        log.add(mv.dual_numeric("flips refresh 2x: simulacao vs 0 (R_2x < T)",
                                lambda: mp.mpf(simula(32000, 50000, 1000000)), lambda: mp.mpf(0), tol="1e-100", dps=130))
        log.add(mv.dual_numeric("flips TRR: simulacao vs 0 (R_trr < T)",
                                lambda: mp.mpf(simula(40000, 50000, 1000000)), lambda: mp.mpf(0), tol="1e-100", dps=130))
        log.add(mv.dual_numeric("refreshes base: floor(1e6/64000) vs divisao inteira",
                                lambda: mp.floor(H / Rb), lambda: mp.mpf(1000000 // 64000), tol="1e-100", dps=130))
        log.add(mv.dual_numeric("refreshes 2x: floor(1e6/32000) vs divisao inteira",
                                lambda: mp.floor(H / R2), lambda: mp.mpf(1000000 // 32000), tol="1e-100", dps=130))
        log.add(mv.dual_numeric("refreshes TRR: floor(1e6/40000) vs 25",
                                lambda: mp.floor(H / Rt), lambda: mp.mpf(25), tol="1e-100", dps=130))

        log.add(mv.interval_bracket("interval H/R_base", lambda ctx: ctx.mpf(1000000) / ctx.mpf(64000), lambda: H / Rb, tol="1e-80", iv_dps=70, ref_dps=130))
        log.add(mv.interval_bracket("interval T/R_base", lambda ctx: ctx.mpf(50000) / ctx.mpf(64000), lambda: T / Rb, tol="1e-80", iv_dps=70, ref_dps=130))
        log.add(mv.interval_bracket("interval T/R_2x", lambda ctx: ctx.mpf(50000) / ctx.mpf(32000), lambda: T / R2, tol="1e-80", iv_dps=70, ref_dps=130))
        log.add(mv.interval_bracket("interval T/R_trr", lambda ctx: ctx.mpf(50000) / ctx.mpf(40000), lambda: T / Rt, tol="1e-80", iv_dps=70, ref_dps=130))
        log.add(mv.interval_bracket("interval C(72,2)", lambda ctx: ctx.mpf(72) * ctx.mpf(71) / ctx.mpf(2), lambda: mp.mpf(2556), tol="1e-80", iv_dps=70, ref_dps=130))
        log.add(mv.interval_bracket("interval 2^7-1", lambda ctx: ctx.mpf(2) ** 7 - 1, lambda: mp.mpf(127), tol="1e-80", iv_dps=70, ref_dps=130))

        log.add(mv.numeric_close("T = 50000", T, mp.mpf(50000), tol="1e-100"))
        log.add(mv.numeric_close("flips base = 15", mp.mpf(sim_base), mp.mpf(15), tol="1e-100"))
        log.add(mv.numeric_close("flips mitigados = 0", mp.mpf(sim_2x + sim_trr), mp.mpf(0), tol="1e-100"))

        refs = {
            "T": T, "H": H, "flips_base": mp.mpf(15), "flips_2x": mp.mpf(0), "flips_trr": mp.mpf(0),
            "refreshes_base": mp.mpf(15), "refreshes_2x": mp.mpf(31), "refreshes_trr": mp.mpf(25),
            "R_base": Rb, "R_2x": R2, "R_trr": Rt,
        }
        rel = {}
        for name, bits in zip(NAMES, BITS):
            val = mp.mpf(b2f(bits))
            ref = refs[name]
            if ref == 0:
                if val != 0:
                    raise mv.VerificationError(f"Axia f64 {name} expected zero got {mp.nstr(val, 8)}")
                err = mp.mpf(0)
            else:
                err = abs(val - ref) / abs(ref)
                if err > mp.mpf("1e-15"):
                    raise mv.VerificationError(f"Axia f64 {name} rel err {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "11 bits f64 do teste Axia conferem com referencias exatas de 130 digitos",
                 "rel_errors": rel, "passed": True})
        log.add({"kind": "values", "label": "valores principais (130 dps)",
                 "T": mp.nstr(T, 20), "H": mp.nstr(H, 20), "flips_base": 15, "flips_2x": 0, "flips_trr": 0,
                 "refreshes": [15, 31, 25], "C72_2": 2556, "passed": True})
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
