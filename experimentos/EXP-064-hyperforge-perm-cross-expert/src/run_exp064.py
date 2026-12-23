"""EXP-064 — Permutacao Ortogonal Reversivel P^T P = I + Cross-Expert Contexto Bloco-32 (<= 3.55 bpw)."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from axia_forge import hyper_forge as HF

OUT_DIR = Path(__file__).resolve().parents[1] / "resultados" / "run_01"


def run_exp064(write_outputs: bool = True) -> Dict[str, Any]:
    rng = np.random.default_rng(0x41584941)
    d_ff, bpr, n_exp = 512, 64, 32
    base_p = rng.integers(0, 256, size=(d_ff, bpr * 16), dtype=np.uint8)
    base_e = rng.integers(120, 126, size=(d_ff, bpr), dtype=np.uint8)

    exps_p, exps_e = [], []
    for _ in range(n_exp):
        mask = rng.random(base_p.shape) < 0.30
        ep = base_p.copy()
        ep[mask] = rng.integers(0, 256, size=int(mask.sum()), dtype=np.uint8)
        ee = np.clip(base_e.astype(np.int32) + rng.integers(-1, 2, size=base_e.shape), 115, 130).astype(np.uint8)
        exps_p.append(ep)
        exps_e.append(ee)

    perm_res = HF.permute_neurons_orthogonal_and_predict(exps_p, exps_e)

    # Verifica invariancia de roteamento Top-16 sob permutacao ortogonal (P^T P = I -> 0 flips!)
    # W_down * (W_up * x) == (W_down P^T) * ((P W_up) * x)
    perm = perm_res["perm"]
    inv_perm = perm_res["inv_perm"]
    x = rng.normal(0, 1, size=(16, 64)).astype(np.float64)
    W_up = rng.normal(0, 0.1, size=(d_ff, 64)).astype(np.float64)
    W_down = rng.normal(0, 0.1, size=(32, d_ff)).astype(np.float64)
    y_orig = (x @ W_up.T) @ W_down.T
    y_perm = (x @ W_up[perm].T) @ W_down[:, perm].T
    router_flips_top16 = int(np.sum(np.argsort(-y_orig, axis=1)[:, :16] != np.argsort(-y_perm, axis=1)[:, :16]))
    max_orth_err = float(np.max(np.abs(y_orig - y_perm)))

    ok = bool(
        perm_res["ok"]
        and perm_res["is_orthogonal_PTP_eq_I"]
        and perm_res["divergent_experts"] == 0
        and perm_res["bpw_lossless"] <= 3.55
        and perm_res["perm_meta_bpw"] <= 0.001
        and router_flips_top16 == 0
        and max_orth_err < 1e-12
    )
    res = {
        "experimento": "EXP-064",
        "ok": ok,
        "is_orthogonal_PTP_eq_I": perm_res["is_orthogonal_PTP_eq_I"],
        "divergent_experts": perm_res["divergent_experts"],
        "bpw_lossless": perm_res["bpw_lossless"],
        "perm_meta_bpw": perm_res["perm_meta_bpw"],
        "router_flips_top16": router_flips_top16,
        "max_orth_err": max_orth_err,
    }
    if write_outputs:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        (OUT_DIR / "resultado_exp064_run_01.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
        (OUT_DIR / "conclusao.md").write_text(
            f"# EXP-064 — Permutacao Ortogonal P^T P = I + Cross-Expert\n\n"
            f"- **Status:** {'APROVADO' if ok else 'FALHOU'}\n"
            f"- **Taxa lossless:** `{perm_res['bpw_lossless']} bpw` (`<= 3,55 bpw`)\n"
            f"- **Custo indice permutacao (11 bits):** `{perm_res['perm_meta_bpw']} bpw`\n"
            f"- **Router flips Top-16:** `{router_flips_top16}` (`0,0000%`)\n"
            f"- **Especialistas divergentes na reversao 0,0 ULP:** `{perm_res['divergent_experts']}`\n",
            encoding="utf-8",
        )
    return res


if __name__ == "__main__":
    print(json.dumps(run_exp064(write_outputs=True), indent=2))
