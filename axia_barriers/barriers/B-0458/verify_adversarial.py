#!/usr/bin/env python3
"""B-0458 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270458
RANDOM_CASES = 1100
PARAM_SPEC = {'n': {'dist': 'choice', 'values': [16, 64, 256]}, 'taxa': {'dist': 'uniform', 'lo': 0.75, 'hi': 12.0}, 'fator': {'dist': 'int', 'lo': 2, 'hi': 8}}
DEFAULTS = {'n': 64.0, 'taxa': 3.0, 'fator': 12.0}
OUTPUTS = [('custo_base', 'n * n * taxa'), ('custo_axia', '(n / fator) * (n / fator) * taxa'), ('ganho', 'custo_base / custo_axia')]
INVARIANTS = ['custo_base > 0.0', 'custo_axia > 0.0', 'custo_axia < custo_base', 'ganho > 0.0']
BOUNDARIES = [{'n': 64, 'taxa': 3, 'fator': 12}, {'n': 16, 'taxa': 0.75, 'fator': 2}, {'n': 256, 'taxa': 12.0, 'fator': 8}]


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
    log = mv.EvidenceLog("B-0458:L4_adversarial")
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
