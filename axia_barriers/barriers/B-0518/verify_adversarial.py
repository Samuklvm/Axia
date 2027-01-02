#!/usr/bin/env python3
"""B-0518 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270518
RANDOM_CASES = 1100
PARAM_SPEC = {'lr': {'dist': 'uniform', 'lo': 0.1, 'hi': 10.0}, 'steps': {'dist': 'int', 'lo': 10, 'hi': 100000}, 'replay': {'dist': 'uniform', 'lo': 1.0, 'hi': 100.0}, 'buffer': {'dist': 'uniform', 'lo': 2000.0, 'hi': 100000.0}, 'replay_axia': {'dist': 'uniform', 'lo': 101.0, 'hi': 900.0}}
DEFAULTS = {'lr': 1.0, 'steps': 1000.0, 'replay': 100.0, 'buffer': 1000.0, 'replay_axia': 400.0}
OUTPUTS = [('drift_base', 'lr / 1000 * steps * (1 - replay / buffer)'), ('drift_axia', 'lr / 1000 * steps * (1 - replay_axia / buffer)'), ('fator_esquecimento', '1 - replay / buffer'), ('fator_axia', '1 - replay_axia / buffer'), ('ganho', '(lr / 1000 * steps * (1 - replay / buffer)) / (lr / 1000 * steps * (1 - replay_axia / buffer))')]
INVARIANTS = ['drift_base > 0.0', 'drift_axia > 0.0', 'fator_esquecimento > 0.0', 'fator_esquecimento < 1.0', 'fator_axia > 0.0', 'ganho > 0.0']
BOUNDARIES = [{'lr': 1, 'steps': 1000, 'replay': 100, 'buffer': 1000, 'replay_axia': 400}, {'lr': 10, 'steps': 100000, 'replay': 100, 'buffer': 100000, 'replay_axia': 900}, {'lr': 0.1, 'steps': 10, 'replay': 1, 'buffer': 100, 'replay_axia': 50}]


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
    log = mv.EvidenceLog("B-0518:L4_adversarial")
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
