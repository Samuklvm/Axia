#!/usr/bin/env python3
"""B-0014 L3 — mpmath 140 dps + interval + dual path for the data wall."""
from __future__ import annotations
import struct
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

BITS = [
    4793470403894837248,  # H = 3e12
    4981134201117475472,  # C = 1e25 (f64)
    4778545258417927174,  # N*
    4797742070278709512,  # D*
    4611346000696595759,  # E_req
    4972499530892580672,  # C_wall
    4990513929402062656,  # C_max(4)
    4598535507515466056,  # util = 0.27
    4615522418109962770,  # ganho = 3.7037...
    4805511101934326154,  # D_far
    4618538027054839797,  # E_far
    4626322717216342016,  # k = 20
    4618441417868443648,  # alpha = 6
]
NAMES = ["H", "C", "N", "D", "E_req", "C_wall", "C_max4", "util", "ganho", "D_far", "E_far", "k", "alpha"]


def b2f(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0014:L3_numeric")
    with mp.workdps(140):
        H = mp.mpf(3000000000000)
        C = mp.mpf(10) ** 25
        k = mp.mpf(20)
        alpha = mp.mpf(6)
        N = mp.sqrt(C / (alpha * k))
        D = k * N
        E_req = D / H
        C_wall = alpha * (H / k) * H
        C_max4 = alpha * (4 * H / k) * (4 * H)
        util = C_wall / C
        ganho = C / C_wall
        C_far = mp.mpf(10) ** 26
        D_far = mp.sqrt((k / alpha) * C_far)
        E_far = D_far / H

        log.add(mv.numeric_close("E_req^2 = 100/27 exato", E_req ** 2, mp.mpf(100) / 27, tol="1e-120"))
        log.add(mv.numeric_close("E_far^2 = 1000/27 exato", E_far ** 2, mp.mpf(1000) / 27, tol="1e-120"))
        log.add(mv.numeric_close("C_wall = 2.7e24 exato", C_wall, mp.mpf(27) * mp.mpf(10) ** 23, tol="1e-60"))
        log.add(mv.numeric_close("C_max4 = 4.32e25 exato", C_max4, mp.mpf(432) * mp.mpf(10) ** 23, tol="1e-60"))

        log.add(mv.dual_numeric("N*: sqrt(C/120) vs (C/120)^(1/2)", lambda: mp.sqrt(C / (alpha * k)),
                                lambda: (C / (alpha * k)) ** (mp.mpf(1) / 2), tol="1e-120", dps=140))
        log.add(mv.dual_numeric("D*: k*N* vs sqrt(10C/3)", lambda: k * N,
                                lambda: mp.sqrt(mp.mpf(10) * C / 3), tol="1e-120", dps=140))
        log.add(mv.dual_numeric("E_req: D*/H vs sqrt(100/27)", lambda: D / H,
                                lambda: mp.sqrt(mp.mpf(100) / 27), tol="1e-120", dps=140))
        log.add(mv.dual_numeric("C_wall: 6*(H/20)*H vs 0.3*H^2", lambda: alpha * (H / k) * H,
                                lambda: mp.mpf(3) * H ** 2 / 10, tol="1e-120", dps=140))
        log.add(mv.dual_numeric("C_max4: 6*(4H/20)*(4H) vs 16*C_wall", lambda: alpha * (4 * H / k) * (4 * H),
                                lambda: 16 * C_wall, tol="1e-120", dps=140))
        log.add(mv.dual_numeric("ganho: C/C_wall vs 100/27", lambda: C / C_wall,
                                lambda: mp.mpf(100) / 27, tol="1e-120", dps=140))
        log.add(mv.dual_numeric("utilizacao: C_wall/C vs 27/100", lambda: C_wall / C,
                                lambda: mp.mpf(27) / 100, tol="1e-120", dps=140))
        log.add(mv.dual_numeric("E_far: D_far/H vs sqrt(1000/27)", lambda: D_far / H,
                                lambda: mp.sqrt(mp.mpf(1000) / 27), tol="1e-120", dps=140))

        log.add(mv.interval_bracket("interval N*", lambda ctx: ctx.sqrt(ctx.mpf(10) ** 25 / (ctx.mpf(6) * ctx.mpf(20))), lambda: N, tol="1e-70", iv_dps=80, ref_dps=140))
        log.add(mv.interval_bracket("interval D*", lambda ctx: ctx.sqrt(ctx.mpf(10) * ctx.mpf(10) ** 25 / ctx.mpf(3)), lambda: D, tol="1e-60", iv_dps=80, ref_dps=140))
        log.add(mv.interval_bracket("interval E_req", lambda ctx: ctx.sqrt(ctx.mpf(100) / ctx.mpf(27)), lambda: E_req, tol="1e-80", iv_dps=80, ref_dps=140))
        log.add(mv.interval_bracket("interval C_wall", lambda ctx: ctx.mpf(6) * (ctx.mpf(3) * ctx.mpf(10) ** 12 / ctx.mpf(20)) * ctx.mpf(3) * ctx.mpf(10) ** 12, lambda: C_wall, tol="1e-50", iv_dps=80, ref_dps=140))
        log.add(mv.interval_bracket("interval C_max4", lambda ctx: ctx.mpf(6) * (ctx.mpf(12) * ctx.mpf(10) ** 12 / ctx.mpf(20)) * ctx.mpf(12) * ctx.mpf(10) ** 12, lambda: C_max4, tol="1e-50", iv_dps=80, ref_dps=140))
        log.add(mv.interval_bracket("interval ganho", lambda ctx: ctx.mpf(10) ** 25 / (ctx.mpf(6) * (ctx.mpf(3) * ctx.mpf(10) ** 12 / ctx.mpf(20)) * ctx.mpf(3) * ctx.mpf(10) ** 12), lambda: ganho, tol="1e-60", iv_dps=80, ref_dps=140))
        log.add(mv.interval_bracket("interval E_far", lambda ctx: ctx.sqrt(ctx.mpf(1000) / ctx.mpf(27)), lambda: E_far, tol="1e-80", iv_dps=80, ref_dps=140))

        refs = {
            "H": H, "C": C, "N": N, "D": D, "E_req": E_req, "C_wall": C_wall,
            "C_max4": C_max4, "util": util, "ganho": ganho, "D_far": D_far,
            "E_far": E_far, "k": k, "alpha": alpha,
        }
        rel = {}
        for name, bits in zip(NAMES, BITS):
            val = mp.mpf(b2f(bits))
            ref = refs[name]
            err = abs(val - ref) / abs(ref)
            if err > mp.mpf("1e-14"):
                raise mv.VerificationError(f"Axia f64 {name} rel err {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "13 bits f64 do teste Axia conferem com referencias de 140 digitos (erro rel <= 1e-14)", "rel_errors": rel, "passed": True})
        log.add({"kind": "values", "label": "valores principais (140 dps)",
                 "N": mp.nstr(N, 30), "D": mp.nstr(D, 30), "E_req": mp.nstr(E_req, 30),
                 "C_wall": mp.nstr(C_wall, 30), "C_max4": mp.nstr(C_max4, 30),
                 "ganho": mp.nstr(ganho, 30), "E_far": mp.nstr(E_far, 30), "passed": True})
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
