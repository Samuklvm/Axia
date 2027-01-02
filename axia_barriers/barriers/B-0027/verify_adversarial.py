#!/usr/bin/env python3
"""B-0027 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270027
RANDOM_CASES = 1100
PARAM_SPEC = {'native_lanes': {'dist': 'uniform', 'lo': 128.0, 'hi': 1024.0}, 'emul_lanes': {'dist': 'uniform', 'lo': 32.0, 'hi': 128.0}, 'overhead_ops': {'dist': 'uniform', 'lo': 1.0, 'hi': 10.0}, 'amx_ops': {'dist': 'uniform', 'lo': 512.0, 'hi': 4096.0}}
DEFAULTS = {'native_lanes': 512.0, 'emul_lanes': 128.0, 'overhead_ops': 3.5, 'amx_ops': 1024.0}
OUTPUTS = [('ops_emul', 'emul_lanes / overhead_ops'), ('ops_native', 'native_lanes * 1'), ('ops_amx', 'amx_ops * 1'), ('razao_nativo', '(native_lanes * 1) / (emul_lanes / overhead_ops)'), ('perda_emul', '1 - (emul_lanes / overhead_ops) / (native_lanes * 1)'), ('razao_amx', '(amx_ops * 1) / (emul_lanes / overhead_ops)')]
INVARIANTS = ['ops_emul > 0.0', 'ops_emul <= emul_lanes + 1e-9', 'ops_native > 0.0', 'razao_nativo >= 1.0 - 1e-9', 'perda_emul >= 0.0', 'perda_emul < 1.0', 'ops_amx > ops_emul', 'razao_amx > 0.0']
BOUNDARIES = [{'native_lanes': 512, 'emul_lanes': 128, 'overhead_ops': 3.5, 'amx_ops': 1024}, {'native_lanes': 1024, 'emul_lanes': 32, 'overhead_ops': 10, 'amx_ops': 4096}, {'native_lanes': 128, 'emul_lanes': 128, 'overhead_ops': 1, 'amx_ops': 512}]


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
    log = mv.EvidenceLog("B-0027:L4_adversarial")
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
