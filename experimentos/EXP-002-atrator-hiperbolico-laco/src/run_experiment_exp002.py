"""Orquestrador da rodada run_01 do EXP-002 (Hyp-T3-Loop).

Grade completa:
  - Hyp-T3-Loop-R2 / R4 / R8 : d in {16,32}, c in {0.05,0.1,0.25,0.5}
  - Hyp-T3-Shift-Static (R=1): d in {16,32}, c in {0.05,0.1,0.25,0.5}
  - Euc-FP32-Loop-R4         : d=16 (ablacao euclidiana FP32 do laco)
  - Euc-FP32-Static          : d=64 (referencia 24.5 KB da EXP-001, retreinada)
  - 4 arvores x 3 seeds = 408 execucoes de treino + 24 execucoes de pos-treino.

Uso:
    python -m src.run_experiment_exp002 --workers 8 --budget-seconds 1200
"""

from __future__ import annotations

import os

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")

import argparse
import concurrent.futures as cf
import csv
import hashlib
import json
import math
import multiprocessing as mp
import platform
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import torch

from .exp001_bridge import generate_all_trees
from .train_exp002 import (
    LAMBDA_SAT,
    LAMBDA_TANGENT,
    SAT_THRESHOLD,
    configure_deterministic_torch,
    post_training_evaluate,
    train_and_evaluate_single_exp002,
)

EXPERIMENT = "EXP-002-atrator-hiperbolico-laco"
RUN = "run_01"
SEEDS = [42, 137, 2026]
TREES = ["bal_b2_L8", "bal_b3_L6", "bal_b4_L5", "irregular_n600"]
DIMS_HYP = [16, 32]
CURVATURES = [0.05, 0.1, 0.25, 0.5]
LOOP_MODELS = ["Hyp-T3-Loop-R2", "Hyp-T3-Loop-R4", "Hyp-T3-Loop-R8"]
STATIC_HYP = "Hyp-T3-Shift-Static"
EUC_LOOP = "Euc-FP32-Loop-R4"
EUC_STATIC = "Euc-FP32-Static"
MODEL_ORDER = [EUC_STATIC, EUC_LOOP, STATIC_HYP] + LOOP_MODELS
EPS_VALUES = [0.01, 0.03, 0.05, 0.10]
EXTRAP_ITERS = 32
DEFAULT_STEPS = 300
DEFAULT_LR = 2e-2
DEFAULT_BATCH_DIST = 2048
DEFAULT_BATCH_ANC = 512

EXP_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = EXP_DIR.parents[1]
EXP001_DIR = REPO_ROOT / "experimentos" / "EXP-001-tropical-ternario-hiperbolico"
DEFAULT_RUN_DIR = EXP_DIR / "resultados" / RUN

_WORKER_TREES: Optional[Dict[str, Any]] = None


# ---------------------------------------------------------------------------
# Utilidades gerais
# ---------------------------------------------------------------------------


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sanitize_json(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {str(k): _sanitize_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_sanitize_json(v) for v in obj]
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        fv = float(obj)
        if not math.isfinite(fv):
            return None
        return fv
    if isinstance(obj, Path):
        return str(obj)
    return obj


def _finite_values(rows: List[Dict[str, Any]], key: str) -> List[float]:
    vals: List[float] = []
    for r in rows:
        v = r.get(key)
        if v is None:
            continue
        try:
            fv = float(v)
        except (TypeError, ValueError):
            continue
        if math.isfinite(fv):
            vals.append(fv)
    return vals


def _mean_std(values: List[float]) -> Tuple[Optional[float], Optional[float]]:
    if not values:
        return None, None
    arr = np.asarray(values, dtype=np.float64)
    return float(np.mean(arr)), float(np.std(arr, ddof=0))


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1_048_576), b""):
            h.update(chunk)
    return h.hexdigest()


