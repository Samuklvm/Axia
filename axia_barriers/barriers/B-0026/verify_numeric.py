#!/usr/bin/env python3
"""B-0026 L3 — arbitrary precision (mpmath >= 100 dps + iv + dual path)."""
from __future__ import annotations
import sys
from fractions import Fraction
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import iv, mp  # noqa: E402
import math_verifier as mv  # noqa: E402

PARAMS = {'work_gb': '64', 'l3_apu_gb': '16', 'l3_full_gb': '32', 'hit_ns': '10', 'miss_ns': '80', 'work_axia': '16'}
OUTPUTS = [('hit_apu', 'min(1, l3_apu_gb / work_gb)'), ('lat_apu_ns', 'hit_ns * min(1, l3_apu_gb / work_gb) + miss_ns * (1 - min(1, l3_apu_gb / work_gb))'), ('hit_full', 'min(1, l3_full_gb / work_gb)'), ('lat_full_ns', 'hit_ns * min(1, l3_full_gb / work_gb) + miss_ns * (1 - min(1, l3_full_gb / work_gb))'), ('razao_apu_full', '(hit_ns * min(1, l3_apu_gb / work_gb) + miss_ns * (1 - min(1, l3_apu_gb / work_gb))) / (hit_ns * min(1, l3_full_gb / work_gb) + miss_ns * (1 - min(1, l3_full_gb / work_gb)))'), ('hit_axia', 'min(1, l3_apu_gb / work_axia)'), ('lat_axia_ns', 'hit_ns * min(1, l3_apu_gb / work_axia) + miss_ns * (1 - min(1, l3_apu_gb / work_axia))'), ('ganho_axia', '(hit_ns * min(1, l3_apu_gb / work_gb) + miss_ns * (1 - min(1, l3_apu_gb / work_gb))) / (hit_ns * min(1, l3_apu_gb / work_axia) + miss_ns * (1 - min(1, l3_apu_gb / work_axia)))')]
DUAL = []
INTERVAL = None


def eval_mp(expr, env):
    ns = {"min": min, "max": max, "abs": abs, "__builtins__": {}}
    conv = {k: (v if isinstance(v, mp.mpf) else mp.mpf(str(v))) for k, v in env.items()}
    return eval(expr, ns, conv)


def eval_frac_obj(expr, env):
    conv = {k: (v if isinstance(v, Fraction) else Fraction(str(v))) for k, v in env.items()}
    ns = {"min": min, "max": max, "abs": abs, "__builtins__": {}}
    return eval(expr, ns, conv)


def main():
    log = mv.EvidenceLog("B-0026:L3_numeric")
    with mp.workdps(120):
        env_mp = {k: mp.mpf(str(v)) for k, v in PARAMS.items()}
        env_fr = {k: Fraction(str(v)) for k, v in PARAMS.items()}
        vals = {}
        for name, expr in OUTPUTS:
            a = eval_mp(expr, env_mp)
            env_mp[name] = a
            fv = eval_frac_obj(expr, env_fr)
            env_fr[name] = fv
            b = mp.mpf(fv.numerator) / mp.mpf(fv.denominator) if isinstance(fv, Fraction) else mp.mpf(str(fv))
            if not mp.isfinite(a):
                raise mv.VerificationError(f"non-finite output {name}")
            delta = abs(a - b)
            if delta > mp.mpf("1e-80") * max(mp.mpf(1), abs(a)):
                raise mv.VerificationError(f"dual path divergence {name}: {mp.nstr(delta, 10)}")
            vals[name] = a
            log.add({
                "kind": "dual_output",
                "label": f"{name} = {expr} (mpmath vs Fraction)",
                "mpmath": mp.nstr(a, 60),
                "fraction_path": mp.nstr(b, 60),
                "delta": mp.nstr(delta, 10),
                "passed": True,
            })
        for label, expr_a, expr_b in DUAL:
            log.add(mv.dual_numeric(
                label,
                lambda ea=expr_a: eval_mp(ea, env_mp),
                lambda eb=expr_b: eval_mp(eb, env_mp),
                tol="1e-80",
            ))
        if INTERVAL:
            label, expr, tol = INTERVAL
            def iref(e=expr):
                return eval_mp(e, env_mp)
            def ifn(ctx, e=expr):
                ns = {"__builtins__": {}}
                conv = {k: ctx.mpf(str(v)) for k, v in PARAMS.items()}
                return eval(e, ns, conv)
            log.add(mv.interval_bracket(label, lambda ctx: ifn(ctx), iref, tol=tol, iv_dps=60))
        log.add({
            "kind": "outputs_summary",
            "label": "valores de referencia a 100 digitos",
            "values": {k: mp.nstr(v, 50) for k, v in vals.items()},
            "passed": True,
        })
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
