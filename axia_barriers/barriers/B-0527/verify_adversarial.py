#!/usr/bin/env python3
"""B-0527 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270527
RANDOM_CASES = 1100
PARAM_SPEC = {'range_norm': {'dist': 'uniform', 'lo': 0.5, 'hi': 20.0}, 'outlier': {'dist': 'uniform', 'lo': 1.0, 'hi': 500.0}, 'levels2': {'dist': 'int', 'lo': 1, 'hi': 7}, 'levels4': {'dist': 'int', 'lo': 7, 'hi': 63}}
DEFAULTS = {'range_norm': 6.0, 'outlier': 60.0, 'levels2': 3.0, 'levels4': 15.0}
OUTPUTS = [('range_total', 'range_norm + outlier'), ('erro_int4_base', '(range_norm + outlier) / (2 * levels4)'), ('erro_int4_sep', 'range_norm / (2 * levels4)'), ('erro_int2_sep', 'range_norm / (2 * levels2)'), ('ganho', '((range_norm + outlier) / (2 * levels4)) / (range_norm / (2 * levels4))'), ('collision_frac', 'outlier / (range_norm + outlier)')]
INVARIANTS = ['range_total > 0.0', 'erro_int4_base > 0.0', 'erro_int4_sep > 0.0', 'erro_int2_sep > 0.0', 'ganho > 0.0', 'collision_frac > 0.0', 'collision_frac < 1.0']
BOUNDARIES = [{'range_norm': 6, 'outlier': 60, 'levels2': 3, 'levels4': 15}, {'range_norm': 20, 'outlier': 500, 'levels2': 7, 'levels4': 63}, {'range_norm': 0.5, 'outlier': 1, 'levels2': 1, 'levels4': 7}]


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
    log = mv.EvidenceLog("B-0527:L4_adversarial")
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
