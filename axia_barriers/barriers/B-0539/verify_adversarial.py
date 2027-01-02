#!/usr/bin/env python3
"""B-0539 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270539
RANDOM_CASES = 1100
PARAM_SPEC = {'heads': {'dist': 'int', 'lo': 2, 'hi': 256}, 'redundancia': {'dist': 'uniform', 'lo': 0.0, 'hi': 90.0}, 'redundancia_axia': {'dist': 'uniform', 'lo': 0.0, 'hi': 50.0}}
DEFAULTS = {'heads': 32.0, 'redundancia': 75.0, 'redundancia_axia': 25.0}
OUTPUTS = [('eff_base', '1 + (heads - 1) * (1 - redundancia / 100)'), ('eff_axia', '1 + (heads - 1) * (1 - redundancia_axia / 100)'), ('perda_diversidade', '1 - (1 + (heads - 1) * (1 - redundancia / 100)) / heads'), ('ganho', '(1 + (heads - 1) * (1 - redundancia_axia / 100)) / (1 + (heads - 1) * (1 - redundancia / 100))')]
INVARIANTS = ['eff_base >= 1.0 - 1e-9', 'eff_base <= heads + 1e-9', 'eff_axia >= 1.0 - 1e-9', 'eff_axia <= heads + 1e-9', 'perda_diversidade >= 0.0', 'ganho > 0.0']
BOUNDARIES = [{'heads': 32, 'redundancia': 75, 'redundancia_axia': 25}, {'heads': 256, 'redundancia': 90, 'redundancia_axia': 50}, {'heads': 2, 'redundancia': 0, 'redundancia_axia': 0}]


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
    log = mv.EvidenceLog("B-0539:L4_adversarial")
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
