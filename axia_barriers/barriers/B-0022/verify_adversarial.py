#!/usr/bin/env python3
"""B-0022 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270022
RANDOM_CASES = 1100
PARAM_SPEC = {'lanes': {'dist': 'int', 'lo': 1, 'hi': 16}, 'lane_gbps': {'dist': 'uniform', 'lo': 0.5, 'hi': 2.0}, 'eff': {'dist': 'uniform', 'lo': 0.8, 'hi': 1.0}, 'need_gbps': {'dist': 'uniform', 'lo': 0.5, 'hi': 15.0}}
DEFAULTS = {'lanes': 4.0, 'lane_gbps': 0.985, 'eff': 0.98, 'need_gbps': 6.0}
OUTPUTS = [('bw4', 'lanes * lane_gbps * eff'), ('bw8', '2 * lanes * lane_gbps * eff'), ('fracoes4', 'min(1, lanes * lane_gbps * eff / need_gbps)'), ('fracoes8', 'min(1, 2 * lanes * lane_gbps * eff / need_gbps)'), ('deficit4', 'max(0, need_gbps - lanes * lane_gbps * eff)'), ('ganho8', 'min(1, 2 * lanes * lane_gbps * eff / need_gbps) / min(1, lanes * lane_gbps * eff / need_gbps)')]
INVARIANTS = ['bw4 > 0.0', 'bw8 > bw4', 'fracoes4 <= 1.0', 'fracoes4 > 0.0', 'fracoes8 <= 1.0', 'fracoes8 >= fracoes4 - 1e-12', 'ganho8 >= 1.0 - 1e-12', 'deficit4 >= 0.0']
BOUNDARIES = [{'lanes': 4, 'lane_gbps': 0.985, 'eff': 0.98, 'need_gbps': 6.0}, {'lanes': 16, 'lane_gbps': 2.0, 'eff': 1.0, 'need_gbps': 0.5}, {'lanes': 1, 'lane_gbps': 0.5, 'eff': 0.8, 'need_gbps': 15.0}]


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
    log = mv.EvidenceLog("B-0022:L4_adversarial")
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
