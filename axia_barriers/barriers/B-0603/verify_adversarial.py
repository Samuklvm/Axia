#!/usr/bin/env python3
"""B-0603 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270603
RANDOM_CASES = 1100
PARAM_SPEC = {'vocab': {'dist': 'choice', 'values': [32000, 50000, 128000]}, 'levels': {'dist': 'choice', 'values': [4, 8, 16]}, 'levels_axia': {'dist': 'choice', 'values': [128, 256, 512]}}
DEFAULTS = {'vocab': 50000.0, 'levels': 16.0, 'levels_axia': 256.0}
OUTPUTS = [('carga_base', 'vocab / levels'), ('carga_axia', 'vocab / levels_axia'), ('razao_precisao', 'levels_axia / levels'), ('ganho', '(vocab / levels) / (vocab / levels_axia)')]
INVARIANTS = ['carga_base > 0.0', 'carga_axia > 0.0', 'carga_axia < carga_base', 'razao_precisao > 0.0', 'ganho > 0.0']
BOUNDARIES = [{'vocab': 50000, 'levels': 16, 'levels_axia': 256}, {'vocab': 128000, 'levels': 4, 'levels_axia': 512}, {'vocab': 32000, 'levels': 16, 'levels_axia': 128}]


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
    log = mv.EvidenceLog("B-0603:L4_adversarial")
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
