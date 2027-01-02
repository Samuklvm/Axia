#!/usr/bin/env python3
"""B-0660 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270660
RANDOM_CASES = 1100
PARAM_SPEC = {'shift': {'dist': 'uniform', 'lo': 0.02, 'hi': 0.3}, 'passos': {'dist': 'int', 'lo': 5, 'hi': 50}, 'fator': {'dist': 'int', 'lo': 2, 'hi': 8}}
DEFAULTS = {'shift': 0.1, 'passos': 10.0, 'fator': 4.0}
OUTPUTS = [('erro_base', '(shift * passos) / (1 + shift * passos)'), ('erro_axia', '(shift * passos / fator) / (1 + shift * passos / fator)'), ('carga_base', 'shift * passos'), ('ganho', '((shift * passos) / (1 + shift * passos)) / ((shift * passos / fator) / (1 + shift * passos / fator))')]
INVARIANTS = ['erro_base > 0.0', 'erro_base < 1.0', 'erro_axia > 0.0', 'erro_axia < erro_base', 'carga_base > 0.0', 'ganho > 0.0']
BOUNDARIES = [{'shift': 0.1, 'passos': 10, 'fator': 4}, {'shift': 0.3, 'passos': 50, 'fator': 8}, {'shift': 0.02, 'passos': 5, 'fator': 2}]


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
    log = mv.EvidenceLog("B-0660:L4_adversarial")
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
