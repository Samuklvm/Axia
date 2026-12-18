"""Orquestrador da rodada run_03 do EXP-002 (Hyp-T3-Banach-NL / NL-Rad).

Grade:
  - 288 treinos novos: Hyp-T3-Banach-NL-R4, Hyp-T3-Banach-NL-R8,
    Hyp-T3-Banach-NL-Rad-R8 x 4 arvores x 2 dims {16,32} x 4 curvaturas
    {0.05,0.1,0.25,0.5} x 3 seeds [42,137,2026].
  - 48 pos-treinos: Hyp-T3-Banach-NL-R8 e Hyp-T3-Banach-NL-Rad-R8
    selecionados em c*_J (24 cada): extrapolacao R=8->32->128, parada
    adaptativa corrigida (tau0=1.0), zero-delta, OOD Padrao + OOD Hard +
    risco-cobertura e latencia CPU 1 thread.
  - Baselines: metricas da run_02 carregadas (sem retreinar); representantes
    Euc-FP32-Static d=64, Hyp-T3-Shift-Static d=32 e Hyp-T3-Banach-R8 (run_02)
    d=32 retreinados deterministicamente em bal_b2_L8 seed 42 (c*_J run_02)
    para OOD Hard e latencia.

Uso:
    python -m src.run_experiment_exp002_run03 --workers 8
"""

from __future__ import annotations

import os

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")

import argparse
import hashlib
import json
import math
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import torch

from .exp001_bridge import build_pair_splits, generate_all_trees
from .layers_run03 import RADIAL_BITS
from .ood_hard_run03 import ALL_OOD_KINDS, evaluate_anti_alucination_hard
from .post_run03 import post_training_evaluate_run03
from .train_exp002 import configure_deterministic_torch, train_and_evaluate_single_exp002
from .train_run02 import RUN02_LR, RUN02_EPS_STOP, train_and_evaluate_single_exp002_run02
from .train_run03 import (
    LAMBDA_ANC_03,
    LAMBDA_EQ_03,
    LAMBDA_RAD_03,
    LAMBDA_ROOT_03,
    RADIAL_INIT_03,
    RUN03_LR,
    RUN03_MODELS,
    train_and_evaluate_single_run03,
)
from .run_experiment_exp002 import (
    _find_summary,
    _sanitize_json,
    _run_pool,
    _utc_now,
    _write_csv,
    summarize_rows,
)
from .run_experiment_exp002_run02 import benchmark_latency
import src.run_experiment_exp002 as base

RUN = "run_03"
SEEDS = [42, 137, 2026]
TREES = ["bal_b2_L8", "bal_b3_L6", "bal_b4_L5", "irregular_n600"]
ALL_TREES = ["bal_b2_L8", "bal_b3_L6", "bal_b4_L5", "irregular_n600"]
DIMS_HYP = [16, 32]
CURVATURES = [0.05, 0.1, 0.25, 0.5]
NEW_MODELS = list(RUN03_MODELS)
POST_MODELS = ["Hyp-T3-Banach-NL-R8", "Hyp-T3-Banach-NL-Rad-R8"]
EUC_STATIC = "Euc-FP32-Static"
STATIC_HYP = "Hyp-T3-Shift-Static"
BANACH_R8_RUN02 = "Hyp-T3-Banach-R8"
EPS_VALUES = list(RUN02_EPS_STOP)
EXTRAP_ITERS = 128
DEFAULT_STEPS = 300
REP_TREE = "bal_b2_L8"
REP_SEED = 42

EXP_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = EXP_DIR.parents[1]
EXP001_DIR = REPO_ROOT / "experimentos" / "EXP-001-tropical-ternario-hiperbolico"
DEFAULT_RUN_DIR = EXP_DIR / "resultados" / RUN
RUN02_JSON_PATH = EXP_DIR / "resultados" / "run_02" / "resultado_exp002_run_02.json"


# ---------------------------------------------------------------------------
# Snapshot de resultados anteriores (EXP-001 e EXP-002 run_01/run_02)
# ---------------------------------------------------------------------------


def _sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def _prev_results_snapshot() -> Dict[str, str]:
    out: Dict[str, str] = {}
    roots = [
        EXP001_DIR / "resultados",
        EXP_DIR / "resultados",
    ]
    for root in roots:
        if not root.exists():
            continue
        for p in sorted(root.rglob("*")):
            if not p.is_file() or "__pycache__" in p.parts:
                continue
            rel = p.relative_to(REPO_ROOT).as_posix()
            if "/resultados/run_03/" in rel or rel.endswith("/resultados/run_03"):
                continue
            out[rel] = _sha256_file(p)
    return out


# ---------------------------------------------------------------------------
# Tarefas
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
    return tasks


def _run_train_task(cfg: Dict[str, Any]) -> Dict[str, Any]:
    configure_deterministic_torch()
    from .exp001_bridge import generate_all_trees

    tree = generate_all_trees()[cfg["tree"]]
    row = train_and_evaluate_single_run03(
        model_name=cfg["model"],
        tree=tree,
        hidden_dim=int(cfg["dim"]),
        c=float(cfg["c"]),
        seed=int(cfg["seed"]),
        steps=DEFAULT_STEPS,
        lr=RUN03_LR,
        lambda_anc=LAMBDA_ANC_03,
        lambda_root=LAMBDA_ROOT_03,
        lambda_rad=LAMBDA_RAD_03,
        lambda_eq=LAMBDA_EQ_03,
        radial_init=RADIAL_INIT_03,
        radial_per_coord=False,
    )
    row["origem"] = "treinado_exp002_run_03"
    return row


