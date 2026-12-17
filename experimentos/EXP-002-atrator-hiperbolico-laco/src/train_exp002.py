"""Treino, avaliacao geodesica/LCA e avaliacoes pos-treino do EXP-002."""

from __future__ import annotations

import math
import random
import time
from typing import Any, Dict, List, Optional

import numpy as np
import torch
import torch.nn.functional as F
from scipy.stats import spearmanr

from .exp001_bridge import (
    build_pair_splits,
    compute_ancestry_auc,
    compute_hierarchical_map,
    compute_mean_relative_distortion,
    exp0,
)
from .layers_loop import HypT3LoopModel, build_competitor
from .layers_run02 import (
    HypT3AttractorModel,
    audit_competitor_ops_and_memory_run02,
    build_competitor_run02,
)

LAMBDA_TANGENT = 4.0
LAMBDA_SAT = 0.1
SAT_THRESHOLD = 0.96


def configure_deterministic_torch() -> None:
    """CPU deterministico e monothread (critico para quantizacao ternaria via STE)."""
    try:
        torch.set_num_threads(1)
    except RuntimeError:
        pass
    try:
        torch.use_deterministic_algorithms(True)
    except Exception:
        pass


def set_deterministic_seed(seed: int) -> None:
    configure_deterministic_torch()
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


def _eval_y_arrays(
    model: torch.nn.Module, tree: Any, splits: Dict[str, np.ndarray], y: torch.Tensor,
    compute_lca: bool = False,
) -> Dict[str, Any]:
    """Avalia metricas obrigatorias a partir das coordenadas finais y."""
    dmat_t = model.dist_matrix(y)
    radii_t = model.radius(y)
    dmat = dmat_t.detach().cpu().numpy()
    radii = radii_t.detach().cpu().numpy().astype(np.float64)
    euclid_norms = torch.linalg.norm(y.detach(), dim=-1).cpu().numpy()

    map_val = compute_hierarchical_map(dmat, tree.adj)
    dist_all = compute_mean_relative_distortion(dmat, tree.dist_matrix, pairs=None)
    dist_val = compute_mean_relative_distortion(
        dmat, tree.dist_matrix, pairs=splits["dist_val_pairs"]
    )
    auc_val = compute_ancestry_auc(
        dmat, radii.astype(np.float64), splits["anc_pos_val"], splits["anc_neg_val"]
    )
    r_med = float(np.mean(euclid_norms))
    out: Dict[str, Any] = {
        "mAP": float(map_val),
        "distortion_all": float(dist_all),
        "distortion_val": float(dist_val),
        "ancestry_auc_val": float(auc_val),
        "r_med": r_med,
    }
    if model.is_hyperbolic and model.c > 0.0:
        sqrt_c = math.sqrt(model.c)
        scaled = min(sqrt_c * r_med, 1.0 - 1e-5)
        out["r_hyp_from_rmed"] = float((2.0 / sqrt_c) * math.atanh(scaled))
        out["chi"] = float((sqrt_c * r_med) / math.log(tree.b_effective))
        out["r_tilde"] = float(sqrt_c * r_med)
    else:
        out["r_hyp_from_rmed"] = float("nan")
        out["chi"] = float("nan")
        out["r_tilde"] = float("nan")

    if compute_lca:
        val_pairs = splits["dist_val_pairs"]
        train_pairs = splits["dist_train_pairs"]
        depths = tree.depths.astype(np.float64)
        true_dist = tree.dist_matrix.astype(np.float64)

        u_tr, v_tr = train_pairs[:, 0], train_pairs[:, 1]
        lca_tr = 0.5 * (depths[u_tr] + depths[v_tr] - true_dist[u_tr, v_tr])
        d_tr = dmat[u_tr, v_tr].astype(np.float64)
        g_tr = 0.5 * (radii[u_tr] + radii[v_tr] - d_tr)

        # Calibracao de um unico escalar no treino (conforme teoria):
        # g_tr ~= gamma_g * lca_tr  =>  lca_hat = g / gamma_g
        denom_l = float(np.sum(lca_tr * lca_tr))
        scale_g = float(np.sum(g_tr * lca_tr) / denom_l) if denom_l > 1e-12 else 0.0
        denom_d = float(np.sum(d_tr * d_tr))
        scale_d = (
            float(np.sum(d_tr * true_dist[u_tr, v_tr]) / denom_d)
            if denom_d > 1e-12
            else 0.0
        )

        u_v, v_v = val_pairs[:, 0], val_pairs[:, 1]
        lca_true = 0.5 * (depths[u_v] + depths[v_v] - true_dist[u_v, v_v])
        d_val = dmat[u_v, v_v].astype(np.float64)
        g_val = 0.5 * (radii[u_v] + radii[v_v] - d_val)
        if abs(scale_g) > 1e-8:
            pred_lca = g_val / scale_g
            lca_mae = float(np.mean(np.abs(pred_lca - lca_true)))
        else:
            lca_mae = float("nan")
        if abs(scale_d) > 1e-8:
            pred_dist = d_val * scale_d
            dist_mae = float(np.mean(np.abs(pred_dist - true_dist[u_v, v_v])))
        else:
            dist_mae = float("nan")
        out.update(
            {
                "lca_mae": lca_mae,
                "dist_tree_mae": dist_mae,
                "lca_scale_g": scale_g,
                "tree_dist_scale_d": scale_d,
            }
        )
    return out


