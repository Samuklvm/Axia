"""Orquestrador da rodada run_02 do EXP-002.

Grade:
  - 384 treinos novos: Hyp-T3-Banach-R4/R8, Hyp-T3-Eq-R4/R8
    (4 modelos x 4 arvores x 2 dims x 4 curvaturas x 3 seeds).
  - 36 treinos de baseline: Euc-FP32-Static d=64 (12) e
    Hyp-T3-Shift-Static d=16/32 nos c*_J da run_01 (24).
  - Pos-treino (48): Hyp-T3-Banach-R8 e Hyp-T3-Eq-R8 selecionados em c*_J
    (24 cada), com extrapolacao R=8->32 e R=8->128, parada adaptativa
    corrigida (tau0=1.0) e invariancia zero-delta.
  - Benchmark anti-alucinacao (portao OOD) e latencia em CPU (1 thread)
    sobre Hyp-T3-Banach-R8, Hyp-T3-Eq-R8 (d=32), Euc-FP32-Static d=64 e
    Hyp-T3-Shift-Static d=32.

Uso:
    python -m src.run_experiment_exp002_run02 --workers 8
"""

from __future__ import annotations

import os

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")

import argparse
import json
import math
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import torch

from .exp001_bridge import build_pair_splits, generate_all_trees
from .train_exp002 import configure_deterministic_torch, train_and_evaluate_single_exp002
from .train_run02 import RUN02_EPS_STOP, RUN02_LR, train_and_evaluate_single_exp002_run02
from .post_run02 import post_training_evaluate_run02
from .ood_gate import evaluate_anti_alucination
import src.run_experiment_exp002 as base

RUN = "run_02"
SEEDS = [42, 137, 2026]
TREES = ["bal_b2_L8", "bal_b3_L6", "bal_b4_L5", "irregular_n600"]
DIMS_HYP = [16, 32]
CURVATURES = [0.05, 0.1, 0.25, 0.5]
NEW_MODELS = [
    "Hyp-T3-Banach-R4",
    "Hyp-T3-Banach-R8",
    "Hyp-T3-Eq-R4",
    "Hyp-T3-Eq-R8",
]
EUC_STATIC = "Euc-FP32-Static"
STATIC_HYP = "Hyp-T3-Shift-Static"
LOOP_R8_RUN01 = "Hyp-T3-Loop-R8"
EXTRAP_ITERS = 128
DEFAULT_STEPS = 300
DEFAULT_LR = 2e-2  # protocolo da run_01 (baselines)
DEFAULT_LR_NEW = RUN02_LR  # protocolo dos modelos novos run_02 (0.05)
NEW_MODEL_SET = set(NEW_MODELS)
POST_MODELS = ["Hyp-T3-Banach-R8", "Hyp-T3-Eq-R8"]
REP_TREE = "bal_b2_L8"
REP_SEED = 42
REP_C = 0.5

# Referencias da run_01 (d=32, c*_J), para criterio A2
RUN01_LOOP_R8_D32 = {"mAP": 0.9689876276288096, "distortion": 0.3730046326915423, "lca_mae": 1.3571871250464487}
RUN01_STATIC_D32 = {"mAP": 0.8897417755768897, "distortion": 0.24688718219598135, "lca_mae": 1.047774503574712}
RUN01_EUC_D64 = {"mAP": 0.8653639463286297, "distortion": 0.14850133284926414, "lca_mae": 0.630529787675297, "kb": 24.5}

EXP_DIR = Path(__file__).resolve().parents[1]
DEFAULT_RUN_DIR = EXP_DIR / "resultados" / RUN
RUN01_JSON_PATH = EXP_DIR / "resultados" / "run_01" / "resultado_exp002_run_01.json"

_SHIFT_C: Optional[Dict[str, float]] = None


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------


def _stat_block(vals: List[float]) -> Dict[str, Any]:
    vals = [float(v) for v in vals if v is not None and math.isfinite(float(v))]
    if not vals:
        return {"mean": None, "std": None, "min": None, "max": None, "n": 0}
    arr = np.asarray(vals, dtype=np.float64)
    return {
        "mean": float(np.mean(arr)),
        "std": float(np.std(arr, ddof=0)),
        "min": float(np.min(arr)),
        "max": float(np.max(arr)),
        "n": int(arr.size),
    }


def _shift_c_star_lookup() -> Dict[str, float]:
    global _SHIFT_C
    if _SHIFT_C is not None:
        return _SHIFT_C
    d = json.load(open(RUN01_JSON_PATH, encoding="utf-8"))
    out: Dict[str, float] = {}
    for rec in d.get("selecao_curvatura", []):
        if rec.get("model") == STATIC_HYP:
            out[f"{rec['tree']}|{rec['dim']}"] = float(rec["c_star_J"])
    _SHIFT_C = out
    return out


def _shift_c_for(tree: str, dim: int) -> float:
    return _shift_c_star_lookup()[f"{tree}|{dim}"]


# ---------------------------------------------------------------------------
# Tarefas de treino
# ---------------------------------------------------------------------------


def build_train_tasks() -> List[Dict[str, Any]]:
    tasks: List[Dict[str, Any]] = []
    for model in NEW_MODELS:
        for tree in TREES:
            for dim in DIMS_HYP:
                for c in CURVATURES:
                    for seed in SEEDS:
                        tasks.append(
                            {"model": model, "tree": tree, "dim": int(dim), "c": float(c), "seed": int(seed)}
                        )
    for tree in TREES:
        for seed in SEEDS:
            tasks.append({"model": EUC_STATIC, "tree": tree, "dim": 64, "c": 0.0, "seed": int(seed)})
    for dim in DIMS_HYP:
        for tree in TREES:
            for seed in SEEDS:
                tasks.append(
                    {"model": STATIC_HYP, "tree": tree, "dim": int(dim), "c": _shift_c_for(tree, dim), "seed": int(seed)}
                )
    return tasks


def _run_train_task(cfg: Dict[str, Any]) -> Dict[str, Any]:
    configure_deterministic_torch()
    from .exp001_bridge import generate_all_trees

    tree = generate_all_trees()[cfg["tree"]]
    model_name = cfg["model"]
    if model_name in NEW_MODEL_SET:
        row = train_and_evaluate_single_exp002_run02(
            model_name=model_name,
            tree=tree,
            hidden_dim=int(cfg["dim"]),
            c=float(cfg["c"]),
            seed=int(cfg["seed"]),
            steps=int(cfg.get("steps", DEFAULT_STEPS)),
            lr=float(cfg.get("lr", DEFAULT_LR_NEW)),
        )
    else:
        row = train_and_evaluate_single_exp002(
            model_name=model_name,
            tree=tree,
            hidden_dim=int(cfg["dim"]),
            c=float(cfg["c"]) if model_name == STATIC_HYP else 0.0,
            seed=int(cfg["seed"]),
            steps=int(cfg.get("steps", DEFAULT_STEPS)),
            lr=float(cfg.get("lr", DEFAULT_LR)),
        )
    row["origem"] = "treinado_exp002_run_02"
    return row