def _run_post_task(cfg: Dict[str, Any]) -> Dict[str, Any]:
    configure_deterministic_torch()
    from .exp001_bridge import generate_all_trees

    trees = generate_all_trees()
    tree = trees[cfg["tree"]]
    row, model = train_and_evaluate_single_run03(
        model_name=cfg["model"],
        tree=tree,
        hidden_dim=int(cfg["dim"]),
        c=float(cfg["c"]),
        seed=int(cfg["seed"]),
        steps=DEFAULT_STEPS,
        lr=RUN03_LR,
        lambda_anc=LAMBDA_ANC_03,
        lambda_root=LAMBDA_ROOT_03,
        lambda_rad=LAMBDA_RAD_03,
        lambda_eq=LAMBDA_EQ_03,
        radial_init=RADIAL_INIT_03,
        radial_per_coord=False,
        return_model=True,
    )
    post = post_training_evaluate_run03(
        model=model,
        tree=tree,
        seed=int(cfg["seed"]),
        eps_values=EPS_VALUES,
        extrap_iters=EXTRAP_ITERS,
    )
    post["model"] = cfg["model"]
    post["tree"] = cfg["tree"]
    post["dim"] = int(cfg["dim"])
    post["c"] = float(cfg["c"])
    post["seed"] = int(cfg["seed"])
    post["validacao_reprodutividade"] = {
        "mAP_diff": abs(float(post["R8_referencia"]["mAP_hard"]) - float(row["mAP_hard"])),
        "distortion_diff": abs(
            float(post["R8_referencia"]["distortion_val_hard"]) - float(row["distortion_val_hard"])
        ),
    }
    splits = build_pair_splits(tree, seed=int(cfg["seed"]), val_ratio=0.20)
    other_idx = (ALL_TREES.index(tree.name) + 1) % len(ALL_TREES)
    other_tree = trees[ALL_TREES[other_idx]]
    post["ood"] = evaluate_anti_alucination_hard(
        model=model,
        tree=tree,
        splits=splits,
        seed=int(cfg["seed"]),
        R=int(model.n_iters),
        other_tree=other_tree,
        n_per_type=64,
    )
    x_lat = tree.features[:256]
    post["latency"] = {
        "loop": benchmark_latency(model, x_lat, "loop"),
        "adaptive": benchmark_latency(model, x_lat, "adaptive"),
        "zero_delta": benchmark_latency(model, x_lat, "zero_delta"),
    }
    return post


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
# Agregacao pos-treino + OOD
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
        norm_ok_32 = sum(1 for e in ex if e["max_norm_ok_t32"])
        norm_ok_128 = sum(1 for e in ex if e["max_norm_ok_t128"])
        lam_neg = sum(1 for v in lambda_hat if v < 0.0)
        drop_ok_32 = sum(1 for v in d32 if v <= 0.02 + 1e-12)
        drop_ok_128 = sum(1 for v in d128 if v <= 0.02 + 1e-12)
        pass_b3_32 = sum(
            1 for e in ex if e["max_norm_ok_t32"] and e["lambda_negativo"] and e["queda_mAP_ok_t32"]
        )
        pass_b3_128 = sum(
            1 for e in ex if e["max_norm_ok_t128"] and e["lambda_negativo"] and e["queda_mAP_ok_t128"]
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
            "radial_k_out": _stat_block([float(e["radial_k_out"]) for e in ex if e.get("radial_k_out") is not None]),
        }
        b3_model = {
            "confirmado": bool(
                pass_b3_32 == n and pass_b3_128 == n and lam_neg == n
                and norm_ok_32 == n and norm_ok_128 == n
                and drop_ok_32 == n and drop_ok_128 == n
                and extrap["queda_mAP_t8_para_t32"]["mean"] is not None
                and extrap["queda_mAP_t8_para_t32"]["mean"] <= 0.02 + 1e-12
                and extrap["queda_mAP_t8_para_t128"]["mean"] is not None
                and extrap["queda_mAP_t8_para_t128"]["mean"] <= 0.02 + 1e-12
            ),
            "passam_t32": int(pass_b3_32),
            "passam_t128": int(pass_b3_128),
            "n": int(n),
        }
        parada: Dict[str, Any] = {}
        for eps in EPS_VALUES:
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
        eps_sd: List[float] = []
        raiz_por_eps: Dict[str, Any] = {}
        for eps in EPS_VALUES:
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
                eps_sd.append(float(eps))
        eps_ok = [e for e in eps_sd if raiz_por_eps[f"{e:.2f}"]["raiz_ok"]]
        zero_ok = bool(
            zero_summary["todos_delta_x_zero"]
            and zero_summary["todos_steps_sum_zero"]
            and zero_summary["todos_core_ops_zero"]
        )
        c3_model = {
            "confirmado": bool(len(eps_ok) > 0 and zero_ok),
            "eps_savings_drop_ok": eps_sd,
            "eps_elegiveis": eps_ok,
            "raiz_por_eps": raiz_por_eps,
            "raiz_corrigida": bool(len(eps_ok) > 0),
            "zero_delta_ok": zero_ok,
        }

        # curvas medias
        n_t = len(ex[0]["delta_l1_por_t"])
        delta_curve = [{"t": t + 1, **_stat_block([float(e["delta_l1_por_t"][t]) for e in ex])} for t in range(n_t)]
        norm_curve = [{"t": t + 1, **_stat_block([float(e["norm_inf_por_t"][t]) for e in ex])} for t in range(n_t)]
        ts = ex[0].get("ts", [])
        map_curve = [{"t": int(t), **_stat_block([float(e["mAP_por_t"][i]) for e in ex])} for i, t in enumerate(ts)]
        dist_curve = [{"t": int(t), **_stat_block([float(e["distortion_por_t"][i]) for e in ex])} for i, t in enumerate(ts)]

        # por profundidade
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

        # OOD agregado
        ood_runs = [r["ood"] for r in subset if "ood" in r]
        ood_agg: Dict[str, Any] = {"n_execucoes": len(ood_runs)}
        if ood_runs:
            ood_agg.update(
                {
                    "auc_standard_mean": _stat_block([float(o["auc_standard"]) for o in ood_runs]),
                    "auc_hard_mean": _stat_block([float(o["auc_hard"]) for o in ood_runs]),
                    "auc_all_mean": _stat_block([float(o["auc_all"]) for o in ood_runs]),
                    "auc_by_kind_mean": {
                        k: _stat_block([float(o["auc_by_kind"][k]) for o in ood_runs]) for k in ALL_OOD_KINDS
                    },
                    "risk_coverage_mean": {
                        c: {
                            "n_kept": _stat_block([float(o["risk_coverage"][c]["n_kept"]) for o in ood_runs]),
                            "ancestry_error": _stat_block(
                                [float(o["risk_coverage"][c]["ancestry_error"]) for o in ood_runs]
                            ),
                            "lca_mae": _stat_block([float(o["risk_coverage"][c]["lca_mae"]) for o in ood_runs]),
                        }
                        for c in ("1.0", "0.9", "0.8", "0.7")
                    },
                    "base_ancestry_error": _stat_block(
                        [float(o["risk_coverage"]["1.0"]["ancestry_error"]) for o in ood_runs]
                    ),
                    "reduction_at_80_mean": {
                        "ancestry_error_reduction": _stat_block(
                            [float(o["reduction_at_80"]["ancestry_error_reduction"]) for o in ood_runs]
                        ),
                        "lca_mae_reduction": _stat_block(
                            [float(o["reduction_at_80"]["lca_mae_reduction"]) for o in ood_runs]
                        ),
                    },
                    "n_passam_D3": int(
                        sum(
                            1
                            for o in ood_runs
                            if float(o["auc_hard"]) >= 0.85 - 1e-12
                            and float(o["reduction_at_80"]["ancestry_error_reduction"]) >= 0.40 - 1e-12
                        )
                    ),
                    "fracao_passam_D3": float(
                        sum(
                            1
                            for o in ood_runs
                            if float(o["auc_hard"]) >= 0.85 - 1e-12
                            and float(o["reduction_at_80"]["ancestry_error_reduction"]) >= 0.40 - 1e-12
                        )
                        / len(ood_runs)
                    ),
                    "gamma_lca_mean": _stat_block([float(o["gamma_lca"]) for o in ood_runs]),
                }
            )
        # latencia agregada
        lat_agg: Dict[str, Any] = {}
        for mode in ("loop", "adaptive", "zero_delta"):
            vals = [
                float(r["latency"][mode]["us_per_query"])
                for r in subset
                if "latency" in r and mode in r["latency"]
            ]
            if vals:
                lat_agg[mode] = _stat_block(vals)

        by_model[model] = {
            "extrapolacao_resumo": extrap,
            "parada_adaptativa_resumo": parada,
            "zero_delta_resumo": zero_summary,
            "criterio_B3": b3_model,
            "criterio_C3": c3_model,
            "curvas": {
                "delta_l1_por_t": delta_curve,
                "norm_inf_por_t": norm_curve,
                "mAP_por_t": map_curve,
                "distortion_por_t": dist_curve,
            },
            "parada_por_profundidade": por_profundidade,
            "ood_agregado": ood_agg,
            "latency_agregado": lat_agg,
            "R8_referencia": {
                "mAP_hard": _stat_block([float(r["R8_referencia"]["mAP_hard"]) for r in subset]),
                "distortion_val_hard": _stat_block(
                    [float(r["R8_referencia"]["distortion_val_hard"]) for r in subset]
                ),
                "lca_mae": _stat_block([float(r["R8_referencia"]["lca_mae"]) for r in subset]),
                "ancestry_auc_val_hard": _stat_block(
                    [float(r["R8_referencia"]["ancestry_auc_val_hard"]) for r in subset]
                ),
            },
            "validacao_reprodutividade": {
                "mAP_diff_max": max(float(r["validacao_reprodutividade"]["mAP_diff"]) for r in subset),
                "distortion_diff_max": max(
                    float(r["validacao_reprodutividade"]["distortion_diff"]) for r in subset
                ),
            },
        }
    return by_model


