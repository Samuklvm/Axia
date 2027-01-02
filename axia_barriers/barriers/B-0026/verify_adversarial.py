#!/usr/bin/env python3
"""B-0026 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270026
RANDOM_CASES = 1100
PARAM_SPEC = {'work_gb': {'dist': 'uniform', 'lo': 16.0, 'hi': 256.0}, 'l3_apu_gb': {'dist': 'uniform', 'lo': 4.0, 'hi': 64.0}, 'l3_full_gb': {'dist': 'uniform', 'lo': 8.0, 'hi': 128.0}, 'hit_ns': {'dist': 'uniform', 'lo': 2.0, 'hi': 30.0}, 'miss_ns': {'dist': 'uniform', 'lo': 40.0, 'hi': 200.0}, 'work_axia': {'dist': 'uniform', 'lo': 4.0, 'hi': 64.0}}
DEFAULTS = {'work_gb': 64.0, 'l3_apu_gb': 16.0, 'l3_full_gb': 32.0, 'hit_ns': 10.0, 'miss_ns': 80.0, 'work_axia': 16.0}
OUTPUTS = [('hit_apu', 'min(1, l3_apu_gb / work_gb)'), ('lat_apu_ns', 'hit_ns * min(1, l3_apu_gb / work_gb) + miss_ns * (1 - min(1, l3_apu_gb / work_gb))'), ('hit_full', 'min(1, l3_full_gb / work_gb)'), ('lat_full_ns', 'hit_ns * min(1, l3_full_gb / work_gb) + miss_ns * (1 - min(1, l3_full_gb / work_gb))'), ('razao_apu_full', '(hit_ns * min(1, l3_apu_gb / work_gb) + miss_ns * (1 - min(1, l3_apu_gb / work_gb))) / (hit_ns * min(1, l3_full_gb / work_gb) + miss_ns * (1 - min(1, l3_full_gb / work_gb)))'), ('hit_axia', 'min(1, l3_apu_gb / work_axia)'), ('lat_axia_ns', 'hit_ns * min(1, l3_apu_gb / work_axia) + miss_ns * (1 - min(1, l3_apu_gb / work_axia))'), ('ganho_axia', '(hit_ns * min(1, l3_apu_gb / work_gb) + miss_ns * (1 - min(1, l3_apu_gb / work_gb))) / (hit_ns * min(1, l3_apu_gb / work_axia) + miss_ns * (1 - min(1, l3_apu_gb / work_axia)))')]
INVARIANTS = ['hit_apu > 0.0', 'hit_apu <= 1.0', 'lat_apu_ns >= hit_ns - 1e-9', 'lat_apu_ns <= miss_ns + 1e-9', 'hit_full > 0.0', 'hit_full <= 1.0', 'lat_full_ns >= hit_ns - 1e-9', 'lat_full_ns <= miss_ns + 1e-9', 'hit_axia > 0.0', 'lat_axia_ns >= hit_ns - 1e-9']
BOUNDARIES = [{'work_gb': 64, 'l3_apu_gb': 16, 'l3_full_gb': 32, 'hit_ns': 10, 'miss_ns': 80, 'work_axia': 16}, {'work_gb': 256, 'l3_apu_gb': 4, 'l3_full_gb': 8, 'hit_ns': 2, 'miss_ns': 40, 'work_axia': 64}, {'work_gb': 16, 'l3_apu_gb': 64, 'l3_full_gb': 128, 'hit_ns': 30, 'miss_ns': 200, 'work_axia': 4}]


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
    log = mv.EvidenceLog("B-0026:L4_adversarial")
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