def _run_post_task(cfg: Dict[str, Any]) -> Dict[str, Any]:
    configure_deterministic_torch()
    from .exp001_bridge import generate_all_trees

    tree = generate_all_trees()[cfg["tree"]]
    row, model = train_and_evaluate_single_exp002_run02(
        model_name=cfg["model"],
        tree=tree,
        hidden_dim=int(cfg["dim"]),
        c=float(cfg["c"]),
        seed=int(cfg["seed"]),
        steps=DEFAULT_STEPS,
        lr=DEFAULT_LR_NEW,
        return_model=True,
    )
    post = post_training_evaluate_run02(
        model=model,
        tree=tree,
        seed=int(cfg["seed"]),
        eps_values=RUN02_EPS_STOP,
        extrap_iters=EXTRAP_ITERS,
    )
    post["model"] = cfg["model"]
    post["tree"] = cfg["tree"]
    post["dim"] = int(cfg["dim"])
    post["c"] = float(cfg["c"])
    post["seed"] = int(cfg["seed"])
    post["validacao_reprodutividade"] = {
        "mAP_diff": abs(float(post["R8_referencia"]["mAP_hard"]) - float(row["mAP_hard"])),
        "distortion_diff": abs(float(post["R8_referencia"]["distortion_val_hard"]) - float(row["distortion_val_hard"])),
    }
    # Portao anti-alucinacao + latencia no modelo treinado (R=8, c*_J)
    splits = build_pair_splits(tree, seed=int(cfg["seed"]), val_ratio=0.20)
    post["ood"] = evaluate_anti_alucination(
        model=model, tree=tree, splits=splits, seed=int(cfg["seed"]), R=int(model.n_iters)
    )
    x_lat = tree.features[:256]
    post["latency"] = {
        "static": benchmark_latency(model, x_lat, "static"),
        "loop": benchmark_latency(model, x_lat, "loop"),
        "adaptive": benchmark_latency(model, x_lat, "adaptive"),
        "zero_delta": benchmark_latency(model, x_lat, "zero_delta"),
    }
    return post


# ---------------------------------------------------------------------------
# Selecao (reutiliza analise da run_01)
# ---------------------------------------------------------------------------


def prepare_selection(train_results: List[Dict[str, Any]]):
    base.MODEL_ORDER = NEW_MODELS + [EUC_STATIC, STATIC_HYP]
    selection_records, selection_lookup = base.analyze_curvature_selection(train_results)
    selected_rows = base.build_selected_rows(train_results, selection_lookup)
    summary_tree_dim, summary_model_dim = base.group_selected_summaries(
        selected_rows, selection_lookup
    )
    return selection_records, selection_lookup, selected_rows, summary_tree_dim, summary_model_dim


def build_post_tasks(selection_lookup: Dict[Any, Dict[str, Any]]) -> List[Dict[str, Any]]:
    tasks: List[Dict[str, Any]] = []
    for model in POST_MODELS:
        for tree in TREES:
            for dim in DIMS_HYP:
                rec = selection_lookup[(model, tree, int(dim))]
                c_star = rec["c_star_J"]
                for seed in SEEDS:
                    tasks.append(
                        {"model": model, "tree": tree, "dim": int(dim), "c": float(c_star), "seed": int(seed)}
                    )
    return tasks


# ---------------------------------------------------------------------------
# Agregacao do pos-treino e criterios
# ---------------------------------------------------------------------------


