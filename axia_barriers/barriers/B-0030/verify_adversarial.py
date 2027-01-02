#!/usr/bin/env python3
"""B-0030 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270030
RANDOM_CASES = 1100
PARAM_SPEC = {'work_gb': {'dist': 'uniform', 'lo': 8.0, 'hi': 64.0}, 'ram_gb': {'dist': 'uniform', 'lo': 4.0, 'hi': 32.0}, 'access_ops': {'dist': 'uniform', 'lo': 10000.0, 'hi': 1000000.0}, 'disk_iops': {'dist': 'uniform', 'lo': 50.0, 'hi': 1000.0}, 'ratio_axia': {'dist': 'uniform', 'lo': 1.0, 'hi': 3.0}}
DEFAULTS = {'work_gb': 32.0, 'ram_gb': 16.0, 'access_ops': 100000.0, 'disk_iops': 200.0, 'ratio_axia': 2.0}
OUTPUTS = [('residente', 'min(1, ram_gb / work_gb)'), ('faults_s', 'access_ops * (1 - min(1, ram_gb / work_gb))'), ('stall', '1 + access_ops * (1 - min(1, ram_gb / work_gb)) / disk_iops'), ('efetivo_ops', 'access_ops / (1 + access_ops * (1 - min(1, ram_gb / work_gb)) / disk_iops)'), ('residente_axia', 'min(1, ram_gb * ratio_axia / work_gb)'), ('efetivo_axia_ops', 'access_ops / (1 + access_ops * (1 - min(1, ram_gb * ratio_axia / work_gb)) / disk_iops)'), ('ganho_axia', '(access_ops / (1 + access_ops * (1 - min(1, ram_gb * ratio_axia / work_gb)) / disk_iops)) / (access_ops / (1 + access_ops * (1 - min(1, ram_gb / work_gb)) / disk_iops))')]
INVARIANTS = ['residente > 0.0', 'residente <= 1.0', 'faults_s >= 0.0', 'stall >= 1.0', 'efetivo_ops > 0.0', 'efetivo_ops <= access_ops + 1e-9', 'residente_axia > 0.0', 'residente_axia <= 1.0', 'efetivo_axia_ops > 0.0', 'efetivo_axia_ops <= access_ops + 1e-9']
BOUNDARIES = [{'work_gb': 32, 'ram_gb': 16, 'access_ops': 100000, 'disk_iops': 200, 'ratio_axia': 2}, {'work_gb': 64, 'ram_gb': 4, 'access_ops': 1000000, 'disk_iops': 50, 'ratio_axia': 1}, {'work_gb': 8, 'ram_gb': 32, 'access_ops': 10000, 'disk_iops': 1000, 'ratio_axia': 3}]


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
    log = mv.EvidenceLog("B-0030:L4_adversarial")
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
