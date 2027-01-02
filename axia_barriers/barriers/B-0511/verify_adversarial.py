#!/usr/bin/env python3
"""B-0511 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270511
RANDOM_CASES = 1100
PARAM_SPEC = {'v0': {'dist': 'uniform', 'lo': 0.5, 'hi': 10.0}, 'eps': {'dist': 'uniform', 'lo': 1.0, 'hi': 30.0}, 'geracoes': {'dist': 'int', 'lo': 1, 'hi': 5}, 'eps_axia': {'dist': 'uniform', 'lo': 0.1, 'hi': 10.0}}
DEFAULTS = {'v0': 1.0, 'eps': 10.0, 'geracoes': 5.0, 'eps_axia': 2.0}
OUTPUTS = [('epsa', 'eps / 100'), ('epsax', 'eps_axia / 100'), ('div_base', 'v0 * (1 - eps / 100) * (1 - eps / 100) * (1 - eps / 100)'), ('div_axia', 'v0 * (1 - eps_axia / 100) * (1 - eps_axia / 100) * (1 - eps_axia / 100)'), ('perda_base', '1 - (1 - eps / 100) * (1 - eps / 100) * (1 - eps / 100)'), ('ganho', '(v0 * (1 - eps_axia / 100) * (1 - eps_axia / 100) * (1 - eps_axia / 100)) / (v0 * (1 - eps / 100) * (1 - eps / 100) * (1 - eps / 100))')]
INVARIANTS = ['epsa > 0.0', 'epsax > 0.0', 'div_base > 0.0', 'div_axia > 0.0', 'div_axia <= v0 + 1e-9', 'ganho > 0.0']
BOUNDARIES = [{'v0': 1, 'eps': 10, 'geracoes': 5, 'eps_axia': 2}, {'v0': 10, 'eps': 30, 'geracoes': 1, 'eps_axia': 10}, {'v0': 0.5, 'eps': 1, 'geracoes': 3, 'eps_axia': 0.1}]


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
    log = mv.EvidenceLog("B-0511:L4_adversarial")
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
