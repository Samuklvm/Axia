#!/usr/bin/env python3
"""B-0543 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270543
RANDOM_CASES = 1100
PARAM_SPEC = {'l_train': {'dist': 'int', 'lo': 256, 'hi': 8192}, 'l_test': {'dist': 'int', 'lo': 256, 'hi': 131072}, 'base': {'dist': 'uniform', 'lo': 0.5, 'hi': 5.0}, 'fator': {'dist': 'int', 'lo': 2, 'hi': 16}}
DEFAULTS = {'l_train': 2048.0, 'l_test': 8192.0, 'base': 1.0, 'fator': 4.0}
OUTPUTS = [('extrap', 'max(1, l_test / l_train)'), ('erro_base', 'base * max(1, l_test / l_train)'), ('erro_axia', 'base * (1 + (max(1, l_test / l_train) - 1) / fator)'), ('excesso', 'base * (max(1, l_test / l_train) - 1)'), ('ganho', '(base * max(1, l_test / l_train)) / (base * (1 + (max(1, l_test / l_train) - 1) / fator))')]
INVARIANTS = ['extrap >= 1.0', 'erro_base >= base - 1e-9', 'erro_axia >= base - 1e-9', 'erro_axia <= erro_base + 1e-9', 'excesso >= 0.0', 'ganho >= 1.0 - 1e-9']
BOUNDARIES = [{'l_train': 2048, 'l_test': 8192, 'base': 1, 'fator': 4}, {'l_train': 256, 'l_test': 131072, 'base': 5, 'fator': 16}, {'l_train': 8192, 'l_test': 256, 'base': 0.5, 'fator': 2}]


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
    log = mv.EvidenceLog("B-0543:L4_adversarial")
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
