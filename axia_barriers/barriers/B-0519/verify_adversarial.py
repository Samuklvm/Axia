#!/usr/bin/env python3
"""B-0519 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270519
RANDOM_CASES = 1100
PARAM_SPEC = {'lam': {'dist': 'uniform', 'lo': 0.1, 'hi': 10.0}, 'diag': {'dist': 'uniform', 'lo': 1.0, 'hi': 1000.0}, 'off': {'dist': 'uniform', 'lo': 0.1, 'hi': 1000.0}, 'delta': {'dist': 'uniform', 'lo': 0.1, 'hi': 5.0}}
DEFAULTS = {'lam': 1.0, 'diag': 100.0, 'off': 25.0, 'delta': 1.0}
OUTPUTS = [('penal_diag', 'lam * diag * delta * delta'), ('penal_full', 'lam * (diag + off) * delta * delta'), ('subestimacao', 'off / (diag + off)'), ('penal_bloco', 'lam * (diag + off) * delta * delta'), ('ganho_cobertura', '(lam * (diag + off) * delta * delta) / (lam * diag * delta * delta)')]
INVARIANTS = ['penal_diag > 0.0', 'penal_full > 0.0', 'subestimacao > 0.0', 'subestimacao < 1.0', 'ganho_cobertura > 1.0 - 1e-9']
BOUNDARIES = [{'lam': 1, 'diag': 100, 'off': 25, 'delta': 1}, {'lam': 10, 'diag': 1, 'off': 1000, 'delta': 5}, {'lam': 0.1, 'diag': 1000, 'off': 0.1, 'delta': 0.1}]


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
    log = mv.EvidenceLog("B-0519:L4_adversarial")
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
