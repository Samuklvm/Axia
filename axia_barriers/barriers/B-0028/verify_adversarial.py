#!/usr/bin/env python3
"""B-0028 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270028
RANDOM_CASES = 1100
PARAM_SPEC = {'cores': {'dist': 'int', 'lo': 1, 'hi': 64}, 'lanes': {'dist': 'uniform', 'lo': 4.0, 'hi': 32.0}, 'freq_ghz': {'dist': 'uniform', 'lo': 1.0, 'hi': 5.0}, 'fma_ops': {'dist': 'choice', 'values': [2]}, 'tensor_macs': {'dist': 'uniform', 'lo': 256.0, 'hi': 4096.0}}
DEFAULTS = {'cores': 8.0, 'lanes': 16.0, 'freq_ghz': 3.0, 'fma_ops': 2.0, 'tensor_macs': 2048.0}
OUTPUTS = [('fma_gflops', 'cores * lanes * fma_ops * freq_ghz'), ('tensor_gflops', 'cores * tensor_macs * fma_ops * freq_ghz'), ('razao', '(cores * tensor_macs * fma_ops * freq_ghz) / (cores * lanes * fma_ops * freq_ghz)'), ('util_fma', '(cores * lanes * fma_ops * freq_ghz) / (cores * tensor_macs * fma_ops * freq_ghz)')]
INVARIANTS = ['fma_gflops > 0.0', 'tensor_gflops >= fma_gflops - 1e-9', 'razao >= 1.0 - 1e-9', 'util_fma > 0.0', 'util_fma <= 1.0']
BOUNDARIES = [{'cores': 8, 'lanes': 16, 'freq_ghz': 3.0, 'fma_ops': 2, 'tensor_macs': 2048}, {'cores': 64, 'lanes': 32, 'freq_ghz': 5.0, 'fma_ops': 2, 'tensor_macs': 256}, {'cores': 1, 'lanes': 4, 'freq_ghz': 1.0, 'fma_ops': 2, 'tensor_macs': 4096}]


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
    log = mv.EvidenceLog("B-0028:L4_adversarial")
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
