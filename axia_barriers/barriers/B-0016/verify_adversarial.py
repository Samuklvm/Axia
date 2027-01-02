#!/usr/bin/env python3
"""B-0016 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270016
RANDOM_CASES = 1100
PARAM_SPEC = {'n_params_b': {'dist': 'uniform', 'lo': 1.0, 'hi': 70.0}, 'bits': {'dist': 'choice', 'values': [4, 8, 16, 32]}, 'f_tflops': {'dist': 'uniform', 'lo': 1.0, 'hi': 100.0}, 'bw_gbps': {'dist': 'uniform', 'lo': 10.0, 'hi': 1000.0}, 'batch': {'dist': 'int', 'lo': 1, 'hi': 256}}
DEFAULTS = {'n_params_b': 7.0, 'bits': 16.0, 'f_tflops': 20.0, 'bw_gbps': 100.0, 'batch': 32.0}
OUTPUTS = [('bytes_token', 'n_params_b * 1000000000 * bits / 8'), ('ops_token', '2 * n_params_b * 1000000000'), ('ai', 'ops_token / (n_params_b * 1000000000 * bits / 8)'), ('ridge', 'f_tflops * 1000 / bw_gbps'), ('utilizacao', 'min(1, (ops_token / (n_params_b * 1000000000 * bits / 8)) / (f_tflops * 1000 / bw_gbps))'), ('utilizacao_batch', 'min(1, batch * (ops_token / (n_params_b * 1000000000 * bits / 8)) / (f_tflops * 1000 / bw_gbps))'), ('tokens_s', 'bw_gbps * 1000 * 1000000000 / bytes_token')]
INVARIANTS = ['ai > 0.0', 'bytes_token > 0.0', 'ops_token > 0.0', 'utilizacao <= 1.0', 'utilizacao_batch <= 1.0', 'utilizacao_batch >= utilizacao - 1e-12', 'tokens_s > 0.0']
BOUNDARIES = [{'n_params_b': 7, 'bits': 16, 'f_tflops': 20, 'bw_gbps': 100, 'batch': 32}, {'n_params_b': 1, 'bits': 4, 'f_tflops': 100, 'bw_gbps': 10, 'batch': 1}, {'n_params_b': 70, 'bits': 32, 'f_tflops': 1, 'bw_gbps': 1000, 'batch': 256}]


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
    log = mv.EvidenceLog("B-0016:L4_adversarial")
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
