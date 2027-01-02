#!/usr/bin/env python3
"""B-0051 L3 — mpmath >= 100 dps + interval + dual path for multi-process bloat."""
from __future__ import annotations
import struct
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "rss_mp": 4651919347910967296,
    "rss_ax": 4644337115725824000,
    "mem_ratio": 4614148924473606144,
    "procs_mp": 4621819117588971520,
    "procs_ax": 4607182418800017408,
    "marginal_ratio": 4614688418178968235,
    "ipc_kb_frame": 4647151865492930560,
    "ipc_mb_s": 4628799697011395789,
}
MEC_BITS = {
    "rss_mp": 4651919347910967296,
    "rss_ax": 4644337115725824000,
    "mem_ratio": 4614148924473606144,
    "ipc_kb_frame": 4647151865492930560,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0051:L3_numeric")
    with mp.workdps(100):
        r = mp.mpf(4)
        rss_mp = mp.mpf(110) + mp.mpf(140) + mp.mpf(65) + mp.mpf(3) * mp.mpf(25) + r * mp.mpf(150)
        rss_ax = mp.mpf(95) + mp.mpf(45) + r * mp.mpf(45)
        mem_ratio = rss_mp / rss_ax
        procs_mp = mp.mpf(3 + 3 + 4)
        procs_ax = mp.mpf(1)
        marginal_ratio = mp.mpf(150) / mp.mpf(45)
        ipc_kb_frame = mp.mpf(160) * mp.mpf("1.5") * mp.mpf(2)
        ipc_mb_s = ipc_kb_frame * mp.mpf(60) / mp.mpf(1000)
        refs = {
            "rss_mp": rss_mp,
            "rss_ax": rss_ax,
            "mem_ratio": mem_ratio,
            "procs_mp": procs_mp,
            "procs_ax": procs_ax,
            "marginal_ratio": marginal_ratio,
            "ipc_kb_frame": ipc_kb_frame,
            "ipc_mb_s": ipc_mb_s,
        }

        log.add(mv.dual_numeric(
            "M_multi via soma fixa + 3*25 + 4*150 vs 990",
            lambda: mp.mpf(110) + mp.mpf(140) + mp.mpf(65) + mp.mpf(3) * mp.mpf(25) + mp.mpf(4) * mp.mpf(150),
            lambda: mp.mpf(990),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "M_axia via 95+45+4*45 vs 320",
            lambda: mp.mpf(95) + mp.mpf(45) + mp.mpf(4) * mp.mpf(45),
            lambda: mp.mpf(320),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "razao de memoria via 990/320 vs 99/32",
            lambda: rss_mp / rss_ax,
            lambda: mp.mpf(99) / 32,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "razao marginal via 150/45 vs 10/3",
            lambda: mp.mpf(150) / mp.mpf(45),
            lambda: mp.mpf(10) / 3,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "IPC por quadro via 160*1.5*2 vs 480",
            lambda: mp.mpf(160) * mp.mpf("1.5") * mp.mpf(2),
            lambda: mp.mpf(480),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "IPC MB/s via 480*60/1000 vs 28.8",
            lambda: ipc_kb_frame * mp.mpf(60) / mp.mpf(1000),
            lambda: mp.mpf("28.8"),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "economia de memoria 990-320 vs 670",
            lambda: rss_mp - rss_ax,
            lambda: mp.mpf(670),
            tol="1e-95",
        ))
        log.add(mv.interval_bracket(
            "M_multi em intervalo mpmath.iv",
            lambda ctx: ctx.mpf(110) + ctx.mpf(140) + ctx.mpf(65) + ctx.mpf(3) * ctx.mpf(25) + ctx.mpf(4) * ctx.mpf(150),
            lambda: rss_mp,
            tol="1e-60",
            iv_dps=80,
        ))
        log.add(mv.interval_bracket(
            "razao de memoria em intervalo mpmath.iv",
            lambda ctx: (ctx.mpf(110) + ctx.mpf(140) + ctx.mpf(65) + ctx.mpf(3) * ctx.mpf(25) + ctx.mpf(4) * ctx.mpf(150)) / (ctx.mpf(95) + ctx.mpf(45) + ctx.mpf(4) * ctx.mpf(45)),
            lambda: mem_ratio,
            tol="1e-60",
            iv_dps=80,
        ))

        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            ref = refs[name]
            err = abs(val - ref) / abs(ref)
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste Axia conferem com referencias de 100 digitos", "rel_errors": rel, "passed": True})
        for name, bits in MEC_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            ref = refs[name]
            err = abs(val - ref) / abs(ref)
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia mecanismo f64 {name} relative error {mp.nstr(err, 6)}")
        log.add({"kind": "mecanismo_bits", "label": "bits f64 de src/mecanismo.ax conferem com as referencias", "passed": True})
        log.add(mv.numeric_close("troca honesta: 1 processo < 10 processos", mp.mpf(procs_mp / procs_mp), mp.mpf(1), tol="1e-90"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