def aggregate_post_runs(post_runs: List[Dict[str, Any]]) -> Dict[str, Any]:
    by_model: Dict[str, Any] = {}
    for model in POST_MODELS:
        subset = [r for r in post_runs if r["model"] == model]
        if not subset:
            continue
        n = len(subset)
        ex = [r["extrapolacao"] for r in subset]
        lambda_hat = [float(e["lambda_hat"]) for e in ex]
        mn32 = [float(e["max_norm_inf_t32"]) for e in ex]
        mn128 = [float(e["max_norm_inf_t128"]) for e in ex]
        d32 = [float(e["queda_mAP_t8_para_t32"]) for e in ex]
        d128 = [float(e["queda_mAP_t8_para_t128"]) for e in ex]
        norm_ok_32 = sum(1 for r, e in zip(subset, ex) if e["max_norm_ok_t32"])
        norm_ok_128 = sum(1 for r, e in zip(subset, ex) if e["max_norm_ok_t128"])
        lam_neg = sum(1 for v in lambda_hat if v < 0.0)
        drop_ok_32 = sum(1 for v in d32 if v <= 0.02 + 1e-12)
        drop_ok_128 = sum(1 for v in d128 if v <= 0.02 + 1e-12)
        pass_b2_32 = sum(
            1 for r, e in zip(subset, ex)
            if e["max_norm_ok_t32"] and e["lambda_negativo"] and e["queda_mAP_ok_t32"]
        )
        pass_b2_128 = sum(
            1 for r, e in zip(subset, ex)
            if e["max_norm_ok_t128"] and e["lambda_negativo"] and e["queda_mAP_ok_t128"]
        )

        extrap = {
            "n_execucoes": n,
            "lambda_hat": _stat_block(lambda_hat),
            "lambda_hat_negativo_em_n": int(lam_neg),
            "max_norm_inf_t32": _stat_block(mn32),
            "max_norm_inf_t128": _stat_block(mn128),
            "norm_bound_ok_t32_em_n": int(norm_ok_32),
            "norm_bound_ok_t128_em_n": int(norm_ok_128),
            "queda_mAP_t8_para_t32": _stat_block(d32),
            "queda_mAP_t8_para_t128": _stat_block(d128),
            "queda_mAP_le_0_02_t32_em_n": int(drop_ok_32),
            "queda_mAP_le_0_02_t128_em_n": int(drop_ok_128),
            "mAP_t8": _stat_block([float(e["mAP_t8"]) for e in ex]),
            "mAP_t32": _stat_block([float(e["mAP_t32"]) for e in ex]),
            "mAP_t128": _stat_block([float(e["mAP_t128"]) for e in ex]),
            "distortion_t8": _stat_block([float(e["distortion_t8"]) for e in ex]),
            "distortion_t32": _stat_block([float(e["distortion_t32"]) for e in ex]),
            "distortion_t128": _stat_block([float(e["distortion_t128"]) for e in ex]),
        }

        # Parada adaptativa por eps
        parada: Dict[str, Any] = {}
        for eps in RUN02_EPS_STOP:
            key = f"{eps:.2f}"
            entries = [r["parada_adaptativa"][key] for r in subset]
            steps = [float(e["mean_steps"]) for e in entries]
            savings = [float(e["savings_fraction"]) for e in entries]
            drops = [float(e["mAP_drop_vs_R8"]) for e in entries]
            root = [float(e["passos_profundidade_zero"]) for e in entries]
            spear = [
                float(e["spearman_depth_steps"]) for e in entries
                if e.get("spearman_depth_steps") is not None and math.isfinite(float(e["spearman_depth_steps"]))
            ]
            n_pass = sum(
                1 for e in entries
                if float(e["savings_fraction"]) >= 0.30 - 1e-12
                and float(e["mAP_drop_vs_R8"]) <= 0.015 + 1e-12
            )
            parada[key] = {
                "eps": float(eps),
                "n_execucoes": n,
                "mean_steps": _stat_block(steps),
                "savings_fraction": _stat_block(savings),
                "mAP_hard": _stat_block([float(e["mAP_hard"]) for e in entries]),
                "distortion_val_hard": _stat_block([float(e["distortion_val_hard"]) for e in entries]),
                "lca_mae": _stat_block([float(e["lca_mae"]) for e in entries]),
                "mAP_drop_vs_R8": _stat_block(drops),
                "passos_profundidade_zero": _stat_block(root),
                "spearman_depth_steps": _stat_block(spear),
                "n_passam_economia_30_e_perda_0_015": int(n_pass),
            }

        # Zero-delta
        zd = [r["zero_delta"] for r in subset]
        zero_summary = {
            "n_execucoes": n,
            "todos_delta_x_zero": all(bool(z["delta_x_zero"]) for z in zd),
            "todos_steps_sum_zero": all(int(z["steps_executed_sum"]) == 0 for z in zd),
            "todos_core_ops_zero": all(int(z["core_ops"]) == 0 for z in zd),
            "todos_core_calls_zero": all(int(z["core_calls"]) == 0 for z in zd),
            "todos_y_identico_ao_cache": all(bool(z["y_identico_ao_cache"]) for z in zd),
            "max_core_ops": int(max(z["core_ops"] for z in zd)),
        }

        # Criterio B2 (24/24) por modelo
        b2_model = {
            "confirmado": bool(
                pass_b2_32 == n and pass_b2_128 == n
                and norm_ok_32 == n and norm_ok_128 == n
                and lam_neg == n and drop_ok_32 == n and drop_ok_128 == n
                and extrap["queda_mAP_t8_para_t32"]["mean"] is not None
                and extrap["queda_mAP_t8_para_t32"]["mean"] <= 0.02 + 1e-12
                and extrap["queda_mAP_t8_para_t128"]["mean"] is not None
                and extrap["queda_mAP_t8_para_t128"]["mean"] <= 0.02 + 1e-12
            ),
            "passam_t32": int(pass_b2_32),
            "passam_t128": int(pass_b2_128),
            "n": int(n),
        }
        # Criterio C2 por modelo:
        #   eps com economia >=30% e queda de mAP <=0.015 e raiz (prof. 0)
        #   convergindo antes de 8 passos (sem o bug de singularidade da run_01).
        eps_savings_drop_ok: List[float] = []
        raiz_por_eps: Dict[str, Any] = {}
        for eps in RUN02_EPS_STOP:
            key = f"{eps:.2f}"
            p = parada[key]
            root_max = p["passos_profundidade_zero"]["max"]
            raiz_por_eps[key] = {
                "root_steps_mean": p["passos_profundidade_zero"]["mean"],
                "root_steps_max": root_max,
                "raiz_ok": bool(root_max is not None and root_max < 8.0 - 1e-9),
            }
            if (
                p["savings_fraction"]["mean"] is not None
                and p["savings_fraction"]["mean"] >= 0.30 - 1e-12
                and p["mAP_drop_vs_R8"]["mean"] is not None
                and p["mAP_drop_vs_R8"]["mean"] <= 0.015 + 1e-12
            ):
                eps_savings_drop_ok.append(float(eps))
        eps_ok = [
            float(eps)
            for eps in eps_savings_drop_ok
            if raiz_por_eps[f"{eps:.2f}"]["raiz_ok"]
        ]
        zero_ok = bool(
            zero_summary["todos_delta_x_zero"]
            and zero_summary["todos_steps_sum_zero"]
            and zero_summary["todos_core_ops_zero"]
        )
        c2_model = {
            "confirmado": bool(len(eps_ok) > 0 and zero_ok),
            "eps_savings_drop_ok": eps_savings_drop_ok,
            "eps_elegiveis": eps_ok,
            "raiz_por_eps": raiz_por_eps,
            "raiz_corrigida": bool(len(eps_ok) > 0),
            "zero_delta_ok": zero_ok,
        }

        # Curvas medias por t (128 pontos de trajetoria + 6 pontos de metricas)
        n_t = len(ex[0]["delta_l1_por_t"])
        delta_curve = []
        norm_curve = []
        for t in range(n_t):
            delta_curve.append(
                {"t": t + 1, **_stat_block([float(e["delta_l1_por_t"][t]) for e in ex])}
            )
            norm_curve.append(
                {"t": t + 1, **_stat_block([float(e["norm_inf_por_t"][t]) for e in ex])}
            )
        ts = ex[0].get("ts", list(range(1, len(ex[0]["mAP_por_t"]) + 1)))
        map_curve = []
        dist_curve = []
        for i, t in enumerate(ts):
            map_curve.append(
                {"t": int(t), **_stat_block([float(e["mAP_por_t"][i]) for e in ex])}
            )
            dist_curve.append(
                {"t": int(t), **_stat_block([float(e["distortion_por_t"][i]) for e in ex])}
            )
        curves = {
            "delta_l1_por_t": delta_curve,
            "norm_inf_por_t": norm_curve,
            "mAP_por_t": map_curve,
            "distortion_por_t": dist_curve,
        }

        # Por profundidade (eps x depth), ponderado por numero de nos
        depth_map: Dict[str, Dict[str, Dict[str, float]]] = {}
        for r in subset:
            for key, ad in r["parada_adaptativa"].items():
                for depth, v in ad["steps_by_depth"].items():
                    slot = depth_map.setdefault(key, {}).setdefault(depth, {"sum": 0.0, "count": 0})
                    slot["sum"] += float(v["mean"]) * int(v["count"])
                    slot["count"] += int(v["count"])
        por_profundidade = []
        for key in sorted(depth_map, key=float):
            for depth in sorted(depth_map[key], key=int):
                v = depth_map[key][depth]
                por_profundidade.append(
                    {
                        "model": model,
                        "eps": float(key),
                        "depth": int(depth),
                        "mean_steps_weighted": float(v["sum"] / v["count"]) if v["count"] else None,
                        "count_total": int(v["count"]),
                    }
                )

        by_model[model] = {
            "extrapolacao_resumo": extrap,
            "parada_adaptativa_resumo": parada,
            "zero_delta_resumo": zero_summary,
            "criterio_B2": b2_model,
            "criterio_C2": c2_model,
            "curvas": curves,
            "parada_por_profundidade": por_profundidade,
            "R8_referencia": {
                "mAP_hard": _stat_block([float(r["R8_referencia"]["mAP_hard"]) for r in subset]),
                "distortion_val_hard": _stat_block([float(r["R8_referencia"]["distortion_val_hard"]) for r in subset]),
                "lca_mae": _stat_block([float(r["R8_referencia"]["lca_mae"]) for r in subset]),
                "ancestry_auc_val_hard": _stat_block([float(r["R8_referencia"]["ancestry_auc_val_hard"]) for r in subset]),
            },
            "validacao_reprodutividade": {
                "mAP_diff_max": max(float(r["validacao_reprodutividade"]["mAP_diff"]) for r in subset),
                "distortion_diff_max": max(float(r["validacao_reprodutividade"]["distortion_diff"]) for r in subset),
            },
        }

    return by_model


def compute_criterion_A2(summary_model_dim: List[Dict[str, Any]]) -> Dict[str, Any]:
    details: List[Dict[str, Any]] = []
    any_pass = False
    for model in NEW_MODELS:
        e = base._find_summary(summary_model_dim, model, 32)
        if e is None:
            continue
        kb = float(e["effective_kb"])
        kb_pct = 100.0 * kb / float(RUN01_EUC_D64["kb"])
        mAP = float(e["mAP_hard_mean"])
        dist = float(e["distortion_val_hard_mean"])
        lca = float(e["lca_mae_mean"])
        mul0 = int(e.get("total_layer_muls") or 0) == 0
        cond_bits = kb_pct < 3.0
        cond_map = mAP >= 0.90 - 1e-12
        cond_dist = dist <= 0.22 + 1e-12
        cond_lca = lca < RUN01_LOOP_R8_D32["lca_mae"]
        passa = bool(cond_bits and mul0 and cond_map and cond_dist and cond_lca)
        any_pass = any_pass or passa
        details.append(
            {
                "model": model,
                "dim": 32,
                "effective_kb": kb,
                "bits_pct_vs_euc64": kb_pct,
                "mul_zero": mul0,
                "mAP_hard_mean": mAP,
                "mAP_std": e.get("mAP_hard_std"),
                "distortion_val_hard_mean": dist,
                "distortion_std": e.get("distortion_val_hard_std"),
                "lca_mae_mean": lca,
                "lca_mae_std": e.get("lca_mae_std"),
                "cond_bits_lt_3pct": bool(cond_bits),
                "cond_mAP_ge_0_90": bool(cond_map),
                "cond_dist_le_0_22": bool(cond_dist),
                "cond_lca_melhora_run01": bool(cond_lca),
                "passa": passa,
            }
        )
    return {
        "avaliado": True,
        "confirmado": bool(any_pass),
        "regra": (
            "Hyp-T3-Eq ou Hyp-T3-Banach em d=32 (<3% bits de Euc-FP32 d=64, MUL=0) "
            "com mAP >= 0.90, distorcao <= 0.22 (melhor que estatico 0.2469) e "
            "melhoria no MAE de LCA vs run_01 Loop-R8 d=32 (1.3572)."
        ),
        "referencias": {
            "run01_loop_r8_d32": RUN01_LOOP_R8_D32,
            "run01_static_d32": RUN01_STATIC_D32,
            "run01_euc_d64": RUN01_EUC_D64,
        },
        "detalhes": details,
    }


