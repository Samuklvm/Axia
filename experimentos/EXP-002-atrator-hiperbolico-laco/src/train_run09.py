"""Treino e avaliacao da EXP-002 run_09 (DualSparse + AnisoCSD2-16/AnisoShift-8 + p_i).

Perda v9: 600 passos, 65/15/20, lambda_dist=1.65, lambda_anc=1.15,
lambda_rad_anc=0.18 (m_rad=0.10), lambda_gromov=0.22, lambda_root=0.12,
lambda_eq=0.25 (stopgrad + 0.05*||h1(root)-h0(root)||_1), lambda_rad=0.15
(casca [0.72,0.96]); leitura anisotropica quantizada por STE a partir do passo 80.
"""

from __future__ import annotations

import math
import time
from typing import Any, Dict, Optional

import numpy as np
import torch
import torch.nn.functional as F

from .exp001_bridge import build_pair_splits
from .layers_run09 import (
    S5D10_A2, S5D12_AS, S7D12_A2, STATIC_V9,
    HypT3DualSparseAnisoModel,
    audit_dualsparse_aniso_ops_and_memory,
    build_competitor_run09,
)
from .train_exp002 import configure_deterministic_torch, evaluate_model_full, set_deterministic_seed
from .train_run03 import normalized_equilibrium_loss
from .train_run04 import (
    build_train_strata,
    gromov_alignment_loss,
    lr_at_step,
    quant_warmup_at_step,
)
from .train_run05 import _build_optimizer_run05
from .train_run07 import build_direct_edge_pairs

RUN09_STEPS = 600
RUN09_LR = 0.04
RUN09_WARMUP_LR_STEPS = 30
RUN09_LR_MIN = 0.002
RUN09_GRAD_CLIP = 2.0
RUN09_QUANT_WARMUP_STEPS = 80
RUN09_READOUT_QUANT_START = 80
LAMBDA_DIST_09 = 1.65
LAMBDA_ANC_09 = 1.15
LAMBDA_RAD_ANC_09 = 0.18
RAD_ANC_MARGIN_09 = 0.10
LAMBDA_GROMOV_09 = 0.22
LAMBDA_ROOT_09 = 0.12
LAMBDA_EQ_09 = 0.25
LAMBDA_RAD_09 = 0.15
RADIAL_FLOOR_09 = 0.72
RADIAL_CEIL_09 = 0.96
GROMOV_SCALE_INIT_09 = 0.5
ROOT_EQ_WEIGHT_09 = 0.05
RUN09_MODELS = [S5D10_A2, S5D12_AS, S7D12_A2]


def sample_stratified_batch_v9(
    strata: Dict[str, Any], n_total: int = 2048, generator: Optional[torch.Generator] = None
) -> Dict[str, torch.Tensor]:
    """65% uniformes + 15% locais (d<=2) + 20% ancestrais, estritamente treino."""
    n_local = int(round(0.15 * n_total))
    n_anc = int(round(0.20 * n_total))
    n_unif = int(n_total) - n_local - n_anc

    def _sample(key: str, count: int) -> Dict[str, torch.Tensor]:
        src = strata[key]
        size = int(src["u"].numel())
        if size <= 0 or count <= 0:
            return {kk: src[kk][:0] for kk in ("u", "v", "dist", "lca")}
        idx = torch.randint(0, size, (int(count),), generator=generator)
        return {kk: src[kk][idx] for kk in ("u", "v", "dist", "lca")}

    parts = [_sample("uniform", n_unif), _sample("local", n_local), _sample("anc", n_anc)]
    return {kk: torch.cat([p[kk] for p in parts], dim=0) for kk in ("u", "v", "dist", "lca")}


