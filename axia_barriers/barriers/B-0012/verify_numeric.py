#!/usr/bin/env python3
"""B-0012 L3 — mpmath >= 130 dps + interval + dual path for write endurance."""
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
    4621819117588971520,  # wa_base = 10
    4608308318706860032,  # wa_mec = 1.25
    4832151293936009216,  # bruto = 1.099511627776e15
    4816881276449456128,  # host_base = 1.099511627776e14
    4830392075331567616,  # host_mec = 8.796093022208e14
    4620693217682128896,  # ganho = 8
    4637437542182403515,  # tbw_base
    4650948341064515003,  # tbw_mec
    4637437542182403515,  # dias_base
    4650948341064515003,  # dias_mec
    4733072102133858304,  # apagamentos = 262144000
    4688247212092686336,  # blocos = 262144
]
NAMES = ["wa_base", "wa_mec", "bruto", "host_base", "host_mec", "ganho",
         "tbw_base", "tbw_mec", "dias_base", "dias_mec", "apagamentos", "blocos"]


def b2f(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0012:L3_numeric")
    with mp.workdps(130):
        two = mp.mpf(2)
        setor = mp.mpf(4096)
        pagina = mp.mpf(16384)
        bloco = mp.mpf(4194304)
        cap = two ** 40
        e = mp.mpf(1000)
        u_exact = mp.mpf(3) / 5
        bruto = cap * e
        wa_base_a = (pagina / setor) * (1 / (1 - u_exact))
        wa_base_b = (pagina / setor) * (mp.mpf(5) / mp.mpf(2))
        wa_mec = mp.mpf(5) / 4
        host_base = bruto / wa_base_a
        host_mec = bruto / wa_mec
        ganho = host_mec / host_base
        dez12 = mp.mpf(10) ** 12
        tbw_base = host_base / dez12
        tbw_mec = host_mec / dez12
        apag = (cap / bloco) * e
        blocos = cap / bloco

        log.add(mv.numeric_close("C = 2^40 = 1 TiB exato", cap, mp.mpf(1099511627776), tol="1e-100"))
        log.add(mv.numeric_close("bruto = 1099511627776000", bruto, mp.mpf(1099511627776000), tol="1e-40"))
        log.add(mv.numeric_close("host_base = 109951162777600", host_base, mp.mpf(109951162777600), tol="1e-40"))
        log.add(mv.numeric_close("host_mec = 879609302220800", host_mec, mp.mpf(879609302220800), tol="1e-40"))
        log.add(mv.numeric_close("apagamentos = 262144000", apag, mp.mpf(262144000), tol="1e-100"))
        log.add(mv.numeric_close("blocos = 262144", blocos, mp.mpf(262144), tol="1e-100"))

        log.add(mv.dual_numeric("WA base: pagina/setor * 1/(1-u) vs 4*(5/2)", lambda: wa_base_a, lambda: wa_base_b, tol="1e-110", dps=130))
        log.add(mv.dual_numeric("ganho: host_mec/host_base vs wa_base/wa_mec", lambda: host_mec / host_base, lambda: wa_base_a / wa_mec, tol="1e-110", dps=130))
        log.add(mv.dual_numeric("TBW base via bytes/1e12 vs fracao exata", lambda: tbw_base,
                                lambda: mp.mpf(109951162777600) / (mp.mpf(10) ** 12), tol="1e-100", dps=130))
        log.add(mv.dual_numeric("TBW mec via bytes/1e12 vs fracao exata", lambda: tbw_mec,
                                lambda: mp.mpf(879609302220800) / (mp.mpf(10) ** 12), tol="1e-100", dps=130))
        f_host_base = Fraction(109951162777600)
        f_host_mec = Fraction(879609302220800)
        log.add(mv.dual_numeric("host_base via Fraction vs mpmath", lambda: mp.mpf(f_host_base.numerator) / f_host_base.denominator,
                                lambda: host_base, tol="1e-100", dps=130))
        log.add(mv.dual_numeric("host_mec via Fraction vs mpmath", lambda: mp.mpf(f_host_mec.numerator) / f_host_mec.denominator,
                                lambda: host_mec, tol="1e-100", dps=130))

        log.add(mv.interval_bracket("interval WA base", lambda ctx: (ctx.mpf(16384) / ctx.mpf(4096)) / (ctx.mpf(1) - ctx.mpf(3) / ctx.mpf(5)), lambda: wa_base_a, tol="1e-60", iv_dps=70, ref_dps=130))
        log.add(mv.interval_bracket("interval host_base", lambda ctx: ctx.mpf(2) ** 40 * ctx.mpf(1000) / (ctx.mpf(4) / (ctx.mpf(1) - ctx.mpf(3) / ctx.mpf(5))), lambda: host_base, tol="1e-50", iv_dps=70, ref_dps=130))
        log.add(mv.interval_bracket("interval host_mec", lambda ctx: ctx.mpf(2) ** 40 * ctx.mpf(1000) * ctx.mpf(4) / ctx.mpf(5), lambda: host_mec, tol="1e-50", iv_dps=70, ref_dps=130))
        log.add(mv.interval_bracket("interval ganho", lambda ctx: (ctx.mpf(4) * ctx.mpf(5) / ctx.mpf(2)) / (ctx.mpf(5) / ctx.mpf(4)), lambda: ganho, tol="1e-60", iv_dps=70, ref_dps=130))
        log.add(mv.interval_bracket("interval TBW mec", lambda ctx: ctx.mpf(2) ** 40 * ctx.mpf(1000) * ctx.mpf(4) / ctx.mpf(5) / ctx.mpf(10) ** 12, lambda: tbw_mec, tol="1e-60", iv_dps=70, ref_dps=130))

        refs = {
            "wa_base": wa_base_a, "wa_mec": wa_mec, "bruto": bruto,
            "host_base": host_base, "host_mec": host_mec, "ganho": ganho,
            "tbw_base": tbw_base, "tbw_mec": tbw_mec, "dias_base": tbw_base,
            "dias_mec": tbw_mec, "apagamentos": apag, "blocos": blocos,
        }
        rel = {}
        for name, bits in zip(NAMES, BITS):
            val = mp.mpf(b2f(bits))
            ref = refs[name]
            err = abs(val - ref) / abs(ref)
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} rel err {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "12 bits f64 do teste Axia conferem com referencias de 130 digitos",
                 "rel_errors": rel, "passed": True})
        log.add({"kind": "values", "label": "valores principais (130 dps)",
                 "wa_base": mp.nstr(wa_base_a, 30), "wa_mec": mp.nstr(wa_mec, 30),
                 "bruto": mp.nstr(bruto, 30), "host_base": mp.nstr(host_base, 30),
                 "host_mec": mp.nstr(host_mec, 30), "tbw_mec": mp.nstr(tbw_mec, 30), "passed": True})
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
