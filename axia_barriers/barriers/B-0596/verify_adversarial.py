#!/usr/bin/env python3
"""B-0596 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270596
RANDOM_CASES = 1100
PARAM_SPEC = {'levels_base': {'dist': 'choice', 'values': [2, 3, 4]}, 'levels_axia': {'dist': 'choice', 'values': [8, 16]}, 'levels_full': {'dist': 'choice', 'values': [16, 32]}}
DEFAULTS = {'levels_base': 2.0, 'levels_axia': 16.0, 'levels_full': 16.0}
OUTPUTS = [('cap_base', 'levels_base / levels_full'), ('cap_axia', 'levels_axia / levels_full'), ('bits_ganhos', 'levels_axia / levels_base'), ('ganho', '(levels_axia / levels_full) / (levels_base / levels_full)')]
INVARIANTS = ['cap_base > 0.0', 'cap_base <= 1.0', 'cap_axia > 0.0', 'cap_axia <= 1.0', 'cap_axia >= cap_base - 1e-9', 'bits_ganhos >= 1.0 - 1e-9', 'ganho >= 1.0 - 1e-9']
BOUNDARIES = [{'levels_base': 2, 'levels_axia': 16, 'levels_full': 16}, {'levels_base': 4, 'levels_axia': 8, 'levels_full': 32}, {'levels_base': 3, 'levels_axia': 16, 'levels_full': 32}]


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
    log = mv.EvidenceLog("B-0596:L4_adversarial")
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
