#!/usr/bin/env python3
"""B-0024 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270024
RANDOM_CASES = 1100
PARAM_SPEC = {'file_gb': {'dist': 'uniform', 'lo': 64.0, 'hi': 1024.0}, 'slc_gb': {'dist': 'uniform', 'lo': 4.0, 'hi': 32.0}, 'boost_mb': {'dist': 'uniform', 'lo': 500.0, 'hi': 3000.0}, 'tlc_mb': {'dist': 'uniform', 'lo': 50.0, 'hi': 400.0}, 'slc_axia_gb': {'dist': 'uniform', 'lo': 4.0, 'hi': 64.0}}
DEFAULTS = {'file_gb': 256.0, 'slc_gb': 64.0, 'boost_mb': 1500.0, 'tlc_mb': 150.0, 'slc_axia_gb': 128.0}
OUTPUTS = [('tempo_boost_s', 'slc_gb * 1000 / boost_mb'), ('tempo_tlc_s', '(file_gb - slc_gb) * 1000 / tlc_mb'), ('tempo_total_s', 'slc_gb * 1000 / boost_mb + (file_gb - slc_gb) * 1000 / tlc_mb'), ('taxa_media_mb', 'file_gb / (slc_gb * 1000 / boost_mb + (file_gb - slc_gb) * 1000 / tlc_mb) * 1000'), ('queda', '(file_gb / (slc_gb * 1000 / boost_mb + (file_gb - slc_gb) * 1000 / tlc_mb) * 1000) / boost_mb'), ('taxa_axia_mb', 'file_gb / (slc_axia_gb * 1000 / boost_mb + (file_gb - slc_axia_gb) * 1000 / tlc_mb) * 1000'), ('ganho_axia', '(file_gb / (slc_axia_gb * 1000 / boost_mb + (file_gb - slc_axia_gb) * 1000 / tlc_mb)) / (file_gb / (slc_gb * 1000 / boost_mb + (file_gb - slc_gb) * 1000 / tlc_mb))')]
INVARIANTS = ['tempo_total_s > 0.0', 'taxa_media_mb > 0.0', 'taxa_axia_mb > 0.0', '(slc_axia_gb >= slc_gb and taxa_axia_mb >= taxa_media_mb - 1e-9) or (slc_axia_gb < slc_gb and taxa_axia_mb <= taxa_media_mb + 1e-9)']
BOUNDARIES = [{'file_gb': 256, 'slc_gb': 64, 'boost_mb': 1500, 'tlc_mb': 150, 'slc_axia_gb': 128}, {'file_gb': 1024, 'slc_gb': 32, 'boost_mb': 3000, 'tlc_mb': 400, 'slc_axia_gb': 64}, {'file_gb': 64, 'slc_gb': 4, 'boost_mb': 500, 'tlc_mb': 50, 'slc_axia_gb': 4}]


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
    log = mv.EvidenceLog("B-0024:L4_adversarial")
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
