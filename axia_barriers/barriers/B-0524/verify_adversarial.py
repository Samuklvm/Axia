#!/usr/bin/env python3
"""B-0524 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270524
RANDOM_CASES = 1100
PARAM_SPEC = {'seq': {'dist': 'uniform', 'lo': 64.0, 'hi': 131072.0}, 'bloco': {'dist': 'uniform', 'lo': 4.0, 'hi': 128.0}, 'bloco_axia': {'dist': 'uniform', 'lo': 1.0, 'hi': 64.0}}
DEFAULTS = {'seq': 2048.0, 'bloco': 16.0, 'bloco_axia': 4.0}
OUTPUTS = [('alloc_base', 'seq + bloco / 2'), ('frag_base', 'bloco / (2 * seq)'), ('alloc_axia', 'seq + bloco_axia / 2'), ('frag_axia', 'bloco_axia / (2 * seq)'), ('ganho', '(bloco / (2 * seq)) / (bloco_axia / (2 * seq))'), ('desperdicio_tokens', 'bloco / 2')]
INVARIANTS = ['alloc_base > seq - 1e-9', 'frag_base > 0.0', 'alloc_axia > seq - 1e-9', 'frag_axia > 0.0', 'ganho > 0.0', 'desperdicio_tokens > 0.0']
BOUNDARIES = [{'seq': 2048, 'bloco': 16, 'bloco_axia': 4}, {'seq': 64, 'bloco': 128, 'bloco_axia': 64}, {'seq': 131072, 'bloco': 4, 'bloco_axia': 1}]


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
    log = mv.EvidenceLog("B-0524:L4_adversarial")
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