def _geom_loss_from_y_v9(
    model: torch.nn.Module, y: torch.Tensor, u_d: torch.Tensor, v_d: torch.Tensor,
    dt: torch.Tensor, all_u: torch.Tensor, all_v: torch.Tensor, labels: torch.Tensor,
    edge_u: torch.Tensor, edge_v: torch.Tensor,
    lambda_dist: float = LAMBDA_DIST_09, lambda_anc: float = LAMBDA_ANC_09,
    lambda_rad_anc: float = LAMBDA_RAD_ANC_09, m_rad: float = RAD_ANC_MARGIN_09,
    lambda_root: float = LAMBDA_ROOT_09, lambda_rad: float = LAMBDA_RAD_09,
    radial_floor: float = RADIAL_FLOOR_09, radial_ceil: float = RADIAL_CEIL_09,
) -> torch.Tensor:
    c = float(model.c)
    dp = model.dist_pairs(y[u_d], y[v_d])
    loss_dist = ((dp - dt).abs() / dt.clamp(min=1.0)).mean()

    d_anc = model.dist_pairs(y[all_u], y[all_v])
    r_u = model.radius(y[all_u])
    r_v = model.radius(y[all_v])
    score_anc = r_v - r_u - d_anc
    loss_anc = F.binary_cross_entropy_with_logits(2.0 * (score_anc + 1.0), labels)

    if edge_u.numel() > 0:
        r_pu = model.radius(y[edge_u])
        r_pv = model.radius(y[edge_v])
        loss_rad_anc = torch.relu(float(m_rad) - (r_pv - r_pu)).mean()
    else:
        loss_rad_anc = y.sum() * 0.0

    r_root = model.radius(y[0:1])
    loss_root = (r_root * r_root).mean()

    r_tilde_mean = torch.sqrt((y * y).sum(dim=-1).clamp(min=1e-12)).mean() * math.sqrt(c)
    loss_rad = (
        torch.relu(float(radial_floor) - r_tilde_mean).pow(2)
        + torch.relu(r_tilde_mean - float(radial_ceil)).pow(2)
    )
    return (
        float(lambda_dist) * loss_dist
        + float(lambda_anc) * loss_anc
        + float(lambda_rad_anc) * loss_rad_anc
        + float(lambda_root) * loss_root
        + float(lambda_rad) * loss_rad
    )