def _sha256_tree(root: Path) -> Dict[str, str]:
    if not root.exists():
        return {}
    out: Dict[str, str] = {}
    for p in sorted(root.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts:
            out[p.relative_to(REPO_ROOT).as_posix()] = _sha256_file(p)
    return out


def _git(args: List[str]) -> str:
    try:
        proc = subprocess.run(
            ["git", *args],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        return proc.stdout.strip()
    except Exception as exc:  # pragma: no cover
        return f"erro_git: {exc}"


def _get_git_commit() -> Optional[str]:
    out = _git(["rev-parse", "HEAD"])
    return out if out and not out.startswith("erro_git") else None


def _exp001_snapshot() -> Dict[str, Any]:
    status = _git(
        [
            "status",
            "--porcelain",
            "--",
            "experimentos/EXP-001-tropical-ternario-hiperbolico",
        ]
    )
    run01 = EXP001_DIR / "resultados" / "run_01"
    run02 = EXP001_DIR / "resultados" / "run_02"
    return {
        "git_status_exp001": status,
        "git_status_exp001_limpo": status == "",
        "git_commit_atual": _get_git_commit(),
        "sha256_run_01": _sha256_tree(run01),
        "sha256_run_02": _sha256_tree(run02),
    }


def _hardware_info() -> Dict[str, Any]:
    return {
        "platform": platform.platform(),
        "processor": platform.processor() or os.environ.get("PROCESSOR_IDENTIFIER"),
        "machine": platform.machine(),
        "cpu_count": os.cpu_count(),
        "python_version": platform.python_version(),
        "python_executable": sys.executable,
    }


def _library_versions() -> Dict[str, str]:
    versions = {
        "torch": torch.__version__,
        "numpy": np.__version__,
    }
    try:
        import scipy

        versions["scipy"] = scipy.__version__
    except Exception:
        pass
    try:
        import matplotlib

        versions["matplotlib"] = matplotlib.__version__
    except Exception:
        pass
    return versions


def _write_csv(
    path: Path,
    rows: List[Dict[str, Any]],
    preferred_columns: Optional[List[str]] = None,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    cols: List[str] = []
    if preferred_columns:
        for c in preferred_columns:
            if any(c in r for r in rows):
                cols.append(c)
    for r in rows:
        for k in r.keys():
            if k not in cols:
                cols.append(k)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        writer.writeheader()
        for r in rows:
            out: Dict[str, Any] = {}
            for c in cols:
                v = r.get(c)
                if isinstance(v, (dict, list, tuple)):
                    v = json.dumps(
                        _sanitize_json(v), ensure_ascii=False, separators=(",", ":")
                    )
                elif isinstance(v, (np.floating, float)):
                    fv = float(v)
                    v = fv if math.isfinite(fv) else ""
                elif isinstance(v, (np.integer,)):
                    v = int(v)
                elif isinstance(v, (np.bool_,)):
                    v = bool(v)
                elif v is None:
                    v = ""
                out[c] = v
            writer.writerow(out)


# ---------------------------------------------------------------------------
# Workers
# ---------------------------------------------------------------------------


def _worker_init() -> None:
    configure_deterministic_torch()
    global _WORKER_TREES
    if _WORKER_TREES is None:
        _WORKER_TREES = generate_all_trees()


def _get_tree(name: str) -> Any:
    global _WORKER_TREES
    if _WORKER_TREES is None:
        _WORKER_TREES = generate_all_trees()
    return _WORKER_TREES[name]


def _run_train_task(cfg: Dict[str, Any]) -> Dict[str, Any]:
    configure_deterministic_torch()
    tree = _get_tree(cfg["tree"])
    row = train_and_evaluate_single_exp002(
        model_name=cfg["model"],
        tree=tree,
        hidden_dim=int(cfg["dim"]),
        c=float(cfg["c"]),
        seed=int(cfg["seed"]),
        steps=int(cfg.get("steps", DEFAULT_STEPS)),
        lr=float(cfg.get("lr", DEFAULT_LR)),
        batch_dist_pairs=int(cfg.get("batch_dist_pairs", DEFAULT_BATCH_DIST)),
        batch_anc_pairs=int(cfg.get("batch_anc_pairs", DEFAULT_BATCH_ANC)),
    )
    row["origem"] = "treinado_exp002_run_01"
    return row


def _run_post_task(cfg: Dict[str, Any]) -> Dict[str, Any]:
    configure_deterministic_torch()
    tree = _get_tree(cfg["tree"])
    row, model = train_and_evaluate_single_exp002(
        model_name=cfg["model"],
        tree=tree,
        hidden_dim=int(cfg["dim"]),
        c=float(cfg["c"]),
        seed=int(cfg["seed"]),
        steps=int(cfg.get("steps", DEFAULT_STEPS)),
        lr=float(cfg.get("lr", DEFAULT_LR)),
        batch_dist_pairs=int(cfg.get("batch_dist_pairs", DEFAULT_BATCH_DIST)),
        batch_anc_pairs=int(cfg.get("batch_anc_pairs", DEFAULT_BATCH_ANC)),
        return_model=True,
    )
    post = post_training_evaluate(
        model=model,
        tree=tree,
        seed=int(cfg["seed"]),
        eps_values=list(cfg.get("eps_values", EPS_VALUES)),
        extrap_iters=int(cfg.get("extrap_iters", EXTRAP_ITERS)),
    )
    post["model"] = cfg["model"]
    post["c"] = float(cfg["c"])
    post["validacao_reprodutividade"] = {
        "mAP_diff": abs(
            float(post["R8_referencia"]["mAP_hard"]) - float(row["mAP_hard"])
        ),
        "distortion_val_diff": abs(
            float(post["R8_referencia"]["distortion_val_hard"])
            - float(row["distortion_val_hard"])
        ),
        "lca_diff": abs(
            float(post["R8_referencia"]["lca_mae"]) - float(row["lca_mae"])
        ),
    }
    return post


# ---------------------------------------------------------------------------
# Grade e analise
# ---------------------------------------------------------------------------


def build_train_tasks() -> List[Dict[str, Any]]:
    tasks: List[Dict[str, Any]] = []
    for model in LOOP_MODELS + [STATIC_HYP]:
        for tree in TREES:
            for dim in DIMS_HYP:
                for c in CURVATURES:
                    for seed in SEEDS:
                        tasks.append(
                            {
                                "model": model,
                                "tree": tree,
                                "dim": int(dim),
                                "c": float(c),
                                "seed": int(seed),
                            }
                        )
    for tree in TREES:
        for seed in SEEDS:
            tasks.append(
                {
                    "model": EUC_LOOP,
                    "tree": tree,
                    "dim": 16,
                    "c": 0.0,
                    "seed": int(seed),
                }
            )
            tasks.append(
                {
                    "model": EUC_STATIC,
                    "tree": tree,
                    "dim": 64,
                    "c": 0.0,
                    "seed": int(seed),
                }
            )
    return tasks


def _same_c(a: Optional[float], b: Optional[float]) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return abs(float(a) - float(b)) <= 1e-12


def summarize_rows(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not rows:
        return {"n": 0}
    first = rows[0]
    out: Dict[str, Any] = {
        "n": len(rows),
        "nan_count": int(sum(1 for r in rows if r.get("nan_detected"))),
    }
    metric_keys = [
        "mAP_hard",
        "distortion_val_hard",
        "distortion_all_hard",
        "ancestry_auc_val_hard",
        "lca_mae",
        "dist_tree_mae",
        "r_tilde",
        "r_med",
        "r_hyp_from_rmed",
        "chi",
        "eta_bit",
        "final_loss",
        "elapsed_sec",
    ]
    for key in metric_keys:
        vals = _finite_values(rows, key)
        m, s = _mean_std(vals)
        out[f"{key}_mean"] = m
        out[f"{key}_std"] = s
    for key in [
        "n_weights",
        "theoretical_weight_bits",
        "effective_bits",
        "effective_kb",
        "matrix_muls",
        "scalar_muls",
        "total_layer_muls",
        "shifts",
        "shifts_projection",
        "shifts_core",
        "shifts_damping",
        "rms_shifts",
        "total_shifts",
        "adds_subs",
        "max_cmps",
        "bias_bits",
        "exponent_bits",
    ]:
        out[key] = first.get(key)
    wz = _finite_values(rows, "weight_zero_fraction")
    out["weight_zero_fraction_mean"], out["weight_zero_fraction_std"] = _mean_std(wz)
    return out


def analyze_curvature_selection(
    results: List[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], Dict[Tuple[str, str, int], Dict[str, Any]]]:
    records: List[Dict[str, Any]] = []
    lookup: Dict[Tuple[str, str, int], Dict[str, Any]] = {}
    for model in MODEL_ORDER:
        model_rows = [r for r in results if r["model"] == model]
        if not model_rows:
            continue
        dims = sorted({int(r["dim"]) for r in model_rows})
        for tree in TREES:
            for dim in dims:
                grp = [
                    r
                    for r in model_rows
                    if r["tree"] == tree and int(r["dim"]) == dim
                ]
                if not grp:
                    continue
                c_vals: List[Optional[float]] = sorted(
                    {float(r["c"]) for r in grp if r.get("c") is not None}
                )
                if not c_vals:
                    c_vals = [None]
                tabela: List[Dict[str, Any]] = []
                for c in c_vals:
                    cgrp = [r for r in grp if _same_c(r.get("c"), c)]
                    if not cgrp:
                        continue
                    summ = summarize_rows(cgrp)
                    J = float(
                        summ["mAP_hard_mean"]
                        - 0.5 * summ["distortion_val_hard_mean"]
                    )
                    entry = {"c": c, "J": J, **summ}
                    tabela.append(entry)

                def key_J(e: Dict[str, Any]) -> Tuple[Any, ...]:
                    c = e.get("c")
                    ck = -float(c) if c is not None else 0.0
                    return (
                        float(e["J"]),
                        float(e["mAP_hard_mean"]),
                        -float(e["distortion_val_hard_mean"]),
                        float(e["ancestry_auc_val_hard_mean"]),
                        ck,
                    )

                def key_M(e: Dict[str, Any]) -> Tuple[Any, ...]:
                    c = e.get("c")
                    ck = -float(c) if c is not None else 0.0
                    return (
                        float(e["mAP_hard_mean"]),
                        -float(e["distortion_val_hard_mean"]),
                        float(e["ancestry_auc_val_hard_mean"]),
                        ck,
                    )

                best_J = max(tabela, key=key_J)
                best_M = max(tabela, key=key_M)
                rec = {
                    "model": model,
                    "tree": tree,
                    "dim": int(dim),
                    "c_star_J": best_J["c"],
                    "c_star_mAP": best_M["c"],
                    "J_star": best_J["J"],
                    "mAP_hard_mean_c_star_J": best_J["mAP_hard_mean"],
                    "distortion_val_hard_mean_c_star_J": best_J[
                        "distortion_val_hard_mean"
                    ],
                    "ancestry_auc_val_hard_mean_c_star_J": best_J[
                        "ancestry_auc_val_hard_mean"
                    ],
                    "lca_mae_mean_c_star_J": best_J["lca_mae_mean"],
                    "mAP_hard_mean_c_star_mAP": best_M["mAP_hard_mean"],
                    "distortion_val_hard_mean_c_star_mAP": best_M[
                        "distortion_val_hard_mean"
                    ],
                    "ancestry_auc_val_hard_mean_c_star_mAP": best_M[
                        "ancestry_auc_val_hard_mean"
                    ],
                    "lca_mae_mean_c_star_mAP": best_M["lca_mae_mean"],
                    "tabela_curvaturas": tabela,
                }
                records.append(rec)
                lookup[(model, tree, int(dim))] = rec
    return records, lookup


def build_selected_rows(
    results: List[Dict[str, Any]],
    lookup: Dict[Tuple[str, str, int], Dict[str, Any]],
) -> List[Dict[str, Any]]:
    selected: List[Dict[str, Any]] = []
    for r in results:
        key = (r["model"], r["tree"], int(r["dim"]))
        rec = lookup.get(key)
        if rec is None:
            continue
        c_star = rec["c_star_J"]
        if not _same_c(r.get("c"), c_star):
            continue
        row = dict(r)
        row["c_star_J"] = c_star
        row["c_star_mAP"] = rec["c_star_mAP"]
        selected.append(row)
    return selected


def group_selected_summaries(
    selected: List[Dict[str, Any]],
    lookup: Dict[Tuple[str, str, int], Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    tree_dim: List[Dict[str, Any]] = []
    for model in MODEL_ORDER:
        model_rows = [r for r in selected if r["model"] == model]
        if not model_rows:
            continue
        dims = sorted({int(r["dim"]) for r in model_rows})
        for dim in dims:
            for tree in TREES:
                grp = [
                    r
                    for r in model_rows
                    if r["tree"] == tree and int(r["dim"]) == dim
                ]
                if not grp:
                    continue
                rec = lookup[(model, tree, dim)]
                summ = summarize_rows(grp)
                tree_dim.append(
                    {
                        "model": model,
                        "dim": int(dim),
                        "tree": tree,
                        "c_star_J": rec["c_star_J"],
                        "c_star_mAP": rec["c_star_mAP"],
                        **summ,
                    }
                )

    model_dim: List[Dict[str, Any]] = []
    for model in MODEL_ORDER:
        model_rows = [r for r in selected if r["model"] == model]
        if not model_rows:
            continue
        dims = sorted({int(r["dim"]) for r in model_rows})
        for dim in dims:
            grp = [r for r in model_rows if int(r["dim"]) == dim]
            if not grp:
                continue
            summ = summarize_rows(grp)
            c_by_tree = {
                tree: lookup[(model, tree, dim)]["c_star_J"] for tree in TREES
            }
            cmap_by_tree = {
                tree: lookup[(model, tree, dim)]["c_star_mAP"] for tree in TREES
            }
            model_dim.append(
                {
                    "model": model,
                    "dim": int(dim),
                    "c_star_J_por_arvore": c_by_tree,
                    "c_star_mAP_por_arvore": cmap_by_tree,
                    **summ,
                }
            )
    return tree_dim, model_dim


def _find_summary(
    entries: List[Dict[str, Any]],
    model: str,
    dim: Optional[int] = None,
    tree: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    for e in entries:
        if e.get("model") != model:
            continue
        if dim is not None and int(e.get("dim", -1)) != int(dim):
            continue
        if tree is not None and e.get("tree") != tree:
            continue
        return e
    return None


def compute_criterion_A(
    model_dim: List[Dict[str, Any]],
    tree_dim: List[Dict[str, Any]],
) -> Dict[str, Any]:
    ref = _find_summary(model_dim, EUC_STATIC, 64)
    if ref is None:
        return {"avaliado": False, "motivo": "referencia Euc-FP32-Static d=64 ausente"}
    ref_map = float(ref["mAP_hard_mean"])
    ref_dist = float(ref["distortion_val_hard_mean"])
    ref_kb = float(ref["effective_kb"])
    details: List[Dict[str, Any]] = []
    any_pass = False
    any_pass_tree = False
    for model in LOOP_MODELS:
        for dim in DIMS_HYP:
            loop = _find_summary(model_dim, model, dim)
            static = _find_summary(model_dim, STATIC_HYP, dim)
            if loop is None or static is None:
                continue
            loop_map = float(loop["mAP_hard_mean"])
            loop_dist = float(loop["distortion_val_hard_mean"])
            static_map = float(static["mAP_hard_mean"])
            static_dist = float(static["distortion_val_hard_mean"])
            kb = float(loop["effective_kb"])
            kb_pct = 100.0 * kb / ref_kb
            limite_bits = 1.5 if dim == 16 else 3.0
            elegivel_bits = kb_pct < limite_bits
            mul_zero = int(loop["total_layer_muls"]) == 0
            supera_mAP = loop_map > static_map + 1e-12
            if static_dist > 1e-12:
                reducao_pct = 100.0 * (static_dist - loop_dist) / static_dist
            else:
                reducao_pct = None
            reduz_35 = loop_dist <= 0.65 * static_dist + 1e-12
            alternativa = (
                loop_dist <= 0.22 + 1e-12 and loop_map >= 0.8654 - 1e-12
            )
            passa = bool(
                elegivel_bits and mul_zero and supera_mAP and (reduz_35 or alternativa)
            )
            any_pass = any_pass or passa
            per_tree: List[Dict[str, Any]] = []
            for tree in TREES:
                lp = _find_summary(tree_dim, model, dim, tree)
                sp = _find_summary(tree_dim, STATIC_HYP, dim, tree)
                if lp is None or sp is None:
                    continue
                l_map = float(lp["mAP_hard_mean"])
                l_dist = float(lp["distortion_val_hard_mean"])
                s_map = float(sp["mAP_hard_mean"])
                s_dist = float(sp["distortion_val_hard_mean"])
                t_reduz = l_dist <= 0.65 * s_dist + 1e-12
                t_alt = l_dist <= 0.22 + 1e-12 and l_map >= 0.8654 - 1e-12
                t_pass = bool(
                    elegivel_bits
                    and mul_zero
                    and (l_map > s_map + 1e-12)
                    and (t_reduz or t_alt)
                )
                any_pass_tree = any_pass_tree or t_pass
                per_tree.append(
                    {
                        "tree": tree,
                        "mAP_loop": l_map,
                        "distortion_loop": l_dist,
                        "mAP_static": s_map,
                        "distortion_static": s_dist,
                        "reducao_dist_pct": (
                            100.0 * (s_dist - l_dist) / s_dist
                            if s_dist > 1e-12
                            else None
                        ),
                        "passa": t_pass,
                    }
                )
            details.append(
                {
                    "model": model,
                    "dim": int(dim),
                    "effective_kb": kb,
                    "bits_pct_vs_euc64": kb_pct,
                    "limite_bits_pct": limite_bits,
                    "elegivel_bits": bool(elegivel_bits),
                    "mul_zero": mul_zero,
                    "mAP_loop": loop_map,
                    "mAP_static": static_map,
                    "distortion_loop": loop_dist,
                    "distortion_static": static_dist,
                    "supera_mAP_static": bool(supera_mAP),
                    "reducao_dist_pct": reducao_pct,
                    "reducao_dist_ge_35pct": bool(reduz_35),
                    "alternativa_dist_le_0_22_e_mAP_ge_0_8654": bool(alternativa),
                    "passa": passa,
                    "n_arvores_passam": int(sum(1 for t in per_tree if t["passa"])),
                    "n_arvores": len(per_tree),
                    "por_arvore": per_tree,
                }
            )
    return {
        "avaliado": True,
        "confirmado": bool(any_pass),
        "confirmado_em_alguma_arvore": bool(any_pass_tree),
        "regra": (
            "Algum Hyp-T3-Loop em d=16 (<1.5% bits de Euc-FP32 d=64) ou d=32 (<3%), "
            "MUL=0, supera Hyp-T3-Shift-Static na mesma d em mAP e reduz distorcao val "
            "em >=35% (ou distorcao <=0.22 com mAP >=0.8654)."
        ),
        "referencia_euc_fp32_d64": {
            "mAP_hard_mean": ref_map,
            "distortion_val_hard_mean": ref_dist,
            "effective_kb": ref_kb,
            "lca_mae_mean": ref.get("lca_mae_mean"),
            "ancestry_auc_val_hard_mean": ref.get("ancestry_auc_val_hard_mean"),
        },
        "detalhes": details,
    }


def aggregate_post_training(
    post_runs: List[Dict[str, Any]],
) -> Dict[str, Any]:
    if not post_runs:
        return {}
    n = len(post_runs)
    lambdas = [float(r["extrapolacao"]["lambda_hat"]) for r in post_runs]
    maxnorm32 = [
        float(r["extrapolacao"]["max_norm_inf_t32"]) for r in post_runs
    ]
    maxnormall = [
        float(r["extrapolacao"]["max_norm_inf_todos_t"]) for r in post_runs
    ]
    drops = [
        float(r["extrapolacao"]["queda_mAP_t8_para_t32"]) for r in post_runs
    ]
    map8 = [float(r["extrapolacao"]["mAP_t8"]) for r in post_runs]
    map32 = [float(r["extrapolacao"]["mAP_t32"]) for r in post_runs]
    dist8 = [float(r["extrapolacao"]["distortion_t8"]) for r in post_runs]
    dist32 = [float(r["extrapolacao"]["distortion_t32"]) for r in post_runs]

    def ms_block(vals: List[float]) -> Dict[str, Any]:
        m, s = _mean_std(vals)
        return {
            "mean": m,
            "std": s,
            "min": float(min(vals)) if vals else None,
            "max": float(max(vals)) if vals else None,
            "n": len(vals),
        }

    all_norm_ok = all(
        bool(r["extrapolacao"]["max_norm_ok"]) for r in post_runs
    ) and all(v <= LAMBDA_TANGENT + 1e-6 for v in maxnormall)
    all_lambda_neg = all(v < 0.0 for v in lambdas)
    all_drop_ok = all(v <= 0.02 + 1e-12 for v in drops)

    extrap_summary = {
        "n_execucoes": n,
        "R_treino": 8,
        "R_teste": EXTRAP_ITERS,
        "Lambda": LAMBDA_TANGENT,
        "lambda_hat": ms_block(lambdas),
        "lambda_hat_negativo_em_todas": bool(all_lambda_neg),
        "fracao_lambda_negativo": float(np.mean([v < 0.0 for v in lambdas])),
        "max_norm_inf_t32": ms_block(maxnorm32),
        "max_norm_inf_todos_t": ms_block(maxnormall),
        "norm_bound_ok_em_todas": bool(all_norm_ok),
        "queda_mAP_t8_para_t32": ms_block(drops),
        "queda_mAP_ok_em_todas": bool(all_drop_ok),
        "mAP_t8": ms_block(map8),
        "mAP_t32": ms_block(map32),
        "distortion_t8": ms_block(dist8),
        "distortion_t32": ms_block(dist32),
    }

    metric_keys = [
        "delta_l1_por_t",
        "rho_por_t",
        "norm_inf_por_t",
        "mAP_por_t",
        "distortion_por_t",
    ]

    def curves_for(subset: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
        curves: Dict[str, List[Dict[str, Any]]] = {}
        for key in metric_keys:
            per_t: List[Dict[str, Any]] = []
            for i in range(EXTRAP_ITERS):
                vals = [float(r["extrapolacao"][key][i]) for r in subset]
                m, s = _mean_std(vals)
                per_t.append(
                    {
                        "t": i + 1,
                        "mean": m,
                        "std": s,
                        "min": float(min(vals)) if vals else None,
                        "max": float(max(vals)) if vals else None,
                    }
                )
            curves[key] = per_t
        return curves

    curves_all = curves_for(post_runs)
    curves_by_dim: Dict[str, Any] = {}
    for dim in DIMS_HYP:
        sub = [r for r in post_runs if int(r["dim"]) == dim]
        if sub:
            curves_by_dim[str(dim)] = curves_for(sub)

    adaptive_summary: Dict[str, Dict[str, Any]] = {}
    for eps in EPS_VALUES:
        key = f"{eps:.2f}"
        entries = [r["parada_adaptativa"][key] for r in post_runs]
        steps = [float(e["mean_steps"]) for e in entries]
        savings = [float(e["savings_fraction"]) for e in entries]
        maps = [float(e["mAP_hard"]) for e in entries]
        map_drops = [float(e["mAP_drop_vs_R8"]) for e in entries]
        dists = [float(e["distortion_val_hard"]) for e in entries]
        lcas = [float(e["lca_mae"]) for e in entries]
        core_ops = [int(e["core_ops"]) for e in entries]
        spear = [
            float(e["spearman_depth_steps"])
            for e in entries
            if e.get("spearman_depth_steps") is not None
            and math.isfinite(float(e["spearman_depth_steps"]))
        ]
        pass_runs = sum(
            1
            for e in entries
            if float(e["savings_fraction"]) >= 0.30 - 1e-12
            and float(e["mAP_drop_vs_R8"]) <= 0.015 + 1e-12
        )
        adaptive_summary[key] = {
            "eps": float(eps),
            "n_execucoes": n,
            "mean_steps": ms_block(steps),
            "savings_fraction": ms_block(savings),
            "mAP_hard": ms_block(maps),
            "distortion_val_hard": ms_block(dists),
            "lca_mae": ms_block(lcas),
            "mAP_drop_vs_R8": ms_block(map_drops),
            "core_ops": ms_block([float(v) for v in core_ops]),
            "spearman_depth_steps": {
                "n_finitos": len(spear),
                "mean": float(np.mean(spear)) if spear else None,
                "std": float(np.std(spear, ddof=0)) if spear else None,
                "min": float(min(spear)) if spear else None,
                "max": float(max(spear)) if spear else None,
            },
            "n_execucoes_passam_economia_30_e_perda_0_015": int(pass_runs),
            "fracao_execucoes_passam_economia_30_e_perda_0_015": float(
                pass_runs / n
            ),
        }

    by_depth: List[Dict[str, Any]] = []
    for eps in EPS_VALUES:
        key = f"{eps:.2f}"
        depths = sorted(
            {
                int(d)
                for r in post_runs
                for d in r["parada_adaptativa"][key]["steps_by_depth"].keys()
            }
        )
        for depth in depths:
            total_count = 0
            weighted_sum = 0.0
            means: List[float] = []
            for r in post_runs:
                dmap = r["parada_adaptativa"][key]["steps_by_depth"]
                if str(depth) in dmap:
                    cnt = int(dmap[str(depth)]["count"])
                    mn = float(dmap[str(depth)]["mean"])
                    total_count += cnt
                    weighted_sum += mn * cnt
                    means.append(mn)
            by_depth.append(
                {
                    "eps": float(eps),
                    "depth": int(depth),
                    "mean_steps_weighted": (
                        float(weighted_sum / total_count) if total_count else None
                    ),
                    "mean_steps_unweighted": (
                        float(np.mean(means)) if means else None
                    ),
                    "count_total": int(total_count),
                    "n_execucoes_com_profundidade": len(means),
                }
            )

    zero_details = []
    for r in post_runs:
        zd = r["zero_delta"]
        zero_details.append(
            {
                "tree": r["tree"],
                "dim": int(r["dim"]),
                "c": r["c"],
                "seed": int(r["seed"]),
                "delta_x_zero": bool(zd["delta_x_zero"]),
                "steps_executed_mean": float(zd["steps_executed_mean"]),
                "steps_executed_sum": int(zd["steps_executed_sum"]),
                "core_ops": int(zd["core_ops"]),
                "core_calls": int(zd["core_calls"]),
                "y_identico_ao_cache": bool(zd["y_identico_ao_cache"]),
            }
        )
    zero_summary = {
        "n_execucoes": n,
        "todos_delta_x_zero": all(z["delta_x_zero"] for z in zero_details),
        "todos_steps_sum_zero": all(z["steps_executed_sum"] == 0 for z in zero_details),
        "todos_core_ops_zero": all(z["core_ops"] == 0 for z in zero_details),
        "todos_core_calls_zero": all(z["core_calls"] == 0 for z in zero_details),
        "todos_y_identico_ao_cache": all(
            z["y_identico_ao_cache"] for z in zero_details
        ),
        "max_core_ops": int(max(z["core_ops"] for z in zero_details)),
        "detalhes": zero_details,
    }

    criterio_B = {
        "confirmado_agregado": bool(
            extrap_summary["norm_bound_ok_em_todas"]
            and extrap_summary["queda_mAP_t8_para_t32"]["mean"] is not None
            and extrap_summary["queda_mAP_t8_para_t32"]["mean"] <= 0.02 + 1e-12
            and extrap_summary["lambda_hat"]["mean"] is not None
            and extrap_summary["lambda_hat"]["mean"] < 0.0
        ),
        "confirmado_todas_execucoes": bool(
            all_norm_ok and all_drop_ok and all_lambda_neg
        ),
        "norm_bound_ok_em_todas": bool(all_norm_ok),
        "lambda_hat_negativo_em_todas": bool(all_lambda_neg),
        "queda_mAP_le_0_02_em_todas": bool(all_drop_ok),
        "regra": (
            "Em R=8 -> R_teste=32: max||h_32||_inf <= Lambda, queda de mAP <= 0.02 "
            "e lambda_hat < 0."
        ),
    }

    eps_elegiveis = [
        float(eps)
        for eps in EPS_VALUES
        if adaptive_summary[f"{eps:.2f}"]["savings_fraction"]["mean"] is not None
        and adaptive_summary[f"{eps:.2f}"]["savings_fraction"]["mean"]
        >= 0.30 - 1e-12
        and adaptive_summary[f"{eps:.2f}"]["mAP_drop_vs_R8"]["mean"] is not None
        and adaptive_summary[f"{eps:.2f}"]["mAP_drop_vs_R8"]["mean"]
        <= 0.015 + 1e-12
    ]
    zero_ok = bool(
        zero_summary["todos_delta_x_zero"]
        and zero_summary["todos_steps_sum_zero"]
        and zero_summary["todos_core_ops_zero"]
    )
    criterio_C = {
        "confirmado": bool(len(eps_elegiveis) > 0 and zero_ok),
        "eps_elegiveis": eps_elegiveis,
        "zero_delta_ok": zero_ok,
        "regra": (
            "Existe eps tal que a parada antecipada reduz iteracoes medias em >=30% "
            "com perda de mAP <=0.015, e Delta x = 0 executa 0 ops de nucleo."
        ),
    }

    return {
        "extrapolacao_resumo": extrap_summary,
        "extrapolacao_curvas": curves_all,
        "extrapolacao_curvas_por_dim": curves_by_dim,
        "parada_adaptativa_resumo": adaptive_summary,
        "parada_adaptativa_por_profundidade": by_depth,
        "zero_delta_resumo": zero_summary,
        "criterio_B": criterio_B,
        "criterio_C": criterio_C,
    }


# ---------------------------------------------------------------------------
# Pipeline principal
# ---------------------------------------------------------------------------


def _run_pool(
    fn: Any,
    tasks: List[Dict[str, Any]],
    workers: int,
    label: str,
) -> List[Any]:
    if not tasks:
        return []
    results: List[Any] = []
    t0 = time.perf_counter()
    ctx = mp.get_context("spawn")
    with cf.ProcessPoolExecutor(
        max_workers=workers, mp_context=ctx, initializer=_worker_init
    ) as ex:
        future_map = {ex.submit(fn, cfg): cfg for cfg in tasks}
        done = 0
        for fut in cf.as_completed(future_map):
            cfg = future_map[fut]
            try:
                res = fut.result()
            except Exception as exc:
                print(
                    f"[{label}] ERRO em {cfg}: {type(exc).__name__}: {exc}",
                    flush=True,
                )
                raise
            results.append(res)
            done += 1
            if done == 1 or done % 24 == 0 or done == len(tasks):
                elapsed = time.perf_counter() - t0
                print(
                    f"[{label}] {done}/{len(tasks)} concluidas em {elapsed:.1f}s",
                    flush=True,
                )
    return results


def _sort_key_train(r: Dict[str, Any]) -> Tuple[Any, ...]:
    model_idx = MODEL_ORDER.index(r["model"]) if r["model"] in MODEL_ORDER else 99
    try:
        c_val = float(r.get("c")) if r.get("c") is not None else -1.0
    except Exception:
        c_val = -1.0
    return (
        model_idx,
        int(r["dim"]),
        TREES.index(r["tree"]) if r["tree"] in TREES else 99,
        c_val,
        int(r["seed"]),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="EXP-002 Hyp-T3-Loop run_01")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--budget-seconds", type=float, default=1200.0)
    parser.add_argument("--run-dir", type=str, default=str(DEFAULT_RUN_DIR))
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    configure_deterministic_torch()
    run_dir = Path(args.run_dir).resolve()
    run_dir.mkdir(parents=True, exist_ok=True)
    json_path = run_dir / "resultado_exp002_run_01.json"
    if json_path.exists() and not args.force:
        raise FileExistsError(
            f"{json_path} ja existe; use --force para reexecutar."
        )

    timestamp_inicio = _utc_now()
    wall_start = time.perf_counter()
    exp001_before = _exp001_snapshot()
    git_commit_inicio = _get_git_commit()

    print("EXP-002 run_01: iniciando grade de treino...", flush=True)
    train_tasks = build_train_tasks()
    print(f"Total de tarefas de treino: {len(train_tasks)}", flush=True)
    t_train0 = time.perf_counter()
    train_results = _run_pool(
        _run_train_task, train_tasks, args.workers, "treino"
    )
    train_wall = time.perf_counter() - t_train0
    train_results.sort(key=_sort_key_train)
    cache_dir = Path(tempfile.gettempdir()) / "opencode"
    cache_dir.mkdir(parents=True, exist_ok=True)
    with open(cache_dir / "exp002_run01_cache_train.json", "w", encoding="utf-8") as fh:
        json.dump(_sanitize_json(train_results), fh, ensure_ascii=False)
    print(
        f"Treino concluido: {len(train_results)} execucoes em {train_wall:.1f}s",
        flush=True,
    )

    selection_records, selection_lookup = analyze_curvature_selection(train_results)
    selected_rows = build_selected_rows(train_results, selection_lookup)
    summary_tree_dim, summary_model_dim = group_selected_summaries(
        selected_rows, selection_lookup
    )
    criterion_A = compute_criterion_A(summary_model_dim, summary_tree_dim)

    # ------------------------------------------------------------------
    # Pos-treino obrigatorio no Hyp-T3-Loop-R8 selecionado (c*_J)
    # ------------------------------------------------------------------
    post_tasks: List[Dict[str, Any]] = []
    for dim in DIMS_HYP:
        for tree in TREES:
            rec = selection_lookup[("Hyp-T3-Loop-R8", tree, int(dim))]
            c_star = rec["c_star_J"]
            for seed in SEEDS:
                post_tasks.append(
                    {
                        "model": "Hyp-T3-Loop-R8",
                        "tree": tree,
                        "dim": int(dim),
                        "c": float(c_star),
                        "seed": int(seed),
                        "eps_values": list(EPS_VALUES),
                        "extrap_iters": EXTRAP_ITERS,
                    }
                )
    print(
        f"Pos-treino: {len(post_tasks)} execucoes (R8 selecionado, c*_J)",
        flush=True,
    )
    t_post0 = time.perf_counter()
    post_runs = _run_pool(_run_post_task, post_tasks, args.workers, "pos-treino")
    post_wall = time.perf_counter() - t_post0
    post_runs.sort(
        key=lambda r: (
            int(r["dim"]),
            TREES.index(r["tree"]) if r["tree"] in TREES else 99,
            int(r["seed"]),
        )
    )
    with open(cache_dir / "exp002_run01_cache_post.json", "w", encoding="utf-8") as fh:
        json.dump(_sanitize_json(post_runs), fh, ensure_ascii=False)
    post_agg = aggregate_post_training(post_runs)
    print(
        f"Pos-treino concluido em {post_wall:.1f}s | "
        f"Crit A={criterion_A.get('confirmado')} "
        f"Crit B={post_agg['criterio_B']['confirmado_agregado']} "
        f"Crit C={post_agg['criterio_C']['confirmado']}",
        flush=True,
    )

    wall_total = time.perf_counter() - wall_start
    timestamp_fim = _utc_now()
    exp001_after = _exp001_snapshot()
    exp001_ok = exp001_before == exp001_after

    # Bits percentuais vs Euc-FP32 d=64
    ref_md = _find_summary(summary_model_dim, EUC_STATIC, 64)
    ref_kb = float(ref_md["effective_kb"]) if ref_md else None
    summary_model_dim_export: List[Dict[str, Any]] = []
    for e in summary_model_dim:
        entry = dict(e)
        if ref_kb is not None and e.get("effective_kb") is not None:
            entry["bits_pct_vs_euc64"] = 100.0 * float(e["effective_kb"]) / ref_kb
        summary_model_dim_export.append(entry)

    # ------------------------------------------------------------------
    # CSV exports
    # ------------------------------------------------------------------
    result_cols = [
        "model",
        "tree",
        "dim",
        "c",
        "seed",
        "steps",
        "final_loss",
        "final_tau",
        "nan_detected",
        "elapsed_sec",
        "mAP_hard",
        "distortion_all_hard",
        "distortion_val_hard",
        "ancestry_auc_val_hard",
        "r_med",
        "r_hyp_mean",
        "r_hyp_from_rmed",
        "chi",
        "r_tilde",
        "lca_mae",
        "dist_tree_mae",
        "lca_scale_g",
        "tree_dist_scale_d",
        "n_weights",
        "theoretical_weight_bits",
        "effective_bits",
        "effective_kb",
        "matrix_muls",
        "scalar_muls",
        "total_layer_muls",
        "shifts",
        "shifts_projection",
        "shifts_core",
        "shifts_damping",
        "rms_shifts",
        "total_shifts",
        "adds_subs",
        "max_cmps",
        "bias_bits",
        "exponent_bits",
        "weight_zero_fraction",
        "eta_bit",
    ]
    _write_csv(run_dir / "resultados_por_execucao.csv", train_results, result_cols)
    _write_csv(
        run_dir / "resultados_selecionados.csv",
        selected_rows,
        ["model", "tree", "dim", "c", "c_star_J", "c_star_mAP", "seed"]
        + [c for c in result_cols if c not in ("model", "tree", "dim", "c", "seed")],
    )

    selection_csv_rows: List[Dict[str, Any]] = []
    for rec in selection_records:
        for entry in rec["tabela_curvaturas"]:
            e = dict(entry)
            e["model"] = rec["model"]
            e["tree"] = rec["tree"]
            e["dim"] = rec["dim"]
            e["c_star_J"] = rec["c_star_J"]
            e["c_star_mAP"] = rec["c_star_mAP"]
            e["is_c_star_J"] = _same_c(e.get("c"), rec["c_star_J"])
            e["is_c_star_mAP"] = _same_c(e.get("c"), rec["c_star_mAP"])
            selection_csv_rows.append(e)
    _write_csv(
        run_dir / "selecao_curvatura.csv",
        selection_csv_rows,
        [
            "model",
            "tree",
            "dim",
            "c",
            "c_star_J",
            "c_star_mAP",
            "is_c_star_J",
            "is_c_star_mAP",
            "J",
            "n",
            "mAP_hard_mean",
            "mAP_hard_std",
            "distortion_val_hard_mean",
            "distortion_val_hard_std",
            "ancestry_auc_val_hard_mean",
            "lca_mae_mean",
            "lca_mae_std",
            "r_tilde_mean",
            "eta_bit_mean",
        ],
    )
    _write_csv(
        run_dir / "resumo_por_modelo_dim_arvore.csv",
        summary_tree_dim,
        [
            "model",
            "dim",
            "tree",
            "c_star_J",
            "c_star_mAP",
            "n",
            "nan_count",
            "mAP_hard_mean",
            "mAP_hard_std",
            "distortion_val_hard_mean",
            "distortion_val_hard_std",
            "ancestry_auc_val_hard_mean",
            "ancestry_auc_val_hard_std",
            "lca_mae_mean",
            "lca_mae_std",
            "dist_tree_mae_mean",
            "r_tilde_mean",
            "chi_mean",
            "effective_kb",
            "effective_bits",
            "total_layer_muls",
            "total_shifts",
            "eta_bit_mean",
        ],
    )
    _write_csv(
        run_dir / "resumo_por_modelo_dim.csv",
        summary_model_dim_export,
        [
            "model",
            "dim",
            "n",
            "nan_count",
            "c_star_J_por_arvore",
            "mAP_hard_mean",
            "mAP_hard_std",
            "distortion_val_hard_mean",
            "distortion_val_hard_std",
            "ancestry_auc_val_hard_mean",
            "ancestry_auc_val_hard_std",
            "lca_mae_mean",
            "lca_mae_std",
            "dist_tree_mae_mean",
            "r_tilde_mean",
            "chi_mean",
            "effective_kb",
            "effective_bits",
            "bits_pct_vs_euc64",
            "matrix_muls",
            "scalar_muls",
            "total_layer_muls",
            "shifts",
            "total_shifts",
            "adds_subs",
            "max_cmps",
            "eta_bit_mean",
        ],
    )
    _write_csv(
        run_dir / "comparacao_competidores.csv",
        summary_model_dim_export,
        [
            "model",
            "dim",
            "n",
            "mAP_hard_mean",
            "mAP_hard_std",
            "distortion_val_hard_mean",
            "distortion_val_hard_std",
            "ancestry_auc_val_hard_mean",
            "lca_mae_mean",
            "lca_mae_std",
            "dist_tree_mae_mean",
            "r_tilde_mean",
            "effective_kb",
            "bits_pct_vs_euc64",
            "total_layer_muls",
            "total_shifts",
            "c_star_J_por_arvore",
        ],
    )
    _write_csv(
        run_dir / "auditoria_operacoes_memoria.csv",
        [
            {
                "model": e["model"],
                "dim": e["dim"],
                "effective_bits": e.get("effective_bits"),
                "effective_kb": e.get("effective_kb"),
                "bits_pct_vs_euc64": e.get("bits_pct_vs_euc64"),
                "theoretical_weight_bits": e.get("theoretical_weight_bits"),
                "bias_bits": e.get("bias_bits"),
                "exponent_bits": e.get("exponent_bits"),
                "n_weights": e.get("n_weights"),
                "matrix_muls": e.get("matrix_muls"),
                "scalar_muls": e.get("scalar_muls"),
                "total_layer_muls": e.get("total_layer_muls"),
                "MUL_zero": int(e.get("total_layer_muls") or 0) == 0,
                "shifts_weight_layers": e.get("shifts"),
                "shifts_projection": e.get("shifts_projection"),
                "shifts_core": e.get("shifts_core"),
                "shifts_damping": e.get("shifts_damping"),
                "rms_shifts": e.get("rms_shifts"),
                "total_shifts": e.get("total_shifts"),
                "adds_subs": e.get("adds_subs"),
                "max_cmps": e.get("max_cmps"),
                "weight_zero_fraction_mean": e.get("weight_zero_fraction_mean"),
            }
            for e in summary_model_dim_export
        ],
        [
            "model",
            "dim",
            "effective_bits",
            "effective_kb",
            "bits_pct_vs_euc64",
            "theoretical_weight_bits",
            "bias_bits",
            "exponent_bits",
            "n_weights",
            "matrix_muls",
            "scalar_muls",
            "total_layer_muls",
            "MUL_zero",
            "shifts_weight_layers",
            "shifts_projection",
            "shifts_core",
            "shifts_damping",
            "rms_shifts",
            "total_shifts",
            "adds_subs",
            "max_cmps",
            "weight_zero_fraction_mean",
        ],
    )

    extrap_rows: List[Dict[str, Any]] = []
    adaptive_run_rows: List[Dict[str, Any]] = []
    zero_rows: List[Dict[str, Any]] = []
    for r in post_runs:
        ex = r["extrapolacao"]
        extrap_rows.append(
            {
                "model": r["model"],
                "tree": r["tree"],
                "dim": int(r["dim"]),
                "c": r["c"],
                "seed": int(r["seed"]),
                **{
                    k: v
                    for k, v in ex.items()
                    if not isinstance(v, list)
                },
                "R8_mAP_hard": r["R8_referencia"]["mAP_hard"],
                "R8_distortion_val_hard": r["R8_referencia"][
                    "distortion_val_hard"
                ],
                "R8_lca_mae": r["R8_referencia"]["lca_mae"],
                "reprod_mAP_diff": r["validacao_reprodutividade"]["mAP_diff"],
                "reprod_lca_diff": r["validacao_reprodutividade"]["lca_diff"],
            }
        )
        for eps_key, ad in r["parada_adaptativa"].items():
            adaptive_run_rows.append(
                {
                    "model": r["model"],
                    "tree": r["tree"],
                    "dim": int(r["dim"]),
                    "c": r["c"],
                    "seed": int(r["seed"]),
                    "eps": ad["eps"],
                    "mean_steps": ad["mean_steps"],
                    "steps_sum": ad["steps_sum"],
                    "core_calls": ad["core_calls"],
                    "core_ops": ad["core_ops"],
                    "savings_fraction": ad["savings_fraction"],
                    "all_converged": ad["all_converged"],
                    "mAP_hard": ad["mAP_hard"],
                    "distortion_val_hard": ad["distortion_val_hard"],
                    "ancestry_auc_val_hard": ad["ancestry_auc_val_hard"],
                    "lca_mae": ad["lca_mae"],
                    "mAP_drop_vs_R8": ad["mAP_drop_vs_R8"],
                    "spearman_depth_steps": ad["spearman_depth_steps"],
                    "spearman_p": ad["spearman_p"],
                }
            )
        zd = r["zero_delta"]
        zero_rows.append(
            {
                "model": r["model"],
                "tree": r["tree"],
                "dim": int(r["dim"]),
                "c": r["c"],
                "seed": int(r["seed"]),
                "delta_x_zero": zd["delta_x_zero"],
                "steps_executed_mean": zd["steps_executed_mean"],
                "steps_executed_sum": zd["steps_executed_sum"],
                "core_ops": zd["core_ops"],
                "core_calls": zd["core_calls"],
                "y_identico_ao_cache": zd["y_identico_ao_cache"],
            }
        )
    _write_csv(run_dir / "extrapolacao_r8_para_r32.csv", extrap_rows)
    _write_csv(
        run_dir / "extrapolacao_r8_para_r32_curvas.csv",
        [
            {
                "grupo": "todos",
                "t": e["t"],
                "metric": metric,
                "mean": e["mean"],
                "std": e["std"],
                "min": e["min"],
                "max": e["max"],
            }
            for metric, entries in post_agg[
                "extrapolacao_curvas"
            ].items()
            for e in entries
        ]
        + [
            {
                "grupo": f"d{dim}",
                "t": e["t"],
                "metric": metric,
                "mean": e["mean"],
                "std": e["std"],
                "min": e["min"],
                "max": e["max"],
            }
            for dim, curves in post_agg[
                "extrapolacao_curvas_por_dim"
            ].items()
            for metric, entries in curves.items()
            for e in entries
        ],
        ["grupo", "t", "metric", "mean", "std", "min", "max"],
    )
    adaptive_summary_rows: List[Dict[str, Any]] = []
    for eps_key, ad in post_agg["parada_adaptativa_resumo"].items():
        adaptive_summary_rows.append(
            {
                "eps": ad["eps"],
                "n_execucoes": ad["n_execucoes"],
                "mean_steps_mean": ad["mean_steps"]["mean"],
                "mean_steps_std": ad["mean_steps"]["std"],
                "mean_steps_min": ad["mean_steps"]["min"],
                "mean_steps_max": ad["mean_steps"]["max"],
                "savings_fraction_mean": ad["savings_fraction"]["mean"],
                "savings_fraction_std": ad["savings_fraction"]["std"],
                "mAP_hard_mean": ad["mAP_hard"]["mean"],
                "mAP_hard_std": ad["mAP_hard"]["std"],
                "distortion_val_hard_mean": ad["distortion_val_hard"]["mean"],
                "lca_mae_mean": ad["lca_mae"]["mean"],
                "mAP_drop_vs_R8_mean": ad["mAP_drop_vs_R8"]["mean"],
                "mAP_drop_vs_R8_std": ad["mAP_drop_vs_R8"]["std"],
                "mAP_drop_vs_R8_max": ad["mAP_drop_vs_R8"]["max"],
                "spearman_mean": ad["spearman_depth_steps"]["mean"],
                "spearman_std": ad["spearman_depth_steps"]["std"],
                "spearman_n_finitos": ad["spearman_depth_steps"]["n_finitos"],
                "n_execucoes_passam_economia_30_e_perda_0_015": ad[
                    "n_execucoes_passam_economia_30_e_perda_0_015"
                ],
                "fracao_execucoes_passam_economia_30_e_perda_0_015": ad[
                    "fracao_execucoes_passam_economia_30_e_perda_0_015"
                ],
            }
        )
    _write_csv(
        run_dir / "parada_adaptativa_resumo.csv",
        adaptive_summary_rows,
        [
            "eps",
            "n_execucoes",
            "mean_steps_mean",
            "mean_steps_std",
            "savings_fraction_mean",
            "savings_fraction_std",
            "mAP_hard_mean",
            "mAP_hard_std",
            "mAP_drop_vs_R8_mean",
            "mAP_drop_vs_R8_std",
            "distortion_val_hard_mean",
            "lca_mae_mean",
            "spearman_mean",
            "spearman_n_finitos",
            "n_execucoes_passam_economia_30_e_perda_0_015",
        ],
    )
    _write_csv(
        run_dir / "parada_adaptativa_por_execucao.csv",
        adaptive_run_rows,
        [
            "model",
            "tree",
            "dim",
            "c",
            "seed",
            "eps",
            "mean_steps",
            "savings_fraction",
            "core_ops",
            "core_calls",
            "mAP_hard",
            "distortion_val_hard",
            "lca_mae",
            "mAP_drop_vs_R8",
            "spearman_depth_steps",
            "spearman_p",
        ],
    )
    _write_csv(
        run_dir / "parada_adaptativa_por_profundidade.csv",
        post_agg["parada_adaptativa_por_profundidade"],
        [
            "eps",
            "depth",
            "mean_steps_weighted",
            "mean_steps_unweighted",
            "count_total",
            "n_execucoes_com_profundidade",
        ],
    )
    _write_csv(
        run_dir / "zero_delta.csv",
        zero_rows,
        [
            "model",
            "tree",
            "dim",
            "c",
            "seed",
            "delta_x_zero",
            "steps_executed_mean",
            "steps_executed_sum",
            "core_ops",
            "core_calls",
            "y_identico_ao_cache",
        ],
    )

    # ------------------------------------------------------------------
    # JSON final
    # ------------------------------------------------------------------
    criterios = {
        "A": criterion_A,
        "B": post_agg["criterio_B"],
        "C": post_agg["criterio_C"],
    }
    payload = {
        "experimento": EXPERIMENT,
        "run": RUN,
        "descricao": (
            "Atrator Hiperbolico Ternario em Laco com Parada por Delta "
            "(Hyp-T3-Loop), grade completa EXP-002 run_01."
        ),
        "teoria": "docs/teoria/02_atrator_hiperbolico_ternario_delta.md",
        "hipotese": "experimentos/EXP-002-atrator-hiperbolico-laco/hipotese.md",
        "timestamp_inicio": timestamp_inicio,
        "timestamp_conclusao": timestamp_fim,
        "timestamp": timestamp_inicio,
        "tempo_execucao_segundos": float(wall_total),
        "git_commit_inicio": git_commit_inicio,
        "git_commit_fim": _get_git_commit(),
        "git_commit": git_commit_inicio,
        "seeds": SEEDS,
        "hardware": _hardware_info(),
        "versoes_bibliotecas": _library_versions(),
        "hiperparametros": {
            "steps": DEFAULT_STEPS,
            "lr": DEFAULT_LR,
            "batch_dist_pairs": DEFAULT_BATCH_DIST,
            "batch_anc_pairs": DEFAULT_BATCH_ANC,
            "tau_start": 1.0,
            "tau_end": 0.05,
            "lambda_anc": 0.5,
            "lambda_root": 0.1,
            "lambda_sat": LAMBDA_SAT,
            "sat_threshold": SAT_THRESHOLD,
            "Lambda_tangente": LAMBDA_TANGENT,
            "damping_p": 2,
            "in_dim": 32,
            "dims_hip": DIMS_HYP,
            "dim_euc_loop": 16,
            "dim_euc_static": 64,
            "curvaturas": CURVATURES,
            "arvores": TREES,
            "seeds": SEEDS,
            "eps_parada": EPS_VALUES,
            "R_extrapolacao": EXTRAP_ITERS,
            "selecao_c": (
                "c*_J maximiza J = mAP_hard - 0.5*Distorcao_val_hard media sobre seeds; "
                "desempate: maior mAP, menor distorcao, maior AUC, menor c. "
                "c*_mAP registrado separadamente."
            ),
            "arquitetura": (
                "Hyp-T3-Loop: projecao 32->d Hyp-T3-Shift tangente + clip [-4,4]; "
                "nucleo unico compartilhado d->d Hyp-T3-Shift iterado R vezes com "
                "u_t=core(h_{t-1})+h0 e h_t=h_{t-1}+2^-2(clip(u_t,-4,4)-h_{t-1}); "
                "y=exp0^c(h_R)."
            ),
            "competidores": MODEL_ORDER,
            "determinismo": (
                "torch.set_num_threads(1), torch.use_deterministic_algorithms(True), "
                "OMP/MKL/OPENBLAS_NUM_THREADS=1, seeds fixas [42,137,2026]."
            ),
        },
        "orcamento": {
            "orcamento_segundos": float(args.budget_seconds),
            "workers": int(args.workers),
            "tempo_treino_wall_segundos": float(train_wall),
            "tempo_pos_treino_wall_segundos": float(post_wall),
            "tempo_total_wall_segundos": float(wall_total),
            "soma_elapsed_sec_treino": float(
                sum(
                    float(r.get("elapsed_sec", 0.0))
                    for r in train_results
                    if r.get("elapsed_sec") is not None
                )
            ),
            "dentro_do_orcamento": bool(wall_total <= args.budget_seconds),
        },
        "escopo": {
            "modo": "grade_completa",
            "n_tarefas_treino": len(train_tasks),
            "n_execucoes_treino": len(train_results),
            "n_execucoes_nan": int(
                sum(1 for r in train_results if r.get("nan_detected"))
            ),
            "n_pos_treino": len(post_runs),
            "n_selecionados": len(selected_rows),
            "arvores": TREES,
            "dims_hip": DIMS_HYP,
            "curvaturas": CURVATURES,
            "seeds": SEEDS,
            "modelos": MODEL_ORDER,
            "politica_orcamento_aplicada": False,
        },
        "integridade_exp001": {
            "antes": exp001_before,
            "depois": exp001_after,
            "inalterado": bool(exp001_ok),
        },
        "resultados_por_execucao": train_results,
        "selecao_curvatura": selection_records,
        "resultados_selecionados": selected_rows,
        "resumo_por_modelo_dim_arvore": summary_tree_dim,
        "resumo_por_modelo_dim": summary_model_dim_export,
        "comparacao_competidores": summary_model_dim_export,
        "criterios": criterios,
        "pos_treino": {
            "modelo": "Hyp-T3-Loop-R8",
            "execucoes": post_runs,
            **post_agg,
        },
        "arquivos_gerados": [
            "resultado_exp002_run_01.json",
            "resultados_por_execucao.csv",
            "resultados_selecionados.csv",
            "selecao_curvatura.csv",
            "resumo_por_modelo_dim_arvore.csv",
            "resumo_por_modelo_dim.csv",
            "comparacao_competidores.csv",
            "auditoria_operacoes_memoria.csv",
            "extrapolacao_r8_para_r32.csv",
            "extrapolacao_r8_para_r32_curvas.csv",
            "parada_adaptativa_resumo.csv",
            "parada_adaptativa_por_execucao.csv",
            "parada_adaptativa_por_profundidade.csv",
            "zero_delta.csv",
            "grafico_01_profundidade_vs_qualidade.png",
            "grafico_02_estabilidade_extrapolacao.png",
            "grafico_03_parada_adaptativa_delta.png",
            "grafico_04_pareto_map_distorcao_bits.png",
        ],
        "notas_metodologicas": [
            "EXP-001 nao foi modificado; snapshot SHA-256 e git status registrados.",
            "Euc-FP32-Static d=64 e Hip-T3-Shift-Static foram retreinados no mesmo "
            "protocolo/split/seeds para permitir avaliacao LCA e comparacao sob a mesma "
            "perda balanceada com saturacao radial suave.",
            "A calibracao LCA usa um unico escalar gamma no split de treino: "
            "gamma = sum(g*lca_T)/sum(lca_T^2), lca_hat = g/gamma; a distancia da arvore "
            "usa escala multiplicativa unica calibrada no treino.",
            "A auditoria MUL/Shifts cobre projecao, laco diadico e criterio L1; exp0 e a "
            "projecao final na bola de Poincare.",
            "O criterio B e reportado tanto na forma agregada (media sobre execucoes) "
            "quanto na forma estrita (todas as execucoes).",
        ],
    }

    payload = _sanitize_json(payload)
    with open(json_path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2, allow_nan=False)
    print(f"JSON salvo em {json_path}", flush=True)
    print(
        f"Concluido em {wall_total:.1f}s (treino {train_wall:.1f}s, "
        f"pos-treino {post_wall:.1f}s). Criterios: "
        f"A={criterios['A'].get('confirmado')} "
        f"B={criterios['B'].get('confirmado_agregado')} "
        f"C={criterios['C'].get('confirmado')}",
        flush=True,
    )


if __name__ == "__main__":
    main()