@torch.no_grad()
def evaluate_model_full(
    model: torch.nn.Module,
    tree: Any,
    splits: Dict[str, np.ndarray],
    hard: bool = True,
    tau: float = 0.05,
    n_iters: Optional[int] = None,
    compute_lca: bool = True,
) -> Dict[str, Any]:
    model.eval()
    if isinstance(model, HypT3LoopModel) or hasattr(model, "forward_trajectory"):
        y = model(tree.features, hard=hard, tau=tau, n_iters=n_iters)
    else:
        y = model(tree.features, hard=hard, tau=tau)
    metrics = _eval_y_arrays(model, tree, splits, y, compute_lca=compute_lca)
    r_hyp_mean = float(model.radius(y).detach().cpu().numpy().mean())
    metrics["r_hyp_mean"] = r_hyp_mean
    return metrics


def train_and_evaluate_single_exp002(
    model_name: str,
    tree: Any,
    hidden_dim: int,
    c: float,
    seed: int,
    steps: int = 300,
    lr: float = 2e-2,
    batch_dist_pairs: int = 2048,
    batch_anc_pairs: int = 512,
    tau_start: float = 1.0,
    tau_end: float = 0.05,
    lambda_anc: float = 0.5,
    lambda_root: float = 0.1,
    lambda_sat: float = LAMBDA_SAT,
    sat_threshold: float = SAT_THRESHOLD,
    in_dim: int = 32,
    checkpoint_path: Optional[str] = None,
    return_model: bool = False,
) -> Any:
    t0 = time.perf_counter()
    set_deterministic_seed(seed)

    splits = build_pair_splits(tree, seed=seed, val_ratio=0.20)
    dist_train = splits["dist_train_pairs"]
    dist_true_train = tree.dist_matrix[dist_train[:, 0], dist_train[:, 1]]
    local_mask = dist_true_train <= 2.0
    local_train = dist_train[local_mask]
    local_true = dist_true_train[local_mask]
    anc_pos_train = splits["anc_pos_train"]
    anc_neg_train = splits["anc_neg_train"]

    dist_train_t = torch.from_numpy(dist_train).long()
    dist_true_t = torch.from_numpy(dist_true_train).float()
    local_train_t = torch.from_numpy(local_train).long()
    local_true_t = torch.from_numpy(local_true).float()
    anc_pos_t = torch.from_numpy(anc_pos_train).long()
    anc_neg_t = torch.from_numpy(anc_neg_train).long()

    is_hyp = model_name.startswith("Hyp-")
    # Para modelos euclidianos gravamos c=None (como no EXP-001); hiperbolicos usam c.
    c_model = float(c) if is_hyp else 0.0
    if model_name in ("Hyp-T3-Banach-R4", "Hyp-T3-Banach-R8", "Hyp-T3-Eq-R4", "Hyp-T3-Eq-R8"):
        model = build_competitor_run02(model_name, hidden_dim, c_model, in_dim=in_dim)
    else:
        model = build_competitor(model_name, hidden_dim, c_model, in_dim=in_dim)

    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
        optimizer, T_max=steps, eta_min=lr * 0.1
    )

    n_dist = len(dist_train_t)
    n_local = len(local_train_t)
    n_pos = len(anc_pos_t)
    n_neg = len(anc_neg_t)
    n_local_batch = min(batch_dist_pairs // 4, n_local)
    n_global_batch = min(batch_dist_pairs - n_local_batch, n_dist)
    n_pos_batch = min(batch_anc_pairs // 2, n_pos)
    n_neg_batch = min(batch_anc_pairs // 2, n_neg)

    nan_detected = False
    final_loss = float("nan")
    final_tau = tau_end

    model.train()
    for step in range(steps):
        frac = step / max(steps - 1, 1)
        tau = tau_start * ((tau_end / tau_start) ** frac)
        final_tau = tau
        optimizer.zero_grad(set_to_none=True)
        y = model(tree.features, hard=False, tau=tau)

        idx_g = torch.randint(0, n_dist, (n_global_batch,))
        idx_l = torch.randint(0, n_local, (n_local_batch,))
        u_d = torch.cat([dist_train_t[idx_g, 0], local_train_t[idx_l, 0]], dim=0)
        v_d = torch.cat([dist_train_t[idx_g, 1], local_train_t[idx_l, 1]], dim=0)
        dt = torch.cat([dist_true_t[idx_g], local_true_t[idx_l]], dim=0)
        dp = model.dist_pairs(y[u_d], y[v_d])
        rel_err = (dp - dt) / dt.clamp(min=1.0)
        loss_dist = (rel_err * rel_err).mean()

        idx_p = torch.randint(0, n_pos, (n_pos_batch,))
        idx_n = torch.randint(0, n_neg, (n_neg_batch,))
        pu, pv = anc_pos_t[idx_p, 0], anc_pos_t[idx_p, 1]
        nu, nv = anc_neg_t[idx_n, 0], anc_neg_t[idx_n, 1]
        all_u = torch.cat([pu, nu], dim=0)
        all_v = torch.cat([pv, nv], dim=0)
        labels = torch.cat(
            [torch.ones(n_pos_batch), torch.zeros(n_neg_batch)], dim=0
        )
        d_anc = model.dist_pairs(y[all_u], y[all_v])
        r_u = model.radius(y[all_u])
        r_v = model.radius(y[all_v])
        score_anc = r_v - r_u - d_anc
        logits_anc = 2.0 * (score_anc + 1.0)
        loss_anc = F.binary_cross_entropy_with_logits(logits_anc, labels)

        r_root = model.radius(y[0:1])
        loss_root = (r_root * r_root).mean()

        loss = loss_dist + lambda_anc * loss_anc + lambda_root * loss_root
        if is_hyp and c_model > 0.0 and lambda_sat > 0.0:
            sq_norm = (y * y).sum(dim=-1).clamp(min=1e-12)
            r_tilde = torch.sqrt(sq_norm) * math.sqrt(c_model)
            sat_pen = torch.relu(r_tilde - sat_threshold).pow(2).mean()
            loss = loss + lambda_sat * sat_pen

        if not torch.isfinite(loss):
            nan_detected = True
            break
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=5.0)
        optimizer.step()
        scheduler.step()
        final_loss = float(loss.item())

    metrics = evaluate_model_full(
        model, tree, splits, hard=True, tau=tau_end, compute_lca=True
    )
    if isinstance(model, HypT3AttractorModel):
        audit = audit_competitor_ops_and_memory_run02(model)
    else:
        from .layers_loop import audit_competitor_ops_and_memory

        audit = audit_competitor_ops_and_memory(model)
    audit["model"] = model_name
    eta_bit = metrics["mAP"] / max(audit["effective_kb"], 1e-12)
    elapsed = time.perf_counter() - t0

    if checkpoint_path is not None:
        torch.save(model.state_dict(), checkpoint_path)

    row = {
        "model": model_name,
        "tree": tree.name,
        "b_effective": tree.b_effective,
        "depth_max": tree.depth_max,
        "n_nodes": tree.n_nodes,
        "dim": int(hidden_dim),
        "c": float(c) if is_hyp else None,
        "seed": int(seed),
        "steps": int(steps),
        "final_loss": float(final_loss),
        "final_tau": float(final_tau),
        "nan_detected": bool(nan_detected),
        "elapsed_sec": float(elapsed),
        "mAP_hard": metrics["mAP"],
        "distortion_all_hard": metrics["distortion_all"],
        "distortion_val_hard": metrics["distortion_val"],
        "ancestry_auc_val_hard": metrics["ancestry_auc_val"],
        "r_med": metrics["r_med"],
        "r_hyp_mean": metrics["r_hyp_mean"],
        "r_hyp_from_rmed": metrics["r_hyp_from_rmed"],
        "chi": metrics["chi"],
        "r_tilde": metrics["r_tilde"],
        "lca_mae": metrics["lca_mae"],
        "dist_tree_mae": metrics["dist_tree_mae"],
        "lca_scale_g": metrics["lca_scale_g"],
        "tree_dist_scale_d": metrics["tree_dist_scale_d"],
        **audit,
        "eta_bit": float(eta_bit),
    }
    if return_model:
        return row, model
    return row


@torch.no_grad()
def _eval_mAP_dist_from_y(
    model: torch.nn.Module,
    tree: Any,
    splits: Dict[str, np.ndarray],
    y: torch.Tensor,
) -> Dict[str, float]:
    dmat = model.dist_matrix(y).detach().cpu().numpy()
    return {
        "mAP": float(compute_hierarchical_map(dmat, tree.adj)),
        "distortion_val": float(
            compute_mean_relative_distortion(
                dmat, tree.dist_matrix, pairs=splits["dist_val_pairs"]
            )
        ),
    }


@torch.no_grad()
def post_training_evaluate(
    model: torch.nn.Module,
    tree: Any,
    seed: int,
    eps_values: List[float],
    extrap_iters: int = 32,
) -> Dict[str, Any]:
    """Extrapolacao 4x, parada adaptativa por delta, Spearman e Zero-Delta."""
    model.eval()
    splits = build_pair_splits(tree, seed=seed, val_ratio=0.20)
    x = tree.features

    # --- 1. Extrapolacao R=8 -> R=extrap_iters (32) ---
    traj = model.forward_trajectory(
        x, hard=True, n_iters=extrap_iters, collect_states=True
    )
    states = traj["states"]  # estados[0]=h0, estados[t]=h_t
    delta_l1 = np.array(
        [float(v.item()) for v in traj["delta_l1"]], dtype=np.float64
    )
    norm_inf = np.array(
        [float(v.item()) for v in traj["norm_inf"]], dtype=np.float64
    )
    map_por_t: List[float] = []
    dist_por_t: List[float] = []
    for t in range(1, extrap_iters + 1):
        y_t = exp0(states[t], model.c)
        ev = _eval_mAP_dist_from_y(model, tree, splits, y_t)
        map_por_t.append(ev["mAP"])
        dist_por_t.append(ev["distortion_val"])

    safe_delta = delta_l1 + 1e-9
    rho = np.ones(extrap_iters, dtype=np.float64)
    rho[1:] = safe_delta[1:] / safe_delta[:-1]
    lambda_hat = float(np.mean(np.log(rho[1:])))
    drop_map_8_to_32 = float(map_por_t[7] - map_por_t[extrap_iters - 1])

    # --- 2. Parada adaptativa por delta ---
    r8_y = exp0(states[8], model.c)
    base8 = _eval_mAP_dist_from_y(model, tree, splits, r8_y)
    base_full_metrics = _eval_y_arrays(model, tree, splits, r8_y, compute_lca=True)
    adaptive: Dict[str, Any] = {}
    depths = tree.depths.astype(np.float64)
    for eps in eps_values:
        out = model.infer_adaptive(x, eps=eps, max_steps=8, return_details=False)
        y_eps = out["y"]
        ev_eps = _eval_y_arrays(model, tree, splits, y_eps, compute_lca=True)
        steps = out["steps"].detach().cpu().numpy().astype(np.float64)
        mean_steps = float(out["mean_steps"])
        savings = float(1.0 - mean_steps / 8.0)
        if np.std(steps) > 1e-12 and np.std(depths) > 1e-12:
            rho_s, p_s = spearmanr(depths, steps)
            spearman_r = float(rho_s) if np.isfinite(rho_s) else None
            spearman_p = float(p_s) if np.isfinite(p_s) else None
        else:
            spearman_r = None
            spearman_p = None
        # passos por profundidade (agregado)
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
            "mAP_drop_vs_R8": float(base8["mAP"] - ev_eps["mAP"]),
            "spearman_depth_steps": spearman_r,
            "spearman_p": spearman_p,
            "steps_by_depth": steps_by_depth,
        }

    # --- 3. Invariância Zero-Delta ---
    cache = {"x": x.clone(), "y": r8_y.clone(), "h": states[8].clone()}
    z_out = model.infer_adaptive(
        x.clone(), eps=float(eps_values[0]), max_steps=8, cache=cache
    )
    zero_delta = {
        "delta_x_zero": bool(z_out["delta_x_zero"]),
        "steps_executed_mean": float(z_out["mean_steps"]),
        "steps_executed_sum": int(z_out["steps_sum"]),
        "core_ops": int(z_out["core_ops"]),
        "core_calls": int(z_out["core_calls"]),
        "y_identico_ao_cache": bool(torch.equal(z_out["y"], r8_y)),
    }

    return {
        "model": model.model_name,
        "tree": tree.name,
        "dim": model.hidden_dim,
        "c": model.c,
        "seed": int(seed),
        "extrapolacao": {
            "R_treino": 8,
            "R_teste": int(extrap_iters),
            "Lambda": float(model.lam),
            "max_norm_inf_t32": float(norm_inf[extrap_iters - 1]),
            "max_norm_inf_todos_t": float(np.max(norm_inf)),
            "norm_inf_por_t": [float(v) for v in norm_inf],
            "delta_l1_por_t": [float(v) for v in delta_l1],
            "rho_por_t": [float(v) for v in rho],
            "lambda_hat": lambda_hat,
            "mAP_por_t": map_por_t,
            "distortion_por_t": dist_por_t,
            "mAP_t8": float(map_por_t[7]),
            "mAP_t32": float(map_por_t[extrap_iters - 1]),
            "queda_mAP_t8_para_t32": drop_map_8_to_32,
            "distortion_t8": float(dist_por_t[7]),
            "distortion_t32": float(dist_por_t[extrap_iters - 1]),
            "max_norm_ok": bool(float(norm_inf[extrap_iters - 1]) <= model.lam + 1e-6),
            "lambda_negativo": bool(lambda_hat < 0.0),
            "queda_mAP_ok": bool(drop_map_8_to_32 <= 0.02),
        },
        "parada_adaptativa": adaptive,
        "zero_delta": zero_delta,
        "R8_referencia": {
            "mAP_hard": float(base_full_metrics["mAP"]),
            "distortion_val_hard": float(base_full_metrics["distortion_val"]),
            "ancestry_auc_val_hard": float(base_full_metrics["ancestry_auc_val"]),
            "lca_mae": float(base_full_metrics["lca_mae"]),
        },
    }
