"""Treino e avaliacao da EXP-002 run_06 (FWHT-16 + SparseBanach + IsoCSD-16).

Perda v6:
  L_geom = lambda_dist * L_dist(L1 relativa)
           + lambda_anc * BCE_anc
           + lambda_rad_anc * mean ReLU(m_rad - (r_hyp(child)-r_hyp(parent)))
           + lambda_root * R(raiz)^2
           + lambda_rad * hinge(r_tilde in [0.70, 0.96])
  L_total = 0.35 L_geom(h_{R/2}) + 0.65 L_geom(h_R)
            + lambda_eq L_eq + lambda_gromov L_gromov(h_R)

Batch 2048 = 60% uniformes (1228) + 20% locais (410) + 20% ancestrais (410),
estritamente treino. Otimizador AdamW lr=0.04 warmup 20 cosseno ate 0.005,
grad_clip 2.0, quant_warmup 50, wd=1e-4 apenas em W; leitura IsoCSD-16
continua nos primeiros 250 passos e projetada por STE na tabela T16 depois.
"""

from __future__ import annotations

import math
import time
from typing import Any, Dict, Optional

import numpy as np
import torch
import torch.nn.functional as F

from .exp001_bridge import build_pair_splits
from .layers_run06 import (
    STATIC_V6,
    HypT3FWHTBanachIso16Model,
    audit_fwht_isocsd16_ops_and_memory,
    build_competitor_run06,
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

RUN06_STEPS = 400
RUN06_LR = 0.04
RUN06_WARMUP_LR_STEPS = 20
RUN06_LR_MIN = 0.005
RUN06_GRAD_CLIP = 2.0
RUN06_QUANT_WARMUP_STEPS = 50
RUN06_READOUT_QUANT_START = 250
LAMBDA_DIST_06 = 1.15
LAMBDA_ANC_06 = 0.90
LAMBDA_RAD_ANC_06 = 0.25
RAD_ANC_MARGIN_06 = 0.1
LAMBDA_GROMOV_06 = 0.15
LAMBDA_ROOT_06 = 0.1
LAMBDA_EQ_06 = 0.25
LAMBDA_RAD_06 = 0.15
RADIAL_FLOOR_06 = 0.70
RADIAL_CEIL_06 = 0.96
GROMOV_SCALE_INIT_06 = 0.5
RUN06_MODELS = [
    "Hyp-T3-FWHT-SparseBanach5-Iso16-R8",
    "Hyp-T3-FWHT-SparseBanach7-Iso16-R8",
]


def sample_stratified_batch_v6(
    strata: Dict[str, Any],
    n_total: int = 2048,
    generator: Optional[torch.Generator] = None,
) -> Dict[str, torch.Tensor]:
    """60% uniformes + 20% locais (d<=2) + 20% ancestrais, estritamente treino."""
    n_local = int(round(0.20 * n_total))
    n_anc = int(round(0.20 * n_total))
    n_unif = int(n_total) - n_local - n_anc

    def _sample(key: str, count: int) -> Dict[str, torch.Tensor]:
        src = strata[key]
        size = int(src["u"].numel())
        if size <= 0 or count <= 0:
            return {kk: src[kk][:0] for kk in ("u", "v", "dist", "lca")}
        idx = torch.randint(0, size, (int(count),), generator=generator)
        return {kk: src[kk][idx] for kk in ("u", "v", "dist", "lca")}

    parts = [
        _sample("uniform", n_unif),
        _sample("local", n_local),
        _sample("anc", n_anc),
    ]
    return {kk: torch.cat([p[kk] for p in parts], dim=0) for kk in ("u", "v", "dist", "lca")}


def _geom_loss_from_y_v6(
    model: torch.nn.Module,
    y: torch.Tensor,
    u_d: torch.Tensor,
    v_d: torch.Tensor,
    dt: torch.Tensor,
    all_u: torch.Tensor,
    all_v: torch.Tensor,
    labels: torch.Tensor,
    pos_u: torch.Tensor,
    pos_v: torch.Tensor,
    lambda_dist: float = LAMBDA_DIST_06,
    lambda_anc: float = LAMBDA_ANC_06,
    lambda_rad_anc: float = LAMBDA_RAD_ANC_06,
    m_rad: float = RAD_ANC_MARGIN_06,
    lambda_root: float = LAMBDA_ROOT_06,
    lambda_rad: float = LAMBDA_RAD_06,
    radial_floor: float = RADIAL_FLOOR_06,
    radial_ceil: float = RADIAL_CEIL_06,
) -> torch.Tensor:
    c = float(model.c)
    dp = model.dist_pairs(y[u_d], y[v_d])
    loss_dist = ((dp - dt).abs() / dt.clamp(min=1.0)).mean()

    d_anc = model.dist_pairs(y[all_u], y[all_v])
    r_u = model.radius(y[all_u])
    r_v = model.radius(y[all_v])
    score_anc = r_v - r_u - d_anc
    logits_anc = 2.0 * (score_anc + 1.0)
    loss_anc = F.binary_cross_entropy_with_logits(logits_anc, labels)

    # Margem radial de ancestralidade: garante r_hyp(filho) >= r_hyp(pai) + m_rad
    r_pu = model.radius(y[pos_u])
    r_pv = model.radius(y[pos_v])
    loss_rad_anc = torch.relu(float(m_rad) - (r_pv - r_pu)).mean()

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


def train_and_evaluate_single_run06(
    model_name: str,
    tree: Any,
    hidden_dim: int = 32,
    c: float = 0.25,
    seed: int = 42,
    steps: int = RUN06_STEPS,
    lr: float = RUN06_LR,
    warmup_lr_steps: int = RUN06_WARMUP_LR_STEPS,
    lr_min: float = RUN06_LR_MIN,
    grad_clip: float = RUN06_GRAD_CLIP,
    quant_warmup_steps: int = RUN06_QUANT_WARMUP_STEPS,
    readout_quant_start: int = RUN06_READOUT_QUANT_START,
    batch_dist_pairs: int = 2048,
    batch_anc_pairs: int = 512,
    tau_start: float = 1.0,
    tau_end: float = 0.05,
    lambda_dist: float = LAMBDA_DIST_06,
    lambda_anc: float = LAMBDA_ANC_06,
    lambda_rad_anc: float = LAMBDA_RAD_ANC_06,
    m_rad: float = RAD_ANC_MARGIN_06,
    lambda_gromov: float = LAMBDA_GROMOV_06,
    lambda_root: float = LAMBDA_ROOT_06,
    lambda_rad: float = LAMBDA_RAD_06,
    lambda_eq: float = LAMBDA_EQ_06,
    in_dim: int = 32,
    gromov_scale_init: float = GROMOV_SCALE_INIT_06,
    shift_in_log2_init: float = 1.0,
    splits_override: Optional[Dict[str, np.ndarray]] = None,
    return_model: bool = False,
) -> Any:
    t0 = time.perf_counter()
    set_deterministic_seed(seed)
    configure_deterministic_torch()

    splits = (
        splits_override
        if splits_override is not None
        else build_pair_splits(tree, seed=seed, val_ratio=0.20)
    )
    strata = build_train_strata(splits, tree)
    depth_t = strata["depths"]

    anc_pos_t = torch.from_numpy(splits["anc_pos_train"].astype(np.int64)).long()
    anc_neg_t = torch.from_numpy(splits["anc_neg_train"].astype(np.int64)).long()
    n_pos = len(anc_pos_t)
    n_neg = len(anc_neg_t)
    n_pos_batch = min(batch_anc_pairs // 2, n_pos)
    n_neg_batch = min(batch_anc_pairs // 2, n_neg)

    model = build_competitor_run06(
        model_name, hidden_dim=hidden_dim, c=c, in_dim=in_dim,
        shift_in_log2_init=shift_in_log2_init,
    )
    is_loop = isinstance(model, HypT3FWHTBanachIso16Model)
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

        batch = sample_stratified_batch_v6(strata, n_total=batch_dist_pairs)
        u_d, v_d = batch["u"], batch["v"]
        dt, lca_true = batch["dist"], batch["lca"]

        idx_p = torch.randint(0, n_pos, (n_pos_batch,))
        idx_n = torch.randint(0, n_neg, (n_neg_batch,))
        pu, pv = anc_pos_t[idx_p, 0], anc_pos_t[idx_p, 1]
        nu, nv = anc_neg_t[idx_n, 0], anc_neg_t[idx_n, 1]
        all_u = torch.cat([pu, nu], dim=0)
        all_v = torch.cat([pv, nv], dim=0)
        labels = torch.cat([torch.ones(n_pos_batch), torch.zeros(n_neg_batch)], dim=0)

        if is_loop:
            w_quant = quant_warmup_at_step(step, quant_warmup_steps)
            model.set_readout_quantized(step >= readout_quant_start)
            traj = model.forward_trajectory(
                tree.features, hard=False, tau=tau, n_iters=R,
                collect_states=True, quant_warmup=w_quant,
            )
            states = traj["states"]
            h_R = states[R]
            h_Rm1 = states[R - 1]
            y_mid = model.decode(states[R // 2], hard=False)
            y_R = model.decode(h_R, hard=False)

            def _Lg(y_state: torch.Tensor) -> torch.Tensor:
                return _geom_loss_from_y_v6(
                    model, y_state, u_d, v_d, dt, all_u, all_v, labels, pu, pv,
                    lambda_dist=lambda_dist, lambda_anc=lambda_anc,
                    lambda_rad_anc=lambda_rad_anc, m_rad=m_rad,
                    lambda_root=lambda_root, lambda_rad=lambda_rad,
                )

            loss_geom = 0.35 * _Lg(y_mid) + 0.65 * _Lg(y_R)
            loss_eq = normalized_equilibrium_loss(h_R, h_Rm1)
            loss_gromov = gromov_alignment_loss(
                model, y_R, u_d, v_d, lca_true, depth_t, gromov_log_scale
            )
            loss = loss_geom + float(lambda_eq) * loss_eq + float(lambda_gromov) * loss_gromov
        else:
            y = model(tree.features, hard=False, tau=tau)
            loss_geom = _geom_loss_from_y_v6(
                model, y, u_d, v_d, dt, all_u, all_v, labels, pu, pv,
                lambda_dist=lambda_dist, lambda_anc=lambda_anc,
                lambda_rad_anc=lambda_rad_anc, m_rad=m_rad,
                lambda_root=lambda_root, lambda_rad=lambda_rad,
            )
            loss_gromov = gromov_alignment_loss(
                model, y, u_d, v_d, lca_true, depth_t, gromov_log_scale
            )
            loss = loss_geom + float(lambda_gromov) * loss_gromov

        if not torch.isfinite(loss):
            nan_detected = True
            break
        loss.backward()
        torch.nn.utils.clip_grad_norm_(
            list(model.parameters()) + [gromov_log_scale], max_norm=float(grad_clip)
        )
        optimizer.step()
        if is_loop and hasattr(model, "readout"):
            with torch.no_grad():
                model.readout.alpha_soft.clamp_(0.05, 2.5)
        final_loss = float(loss.item())

    metrics = evaluate_model_full(model, tree, splits, hard=True, tau=tau_end, compute_lca=True)
    audit = audit_fwht_isocsd16_ops_and_memory(model)
    audit["model"] = model_name
    eta_bit = metrics["mAP"] / max(audit["effective_kb"], 1e-12)
    elapsed = time.perf_counter() - t0

    row = {
        "model": model_name,
        "tree": tree.name,
        "b_effective": tree.b_effective,
        "depth_max": tree.depth_max,
        "n_nodes": tree.n_nodes,
        "dim": int(hidden_dim),
        "c": float(c),
        "seed": int(seed),
        "steps": int(steps),
        "lr": float(lr),
        "lr_min": float(lr_min),
        "warmup_lr_steps": int(warmup_lr_steps),
        "quant_warmup_steps": int(quant_warmup_steps) if is_loop else 0,
        "readout_quant_start": int(readout_quant_start) if is_loop else None,
        "lambda_dist": float(lambda_dist),
        "lambda_anc": float(lambda_anc),
        "lambda_rad_anc": float(lambda_rad_anc),
        "m_rad": float(m_rad),
        "lambda_root": float(lambda_root),
        "lambda_rad": float(lambda_rad),
        "lambda_eq": float(lambda_eq) if is_loop else 0.0,
        "lambda_gromov": float(lambda_gromov),
        "final_loss": float(final_loss),
        "final_tau": float(final_tau),
        "gromov_scale_final": float(torch.exp(gromov_log_scale.detach()).item()),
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
