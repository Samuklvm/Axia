"""Pos-treino da EXP-002 run_09 (DualSparse + AnisoCSD2-16/AnisoShift-8 + p_i + CoordFreeze).

Executa, para modelos em laco:
  - extrapolacao R=8 -> 32 -> 128 (4x e 16x): ||Dh_t||_1, ||h_t||_inf,
    lambda_hat, mAP e distorcao;
  - parada adaptativa corrigida (tau0=4.0) com contagem efetiva de ADDs/SUBs
    e SHIFTs por consulta;
  - invariância Zero-Delta;
  - referencia R=8.
Para o controle estatico (Static-v9), retorna apenas a referencia R=8 e a
auditoria de ops (extrapolacao/parada/zero-delta sao N/A).
"""

from __future__ import annotations

from typing import Any, Dict, List

import numpy as np
import torch
from scipy.stats import spearmanr

from .layers_run04 import HypT3SparseBanachModel
from .layers_run09 import TAU0_RUN09 as TAU0_V8, audit_dualsparse_aniso_ops_and_memory
from .train_exp002 import _eval_y_arrays, build_pair_splits, evaluate_model_full

R_TRAIN = 8
COORD_FREEZE_ETAS = [0.01, 0.03, 0.05]


def _ops_block(model: Any) -> Dict[str, Any]:
    audit = audit_dualsparse_aniso_ops_and_memory(model, n_iters=R_TRAIN)
    return {
        "K": audit.get("K"),
        "core_nnz": audit.get("core_nnz", audit.get("nnz_in")),
        "nnz_in": audit.get("nnz_in"),
        "fixed_adds": audit.get("fixed_adds"),
        "per_step_adds": audit.get("per_step_adds"),
        "fixed_shifts": audit.get("fixed_shifts"),
        "per_step_shifts": audit.get("per_step_shifts"),
        "adds_subs_R8": audit.get("adds_subs_R8", audit.get("adds_subs")),
        "shifts_R8": audit.get("shifts_R8", audit.get("total_shifts")),
        "p_bits": audit.get("p_bits"),
        "popcount_in_min": audit.get("popcount_in_min"),
        "p_i_n2": audit.get("p_i_n2"),
        "adds_subs_audit": audit.get("adds_subs"),
        "total_shifts_audit": audit.get("total_shifts"),
        "readout_bits": audit.get("readout_bits"),
        "readout_ops": audit.get("readout_ops"),
        "fixed_shifts": audit.get("fixed_shifts"),
        "per_step_shifts": audit.get("per_step_shifts"),
        "effective_kb": audit.get("effective_kb"),
        "bits_pct_vs_euc64": audit.get("bits_pct_vs_euc64"),
        "weight_zero_fraction": audit.get("weight_zero_fraction"),
        "popcount_mean": audit.get("popcount_mean"),
        "popcount_max": audit.get("popcount_max"),
    }


