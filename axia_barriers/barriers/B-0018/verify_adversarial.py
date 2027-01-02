#!/usr/bin/env python3
"""B-0018 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270018
RANDOM_CASES = 1100
PARAM_SPEC = {'bw_raw': {'dist': 'uniform', 'lo': 10.0, 'hi': 200.0}, 'masters': {'dist': 'int', 'lo': 1, 'hi': 8}, 'k': {'dist': 'uniform', 'lo': 0.01, 'hi': 0.5}, 'k_axia': {'dist': 'uniform', 'lo': 0.01, 'hi': 0.5}}
DEFAULTS = {'bw_raw': 50.0, 'masters': 4.0, 'k': 0.15, 'k_axia': 0.04}
OUTPUTS = [('bw_efetivo', 'bw_raw / (1 + k * (masters - 1))'), ('share', 'bw_raw / (1 + k * (masters - 1)) / masters'), ('perda', 'bw_raw - bw_raw / (1 + k * (masters - 1))'), ('utilizacao', '1 / (1 + k * (masters - 1))'), ('bw_axia', 'bw_raw / (1 + k_axia * (masters - 1))'), ('ganho_axia', '(bw_raw / (1 + k_axia * (masters - 1))) / (bw_raw / (1 + k * (masters - 1)))')]
INVARIANTS = ['bw_efetivo > 0.0', 'bw_efetivo <= bw_raw + 1e-9', 'share > 0.0', 'perda >= 0.0', 'utilizacao <= 1.0', '(k_axia <= k and bw_axia >= bw_efetivo - 1e-9) or (k_axia > k and bw_axia <= bw_efetivo + 1e-9)']
BOUNDARIES = [{'bw_raw': 50, 'masters': 4, 'k': 0.15, 'k_axia': 0.04}, {'bw_raw': 10, 'masters': 8, 'k': 0.5, 'k_axia': 0.5}, {'bw_raw': 200, 'masters': 1, 'k': 0.01, 'k_axia': 0.01}]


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
    log = mv.EvidenceLog("B-0018:L4_adversarial")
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
