"""Orquestrador da rodada run_05 do EXP-002 (SparseBanach-IsoCSD).

Grade:
  - 192 treinos novos: Hyp-T3-SparseBanach5-IsoCSD-R8 e
    Hyp-T3-SparseBanach7-IsoCSD-R8 x 4 arvores x dims {16,32} x 4
    curvaturas {0.05,0.1,0.25,0.5} x 3 seeds [42,137,2026].
  - 48 treinos de controle justo: Hyp-T3-Shift-Static-v5 (d=32) x 4 arvores
    x 4 curvaturas x 3 seeds, sob a mesma perda/otimizador/amostragem v5.
  - 60 pos-treinos em c*_J: 24 por modelo novo + 12 Static-v5:
    extrapolacao R=8->32->128, parada adaptativa (tau0=1.0), zero-delta,
    OOD Padrao/Hard/UltraHard + risco-cobertura relacional, latencia CPU
    e contagem efetiva de ADDs/SUBs e SHIFTs.
  - Baselines comparativos: JSONs imutaveis de run_02/run_03/run_04
    (incluindo ops/latencia/OOD UltraHard dos representantes da run_04).

Uso:
    python -m src.run_experiment_exp002_run05 --workers 8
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
from typing import Any, Dict, List, Optional

import numpy as np
import torch

from .exp001_bridge import build_pair_splits, generate_all_trees
from .layers_run04 import HypT3SparseBanachModel
from .layers_run05 import (
    S5,
    S7,
    STATIC_V5,
    HypT3SparseBanachIsoCSDModel,
    audit_isocsd_ops_and_memory,
)
from .ood_ultrahard_run04 import (
    ALL_OOD_KINDS,
    evaluate_anti_alucination_ultrahard,
)
from .post_run05 import post_training_evaluate_run05
from .run_experiment_exp002 import (
    _find_summary,
    _sanitize_json,
    _run_pool,
    _utc_now,
    _write_csv,
)
from .run_experiment_exp002_run02 import benchmark_latency
from .run_experiment_exp002_run04 import _aggregate_ood, _aggregate_ops, _stat_block
from .train_exp002 import configure_deterministic_torch
from .train_run02 import RUN02_EPS_STOP
from .train_run05 import (
    LAMBDA_ANC_05,
    LAMBDA_DIST_05,
    LAMBDA_EQ_05,
    LAMBDA_GROMOV_05,
    LAMBDA_RAD_05,
    LAMBDA_ROOT_05,
    RUN05_LR,
    RUN05_MODELS as NEW_MODELS,
    train_and_evaluate_single_run05,
)
import src.run_experiment_exp002 as base

RUN = "run_05"
SEEDS = [42, 137, 2026]
TREES = ["bal_b2_L8", "bal_b3_L6", "bal_b4_L5", "irregular_n600"]
ALL_TREES = ["bal_b2_L8", "bal_b3_L6", "bal_b4_L5", "irregular_n600"]
DIMS_HYP = [16, 32]
CURVATURES = [0.05, 0.1, 0.25, 0.5]
ALL_MODELS = list(NEW_MODELS) + [STATIC_V5]
POST_MODELS = list(NEW_MODELS) + [STATIC_V5]
EUC_STATIC = "Euc-FP32-Static"
STATIC_RUN02 = "Hyp-T3-Shift-Static"
BANACH_RUN02 = "Hyp-T3-Banach-R8"
NLRAD_RUN03 = "Hyp-T3-Banach-NL-Rad-R8"
R04_S7 = "Hyp-T3-SparseBanach7-Sat-CSD-R8"
EPS_VALUES = list(RUN02_EPS_STOP)
EXTRAP_ITERS = 128
DEFAULT_STEPS = 400
REP_TREE = "bal_b2_L8"
STATIC_DIM = 32

EXP_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = EXP_DIR.parents[1]
EXP001_DIR = REPO_ROOT / "experimentos" / "EXP-001-tropical-ternario-hiperbolico"
DEFAULT_RUN_DIR = EXP_DIR / "resultados" / RUN
RUN02_JSON_PATH = EXP_DIR / "resultados" / "run_02" / "resultado_exp002_run_02.json"
RUN03_JSON_PATH = EXP_DIR / "resultados" / "run_03" / "resultado_exp002_run_03.json"
RUN04_JSON_PATH = EXP_DIR / "resultados" / "run_04" / "resultado_exp002_run_04.json"


# ---------------------------------------------------------------------------
# Snapshot de resultados anteriores
# ---------------------------------------------------------------------------


def _sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def _prev_results_snapshot() -> Dict[str, str]:
    out: Dict[str, str] = {}
    roots = [EXP001_DIR / "resultados", EXP_DIR / "resultados"]
    for root in roots:
        if not root.exists():
            continue
        for p in sorted(root.rglob("*")):
            if not p.is_file() or "__pycache__" in p.parts:
                continue
            rel = p.relative_to(REPO_ROOT).as_posix()
            if "/resultados/run_05/" in rel or rel.endswith("/resultados/run_05"):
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
    for tree in TREES:
        for c in CURVATURES:
            for seed in SEEDS:
                tasks.append(
                    {"model": STATIC_V5, "tree": tree, "dim": STATIC_DIM, "c": float(c), "seed": int(seed)}
                )
    return tasks


def _run_train_task(cfg: Dict[str, Any]) -> Dict[str, Any]:
    configure_deterministic_torch()
    from .exp001_bridge import generate_all_trees as _gen

    tree = _gen()[cfg["tree"]]
    row = train_and_evaluate_single_run05(
        model_name=cfg["model"],
        tree=tree,
        hidden_dim=int(cfg["dim"]),
        c=float(cfg["c"]),
        seed=int(cfg["seed"]),
        steps=DEFAULT_STEPS,
        lr=RUN05_LR,
        lambda_dist=LAMBDA_DIST_05,
        lambda_anc=LAMBDA_ANC_05,
        lambda_root=LAMBDA_ROOT_05,
        lambda_rad=LAMBDA_RAD_05,
        lambda_eq=LAMBDA_EQ_05,
        lambda_gromov=LAMBDA_GROMOV_05,
    )
    row["origem"] = "treinado_exp002_run_05"
    return row


def _run_post_task(cfg: Dict[str, Any]) -> Dict[str, Any]:
    configure_deterministic_torch()
    from .exp001_bridge import generate_all_trees as _gen

    trees = _gen()
    tree = trees[cfg["tree"]]
    row, model = train_and_evaluate_single_run05(
        model_name=cfg["model"],
        tree=tree,
        hidden_dim=int(cfg["dim"]),
        c=float(cfg["c"]),
        seed=int(cfg["seed"]),
        steps=DEFAULT_STEPS,
        lr=RUN05_LR,
        lambda_dist=LAMBDA_DIST_05,
        lambda_anc=LAMBDA_ANC_05,
        lambda_root=LAMBDA_ROOT_05,
        lambda_rad=LAMBDA_RAD_05,
        lambda_eq=LAMBDA_EQ_05,
        lambda_gromov=LAMBDA_GROMOV_05,
        return_model=True,
    )
    post = post_training_evaluate_run05(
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
    R_eval = int(model.n_iters) if isinstance(model, HypT3SparseBanachIsoCSDModel) else 1
    post["ood"] = evaluate_anti_alucination_ultrahard(
        model=model,
        tree=tree,
        splits=splits,
        seed=int(cfg["seed"]),
        R=R_eval,
        other_tree=other_tree,
        n_per_type=64,
    )
    x_lat = tree.features[:256]
    if isinstance(model, HypT3SparseBanachIsoCSDModel):
        post["latency"] = {
            "loop": benchmark_latency(model, x_lat, "loop"),
            "adaptive": benchmark_latency(model, x_lat, "adaptive"),
            "zero_delta": benchmark_latency(model, x_lat, "zero_delta"),
        }
    else:
        post["latency"] = {"static": benchmark_latency(model, x_lat, "static")}
    return post


def build_post_tasks(selection_lookup: Dict[Any, Dict[str, Any]]) -> List[Dict[str, Any]]:
    tasks: List[Dict[str, Any]] = []
    for model in NEW_MODELS:
        for tree in TREES:
            for dim in DIMS_HYP:
                rec = selection_lookup[(model, tree, int(dim))]
                c_star = rec["c_star_J"]
                for seed in SEEDS:
                    tasks.append(
                        {"model": model, "tree": tree, "dim": int(dim), "c": float(c_star), "seed": int(seed)}
                    )
    for tree in TREES:
        rec = selection_lookup[(STATIC_V5, tree, STATIC_DIM)]
        c_star = rec["c_star_J"]
        for seed in SEEDS:
            tasks.append(
                {"model": STATIC_V5, "tree": tree, "dim": STATIC_DIM, "c": float(c_star), "seed": int(seed)}
            )
    return tasks


# ---------------------------------------------------------------------------
# Agregacao pós-treino (com bloco d32-especifico)
# ---------------------------------------------------------------------------


def _aggregate_parada_entries(entries: List[Dict[str, Any]], n: int) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for eps in EPS_VALUES:
        key = f"{eps:.2f}"
        ents = [e[key] for e in entries]
        steps = [float(e["mean_steps"]) for e in ents]
        savings = [float(e["savings_fraction"]) for e in ents]
        drops = [float(e["mAP_drop_vs_R8"]) for e in ents]
        root = [float(e["passos_profundidade_zero"]) for e in ents]
        spear = [
            float(e["spearman_depth_steps"]) for e in ents
            if e.get("spearman_depth_steps") is not None and math.isfinite(float(e["spearman_depth_steps"]))
        ]
        n_pass = sum(
            1 for e in ents
            if float(e["savings_fraction"]) >= 0.30 - 1e-12
            and float(e["mAP_drop_vs_R8"]) <= 0.015 + 1e-12
        )
        out[key] = {
            "eps": float(eps),
            "n_execucoes": n,
            "mean_steps": _stat_block(steps),
            "savings_fraction": _stat_block(savings),
            "mAP_hard": _stat_block([float(e["mAP_hard"]) for e in ents]),
            "distortion_val_hard": _stat_block([float(e["distortion_val_hard"]) for e in ents]),
            "lca_mae": _stat_block([float(e["lca_mae"]) for e in ents]),
            "mAP_drop_vs_R8": _stat_block(drops),
            "passos_profundidade_zero": _stat_block(root),
            "spearman_depth_steps": _stat_block(spear),
            "n_passam_economia_30_e_perda_0_015": int(n_pass),
            "adds_subs_est_mean": _stat_block(
                [float(e["adds_subs_estimado_por_consulta"]) for e in ents
                 if e.get("adds_subs_estimado_por_consulta") is not None]
            ),
            "shifts_est_mean": _stat_block(
                [float(e["shifts_estimado_por_consulta"]) for e in ents
                 if e.get("shifts_estimado_por_consulta") is not None]
            ),
        }
    return out


def aggregate_post_runs(post_runs: List[Dict[str, Any]]) -> Dict[str, Any]:
    by_model: Dict[str, Any] = {}
    for model in ALL_MODELS:
        subset = [r for r in post_runs if r["model"] == model]
        if not subset:
            continue
        n = len(subset)
        is_loop = bool(subset[0].get("is_loop", True))
        ood_agg = _aggregate_ood([r["ood"] for r in subset if "ood" in r])
        ops_agg = _aggregate_ops([r["ops"] for r in subset if "ops" in r])
        sub32 = [r for r in subset if int(r["dim"]) == 32]
        ops_agg32 = _aggregate_ops([r["ops"] for r in sub32 if "ops" in r]) if sub32 else ops_agg
        lat_agg: Dict[str, Any] = {}
        modes = ("loop", "adaptive", "zero_delta") if is_loop else ("static",)
        for mode in modes:
            vals = [
                float(r["latency"][mode]["us_per_query"])
                for r in subset
                if "latency" in r and mode in r["latency"]
            ]
            if vals:
                lat_agg[mode] = _stat_block(vals)
        r8_stats = {
            "mAP_hard": _stat_block([float(r["R8_referencia"]["mAP_hard"]) for r in subset]),
            "distortion_val_hard": _stat_block([float(r["R8_referencia"]["distortion_val_hard"]) for r in subset]),
            "lca_mae": _stat_block([float(r["R8_referencia"]["lca_mae"]) for r in subset]),
            "ancestry_auc_val_hard": _stat_block(
                [float(r["R8_referencia"]["ancestry_auc_val_hard"]) for r in subset]
            ),
        }
        reprod = {
            "mAP_diff_max": max(float(r["validacao_reprodutividade"]["mAP_diff"]) for r in subset),
            "distortion_diff_max": max(
                float(r["validacao_reprodutividade"]["distortion_diff"]) for r in subset
            ),
        }
        if not is_loop:
            by_model[model] = {
                "is_loop": False,
                "n_execucoes": n,
                "extrapolacao_resumo": None,
                "parada_adaptativa_resumo": {},
                "zero_delta_resumo": {"n_execucoes": n, "not_applicable": True},
                "criterio_B": None,
                "criterio_C": None,
                "curvas": {},
                "parada_por_profundidade": [],
                "ood_agregado": ood_agg,
                "latency_agregado": lat_agg,
                "ops_agregado": ops_agg,
                "ops_agregado_d32": ops_agg32,
                "R8_referencia": r8_stats,
                "validacao_reprodutividade": reprod,
            }
            continue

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
        pass_b = sum(
            1 for e in ex
            if e["max_norm_ok_t32"] and e["max_norm_ok_t128"] and e["lambda_negativo"]
            and e["queda_mAP_ok_t32"] and e["queda_mAP_ok_t128"]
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
        b_model = {
            "confirmado": bool(pass_b == n and n > 0),
            "passam_ambos_horizontes": int(pass_b),
            "n": int(n),
        }
        parada = _aggregate_parada_entries([r["parada_adaptativa"] for r in subset], n)
        parada32 = _aggregate_parada_entries([r["parada_adaptativa"] for r in sub32], len(sub32)) if sub32 else parada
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
        c_model = {
            "confirmado_sem_ops": bool(len(eps_ok) > 0 and zero_ok),
            "eps_savings_drop_ok": eps_sd,
            "eps_elegiveis": eps_ok,
            "raiz_por_eps": raiz_por_eps,
            "raiz_corrigida": bool(len(eps_ok) > 0),
            "zero_delta_ok": zero_ok,
        }
        n_t = len(ex[0]["delta_l1_por_t"])
        delta_curve = [{"t": t + 1, **_stat_block([float(e["delta_l1_por_t"][t]) for e in ex])} for t in range(n_t)]
        norm_curve = [{"t": t + 1, **_stat_block([float(e["norm_inf_por_t"][t]) for e in ex])} for t in range(n_t)]
        ts = ex[0].get("ts", [])
        map_curve = [{"t": int(t), **_stat_block([float(e["mAP_por_t"][i]) for e in ex])} for i, t in enumerate(ts)]
        dist_curve = [{"t": int(t), **_stat_block([float(e["distortion_por_t"][i]) for e in ex])} for i, t in enumerate(ts)]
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
                        "model": model, "eps": float(key), "depth": int(depth),
                        "mean_steps_weighted": float(v["sum"] / v["count"]) if v["count"] else None,
                        "count_total": int(v["count"]),
                    }
                )
        by_model[model] = {
            "is_loop": True,
            "n_execucoes": n,
            "extrapolacao_resumo": extrap,
            "parada_adaptativa_resumo": parada,
            "parada_adaptativa_resumo_d32": parada32,
            "zero_delta_resumo": zero_summary,
            "criterio_B": b_model,
            "criterio_C": c_model,
            "curvas": {
                "delta_l1_por_t": delta_curve,
                "norm_inf_por_t": norm_curve,
                "mAP_por_t": map_curve,
                "distortion_por_t": dist_curve,
            },
            "parada_por_profundidade": por_profundidade,
            "ood_agregado": ood_agg,
            "latency_agregado": lat_agg,
            "ops_agregado": ops_agg,
            "ops_agregado_d32": ops_agg32,
            "R8_referencia": r8_stats,
            "validacao_reprodutividade": reprod,
        }
    return by_model


# ---------------------------------------------------------------------------
# Referencias anteriores (imutaveis) para comparacao e plots
# ---------------------------------------------------------------------------


def load_previous_refs() -> Dict[str, Any]:
    d2 = json.load(open(RUN02_JSON_PATH, encoding="utf-8"))
    d3 = json.load(open(RUN03_JSON_PATH, encoding="utf-8"))
    d4 = json.load(open(RUN04_JSON_PATH, encoding="utf-8"))
    rows02 = [e for e in d2.get("resumo_por_modelo_dim", []) if e.get("model") in (EUC_STATIC, STATIC_RUN02, BANACH_RUN02)]
    rows03 = [e for e in d3.get("resumo_por_modelo_dim", []) if e.get("model") == NLRAD_RUN03]
    rows04 = [e for e in d4.get("resumo_por_modelo_dim", []) if e.get("model") in (R04_S7, STATIC_V5.replace("v5", "v4"))]
    return {
        "resumo_run02": rows02,
        "resumo_run03": rows03,
        "resumo_run04": rows04,
        "baseline_ops_run04": {
            k: v.get("ops") for k, v in d4.get("ood_ultrahard_baselines", {}).items()
        },
    }


# ---------------------------------------------------------------------------
# Criterios A5 / B5 / C5 / D5
# ---------------------------------------------------------------------------


def compute_criterion_A5(summary_model_dim: List[Dict[str, Any]], post_agg: Dict[str, Any]) -> Dict[str, Any]:
    details: List[Dict[str, Any]] = []
    sv = _find_summary(summary_model_dim, STATIC_V5, 32)
    sv_agg = post_agg.get(STATIC_V5, {})
    sv_ood = sv_agg.get("ood_agregado", {})
    sv_ops = sv_agg.get("ops_agregado_d32", sv_agg.get("ops_agregado", {}))
    sv_metrics = {
        "mAP": float(sv["mAP_hard_mean"]) if sv is not None else None,
        "distortion": float(sv["distortion_val_hard_mean"]) if sv is not None else None,
        "base_ancestry_error": (sv_ood.get("base_ancestry_error") or {}).get("mean"),
        "adds_subs_static": sv_ops.get("adds_subs_R8_mean"),
    }
    any_pass = False
    for model in NEW_MODELS:
        e = _find_summary(summary_model_dim, model, 32)
        if e is None:
            continue
        kb = float(e["effective_kb"])
        kb_pct = 100.0 * kb / 24.5
        mAP = float(e["mAP_hard_mean"])
        mAP_std = float(e.get("mAP_hard_std") or 0.0)
        dist = float(e["distortion_val_hard_mean"])
        lca = float(e["lca_mae_mean"])
        mu_zero = int(e.get("total_layer_muls") or 0) == 0
        oa = post_agg.get(model, {}).get("ood_agregado") or {}
        base_err = (oa.get("base_ancestry_error") or {}).get("mean")
        red80 = (oa.get("reduction_at_80_mean") or {}).get("ancestry_error_reduction", {}).get("mean")
        auc_ultra = (oa.get("auc_ultrahard_mean") or {}).get("mean")
        ops32 = post_agg.get(model, {}).get("ops_agregado_d32", {})
        par32 = post_agg.get(model, {}).get("parada_adaptativa_resumo_d32", {})
        add_adapt = ((par32.get("0.10") or {}).get("adds_subs_est_mean") or {}).get("mean")
        if add_adapt is None:
            add_adapt = ops32.get("adds_subs_R8_mean")
        cond_bits = kb_pct < 3.0
        cond_mul = bool(mu_zero)
        cond_map = mAP >= 0.93 - 1e-12
        cond_std = mAP_std <= 0.06 + 1e-12
        cond_dist = dist <= 0.22 + 1e-12
        cond_lca = lca < 0.70 - 1e-12
        cond_err = base_err is not None and float(base_err) <= 0.045 + 1e-12
        pareto: Dict[str, Any] = {"comparavel": False}
        if sv_metrics["mAP"] is not None and sv_metrics["distortion"] is not None and add_adapt is not None:
            tol = 1e-9
            c_map = mAP >= sv_metrics["mAP"] - tol
            c_dist = dist <= sv_metrics["distortion"] + tol
            c_err = (
                base_err is not None and sv_metrics["base_ancestry_error"] is not None
                and float(base_err) <= float(sv_metrics["base_ancestry_error"]) + tol
            )
            c_ops = (
                sv_metrics["adds_subs_static"] is not None
                and float(add_adapt) <= float(sv_metrics["adds_subs_static"]) + tol
            )
            c_strict = any(
                [
                    mAP > sv_metrics["mAP"] + 1e-9,
                    dist < sv_metrics["distortion"] - 1e-9,
                    base_err is not None and sv_metrics["base_ancestry_error"] is not None
                    and float(base_err) < float(sv_metrics["base_ancestry_error"]) - 1e-9,
                    sv_metrics["adds_subs_static"] is not None
                    and float(add_adapt) < float(sv_metrics["adds_subs_static"]) - 1e-9,
                ]
            )
            pareto = {
                "comparavel": True,
                "candidato": {
                    "mAP": mAP, "distortion": dist, "base_ancestry_error": base_err,
                    "adds_subs_adapt_eps010_d32": add_adapt,
                },
                "static_v5": sv_metrics,
                "mAP_nao_pior": bool(c_map),
                "distortion_nao_pior": bool(c_dist),
                "ancestry_nao_pior": bool(c_err),
                "ops_nao_piores": bool(c_ops),
                "estritamente_melhor_em_algo": bool(c_strict),
                "passa_pareto": bool(c_map and c_dist and c_err and c_ops),
            }
        passa = bool(
            cond_bits and cond_mul and cond_map and cond_std and cond_dist and cond_lca
            and cond_err and pareto.get("passa_pareto", False)
        )
        any_pass = any_pass or passa
        details.append(
            {
                "model": model, "dim": 32,
                "effective_kb": kb, "bits_pct_vs_euc64": kb_pct,
                "mul_zero": cond_mul,
                "mAP_hard_mean": mAP, "mAP_hard_std": mAP_std,
                "distortion_val_hard_mean": dist, "lca_mae_mean": lca,
                "base_ancestry_error": base_err,
                "reduction_ancestry_80": red80,
                "auc_ood_ultrahard": auc_ultra,
                "adds_subs_adapt_eps010_d32": add_adapt,
                "cond_bits_lt_3pct": bool(cond_bits),
                "cond_mul_zero": bool(cond_mul),
                "cond_mAP_ge_0_93": bool(cond_map),
                "cond_mAP_std_le_0_06": bool(cond_std),
                "cond_dist_le_0_22": bool(cond_dist),
                "cond_lca_lt_0_70": bool(cond_lca),
                "cond_base_err_le_0_045": bool(cond_err),
                "pareto_vs_static_v5": pareto,
                "passa": passa,
            }
        )
    return {
        "avaliado": True,
        "confirmado": bool(any_pass),
        "regra": (
            "Modelo SparseBanach-IsoCSD em d=32 (<3.0% bits, MUL=0): mAP >= 0.93 com "
            "std <= 0.06, distorcao <= 0.22, MAE LCA < 0.70, erro base de "
            "ancestralidade <= 0.045 e Pareto >= Static-v5 em (mAP, distorcao, "
            "ancestralidade, ops efetivas adaptativas d32 eps=0.10)."
        ),
        "controle_static_v5": sv_metrics,
        "detalhes": details,
    }


def compute_criterion_B5(post_agg: Dict[str, Any]) -> Dict[str, Any]:
    by_model = {
        m: post_agg[m]["criterio_B"]
        for m in NEW_MODELS
        if m in post_agg and post_agg[m].get("criterio_B") is not None
    }
    return {
        "avaliado": True,
        "confirmado": bool(by_model and all(v["confirmado"] for v in by_model.values())),
        "confirmado_algum_modelo": bool(any(v["confirmado"] for v in by_model.values())),
        "por_modelo": by_model,
        "regra": (
            "Em R=8->32 e R=8->128: 24/24 execucoes por modelo novo mantem "
            "||h_t||_inf <= Lambda, lambda_hat < 0 e queda media de mAP <= 0.02."
        ),
    }


def compute_criterion_C5(post_agg: Dict[str, Any], previous_refs: Dict[str, Any]) -> Dict[str, Any]:
    sv_ops = post_agg.get(STATIC_V5, {}).get("ops_agregado_d32", {})
    static_v5_adds = sv_ops.get("adds_subs_R8_mean")
    static_run02_adds = None
    try:
        static_run02_adds = previous_refs["baseline_ops_run04"][STATIC_RUN02]["adds_subs_R8"]
    except Exception:
        pass
    por_modelo: Dict[str, Any] = {}
    for model in NEW_MODELS:
        agg = post_agg.get(model, {})
        c = agg.get("criterio_C") or {}
        ops = agg.get("ops_agregado_d32", {})
        par32 = agg.get("parada_adaptativa_resumo_d32", {})
        core_nnz = ops.get("core_nnz_mean")
        # referencia densa: core do Banach run_02 (732 nnz em d32)
        dense_core_ref = None
        try:
            dense_core_ref = previous_refs["baseline_ops_run04"][BANACH_RUN02]["core_nnz"]
        except Exception:
            dense_core_ref = None
        reducao_core = None
        if core_nnz is not None and dense_core_ref:
            reducao_core = float(1.0 - float(core_nnz) / float(dense_core_ref))
        eligible = list(c.get("eps_elegiveis") or [])
        adds_eligible: Dict[str, Any] = {}
        for eps in EPS_VALUES:
            key = f"{eps:.2f}"
            p = par32.get(key)
            if p is not None:
                adds_eligible[key] = (p.get("adds_subs_est_mean") or {}).get("mean")
        best_eps = None
        best_adds = None
        for eps_val in eligible:
            key_eps = f"{float(eps_val):.2f}"
            val = adds_eligible.get(key_eps)
            if val is not None and (best_adds is None or val < best_adds):
                best_adds = val
                best_eps = key_eps
        add_eps010 = adds_eligible.get("0.10")
        if add_eps010 is None:
            add_eps010 = ops.get("adds_subs_R8_mean")
        competitive = bool(
            best_adds is not None and static_v5_adds is not None and best_adds <= float(static_v5_adds) + 1e-9
        )
        confirmado = bool(
            c.get("confirmado_sem_ops", False)
            and c.get("zero_delta_ok", False)
            and competitive
        )
        por_modelo[model] = {
            "confirmado": confirmado,
            "eps_savings_drop_ok": c.get("eps_savings_drop_ok"),
            "eps_elegiveis": eligible,
            "raiz_corrigida": c.get("raiz_corrigida"),
            "raiz_por_eps": c.get("raiz_por_eps"),
            "zero_delta_ok": c.get("zero_delta_ok"),
            "zero_delta_resumo": agg.get("zero_delta_resumo"),
            "core_nnz_mean_d32": core_nnz,
            "dense_core_nnz_ref": dense_core_ref,
            "reducao_core_adds_vs_denso": reducao_core,
            "adds_subs_adapt_eps010_d32": add_eps010,
            "adds_subs_adapt_min_elegivel": best_adds,
            "eps_min_adds": best_eps,
            "static_v5_adds_ref": static_v5_adds,
            "static_run02_adds_ref": static_run02_adds,
            "adapt_competitivo_com_static_v5": competitive,
            "ops_agregado_d32": ops,
        }
    return {
        "avaliado": True,
        "confirmado": bool(por_modelo and all(v["confirmado"] for v in por_modelo.values())),
        "confirmado_algum_modelo": bool(any(v["confirmado"] for v in por_modelo.values())),
        "por_modelo": por_modelo,
        "regra": (
            "Economia media >= 30% com queda de mAP <= 0.015, ADDs/SUBs adaptativos "
            "competitivos com Static (<= Static-v5), raiz (profundidade 0) < 8 "
            "passos e 0 ops em zero-delta."
        ),
    }


def compute_criterion_D5(post_agg: Dict[str, Any]) -> Dict[str, Any]:
    details: List[Dict[str, Any]] = []
    any_new_pass = False
    for model in POST_MODELS:
        oa = post_agg.get(model, {}).get("ood_agregado")
        if not oa or "auc_ultrahard_mean" not in oa:
            continue
        auc_ultra = float(oa["auc_ultrahard_mean"]["mean"])
        auc_core = float(oa["auc_ultrahard_core_mean"]["mean"])
        auc_std = float(oa["auc_standard_mean"]["mean"])
        auc_hard = float(oa["auc_hard_mean"]["mean"])
        red = float(oa["reduction_at_80_mean"]["ancestry_error_reduction"]["mean"])
        red_lca = float(oa["reduction_at_80_mean"]["lca_mae_reduction"]["mean"])
        base_err = float(oa["base_ancestry_error"]["mean"])
        cond_auc = auc_ultra >= 0.85 - 1e-12
        cond_red = red >= 0.45 - 1e-12
        passa = bool(cond_auc and cond_red)
        if model in NEW_MODELS:
            any_new_pass = any_new_pass or passa
        details.append(
            {
                "model": model,
                "is_control": model == STATIC_V5,
                "auc_ood_standard": auc_std,
                "auc_ood_hard": auc_hard,
                "auc_ood_ultrahard": auc_ultra,
                "auc_ultrahard_core_subtle_chimera": auc_core,
                "auc_by_kind": {k: oa["auc_by_kind_mean"][k]["mean"] for k in ALL_OOD_KINDS},
                "base_ancestry_error": base_err,
                "reduction_ancestry_80": red,
                "reduction_lca_80": red_lca,
                "risk_coverage": {
                    c: {
                        "ancestry_error": oa["risk_coverage_mean"][c]["ancestry_error"]["mean"],
                        "lca_mae": oa["risk_coverage_mean"][c]["lca_mae"]["mean"],
                    }
                    for c in ("1.0", "0.9", "0.8", "0.7")
                },
                "n_passam_individual": oa["n_passam_D4"],
                "n_execucoes": oa["n_execucoes"],
                "cond_auc_ultrahard_ge_0_85": bool(cond_auc),
                "cond_reducao_anc_ge_45pct": bool(cond_red),
                "passa": passa,
            }
        )
    return {
        "avaliado": True,
        "confirmado": bool(any_new_pass),
        "regra": (
            "Portao relacional sobre modelos SparseBanach-IsoCSD em laco: AUROC "
            "OOD-UltraHard (subtle_noise + chimera_interp + cross_tree) >= 0.85 "
            "e reducao do erro de ancestralidade >= 45% em 80% de cobertura."
        ),
        "detalhes": details,
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(description="EXP-002 run_05 (SparseBanach-IsoCSD)")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--budget-seconds", type=float, default=780.0)
    parser.add_argument("--run-dir", type=str, default=str(DEFAULT_RUN_DIR))
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()

    if args.smoke:
        global TREES, SEEDS, CURVATURES, DIMS_HYP
        TREES = ["bal_b2_L8"]
        SEEDS = [42]
        CURVATURES = [0.25]
        DIMS_HYP = [32]
        base.TREES = list(TREES)
        base.DIMS_HYP = list(DIMS_HYP)

    configure_deterministic_torch()
    run_dir = Path(args.run_dir).resolve()
    run_dir.mkdir(parents=True, exist_ok=True)
    json_path = run_dir / "resultado_exp002_run_05.json"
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
    base.MODEL_ORDER = list(ALL_MODELS)
    train_results.sort(key=base._sort_key_train)
    cache_dir = Path(tempfile.gettempdir()) / "opencode"
    cache_dir.mkdir(parents=True, exist_ok=True)
    with open(cache_dir / "exp002_run05_cache_train.json", "w", encoding="utf-8") as fh:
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
    post_runs.sort(
        key=lambda r: (
            r["model"],
            TREES.index(r["tree"]) if r["tree"] in TREES else 99,
            int(r["dim"]),
            int(r["seed"]),
        )
    )
    with open(cache_dir / "exp002_run05_cache_post.json", "w", encoding="utf-8") as fh:
        json.dump(_sanitize_json(post_runs), fh, ensure_ascii=False)
    post_agg = aggregate_post_runs(post_runs)
    print(f"Pos-treino concluido em {post_wall:.1f}s", flush=True)

    # --- 4. Referencias anteriores + criterios ---
    prev_refs = load_previous_refs()
    criterion_A5 = compute_criterion_A5(summary_model_dim, post_agg)
    criterion_B5 = compute_criterion_B5(post_agg)
    criterion_C5 = compute_criterion_C5(post_agg, prev_refs)
    criterion_D5 = compute_criterion_D5(post_agg)

    # --- 5. CSVs ---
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
    _write_csv(
        run_dir / "comparacao_baselines.csv",
        list(prev_refs["resumo_run02"]) + list(prev_refs["resumo_run03"]) + list(prev_refs["resumo_run04"]),
        None,
    )

    for rkey, tkey, tlabel in (("32", "t32", 32), ("128", "t128", 128)):
        rows_out = []
        for r in post_runs:
            ex = r.get("extrapolacao")
            if ex is None:
                continue
            rows_out.append(
                {
                    "model": r["model"], "tree": r["tree"], "dim": r["dim"],
                    "c": r["c"], "seed": r["seed"],
                    "R_treino": ex["R_treino"], "R_teste": ex["R_teste"], "Lambda": ex["Lambda"],
                    "max_norm_inf": ex[f"max_norm_inf_{tkey}"], "lambda_hat": ex["lambda_hat"],
                    f"mAP_t{tlabel}": ex[f"mAP_t{tlabel}"],
                    f"distortion_t{tlabel}": ex[f"distortion_t{tlabel}"],
                    f"queda_mAP_t8_para_t{tlabel}": ex[f"queda_mAP_t8_para_{tkey}"],
                    f"max_norm_ok_{tkey}": ex[f"max_norm_ok_{tkey}"],
                    f"queda_mAP_ok_{tkey}": ex[f"queda_mAP_ok_{tkey}"],
                    "lambda_negativo": ex["lambda_negativo"],
                    "readout_alpha": (ex.get("readout_hard") or {}).get("alpha"),
                }
            )
        _write_csv(run_dir / f"extrapolacao_r8_para_r{tlabel}.csv", rows_out, None)

    curves_rows = []
    for model, ag in post_agg.items():
        for metric, entries in ag.get("curvas", {}).items():
            for e in entries:
                curves_rows.append({"model": model, "metric": metric, **e})
    _write_csv(run_dir / "extrapolacao_curvas.csv", curves_rows, None)

    adaptive_summary_rows = []
    adaptive_run_rows = []
    depth_rows = []
    for model, ag in post_agg.items():
        for key, p in (ag.get("parada_adaptativa_resumo") or {}).items():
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
                    "adds_subs_est_mean": p["adds_subs_est_mean"]["mean"],
                    "shifts_est_mean": p["shifts_est_mean"]["mean"],
                }
            )
        for row in ag.get("parada_por_profundidade") or []:
            depth_rows.append(row)
    for r in post_runs:
        for key, ad in (r.get("parada_adaptativa") or {}).items():
            adaptive_run_rows.append(
                {
                    "model": r["model"], "tree": r["tree"], "dim": r["dim"],
                    "c": r["c"], "seed": r["seed"],
                    "eps": ad["eps"], "mean_steps": ad["mean_steps"],
                    "savings_fraction": ad["savings_fraction"], "core_ops": ad["core_ops"],
                    "mAP_hard": ad["mAP_hard"], "distortion_val_hard": ad["distortion_val_hard"],
                    "lca_mae": ad["lca_mae"], "mAP_drop_vs_R8": ad["mAP_drop_vs_R8"],
                    "passos_profundidade_zero": ad["passos_profundidade_zero"],
                    "spearman_depth_steps": ad["spearman_depth_steps"],
                    "adds_subs_estimado_por_consulta": ad.get("adds_subs_estimado_por_consulta"),
                    "shifts_estimado_por_consulta": ad.get("shifts_estimado_por_consulta"),
                }
            )
    _write_csv(run_dir / "parada_adaptativa_resumo.csv", adaptive_summary_rows, None)
    _write_csv(run_dir / "parada_adaptativa_por_execucao.csv", adaptive_run_rows, None)
    _write_csv(run_dir / "parada_adaptativa_por_profundidade.csv", depth_rows, None)

    zero_rows = []
    for r in post_runs:
        zero_rows.append(
            {"model": r["model"], "tree": r["tree"], "dim": r["dim"], "c": r["c"],
             "seed": r["seed"], **r["zero_delta"]}
        )
    _write_csv(run_dir / "zero_delta.csv", zero_rows, None)

    ood_run_rows = []
    for r in post_runs:
        if "ood" not in r:
            continue
        o = r["ood"]
        rc = o["risk_coverage"]
        row = {
            "model": r["model"], "tree": r["tree"], "dim": r["dim"], "c": r["c"], "seed": r["seed"],
            "auc_standard": o["auc_standard"], "auc_hard": o["auc_hard"],
            "auc_ultrahard": o["auc_ultrahard"], "auc_ultrahard_core": o["auc_ultrahard_core"],
            "auc_all": o["auc_all"],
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
        for k in ALL_OOD_KINDS:
            row[f"auc_{k}"] = o["auc_by_kind"].get(k)
        ood_run_rows.append(row)
    _write_csv(run_dir / "ood_ultrahard_por_execucao.csv", ood_run_rows, None)

    ood_sum_rows = []
    for model, ag in post_agg.items():
        oa = ag.get("ood_agregado") or {}
        if not oa or "auc_standard_mean" not in oa:
            continue
        ood_sum_rows.append(
            {
                "model": model, "n_execucoes": oa["n_execucoes"],
                "auc_standard_mean": oa["auc_standard_mean"]["mean"],
                "auc_standard_std": oa["auc_standard_mean"]["std"],
                "auc_hard_mean": oa["auc_hard_mean"]["mean"],
                "auc_hard_std": oa["auc_hard_mean"]["std"],
                "auc_ultrahard_mean": oa["auc_ultrahard_mean"]["mean"],
                "auc_ultrahard_std": oa["auc_ultrahard_mean"]["std"],
                "auc_ultrahard_core_mean": oa["auc_ultrahard_core_mean"]["mean"],
                "auc_all_mean": oa["auc_all_mean"]["mean"],
                "auc_subtle_noise_mean": oa["auc_by_kind_mean"]["ood_subtle_noise"]["mean"],
                "auc_chimera_mean": oa["auc_by_kind_mean"]["ood_chimera_interp"]["mean"],
                "auc_cross_tree_mean": oa["auc_by_kind_mean"]["ood_cross_tree"]["mean"],
                "base_ancestry_error_mean": oa["base_ancestry_error"]["mean"],
                "reduction_ancestry_80_mean": oa["reduction_at_80_mean"]["ancestry_error_reduction"]["mean"],
                "reduction_lca_80_mean": oa["reduction_at_80_mean"]["lca_mae_reduction"]["mean"],
                "n_passam_D5": oa["n_passam_D4"], "fracao_passam_D5": oa["fracao_passam_D4"],
            }
        )
    _write_csv(run_dir / "ood_ultrahard_resumo.csv", ood_sum_rows, None)

    lat_rows = []
    for model, ag in post_agg.items():
        for mode, blk in (ag.get("latency_agregado") or {}).items():
            lat_rows.append(
                {"model": model, "mode": mode, "us_per_query_mean": blk["mean"], "us_per_query_std": blk["std"]}
            )
    _write_csv(run_dir / "latencia_cpu.csv", lat_rows, None)

    ops_rows = []
    for model, ag in post_agg.items():
        for tag, ops_src in (("all", ag.get("ops_agregado") or {}), ("d32", ag.get("ops_agregado_d32") or {})):
            if not ops_src:
                continue
            ops_rows.append(
                {
                    "model": model, "escopo": tag, "is_loop": ag.get("is_loop", True), "K": ops_src.get("K"),
                    "core_nnz_mean": ops_src.get("core_nnz_mean"), "nnz_in_mean": ops_src.get("nnz_in_mean"),
                    "fixed_adds_mean": ops_src.get("fixed_adds_mean"),
                    "per_step_adds_mean": ops_src.get("per_step_adds_mean"),
                    "adds_subs_R8_mean": ops_src.get("adds_subs_R8_mean"),
                    "shifts_R8_mean": ops_src.get("shifts_R8_mean"),
                    "effective_kb_mean": ops_src.get("effective_kb_mean"),
                    "bits_pct_vs_euc64_mean": ops_src.get("bits_pct_vs_euc64_mean"),
                }
            )
        par32 = ag.get("parada_adaptativa_resumo_d32") or ag.get("parada_adaptativa_resumo") or {}
        for key, p in par32.items():
            ops_rows.append(
                {
                    "model": model, "escopo": "d32", "is_loop": True, "K": (ag.get("ops_agregado_d32") or {}).get("K"),
                    "eps_adapt": float(key), "mean_steps_mean": p["mean_steps"]["mean"],
                    "adds_subs_R8_mean": p["adds_subs_est_mean"]["mean"],
                    "shifts_R8_mean": p["shifts_est_mean"]["mean"],
                }
            )
    _write_csv(run_dir / "ops_por_consulta.csv", ops_rows, None)

    crit_rows = [
        {"criterio": "A5", "confirmado": criterion_A5["confirmado"], "regra": criterion_A5["regra"]},
        {"criterio": "B5", "confirmado": criterion_B5["confirmado"], "regra": criterion_B5["regra"]},
        {"criterio": "C5", "confirmado": criterion_C5["confirmado"], "regra": criterion_C5["regra"]},
        {"criterio": "D5", "confirmado": criterion_D5["confirmado"], "regra": criterion_D5["regra"]},
    ]
    _write_csv(run_dir / "criterios_run05.csv", crit_rows, None)

    # --- 6. Integridade e JSON ---
    wall_total = time.perf_counter() - wall_start
    prev_after = _prev_results_snapshot()
    payload = {
        "experimento": "EXP-002-atrator-hiperbolico-laco",
        "run": RUN,
        "descricao": (
            "EXP-002 run_05: SparseBanach-IsoCSD (K=5/7), Shift-Sat impar, leitura "
            "global IsoCSD 3-termos (10 bits, 100% isotropica), perda v5 balanceada "
            "(70% uniformes), controle Static-v5, OOD-UltraHard e portao relacional."
        ),
        "teoria": "docs/teoria/02_atrator_hiperbolico_ternario_delta.md",
        "hipotese": "experimentos/EXP-002-atrator-hiperbolico-laco/hipotese_run05.md",
        "timestamp_inicio": timestamp_inicio,
        "timestamp_conclusao": _utc_now(),
        "tempo_execucao_segundos": float(wall_total),
        "tempo_treino_wall_segundos": float(train_wall),
        "tempo_pos_treino_wall_segundos": float(post_wall),
        "git_commit_inicio": base._get_git_commit(),
        "git_commit_fim": base._get_git_commit(),
        "seeds": SEEDS,
        "hardware": base._hardware_info(),
        "versoes_bibliotecas": base._library_versions(),
        "hiperparametros": {
            "steps": DEFAULT_STEPS,
            "lr": RUN05_LR,
            "warmup_lr_steps": 20,
            "lr_min": 0.005,
            "grad_clip_norm": 2.0,
            "optimizer": "AdamW(wd=1e-4 apenas W; wd=0 em escalas/expoentes/bias/leitura)",
            "quant_warmup_steps": 50,
            "readout_continuo_ate": 250,
            "readout_anneal_ate": 400,
            "batch_dist_pairs": 2048,
            "batch_anc_pairs": 512,
            "estratos_dist": {"uniformes": 0.70, "locais_d_le_2": 0.15, "ancestrais": 0.15},
            "lambda_dist": LAMBDA_DIST_05,
            "lambda_anc": LAMBDA_ANC_05,
            "lambda_root": LAMBDA_ROOT_05,
            "lambda_rad": LAMBDA_RAD_05,
            "lambda_eq": LAMBDA_EQ_05,
            "lambda_gromov": LAMBDA_GROMOV_05,
            "radial_floor": 0.70,
            "radial_ceil": 0.96,
            "Lambda_tangente": 4.0,
            "damping_p": 1,
            "perda_distorcao": "L1 relativa (|d_hat-d_true|/max(d_true,1))",
            "iso_csd": {
                "alpha": "2^k1 + s1*2^(k1-d1) + s2*2^(k1-d1-2)",
                "k1": [-2, 2], "d1": [1, 2], "s1": [-1, 0, 1], "s2": [-1, 0, 1],
                "bits": 10.0, "init_alpha": 1.0,
            },
            "shift_in_log2_init": 1.0,
            "tau0_parada": 1.0,
            "eps_parada": EPS_VALUES,
            "R_extrapolacao": EXTRAP_ITERS,
            "dims_hip": DIMS_HYP,
            "curvaturas": CURVATURES,
            "arvores": TREES,
            "seeds": SEEDS,
            "modelos_novos": NEW_MODELS,
            "controle": STATIC_V5,
        },
        "escopo": {
            "n_tarefas_treino": len(tasks),
            "n_execucoes_treino": len(train_results),
            "n_execucoes_nan": int(sum(1 for r in train_results if r.get("nan_detected"))),
            "n_pos_treino": len(post_runs),
            "n_selecionados": len(selected_rows),
            "modelos": ALL_MODELS,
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
        "referencias_anteriores": prev_refs,
        "criterios": {"A5": criterion_A5, "B5": criterion_B5, "C5": criterion_C5, "D5": criterion_D5},
        "pos_treino": {
            "modelos": POST_MODELS,
            "execucoes": post_runs,
            "agregado_por_modelo": post_agg,
        },
        "arquivos_gerados": [
            "resultado_exp002_run_05.json",
            "resultados_por_execucao.csv", "resultados_selecionados.csv", "selecao_curvatura.csv",
            "resumo_por_modelo_dim_arvore.csv", "resumo_por_modelo_dim.csv", "comparacao_baselines.csv",
            "extrapolacao_r8_para_r32.csv", "extrapolacao_r8_para_r128.csv", "extrapolacao_curvas.csv",
            "parada_adaptativa_resumo.csv", "parada_adaptativa_por_execucao.csv",
            "parada_adaptativa_por_profundidade.csv", "zero_delta.csv",
            "ood_ultrahard_por_execucao.csv", "ood_ultrahard_resumo.csv", "latencia_cpu.csv",
            "ops_por_consulta.csv", "criterios_run05.csv",
            "grafico_01_precisao_e_variancia_run05.png",
            "grafico_02_extrapolacao_16x_isocsd.png",
            "grafico_03_parada_delta_e_ops_run05.png",
            "grafico_04_ood_ultrahard_e_risco_cobertura_run05.png",
        ],
    }
    payload = _sanitize_json(payload)
    with open(json_path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2, allow_nan=False)
    print(f"JSON salvo em {json_path}", flush=True)

    # --- 7. Graficos ---
    try:
        from . import plot_run05

        plot_run05.plot_01(payload, run_dir / "grafico_01_precisao_e_variancia_run05.png")
        plot_run05.plot_02(payload, run_dir / "grafico_02_extrapolacao_16x_isocsd.png")
        plot_run05.plot_03(payload, run_dir / "grafico_03_parada_delta_e_ops_run05.png")
        plot_run05.plot_04(payload, run_dir / "grafico_04_ood_ultrahard_e_risco_cobertura_run05.png")
        print("4 graficos gerados", flush=True)
    except Exception as exc:  # pragma: no cover
        print(f"[aviso] falha ao gerar graficos: {type(exc).__name__}: {exc}", flush=True)

    print(
        f"Concluido em {wall_total:.1f}s | A5={criterion_A5['confirmado']} "
        f"B5={criterion_B5['confirmado']} C5={criterion_C5['confirmado']} "
        f"D5={criterion_D5['confirmado']}",
        flush=True,
    )


if __name__ == "__main__":
    main()