def train_and_evaluate_single_run09(
    model_name: str, tree: Any, hidden_dim: int = 32, c: float = 0.25, seed: int = 42,
    steps: int = RUN09_STEPS, lr: float = RUN09_LR, warmup_lr_steps: int = RUN09_WARMUP_LR_STEPS,
    lr_min: float = RUN09_LR_MIN, grad_clip: float = RUN09_GRAD_CLIP,
    quant_warmup_steps: int = RUN09_QUANT_WARMUP_STEPS,
    readout_quant_start: int = RUN09_READOUT_QUANT_START,
    batch_dist_pairs: int = 2048, batch_anc_pairs: int = 768, batch_edge_pairs: int = 256,
    tau_start: float = 1.0, tau_end: float = 0.05,
    lambda_dist: float = LAMBDA_DIST_09, lambda_anc: float = LAMBDA_ANC_09,
    lambda_rad_anc: float = LAMBDA_RAD_ANC_09, m_rad: float = RAD_ANC_MARGIN_09,
    lambda_gromov: float = LAMBDA_GROMOV_09, lambda_root: float = LAMBDA_ROOT_09,
    lambda_rad: float = LAMBDA_RAD_09, lambda_eq: float = LAMBDA_EQ_09,
    in_dim: int = 32, gromov_scale_init: float = GROMOV_SCALE_INIT_09,
    shift_in_log2_init: float = 1.0,
    splits_override: Optional[Dict[str, np.ndarray]] = None,
    return_model: bool = False,
) -> Any:
    t0 = time.perf_counter()
    set_deterministic_seed(seed)
    configure_deterministic_torch()

    splits = splits_override if splits_override is not None else build_pair_splits(tree, seed=seed, val_ratio=0.20)
    strata = build_train_strata(splits, tree)
    depth_t = strata["depths"]

    anc_pos_t = torch.from_numpy(splits["anc_pos_train"].astype(np.int64)).long()
    anc_neg_t = torch.from_numpy(splits["anc_neg_train"].astype(np.int64)).long()
    edge_pairs_t = build_direct_edge_pairs(tree, splits)
    n_pos, n_neg = len(anc_pos_t), len(anc_neg_t)
    n_pos_batch = min(batch_anc_pairs // 2, n_pos)
    n_neg_batch = min(batch_anc_pairs // 2, n_neg)
    n_edge = min(int(batch_edge_pairs), len(edge_pairs_t))

    model = build_competitor_run09(
        model_name, hidden_dim=hidden_dim, c=c, in_dim=in_dim,
        shift_in_log2_init=shift_in_log2_init,
    )
    is_loop = isinstance(model, HypT3DualSparseAnisoModel)
    gromov_log_scale = torch.nn.Parameter(
        torch.tensor(math.log(max(float(gromov_scale_init), 1e-6)), dtype=torch.float32)
    )
    optimizer = _build_optimizer_run05(model, gromov_log_scale, lr)

    nan_detected = False
    final_loss = float("nan")
    final_tau = tau_end
    R = int(getattr(model, "n_iters", 8)) if is_loop else 1

    model.train()
    for step in range(steps):
        lr_now = lr_at_step(step, steps, lr, warmup_lr_steps, lr_min)
        for grp in optimizer.param_groups:
            grp["lr"] = lr_now
        frac = step / max(steps - 1, 1)
        tau = tau_start * ((tau_end / tau_start) ** frac)
        final_tau = tau
        optimizer.zero_grad(set_to_none=True)

        batch = sample_stratified_batch_v9(strata, n_total=batch_dist_pairs)
        u_d, v_d = batch["u"], batch["v"]
        dt, lca_true = batch["dist"], batch["lca"]
        idx_p = torch.randint(0, n_pos, (n_pos_batch,))
        idx_n = torch.randint(0, n_neg, (n_neg_batch,))
        pu, pv = anc_pos_t[idx_p, 0], anc_pos_t[idx_p, 1]
        nu, nv = anc_neg_t[idx_n, 0], anc_neg_t[idx_n, 1]
        all_u = torch.cat([pu, nu], dim=0); all_v = torch.cat([pv, nv], dim=0)
        labels = torch.cat([torch.ones(n_pos_batch), torch.zeros(n_neg_batch)], dim=0)
        if n_edge > 0:
            ei = torch.randint(0, len(edge_pairs_t), (n_edge,))
            edge_u, edge_v = edge_pairs_t[ei, 0], edge_pairs_t[ei, 1]
        else:
            edge_u, edge_v = pu[:0], pv[:0]

        if is_loop:
            w_quant = quant_warmup_at_step(step, quant_warmup_steps)
            model.set_readout_quantized(step >= readout_quant_start)
            traj = model.forward_trajectory(
                tree.features, hard=False, tau=tau, n_iters=R,
                collect_states=True, quant_warmup=w_quant,
            )
            states = traj["states"]; h_R = states[R]; h_Rm1 = states[R - 1]
            y_mid = model.decode(states[R // 2], hard=False)
            y_R = model.decode(h_R, hard=False)

            def _Lg(y_state: torch.Tensor) -> torch.Tensor:
                return _geom_loss_from_y_v9(
                    model, y_state, u_d, v_d, dt, all_u, all_v, labels, edge_u, edge_v,
                    lambda_dist=lambda_dist, lambda_anc=lambda_anc, lambda_rad_anc=lambda_rad_anc,
                    m_rad=m_rad, lambda_root=lambda_root, lambda_rad=lambda_rad,
                )

            loss_geom = 0.35 * _Lg(y_mid) + 0.65 * _Lg(y_R)
            loss_eq = normalized_equilibrium_loss(h_R, h_Rm1)
            loss_root_eq = float(ROOT_EQ_WEIGHT_09) * (states[1][0] - states[0][0]).abs().sum()
            loss_gromov = gromov_alignment_loss(model, y_R, u_d, v_d, lca_true, depth_t, gromov_log_scale)
            loss = loss_geom + float(lambda_eq) * loss_eq + loss_root_eq + float(lambda_gromov) * loss_gromov
        else:
            y = model(tree.features, hard=False, tau=tau)
            loss_geom = _geom_loss_from_y_v9(
                model, y, u_d, v_d, dt, all_u, all_v, labels, edge_u, edge_v,
                lambda_dist=lambda_dist, lambda_anc=lambda_anc, lambda_rad_anc=lambda_rad_anc,
                m_rad=m_rad, lambda_root=lambda_root, lambda_rad=lambda_rad,
            )
            loss_gromov = gromov_alignment_loss(model, y, u_d, v_d, lca_true, depth_t, gromov_log_scale)
            loss = loss_geom + float(lambda_gromov) * loss_gromov

        if not torch.isfinite(loss):
            nan_detected = True
            break
        loss.backward()
        torch.nn.utils.clip_grad_norm_(list(model.parameters()) + [gromov_log_scale], max_norm=float(grad_clip))
        optimizer.step()
        final_loss = float(loss.item())

    metrics = evaluate_model_full(model, tree, splits, hard=True, tau=tau_end, compute_lca=True)
    audit = audit_dualsparse_aniso_ops_and_memory(model)
    audit["model"] = model_name
    eta_bit = metrics["mAP"] / max(audit["effective_kb"], 1e-12)
    elapsed = time.perf_counter() - t0

    row = {
        "model": model_name, "tree": tree.name, "b_effective": tree.b_effective,
        "depth_max": tree.depth_max, "n_nodes": tree.n_nodes, "dim": int(hidden_dim),
        "c": float(c), "seed": int(seed), "steps": int(steps), "lr": float(lr),
        "lr_min": float(lr_min), "warmup_lr_steps": int(warmup_lr_steps),
        "quant_warmup_steps": int(quant_warmup_steps) if is_loop else 0,
        "readout_quant_start": int(readout_quant_start) if is_loop else None,
        "lambda_dist": float(lambda_dist), "lambda_anc": float(lambda_anc),
        "lambda_rad_anc": float(lambda_rad_anc), "m_rad": float(m_rad),
        "lambda_root": float(lambda_root), "lambda_rad": float(lambda_rad),
        "lambda_eq": float(lambda_eq) if is_loop else 0.0, "lambda_gromov": float(lambda_gromov),
        "root_eq_weight": float(ROOT_EQ_WEIGHT_09) if is_loop else 0.0,
        "final_loss": float(final_loss), "final_tau": float(final_tau),
        "gromov_scale_final": float(torch.exp(gromov_log_scale.detach()).item()),
        "nan_detected": bool(nan_detected), "elapsed_sec": float(elapsed),
        "mAP_hard": metrics["mAP"], "distortion_all_hard": metrics["distortion_all"],
        "distortion_val_hard": metrics["distortion_val"], "ancestry_auc_val_hard": metrics["ancestry_auc_val"],
        "r_med": metrics["r_med"], "r_hyp_mean": metrics["r_hyp_mean"],
        "r_hyp_from_rmed": metrics["r_hyp_from_rmed"], "chi": metrics["chi"],
        "r_tilde": metrics["r_tilde"], "lca_mae": metrics["lca_mae"],
        "dist_tree_mae": metrics["dist_tree_mae"], "lca_scale_g": metrics["lca_scale_g"],
        "tree_dist_scale_d": metrics["tree_dist_scale_d"], **audit, "eta_bit": float(eta_bit),
    }
    if return_model:
        return row, model
    return row
