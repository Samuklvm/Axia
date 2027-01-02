#!/usr/bin/env python3
"""B-0575 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270575
RANDOM_CASES = 1100
PARAM_SPEC = {'ratio': {'dist': 'uniform', 'lo': 60.0, 'hi': 90.0}, 'safe': {'dist': 'uniform', 'lo': 20.0, 'hi': 50.0}, 'ratio_axia': {'dist': 'uniform', 'lo': 5.0, 'hi': 30.0}, 'base': {'dist': 'uniform', 'lo': 0.5, 'hi': 5.0}, 'k': {'dist': 'uniform', 'lo': 1.0, 'hi': 10.0}}
DEFAULTS = {'ratio': 50.0, 'safe': 30.0, 'ratio_axia': 25.0, 'base': 1.0, 'k': 4.0}
OUTPUTS = [('excesso_base', 'max(0, ratio - safe)'), ('excesso_axia', 'max(0, ratio_axia - safe)'), ('erro_base', 'base + k * max(0, ratio - safe) / 100'), ('erro_axia', 'base + k * max(0, ratio_axia - safe) / 100'), ('ganho', '(base + k * max(0, ratio - safe) / 100) / (base + k * max(0, ratio_axia - safe) / 100)')]
INVARIANTS = ['excesso_base > 0.0', 'excesso_axia >= 0.0', 'erro_base > base', 'erro_axia >= base', 'erro_axia <= erro_base + 1e-9', 'ganho >= 1.0 - 1e-9']
BOUNDARIES = [{'ratio': 50, 'safe': 30, 'ratio_axia': 25, 'base': 1, 'k': 4}, {'ratio': 90, 'safe': 20, 'ratio_axia': 30, 'base': 5, 'k': 10}, {'ratio': 60, 'safe': 50, 'ratio_axia': 5, 'base': 0.5, 'k': 1}]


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
    log = mv.EvidenceLog("B-0575:L4_adversarial")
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