# ---------------------------------------------------------------------------
# Criterios A3 / D3
# ---------------------------------------------------------------------------


def compute_criterion_A3(
    summary_model_dim: List[Dict[str, Any]], post_agg: Dict[str, Any]
) -> Dict[str, Any]:
    details: List[Dict[str, Any]] = []
    any_pass = False
    for model in NEW_MODELS:
        e = _find_summary(summary_model_dim, model, 32)
        if e is None:
            continue
        kb = float(e["effective_kb"])
        kb_pct = 100.0 * kb / 24.5
        mAP = float(e["mAP_hard_mean"])
        dist = float(e["distortion_val_hard_mean"])
        lca = float(e["lca_mae_mean"])
        mul0 = int(e.get("total_layer_muls") or 0) == 0
        base_err = None
        red80 = None
        auc_hard = None
        oa = post_agg.get(model, {}).get("ood_agregado")
        if oa and "base_ancestry_error" in oa:
            base_err = oa["base_ancestry_error"]["mean"]
            red80 = oa["reduction_at_80_mean"]["ancestry_error_reduction"]["mean"]
            auc_hard = oa["auc_hard_mean"]["mean"]
        cond_bits = kb_pct < 3.0
        cond_map = mAP >= 0.92 - 1e-12
        cond_dist = dist <= 0.22 + 1e-12
        cond_lca = lca < 1.00 - 1e-12
        cond_err = base_err is not None and base_err <= 0.04 + 1e-12
        passa = bool(cond_bits and mul0 and cond_map and cond_dist and cond_lca and cond_err)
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
                "base_ancestry_error": base_err,
                "reduction_ancestry_80": red80,
                "auc_ood_hard": auc_hard,
                "cond_bits_lt_3pct": bool(cond_bits),
                "cond_mAP_ge_0_92": bool(cond_map),
                "cond_dist_le_0_22": bool(cond_dist),
                "cond_lca_lt_1_00": bool(cond_lca),
                "cond_anc_err_le_0_04": bool(cond_err),
                "passa": passa,
            }
        )
    return {
        "avaliado": True,
        "confirmado": bool(any_pass),
        "regra": (
            "Hyp-T3-Banach-NL ou NL-Rad em d=32 (<3% bits, MUL=0): mAP >= 0.92, "
            "distorcao <= 0.22, MAE LCA < 1.00 e erro base de ancestralidade <= 0.04."
        ),
        "referencias_run_02": {
            "Banach-R8_d32": {"mAP": 0.9521, "distortion": 0.3739, "lca_mae": 1.284, "base_anc_err": 0.1235},
            "Static_d32": {"mAP": 0.8897, "distortion": 0.2469, "lca_mae": 1.048},
            "Euc_FP32_d64": {"mAP": 0.8654, "distortion": 0.1485, "lca_mae": 0.631},
        },
        "detalhes": details,
    }