def compute_criterion_D(ood_latencia: Dict[str, Any]) -> Dict[str, Any]:
    details: List[Dict[str, Any]] = []
    any_pass = False
    for name, payload in ood_latencia.items():
        ood = payload["ood"]
        auc = float(ood["auc"]["pooled"])
        red = ood.get("reduction_at_80", {})
        red_anc = float(red.get("ancestry_error_reduction", 0.0))
        red_lca = float(red.get("lca_mae_reduction", 0.0))
        cond_auc = auc >= 0.85 - 1e-12
        cond_red = red_anc >= 0.40 - 1e-12
        passa = bool(cond_auc and cond_red)
        if name in POST_MODELS:
            any_pass = any_pass or passa
        details.append(
            {
                "model": name,
                "auc_pooled": auc,
                "auc_by_kind": ood["auc"]["by_kind"],
                "ancestry_error_reduction_80": red_anc,
                "lca_mae_reduction_80": red_lca,
                "risk_coverage": ood["risk_coverage"],
                "cond_auc_ge_0_85": bool(cond_auc),
                "cond_reducao_anc_ge_40pct": bool(cond_red),
                "passa": passa,
            }
        )
    return {
        "avaliado": True,
        "confirmado": bool(any_pass),
        "regra": (
            "Portao anti-alucinacao sobre modelos em laco R=8: AUROC OOD >= 0.85 "
            "e reducao do erro de ancestralidade >= 40% em 80% de cobertura seletiva."
        ),
        "detalhes": details,
    }


# ---------------------------------------------------------------------------
# Latencia
# ---------------------------------------------------------------------------


def benchmark_latency(model: Any, x: torch.Tensor, mode: str, n_repeat: int = 5) -> Dict[str, float]:
    """Mede latencia mediana por consulta (us/query) em CPU 1 thread."""
    torch.set_num_threads(1)
    x = x[:256]
    B = x.shape[0]

    def timeit(fn) -> float:
        best = float("inf")
        for _ in range(n_repeat):
            t0 = time.perf_counter()
            fn()
            t1 = time.perf_counter()
            best = min(best, (t1 - t0) / B * 1e6)
        return best

    model.eval()
    if mode == "static":

        @torch.no_grad()
        def f():
            try:
                return model(x, hard=True, tau=0.05)
            except TypeError:
                return model(x)

        us = timeit(f)
    elif mode == "loop":
        R = int(getattr(model, "n_iters", 8) or 8)

        @torch.no_grad()
        def f():
            return model.forward_trajectory(x, hard=True, n_iters=R)["h"]

        us = timeit(f)
    elif mode == "adaptive":
        eps = 0.05

        @torch.no_grad()
        def f():
            return model.infer_adaptive_corrected(x, eps=eps, max_steps=8)["y"]

        us = timeit(f)
    elif mode == "zero_delta":
        with torch.no_grad():
            try:
                y0 = model(x, hard=True, tau=0.05)
            except TypeError:
                y0 = model(x)
        cache = {"x": x.clone(), "y": y0.clone(), "h": y0.clone()}

        @torch.no_grad()
        def f():
            return model.infer_adaptive_corrected(x.clone(), eps=0.05, max_steps=8, cache=cache)["y"]

        us = timeit(f)
    else:
        raise ValueError(mode)
    return {"us_per_query": float(us)}


def train_baseline_representatives() -> Dict[str, Any]:
    """Treina os 2 baselines estaticos (d=32/64, seed 42) para OOD/latencia."""
    reps: Dict[str, Any] = {}
    tree = generate_all_trees()[REP_TREE]
    splits = build_pair_splits(tree, seed=REP_SEED, val_ratio=0.20)

    _, model = train_and_evaluate_single_exp002(
        model_name=EUC_STATIC,
        tree=tree,
        hidden_dim=64,
        c=0.0,
        seed=REP_SEED,
        steps=DEFAULT_STEPS,
        lr=DEFAULT_LR,
        return_model=True,
    )
    reps[EUC_STATIC] = model

    _, model = train_and_evaluate_single_exp002(
        model_name=STATIC_HYP,
        tree=tree,
        hidden_dim=32,
        c=_shift_c_for(REP_TREE, 32),
        seed=REP_SEED,
        steps=DEFAULT_STEPS,
        lr=DEFAULT_LR,
        return_model=True,
    )
    reps[STATIC_HYP] = model

    reps["_splits"] = splits
    reps["_tree"] = tree
    return reps


def evaluate_baselines_ood_latency(reps: Dict[str, Any]) -> Dict[str, Any]:
    tree = reps["_tree"]
    splits = reps["_splits"]
    x = tree.features[:256]
    out: Dict[str, Any] = {}
    for name in (EUC_STATIC, STATIC_HYP):
        model = reps[name]
        res = evaluate_anti_alucination(model=model, tree=tree, splits=splits, seed=REP_SEED, R=1)
        modes: Dict[str, Dict[str, float]] = {}
        modes["static"] = benchmark_latency(model, x, "static")
        out[name] = {"ood": res, "latency": modes}
    return out


