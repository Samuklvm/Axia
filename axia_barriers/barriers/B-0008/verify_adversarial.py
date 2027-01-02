#!/usr/bin/env python3
"""B-0008 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270008
RANDOM_CASES = 1100
PARAM_SPEC = {'s': {'dist': 'uniform', 'lo': 0.01, 'hi': 0.9}, 'p_tdp': {'dist': 'uniform', 'lo': 20.0, 'hi': 400.0}, 'p_core': {'dist': 'uniform', 'lo': 0.5, 'hi': 20.0}}
OUTPUTS = [('n_eff', 'p_tdp / p_core'), ('speedup', '1 / (s + (1 - s) / (p_tdp / p_core))'), ('teto_serial', '1 / s'), ('potencia_usada', 'n_eff * p_core'), ('eficiencia_termica', 'speedup / n_eff'), ('perda_potencia', 'p_tdp - p_core * n_eff')]
INVARIANTS = ['n_eff > 0.0', 'speedup > 0.0', 'speedup <= 1.0 / s + 1e-9', 'speedup <= n_eff + 1e-9', 'potencia_usada > 0.999 * p_tdp and potencia_usada < 1.001 * p_tdp']
BOUNDARIES = [{'s': 0.2, 'p_tdp': 100.0, 'p_core': 13.0}, {'s': 0.01, 'p_tdp': 400.0, 'p_core': 0.5}, {'s': 0.9, 'p_tdp': 20.0, 'p_core': 20.0}]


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
    env = dict(params)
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
    log = mv.EvidenceLog("B-0008:L4_adversarial")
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
