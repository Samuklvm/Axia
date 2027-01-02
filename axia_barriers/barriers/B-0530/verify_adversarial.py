#!/usr/bin/env python3
"""B-0530 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270530
RANDOM_CASES = 1100
PARAM_SPEC = {'linha_bytes': {'dist': 'choice', 'values': [32, 64, 128]}, 'valor_bytes': {'dist': 'choice', 'values': [2, 4, 8]}, 'raw_gbps': {'dist': 'uniform', 'lo': 100.0, 'hi': 10000.0}, 'nnz': {'dist': 'uniform', 'lo': 1000000.0, 'hi': 10000000000.0}}
DEFAULTS = {'linha_bytes': 64.0, 'valor_bytes': 4.0, 'raw_gbps': 3200.0, 'nnz': 1000000000.0}
OUTPUTS = [('amplificacao', 'linha_bytes / valor_bytes'), ('bw_util_gbps', 'raw_gbps / (linha_bytes / valor_bytes)'), ('tempo_s', 'nnz * (linha_bytes / valor_bytes) * valor_bytes / (raw_gbps * 1000000000)'), ('bw_axia_gbps', 'raw_gbps'), ('tempo_axia_s', 'nnz * valor_bytes / (raw_gbps * 1000000000)'), ('ganho', '(raw_gbps) / (raw_gbps / (linha_bytes / valor_bytes))')]
INVARIANTS = ['amplificacao >= 1.0', 'bw_util_gbps > 0.0', 'tempo_s > 0.0', 'bw_axia_gbps > 0.0', 'tempo_axia_s > 0.0', 'ganho >= 1.0 - 1e-9', 'tempo_axia_s <= tempo_s + 1e-9']
BOUNDARIES = [{'linha_bytes': 64, 'valor_bytes': 4, 'raw_gbps': 3200, 'nnz': 1000000000}, {'linha_bytes': 128, 'valor_bytes': 2, 'raw_gbps': 100, 'nnz': 10000000000}, {'linha_bytes': 32, 'valor_bytes': 8, 'raw_gbps': 10000, 'nnz': 1000000}]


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
    log = mv.EvidenceLog("B-0530:L4_adversarial")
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