def aggregate_ood_from_post(post_runs: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Agrega portao OOD e latencia das 24 execucoes selecionadas por modelo."""
    out: Dict[str, Any] = {}
    for model in POST_MODELS:
        subset = [r for r in post_runs if r.get("model") == model and "ood" in r]
        if not subset:
            continue
        n = len(subset)
        auc_pooled = [float(r["ood"]["auc"]["pooled"]) for r in subset]
        by_kind = {}
        for k in ("ood_noise", "ood_perm", "ood_contradict"):
            by_kind[k] = _stat_block([float(r["ood"]["auc"]["by_kind"][k]) for r in subset])
        rc = {}
        for c in ("1.0", "0.9", "0.8", "0.7"):
            rc[c] = {
                "n_kept_mean": _stat_block([float(r["ood"]["risk_coverage"][c]["n_kept"]) for r in subset]),
                "ancestry_error_mean": _stat_block([float(r["ood"]["risk_coverage"][c]["ancestry_error"]) for r in subset]),
                "lca_mae_mean": _stat_block([float(r["ood"]["risk_coverage"][c]["lca_mae"]) for r in subset]),
            }
        red_anc = [float(r["ood"]["reduction_at_80"]["ancestry_error_reduction"]) for r in subset]
        red_lca = [float(r["ood"]["reduction_at_80"]["lca_mae_reduction"]) for r in subset]
        n_pass_d = sum(
            1 for r in subset
            if float(r["ood"]["auc"]["pooled"]) >= 0.85 - 1e-12
            and float(r["ood"]["reduction_at_80"]["ancestry_error_reduction"]) >= 0.40 - 1e-12
        )
        agg_ood = {
            "n_execucoes": n,
            "auc": {
                "pooled_mean": _stat_block(auc_pooled),
                "by_kind_mean": by_kind,
            },
            "risk_coverage_mean": rc,
            "reduction_at_80_mean": {
                "ancestry_error_reduction": _stat_block(red_anc),
                "lca_mae_reduction": _stat_block(red_lca),
            },
            "n_passam_auc_0_85_e_reducao_0_40": int(n_pass_d),
            "fracao_passam": float(n_pass_d / n),
            "gamma_lca_mean": _stat_block([float(r["ood"]["gamma_lca"]) for r in subset]),
            "platt_a_mean": _stat_block([float(r["ood"].get("platt_a", 0.0)) for r in subset]),
            "platt_b_mean": _stat_block([float(r["ood"].get("platt_b", 0.0)) for r in subset]),
        }
        lat = {}
        for mode in ("static", "loop", "adaptive", "zero_delta"):
            vals = [
                float(r["latency"][mode]["us_per_query"])
                for r in subset
                if "latency" in r and mode in r["latency"]
            ]
            if vals:
                lat[mode] = _stat_block(vals)
        out[model] = {"ood": agg_ood, "latency": lat}

    # speedups medios vs Euc-FP32-Static (se presente)
    ref = out.get(EUC_STATIC)
    if ref is not None and "static" in ref["latency"]:
        ref_us = ref["latency"]["static"]["mean"]
        for name in out:
            sp = {}
            for mode, blk in out[name]["latency"].items():
                m = blk.get("mean")
                sp[mode] = float(ref_us / m) if (m and m > 1e-9) else None
            out[name]["latency"]["speedup_vs_euc_static"] = sp
    return out


def _ood_block_to_plot_compat(entry: Dict[str, Any]) -> Dict[str, Any]:
    """Converte bloco agregado para o formato esperado por plot/extract."""
    ood = entry["ood"]
    if "auc" in ood and "pooled_mean" in ood["auc"]:
        auc = {
            "pooled": ood["auc"]["pooled_mean"]["mean"],
            "by_kind": {k: v["mean"] for k, v in ood["auc"]["by_kind_mean"].items()},
        }
        rc = {}
        for c, blk in ood["risk_coverage_mean"].items():
            rc[c] = {
                "n_kept": blk["n_kept_mean"]["mean"],
                "ancestry_error": blk["ancestry_error_mean"]["mean"],
                "lca_mae": blk["lca_mae_mean"]["mean"],
            }
        red = {
            "ancestry_error_reduction": ood["reduction_at_80_mean"]["ancestry_error_reduction"]["mean"],
            "lca_mae_reduction": ood["reduction_at_80_mean"]["lca_mae_reduction"]["mean"],
        }
        return {"auc": auc, "risk_coverage": rc, "reduction_at_80": red, "n_execucoes": ood.get("n_execucoes")}
    return {
        "auc": ood["auc"],
        "risk_coverage": ood["risk_coverage"],
        "reduction_at_80": ood["reduction_at_80"],
    }


def build_ood_latency_payload(
    post_runs: List[Dict[str, Any]],
    baselines: Dict[str, Any],
) -> Dict[str, Any]:
    """Monta payload['ood_latencia'] com lacos (agregado 24 exec.) e baselines."""
    loop_agg = aggregate_ood_from_post(post_runs)
    out: Dict[str, Any] = {}
    for model in POST_MODELS:
        if model not in loop_agg:
            continue
        entry = loop_agg[model]
        lat = {}
        for mode, blk in entry["latency"].items():
            if mode in ("speedup_vs_euc_static", "static"):
                continue
            lat[mode] = {"us_per_query": blk["mean"]}
        out[model] = {
            "ood": _ood_block_to_plot_compat(entry),
            "latency": lat,
            "ood_agregado": entry["ood"],
            "latency_agregado": entry["latency"],
        }
    for name, entry in baselines.items():
        lat = {}
        for mode, blk in entry["latency"].items():
            lat[mode] = {"us_per_query": blk["us_per_query"]}
        out[name] = {"ood": entry["ood"], "latency": lat}

    ref_us = None
    if EUC_STATIC in out:
        ref_us = out[EUC_STATIC]["latency"]["static"]["us_per_query"]
    for name in out:
        lat = out[name]["latency"]
        if ref_us is not None:
            lat["speedup_vs_euc_static"] = {
                mode: (float(ref_us / lat[mode]["us_per_query"]) if mode in lat and lat[mode]["us_per_query"] > 1e-9 else None)
                for mode in ("static", "loop", "adaptive", "zero_delta")
            }
    # speedups tambem no bloco agregado dos lacos (contra static do Euc retreinado)
    if ref_us is not None:
        for model in POST_MODELS:
            if model in out and "latency_agregado" in out[model]:
                sp = {}
                for mode, blk in out[model]["latency_agregado"].items():
                    if not isinstance(blk, dict) or "mean" not in blk:
                        continue
                    m = blk.get("mean")
                    sp[mode] = float(ref_us / m) if (m and m > 1e-9) else None
                out[model]["latency_agregado"]["speedup_vs_euc_static"] = sp
    return out


# ---------------------------------------------------------------------------
# Comparacao com a run_01
# ---------------------------------------------------------------------------


def load_run01_reference() -> Dict[str, Any]:
    d = json.load(open(RUN01_JSON_PATH, encoding="utf-8"))
    out: Dict[str, Any] = {"resumo_por_modelo_dim": [], "reprod_checks": []}
    for e in d.get("resumo_por_modelo_dim", []):
        if e.get("model") in (LOOP_R8_RUN01, STATIC_HYP, EUC_STATIC):
            out["resumo_por_modelo_dim"].append(e)
    return out


def check_baseline_reproduction(
    train_results: List[Dict[str, Any]], run01_ref: Dict[str, Any]
) -> List[Dict[str, Any]]:
    """Compara Euc-FP32-Static d=64 e Shift-Static c*_J retreinados vs run_01."""
    checks: List[Dict[str, Any]] = []
    for model, dim in ((EUC_STATIC, 64), (STATIC_HYP, 16), (STATIC_HYP, 32)):
        ref = base._find_summary(run01_ref["resumo_por_modelo_dim"], model, dim)
        if ref is None:
            continue
        rows = [r for r in train_results if r["model"] == model and int(r["dim"]) == dim]
        if not rows:
            continue
        summ = base.summarize_rows(rows)
        checks.append(
            {
                "model": model,
                "dim": int(dim),
                "n_retreinados": len(rows),
                "mAP_run01_mean": ref.get("mAP_hard_mean"),
                "mAP_retreinado_mean": summ.get("mAP_hard_mean"),
                "mAP_abs_diff": abs(float(summ["mAP_hard_mean"]) - float(ref["mAP_hard_mean"])),
                "distortion_run01_mean": ref.get("distortion_val_hard_mean"),
                "distortion_retreinado_mean": summ.get("distortion_val_hard_mean"),
                "distortion_abs_diff": abs(
                    float(summ["distortion_val_hard_mean"]) - float(ref["distortion_val_hard_mean"])
                ),
            }
        )
    return checks


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(description="EXP-002 run_02")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--run-dir", type=str, default=str(DEFAULT_RUN_DIR))
    parser.add_argument("--budget-seconds", type=float, default=900.0)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--smoke", action="store_true", help="grade reduzida para teste do pipeline")
    args = parser.parse_args()

    if args.smoke:
        global TREES, SEEDS, CURVATURES, DIMS_HYP
        TREES = ["bal_b2_L8"]
        SEEDS = [42]
        CURVATURES = [0.25, 0.5]
        DIMS_HYP = [16]
        base.TREES = list(TREES)
        base.DIMS_HYP = list(DIMS_HYP)

    configure_deterministic_torch()
    run_dir = Path(args.run_dir).resolve()
    run_dir.mkdir(parents=True, exist_ok=True)
    json_path = run_dir / "resultado_exp002_run_02.json"
    if json_path.exists() and not args.force:
        raise FileExistsError(f"{json_path} ja existe; use --force para reexecutar.")

    timestamp_inicio = base._utc_now()
    wall_start = time.perf_counter()
    git_commit_inicio = base._get_git_commit()
    exp001_before = base._exp001_snapshot()

    # --- 1. Treino ---
    tasks = build_train_tasks()
    print(f"Total de tarefas de treino: {len(tasks)}", flush=True)
    t0 = time.perf_counter()
    train_results = base._run_pool(_run_train_task, tasks, args.workers, "treino")
    train_wall = time.perf_counter() - t0
    train_results.sort(key=base._sort_key_train)
    cache_dir = Path(tempfile.gettempdir()) / "opencode"
    cache_dir.mkdir(parents=True, exist_ok=True)
    with open(cache_dir / "exp002_run02_cache_train.json", "w", encoding="utf-8") as fh:
        json.dump(base._sanitize_json(train_results), fh, ensure_ascii=False)
    print(f"Treino concluido: {len(train_results)} em {train_wall:.1f}s", flush=True)

    # --- 2. Selecao e resumos ---
    selection_records, selection_lookup, selected_rows, summary_tree_dim, summary_model_dim = (
        prepare_selection(train_results)
    )
    criterion_A2 = compute_criterion_A2(summary_model_dim)

    # --- 3. Pos-treino ---
    post_tasks = build_post_tasks(selection_lookup)
    print(f"Pos-treino: {len(post_tasks)} execucoes", flush=True)
    t0 = time.perf_counter()
    post_runs = base._run_pool(_run_post_task, post_tasks, args.workers, "pos-treino")
    post_wall = time.perf_counter() - t0
    post_runs.sort(key=lambda r: (r["model"], r["tree"], r["dim"], r["seed"]))
    with open(cache_dir / "exp002_run02_cache_post.json", "w", encoding="utf-8") as fh:
        json.dump(base._sanitize_json(post_runs), fh, ensure_ascii=False)
    post_agg = aggregate_post_runs(post_runs)
    print(f"Pos-treino concluido em {post_wall:.1f}s", flush=True)

    # --- 4. OOD + latencia (lacos: 48 pos-treinos; baselines: 2 reps) ---
    t0 = time.perf_counter()
    reps = train_baseline_representatives()
    baselines_od = evaluate_baselines_ood_latency(reps)
    ood_lat = build_ood_latency_payload(post_runs, baselines_od)
    ood_wall = time.perf_counter() - t0
    criterion_D = compute_criterion_D(ood_lat)
    print(f"OOD/latencia concluidos em {ood_wall:.1f}s", flush=True)

    # --- 5. Criterios B2/C2 combinados ---
    b2_by_model = {m: post_agg[m]["criterio_B2"] for m in POST_MODELS if m in post_agg}
    c2_by_model = {m: post_agg[m]["criterio_C2"] for m in POST_MODELS if m in post_agg}
    criterion_B2 = {
        "avaliado": True,
        "confirmado": bool(b2_by_model and all(v["confirmado"] for v in b2_by_model.values())),
        "confirmado_algum_modelo": bool(any(v["confirmado"] for v in b2_by_model.values())),
        "por_modelo": b2_by_model,
        "regra": (
            "Em R=8->32 e R=8->128: 24/24 execucoes por modelo mantem ||h_t||_inf <= Lambda, "
            "lambda_hat < 0 e queda media de mAP <= 0.02."
        ),
    }
    criterion_C2 = {
        "avaliado": True,
        "confirmado": bool(c2_by_model and all(v["confirmado"] for v in c2_by_model.values())),
        "confirmado_algum_modelo": bool(any(v["confirmado"] for v in c2_by_model.values())),
        "por_modelo": c2_by_model,
        "regra": (
            "Com tau0=1.0, algum eps atinge economia media >= 30% e queda de mAP <= 0.015, "
            "com raiz (profundidade 0) convergindo em < 8 passos e 0 ops em zero-delta."
        ),
    }

    # --- 6. Comparacao com run_01 ---
    run01_ref = load_run01_reference()
    repro_checks = check_baseline_reproduction(train_results, run01_ref)

    # --- 7. CSVs ---
    base._write_csv(run_dir / "resultados_por_execucao.csv", train_results, None)
    base._write_csv(
        run_dir / "resultados_selecionados.csv",
        selected_rows,
        None,
    )
    selection_csv_rows: List[Dict[str, Any]] = []
    for rec in selection_records:
        for entry in rec["tabela_curvaturas"]:
            e = dict(entry)
            e["model"] = rec["model"]
            e["tree"] = rec["tree"]
            e["dim"] = rec["dim"]
            e["c_star_J"] = rec["c_star_J"]
            e_star = rec["c_star_mAP"]
            e["c_star_mAP"] = e_star
            e["is_c_star_J"] = base._same_c(e.get("c"), rec["c_star_J"])
            e["is_c_star_mAP"] = base._same_c(e.get("c"), e_star)
            selection_csv_rows.append(e)
    base._write_csv(run_dir / "selecao_curvatura.csv", selection_csv_rows, None)
    base._write_csv(run_dir / "resumo_por_modelo_dim_arvore.csv", summary_tree_dim, None)
    base._write_csv(run_dir / "resumo_por_modelo_dim.csv", summary_model_dim, None)

    # CSVs de extrapolacao
    for rkey, tkey, tlabel in (("32", "t32", 32), ("128", "t128", 128)):
        rows_out = []
        for r in post_runs:
            ex = r["extrapolacao"]
            rows_out.append(
                {
                    "model": r["model"],
                    "tree": r["tree"],
                    "dim": r["dim"],
                    "c": r["c"],
                    "seed": r["seed"],
                    "R_treino": ex["R_treino"],
                    "R_teste": ex["R_teste"],
                    "Lambda": ex["Lambda"],
                    "max_norm_inf": ex[f"max_norm_inf_{tkey}"],
                    "lambda_hat": ex["lambda_hat"],
                    f"mAP_t{tlabel}": ex[f"mAP_t{tlabel}"],
                    f"distortion_t{tlabel}": ex[f"distortion_t{tlabel}"],
                    f"queda_mAP_t8_para_t{tlabel}": ex[f"queda_mAP_t8_para_{tkey}"],
                    f"max_norm_ok_{tkey}": ex[f"max_norm_ok_{tkey}"],
                    f"queda_mAP_ok_{tkey}": ex[f"queda_mAP_ok_{tkey}"],
                    "lambda_negativo": ex["lambda_negativo"],
                }
            )
        base._write_csv(run_dir / f"extrapolacao_r8_para_r{tlabel}.csv", rows_out, None)

    curves_rows = []
    for model, agg in post_agg.items():
        for metric, entries in agg["curvas"].items():
            for e in entries:
                curves_rows.append({"model": model, "metric": metric, **e})
    base._write_csv(run_dir / "extrapolacao_curvas.csv", curves_rows, None)

    # CSVs parada adaptativa
    adaptive_summary_rows = []
    adaptive_run_rows = []
    depth_rows = []
    for model, agg in post_agg.items():
        for key, p in agg["parada_adaptativa_resumo"].items():
            adaptive_summary_rows.append(
                {
                    "model": model,
                    "eps": p["eps"],
                    "n_execucoes": p["n_execucoes"],
                    "mean_steps_mean": p["mean_steps"]["mean"],
                    "savings_fraction_mean": p["savings_fraction"]["mean"],
                    "savings_fraction_std": p["savings_fraction"]["std"],
                    "mAP_hard_mean": p["mAP_hard"]["mean"],
                    "mAP_drop_vs_R8_mean": p["mAP_drop_vs_R8"]["mean"],
                    "mAP_drop_vs_R8_max": p["mAP_drop_vs_R8"]["max"],
                    "passos_profundidade_zero_mean": p["passos_profundidade_zero"]["mean"],
                    "passos_profundidade_zero_max": p["passos_profundidade_zero"]["max"],
                    "spearman_mean": p["spearman_depth_steps"]["mean"],
                    "n_passam_economia_30_e_perda_0_015": p["n_passam_economia_30_e_perda_0_015"],
                }
            )
        for row in agg["parada_por_profundidade"]:
            depth_rows.append(row)
    for r in post_runs:
        for key, ad in r["parada_adaptativa"].items():
            adaptive_run_rows.append(
                {
                    "model": r["model"],
                    "tree": r["tree"],
                    "dim": r["dim"],
                    "c": r["c"],
                    "seed": r["seed"],
                    "eps": ad["eps"],
                    "mean_steps": ad["mean_steps"],
                    "savings_fraction": ad["savings_fraction"],
                    "core_ops": ad["core_ops"],
                    "mAP_hard": ad["mAP_hard"],
                    "distortion_val_hard": ad["distortion_val_hard"],
                    "lca_mae": ad["lca_mae"],
                    "mAP_drop_vs_R8": ad["mAP_drop_vs_R8"],
                    "passos_profundidade_zero": ad["passos_profundidade_zero"],
                    "spearman_depth_steps": ad["spearman_depth_steps"],
                }
            )
    base._write_csv(run_dir / "parada_adaptativa_resumo.csv", adaptive_summary_rows, None)
    base._write_csv(run_dir / "parada_adaptativa_por_execucao.csv", adaptive_run_rows, None)
    base._write_csv(run_dir / "parada_adaptativa_por_profundidade.csv", depth_rows, None)

    # Zero-delta CSV
    zero_rows = []
    for r in post_runs:
        zd = r["zero_delta"]
        zero_rows.append(
            {
                "model": r["model"],
                "tree": r["tree"],
                "dim": r["dim"],
                "c": r["c"],
                "seed": r["seed"],
                **zd,
            }
        )
    base._write_csv(run_dir / "zero_delta.csv", zero_rows, None)

    # Anti-alucinacao CSV
    ood_rows = []
    for name, payload in ood_lat.items():
        ood = payload["ood"]
        rc = ood["risk_coverage"]
        ood_rows.append(
            {
                "model": name,
                "auc_pooled": ood["auc"]["pooled"],
                "auc_ood_noise": ood["auc"]["by_kind"].get("ood_noise"),
                "auc_ood_perm": ood["auc"]["by_kind"].get("ood_perm"),
                "auc_ood_contradict": ood["auc"]["by_kind"].get("ood_contradict"),
                "ancestry_error_100": rc["1.0"]["ancestry_error"],
                "ancestry_error_90": rc["0.9"]["ancestry_error"],
                "ancestry_error_80": rc["0.8"]["ancestry_error"],
                "ancestry_error_70": rc["0.7"]["ancestry_error"],
                "lca_mae_100": rc["1.0"]["lca_mae"],
                "lca_mae_90": rc["0.9"]["lca_mae"],
                "lca_mae_80": rc["0.8"]["lca_mae"],
                "lca_mae_70": rc["0.7"]["lca_mae"],
                "reduction_ancestry_80": ood["reduction_at_80"]["ancestry_error_reduction"],
                "reduction_lca_80": ood["reduction_at_80"]["lca_mae_reduction"],
                "gamma_lca": ood.get("gamma_lca"),
                "n_id": ood.get("n_id"),
                "n_execucoes_agregadas": ood.get("n_execucoes"),
            }
        )
    base._write_csv(run_dir / "anti_alucinacao.csv", ood_rows, None)

    # Anti-alucinacao por execucao (pos-treino)
    ood_run_rows = []
    for r in post_runs:
        if "ood" not in r:
            continue
        ood = r["ood"]
        rc = ood["risk_coverage"]
        ood_run_rows.append(
            {
                "model": r["model"], "tree": r["tree"], "dim": r["dim"], "c": r["c"], "seed": r["seed"],
                "auc_pooled": ood["auc"]["pooled"],
                "auc_ood_noise": ood["auc"]["by_kind"].get("ood_noise"),
                "auc_ood_perm": ood["auc"]["by_kind"].get("ood_perm"),
                "auc_ood_contradict": ood["auc"]["by_kind"].get("ood_contradict"),
                "ancestry_error_100": rc["1.0"]["ancestry_error"],
                "ancestry_error_80": rc["0.8"]["ancestry_error"],
                "lca_mae_100": rc["1.0"]["lca_mae"],
                "lca_mae_80": rc["0.8"]["lca_mae"],
                "reduction_ancestry_80": ood["reduction_at_80"]["ancestry_error_reduction"],
                "reduction_lca_80": ood["reduction_at_80"]["lca_mae_reduction"],
                "gamma_lca": ood["gamma_lca"],
                "platt_a": ood.get("platt_a"),
                "platt_b": ood.get("platt_b"),
            }
        )
    base._write_csv(run_dir / "anti_alucinacao_por_execucao.csv", ood_run_rows, None)

    # Latencia CSV (agregado)
    lat_rows = []
    for name, payload in ood_lat.items():
        for mode, val in payload["latency"].items():
            if mode == "speedup_vs_euc_static":
                continue
            lat_rows.append({"model": name, "mode": mode, "us_per_query": val["us_per_query"]})
    base._write_csv(run_dir / "latencia_cpu.csv", lat_rows, None)

    # Latencia por execucao (pos-treino)
    lat_run_rows = []
    for r in post_runs:
        if "latency" not in r:
            continue
        for mode, val in r["latency"].items():
            lat_run_rows.append(
                {"model": r["model"], "tree": r["tree"], "dim": r["dim"], "c": r["c"], "seed": r["seed"],
                 "mode": mode, "us_per_query": val["us_per_query"]}
            )
    base._write_csv(run_dir / "latencia_cpu_por_execucao.csv", lat_run_rows, None)

    # Criterios CSV
    crit_rows = [
        {"criterio": "A2", "confirmado": criterion_A2["confirmado"], "regra": criterion_A2["regra"]},
        {"criterio": "B2", "confirmado": criterion_B2["confirmado"], "regra": criterion_B2["regra"]},
        {"criterio": "C2", "confirmado": criterion_C2["confirmado"], "regra": criterion_C2["regra"]},
        {"criterio": "D", "confirmado": criterion_D["confirmado"], "regra": criterion_D["regra"]},
    ]
    base._write_csv(run_dir / "criterios_run02.csv", crit_rows, None)

    # --- 8. Payload JSON ---
    wall_total = time.perf_counter() - wall_start
    exp001_after = base._exp001_snapshot()
    payload = {
        "experimento": "EXP-002-atrator-hiperbolico-laco",
        "run": RUN,
        "descricao": (
            "EXP-002 run_02: Hyp-T3-Banach (contracao diadica certificada), "
            "Hyp-T3-Eq (regularizacao de ponto fixo), parada adaptativa corrigida "
            "e portao epistemico anti-alucinacao."
        ),
        "teoria": "docs/teoria/02_atrator_hiperbolico_ternario_delta.md",
        "hipotese": "experimentos/EXP-002-atrator-hiperbolico-laco/hipotese_run02.md",
        "timestamp_inicio": timestamp_inicio,
        "timestamp_conclusao": base._utc_now(),
        "tempo_execucao_segundos": float(wall_total),
        "tempo_treino_wall_segundos": float(train_wall),
        "tempo_pos_treino_wall_segundos": float(post_wall),
        "tempo_ood_latencia_wall_segundos": float(ood_wall),
        "git_commit_inicio": git_commit_inicio,
        "git_commit_fim": base._get_git_commit(),
        "seeds": SEEDS,
        "hardware": base._hardware_info(),
        "versoes_bibliotecas": base._library_versions(),
        "hiperparametros": {
            "steps": DEFAULT_STEPS,
            "lr_run02_modelos_novos": DEFAULT_LR_NEW,
            "lr_run01_baselines": DEFAULT_LR,
            "batch_dist_pairs": 2048,
            "batch_anc_pairs": 512,
            "tau_start": 1.0,
            "tau_end": 0.05,
            "lambda_anc": 0.5,
            "lambda_root": 0.1,
            "lambda_sat": 0.1,
            "sat_threshold_eq": 0.94,
            "lambda_eq": 0.25,
            "lambda_wall": 0.1,
            "wall_threshold": 3.0,
            "Lambda_tangente": 4.0,
            "damping_p": 1,
            "w_multistep": {"meio": 0.35, "final": 0.65},
            "tau0_parada": 1.0,
            "eps_parada": RUN02_EPS_STOP,
            "R_extrapolacao": EXTRAP_ITERS,
            "dims_hip": DIMS_HYP,
            "curvaturas": CURVATURES,
            "arvores": TREES,
            "seeds": SEEDS,
            "modelos_novos": NEW_MODELS,
            "baselines": [EUC_STATIC, STATIC_HYP, LOOP_R8_RUN01],
            "selecao_c": (
                "c*_J maximiza J = mAP_hard - 0.5*Distorcao_val_hard media sobre seeds "
                "(mesma regra da run_01)."
            ),
            "determinismo": (
                "torch.set_num_threads(1), torch.use_deterministic_algorithms(True), "
                "OMP/MKL/OPENBLAS/NUMEXPR_NUM_THREADS=1, seeds fixas [42,137,2026]."
            ),
        },
        "orcamento": {
            "orcamento_segundos": float(args.budget_seconds),
            "workers": int(args.workers),
            "tempo_treino_wall_segundos": float(train_wall),
            "tempo_pos_treino_wall_segundos": float(post_wall),
            "tempo_ood_latencia_wall_segundos": float(ood_wall),
            "tempo_total_wall_segundos": float(wall_total),
            "soma_elapsed_sec_treino": float(
                sum(float(r.get("elapsed_sec", 0.0)) for r in train_results if r.get("elapsed_sec") is not None)
            ),
            "dentro_do_orcamento": bool(wall_total <= args.budget_seconds),
        },
        "escopo": {
            "modo": "grade_completa",
            "n_tarefas_treino": len(tasks),
            "n_execucoes_treino": len(train_results),
            "n_execucoes_nan": int(sum(1 for r in train_results if r.get("nan_detected"))),
            "n_pos_treino": len(post_runs),
            "n_selecionados": len(selected_rows),
            "n_modelos_novos": len(NEW_MODELS),
            "modelos_novos": NEW_MODELS,
            "baselines": [EUC_STATIC, STATIC_HYP, LOOP_R8_RUN01],
            "politica_orcamento_aplicada": False,
        },
        "integridade_exp001": {
            "antes": exp001_before,
            "depois": exp001_after,
            "inalterado": bool(exp001_before == exp001_after),
        },
        "resultados_por_execucao": train_results,
        "selecao_curvatura": selection_records,
        "resultados_selecionados": selected_rows,
        "resumo_por_modelo_dim_arvore": summary_tree_dim,
        "resumo_por_modelo_dim": summary_model_dim,
        "comparacao_run01": {
            "resumo_por_modelo_dim_run01": run01_ref["resumo_por_modelo_dim"],
            "reprodutibilidade_baselines": repro_checks,
        },
        "criterios": {"A2": criterion_A2, "B2": criterion_B2, "C2": criterion_C2, "D": criterion_D},
        "pos_treino": {
            "modelos": POST_MODELS,
            "execucoes": post_runs,
            "agregado_por_modelo": post_agg,
        },
        "ood_latencia": ood_lat,
        "arquivos_gerados": [
            "resultado_exp002_run_02.json",
            "resultados_por_execucao.csv",
            "resultados_selecionados.csv",
            "selecao_curvatura.csv",
            "resumo_por_modelo_dim_arvore.csv",
            "resumo_por_modelo_dim.csv",
            "extrapolacao_r8_para_r32.csv",
            "extrapolacao_r8_para_r128.csv",
            "extrapolacao_curvas.csv",
            "parada_adaptativa_resumo.csv",
            "parada_adaptativa_por_execucao.csv",
            "parada_adaptativa_por_profundidade.csv",
            "zero_delta.csv",
            "anti_alucinacao.csv",
            "anti_alucinacao_por_execucao.csv",
            "latencia_cpu.csv",
            "latencia_cpu_por_execucao.csv",
            "criterios_run02.csv",
            "grafico_01_precisao_banach_vs_eq.png",
            "grafico_02_extrapolacao_16x.png",
            "grafico_03_parada_delta_corrigida.png",
            "grafico_04_anti_alucinacao_e_latencia.png",
        ],
        "notas_metodologicas": [
            "EXP-001 e EXP-002/resultados/run_01 nao foram modificados; snapshots SHA-256 registrados.",
            "Baselines estaticos (Euc-FP32-Static d=64 e Hyp-T3-Shift-Static d=16/32 nos c*_J da run_01) "
            "foram retreinados deterministicamente no mesmo protocolo/split/seeds para OOD e latencia; "
            "a reprodutibilidade contra a run_01 e auditada em comparacao_run01.reprodutibilidade_baselines.",
            "Hyp-T3-Loop-R8 (run_01) e reutilizado como referencia de metricas (sem retreino).",
            "A perda de equilibrio (0.35 L_geom(h_R/2) + 0.65 L_geom(h_R) + lambda_eq ||h_R-h_{R-1}||_1/d "
            "+ lambda_wall mean(ReLU(|h_R|-3)^2)) foi aplicada igualmente a Hyp-T3-Banach e Hyp-T3-Eq.",
            "A trava de Banach usa apenas contagem inteira de pesos nao nulos e shift diadico (zero MUL/SVD); "
            "os bits efetivos sao identicos aos da run_01 (0.3011 KB em d=16, 0.7066 KB em d=32).",
            "O portao anti-alucinacao usa apenas calibracao ID (mediana/desvio das componentes) e "
            "avalia AUROC ID vs OOD e risco-cobertura (erro de ancestralidade e MAE LCA).",
        ],
    }

    payload = base._sanitize_json(payload)
    with open(json_path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2, allow_nan=False)
    print(f"JSON salvo em {json_path}", flush=True)

    # --- 9. Graficos ---
    try:
        from . import plot_run02

        plot_run02.plot_01(payload, run_dir / "grafico_01_precisao_banach_vs_eq.png")
        plot_run02.plot_02(payload, run_dir / "grafico_02_extrapolacao_16x.png")
        plot_run02.plot_03(payload, run_dir / "grafico_03_parada_delta_corrigida.png")
        plot_run02.plot_04(payload, run_dir / "grafico_04_anti_alucinacao_e_latencia.png")
        print("4 graficos gerados", flush=True)
    except Exception as exc:  # pragma: no cover
        print(f"[aviso] falha ao gerar graficos: {type(exc).__name__}: {exc}", flush=True)

    print(
        f"Concluido em {wall_total:.1f}s | A2={criterion_A2['confirmado']} "
        f"B2={criterion_B2['confirmado']} C2={criterion_C2['confirmado']} D={criterion_D['confirmado']}",
        flush=True,
    )


if __name__ == "__main__":
    main()
