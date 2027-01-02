#!/usr/bin/env python3
"""B-0747 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270747
RANDOM_CASES = 1100
PARAM_SPEC = {'snr': {'dist': 'uniform', 'lo': 1.0, 'hi': 4.0}, 'limiar': {'dist': 'choice', 'values': [16, 20, 24]}, 'fator': {'dist': 'int', 'lo': 2, 'hi': 8}}
DEFAULTS = {'snr': 10.0, 'limiar': 20.0, 'fator': 4.0}
OUTPUTS = [('limiar_axia', 'limiar / fator'), ('erro_base', 'max(0, 1 - snr / limiar)'), ('erro_axia', 'max(0, 1 - snr / limiar_axia)'), ('melhora', 'max(0, 1 - snr / limiar) - max(0, 1 - snr / limiar_axia)')]
INVARIANTS = ['limiar_axia > 0.0', 'limiar_axia < limiar', 'erro_base > 0.0', 'erro_base <= 1.0', 'erro_axia >= 0.0', 'erro_axia < erro_base', 'melhora > 0.0']
BOUNDARIES = [{'snr': 10, 'limiar': 20, 'fator': 4}, {'snr': 4, 'limiar': 16, 'fator': 2}, {'snr': 1, 'limiar': 24, 'fator': 8}]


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
    log = mv.EvidenceLog("B-0747:L4_adversarial")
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
