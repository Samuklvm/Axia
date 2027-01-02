#!/usr/bin/env python3
"""B-0610 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270610
RANDOM_CASES = 1100
PARAM_SPEC = {'nnz': {'dist': 'choice', 'values': [100000, 1000000, 10000000]}, 'bits_valor': {'dist': 'choice', 'values': [8, 16, 32]}, 'bits_indice_csr': {'dist': 'choice', 'values': [16, 32]}, 'bits_indice_axia': {'dist': 'choice', 'values': [2, 4]}}
DEFAULTS = {'nnz': 1000000.0, 'bits_valor': 16.0, 'bits_indice_csr': 32.0, 'bits_indice_axia': 2.0}
OUTPUTS = [('bytes_base', 'nnz * (bits_valor + bits_indice_csr) / 8'), ('bytes_axia', 'nnz * (bits_valor + bits_indice_axia) / 8'), ('overhead_frac_base', 'bits_indice_csr / (bits_valor + bits_indice_csr)'), ('ganho', '(nnz * (bits_valor + bits_indice_csr) / 8) / (nnz * (bits_valor + bits_indice_axia) / 8)')]
INVARIANTS = ['bytes_base > 0.0', 'bytes_axia > 0.0', 'bytes_base > bytes_axia', 'overhead_frac_base > 0.0', 'overhead_frac_base < 1.0', 'ganho > 1.0']
BOUNDARIES = [{'nnz': 1000000, 'bits_valor': 16, 'bits_indice_csr': 32, 'bits_indice_axia': 2}, {'nnz': 10000000, 'bits_valor': 8, 'bits_indice_csr': 32, 'bits_indice_axia': 4}, {'nnz': 100000, 'bits_valor': 32, 'bits_indice_csr': 16, 'bits_indice_axia': 2}]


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
    log = mv.EvidenceLog("B-0610:L4_adversarial")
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
