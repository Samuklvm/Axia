"""Pos-treino da EXP-002 run_02 para Hyp-T3-Banach / Hyp-T3-Eq.

- Extrapolacao extrema: trajetoria completa ate R=128 (R_treino=8),
  medindo max|h_t|_inf, ||Delta h_t||_1, mAP e distorcao por t.
- Parada adaptativa corrigida (tau0=1.0) com eps em RUN02_EPS_STOP,
  incl. passos por profundidade (raiz=profundidade 0) e Spearman.
- Invariancia Zero-Delta (Delta x = 0 => 0 ops de nucleo).
"""

from __future__ import annotations

import math
from typing import Any, Dict, List

import numpy as np

from .exp001_bridge import exp0
from .train_run02 import RUN02_EPS_STOP
from .train_exp002 import _eval_y_arrays, build_pair_splits

R_TRAIN = 8


def post_training_evaluate_run02(
    model: Any,
    tree: Any,
    seed: int,
    eps_values: List[float],
    extrap_iters: int = 128,
) -> Dict[str, Any]:
    model.eval()
    splits = build_pair_splits(tree, seed=seed, val_ratio=0.20)
    x = tree.features

    # --- 1. Extrapolacao completa (R=8 -> R=extrap_iters) ---
    traj = model.forward_trajectory(
        x, hard=True, n_iters=extrap_iters, collect_states=True
    )
    states = traj["states"]
    delta_l1 = np.array(
        [float(v.item()) for v in traj["delta_l1"]], dtype=np.float64
    )
    norm_inf = np.array(
        [float(v.item()) for v in traj["norm_inf"]], dtype=np.float64
    )

    ts_list = sorted({R_TRAIN, 16, 32, 64, extrap_iters})
    map_por_t: List[float] = []
    dist_por_t: List[float] = []
    for t in ts_list:
        y_t = exp0(states[t], model.c)
        ev = _eval_y_arrays(model, tree, splits, y_t, compute_lca=False)
        map_por_t.append(float(ev["mAP"]))
        dist_por_t.append(float(ev["distortion_val"]))

    def _at(ts_arr: List[float], t: int) -> float:
        if t in ts_list:
            return float(ts_arr[ts_list.index(t)])
        return float("nan")

    safe_delta = delta_l1 + 1e-9
    rho = np.ones(extrap_iters, dtype=np.float64)
    rho[1:] = safe_delta[1:] / safe_delta[:-1]
    lambda_hat = float(np.mean(np.log(rho[1:])))
    t8 = R_TRAIN
    base_metrics = _eval_y_arrays(
        model, tree, splits, exp0(states[t8], model.c), compute_lca=True
    )
    drop_map_32 = _at(map_por_t, 32) - _at(map_por_t, R_TRAIN)
    drop_map_128 = _at(map_por_t, extrap_iters) - _at(map_por_t, R_TRAIN)

    extrap = {
        "R_treino": R_TRAIN,
        "R_teste": int(extrap_iters),
        "Lambda": float(model.lam),
        "max_norm_inf_t32": float(np.max(norm_inf[:31])),
        "max_norm_inf_t128": float(np.max(norm_inf)),
        "max_norm_inf_todos_t": float(np.max(norm_inf)),
        "norm_inf_por_t": [float(v) for v in norm_inf],
        "delta_l1_por_t": [float(v) for v in delta_l1],
        "rho_por_t": [float(v) for v in rho],
        "lambda_hat": lambda_hat,
        "ts": ts_list,
        "mAP_por_t": map_por_t,
        "distortion_por_t": dist_por_t,
        "mAP_t8": _at(map_por_t, R_TRAIN),
        "mAP_t32": _at(map_por_t, 32),
        "mAP_t128": _at(map_por_t, extrap_iters),
        "distortion_t8": _at(dist_por_t, R_TRAIN),
        "distortion_t32": _at(dist_por_t, 32),
        "distortion_t128": _at(dist_por_t, extrap_iters),
        "max_norm_ok_t32": bool(float(np.max(norm_inf[:31])) <= model.lam + 1e-6),
        "max_norm_ok_t128": bool(float(np.max(norm_inf)) <= model.lam + 1e-6),
        "lambda_negativo": bool(lambda_hat < 0.0),
        "queda_mAP_t8_para_t32": drop_map_32,
        "queda_mAP_t8_para_t128": drop_map_128,
        "queda_mAP_ok_t32": bool(drop_map_32 <= 0.02 + 1e-12),
        "queda_mAP_ok_t128": bool(drop_map_128 <= 0.02 + 1e-12),
    }

    # --- 2. Parada adaptativa corrigida (tau0=1.0) ---
    adaptive: Dict[str, Any] = {}
    from scipy.stats import spearmanr

    depths = tree.depths.astype(np.float64)
    for eps in eps_values:
        out = model.infer_adaptive_corrected(
            x, eps=float(eps), max_steps=R_TRAIN
        )
        y_eps = out["y"]
        ev_eps = _eval_y_arrays(model, tree, splits, y_eps, compute_lca=True)
        steps = out["steps"].detach().cpu().numpy().astype(np.float64)
        mean_steps = float(out["mean_steps"])
        savings = float(1.0 - mean_steps / float(R_TRAIN))
        if np.std(steps) > 1e-12 and np.std(depths) > 1e-12:
            rho_s, p_s = spearmanr(depths, steps)
            spearman_r = float(rho_s) if np.isfinite(rho_s) else None
            spearman_p = float(p_s) if np.isfinite(p_s) else None
        else:
            spearman_r = None
            spearman_p = None
        steps_by_depth: Dict[str, Dict[str, float]] = {}
        for depth_val in np.unique(tree.depths):
            mask = tree.depths == depth_val
            steps_by_depth[str(int(depth_val))] = {
                "mean": float(np.mean(steps[mask])),
                "count": int(np.sum(mask)),
            }
        adaptive[f"{eps:.2f}"] = {
            "eps": float(eps),
            "mean_steps": mean_steps,
            "steps_sum": int(out["steps_sum"]),
            "core_calls": int(out["core_calls"]),
            "core_ops": int(out["core_ops"]),
            "savings_fraction": savings,
            "all_converged": bool(out["all_converged"]),
            "mAP_hard": ev_eps["mAP"],
            "distortion_val_hard": ev_eps["distortion_val"],
            "ancestry_auc_val_hard": ev_eps["ancestry_auc_val"],
            "lca_mae": ev_eps["lca_mae"],
            "mAP_drop_vs_R8": float(base_metrics["mAP"] - ev_eps["mAP"]),
            "spearman_depth_steps": spearman_r,
            "spearman_p": spearman_p,
            "steps_by_depth": steps_by_depth,
            "passos_profundidade_zero": float(steps_by_depth.get("0", {"mean": float(R_TRAIN)})["mean"]),
        }

    # --- 3. Invariância Zero-Delta ---
    y8 = exp0(states[R_TRAIN], model.c)
    cache = {"x": x.clone(), "y": y8.clone(), "h": states[R_TRAIN].clone()}
    z_out = model.infer_adaptive_corrected(
        x.clone(), eps=float(eps_values[0]), max_steps=R_TRAIN, cache=cache
    )
    zero_delta = {
        "delta_x_zero": bool(z_out["delta_x_zero"]),
        "steps_executed_mean": float(z_out["mean_steps"]),
        "steps_executed_sum": int(z_out["steps_sum"]),
        "core_ops": int(z_out["core_ops"]),
        "core_calls": int(z_out["core_calls"]),
        "y_identico_ao_cache": bool(torch_equal(z_out["y"], y8)),
    }

    return {
        "model": model.model_name,
        "tree": tree.name,
        "dim": int(model.hidden_dim),
        "c": float(model.c),
        "seed": int(seed),
        "extrapolacao": extrap,
        "parada_adaptativa": adaptive,
        "zero_delta": zero_delta,
        "R8_referencia": {
            "mAP_hard": float(base_metrics["mAP"]),
            "distortion_val_hard": float(base_metrics["distortion_val"]),
            "ancestry_auc_val_hard": float(base_metrics["ancestry_auc_val"]),
            "lca_mae": float(base_metrics["lca_mae"]),
        },
    }


def torch_equal(a, b) -> bool:
    import torch

    return bool(torch.equal(a, b))
