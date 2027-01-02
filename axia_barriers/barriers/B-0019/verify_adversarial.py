#!/usr/bin/env python3
"""B-0019 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270019
RANDOM_CASES = 1100
PARAM_SPEC = {'total_gb': {'dist': 'uniform', 'lo': 16.0, 'hi': 64.0}, 'carveout_gb': {'dist': 'uniform', 'lo': 0.5, 'hi': 4.0}, 'gtt_gb': {'dist': 'uniform', 'lo': 0.5, 'hi': 8.0}, 'weights_gb': {'dist': 'uniform', 'lo': 1.0, 'hi': 12.0}, 'gtt_axia': {'dist': 'uniform', 'lo': 0.25, 'hi': 4.0}}
DEFAULTS = {'total_gb': 16.0, 'carveout_gb': 2.0, 'gtt_gb': 4.0, 'weights_gb': 8.0, 'gtt_axia': 1.0}
OUTPUTS = [('disponivel', 'total_gb - carveout_gb - gtt_gb'), ('overhead_frac', '(carveout_gb + gtt_gb) / total_gb'), ('headroom', 'total_gb - carveout_gb - gtt_gb - weights_gb'), ('headroom_axia', 'total_gb - carveout_gb - gtt_axia - weights_gb'), ('ganho_headroom', '(total_gb - carveout_gb - gtt_axia - weights_gb) / (total_gb - carveout_gb - gtt_gb - weights_gb)')]
INVARIANTS = ['disponivel > 0.0', 'disponivel < total_gb', 'overhead_frac > 0.0', 'overhead_frac < 1.0', '(gtt_axia <= gtt_gb and headroom_axia >= headroom - 1e-9) or (gtt_axia > gtt_gb and headroom_axia <= headroom + 1e-9)']
BOUNDARIES = [{'total_gb': 16, 'carveout_gb': 2, 'gtt_gb': 4, 'weights_gb': 8, 'gtt_axia': 1}, {'total_gb': 64, 'carveout_gb': 4, 'gtt_gb': 8, 'weights_gb': 12, 'gtt_axia': 4}, {'total_gb': 16, 'carveout_gb': 0.5, 'gtt_gb': 0.5, 'weights_gb': 1, 'gtt_axia': 0.25}]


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
    log = mv.EvidenceLog("B-0019:L4_adversarial")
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
