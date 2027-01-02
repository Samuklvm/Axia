#!/usr/bin/env python3
"""B-0505 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270505
RANDOM_CASES = 1100
PARAM_SPEC = {'d': {'dist': 'int', 'lo': 20, 'hi': 2000}, 'd_intr': {'dist': 'int', 'lo': 1, 'hi': 20}, 'log_ratio': {'dist': 'uniform', 'lo': 0.1, 'hi': 10.0}}
DEFAULTS = {'d': 200.0, 'd_intr': 10.0, 'log_ratio': 2.0}
OUTPUTS = [('amplificacao', 'd / d_intr'), ('x_ambiente', 'd * log_ratio'), ('frac_casca', '(d * log_ratio) / (d * log_ratio + 1)'), ('frac_intrinseca', '(d_intr * log_ratio) / (d_intr * log_ratio + 1)'), ('ganho_axia', '(d * log_ratio) / (d_intr * log_ratio)')]
INVARIANTS = ['amplificacao > 0.0', 'x_ambiente > 0.0', 'frac_casca > 0.0', 'frac_casca < 1.0', 'frac_intrinseca > 0.0', 'frac_intrinseca <= 1.0', 'ganho_axia > 0.0']
BOUNDARIES = [{'d': 200, 'd_intr': 10, 'log_ratio': 2}, {'d': 2000, 'd_intr': 1, 'log_ratio': 10}, {'d': 20, 'd_intr': 20, 'log_ratio': 0.1}]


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
    log = mv.EvidenceLog("B-0505:L4_adversarial")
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
