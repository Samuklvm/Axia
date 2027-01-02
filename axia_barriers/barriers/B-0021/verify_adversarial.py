#!/usr/bin/env python3
"""B-0021 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270021
RANDOM_CASES = 1100
PARAM_SPEC = {'link_gbps': {'dist': 'uniform', 'lo': 4.0, 'hi': 16.0}, 'nvme': {'dist': 'uniform', 'lo': 0.5, 'hi': 6.0}, 'usb': {'dist': 'uniform', 'lo': 0.1, 'hi': 3.0}, 'lan': {'dist': 'uniform', 'lo': 0.1, 'hi': 2.0}, 'audio': {'dist': 'uniform', 'lo': 0.1, 'hi': 1.0}, 'nvme_axia': {'dist': 'uniform', 'lo': 0.1, 'hi': 3.0}}
DEFAULTS = {'link_gbps': 8.0, 'nvme': 3.5, 'usb': 2.0, 'lan': 1.2, 'audio': 0.5, 'nvme_axia': 1.5}
OUTPUTS = [('demanda', 'nvme + usb + lan + audio'), ('headroom', 'link_gbps - (nvme + usb + lan + audio)'), ('utilizacao', '(nvme + usb + lan + audio) / link_gbps'), ('demanda_axia', 'nvme_axia + usb + lan + audio'), ('utilizacao_axia', '(nvme_axia + usb + lan + audio) / link_gbps'), ('ganho_folga', '(link_gbps - (nvme_axia + usb + lan + audio)) / (link_gbps - (nvme + usb + lan + audio))')]
INVARIANTS = ['demanda > 0.0', 'utilizacao > 0.0', 'demanda_axia > 0.0', 'utilizacao_axia > 0.0', '(nvme_axia <= nvme and utilizacao_axia <= utilizacao + 1e-12) or (nvme_axia > nvme and utilizacao_axia >= utilizacao - 1e-12)']
BOUNDARIES = [{'link_gbps': 8, 'nvme': 3.5, 'usb': 2.0, 'lan': 1.2, 'audio': 0.5, 'nvme_axia': 1.5}, {'link_gbps': 16, 'nvme': 0.5, 'usb': 0.1, 'lan': 0.1, 'audio': 0.1, 'nvme_axia': 3.0}, {'link_gbps': 4, 'nvme': 6.0, 'usb': 3.0, 'lan': 2.0, 'audio': 1.0, 'nvme_axia': 0.1}]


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
    log = mv.EvidenceLog("B-0021:L4_adversarial")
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