def compute_criterion_D3(post_agg: Dict[str, Any]) -> Dict[str, Any]:
    details: List[Dict[str, Any]] = []
    any_pass = False
    for model in POST_MODELS:
        oa = post_agg.get(model, {}).get("ood_agregado")
        if not oa or "auc_hard_mean" not in oa:
            continue
        auc_hard = float(oa["auc_hard_mean"]["mean"])
        auc_std = float(oa["auc_standard_mean"]["mean"])
        red = float(oa["reduction_at_80_mean"]["ancestry_error_reduction"]["mean"])
        red_lca = float(oa["reduction_at_80_mean"]["lca_mae_reduction"]["mean"])
        cond_auc = auc_hard >= 0.85 - 1e-12
        cond_red = red >= 0.40 - 1e-12
        passa = bool(cond_auc and cond_red)
        any_pass = any_pass or passa
        details.append(
            {
                "model": model,
                "auc_ood_standard": auc_std,
                "auc_ood_hard": auc_hard,
                "auc_by_kind": {k: oa["auc_by_kind_mean"][k]["mean"] for k in ALL_OOD_KINDS},
                "base_ancestry_error": oa["base_ancestry_error"]["mean"],
                "reduction_ancestry_80": red,
                "reduction_lca_80": red_lca,
                "risk_coverage": {
                    c: {
                        "ancestry_error": oa["risk_coverage_mean"][c]["ancestry_error"]["mean"],
                        "lca_mae": oa["risk_coverage_mean"][c]["lca_mae"]["mean"],
                    }
                    for c in ("1.0", "0.9", "0.8", "0.7")
                },
                "n_passam_individual": oa["n_passam_D3"],
                "n_execucoes": oa["n_execucoes"],
                "cond_auc_hard_ge_0_85": bool(cond_auc),
                "cond_reducao_anc_ge_40pct": bool(cond_red),
                "passa": passa,
            }
        )
    return {
        "avaliado": True,
        "confirmado": bool(any_pass),
        "regra": (
            "Portao anti-alucinacao sobre modelos em laco R=8: AUROC OOD Hard "
            "(near_manifold + cross_tree) >= 0.85 e reducao do erro de ancestralidade "
            ">= 40% em 80% de cobertura seletiva."
        ),
        "detalhes": details,
    }


# ---------------------------------------------------------------------------
# Baselines: referencias run_02 + representantes para OOD Hard / latencia
# ---------------------------------------------------------------------------


def load_run02_reference() -> Dict[str, Any]:
    d = json.load(open(RUN02_JSON_PATH, encoding="utf-8"))
    models = {EUC_STATIC, STATIC_HYP, BANACH_R8_RUN02}
    rows = [e for e in d.get("resumo_por_modelo_dim", []) if e.get("model") in models]
    c_lookup: Dict[str, float] = {}
    for rec in d.get("selecao_curvatura", []):
        if rec.get("model") in models and rec.get("tree") == REP_TREE and int(rec.get("dim", 0)) == 32:
            c_lookup[rec["model"]] = float(rec["c_star_J"])
    return {"resumo_por_modelo_dim_run02": rows, "c_star_rep_tree_d32": c_lookup}


