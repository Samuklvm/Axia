#!/usr/bin/env python3
"""B-0557 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270557
RANDOM_CASES = 1100
PARAM_SPEC = {'d': {'dist': 'int', 'lo': 64, 'hi': 512}, 'padroes': {'dist': 'int', 'lo': 64, 'hi': 2048}, 'dim_padrao': {'dist': 'int', 'lo': 16, 'hi': 128}, 'escala': {'dist': 'int', 'lo': 2, 'hi': 16}}
DEFAULTS = {'d': 128.0, 'padroes': 512.0, 'dim_padrao': 64.0, 'escala': 4.0}
OUTPUTS = [('capacidade', 'd * d'), ('capacidade_geral', 'd * d'), ('fill_base', '(padroes * dim_padrao) / (d * d)'), ('fill_axia', '(padroes * dim_padrao) / (d * d * escala)'), ('recall_base', '1 / (1 + (padroes * dim_padrao) / (d * d))'), ('recall_axia', '1 / (1 + (padroes * dim_padrao) / (d * d * escala))'), ('ganho', '(1 / (1 + (padroes * dim_padrao) / (d * d * escala))) / (1 / (1 + (padroes * dim_padrao) / (d * d)))')]
INVARIANTS = ['capacidade_geral > 0.0', 'fill_base > 0.0', 'fill_axia > 0.0', 'recall_base > 0.0', 'recall_base <= 1.0', 'recall_axia > 0.0', 'recall_axia <= 1.0', 'ganho >= 1.0 - 1e-9']
BOUNDARIES = [{'d': 128, 'padroes': 512, 'dim_padrao': 64, 'escala': 4}, {'d': 64, 'padroes': 2048, 'dim_padrao': 128, 'escala': 2}, {'d': 512, 'padroes': 64, 'dim_padrao': 16, 'escala': 16}]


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
    log = mv.EvidenceLog("B-0557:L4_adversarial")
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