def post_training_evaluate_run09(
    model: Any,
    tree: Any,
    seed: int,
    eps_values: List[float],
    extrap_iters: int = 128,
) -> Dict[str, Any]:
    model.eval()
    splits = build_pair_splits(tree, seed=seed, val_ratio=0.20)
    x = tree.features
    ops = _ops_block(model)

    if not isinstance(model, HypT3SparseBanachModel):
        ev = evaluate_model_full(model, tree, splits, hard=True, tau=0.05, compute_lca=True)
        return {
            "model": model.model_name,
            "tree": tree.name,
            "dim": int(model.hidden_dim),
            "c": float(model.c),
            "seed": int(seed),
            "is_loop": False,
            "extrapolacao": None,
            "parada_adaptativa": {},
            "zero_delta": {
                "not_applicable": True,
                "delta_x_zero": False,
                "steps_executed_mean": 0.0,
                "steps_executed_sum": 0,
                "core_ops": 0,
                "core_calls": 0,
                "y_identico_ao_cache": False,
            },
            "ops": ops,
            "R8_referencia": {
                "mAP_hard": float(ev["mAP"]),
                "distortion_val_hard": float(ev["distortion_val"]),
                "ancestry_auc_val_hard": float(ev["ancestry_auc_val"]),
                "lca_mae": float(ev["lca_mae"]),
            },
        }

    # --- 1. Extrapolacao completa (R=8 -> R=extrap_iters) ---
    traj = model.forward_trajectory(x, hard=True, n_iters=extrap_iters, collect_states=True)
    states = traj["states"]
    delta_l1 = np.array([float(v.item()) for v in traj["delta_l1"]], dtype=np.float64)
    norm_inf = np.array([float(v.item()) for v in traj["norm_inf"]], dtype=np.float64)

    ts_list = sorted({R_TRAIN, 16, 32, 64, extrap_iters})
    map_por_t: List[float] = []
    dist_por_t: List[float] = []
    for t in ts_list:
        y_t = model.decode(states[t], hard=True)
        ev = _eval_y_arrays(model, tree, splits, y_t, compute_lca=False)
        map_por_t.append(float(ev["mAP"]))
        dist_por_t.append(float(ev["distortion_val"]))

    def _at(arr: List[float], t: int) -> float:
        return float(arr[ts_list.index(t)])

    safe_delta = delta_l1 + 1e-9
    rho = np.ones(extrap_iters, dtype=np.float64)
    rho[1:] = safe_delta[1:] / safe_delta[:-1]
    lambda_hat = float(np.mean(np.log(rho[1:])))

    y8 = model.decode(states[R_TRAIN], hard=True)
    base_metrics = _eval_y_arrays(model, tree, splits, y8, compute_lca=True)
    drop_map_32 = _at(map_por_t, R_TRAIN) - _at(map_por_t, 32)
    drop_map_128 = _at(map_por_t, R_TRAIN) - _at(map_por_t, extrap_iters)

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
        "queda_mAP_t8_para_t32": float(drop_map_32),
        "queda_mAP_t8_para_t128": float(drop_map_128),
        "queda_mAP_ok_t32": bool(drop_map_32 <= 0.02 + 1e-12),
        "queda_mAP_ok_t128": bool(drop_map_128 <= 0.02 + 1e-12),
        "readout_hard": model.readout.summary(),
    }

    # --- 2. Parada adaptativa corrigida (tau0=4.0) ---
    adaptive: Dict[str, Any] = {}
    depths = tree.depths.astype(np.float64)
    for eps in eps_values:
        out = model.infer_adaptive_corrected(x, eps=float(eps), max_steps=R_TRAIN, tau0=TAU0_V8)
        ev_eps = _eval_y_arrays(model, tree, splits, out["y"], compute_lca=True)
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
        adds_est = (
            float(ops["fixed_adds"]) + mean_steps * float(ops["per_step_adds"])
            if ops.get("per_step_adds") is not None
            else None
        )
        shifts_est = (
            float(ops["fixed_shifts"]) + mean_steps * float(ops["per_step_shifts"])
            if ops.get("per_step_shifts") is not None
            else None
        )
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
            "passos_profundidade_zero": float(
                steps_by_depth.get("0", {"mean": float(R_TRAIN)})["mean"]
            ),
            "adds_subs_estimado_por_consulta": adds_est,
            "shifts_estimado_por_consulta": shifts_est,
        }

    # --- 2b. Parada global eps + CoordFreeze eta ---
    coord_freeze: Dict[str, Any] = {}
    d_hidden = int(model.hidden_dim)
    n_nodes = int(tree.features.shape[0])
    row_adds_avg = (float(ops.get("core_nnz") or 0) / float(d_hidden)) + 1.0
    for eps in eps_values:
        for eta in COORD_FREEZE_ETAS:
            cf = model.infer_adaptive_coord_freeze(
                x, eps=float(eps), eta=float(eta), max_steps=R_TRAIN, tau0=TAU0_V8
            )
            ev_cf = _eval_y_arrays(model, tree, splits, cf["y"], compute_lca=True)
            mean_steps_cf = float(cf["mean_steps"])
            saved_rows_total = int(cf["core_rows_full"]) - int(cf["core_rows_effective"])
            saved_core_adds_node = (saved_rows_total / float(n_nodes)) * row_adds_avg
            adds_no_freeze = (
                float(ops["fixed_adds"]) + mean_steps_cf * float(ops["per_step_adds"])
            )
            adds_eff = adds_no_freeze - saved_core_adds_node
            shifts_est = (
                float(ops["fixed_shifts"]) + mean_steps_cf * float(ops["per_step_shifts"])
            )
            key = f"{eps:.2f}|{eta:.2f}"
            coord_freeze[key] = {
                "eps": float(eps),
                "eta": float(eta),
                "mean_steps": mean_steps_cf,
                "steps_sum": int(cf["steps_sum"]),
                "core_calls": int(cf["core_calls"]),
                "savings_steps_fraction": float(1.0 - mean_steps_cf / float(R_TRAIN)),
                "all_converged": bool(cf["all_converged"]),
                "mean_frozen_fraction_final": float(cf["mean_frozen_fraction_final"]),
                "frozen_fraction_steps_mean": float(cf["frozen_fraction_steps_mean"]),
                "core_rows_full": int(cf["core_rows_full"]),
                "core_rows_effective": int(cf["core_rows_effective"]),
                "core_rows_union_computed": int(cf["core_rows_union_computed"]),
                "core_rows_saved_fraction": float(cf["core_rows_saved_fraction"]),
                "mAP_hard": ev_cf["mAP"],
                "distortion_val_hard": ev_cf["distortion_val"],
                "lca_mae": ev_cf["lca_mae"],
                "mAP_drop_vs_R8": float(base_metrics["mAP"] - ev_cf["mAP"]),
                "adds_subs_estimado_sem_freeze": float(adds_no_freeze),
                "adds_subs_effective_est": float(adds_eff),
                "shifts_estimado_por_consulta": float(shifts_est),
            }

    # --- 3. Invariancia Zero-Delta ---
    cache = {"x": x.clone(), "y": y8.clone(), "h": states[R_TRAIN].clone()}
    z_out = model.infer_adaptive_corrected(
        x.clone(), eps=float(eps_values[0]), max_steps=R_TRAIN, cache=cache
    )
    zero_delta = {
        "not_applicable": False,
        "delta_x_zero": bool(z_out["delta_x_zero"]),
        "steps_executed_mean": float(z_out["mean_steps"]),
        "steps_executed_sum": int(z_out["steps_sum"]),
        "core_ops": int(z_out["core_ops"]),
        "core_calls": int(z_out["core_calls"]),
        "y_identico_ao_cache": bool(torch.equal(z_out["y"], y8)),
    }

    return {
        "model": model.model_name,
        "tree": tree.name,
        "dim": int(model.hidden_dim),
        "c": float(model.c),
        "seed": int(seed),
        "is_loop": True,
        "tau0_parada": float(TAU0_V8),
        "extrapolacao": extrap,
        "parada_adaptativa": adaptive,
        "coord_freeze": coord_freeze,
        "zero_delta": zero_delta,
        "ops": ops,
        "R8_referencia": {
            "mAP_hard": float(base_metrics["mAP"]),
            "distortion_val_hard": float(base_metrics["distortion_val"]),
            "ancestry_auc_val_hard": float(base_metrics["ancestry_auc_val"]),
            "lca_mae": float(base_metrics["lca_mae"]),
        },
    }
