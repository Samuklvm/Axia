#!/usr/bin/env python3
"""B-0029 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270029
RANDOM_CASES = 1100
PARAM_SPEC = {'bus_bits': {'dist': 'choice', 'values': [32, 64, 128]}, 'rate_gt': {'dist': 'uniform', 'lo': 1.0, 'hi': 12.0}, 'eff': {'dist': 'uniform', 'lo': 0.5, 'hi': 1.0}, 'bytes_token': {'dist': 'uniform', 'lo': 100000000.0, 'hi': 100000000000.0}}
DEFAULTS = {'bus_bits': 64.0, 'rate_gt': 4.8, 'eff': 0.85, 'bytes_token': 14000000000.0}
OUTPUTS = [('bw_narrow', 'bus_bits / 8 * rate_gt * eff'), ('bw_wide', '2 * bus_bits / 8 * rate_gt * eff'), ('tokens_narrow', 'bus_bits / 8 * rate_gt * eff * 1000000000 / bytes_token'), ('tokens_wide', '2 * bus_bits / 8 * rate_gt * eff * 1000000000 / bytes_token'), ('razao', '(2 * bus_bits / 8 * rate_gt * eff) / (bus_bits / 8 * rate_gt * eff)')]
INVARIANTS = ['bw_narrow > 0.0', 'bw_wide > bw_narrow', 'tokens_narrow > 0.0', 'tokens_wide > tokens_narrow', 'razao > 1.999999 and razao < 2.000001']
BOUNDARIES = [{'bus_bits': 64, 'rate_gt': 4.8, 'eff': 0.85, 'bytes_token': 14000000000}, {'bus_bits': 32, 'rate_gt': 1.0, 'eff': 0.5, 'bytes_token': 100000000000}, {'bus_bits': 128, 'rate_gt': 12.0, 'eff': 1.0, 'bytes_token': 100000000}]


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
    log = mv.EvidenceLog("B-0029:L4_adversarial")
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
