"""Orquestrador da rodada run_04 do EXP-002 (Sparse-CSD-Banach / Shift-Sat / CSD-2).

Grade:
  - 192 treinos novos: Hyp-T3-SparseBanach3-Sat-CSD-R8 e
    Hyp-T3-SparseBanach7-Sat-CSD-R8 x 4 arvores x dims {16,32} x 4
    curvaturas {0.05,0.1,0.25,0.5} x 3 seeds [42,137,2026].
  - 48 treinos de controle justo: Hyp-T3-Shift-Static-v4 (d=32) x 4 arvores
    x 4 curvaturas x 3 seeds, sob a mesma perda/otimizador/amostragem v4.
  - 60 pos-treinos em c*_J: 24 por modelo novo + 12 Static-v4:
    extrapolacao R=8->32->128, parada adaptativa (tau0=1.0), zero-delta,
    OOD Padrao + OOD Hard + OOD-UltraHard + risco-cobertura relacional,
    latencia CPU 1 thread e contagem efetiva de ADDs/SUBs e SHIFTs.
  - Baselines: metricas run_02/run_03 carregadas; representantes
    Euc-FP32-Static d=64, Hyp-T3-Shift-Static d=32 (run_02),
    Hyp-T3-Banach-R8 d=32 (run_02) e Hyp-T3-Banach-NL-Rad-R8 d=32 (run_03)
    retreinados deterministicamente em bal_b2_L8 seed 42 para OOD UltraHard,
    risco-cobertura relacional, latencia e ops.

Uso:
    python -m src.run_experiment_exp002_run04 --workers 8 --budget-seconds 780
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
from .layers_run04 import (
    SPARSE_BANACH3_MODEL,
    SPARSE_BANACH7_MODEL,
    STATIC_V4_MODEL,
    HypT3SparseBanachModel,
    audit_sparse_csd_ops_and_memory,
    audit_static_v4_ops_and_memory,
)
from .ood_ultrahard_run04 import (
    ALL_OOD_KINDS,
    ULTRAHARD_CORE_KINDS,
    ULTRAHARD_KINDS,
    evaluate_anti_alucination_ultrahard,
)
from .post_run04 import post_training_evaluate_run04
from .run_experiment_exp002 import (
    _find_summary,
    _sanitize_json,
    _run_pool,
    _utc_now,
    _write_csv,
    summarize_rows,
)
from .run_experiment_exp002_run02 import benchmark_latency
from .train_exp002 import configure_deterministic_torch, train_and_evaluate_single_exp002
from .layers_run02 import audit_attractor_ops_and_memory
from .layers_run03 import audit_banach_nl_ops_and_memory
from .train_run02 import (
    RUN02_EPS_STOP,
    RUN02_LR,
    train_and_evaluate_single_exp002_run02,
)
from .train_run03 import RUN03_LR, train_and_evaluate_single_run03
from .train_run04 import (
    LAMBDA_ANC_04,
    LAMBDA_EQ_04,
    LAMBDA_GROMOV_04,
    LAMBDA_RAD_04,
    LAMBDA_ROOT_04,
    RUN04_LR,
    RUN04_MODELS as NEW_MODELS,
    train_and_evaluate_single_run04,
)
import src.run_experiment_exp002 as base

RUN = "run_04"
SEEDS = [42, 137, 2026]
TREES = ["bal_b2_L8", "bal_b3_L6", "bal_b4_L5", "irregular_n600"]
ALL_TREES = ["bal_b2_L8", "bal_b3_L6", "bal_b4_L5", "irregular_n600"]
DIMS_HYP = [16, 32]
CURVATURES = [0.05, 0.1, 0.25, 0.5]
S3 = SPARSE_BANACH3_MODEL
S7 = SPARSE_BANACH7_MODEL
SV4 = STATIC_V4_MODEL
ALL_MODELS = list(NEW_MODELS) + [SV4]
POST_MODELS = list(NEW_MODELS) + [SV4]
EUC_STATIC = "Euc-FP32-Static"
STATIC_HYP = "Hyp-T3-Shift-Static"
BANACH_R8 = "Hyp-T3-Banach-R8"
NLRAD_R8 = "Hyp-T3-Banach-NL-Rad-R8"
EPS_VALUES = list(RUN02_EPS_STOP)
EXTRAP_ITERS = 128
DEFAULT_STEPS = 400
REP_TREE = "bal_b2_L8"
REP_SEED = 42
STATIC_DIM = 32

EXP_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = EXP_DIR.parents[1]
EXP001_DIR = REPO_ROOT / "experimentos" / "EXP-001-tropical-ternario-hiperbolico"
DEFAULT_RUN_DIR = EXP_DIR / "resultados" / RUN
RUN02_JSON_PATH = EXP_DIR / "resultados" / "run_02" / "resultado_exp002_run_02.json"
RUN03_JSON_PATH = EXP_DIR / "resultados" / "run_03" / "resultado_exp002_run_03.json"


# ---------------------------------------------------------------------------
# Snapshot de resultados anteriores (EXP-001 e EXP-002 run_01/run_02/run_03)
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
            if "/resultados/run_04/" in rel or rel.endswith("/resultados/run_04"):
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
                    {"model": SV4, "tree": tree, "dim": STATIC_DIM, "c": float(c), "seed": int(seed)}
                )
    return tasks


def _run_train_task(cfg: Dict[str, Any]) -> Dict[str, Any]:
    configure_deterministic_torch()
    from .exp001_bridge import generate_all_trees as _gen

    tree = _gen()[cfg["tree"]]
    row = train_and_evaluate_single_run04(
        model_name=cfg["model"],
        tree=tree,
        hidden_dim=int(cfg["dim"]),
        c=float(cfg["c"]),
        seed=int(cfg["seed"]),
        steps=DEFAULT_STEPS,
        lr=RUN04_LR,
        lambda_anc=LAMBDA_ANC_04,
        lambda_root=LAMBDA_ROOT_04,
        lambda_rad=LAMBDA_RAD_04,
        lambda_eq=LAMBDA_EQ_04,
        lambda_gromov=LAMBDA_GROMOV_04,
    )
    row["origem"] = "treinado_exp002_run_04"
    return row


def _run_post_task(cfg: Dict[str, Any]) -> Dict[str, Any]:
    configure_deterministic_torch()
    from .exp001_bridge import generate_all_trees as _gen

    trees = _gen()
    tree = trees[cfg["tree"]]
    row, model = train_and_evaluate_single_run04(
        model_name=cfg["model"],
        tree=tree,
        hidden_dim=int(cfg["dim"]),
        c=float(cfg["c"]),
        seed=int(cfg["seed"]),
        steps=DEFAULT_STEPS,
        lr=RUN04_LR,
        lambda_anc=LAMBDA_ANC_04,
        lambda_root=LAMBDA_ROOT_04,
        lambda_rad=LAMBDA_RAD_04,
        lambda_eq=LAMBDA_EQ_04,
        lambda_gromov=LAMBDA_GROMOV_04,
        return_model=True,
    )
    post = post_training_evaluate_run04(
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
    R_eval = int(model.n_iters) if isinstance(model, HypT3SparseBanachModel) else 1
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
    if isinstance(model, HypT3SparseBanachModel):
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
        rec = selection_lookup[(SV4, tree, STATIC_DIM)]
        c_star = rec["c_star_J"]
        for seed in SEEDS:
            tasks.append(
                {"model": SV4, "tree": tree, "dim": STATIC_DIM, "c": float(c_star), "seed": int(seed)}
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


def _aggregate_ood(ood_runs: List[Dict[str, Any]]) -> Dict[str, Any]:
    out: Dict[str, Any] = {"n_execucoes": len(ood_runs), "gate_type": "relational_v4"}
    if not ood_runs:
        return out
    n_pass = sum(
        1 for o in ood_runs
        if float(o["auc_ultrahard"]) >= 0.85 - 1e-12
        and float(o["reduction_at_80"]["ancestry_error_reduction"]) >= 0.45 - 1e-12
    )
    out.update(
        {
            "uses_conv": bool(ood_runs[0].get("uses_conv", False)),
            "auc_standard_mean": _stat_block([float(o["auc_standard"]) for o in ood_runs]),
            "auc_hard_mean": _stat_block([float(o["auc_hard"]) for o in ood_runs]),
            "auc_ultrahard_mean": _stat_block([float(o["auc_ultrahard"]) for o in ood_runs]),
            "auc_ultrahard_core_mean": _stat_block([float(o["auc_ultrahard_core"]) for o in ood_runs]),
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
                    "lca_mae": _stat_block(
                        [float(o["risk_coverage"][c]["lca_mae"]) for o in ood_runs]
                    ),
                }
                for c in ("1.0", "0.9", "0.8", "0.7")
            },
            "base_ancestry_error": _stat_block(
                [float(o["risk_coverage"]["1.0"]["ancestry_error"]) for o in ood_runs]
            ),
            "base_lca_mae": _stat_block(
                [float(o["risk_coverage"]["1.0"]["lca_mae"]) for o in ood_runs]
            ),
            "reduction_at_80_mean": {
                "ancestry_error_reduction": _stat_block(
                    [float(o["reduction_at_80"]["ancestry_error_reduction"]) for o in ood_runs]
                ),
                "lca_mae_reduction": _stat_block(
                    [float(o["reduction_at_80"]["lca_mae_reduction"]) for o in ood_runs]
                ),
            },
            "gamma_lca_mean": _stat_block([float(o["gamma_lca"]) for o in ood_runs]),
            "n_passam_D4": int(n_pass),
            "fracao_passam_D4": float(n_pass / len(ood_runs)),
        }
    )
    return out


def _aggregate_ops(ops_list: List[Dict[str, Any]]) -> Dict[str, Any]:
    out: Dict[str, Any] = {"n": len(ops_list)}
    if not ops_list:
        return out
    out["K"] = ops_list[0].get("K")
    for key in (
        "core_nnz", "nnz_in", "fixed_adds", "per_step_adds", "fixed_shifts",
        "per_step_shifts", "adds_subs_R8", "shifts_R8", "effective_kb",
        "bits_pct_vs_euc64", "weight_zero_fraction", "popcount_mean", "popcount_max",
    ):
        vals = [
            float(o[key]) for o in ops_list
            if o.get(key) is not None and math.isfinite(float(o[key]))
        ]
        blk = _stat_block(vals)
        out[f"{key}_mean"] = blk["mean"]
        out[f"{key}_std"] = blk["std"]
        out[f"{key}_min"] = blk["min"]
        out[f"{key}_max"] = blk["max"]
    return out


def aggregate_post_runs(post_runs: List[Dict[str, Any]]) -> Dict[str, Any]:
    by_model: Dict[str, Any] = {}
    for model in ALL_MODELS:
        subset = [r for r in post_runs if r["model"] == model]
        if not subset:
            continue
        n = len(subset)
        is_loop = bool(subset[0].get("is_loop", True))
        ood_runs = [r["ood"] for r in subset if "ood" in r]
        ood_agg = _aggregate_ood(ood_runs)
        ops_agg = _aggregate_ops([r["ops"] for r in subset if "ops" in r])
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
                if e.get("spearman_depth_steps") is not None
                and math.isfinite(float(e["spearman_depth_steps"]))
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
                "adds_subs_est_mean": _stat_block(
                    [float(e["adds_subs_estimado_por_consulta"]) for e in entries
                     if e.get("adds_subs_estimado_por_consulta") is not None]
                ),
                "shifts_est_mean": _stat_block(
                    [float(e["shifts_estimado_por_consulta"]) for e in entries
                     if e.get("shifts_estimado_por_consulta") is not None]
                ),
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
                        "model": model,
                        "eps": float(key),
                        "depth": int(depth),
                        "mean_steps_weighted": float(v["sum"] / v["count"]) if v["count"] else None,
                        "count_total": int(v["count"]),
                    }
                )

        by_model[model] = {
            "is_loop": True,
            "n_execucoes": n,
            "extrapolacao_resumo": extrap,
            "parada_adaptativa_resumo": parada,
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
            "R8_referencia": r8_stats,
            "validacao_reprodutividade": reprod,
        }
    return by_model


# ---------------------------------------------------------------------------
# Baselines representativos + referencias
# ---------------------------------------------------------------------------


def _load_selection_c(model: str, tree: str, dim: int) -> Optional[float]:
    for path in (RUN02_JSON_PATH, RUN03_JSON_PATH):
        try:
            d = json.load(open(path, encoding="utf-8"))
        except Exception:
            continue
        for rec in d.get("selecao_curvatura", []):
            if (
                rec.get("model") == model
                and rec.get("tree") == tree
                and int(rec.get("dim", 0)) == int(dim)
                and rec.get("c_star_J") is not None
            ):
                return float(rec["c_star_J"])
    return None


def load_baseline_references() -> Dict[str, Any]:
    d2 = json.load(open(RUN02_JSON_PATH, encoding="utf-8"))
    d3 = json.load(open(RUN03_JSON_PATH, encoding="utf-8"))
    rows02 = [e for e in d2.get("resumo_por_modelo_dim", []) if e.get("model") in (EUC_STATIC, STATIC_HYP, BANACH_R8)]
    rows03 = [e for e in d3.get("resumo_por_modelo_dim", []) if e.get("model") == NLRAD_R8]
    return {
        "resumo_run02": rows02,
        "resumo_run03": rows03,
        "c_star": {
            EUC_STATIC: 0.0,
            STATIC_HYP: float(_load_selection_c(STATIC_HYP, REP_TREE, 32) or 0.1),
            BANACH_R8: float(_load_selection_c(BANACH_R8, REP_TREE, 32) or 0.25),
            NLRAD_R8: float(_load_selection_c(NLRAD_R8, REP_TREE, 32) or 0.25),
        },
    }


def _baseline_ops_profile(model: Any, name: str) -> Dict[str, Any]:
    d = int(model.hidden_dim)
    if name == EUC_STATIC:
        from .exp001_bridge import audit_model_ops_and_memory

        audit = dict(audit_model_ops_and_memory(model))
        return {
            "model": name,
            "is_loop": False,
            "K": None,
            "core_nnz": None,
            "nnz_in": None,
            "fixed_adds": int(audit["adds_subs"]),
            "per_step_adds": 0,
            "fixed_shifts": int(audit.get("total_shifts", 0)),
            "per_step_shifts": 0,
            "adds_subs_R8": int(audit["adds_subs"]),
            "shifts_R8": int(audit.get("total_shifts", 0)),
            "matrix_muls": int(audit.get("matrix_muls", 0)),
            "total_layer_muls": int(audit.get("total_layer_muls", 0)),
            "effective_kb": float(audit["effective_kb"]),
            "bits_pct_vs_euc64": float(100.0 * audit["effective_kb"] / 24.5),
        }
    if name == STATIC_HYP:
        from .exp001_bridge import audit_model_ops_and_memory

        audit = dict(audit_model_ops_and_memory(model))
        W1 = model.layer1.get_ternary_weights().detach()
        W2 = model.layer2.get_ternary_weights().detach()
        return {
            "model": name,
            "is_loop": False,
            "K": None,
            "core_nnz": int((W2 != 0).sum().item()),
            "nnz_in": int((W1 != 0).sum().item()),
            "fixed_adds": int(audit["adds_subs"]),
            "per_step_adds": 0,
            "fixed_shifts": int(audit.get("total_shifts", 0)),
            "per_step_shifts": 0,
            "adds_subs_R8": int(audit["adds_subs"]),
            "shifts_R8": int(audit.get("total_shifts", 0)),
            "matrix_muls": int(audit.get("matrix_muls", 0)),
            "total_layer_muls": int(audit.get("total_layer_muls", 0)),
            "effective_kb": float(audit["effective_kb"]),
            "bits_pct_vs_euc64": float(100.0 * audit["effective_kb"] / 24.5),
        }
    if name == BANACH_R8:
        audit = audit_attractor_ops_and_memory(model)
        W1 = model.shift_in.get_ternary_weights().detach()
        W2 = model.shift_core.get_ternary_weights().detach()
        nnz_in = int((W1 != 0).sum().item())
        nnz_core = int((W2 != 0).sum().item())
        fixed_adds = nnz_in + d
        per_step_adds = nnz_core + 4 * d
        return {
            "model": name,
            "is_loop": True,
            "K": None,
            "core_nnz": int(nnz_core),
            "nnz_in": int(nnz_in),
            "fixed_adds": int(fixed_adds),
            "per_step_adds": int(per_step_adds),
            "fixed_shifts": int(audit.get("shifts_projection", 0)),
            "per_step_shifts": int(audit.get("shifts_core", 0) // 8 + audit.get("shifts_damping", 0) // 8),
            "adds_subs_R8": int(fixed_adds + 8 * per_step_adds),
            "adds_subs_audit_legado": int(audit.get("adds_subs", 0)),
            "shifts_R8": int(audit.get("total_shifts", 0)),
            "matrix_muls": int(audit.get("matrix_muls", 0)),
            "total_layer_muls": int(audit.get("total_layer_muls", 0)),
            "effective_kb": float(audit["effective_kb"]),
            "bits_pct_vs_euc64": float(100.0 * audit["effective_kb"] / 24.5),
        }
    if name == NLRAD_R8:
        audit = audit_banach_nl_ops_and_memory(model)
        W1 = model.shift_in.get_ternary_weights().detach()
        W2 = model.shift_core.get_ternary_weights().detach()
        nnz_in = int((W1 != 0).sum().item())
        nnz_core = int((W2 != 0).sum().item())
        fixed_adds = nnz_in + d
        per_step_adds = nnz_core + 4 * d
        return {
            "model": name,
            "is_loop": True,
            "K": None,
            "core_nnz": int(nnz_core),
            "nnz_in": int(nnz_in),
            "fixed_adds": int(fixed_adds),
            "per_step_adds": int(per_step_adds),
            "fixed_shifts": int(audit.get("shifts_projection", 0)),
            "per_step_shifts": int(audit.get("shifts_core", 0) // 8 + audit.get("shifts_damping", 0) // 8),
            "adds_subs_R8": int(fixed_adds + 8 * per_step_adds),
            "adds_subs_audit_legado": int(audit.get("adds_subs", 0)),
            "shifts_R8": int(audit.get("total_shifts", 0)),
            "matrix_muls": int(audit.get("matrix_muls", 0)),
            "total_layer_muls": int(audit.get("total_layer_muls", 0)),
            "effective_kb": float(audit["effective_kb"]),
            "bits_pct_vs_euc64": float(100.0 * audit["effective_kb"] / 24.5),
        }
    raise ValueError(name)


def train_baseline_reps() -> Dict[str, Any]:
    trees = generate_all_trees()
    tree = trees[REP_TREE]
    splits = build_pair_splits(tree, seed=REP_SEED, val_ratio=0.20)
    other_idx = (ALL_TREES.index(REP_TREE) + 1) % len(ALL_TREES)
    other_tree = trees[ALL_TREES[other_idx]]
    ref = load_baseline_references()
    c_lookup = ref["c_star"]
    reps: Dict[str, Any] = {}

    _, model_euc = train_and_evaluate_single_exp002(
        model_name=EUC_STATIC, tree=tree, hidden_dim=64, c=0.0, seed=REP_SEED,
        steps=300, lr=2e-2, return_model=True,
    )
    reps[EUC_STATIC] = {"model": model_euc, "R": 1, "is_loop": False, "c": 0.0, "dim": 64}

    _, model_shift = train_and_evaluate_single_exp002(
        model_name=STATIC_HYP, tree=tree, hidden_dim=32, c=float(c_lookup[STATIC_HYP]),
        seed=REP_SEED, steps=300, lr=2e-2, return_model=True,
    )
    reps[STATIC_HYP] = {"model": model_shift, "R": 1, "is_loop": False, "c": float(c_lookup[STATIC_HYP]), "dim": 32}

    _, model_ban = train_and_evaluate_single_exp002_run02(
        model_name=BANACH_R8, tree=tree, hidden_dim=32, c=float(c_lookup[BANACH_R8]),
        seed=REP_SEED, steps=300, lr=RUN02_LR, return_model=True,
    )
    reps[BANACH_R8] = {"model": model_ban, "R": 8, "is_loop": True, "c": float(c_lookup[BANACH_R8]), "dim": 32}

    _, model_nl = train_and_evaluate_single_run03(
        model_name=NLRAD_R8, tree=tree, hidden_dim=32, c=float(c_lookup[NLRAD_R8]),
        seed=REP_SEED, steps=300, lr=RUN03_LR, return_model=True,
    )
    reps[NLRAD_R8] = {"model": model_nl, "R": 8, "is_loop": True, "c": float(c_lookup[NLRAD_R8]), "dim": 32}

    out: Dict[str, Any] = {}
    x_lat = tree.features[:256]
    for name, info in reps.items():
        model = info["model"]
        ood = evaluate_anti_alucination_ultrahard(
            model=model, tree=tree, splits=splits, seed=REP_SEED, R=int(info["R"]),
            other_tree=other_tree, n_per_type=64,
        )
        if info["is_loop"]:
            lat = {
                "loop": benchmark_latency(model, x_lat, "loop"),
                "adaptive": benchmark_latency(model, x_lat, "adaptive"),
                "zero_delta": benchmark_latency(model, x_lat, "zero_delta"),
            }
        else:
            lat = {"static": benchmark_latency(model, x_lat, "static")}
        ops = _baseline_ops_profile(model, name)
        out[name] = {
            "ood": ood,
            "latency": lat,
            "ops": ops,
            "info": {"dim": info["dim"], "c": info["c"], "R": info["R"]},
        }
    return out


# ---------------------------------------------------------------------------
# Criterios A4 / B4 / C4 / D4
# ---------------------------------------------------------------------------


def compute_criterion_A4(
    summary_model_dim: List[Dict[str, Any]], post_agg: Dict[str, Any]
) -> Dict[str, Any]:
    details: List[Dict[str, Any]] = []
    v4 = _find_summary(summary_model_dim, SV4, 32)
    v4_agg = post_agg.get(SV4, {})
    v4_ood = v4_agg.get("ood_agregado", {})
    v4_ops = v4_agg.get("ops_agregado", {})
    v4_metrics = {
        "mAP": float(v4["mAP_hard_mean"]) if v4 is not None else None,
        "distortion": float(v4["distortion_val_hard_mean"]) if v4 is not None else None,
        "base_ancestry_error": (v4_ood.get("base_ancestry_error") or {}).get("mean"),
        "adds_subs_static": v4_ops.get("adds_subs_R8_mean"),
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
        ops = post_agg.get(model, {}).get("ops_agregado", {})
        par10 = (post_agg.get(model, {}).get("parada_adaptativa_resumo") or {}).get("0.10", {})
        add_adapt = (par10.get("adds_subs_est_mean") or {}).get("mean")
        if add_adapt is None:
            add_adapt = ops.get("adds_subs_R8_mean")
        cond_bits = kb_pct < 3.2
        cond_mul = bool(mu_zero)
        cond_map = mAP >= 0.93 - 1e-12
        cond_std = mAP_std <= 0.06 + 1e-12
        cond_dist = dist <= 0.22 + 1e-12
        cond_lca = lca < 0.95 - 1e-12
        cond_err = base_err is not None and float(base_err) <= 0.05 + 1e-12
        # Pareto vs Static-v4 em (mAP, distorcao, ancestralidade, ops adaptativas eps=0.10)
        pareto = {"comparavel": False}
        if v4_metrics["mAP"] is not None and v4_metrics["distortion"] is not None and add_adapt is not None:
            tol = 1e-9
            c_map = mAP >= v4_metrics["mAP"] - tol
            c_dist = dist <= v4_metrics["distortion"] + tol
            c_err = (
                base_err is not None and v4_metrics["base_ancestry_error"] is not None
                and float(base_err) <= float(v4_metrics["base_ancestry_error"]) + tol
            )
            c_ops = (
                v4_metrics["adds_subs_static"] is not None
                and float(add_adapt) <= float(v4_metrics["adds_subs_static"]) + tol
            )
            c_strict = any(
                [
                    mAP > v4_metrics["mAP"] + 1e-9,
                    dist < v4_metrics["distortion"] - 1e-9,
                    base_err is not None and v4_metrics["base_ancestry_error"] is not None
                    and float(base_err) < float(v4_metrics["base_ancestry_error"]) - 1e-9,
                    v4_metrics["adds_subs_static"] is not None
                    and float(add_adapt) < float(v4_metrics["adds_subs_static"]) - 1e-9,
                ]
            )
            pareto = {
                "comparavel": True,
                "candidato": {
                    "mAP": mAP, "distortion": dist, "base_ancestry_error": base_err,
                    "adds_subs_adapt_eps010": add_adapt,
                },
                "static_v4": v4_metrics,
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
                "model": model,
                "dim": 32,
                "effective_kb": kb,
                "bits_pct_vs_euc64": kb_pct,
                "mul_zero": cond_mul,
                "mAP_hard_mean": mAP,
                "mAP_hard_std": mAP_std,
                "distortion_val_hard_mean": dist,
                "lca_mae_mean": lca,
                "base_ancestry_error": base_err,
                "reduction_ancestry_80": red80,
                "auc_ood_ultrahard": auc_ultra,
                "adds_subs_adapt_eps010": add_adapt,
                "cond_bits_lt_3_2pct": bool(cond_bits),
                "cond_mul_zero": bool(cond_mul),
                "cond_mAP_ge_0_93": bool(cond_map),
                "cond_mAP_std_le_0_06": bool(cond_std),
                "cond_dist_le_0_22": bool(cond_dist),
                "cond_lca_lt_0_95": bool(cond_lca),
                "cond_base_err_le_0_05": bool(cond_err),
                "pareto_vs_static_v4": pareto,
                "passa": passa,
            }
        )
    return {
        "avaliado": True,
        "confirmado": bool(any_pass),
        "regra": (
            "Modelo Sparse-CSD-Banach em d=32 (<3.2% bits, MUL=0): mAP >= 0.93 com "
            "std(mAP) <= 0.06, distorcao <= 0.22, MAE LCA < 0.95, erro base de "
            "ancestralidade <= 0.05 e Pareto >= Static-v4 em (mAP, distorcao, "
            "ancestralidade, ops efetivas adaptativas eps=0.10)."
        ),
        "controle_static_v4": v4_metrics,
        "detalhes": details,
    }


def compute_criterion_B4(post_agg: Dict[str, Any]) -> Dict[str, Any]:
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


def compute_criterion_C4(
    post_agg: Dict[str, Any], baseline_reps: Dict[str, Any]
) -> Dict[str, Any]:
    dense_core_nnz = None
    if BANACH_R8 in baseline_reps:
        dense_core_nnz = baseline_reps[BANACH_R8]["ops"].get("core_nnz")
    else:
        try:
            d2 = json.load(open(RUN02_JSON_PATH, encoding="utf-8"))
            for e in d2.get("resultados_por_execucao", []):
                if e.get("model") == BANACH_R8 and e.get("tree") == REP_TREE and int(e.get("dim", 0)) == 32:
                    dense_core_nnz = int((e.get("weight_zero_fraction", 0.0) * e["n_weights"]))
                    break
        except Exception:
            dense_core_nnz = None
    por_modelo: Dict[str, Any] = {}
    for model in NEW_MODELS:
        agg = post_agg.get(model, {})
        c = agg.get("criterio_C") or {}
        ops = agg.get("ops_agregado", {})
        core_nnz = ops.get("core_nnz_mean")
        reducao = None
        if core_nnz is not None and dense_core_nnz:
            reducao = float(1.0 - float(core_nnz) / float(dense_core_nnz))
        par10 = (agg.get("parada_adaptativa_resumo") or {}).get("0.10", {})
        adds_adapt = (par10.get("adds_subs_est_mean") or {}).get("mean")
        base_adapt = None
        if BANACH_R8 in baseline_reps:
            bops = baseline_reps[BANACH_R8]["ops"]
            base_adapt = float(bops["fixed_adds"]) + float(par10.get("mean_steps", {}).get("mean") or 8.0) * float(bops["per_step_adds"])
        reducao_ops_adapt = None
        if adds_adapt is not None and base_adapt is not None:
            reducao_ops_adapt = float(1.0 - float(adds_adapt) / float(base_adapt))
        massive_cut = bool(reducao is not None and reducao >= 0.50)
        confirmado = bool(
            c.get("confirmado_sem_ops", False)
            and massive_cut
            and c.get("zero_delta_ok", False)
        )
        por_modelo[model] = {
            "confirmado": confirmado,
            "eps_savings_drop_ok": c.get("eps_savings_drop_ok"),
            "eps_elegiveis": c.get("eps_elegiveis"),
            "raiz_corrigida": c.get("raiz_corrigida"),
            "raiz_por_eps": c.get("raiz_por_eps"),
            "zero_delta_ok": c.get("zero_delta_ok"),
            "zero_delta_resumo": agg.get("zero_delta_resumo"),
            "core_nnz_mean": core_nnz,
            "dense_core_nnz_ref": dense_core_nnz,
            "reducao_core_adds_vs_denso": reducao,
            "adds_subs_adapt_eps010": adds_adapt,
            "adds_subs_denso_ref_eps010": base_adapt,
            "reducao_total_adds_adapt_vs_denso": reducao_ops_adapt,
            "corte_massivo_ops_ok": massive_cut,
            "ops_agregado": ops,
        }
    return {
        "avaliado": True,
        "confirmado": bool(por_modelo and all(v["confirmado"] for v in por_modelo.values())),
        "confirmado_algum_modelo": bool(any(v["confirmado"] for v in por_modelo.values())),
        "por_modelo": por_modelo,
        "regra": (
            "Economia media >= 30% com queda de mAP <= 0.015, corte massivo de "
            "ADDs/SUBs ativos no nucleo esparso (>=50% vs nucleo denso), raiz "
            "(profundidade 0) < 8 passos e 0 ops em zero-delta."
        ),
    }


def compute_criterion_D4(post_agg: Dict[str, Any]) -> Dict[str, Any]:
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
                "is_control": model == SV4,
                "auc_ood_standard": auc_std,
                "auc_ood_hard": auc_hard,
                "auc_ood_ultrahard": auc_ultra,
                "auc_ultrahard_core_subtle_chimera": auc_core,
                "auc_by_kind": {
                    k: oa["auc_by_kind_mean"][k]["mean"] for k in ALL_OOD_KINDS
                },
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
            "Portao relacional sobre modelos Sparse-CSD-Banach em laco: AUROC "
            "OOD-UltraHard (subtle_noise + chimera_interp + cross_tree) >= 0.85 "
            "(incluindo ood_chimera_interp) e reducao do erro de ancestralidade "
            ">= 45% em 80% de cobertura seletiva."
        ),
        "detalhes": details,
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(description="EXP-002 run_04 (Sparse-CSD-Banach / Shift-Sat / CSD-2)")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--budget-seconds", type=float, default=800.0)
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
    json_path = run_dir / "resultado_exp002_run_04.json"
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
    with open(cache_dir / "exp002_run04_cache_train.json", "w", encoding="utf-8") as fh:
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
    with open(cache_dir / "exp002_run04_cache_post.json", "w", encoding="utf-8") as fh:
        json.dump(_sanitize_json(post_runs), fh, ensure_ascii=False)
    post_agg = aggregate_post_runs(post_runs)
    print(f"Pos-treino concluido em {post_wall:.1f}s", flush=True)

    # --- 4. Baselines OOD UltraHard / latencia / ops ---
    t0 = time.perf_counter()
    baseline_reps = train_baseline_reps()
    base_wall = time.perf_counter() - t0
    print(f"Baselines OOD UltraHard/latencia/ops em {base_wall:.1f}s", flush=True)

    # --- 5. Criterios ---
    criterion_A4 = compute_criterion_A4(summary_model_dim, post_agg)
    criterion_B4 = compute_criterion_B4(post_agg)
    criterion_C4 = compute_criterion_C4(post_agg, baseline_reps)
    criterion_D4 = compute_criterion_D4(post_agg)
    refs = load_baseline_references()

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
    _write_csv(
        run_dir / "comparacao_baselines.csv",
        list(refs["resumo_run02"]) + list(refs["resumo_run03"]),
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

    # OOD UltraHard por execucao + agregado + baselines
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
                "n_passam_D4": oa["n_passam_D4"], "fracao_passam_D4": oa["fracao_passam_D4"],
            }
        )
    for name, val in baseline_reps.items():
        o = val["ood"]
        ood_sum_rows.append(
            {
                "model": name, "n_execucoes": 1,
                "auc_standard_mean": o["auc_standard"], "auc_standard_std": 0.0,
                "auc_hard_mean": o["auc_hard"], "auc_hard_std": 0.0,
                "auc_ultrahard_mean": o["auc_ultrahard"], "auc_ultrahard_std": 0.0,
                "auc_ultrahard_core_mean": o["auc_ultrahard_core"],
                "auc_all_mean": o["auc_all"],
                "auc_subtle_noise_mean": o["auc_by_kind"].get("ood_subtle_noise"),
                "auc_chimera_mean": o["auc_by_kind"].get("ood_chimera_interp"),
                "auc_cross_tree_mean": o["auc_by_kind"].get("ood_cross_tree"),
                "base_ancestry_error_mean": o["risk_coverage"]["1.0"]["ancestry_error"],
                "reduction_ancestry_80_mean": o["reduction_at_80"]["ancestry_error_reduction"],
                "reduction_lca_80_mean": o["reduction_at_80"]["lca_mae_reduction"],
                "n_passam_D4": int(
                    o["auc_ultrahard"] >= 0.85 and o["reduction_at_80"]["ancestry_error_reduction"] >= 0.45
                ),
                "fracao_passam_D4": float(
                    o["auc_ultrahard"] >= 0.85 and o["reduction_at_80"]["ancestry_error_reduction"] >= 0.45
                ),
            }
        )
    _write_csv(run_dir / "ood_ultrahard_resumo.csv", ood_sum_rows, None)

    # Latencia
    lat_rows = []
    for model, ag in post_agg.items():
        for mode, blk in (ag.get("latency_agregado") or {}).items():
            lat_rows.append(
                {"model": model, "mode": mode, "us_per_query_mean": blk["mean"], "us_per_query_std": blk["std"]}
            )
    for name, val in baseline_reps.items():
        for mode, blk in val["latency"].items():
            lat_rows.append(
                {"model": name, "mode": mode, "us_per_query_mean": blk["us_per_query"], "us_per_query_std": 0.0}
            )
    _write_csv(run_dir / "latencia_cpu.csv", lat_rows, None)

    # Ops por consulta
    ops_rows = []
    for model, ag in post_agg.items():
        ops = ag.get("ops_agregado") or {}
        ops_rows.append(
            {
                "model": model, "is_loop": ag.get("is_loop", True), "K": ops.get("K"),
                "core_nnz_mean": ops.get("core_nnz_mean"), "nnz_in_mean": ops.get("nnz_in_mean"),
                "fixed_adds_mean": ops.get("fixed_adds_mean"),
                "per_step_adds_mean": ops.get("per_step_adds_mean"),
                "adds_subs_R8_mean": ops.get("adds_subs_R8_mean"),
                "shifts_R8_mean": ops.get("shifts_R8_mean"),
                "effective_kb_mean": ops.get("effective_kb_mean"),
                "bits_pct_vs_euc64_mean": ops.get("bits_pct_vs_euc64_mean"),
            }
        )
        for key, p in (ag.get("parada_adaptativa_resumo") or {}).items():
            ops_rows.append(
                {
                    "model": model, "is_loop": True, "K": ops.get("K"), "eps_adapt": float(key),
                    "mean_steps_mean": p["mean_steps"]["mean"],
                    "adds_subs_R8_mean": p["adds_subs_est_mean"]["mean"],
                    "shifts_R8_mean": p["shifts_est_mean"]["mean"],
                }
            )
    for name, val in baseline_reps.items():
        ops = val["ops"]
        ops_rows.append(
            {
                "model": name, "is_loop": ops.get("is_loop"), "K": ops.get("K"),
                "core_nnz_mean": ops.get("core_nnz"), "nnz_in_mean": ops.get("nnz_in"),
                "fixed_adds_mean": ops.get("fixed_adds"),
                "per_step_adds_mean": ops.get("per_step_adds"),
                "adds_subs_R8_mean": ops.get("adds_subs_R8"),
                "shifts_R8_mean": ops.get("shifts_R8"),
                "effective_kb_mean": ops.get("effective_kb"),
                "bits_pct_vs_euc64_mean": ops.get("bits_pct_vs_euc64"),
            }
        )
    _write_csv(run_dir / "ops_por_consulta.csv", ops_rows, None)

    crit_rows = [
        {"criterio": "A4", "confirmado": criterion_A4["confirmado"], "regra": criterion_A4["regra"]},
        {"criterio": "B4", "confirmado": criterion_B4["confirmado"], "regra": criterion_B4["regra"]},
        {"criterio": "C4", "confirmado": criterion_C4["confirmado"], "regra": criterion_C4["regra"]},
        {"criterio": "D4", "confirmado": criterion_D4["confirmado"], "regra": criterion_D4["regra"]},
    ]
    _write_csv(run_dir / "criterios_run04.csv", crit_rows, None)

    # --- 7. Integridade e JSON ---
    wall_total = time.perf_counter() - wall_start
    prev_after = _prev_results_snapshot()
    payload = {
        "experimento": "EXP-002-atrator-hiperbolico-laco",
        "run": RUN,
        "descricao": (
            "EXP-002 run_04: Shift-Sat impar 1-Lipschitz, Sparse-CSD-Banach (K=3/7), "
            "leitura radial CSD-2 por coordenada, perda Gromov-LCA, OOD-UltraHard "
            "(subtle/chimera/cross-tree) e portao relacional."
        ),
        "teoria": "docs/teoria/02_atrator_hiperbolico_ternario_delta.md",
        "hipotese": "experimentos/EXP-002-atrator-hiperbolico-laco/hipotese_run04.md",
        "timestamp_inicio": timestamp_inicio,
        "timestamp_conclusao": _utc_now(),
        "tempo_execucao_segundos": float(wall_total),
        "tempo_treino_wall_segundos": float(train_wall),
        "tempo_pos_treino_wall_segundos": float(post_wall),
        "tempo_baselines_wall_segundos": float(base_wall),
        "git_commit_inicio": base._get_git_commit(),
        "git_commit_fim": base._get_git_commit(),
        "seeds": SEEDS,
        "hardware": base._hardware_info(),
        "versoes_bibliotecas": base._library_versions(),
        "hiperparametros": {
            "steps": DEFAULT_STEPS,
            "lr": RUN04_LR,
            "warmup_lr_steps": 25,
            "lr_min": 0.008,
            "grad_clip_norm": 2.0,
            "optimizer": "AdamW(weight_decay=0.01)",
            "quant_warmup_steps": 60,
            "readout_anneal_start": 200,
            "batch_dist_pairs": 2048,
            "batch_anc_pairs": 512,
            "estratos_dist": {"local_d_le_2": 0.30, "ancestral_descendente": 0.30, "uniforme": 0.40},
            "lambda_anc": LAMBDA_ANC_04,
            "lambda_root": LAMBDA_ROOT_04,
            "lambda_rad": LAMBDA_RAD_04,
            "lambda_eq": LAMBDA_EQ_04,
            "lambda_gromov": LAMBDA_GROMOV_04,
            "radial_floor": 0.65,
            "radial_ceil": 0.95,
            "Lambda_tangente": 4.0,
            "damping_p": 1,
            "perda_distorcao": "L1 relativa (|d_hat-d_true|/max(d_true,1))",
            "init_sparse": {"shift_in_log2": 1.0, "k1": -2.0, "dk": 2.0, "s": 1.0},
            "w_CSD_K3": {"n0": 0, "n1": "2^0-2^-4", "n2": "2^-1-2^-5", "n3": "2^-2+2^-4"},
            "w_CSD_K7": {"n4": "2^-2-2^-6", "n5": "2^-3+2^-4", "n6": "2^-3+2^-5", "n7": "2^-3"},
            "tau0_parada": 1.0,
            "eps_parada": EPS_VALUES,
            "R_extrapolacao": EXTRAP_ITERS,
            "dims_hip": DIMS_HYP,
            "curvaturas": CURVATURES,
            "arvores": TREES,
            "seeds": SEEDS,
            "modelos_novos": NEW_MODELS,
            "controle": SV4,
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
        "comparacao_baselines": refs,
        "criterios": {"A4": criterion_A4, "B4": criterion_B4, "C4": criterion_C4, "D4": criterion_D4},
        "pos_treino": {
            "modelos": POST_MODELS,
            "execucoes": post_runs,
            "agregado_por_modelo": post_agg,
        },
        "ood_ultrahard_baselines": baseline_reps,
        "arquivos_gerados": [
            "resultado_exp002_run_04.json",
            "resultados_por_execucao.csv", "resultados_selecionados.csv", "selecao_curvatura.csv",
            "resumo_por_modelo_dim_arvore.csv", "resumo_por_modelo_dim.csv", "comparacao_baselines.csv",
            "extrapolacao_r8_para_r32.csv", "extrapolacao_r8_para_r128.csv", "extrapolacao_curvas.csv",
            "parada_adaptativa_resumo.csv", "parada_adaptativa_por_execucao.csv",
            "parada_adaptativa_por_profundidade.csv", "zero_delta.csv",
            "ood_ultrahard_por_execucao.csv", "ood_ultrahard_resumo.csv", "latencia_cpu.csv",
            "ops_por_consulta.csv", "criterios_run04.csv",
            "grafico_01_precisao_e_variancia_run04.png",
            "grafico_02_extrapolacao_16x_sparse_csd.png",
            "grafico_03_parada_delta_e_ops.png",
            "grafico_04_ood_ultrahard_e_risco_cobertura.png",
        ],
    }
    payload = _sanitize_json(payload)
    with open(json_path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2, allow_nan=False)
    print(f"JSON salvo em {json_path}", flush=True)

    # --- 8. Graficos ---
    try:
        from . import plot_run04

        plot_run04.plot_01(payload, run_dir / "grafico_01_precisao_e_variancia_run04.png")
        plot_run04.plot_02(payload, run_dir / "grafico_02_extrapolacao_16x_sparse_csd.png")
        plot_run04.plot_03(payload, run_dir / "grafico_03_parada_delta_e_ops.png")
        plot_run04.plot_04(payload, run_dir / "grafico_04_ood_ultrahard_e_risco_cobertura.png")
        print("4 graficos gerados", flush=True)
    except Exception as exc:  # pragma: no cover
        print(f"[aviso] falha ao gerar graficos: {type(exc).__name__}: {exc}", flush=True)

    print(
        f"Concluido em {wall_total:.1f}s | A4={criterion_A4['confirmado']} "
        f"B4={criterion_B4['confirmado']} C4={criterion_C4['confirmado']} "
        f"D4={criterion_D4['confirmado']}",
        flush=True,
    )


if __name__ == "__main__":
    main()
