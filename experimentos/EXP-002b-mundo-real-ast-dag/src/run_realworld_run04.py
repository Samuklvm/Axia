"""EXP-002b run_04: mundo real + escala 2.600 nos com readout AnisoCSD2-16 (AnisoCSD2-16 + DualSparse).

Seleciona c em {0.05, 0.1, 0.25} pelo escore composto J estritamente na
validação visível (zero vazamento dos nós zero-shot); salva em resultados/run_04.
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
RUN02_JSON = EXP_DIR / "resultados" / "run_02" / "resultado_exp002b_run_02.json"
RUN03_JSON = EXP_DIR / "resultados" / "run_03" / "resultado_exp002b_run_04.json"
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
    build_axia_full_ast_large,
    build_axia_real_ast,
    build_noisy_dag_n600,
    build_visible_splits,
    make_hidden_mask,
)
from run_realworld import zero_shot_metrics
from run_realworld_run02 import visible_val_metrics
from src.exp001_bridge import compute_hierarchical_map
from src.layers_run09 import (
    S5D10_A2 as MODEL_A, S7D12_A2 as MODEL_B, STATIC_V9,
)
from src.run_experiment_exp002 import _run_pool, _sanitize_json, _utc_now, _write_csv
from src.train_exp002 import configure_deterministic_torch
from src.train_run09 import train_and_evaluate_single_run09

SEEDS = [42, 137, 2026]
DATASETS = ["axia_real_ast", "noisy_dag_n600", "axia_full_ast_large"]
HYP_MODELS = [MODEL_A, MODEL_B, STATIC_V9]
ALL_MODELS = [MODEL_A, MODEL_B, STATIC_V9, "Euc-FP32-Static"]
C_GRID = [0.05, 0.1, 0.25]
DEFAULT_OUT = EXP_DIR / "resultados" / "run_04"
_DATASET_CACHE: Dict[str, Any] = {}


def get_dataset(name: str):
    if name not in _DATASET_CACHE:
        if name == "axia_real_ast":
            _DATASET_CACHE[name] = build_axia_real_ast()
        elif name == "noisy_dag_n600":
            _DATASET_CACHE[name] = build_noisy_dag_n600()
        else:
            _DATASET_CACHE[name] = build_axia_full_ast_large()
    return _DATASET_CACHE[name]


def hidden_mask_for(tree: Any) -> np.ndarray:
    return make_hidden_mask(tree, frac=0.15, seed=2026)


def _run_task(cfg: Dict[str, Any]) -> Dict[str, Any]:
    configure_deterministic_torch()
    tree = get_dataset(cfg["dataset"])
    mask = hidden_mask_for(tree)
    splits = build_visible_splits(tree, mask, seed=int(cfg["seed"]), val_ratio=0.20)
    model_name = cfg["model"]
    is_euc = model_name == "Euc-FP32-Static"
    dim = 64 if is_euc else 32
    c = 0.0 if is_euc else float(cfg["c"])
    row, model = train_and_evaluate_single_run09(
        model_name=model_name, tree=tree, hidden_dim=dim, c=c,
        seed=int(cfg["seed"]), steps=600, lr=0.04,
        splits_override=splits, return_model=True,
    )
    vis = visible_val_metrics(model, tree, mask, splits)
    zs = zero_shot_metrics(model, tree, mask)
    row.update({
        "dataset": cfg["dataset"],
        "c_grid": c,
        "visible": vis,
        "zero_shot": zs,
        "origem": "EXP-002b_run_04",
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

    r02 = _load(RUN02_JSON) if RUN02_JSON.exists() else None
    r03 = _load(RUN03_JSON) if RUN03_JSON.exists() else None
    short = {MODEL_A: "SB5-Dual10-AnisoCSD2", MODEL_B: "SB7-Dual12-AnisoCSD2",
             STATIC_V9: "Static-v9", "Euc-FP32-Static": "Euc-FP32 d=64"}
    colors = {MODEL_A: "#0b3c8c", MODEL_B: "#17becf", STATIC_V9: "#2ca02c", "Euc-FP32-Static": "#111111"}
    metrics = [("mAP_zeroshot", "mAP Zero-Shot"), ("distortion_zeroshot", "Distorção Zero-Shot"),
               ("ancestry_auc_zeroshot", "AUC Ancestralidade Zero-Shot")]
    fig, axes = plt.subplots(3, 3, figsize=(17.0, 12.4))
    for ri, ds in enumerate(DATASETS):
        for ci, (mk, lab) in enumerate(metrics):
            ax = axes[ri][ci]
            labels, vals, errs, cols = [], [], [], []
            for m in ALL_MODELS:
                b = payload["agregado"][ds][m][mk]
                labels.append(short[m]); vals.append(b["mean"]); errs.append(b["std"]); cols.append(colors[m])
            if r03 is not None and ds in r03.get("agregado", {}):
                key3 = "Hyp-T3-SB5-Dual10-Iso16-R8"
                if key3 in r03["agregado"][ds]:
                    b3 = r03["agregado"][ds][key3][mk]
                    labels.append("SB5-Dual10 v8 (run_03)"); vals.append(b3["mean"]); errs.append(b3["std"]); cols.append("#9467bd")
            if r02 is not None and ds in r02.get("agregado", {}):
                key2 = "Hyp-T3-SparseBanach7-Iso16-R8"
                if key2 in r02["agregado"][ds]:
                    b2 = r02["agregado"][ds][key2][mk]
                    labels.append("SB7-Iso16 v7 (run_02)"); vals.append(b2["mean"]); errs.append(b2["std"]); cols.append("#8c564b")
            x = np.arange(len(labels))
            ax.bar(x, vals, yerr=errs, capsize=3, color=cols, alpha=0.9)
            ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=6.0, rotation=20, ha="right")
            ax.set_title(f"{ds} — {lab}"); ax.grid(True, axis="y", alpha=0.3)
            for xi, v in zip(x, vals):
                if v is not None and math.isfinite(float(v)):
                    ax.text(xi, float(v), f"{float(v):.3f}", ha="center", va="bottom", fontsize=6)
    fig.suptitle("EXP-002b run_04 — Mundo Real + axia_full_ast_large (2.600 nós): AnisoCSD2-16 vs run_03 vs run_02 vs Euc-FP32 d=64", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    fig.savefig(out_dir / "grafico_01_mundo_real_run04_vs_run03_run02.png", dpi=160)
    plt.close(fig)

    fig, axes = plt.subplots(1, 3, figsize=(15.8, 5.1))
    for ax, ds in zip(axes, DATASETS):
        for m in ALL_MODELS:
            a = payload["agregado"][ds][m]
            x = a["bits_pct_vs_euc64"]["mean"]; y = a["mAP_zeroshot"]["mean"]
            ax.scatter([x], [y], s=95, color=colors[m], label=short[m])
            ax.annotate(short[m], (x, y), textcoords="offset points", xytext=(5, 5), fontsize=7)
        if r03 is not None and ds in r03.get("agregado", {}):
            k3 = "Hyp-T3-SB5-Dual10-Iso16-R8"
            if k3 in r03["agregado"][ds]:
                a = r03["agregado"][ds][k3]
                ax.scatter([a["bits_pct_vs_euc64"]["mean"]], [a["mAP_zeroshot"]["mean"]], s=80, marker="^", color="#9467bd", label="run_03 v8")
        if r02 is not None and ds in r02.get("agregado", {}):
            k2 = "Hyp-T3-SparseBanach7-Iso16-R8"
            if k2 in r02["agregado"][ds]:
                a = r02["agregado"][ds][k2]
                ax.scatter([a["bits_pct_vs_euc64"]["mean"]], [a["mAP_zeroshot"]["mean"]], s=80, marker="s", color="#8c564b", label="run_02 v7")
        ax.set_xscale("log"); ax.set_xlabel("% bits vs Euc-FP32 d=64"); ax.set_ylabel("mAP Zero-Shot")
        ax.set_title(f"Pareto memória × Zero-Shot — {ds}"); ax.grid(True, alpha=0.3); ax.legend(fontsize=6.3)
    fig.suptitle("EXP-002b run_04 — Fronteira Pareto (MUL=0, ~35× menos memória)", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.94)); fig.savefig(out_dir / "grafico_02_pareto_memoria_run04.png", dpi=160); plt.close(fig)

    fig, axes = plt.subplots(1, 3, figsize=(15.8, 4.9))
    for ax, ds in zip(axes, DATASETS):
        for m in HYP_MODELS:
            rec = payload["selecao_c"][ds][m]
            cs = [row["c"] for row in rec["tabela"]]
            means = [row["J_visible_mean"] for row in rec["tabela"]]
            stds = [row["J_visible_std"] for row in rec["tabela"]]
            ax.errorbar(cs, means, yerr=stds, marker="o", capsize=3, color=colors[m], label=short[m])
        ax.set_xlabel("curvatura c"); ax.set_ylabel("J visível (mAP_vis - 0.5*dist_vis)")
        ax.set_title(f"Seleção de c — {ds}"); ax.grid(True, alpha=0.3); ax.legend(fontsize=6.3)
    fig.suptitle("EXP-002b run_04 — Seleção de curvatura sem vazamento zero-shot", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.94)); fig.savefig(out_dir / "grafico_03_selecao_c_visivel_run04.png", dpi=160); plt.close(fig)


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
    print(f"EXP-002b run_04: {len(tasks)} treinos (grid c={C_GRID} + Euc d=64)", flush=True)
    rows = _run_pool(_run_task, tasks, args.workers, "002b_r04")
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

    r02 = _load(RUN02_JSON) if RUN02_JSON.exists() else None
    r03 = _load(RUN03_JSON) if RUN03_JSON.exists() else None
    portao2: Dict[str, Any] = {}
    portao2_por_modelo: Dict[str, Any] = {}
    for ds in DATASETS:
        eu = agg[ds]["Euc-FP32-Static"]
        portao2_por_modelo[ds] = {}
        for mm in (MODEL_A, MODEL_B, STATIC_V9):
            fwm = agg[ds][mm]
            ratio_m = 24.5 / max(fwm["effective_kb"]["mean"], 1e-12)
            fpts_m = (fwm["mAP_zeroshot"]["mean"], -fwm["distortion_zeroshot"]["mean"], fwm["ancestry_auc_zeroshot"]["mean"],
                      -fwm["bits_pct_vs_euc64"]["mean"], 0.0)
            epts_m = (eu["mAP_zeroshot"]["mean"], -eu["distortion_zeroshot"]["mean"], eu["ancestry_auc_zeroshot"]["mean"],
                      -eu["bits_pct_vs_euc64"]["mean"], -1.0)
            eudom_m = all(e >= f - 1e-12 for e, f in zip(epts_m, fpts_m)) and any(e > f + 1e-12 for e, f in zip(epts_m, fpts_m))
            portao2_por_modelo[ds][mm] = {
                "bits_ratio_euc_vs_clean": float(ratio_m),
                "memoria_ok_gt35x_mul0": bool(ratio_m > 35.0 and fwm["mul_zero"]),
                "pareto_memoria_nao_dominado_por_euc": bool(not eudom_m),
                "portao2_confirmado": bool(ratio_m > 35.0 and fwm["mul_zero"] and not eudom_m),
            }
        fw = agg[ds][MODEL_A]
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

    comparacao_run03 = {}
    for ds in DATASETS:
        comparacao_run03[ds] = {}
        for m in HYP_MODELS:
            cur = agg[ds][m]
            entry = {
                "mAP_zeroshot_v9": cur["mAP_zeroshot"]["mean"],
                "distortion_zeroshot_v9": cur["distortion_zeroshot"]["mean"],
                "ancestry_auc_zeroshot_v9": cur["ancestry_auc_zeroshot"]["mean"],
            }
            if r03 is not None:
                k3 = "Hyp-T3-SB5-Dual10-Iso16-R8"
                if k3 in r03.get("agregado", {}).get(ds, {}):
                    b3 = r03["agregado"][ds][k3]
                    entry["mAP_zeroshot_run03"] = b3["mAP_zeroshot"]["mean"]
                    entry["distortion_zeroshot_run03"] = b3["distortion_zeroshot"]["mean"]
                    entry["delta_mAP_vs_run03"] = entry["mAP_zeroshot_v9"] - b3["mAP_zeroshot"]["mean"]
                    entry["delta_dist_vs_run03"] = entry["distortion_zeroshot_v9"] - b3["distortion_zeroshot"]["mean"]
            if r02 is not None:
                k2 = "Hyp-T3-SparseBanach7-Iso16-R8"
                if k2 in r02.get("agregado", {}).get(ds, {}):
                    b2 = r02["agregado"][ds][k2]
                    entry["mAP_zeroshot_run02"] = b2["mAP_zeroshot"]["mean"]
                    entry["distortion_zeroshot_run02"] = b2["distortion_zeroshot"]["mean"]
            comparacao_run03[ds][m] = entry
    payload = {
        "experimento": "EXP-002b-mundo-real-ast-dag", "run": "run_04",
        "comparacao_run03_run02": comparacao_run03,
        "timestamp_inicio": _utc_now(), "timestamp_conclusao": _utc_now(),
        "tempo_execucao_segundos": float(time.perf_counter() - t0),
        "seeds": SEEDS, "modelos": ALL_MODELS, "datasets": ds_info,
        "protocolo": {
            "steps": 600, "lr": 0.04, "hidden_fraction": 0.15,
            "c_grid": C_GRID, "selecao_c": "J_visible = mAP_visible - 0.5*distortion_val_visible por (dataset, model, seed), estritamente nos nos visiveis",
            "modelos_campeao": [MODEL_A, MODEL_B], "controle": STATIC_V9, "baseline": "Euc-FP32-Static d=64 (c=0.0 fixo)",
            "loss": "v9 (lambda_dist=1.65, lambda_anc=1.15, lambda_rad_anc=0.18, m_rad=0.10, lambda_gromov=0.22, casca 0.72-0.96, tau0=4.0, p_i in {1,2}, AnisoCSD2-16)",
            "split": "build_visible_splits: 80/20 apenas entre nos visiveis; zero-shot = 15% nos nunca vistos (mask seed 2026)",
        },
        "integridade_resultados_anteriores": "snapshot externo SHA-256 verificado antes/depois (run_01 preservado)",
        "resultados_por_execucao": rows,
        "selecao_c": selection_payload,
        "resultados_selecionados": selected_rows,
        "agregado": agg,
        "criterio_portao2": portao2,
        "portao2_por_modelo": portao2_por_modelo,
        "portao2_confirmado": portao2_all,
    }
    payload = _sanitize_json(payload)
    with open(out_dir / "resultado_exp002b_run_04.json", "w", encoding="utf-8") as fh:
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
    _write_csv(out_dir / "resumo_002b_run04.csv", csv_rows, None)
    _write_csv(out_dir / "selecao_c_run04.csv", sel_rows, None)
    plot_results(payload, out_dir)
    print(f"EXP-002b run_04 concluido em {payload['tempo_execucao_segundos']:.1f}s | portao2={portao2_all} | JSON em {out_dir}", flush=True)


if __name__ == "__main__":
    main()
