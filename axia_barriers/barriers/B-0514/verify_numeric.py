#!/usr/bin/env python3
"""B-0514 L3 — arbitrary precision (mpmath >= 100 dps + iv + dual path)."""
from __future__ import annotations
import sys
from fractions import Fraction
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import iv, mp  # noqa: E402
import math_verifier as mv  # noqa: E402

PARAMS = {'desempenho_old': '1', 'plastic': '15', 'reducao': '5'}
OUTPUTS = [('retencao_base', '(1 - plastic / 100) * (1 - plastic / 100) * (1 - plastic / 100) * (1 - plastic / 100) * (1 - plastic / 100)'), ('retencao_axia', '(1 - plastic / reducao / 100) * (1 - plastic / reducao / 100) * (1 - plastic / reducao / 100) * (1 - plastic / reducao / 100) * (1 - plastic / reducao / 100)'), ('old_base', 'desempenho_old * (1 - plastic / 100) * (1 - plastic / 100) * (1 - plastic / 100) * (1 - plastic / 100) * (1 - plastic / 100)'), ('old_axia', 'desempenho_old * (1 - plastic / reducao / 100) * (1 - plastic / reducao / 100) * (1 - plastic / reducao / 100) * (1 - plastic / reducao / 100) * (1 - plastic / reducao / 100)'), ('ganho', '(1 - plastic / reducao / 100) * (1 - plastic / reducao / 100) * (1 - plastic / reducao / 100) * (1 - plastic / reducao / 100) * (1 - plastic / reducao / 100) / ((1 - plastic / 100) * (1 - plastic / 100) * (1 - plastic / 100) * (1 - plastic / 100) * (1 - plastic / 100))')]
DUAL = []
INTERVAL = ('retencao_base em intervalo', '(1 - plastic / 100) * (1 - plastic / 100) * (1 - plastic / 100) * (1 - plastic / 100) * (1 - plastic / 100)', '1e-25')


def eval_mp(expr, env):
    ns = {"min": min, "max": max, "abs": abs, "__builtins__": {}}
    conv = {k: (v if isinstance(v, mp.mpf) else mp.mpf(str(v))) for k, v in env.items()}
    return eval(expr, ns, conv)


def eval_frac_obj(expr, env):
    conv = {k: (v if isinstance(v, Fraction) else Fraction(str(v))) for k, v in env.items()}
    ns = {"min": min, "max": max, "abs": abs, "__builtins__": {}}
    return eval(expr, ns, conv)


def main():
    log = mv.EvidenceLog("B-0514:L3_numeric")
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
