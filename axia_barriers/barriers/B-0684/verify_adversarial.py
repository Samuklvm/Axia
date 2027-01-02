#!/usr/bin/env python3
"""B-0684 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270684
RANDOM_CASES = 1100
PARAM_SPEC = {'passos': {'dist': 'int', 'lo': 20, 'hi': 200}, 'taxa': {'dist': 'uniform', 'lo': 0.01, 'hi': 0.1}, 'fator': {'dist': 'int', 'lo': 2, 'hi': 8}}
DEFAULTS = {'passos': 100.0, 'taxa': 0.05, 'fator': 4.0}
OUTPUTS = [('entropia_base_frac', '1 / (1 + passos * taxa)'), ('entropia_axia_frac', '1 / (1 + passos * taxa / fator)'), ('colapso_base', 'passos * taxa'), ('ganho', '(1 / (1 + passos * taxa / fator)) / (1 / (1 + passos * taxa))')]
INVARIANTS = ['entropia_base_frac > 0.0', 'entropia_base_frac < 1.0', 'entropia_axia_frac > entropia_base_frac', 'entropia_axia_frac <= 1.0', 'colapso_base > 0.0', 'ganho > 0.0']
BOUNDARIES = [{'passos': 100, 'taxa': 0.05, 'fator': 4}, {'passos': 200, 'taxa': 0.1, 'fator': 8}, {'passos': 20, 'taxa': 0.01, 'fator': 2}]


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
    log = mv.EvidenceLog("B-0684:L4_adversarial")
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
