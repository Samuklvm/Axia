#!/usr/bin/env python3
"""B-0620 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270620
RANDOM_CASES = 1100
PARAM_SPEC = {'d': {'dist': 'choice', 'values': [256, 512, 1024]}, 'collapse': {'dist': 'uniform', 'lo': 0.05, 'hi': 0.2}, 'layers': {'dist': 'int', 'lo': 10, 'hi': 50}, 'collapse_axia': {'dist': 'uniform', 'lo': 0.001, 'hi': 0.02}}
DEFAULTS = {'d': 512.0, 'collapse': 0.1, 'layers': 20.0, 'collapse_axia': 0.01}
OUTPUTS = [('rank_base', 'd / (1 + collapse * layers)'), ('rank_axia', 'd / (1 + collapse_axia * layers)'), ('frac_rank_base', '1 / (1 + collapse * layers)'), ('ganho', '(d / (1 + collapse_axia * layers)) / (d / (1 + collapse * layers))')]
INVARIANTS = ['rank_base > 0.0', 'rank_axia > rank_base', 'rank_axia <= d + 1e-9', 'frac_rank_base > 0.0', 'ganho > 0.0']
BOUNDARIES = [{'d': 512, 'collapse': 0.1, 'layers': 20, 'collapse_axia': 0.01}, {'d': 256, 'collapse': 0.2, 'layers': 50, 'collapse_axia': 0.001}, {'d': 1024, 'collapse': 0.05, 'layers': 10, 'collapse_axia': 0.02}]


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
    log = mv.EvidenceLog("B-0620:L4_adversarial")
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
