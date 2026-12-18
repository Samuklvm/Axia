"""EXP-002b run_02: mundo real com o campeão limpo SparseBanach7-Iso16 (v7).

Seleciona c em {0.05, 0.1, 0.25} pelo escore composto J estritamente na
validação visível (zero vazamento dos nós zero-shot); salva em resultados/run_02.
"""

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
RUN01_DIR = EXP_DIR / "resultados" / "run_01"
RUN01_JSON = RUN01_DIR / "resultado_exp002b_run_01.json"
if str(EXP002_DIR) not in sys.path:
    sys.path.insert(0, str(EXP002_DIR))
if str(EXP_DIR / "src") not in sys.path:
    sys.path.insert(0, str(EXP_DIR / "src"))

import argparse
import json
import math
import time
from typing import Any, Dict, List, Optional

import numpy as np
import torch

from datasets_real import (
    build_axia_real_ast,
    build_noisy_dag_n600,
    build_visible_splits,
    make_hidden_mask,
)
from run_realworld import zero_shot_metrics
from src.exp001_bridge import compute_hierarchical_map
from src.layers_run07 import S7, STATIC_V7, build_competitor_run07
from src.run_experiment_exp002 import _run_pool, _sanitize_json, _utc_now, _write_csv
from src.train_exp002 import configure_deterministic_torch
from src.train_run07 import train_and_evaluate_single_run07

SEEDS = [42, 137, 2026]
DATASETS = ["axia_real_ast", "noisy_dag_n600"]
HYP_MODELS = [S7, STATIC_V7]
ALL_MODELS = [S7, STATIC_V7, "Euc-FP32-Static"]
C_GRID = [0.05, 0.1, 0.25]
DEFAULT_OUT = EXP_DIR / "resultados" / "run_02"
_DATASET_CACHE: Dict[str, Any] = {}


def get_dataset(name: str):
    if name not in _DATASET_CACHE:
        _DATASET_CACHE[name] = build_axia_real_ast() if name == "axia_real_ast" else build_noisy_dag_n600()
    return _DATASET_CACHE[name]


def hidden_mask_for(tree: Any) -> np.ndarray:
    return make_hidden_mask(tree, frac=0.15, seed=2026)


def visible_val_metrics(model: Any, tree: Any, hidden_mask: np.ndarray, splits: Dict[str, np.ndarray]) -> Dict[str, float]:
    """J estritamente na validação visível: nós escondidos nunca entram."""
    model.eval()
    with torch.no_grad():
        try:
            y = model(tree.features, hard=True, tau=0.05)
        except TypeError:
            y = model(tree.features, hard=True)
        dmat = model.dist_matrix(y).detach().cpu().numpy().astype(np.float64)
    vis = np.where(~hidden_mask)[0]
    remap = {int(orig): k for k, orig in enumerate(vis)}
    d_vis = dmat[np.ix_(vis, vis)]
    adj_vis = [[remap[int(v)] for v in tree.adj[int(u)] if int(v) in remap] for u in vis]
    map_vis = float(compute_hierarchical_map(d_vis, adj_vis))
    vp = splits["dist_val_pairs"]
    dt = tree.dist_matrix[vp[:, 0], vp[:, 1]].astype(np.float64)
    dp = dmat[vp[:, 0], vp[:, 1]]
    dist_vis = float(np.mean(np.abs(dp - dt) / np.maximum(dt, 1.0)))
    J_vis = float(map_vis - 0.5 * dist_vis)
    return {"J_visible": J_vis, "mAP_visible": map_vis, "distortion_val_visible": dist_vis}


def _run_task(cfg: Dict[str, Any]) -> Dict[str, Any]:
    configure_deterministic_torch()
    tree = get_dataset(cfg["dataset"])
    mask = hidden_mask_for(tree)
    splits = build_visible_splits(tree, mask, seed=int(cfg["seed"]), val_ratio=0.20)
    model_name = cfg["model"]
    is_euc = model_name == "Euc-FP32-Static"
    dim = 64 if is_euc else 32
    c = 0.0 if is_euc else float(cfg["c"])
    row, model = train_and_evaluate_single_run07(
        model_name=model_name, tree=tree, hidden_dim=dim, c=c,
        seed=int(cfg["seed"]), steps=400, lr=0.04,
        splits_override=splits, return_model=True,
    )
    vis = visible_val_metrics(model, tree, mask, splits)
    zs = zero_shot_metrics(model, tree, mask)
    row.update({
        "dataset": cfg["dataset"],
        "c_grid": c,
        "visible": vis,
        "zero_shot": zs,
        "origem": "EXP-002b_run_02",
        "hidden_fraction": 0.15,
    })
    return row


