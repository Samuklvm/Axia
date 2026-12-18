"""EXP-002b: choque de mundo real (ASTs da Axia + DAG ruidoso n600 + Zero-Shot)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")

EXP_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = EXP_DIR.parents[1]
EXP002_DIR = REPO_ROOT / "experimentos" / "EXP-002-atrator-hiperbolico-laco"
sys.path.insert(0, str(EXP002_DIR))
sys.path.insert(0, str(EXP_DIR / "src"))

import argparse
import json
import math
import time
from typing import Any, Dict, List

import numpy as np
import torch
from sklearn.metrics import roc_auc_score

from datasets_real import (
    build_axia_real_ast,
    build_noisy_dag_n600,
    build_visible_splits,
    make_hidden_mask,
)
from src.layers_run06 import S7, STATIC_V6, build_competitor_run06
from src.run_experiment_exp002 import _sanitize_json, _run_pool, _utc_now, _write_csv
from src.train_exp002 import configure_deterministic_torch
from src.train_run06 import train_and_evaluate_single_run06

SEEDS = [42, 137, 2026]
MODELS = [S7, STATIC_V6, "Euc-FP32-Static"]
DATASETS = ["axia_real_ast", "noisy_dag_n600"]
DEFAULT_OUT = EXP_DIR / "resultados" / "run_01"
_DATASET_CACHE: Dict[str, Any] = {}


def get_dataset(name: str):
    if name not in _DATASET_CACHE:
        _DATASET_CACHE[name] = build_axia_real_ast() if name == "axia_real_ast" else build_noisy_dag_n600()
    return _DATASET_CACHE[name]


@torch.no_grad()
def zero_shot_metrics(model: Any, tree: Any, hidden_mask: np.ndarray) -> Dict[str, Any]:
    model.eval()
    try:
        y = model(tree.features, hard=True, tau=0.05)
    except TypeError:
        y = model(tree.features, hard=True)
    dmat = model.dist_matrix(y).detach().cpu().numpy().astype(np.float64)
    radii = model.radius(y).detach().cpu().numpy().astype(np.float64)
    n = tree.n_nodes
    hidden_idx = np.where(hidden_mask)[0]
    work = dmat.copy()
    np.fill_diagonal(work, np.inf)
    order = np.argsort(work, axis=1)
    ranks = np.empty_like(order)
    rows = np.arange(n)[:, None]
    ranks[rows, order] = np.arange(1, n + 1)[None, :]
    aps = []
    for u in hidden_idx:
        nbrs = tree.adj[int(u)]
        if not nbrs:
            continue
        nr = np.sort(ranks[int(u), nbrs].astype(np.float64))
        prec = np.arange(1, len(nr) + 1, dtype=np.float64) / nr
        aps.append(float(prec.mean()))
    map_zs = float(np.mean(aps)) if aps else float("nan")
    iu, iv = np.triu_indices(n, k=1)
    invol = hidden_mask[iu] | hidden_mask[iv]
    dp = dmat[iu[invol], iv[invol]]
    dt = tree.dist_matrix[iu[invol], iv[invol]].astype(np.float64)
    dist_zs = float(np.mean(np.abs(dp - dt) / np.maximum(dt, 1e-8)))
    # Ancestralidade zero-shot: pares positivos/negativos envolvendo nos escondidos
    anc = tree.anc_matrix
    pos_mask = anc & (hidden_mask[:, None] | hidden_mask[None, :])
    pu, pv = np.where(pos_mask)
    rng = np.random.default_rng(2027)
    if len(pu) > 12000:
        sel = rng.permutation(len(pu))[:12000]
        pu, pv = pu[sel], pv[sel]
    n_pos = len(pu)
    # negativos: reversos + pares nao relacionados envolvendo hidden
    rev_u, rev_v = pv, pu
    unrel_mask = (~anc[iu, iv]) & (~anc[iv, iu]) & invol
    cu, cv = iu[unrel_mask], iv[unrel_mask]
    if n_pos > 0 and len(cu) > 0:
        sel = rng.choice(len(cu), size=min(n_pos, len(cu)), replace=False)
        uu, vv = cu[sel], cv[sel]
        flip = rng.random(len(sel)) < 0.5
        nu = np.where(flip, vv, uu)
        nv = np.where(flip, uu, vv)
        neg_u = np.concatenate([rev_u, nu])
        neg_v = np.concatenate([rev_v, nv])
    else:
        neg_u, neg_v = rev_u, rev_v
    all_u = np.concatenate([pu, neg_u])
    all_v = np.concatenate([pv, neg_v])
    y_true = np.concatenate([np.ones(n_pos), np.zeros(len(neg_u))])
    scores = radii[all_v] - radii[all_u] - dmat[all_u, all_v]
    try:
        auc_zs = float(roc_auc_score(y_true, scores))
    except Exception:
        auc_zs = float("nan")
    return {
        "n_hidden": int(len(hidden_idx)),
        "hidden_fraction": float(len(hidden_idx) / n),
        "mAP_zeroshot": map_zs,
        "distortion_zeroshot": dist_zs,
        "ancestry_auc_zeroshot": auc_zs,
        "n_pos_zeroshot": int(n_pos),
        "n_neg_zeroshot": int(len(neg_u)),
    }


def _run_task(cfg: Dict[str, Any]) -> Dict[str, Any]:
    configure_deterministic_torch()
    tree = get_dataset(cfg["dataset"])
    hidden_mask = make_hidden_mask(tree, frac=0.15, seed=2026)
    splits = build_visible_splits(tree, hidden_mask, seed=int(cfg["seed"]), val_ratio=0.20)
    model_name = cfg["model"]
    dim = 64 if model_name == "Euc-FP32-Static" else 32
    c = 0.0 if model_name == "Euc-FP32-Static" else 0.25
    row, model = train_and_evaluate_single_run06(
        model_name=model_name, tree=tree, hidden_dim=dim, c=c,
        seed=int(cfg["seed"]), steps=400, lr=0.04,
        splits_override=splits, return_model=True,
    )
    zs = zero_shot_metrics(model, tree, hidden_mask)
    row["dataset"] = cfg["dataset"]
    row["zero_shot"] = zs
    row["hidden_fraction"] = float(0.15)
    row["origem"] = "EXP-002b_run_01"
    return row


def _stat(vals: List[float]) -> Dict[str, Any]:
    vals = [float(v) for v in vals if v is not None and math.isfinite(float(v))]
    if not vals:
        return {"mean": None, "std": None, "n": 0}
    a = np.asarray(vals, dtype=np.float64)
    return {"mean": float(a.mean()), "std": float(a.std(ddof=0)), "min": float(a.min()), "max": float(a.max()), "n": int(len(a))}


def plot_results(payload: Dict[str, Any], out_dir: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    models = MODELS
    short = {S7: "FWHT-SB7-Iso16", STATIC_V6: "Static-v6", "Euc-FP32-Static": "Euc-FP32 d=64"}
    colors = {S7: "#0b3c8c", STATIC_V6: "#2ca02c", "Euc-FP32-Static": "#111111"}
    metrics = [("mAP_zeroshot", "mAP Zero-Shot"), ("distortion_zeroshot", "Distorção Zero-Shot"), ("ancestry_auc_zeroshot", "AUC Ancestralidade Zero-Shot")]
    fig, axes = plt.subplots(2, 3, figsize=(16.0, 8.6))
    for row_i, ds in enumerate(DATASETS):
        for col_i, (mk, label) in enumerate(metrics):
            ax = axes[row_i][col_i]
            xs = np.arange(len(models)); vals, errs, cols = [], [], []
            for m in models:
                agg = payload["agregado"][ds][m]
                blk = agg[mk]
                vals.append(blk["mean"] if blk["mean"] is not None else 0.0)
                errs.append(blk["std"] if blk["std"] is not None else 0.0)
                cols.append(colors[m])
            ax.bar(xs, vals, yerr=errs, capsize=3, color=cols, alpha=0.9)
            ax.set_xticks(xs); ax.set_xticklabels([short[m] for m in models], fontsize=7)
            ax.set_title(f"{ds} — {label}"); ax.grid(True, axis="y", alpha=0.3)
            for xi, v in zip(xs, vals):
                ax.text(xi, v, f"{v:.3f}", ha="center", va="bottom", fontsize=6.5)
    fig.suptitle("EXP-002b — Mundo Real (AST da Axia + DAG ruidoso) e Zero-Shot de nós", fontsize=12)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(out_dir / "grafico_01_mundo_real_zero_shot.png", dpi=160)
    plt.close(fig)
    # Pareto bits vs mAP_zeroshot
    fig, axes = plt.subplots(1, 2, figsize=(12.0, 5.0))
    for ax, ds in zip(axes, DATASETS):
        for m in models:
            agg = payload["agregado"][ds][m]
            x = agg["bits_pct_vs_euc64"]["mean"]
            yv = agg["mAP_zeroshot"]["mean"]
            ax.scatter([x], [yv], s=90, color=colors[m], label=short[m])
            ax.annotate(short[m], (x, yv), textcoords="offset points", xytext=(5, 5), fontsize=7)
        ax.set_xscale("log"); ax.set_xlabel("% bits vs Euc-FP32 d=64"); ax.set_ylabel("mAP Zero-Shot")
        ax.set_title(f"Fronteira memória × zero-shot — {ds}"); ax.grid(True, alpha=0.3); ax.legend(fontsize=7)
    fig.suptitle("EXP-002b — Fronteira Pareto de memória/eficiência (MUL=0)", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.94)); fig.savefig(out_dir / "grafico_02_pareto_memoria_zero_shot.png", dpi=160); plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out-dir", type=str, default=str(DEFAULT_OUT))
    args = ap.parse_args()
    configure_deterministic_torch()
    out_dir = Path(args.out_dir).resolve(); out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    ds_info = {}
    for name, builder in (("axia_real_ast", build_axia_real_ast), ("noisy_dag_n600", build_noisy_dag_n600)):
        tree = builder()
        mask = make_hidden_mask(tree, frac=0.15, seed=2026)
        ds_info[name] = {
            "n_nodes": tree.n_nodes, "depth_max": tree.depth_max,
            "b_effective": tree.b_effective, "n_hidden": int(mask.sum()),
            "hidden_fraction": float(mask.mean()),
            "n_edges": int(sum(len(a) for a in tree.adj) // 2),
        }
    tasks = [{"dataset": ds, "model": m, "seed": s} for ds in DATASETS for m in MODELS for s in SEEDS]
    print(f"EXP-002b: {len(tasks)} treinos (2 datasets x 3 modelos x 3 seeds)", flush=True)
    rows = _run_pool(_run_task, tasks, args.workers, "002b")
    rows.sort(key=lambda r: (DATASETS.index(r["dataset"]), MODELS.index(r["model"]), int(r["seed"])))
    agg: Dict[str, Any] = {}
    for ds in DATASETS:
        agg[ds] = {}
        for m in MODELS:
            sub = [r for r in rows if r["dataset"] == ds and r["model"] == m]
            agg[ds][m] = {
                "n": len(sub),
                "mAP_all": _stat([r["mAP_hard"] for r in sub]),
                "mAP_zeroshot": _stat([r["zero_shot"]["mAP_zeroshot"] for r in sub]),
                "distortion_zeroshot": _stat([r["zero_shot"]["distortion_zeroshot"] for r in sub]),
                "ancestry_auc_zeroshot": _stat([r["zero_shot"]["ancestry_auc_zeroshot"] for r in sub]),
                "distortion_val_visible": _stat([r["distortion_val_hard"] for r in sub]),
                "lca_mae": _stat([r["lca_mae"] for r in sub]),
                "bits_pct_vs_euc64": _stat([r["effective_kb"] / 24.5 * 100.0 for r in sub]),
                "effective_kb": _stat([r["effective_kb"] for r in sub]),
                "mul_zero": all(int(r.get("total_layer_muls") or 0) == 0 for r in sub),
                "nan_count": int(sum(1 for r in sub if r.get("nan_detected"))),
            }
    # Portao 2: Pareto com memoria e criterio de acuracia
    portao2: Dict[str, Any] = {}
    for ds in DATASETS:
        fw = agg[ds][S7]; eu = agg[ds]["Euc-FP32-Static"]
        bits_ratio = eu["bits_pct_vs_euc64"]["mean"] / max(fw["bits_pct_vs_euc64"]["mean"], 1e-12)
        mem_ok = bool(bits_ratio > 25.0 and fw["mul_zero"])
        # dominancia de Pareto em (mAP_zs alto, dist_zs baixo, auc_zs alto, bits baixo, muls baixo)
        fw_pts = (fw["mAP_zeroshot"]["mean"], -fw["distortion_zeroshot"]["mean"], fw["ancestry_auc_zeroshot"]["mean"], -fw["bits_pct_vs_euc64"]["mean"], 0.0)
        eu_pts = (eu["mAP_zeroshot"]["mean"], -eu["distortion_zeroshot"]["mean"], eu["ancestry_auc_zeroshot"]["mean"], -eu["bits_pct_vs_euc64"]["mean"], -1.0)
        eu_dominates = all(e >= f - 1e-12 for e, f in zip(eu_pts, fw_pts)) and any(e > f + 1e-12 for e, f in zip(eu_pts, fw_pts))
        fw_dominates = all(f >= e - 1e-12 for e, f in zip(eu_pts, fw_pts)) and any(f > e + 1e-12 for e, f in zip(eu_pts, fw_pts))
        # acuracia pura (sem bits/muls)
        eu_acc_dom = all(eu_pts[i] >= fw_pts[i] - 1e-12 for i in (0, 1, 2)) and any(eu_pts[i] > fw_pts[i] + 1e-12 for i in (0, 1, 2))
        fw_acc_dom = all(fw_pts[i] >= eu_pts[i] - 1e-12 for i in (0, 1, 2)) and any(fw_pts[i] > eu_pts[i] + 1e-12 for i in (0, 1, 2))
        portao2[ds] = {
            "bits_ratio_euc_vs_fwht": float(bits_ratio),
            "memoria_ok_gt25x_mul0": mem_ok,
            "pareto_memoria_nao_dominado_por_euc": bool(not eu_dominates),
            "pareto_memoria_fwht_domina": bool(fw_dominates),
            "acuracia_pura_euc_domina": bool(eu_acc_dom),
            "acuracia_pura_fwht_domina": bool(fw_acc_dom),
            "portao2_confirmado": bool(mem_ok and not eu_dominates),
        }
    portao2_all = bool(all(portao2[d]["portao2_confirmado"] for d in DATASETS))
    payload = {
        "experimento": "EXP-002b-mundo-real-ast-dag", "run": "run_01",
        "timestamp_inicio": _utc_now(), "timestamp_conclusao": _utc_now(),
        "tempo_execucao_segundos": float(time.perf_counter() - t0),
        "seeds": SEEDS, "modelos": MODELS, "datasets": ds_info,
        "protocolo": {
            "steps": 400, "lr": 0.04, "hidden_fraction": 0.15, "c_hiperbolico": 0.25,
            "modelo_campeao": S7, "controle": STATIC_V6, "baseline": "Euc-FP32-Static",
            "loss": "v6 (lambda_dist=1.15, lambda_anc=0.90, lambda_rad_anc=0.25, m_rad=0.10, lambda_gromov=0.15)",
            "split": "build_visible_splits: 80/20 apenas entre nos visiveis; zero-shot = 15% nos nunca vistos",
        },
        "integridade_anterior": "verificada por snapshot externo (EXP-001/002 run_01..05 intocados)",
        "resultados_por_execucao": rows,
        "agregado": agg,
        "criterio_portao2": portao2,
        "portao2_confirmado": portao2_all,
    }
    payload = _sanitize_json(payload)
    with open(out_dir / "resultado_exp002b_run_01.json", "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2, allow_nan=False)
    csv_rows = []
    for ds in DATASETS:
        for m in MODELS:
            a = agg[ds][m]
            csv_rows.append({
                "dataset": ds, "model": m, "n": a["n"],
                "mAP_all_mean": a["mAP_all"]["mean"], "mAP_all_std": a["mAP_all"]["std"],
                "mAP_zeroshot_mean": a["mAP_zeroshot"]["mean"], "mAP_zeroshot_std": a["mAP_zeroshot"]["std"],
                "distortion_zeroshot_mean": a["distortion_zeroshot"]["mean"], "distortion_zeroshot_std": a["distortion_zeroshot"]["std"],
                "ancestry_auc_zeroshot_mean": a["ancestry_auc_zeroshot"]["mean"], "ancestry_auc_zeroshot_std": a["ancestry_auc_zeroshot"]["std"],
                "distortion_val_visible_mean": a["distortion_val_visible"]["mean"],
                "lca_mae_mean": a["lca_mae"]["mean"],
                "effective_kb_mean": a["effective_kb"]["mean"], "bits_pct_vs_euc64_mean": a["bits_pct_vs_euc64"]["mean"],
                "mul_zero": a["mul_zero"], "nan_count": a["nan_count"],
            })
    _write_csv(out_dir / "resumo_002b.csv", csv_rows, None)
    plot_results(payload, out_dir)
    print(f"EXP-002b concluido em {payload['tempo_execucao_segundos']:.1f}s | portao2={portao2_all} | JSON em {out_dir}", flush=True)


if __name__ == "__main__":
    main()
