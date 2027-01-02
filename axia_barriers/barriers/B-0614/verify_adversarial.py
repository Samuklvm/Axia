#!/usr/bin/env python3
"""B-0614 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270614
RANDOM_CASES = 1100
PARAM_SPEC = {'tokens': {'dist': 'choice', 'values': [1024, 4096, 16384]}, 'top_k': {'dist': 'choice', 'values': [1, 2, 4]}, 'dim': {'dist': 'choice', 'values': [1024, 4096, 8192]}, 'bytes': {'dist': 'choice', 'values': [1, 2]}, 'agrupamento': {'dist': 'int', 'lo': 2, 'hi': 16}}
DEFAULTS = {'tokens': 4096.0, 'top_k': 2.0, 'dim': 4096.0, 'bytes': 2.0, 'agrupamento': 4.0}
OUTPUTS = [('volume_base', 'tokens * top_k * dim * bytes'), ('volume_axia', 'tokens * top_k * dim * bytes / agrupamento'), ('volume_gb_base', 'tokens * top_k * dim * bytes / 1000000000'), ('ganho', '(tokens * top_k * dim * bytes) / (tokens * top_k * dim * bytes / agrupamento)')]
INVARIANTS = ['volume_base > 0.0', 'volume_axia > 0.0', 'volume_axia < volume_base', 'volume_gb_base > 0.0', 'ganho > 0.0']
BOUNDARIES = [{'tokens': 4096, 'top_k': 2, 'dim': 4096, 'bytes': 2, 'agrupamento': 4}, {'tokens': 16384, 'top_k': 4, 'dim': 8192, 'bytes': 2, 'agrupamento': 16}, {'tokens': 1024, 'top_k': 1, 'dim': 1024, 'bytes': 1, 'agrupamento': 2}]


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
    log = mv.EvidenceLog("B-0614:L4_adversarial")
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
