#!/usr/bin/env python3
"""B-0017 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270017
RANDOM_CASES = 1100
PARAM_SPEC = {'channels': {'dist': 'int', 'lo': 1, 'hi': 4}, 'bus_bytes': {'dist': 'choice', 'values': [4, 8, 16]}, 'rate_gt': {'dist': 'uniform', 'lo': 1.0, 'hi': 12.0}, 'eff': {'dist': 'uniform', 'lo': 0.6, 'hi': 1.0}}
DEFAULTS = {'channels': 1.0, 'bus_bytes': 8.0, 'rate_gt': 4.8, 'eff': 0.85}
OUTPUTS = [('bw_single', 'channels * bus_bytes * rate_gt * eff'), ('bw_dual', 'channels * 2 * bus_bytes * rate_gt * eff'), ('teorico_single', 'channels * bus_bytes * rate_gt'), ('ganho_dual', '(channels * 2 * bus_bytes * rate_gt * eff) / (channels * bus_bytes * rate_gt * eff)'), ('eficiencia', '(channels * bus_bytes * rate_gt * eff) / (channels * bus_bytes * rate_gt)')]
INVARIANTS = ['bw_single > 0.0', 'bw_dual > 0.0', 'bw_dual > bw_single', 'ganho_dual > 1.999999 and ganho_dual < 2.000001', 'eficiencia <= 1.0']
BOUNDARIES = [{'channels': 1, 'bus_bytes': 8, 'rate_gt': 4.8, 'eff': 0.85}, {'channels': 4, 'bus_bytes': 16, 'rate_gt': 12.0, 'eff': 1.0}, {'channels': 1, 'bus_bytes': 4, 'rate_gt': 1.0, 'eff': 0.6}]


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
    log = mv.EvidenceLog("B-0017:L4_adversarial")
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