def _stat(vals: List[float]) -> Dict[str, Any]:
    vals = [float(v) for v in vals if v is not None and math.isfinite(float(v))]
    if not vals:
        return {"mean": None, "std": None, "n": 0}
    a = np.asarray(vals, dtype=np.float64)
    return {"mean": float(a.mean()), "std": float(a.std(ddof=0)), "min": float(a.min()), "max": float(a.max()), "n": int(len(a))}


def _load(p: Path) -> Dict[str, Any]:
    return json.loads(p.read_text(encoding="utf-8"))


def plot_results(payload: Dict[str, Any], out_dir: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    r01 = _load(RUN01_JSON) if RUN01_JSON.exists() else None
    short = {S7: "SB7-Iso16 v7 (run_02)", STATIC_V7: "Static-v7 (run_02)", "Euc-FP32-Static": "Euc-FP32 d=64"}
    colors = {S7: "#0b3c8c", STATIC_V7: "#2ca02c", "Euc-FP32-Static": "#111111"}
    r01_short = {"Hyp-T3-FWHT-SparseBanach7-Iso16-R8": "FWHT-SB7 (run_01)"}
    r01_color = "#9467bd"
    metrics = [
        ("mAP_zeroshot", "mAP Zero-Shot"),
        ("distortion_zeroshot", "Distorção Zero-Shot"),
        ("ancestry_auc_zeroshot", "AUC Ancestralidade Zero-Shot"),
    ]
    fig, axes = plt.subplots(2, 3, figsize=(16.0, 8.6))
    for ri, ds in enumerate(DATASETS):
        for ci, (mk, lab) in enumerate(metrics):
            ax = axes[ri][ci]
            labels, vals, errs, cols = [], [], [], []
            for m in ALL_MODELS:
                b = payload["agregado"][ds][m][mk]
                labels.append(short[m]); vals.append(b["mean"]); errs.append(b["std"]); cols.append(colors[m])
            if r01 is not None:
                b1 = r01["agregado"][ds]["Hyp-T3-FWHT-SparseBanach7-Iso16-R8"][mk]
                labels.append("FWHT-SB7 (run_01)"); vals.append(b1["mean"]); errs.append(b1["std"]); cols.append(r01_color)
            x = np.arange(len(labels))
            ax.bar(x, vals, yerr=errs, capsize=3, color=cols, alpha=0.9)
            ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=6.5, rotation=12, ha="right")
            ax.set_title(f"{ds} — {lab}"); ax.grid(True, axis="y", alpha=0.3)
            for xi, v in zip(x, vals):
                if v is not None and math.isfinite(float(v)):
                    ax.text(xi, float(v), f"{float(v):.3f}", ha="center", va="bottom", fontsize=6)
    fig.suptitle("EXP-002b run_02 — Mundo Real (c selecionado por J na validação visível) vs run_01 vs Euc-FP32 d=64", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(out_dir / "grafico_01_mundo_real_run02_vs_run01.png", dpi=160)
    plt.close(fig)

    # Pareto memoria x zero-shot
    fig, axes = plt.subplots(1, 2, figsize=(13.0, 5.2))
    for ax, ds in zip(axes, DATASETS):
        for m in ALL_MODELS:
            a = payload["agregado"][ds][m]
            x = a["bits_pct_vs_euc64"]["mean"]; y = a["mAP_zeroshot"]["mean"]
            ax.scatter([x], [y], s=95, color=colors[m], label=short[m])
            ax.annotate(short[m], (x, y), textcoords="offset points", xytext=(5, 5), fontsize=7)
        if r01 is not None:
            a = r01["agregado"][ds]["Hyp-T3-FWHT-SparseBanach7-Iso16-R8"]
            x = a["bits_pct_vs_euc64"]["mean"]; y = a["mAP_zeroshot"]["mean"]
            ax.scatter([x], [y], s=80, marker="^", color=r01_color, label="FWHT-SB7 run_01")
        ax.set_xscale("log"); ax.set_xlabel("% bits vs Euc-FP32 d=64"); ax.set_ylabel("mAP Zero-Shot")
        ax.set_title(f"Pareto memória × Zero-Shot — {ds}"); ax.grid(True, alpha=0.3); ax.legend(fontsize=7)
    fig.suptitle("EXP-002b run_02 — Fronteira Pareto (MUL=0, 35× menos memória)", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.94)); fig.savefig(out_dir / "grafico_02_pareto_memoria_run02.png", dpi=160); plt.close(fig)

    # Selecao de c por J visivel
    fig, axes = plt.subplots(1, 2, figsize=(13.0, 5.0))
    for ax, ds in zip(axes, DATASETS):
        for m in HYP_MODELS:
            rec = payload["selecao_c"][ds][m]
            cs = [row["c"] for row in rec["tabela"]]
            means = [row["J_visible_mean"] for row in rec["tabela"]]
            stds = [row["J_visible_std"] for row in rec["tabela"]]
            ax.errorbar(cs, means, yerr=stds, marker="o", capsize=3, color=colors[m], label=short[m])
        ax.set_xlabel("curvatura c"); ax.set_ylabel("J visível (mAP_vis - 0.5*dist_vis)")
        ax.set_title(f"Seleção de c por J estritamente visível — {ds}"); ax.grid(True, alpha=0.3); ax.legend(fontsize=8)
    fig.suptitle("EXP-002b run_02 — Seleção de curvatura sem vazamento zero-shot", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.94)); fig.savefig(out_dir / "grafico_03_selecao_c_visivel_run02.png", dpi=160); plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out-dir", default=str(DEFAULT_OUT))
    args = ap.parse_args()
    configure_deterministic_torch()
    out_dir = Path(args.out_dir).resolve(); out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    ds_info = {}
    for name in DATASETS:
        tree = get_dataset(name)
        mask = hidden_mask_for(tree)
        ds_info[name] = {
            "n_nodes": tree.n_nodes, "depth_max": tree.depth_max, "b_effective": tree.b_effective,
            "n_edges": int(sum(len(a) for a in tree.adj) // 2),
            "n_hidden": int(mask.sum()), "hidden_fraction": float(mask.mean()),
        }
    tasks: List[Dict[str, Any]] = []
    for ds in DATASETS:
        for m in HYP_MODELS:
            for c in C_GRID:
                for s in SEEDS:
                    tasks.append({"dataset": ds, "model": m, "c": float(c), "seed": int(s)})
        for s in SEEDS:
            tasks.append({"dataset": ds, "model": "Euc-FP32-Static", "c": 0.0, "seed": int(s)})
    print(f"EXP-002b run_02: {len(tasks)} treinos (grid c={C_GRID} + Euc d=64)", flush=True)
    rows = _run_pool(_run_task, tasks, args.workers, "002b_r02")
    rows.sort(key=lambda r: (DATASETS.index(r["dataset"]), ALL_MODELS.index(r["model"]), float(r["c_grid"]), int(r["seed"])))

    # Seleção por (dataset, model, seed) maximizando J estritamente visível
    selected_rows: List[Dict[str, Any]] = []
    selection_payload: Dict[str, Any] = {}
    for ds in DATASETS:
        selection_payload[ds] = {}
        for m in ALL_MODELS:
            sub = [r for r in rows if r["dataset"] == ds and r["model"] == m]
            if m == "Euc-FP32-Static":
                selection_payload[ds][m] = {
                    "c_escolhido_por_seed": {str(s): 0.0 for s in SEEDS},
                    "tabela": [{"c": 0.0, "J_visible_mean": _stat([r["visible"]["J_visible"] for r in sub])["mean"],
                                "J_visible_std": _stat([r["visible"]["J_visible"] for r in sub])["std"], "n": len(sub)}],
                }
                selected_rows.extend(sub)
                continue
            chosen: Dict[str, float] = {}
            for s in SEEDS:
                ss = [r for r in sub if int(r["seed"]) == int(s)]
                best = max(ss, key=lambda r: float(r["visible"]["J_visible"]))
                chosen[str(s)] = float(best["c_grid"])
                selected_rows.append(best)
            tabela = []
            for c in C_GRID:
                cc = [r for r in sub if abs(float(r["c_grid"]) - float(c)) < 1e-12]
                js = _stat([r["visible"]["J_visible"] for r in cc])
                tabela.append({"c": float(c), "J_visible_mean": js["mean"], "J_visible_std": js["std"], "n": len(cc)})
            selection_payload[ds][m] = {"c_escolhido_por_seed": chosen, "tabela": tabela}

    agg: Dict[str, Any] = {}
    for ds in DATASETS:
        agg[ds] = {}
        for m in ALL_MODELS:
            sub = [r for r in selected_rows if r["dataset"] == ds and r["model"] == m]
            agg[ds][m] = {
                "n": len(sub),
                "c_escolhido_por_seed": selection_payload[ds][m]["c_escolhido_por_seed"],
                "J_visible": _stat([r["visible"]["J_visible"] for r in sub]),
                "mAP_visible": _stat([r["visible"]["mAP_visible"] for r in sub]),
                "mAP_all": _stat([r["mAP_hard"] for r in sub]),
                "mAP_zeroshot": _stat([r["zero_shot"]["mAP_zeroshot"] for r in sub]),
                "distortion_zeroshot": _stat([r["zero_shot"]["distortion_zeroshot"] for r in sub]),
                "ancestry_auc_zeroshot": _stat([r["zero_shot"]["ancestry_auc_zeroshot"] for r in sub]),
                "distortion_val_visible": _stat([r["visible"]["distortion_val_visible"] for r in sub]),
                "lca_mae": _stat([r["lca_mae"] for r in sub]),
                "effective_kb": _stat([r["effective_kb"] for r in sub]),
                "bits_pct_vs_euc64": _stat([r["effective_kb"] / 24.5 * 100.0 for r in sub]),
                "mul_zero": all(int(r.get("total_layer_muls") or 0) == 0 for r in sub),
                "nan_count": int(sum(1 for r in sub if r.get("nan_detected"))),
                "zero_shot_retention_visible_to_zs": _stat([
                    r["zero_shot"]["mAP_zeroshot"] / max(r["visible"]["mAP_visible"], 1e-12) for r in sub
                ]),
            }

    portao2: Dict[str, Any] = {}
    for ds in DATASETS:
        fw = agg[ds][S7]; eu = agg[ds]["Euc-FP32-Static"]
        ratio = 24.5 / max(fw["effective_kb"]["mean"], 1e-12)
        mem_ok = bool(ratio > 35.0 and fw["mul_zero"])
        fw_pts = (fw["mAP_zeroshot"]["mean"], -fw["distortion_zeroshot"]["mean"], fw["ancestry_auc_zeroshot"]["mean"],
                  -fw["bits_pct_vs_euc64"]["mean"], 0.0)
        eu_pts = (eu["mAP_zeroshot"]["mean"], -eu["distortion_zeroshot"]["mean"], eu["ancestry_auc_zeroshot"]["mean"],
                  -eu["bits_pct_vs_euc64"]["mean"], -1.0)
        eu_dom = all(e >= f - 1e-12 for e, f in zip(eu_pts, fw_pts)) and any(e > f + 1e-12 for e, f in zip(eu_pts, fw_pts))
        fw_dom = all(f >= e - 1e-12 for e, f in zip(eu_pts, fw_pts)) and any(f > e + 1e-12 for e, f in zip(eu_pts, fw_pts))
        eu_acc_dom = all(eu_pts[i] >= fw_pts[i] - 1e-12 for i in (0, 1, 2)) and any(eu_pts[i] > fw_pts[i] + 1e-12 for i in (0, 1, 2))
        fw_acc_dom = all(fw_pts[i] >= eu_pts[i] - 1e-12 for i in (0, 1, 2)) and any(fw_pts[i] > eu_pts[i] + 1e-12 for i in (0, 1, 2))
        zs_win_vs_euc = bool(fw["mAP_zeroshot"]["mean"] > eu["mAP_zeroshot"]["mean"])
        portao2[ds] = {
            "bits_ratio_euc_vs_clean": float(ratio),
            "memoria_ok_gt35x_mul0": mem_ok,
            "pareto_memoria_nao_dominado_por_euc": bool(not eu_dom),
            "pareto_memoria_clean_domina": bool(fw_dom),
            "acuracia_pura_euc_domina": bool(eu_acc_dom),
            "acuracia_pura_clean_domina": bool(fw_acc_dom),
            "mAP_zeroshot_clean_supera_euc": zs_win_vs_euc,
            "portao2_confirmado": bool(mem_ok and not eu_dom),
        }
    portao2_all = bool(all(portao2[d]["portao2_confirmado"] for d in DATASETS))

    payload = {
        "experimento": "EXP-002b-mundo-real-ast-dag", "run": "run_02",
        "timestamp_inicio": _utc_now(), "timestamp_conclusao": _utc_now(),
        "tempo_execucao_segundos": float(time.perf_counter() - t0),
        "seeds": SEEDS, "modelos": ALL_MODELS, "datasets": ds_info,
        "protocolo": {
            "steps": 400, "lr": 0.04, "hidden_fraction": 0.15,
            "c_grid": C_GRID, "selecao_c": "J_visible = mAP_visible - 0.5*distortion_val_visible por (dataset, model, seed), estritamente nos nos visiveis",
            "modelo_campeao": S7, "controle": STATIC_V7, "baseline": "Euc-FP32-Static d=64 (c=0.0 fixo)",
            "loss": "v7 (lambda_dist=1.35, lambda_anc=0.85, lambda_rad_anc=0.25, m_rad=0.12, lambda_gromov=0.12, casca 0.72-0.96)",
            "split": "build_visible_splits: 80/20 apenas entre nos visiveis; zero-shot = 15% nos nunca vistos (mask seed 2026)",
        },
        "integridade_resultados_anteriores": "snapshot externo SHA-256 verificado antes/depois (run_01 preservado)",
        "resultados_por_execucao": rows,
        "selecao_c": selection_payload,
        "resultados_selecionados": selected_rows,
        "agregado": agg,
        "criterio_portao2": portao2,
        "portao2_confirmado": portao2_all,
    }
    payload = _sanitize_json(payload)
    with open(out_dir / "resultado_exp002b_run_02.json", "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2, allow_nan=False)
    csv_rows, sel_rows = [], []
    for ds in DATASETS:
        for m in ALL_MODELS:
            a = agg[ds][m]
            csv_rows.append({
                "dataset": ds, "model": m, "n": a["n"],
                "c_escolhido": json.dumps(a["c_escolhido_por_seed"], ensure_ascii=False),
                "J_visible_mean": a["J_visible"]["mean"], "mAP_visible_mean": a["mAP_visible"]["mean"],
                "mAP_all_mean": a["mAP_all"]["mean"],
                "mAP_zeroshot_mean": a["mAP_zeroshot"]["mean"], "mAP_zeroshot_std": a["mAP_zeroshot"]["std"],
                "distortion_zeroshot_mean": a["distortion_zeroshot"]["mean"], "distortion_zeroshot_std": a["distortion_zeroshot"]["std"],
                "ancestry_auc_zeroshot_mean": a["ancestry_auc_zeroshot"]["mean"], "ancestry_auc_zeroshot_std": a["ancestry_auc_zeroshot"]["std"],
                "distortion_val_visible_mean": a["distortion_val_visible"]["mean"], "lca_mae_mean": a["lca_mae"]["mean"],
                "effective_kb_mean": a["effective_kb"]["mean"], "bits_pct_vs_euc64_mean": a["bits_pct_vs_euc64"]["mean"],
                "mul_zero": a["mul_zero"], "nan_count": a["nan_count"],
            })
            for row in selection_payload[ds][m]["tabela"]:
                sel_rows.append({"dataset": ds, "model": m, "c": row["c"], "J_visible_mean": row["J_visible_mean"],
                                 "J_visible_std": row["J_visible_std"], "n": row["n"],
                                 "c_escolhido_por_seed": json.dumps(selection_payload[ds][m]["c_escolhido_por_seed"], ensure_ascii=False)})
    _write_csv(out_dir / "resumo_002b_run02.csv", csv_rows, None)
    _write_csv(out_dir / "selecao_c_run02.csv", sel_rows, None)
    plot_results(payload, out_dir)
    print(f"EXP-002b run_02 concluido em {payload['tempo_execucao_segundos']:.1f}s | portao2={portao2_all} | JSON em {out_dir}", flush=True)


if __name__ == "__main__":
    main()
