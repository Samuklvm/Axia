#!/usr/bin/env python3
"""B-0673 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270673
RANDOM_CASES = 1100
PARAM_SPEC = {'catalogo': {'dist': 'choice', 'values': [1000, 5000, 10000]}, 'desconhecidos': {'dist': 'int', 'lo': 100, 'hi': 900}, 'fator': {'dist': 'int', 'lo': 2, 'hi': 8}}
DEFAULTS = {'catalogo': 10000.0, 'desconhecidos': 2000.0, 'fator': 4.0}
OUTPUTS = [('lacuna_base', 'desconhecidos / catalogo'), ('lacuna_axia', 'desconhecidos / (catalogo * fator)'), ('cobertura_base', '1 - desconhecidos / catalogo'), ('cobertura_axia', '1 - desconhecidos / (catalogo * fator)'), ('ganho', '(desconhecidos / catalogo) / (desconhecidos / (catalogo * fator))')]
INVARIANTS = ['lacuna_base > 0.0', 'lacuna_axia > 0.0', 'lacuna_axia < lacuna_base', 'cobertura_axia > cobertura_base', 'cobertura_base > 0.0', 'lacuna_base < 1.0', 'ganho > 1.0']
BOUNDARIES = [{'catalogo': 10000, 'desconhecidos': 2000, 'fator': 4}, {'catalogo': 1000, 'desconhecidos': 900, 'fator': 8}, {'catalogo': 5000, 'desconhecidos': 100, 'fator': 2}]


def sample(rng, spec):
    out = {}
    for name, cfg in spec.items():
        d = cfg["dist"]
        if d == "log":
            out[name] = 10.0 ** rng.uniform(cfg["lo"], cfg["hi"])
        elif d == "uniform":
            out[name] = rng.uniform(cfg["lo"], cfg["hi"])
        elif d == "int":
            out[name] = rng.randint(cfg["lo"], cfg["hi"])
        elif d == "choice":
            out[name] = rng.choice(cfg["values"])
        else:
            raise ValueError(d)
    return out


def evaluate(params):
    env = dict(DEFAULTS)
    env.update(params)
    ns = {"min": min, "max": max, "abs": abs, "__builtins__": {}}
    for name, expr in OUTPUTS:
        val = eval(expr, ns, env)
        if not isinstance(val, (int, float)) or not math.isfinite(val):
            raise mv.VerificationError(f"non-finite output {name} for {params}")
        env[name] = val
    for inv in INVARIANTS:
        if not eval(inv, ns, env):
            raise mv.VerificationError(f"invariant failed: {inv} for {params} env={env}")
    return env


def main():
    log = mv.EvidenceLog("B-0673:L4_adversarial")
    rng = random.Random(SEED)
    total = 0
    for _ in range(RANDOM_CASES):
        evaluate(sample(rng, PARAM_SPEC))
        total += 1
    for params in BOUNDARIES:
        evaluate(params)
        total += 1
    if total < 1000:
        raise mv.VerificationError("adversarial battery below 1000 cases")
    log.add({
        "kind": "adversarial_battery",
        "label": f"{total} casos ({RANDOM_CASES} aleatorios com seed {SEED} + {len(BOUNDARIES)} fronteiras) contra {len(INVARIANTS)} invariantes",
        "seed": SEED,
        "total_cases": total,
        "invariants": INVARIANTS,
        "outputs_tested": [n for n, _ in OUTPUTS],
        "passed": True,
    })
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