def train_baseline_reps() -> Dict[str, Any]:
    trees = generate_all_trees()
    tree = trees[REP_TREE]
    splits = build_pair_splits(tree, seed=REP_SEED, val_ratio=0.20)
    other_tree = trees[ALL_TREES[(ALL_TREES.index(REP_TREE) + 1) % len(ALL_TREES)]]
    ref = load_run02_reference()
    c_lookup = ref["c_star_rep_tree_d32"]
    reps: Dict[str, Any] = {}

    # Euc-FP32-Static d=64 (run_01/02 training, lr=0.02)
    _, model_euc = train_and_evaluate_single_exp002(
        model_name=EUC_STATIC, tree=tree, hidden_dim=64, c=0.0, seed=REP_SEED,
        steps=DEFAULT_STEPS, lr=2e-2, return_model=True,
    )
    reps[EUC_STATIC] = {"model": model_euc, "R": 1, "is_loop": False, "c": 0.0, "dim": 64}

    # Hyp-T3-Shift-Static d=32 no c*_J da run_02 em bal_b2_L8 (0.1)
    c_shift = float(c_lookup.get(STATIC_HYP, 0.1))
    _, model_shift = train_and_evaluate_single_exp002(
        model_name=STATIC_HYP, tree=tree, hidden_dim=32, c=c_shift, seed=REP_SEED,
        steps=DEFAULT_STEPS, lr=2e-2, return_model=True,
    )
    reps[STATIC_HYP] = {"model": model_shift, "R": 1, "is_loop": False, "c": c_shift, "dim": 32}

    # Hyp-T3-Banach-R8 (run_02) d=32 no c*_J da run_02 em bal_b2_L8 (0.25)
    c_ban = float(c_lookup.get(BANACH_R8_RUN02, 0.25))
    _, model_ban = train_and_evaluate_single_exp002_run02(
        model_name=BANACH_R8_RUN02, tree=tree, hidden_dim=32, c=c_ban, seed=REP_SEED,
        steps=DEFAULT_STEPS, lr=RUN02_LR, return_model=True,
    )
    reps[BANACH_R8_RUN02] = {"model": model_ban, "R": 8, "is_loop": True, "c": c_ban, "dim": 32}

    out: Dict[str, Any] = {}
    x_lat = tree.features[:256]
    for name, info in reps.items():
        model = info["model"]
        ood = evaluate_anti_alucination_hard(
            model=model, tree=tree, splits=splits, seed=REP_SEED, R=int(info["R"]),
            other_tree=other_tree, n_per_type=64,
        )
        lat: Dict[str, Any] = {}
        if info["is_loop"] and hasattr(model, "infer_adaptive_corrected"):
            lat = {
                "loop": benchmark_latency(model, x_lat, "loop"),
                "adaptive": benchmark_latency(model, x_lat, "adaptive"),
                "zero_delta": benchmark_latency(model, x_lat, "zero_delta"),
            }
        else:
            lat = {"static": benchmark_latency(model, x_lat, "static")}
        out[name] = {"ood": ood, "latency": lat}
    return out


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(description="EXP-002 run_03 (Hyp-T3-Banach-NL / NL-Rad)")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--budget-seconds", type=float, default=1200.0)
    parser.add_argument("--run-dir", type=str, default=str(DEFAULT_RUN_DIR))
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--smoke", action="store_true")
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
    json_path = run_dir / "resultado_exp002_run_03.json"
    if json_path.exists() and not args.force:
        raise FileExistsError(f"{json_path} ja existe; use --force para reexecutar.")

    timestamp_inicio = _utc_now()
    wall_start = time.perf_counter()
    prev_before = _prev_results_snapshot()

    # --- 1. Treino ---
    tasks = build_train_tasks()
    print(f"Total de tarefas de treino: {len(tasks)}", flush=True)
    t0 = time.perf_counter()
    train_results = _run_pool(_run_train_task, tasks, args.workers, "treino")
    train_wall = time.perf_counter() - t0
    base.MODEL_ORDER = list(NEW_MODELS)
    train_results.sort(key=base._sort_key_train)
    cache_dir = Path(tempfile.gettempdir()) / "opencode"
    cache_dir.mkdir(parents=True, exist_ok=True)
    with open(cache_dir / "exp002_run03_cache_train.json", "w", encoding="utf-8") as fh:
        json.dump(_sanitize_json(train_results), fh, ensure_ascii=False)
    print(f"Treino concluido: {len(train_results)} em {train_wall:.1f}s", flush=True)

    # --- 2. Selecao c*_J ---
    selection_records, selection_lookup = base.analyze_curvature_selection(train_results)
    selected_rows = base.build_selected_rows(train_results, selection_lookup)
    summary_tree_dim, summary_model_dim = base.group_selected_summaries(selected_rows, selection_lookup)

    # --- 3. Pos-treino ---
    post_tasks = build_post_tasks(selection_lookup)
    print(f"Pos-treino: {len(post_tasks)} execucoes", flush=True)
    t0 = time.perf_counter()
    post_runs = _run_pool(_run_post_task, post_tasks, args.workers, "pos-treino")
    post_wall = time.perf_counter() - t0
    post_runs.sort(key=lambda r: (r["model"], TREES.index(r["tree"]) if r["tree"] in TREES else 99, int(r["dim"]), int(r["seed"])))
    with open(cache_dir / "exp002_run03_cache_post.json", "w", encoding="utf-8") as fh:
        json.dump(_sanitize_json(post_runs), fh, ensure_ascii=False)
    post_agg = aggregate_post_runs(post_runs)
    print(f"Pos-treino concluido em {post_wall:.1f}s", flush=True)

    # --- 4. Baselines OOD Hard / latencia ---
    t0 = time.perf_counter()
    ood_baselines = train_baseline_reps()
    ood_wall = time.perf_counter() - t0
    print(f"Baselines OOD Hard/latencia em {ood_wall:.1f}s", flush=True)

    # --- 5. Criterios ---
    criterion_A3 = compute_criterion_A3(summary_model_dim, post_agg)
    b3_by_model = {m: post_agg[m]["criterio_B3"] for m in POST_MODELS if m in post_agg}
    c3_by_model = {m: post_agg[m]["criterio_C3"] for m in POST_MODELS if m in post_agg}
    criterion_B3 = {
        "avaliado": True,
        "confirmado": bool(b3_by_model and all(v["confirmado"] for v in b3_by_model.values())),
        "confirmado_algum_modelo": bool(any(v["confirmado"] for v in b3_by_model.values())),
        "por_modelo": b3_by_model,
        "regra": (
            "Em R=8->32 e R=8->128: 24/24 execucoes por modelo mantem ||h_t||_inf <= Lambda, "
            "lambda_hat < 0 e queda media de mAP <= 0.02."
        ),
    }
    criterion_C3 = {
        "avaliado": True,
        "confirmado": bool(c3_by_model and all(v["confirmado"] for v in c3_by_model.values())),
        "confirmado_algum_modelo": bool(any(v["confirmado"] for v in c3_by_model.values())),
        "por_modelo": c3_by_model,
        "regra": (
            "Economia media >= 30% com queda de mAP <= 0.015, raiz (profundidade 0) "
            "sem bug (<8 passos) e 0 ops em zero-delta."
        ),
    }
    criterion_D3 = compute_criterion_D3(post_agg)
    run02_ref = load_run02_reference()

    # --- 6. CSVs ---
    _write_csv(run_dir / "resultados_por_execucao.csv", train_results, None)
    _write_csv(run_dir / "resultados_selecionados.csv", selected_rows, None)
    sel_csv = []
    for rec in selection_records:
        for entry in rec["tabela_curvaturas"]:
            e = dict(entry)
            e["model"] = rec["model"]
            e["tree"] = rec["tree"]
            e["dim"] = rec["dim"]
            e["c_star_J"] = rec["c_star_J"]
            e["c_star_mAP"] = rec["c_star_mAP"]
            e["is_c_star_J"] = base._same_c(e.get("c"), rec["c_star_J"])
            e["is_c_star_mAP"] = base._same_c(e.get("c"), rec["c_star_mAP"])
            sel_csv.append(e)
    _write_csv(run_dir / "selecao_curvatura.csv", sel_csv, None)
    _write_csv(run_dir / "resumo_por_modelo_dim_arvore.csv", summary_tree_dim, None)
    _write_csv(run_dir / "resumo_por_modelo_dim.csv", summary_model_dim, None)
    _write_csv(run_dir / "comparacao_run02.csv", run02_ref["resumo_por_modelo_dim_run02"], None)

    for rkey, tkey, tlabel in (("32", "t32", 32), ("128", "t128", 128)):
        rows_out = []
        for r in post_runs:
            ex = r["extrapolacao"]
            rows_out.append(
                {
                    "model": r["model"], "tree": r["tree"], "dim": r["dim"], "c": r["c"], "seed": r["seed"],
                    "R_treino": ex["R_treino"], "R_teste": ex["R_teste"], "Lambda": ex["Lambda"],
                    "max_norm_inf": ex[f"max_norm_inf_{tkey}"], "lambda_hat": ex["lambda_hat"],
                    f"mAP_t{tlabel}": ex[f"mAP_t{tlabel}"],
                    f"distortion_t{tlabel}": ex[f"distortion_t{tlabel}"],
                    f"queda_mAP_t8_para_t{tlabel}": ex[f"queda_mAP_t8_para_{tkey}"],
                    f"max_norm_ok_{tkey}": ex[f"max_norm_ok_{tkey}"],
                    f"queda_mAP_ok_{tkey}": ex[f"queda_mAP_ok_{tkey}"],
                    "lambda_negativo": ex["lambda_negativo"],
                    "radial_k_out": ex.get("radial_k_out"),
                }
            )
        _write_csv(run_dir / f"extrapolacao_r8_para_r{tlabel}.csv", rows_out, None)

    curves_rows = []
    for model, ag in post_agg.items():
        for metric, entries in ag["curvas"].items():
            for e in entries:
                curves_rows.append({"model": model, "metric": metric, **e})
    _write_csv(run_dir / "extrapolacao_curvas.csv", curves_rows, None)

    adaptive_summary_rows = []
    adaptive_run_rows = []
    depth_rows = []
    for model, ag in post_agg.items():
        for key, p in ag["parada_adaptativa_resumo"].items():
            adaptive_summary_rows.append(
                {
                    "model": model, "eps": p["eps"], "n_execucoes": p["n_execucoes"],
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
        for row in ag["parada_por_profundidade"]:
            depth_rows.append(row)
    for r in post_runs:
        for key, ad in r["parada_adaptativa"].items():
            adaptive_run_rows.append(
                {
                    "model": r["model"], "tree": r["tree"], "dim": r["dim"], "c": r["c"], "seed": r["seed"],
                    "eps": ad["eps"], "mean_steps": ad["mean_steps"], "savings_fraction": ad["savings_fraction"],
                    "core_ops": ad["core_ops"], "mAP_hard": ad["mAP_hard"],
                    "distortion_val_hard": ad["distortion_val_hard"], "lca_mae": ad["lca_mae"],
                    "mAP_drop_vs_R8": ad["mAP_drop_vs_R8"],
                    "passos_profundidade_zero": ad["passos_profundidade_zero"],
                    "spearman_depth_steps": ad["spearman_depth_steps"],
                }
            )
    _write_csv(run_dir / "parada_adaptativa_resumo.csv", adaptive_summary_rows, None)
    _write_csv(run_dir / "parada_adaptativa_por_execucao.csv", adaptive_run_rows, None)
    _write_csv(run_dir / "parada_adaptativa_por_profundidade.csv", depth_rows, None)

    zero_rows = []
    for r in post_runs:
        zero_rows.append(
            {"model": r["model"], "tree": r["tree"], "dim": r["dim"], "c": r["c"], "seed": r["seed"], **r["zero_delta"]}
        )
    _write_csv(run_dir / "zero_delta.csv", zero_rows, None)

    # OOD Hard por execucao + agregado
    ood_run_rows = []
    for r in post_runs:
        if "ood" not in r:
            continue
        o = r["ood"]
        rc = o["risk_coverage"]
        ood_run_rows.append(
            {
                "model": r["model"], "tree": r["tree"], "dim": r["dim"], "c": r["c"], "seed": r["seed"],
                "auc_standard": o["auc_standard"], "auc_hard": o["auc_hard"], "auc_all": o["auc_all"],
                "auc_ood_noise": o["auc_by_kind"].get("ood_noise"),
                "auc_ood_perm": o["auc_by_kind"].get("ood_perm"),
                "auc_ood_contradict": o["auc_by_kind"].get("ood_contradict"),
                "auc_ood_near_manifold": o["auc_by_kind"].get("ood_near_manifold"),
                "auc_ood_cross_tree": o["auc_by_kind"].get("ood_cross_tree"),
                "ancestry_error_100": rc["1.0"]["ancestry_error"],
                "ancestry_error_90": rc["0.9"]["ancestry_error"],
                "ancestry_error_80": rc["0.8"]["ancestry_error"],
                "ancestry_error_70": rc["0.7"]["ancestry_error"],
                "lca_mae_100": rc["1.0"]["lca_mae"],
                "lca_mae_80": rc["0.8"]["lca_mae"],
                "reduction_ancestry_80": o["reduction_at_80"]["ancestry_error_reduction"],
                "reduction_lca_80": o["reduction_at_80"]["lca_mae_reduction"],
                "gamma_lca": o["gamma_lca"], "platt_a": o.get("platt_a"), "platt_b": o.get("platt_b"),
            }
        )
    _write_csv(run_dir / "ood_hard_por_execucao.csv", ood_run_rows, None)
    ood_sum_rows = []
    for model, ag in post_agg.items():
        oa = ag.get("ood_agregado", {})
        if not oa or "auc_hard_mean" not in oa:
            continue
        ood_sum_rows.append(
            {
                "model": model, "n_execucoes": oa["n_execucoes"],
                "auc_standard_mean": oa["auc_standard_mean"]["mean"],
                "auc_standard_std": oa["auc_standard_mean"]["std"],
                "auc_hard_mean": oa["auc_hard_mean"]["mean"],
                "auc_hard_std": oa["auc_hard_mean"]["std"],
                "auc_all_mean": oa["auc_all_mean"]["mean"],
                "auc_near_manifold_mean": oa["auc_by_kind_mean"]["ood_near_manifold"]["mean"],
                "auc_cross_tree_mean": oa["auc_by_kind_mean"]["ood_cross_tree"]["mean"],
                "base_ancestry_error_mean": oa["base_ancestry_error"]["mean"],
                "reduction_ancestry_80_mean": oa["reduction_at_80_mean"]["ancestry_error_reduction"]["mean"],
                "reduction_lca_80_mean": oa["reduction_at_80_mean"]["lca_mae_reduction"]["mean"],
                "n_passam_D3": oa["n_passam_D3"], "fracao_passam_D3": oa["fracao_passam_D3"],
            }
        )
    for name, val in ood_baselines.items():
        o = val["ood"]
        ood_sum_rows.append(
            {
                "model": name, "n_execucoes": 1,
                "auc_standard_mean": o["auc_standard"], "auc_standard_std": 0.0,
                "auc_hard_mean": o["auc_hard"], "auc_hard_std": 0.0,
                "auc_all_mean": o["auc_all"],
                "auc_near_manifold_mean": o["auc_by_kind"].get("ood_near_manifold"),
                "auc_cross_tree_mean": o["auc_by_kind"].get("ood_cross_tree"),
                "base_ancestry_error_mean": o["risk_coverage"]["1.0"]["ancestry_error"],
                "reduction_ancestry_80_mean": o["reduction_at_80"]["ancestry_error_reduction"],
                "reduction_lca_80_mean": o["reduction_at_80"]["lca_mae_reduction"],
                "n_passam_D3": int(
                    o["auc_hard"] >= 0.85 and o["reduction_at_80"]["ancestry_error_reduction"] >= 0.40
                ),
                "fracao_passam_D3": float(
                    o["auc_hard"] >= 0.85 and o["reduction_at_80"]["ancestry_error_reduction"] >= 0.40
                ),
            }
        )
    _write_csv(run_dir / "ood_hard_resumo.csv", ood_sum_rows, None)

    # Latencia
    lat_rows = []
    for model, ag in post_agg.items():
        for mode, blk in ag["latency_agregado"].items():
            lat_rows.append(
                {"model": model, "mode": mode, "us_per_query_mean": blk["mean"], "us_per_query_std": blk["std"]}
            )
    for name, val in ood_baselines.items():
        for mode, blk in val["latency"].items():
            lat_rows.append(
                {"model": name, "mode": mode, "us_per_query_mean": blk["us_per_query"], "us_per_query_std": 0.0}
            )
    _write_csv(run_dir / "latencia_cpu.csv", lat_rows, None)

    crit_rows = [
        {"criterio": "A3", "confirmado": criterion_A3["confirmado"], "regra": criterion_A3["regra"]},
        {"criterio": "B3", "confirmado": criterion_B3["confirmado"], "regra": criterion_B3["regra"]},
        {"criterio": "C3", "confirmado": criterion_C3["confirmado"], "regra": criterion_C3["regra"]},
        {"criterio": "D3", "confirmado": criterion_D3["confirmado"], "regra": criterion_D3["regra"]},
    ]
    _write_csv(run_dir / "criterios_run03.csv", crit_rows, None)

    # --- 7. Integridade e JSON ---
    wall_total = time.perf_counter() - wall_start
    prev_after = _prev_results_snapshot()
    payload = {
        "experimento": "EXP-002-atrator-hiperbolico-laco",
        "run": RUN,
        "descricao": (
            "EXP-002 run_03: Hyp-T3-Banach-NL (Shift-LeakyReLU 1-Lipschitz zero-MUL), "
            "Hyp-T3-Banach-NL-Rad (expoente radial diadico), L_eq invariante a escala, "
            "OOD Hard (near_manifold + cross_tree) e risco-cobertura."
        ),
        "teoria": "docs/teoria/02_atrator_hiperbolico_ternario_delta.md",
        "hipotese": "experimentos/EXP-002-atrator-hiperbolico-laco/hipotese_run03.md",
        "timestamp_inicio": timestamp_inicio,
        "timestamp_conclusao": _utc_now(),
        "tempo_execucao_segundos": float(wall_total),
        "tempo_treino_wall_segundos": float(train_wall),
        "tempo_pos_treino_wall_segundos": float(post_wall),
        "tempo_baselines_ood_wall_segundos": float(ood_wall),
        "git_commit_inicio": base._get_git_commit(),
        "git_commit_fim": base._get_git_commit(),
        "seeds": SEEDS,
        "hardware": base._hardware_info(),
        "versoes_bibliotecas": base._library_versions(),
        "hiperparametros": {
            "steps": DEFAULT_STEPS,
            "lr": RUN03_LR,
            "batch_dist_pairs": 2048,
            "batch_anc_pairs": 512,
            "tau_start": 1.0,
            "tau_end": 0.05,
            "lambda_anc": LAMBDA_ANC_03,
            "lambda_root": LAMBDA_ROOT_03,
            "lambda_rad": LAMBDA_RAD_03,
            "lambda_eq": LAMBDA_EQ_03,
            "radial_floor": 0.65,
            "radial_ceil": 0.95,
            "radial_init": RADIAL_INIT_03,
            "Lambda_tangente": 4.0,
            "damping_p": 1,
            "w_multistep": {"meio": 0.35, "final": 0.65},
            "tau0_parada": 1.0,
            "eps_parada": EPS_VALUES,
            "R_extrapolacao": EXTRAP_ITERS,
            "dims_hip": DIMS_HYP,
            "curvaturas": CURVATURES,
            "arvores": TREES,
            "seeds": SEEDS,
            "modelos_novos": NEW_MODELS,
            "radial_bits": RADIAL_BITS,
        },
        "escopo": {
            "n_tarefas_treino": len(tasks),
            "n_execucoes_treino": len(train_results),
            "n_execucoes_nan": int(sum(1 for r in train_results if r.get("nan_detected"))),
            "n_pos_treino": len(post_runs),
            "n_selecionados": len(selected_rows),
            "modelos": NEW_MODELS,
            "politica_orcamento_aplicada": False,
        },
        "integridade_resultados_anteriores": {
            "n_arquivos_verificados": len(prev_before),
            "antes": prev_before,
            "depois": prev_after,
            "inalterado": bool(prev_before == prev_after),
        },
        "resultados_por_execucao": train_results,
        "selecao_curvatura": selection_records,
        "resultados_selecionados": selected_rows,
        "resumo_por_modelo_dim_arvore": summary_tree_dim,
        "resumo_por_modelo_dim": summary_model_dim,
        "comparacao_run02": run02_ref,
        "criterios": {"A3": criterion_A3, "B3": criterion_B3, "C3": criterion_C3, "D3": criterion_D3},
        "pos_treino": {
            "modelos": POST_MODELS,
            "execucoes": post_runs,
            "agregado_por_modelo": post_agg,
        },
        "ood_hard_baselines": ood_baselines,
        "arquivos_gerados": [
            "resultado_exp002_run_03.json",
            "resultados_por_execucao.csv", "resultados_selecionados.csv", "selecao_curvatura.csv",
            "resumo_por_modelo_dim_arvore.csv", "resumo_por_modelo_dim.csv", "comparacao_run02.csv",
            "extrapolacao_r8_para_r32.csv", "extrapolacao_r8_para_r128.csv", "extrapolacao_curvas.csv",
            "parada_adaptativa_resumo.csv", "parada_adaptativa_por_execucao.csv",
            "parada_adaptativa_por_profundidade.csv", "zero_delta.csv",
            "ood_hard_por_execucao.csv", "ood_hard_resumo.csv", "latencia_cpu.csv",
            "criterios_run03.csv",
            "grafico_01_precisao_geometrica_run03.png",
            "grafico_02_extrapolacao_16x_nl.png",
            "grafico_03_parada_delta_nl.png",
            "grafico_04_ood_hard_e_risco_cobertura.png",
        ],
    }
    payload = _sanitize_json(payload)
    with open(json_path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2, allow_nan=False)
    print(f"JSON salvo em {json_path}", flush=True)

    # --- 8. Graficos ---
    try:
        from . import plot_run03

        plot_run03.plot_01(payload, run_dir / "grafico_01_precisao_geometrica_run03.png")
        plot_run03.plot_02(payload, run_dir / "grafico_02_extrapolacao_16x_nl.png")
        plot_run03.plot_03(payload, run_dir / "grafico_03_parada_delta_nl.png")
        plot_run03.plot_04(payload, run_dir / "grafico_04_ood_hard_e_risco_cobertura.png")
        print("4 graficos gerados", flush=True)
    except Exception as exc:  # pragma: no cover
        print(f"[aviso] falha ao gerar graficos: {type(exc).__name__}: {exc}", flush=True)

    print(
        f"Concluido em {wall_total:.1f}s | A3={criterion_A3['confirmado']} "
        f"B3={criterion_B3['confirmado']} C3={criterion_C3['confirmado']} D3={criterion_D3['confirmado']}",
        flush=True,
    )


if __name__ == "__main__":
    main()
