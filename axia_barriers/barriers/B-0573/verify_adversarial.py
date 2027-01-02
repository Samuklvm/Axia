#!/usr/bin/env python3
"""B-0573 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270573
RANDOM_CASES = 1100
PARAM_SPEC = {'rho': {'dist': 'uniform', 'lo': 50.0, 'hi': 90.0}, 'rho_axia': {'dist': 'uniform', 'lo': 95.0, 'hi': 100.0}}
DEFAULTS = {'rho': 90.0, 'rho_axia': 96.0}
OUTPUTS = [('retencao_base', '(rho / 100) * (rho / 100) * (rho / 100) * (rho / 100) * (rho / 100)'), ('retencao_axia', '(rho_axia / 100) * (rho_axia / 100) * (rho_axia / 100) * (rho_axia / 100) * (rho_axia / 100)'), ('perda_base', '1 - (rho / 100) * (rho / 100) * (rho / 100) * (rho / 100) * (rho / 100)'), ('ganho', '((rho_axia / 100) * (rho_axia / 100) * (rho_axia / 100) * (rho_axia / 100) * (rho_axia / 100)) / ((rho / 100) * (rho / 100) * (rho / 100) * (rho / 100) * (rho / 100))')]
INVARIANTS = ['retencao_base > 0.0', 'retencao_axia > retencao_base', 'retencao_axia <= 1.0 + 1e-9', 'perda_base >= 0.0', 'ganho > 0.0']
BOUNDARIES = [{'rho': 90, 'rho_axia': 96}, {'rho': 50, 'rho_axia': 100}, {'rho': 90, 'rho_axia': 95}]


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
    log = mv.EvidenceLog("B-0573:L4_adversarial")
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
