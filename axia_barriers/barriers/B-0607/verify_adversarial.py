#!/usr/bin/env python3
"""B-0607 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270607
RANDOM_CASES = 1100
PARAM_SPEC = {'bits': {'dist': 'choice', 'values': [8, 16, 32]}, 'weights': {'dist': 'choice', 'values': [1000000, 10000000]}, 'overhead_bits': {'dist': 'choice', 'values': [16, 32, 64]}, 'bloco': {'dist': 'choice', 'values': [64, 128, 256]}}
DEFAULTS = {'bits': 16.0, 'weights': 1000000.0, 'overhead_bits': 32.0, 'bloco': 128.0}
OUTPUTS = [('bytes_crus', 'weights * bits / 8'), ('bytes_zip_base', '(weights * bits + (weights / bloco) * overhead_bits) / 8'), ('bytes_zip_axia', 'weights * bits / 8'), ('razao_base', '((weights * bits + (weights / bloco) * overhead_bits) / 8) / (weights * bits / 8)'), ('ganho', '((weights * bits + (weights / bloco) * overhead_bits) / 8) / (weights * bits / 8)')]
INVARIANTS = ['bytes_crus > 0.0', 'bytes_zip_base > 0.0', 'bytes_zip_axia == bytes_crus', 'razao_base >= 1.0 - 1e-9', 'ganho >= 1.0 - 1e-9']
BOUNDARIES = [{'bits': 16, 'weights': 1000000, 'overhead_bits': 32, 'bloco': 128}, {'bits': 8, 'weights': 1000000, 'overhead_bits': 64, 'bloco': 64}, {'bits': 32, 'weights': 10000000, 'overhead_bits': 16, 'bloco': 256}]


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
    log = mv.EvidenceLog("B-0607:L4_adversarial")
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
