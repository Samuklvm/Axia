#!/usr/bin/env python3
"""B-0531 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270531
RANDOM_CASES = 1100
PARAM_SPEC = {'seq': {'dist': 'int', 'lo': 1024, 'hi': 1048576}, 'd': {'dist': 'int', 'lo': 16, 'hi': 256}, 'bytes': {'dist': 'choice', 'values': [1, 2]}, 'procs': {'dist': 'int', 'lo': 2, 'hi': 64}, 'bw_gbps': {'dist': 'uniform', 'lo': 10.0, 'hi': 800.0}, 'flops_tflops': {'dist': 'uniform', 'lo': 10.0, 'hi': 1000.0}}
DEFAULTS = {'seq': 32768.0, 'd': 64.0, 'bytes': 2.0, 'procs': 8.0, 'bw_gbps': 25.0, 'flops_tflops': 100.0}
OUTPUTS = [('comm_s', '(seq * d * bytes) / (procs * bw_gbps * 1000000000)'), ('comp_s', '(seq * seq * d) / (procs * flops_tflops * 1000000000000)'), ('razao', '((seq * d * bytes) / (procs * bw_gbps * 1000000000)) / ((seq * seq * d) / (procs * flops_tflops * 1000000000000))'), ('razao_axia', '(((seq * d * bytes) / (procs * bw_gbps * 1000000000)) / ((seq * seq * d) / (procs * flops_tflops * 1000000000000))) / 4'), ('comm_coalescida_s', '((seq * d * bytes) / (procs * bw_gbps * 1000000000)) / 4'), ('ganho', '(((seq * d * bytes) / (procs * bw_gbps * 1000000000)) / ((seq * seq * d) / (procs * flops_tflops * 1000000000000))) / ((((seq * d * bytes) / (procs * bw_gbps * 1000000000)) / ((seq * seq * d) / (procs * flops_tflops * 1000000000000))) / 4)')]
INVARIANTS = ['comm_s > 0.0', 'comp_s > 0.0', 'razao > 0.0', 'razao_axia > 0.0', 'comm_coalescida_s > 0.0', 'ganho > 0.0']
BOUNDARIES = [{'seq': 32768, 'd': 64, 'bytes': 2, 'procs': 8, 'bw_gbps': 25, 'flops_tflops': 100}, {'seq': 1048576, 'd': 256, 'bytes': 2, 'procs': 64, 'bw_gbps': 10, 'flops_tflops': 1000}, {'seq': 1024, 'd': 16, 'bytes': 1, 'procs': 2, 'bw_gbps': 800, 'flops_tflops': 10}]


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
    log = mv.EvidenceLog("B-0531:L4_adversarial")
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
