#!/usr/bin/env python3
"""B-0629 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270629
RANDOM_CASES = 1100
PARAM_SPEC = {'shatter': {'dist': 'uniform', 'lo': 0.05, 'hi': 0.2}, 'width': {'dist': 'int', 'lo': 50, 'hi': 500}, 'shatter_axia': {'dist': 'uniform', 'lo': 0.001, 'hi': 0.02}}
DEFAULTS = {'shatter': 0.1, 'width': 100.0, 'shatter_axia': 0.01}
OUTPUTS = [('snr_base', '1 / (1 + shatter * width)'), ('snr_axia', '1 / (1 + shatter_axia * width)'), ('ruido_base', 'shatter * width'), ('ganho', '(1 / (1 + shatter_axia * width)) / (1 / (1 + shatter * width))')]
INVARIANTS = ['snr_base > 0.0', 'snr_base <= 1.0', 'snr_axia > snr_base', 'snr_axia <= 1.0', 'ruido_base > 0.0', 'ganho > 0.0']
BOUNDARIES = [{'shatter': 0.1, 'width': 100, 'shatter_axia': 0.01}, {'shatter': 0.2, 'width': 500, 'shatter_axia': 0.001}, {'shatter': 0.05, 'width': 50, 'shatter_axia': 0.02}]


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
    log = mv.EvidenceLog("B-0629:L4_adversarial")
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
