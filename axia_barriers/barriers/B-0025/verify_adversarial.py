#!/usr/bin/env python3
"""B-0025 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270025
RANDOM_CASES = 1100
PARAM_SPEC = {'cap_gb': {'dist': 'uniform', 'lo': 64.0, 'hi': 2048.0}, 'sram_mb': {'dist': 'uniform', 'lo': 8.0, 'hi': 128.0}, 'base_us': {'dist': 'uniform', 'lo': 40.0, 'hi': 300.0}, 'miss_us': {'dist': 'uniform', 'lo': 20.0, 'hi': 200.0}, 'hmb_mb': {'dist': 'uniform', 'lo': 32.0, 'hi': 1024.0}}
DEFAULTS = {'cap_gb': 512.0, 'sram_mb': 64.0, 'base_us': 100.0, 'miss_us': 80.0, 'hmb_mb': 512.0}
OUTPUTS = [('tabela_mb', 'cap_gb * 1'), ('hit_rate', 'min(1, sram_mb / (cap_gb * 1))'), ('miss_rate', '1 - min(1, sram_mb / (cap_gb * 1))'), ('lat_efetiva_us', 'base_us + (1 - min(1, sram_mb / (cap_gb * 1))) * miss_us'), ('iops', '1000000 / (base_us + (1 - min(1, sram_mb / (cap_gb * 1))) * miss_us)'), ('hit_axia', 'min(1, hmb_mb / (cap_gb * 1))'), ('lat_axia_us', 'base_us + (1 - min(1, hmb_mb / (cap_gb * 1))) * miss_us'), ('iops_axia', '1000000 / (base_us + (1 - min(1, hmb_mb / (cap_gb * 1))) * miss_us)'), ('ganho', '(1000000 / (base_us + (1 - min(1, hmb_mb / (cap_gb * 1))) * miss_us)) / (1000000 / (base_us + (1 - min(1, sram_mb / (cap_gb * 1))) * miss_us))')]
INVARIANTS = ['tabela_mb > 0.0', 'hit_rate > 0.0', 'hit_rate <= 1.0', 'miss_rate >= 0.0', 'lat_efetiva_us >= base_us', 'iops > 0.0', 'lat_axia_us >= base_us', 'iops_axia > 0.0']
BOUNDARIES = [{'cap_gb': 512, 'sram_mb': 64, 'base_us': 100, 'miss_us': 80, 'hmb_mb': 512}, {'cap_gb': 64, 'sram_mb': 128, 'base_us': 40, 'miss_us': 20, 'hmb_mb': 1024}, {'cap_gb': 2048, 'sram_mb': 8, 'base_us': 300, 'miss_us': 200, 'hmb_mb': 32}]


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
    log = mv.EvidenceLog("B-0025:L4_adversarial")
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
