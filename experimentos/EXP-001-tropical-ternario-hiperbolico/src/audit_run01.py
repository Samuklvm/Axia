"""Auditoria retroativa da run_01 (sem retreinar): CV de r_tilde e sqrt(c)*R_hyp.

Le os resultados imutaveis de resultados/run_01/ e grava
resultados/run_02/auditoria_r_tilde_run01.json.
"""

from __future__ import annotations

import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import numpy as np

MODELS_AUDIT = ["Hyp-FP32", "Hyp-T3-Lin", "Hyp-T3-Trop"]
BALANCED_TREES = {"bal_b2_L8", "bal_b3_L6", "bal_b4_L5"}


def _cv_stats(values: List[float]) -> Dict[str, Any]:
    if not values:
        return {"n": 0, "mean": None, "std": None, "cv": None, "abaixo_15pct": None}
    arr = np.asarray(values, dtype=np.float64)
    mean_v = float(arr.mean())
    std_v = float(arr.std(ddof=0))
    cv = float(std_v / mean_v) if mean_v != 0.0 else None
    return {
        "n": int(arr.size),
        "mean": mean_v,
        "std": std_v,
        "min": float(arr.min()),
        "max": float(arr.max()),
        "cv": cv,
        "cv_pct": float(cv * 100.0) if cv is not None else None,
        "abaixo_15pct": bool(cv is not None and cv < 0.15),
    }


def compute_audit(run01_json_path: Path) -> Dict[str, Any]:
    with open(run01_json_path, "r", encoding="utf-8") as fh:
        payload = json.load(fh)
    analysis = payload.get("analise_chi", {})
    out: Dict[str, Any] = {}
    for model in MODELS_AUDIT:
        info = analysis.get(model)
        if not info:
            out[model] = {"erro": "modelo ausente na analise_chi do run_01"}
            continue
        records = info.get("registros_por_arvore_dim", [])
        records_out: List[Dict[str, Any]] = []
        for rec in records:
            c_star = float(rec["c_star"])
            sqrt_c = math.sqrt(c_star)
            r_med = float(rec["r_med_mean"])
            r_hyp = float(rec["r_hyp_from_rmed_mean"])
            r_tilde = sqrt_c * r_med
            sqrt_c_r_hyp = sqrt_c * r_hyp
            b_eff = float(rec["b_effective"])
            chi_recalc = r_tilde / math.log(b_eff)
            records_out.append(
                {
                    "tree": rec["tree"],
                    "dim": int(rec["dim"]),
                    "depth_max": int(rec["depth_max"]),
                    "n_nodes": int(rec["n_nodes"]),
                    "b_effective": b_eff,
                    "c_star": c_star,
                    "r_med_mean": r_med,
                    "r_hyp_from_rmed_mean": r_hyp,
                    "r_tilde": r_tilde,
                    "sqrt_c_r_hyp": sqrt_c_r_hyp,
                    "chi_original": rec.get("chi_mean"),
                    "chi_recalculado": chi_recalc,
                }
            )

        variants: Dict[str, List[Dict[str, Any]]] = {
            "dims_4_8_16_todas_arvores": [
                r for r in records_out if r["dim"] in (4, 8, 16)
            ],
            "dims_4_8_16_arvores_balanceadas": [
                r
                for r in records_out
                if r["dim"] in (4, 8, 16) and r["tree"] in BALANCED_TREES
            ],
            "todas_dims_arvores_balanceadas": [
                r for r in records_out if r["tree"] in BALANCED_TREES
            ],
            "todas_dims_todas_arvores": list(records_out),
        }
        cv_summary: Dict[str, Any] = {}
        for var_name, recs in variants.items():
            cv_summary[var_name] = {
                "r_tilde": _cv_stats([r["r_tilde"] for r in recs]),
                "sqrt_c_r_hyp": _cv_stats([r["sqrt_c_r_hyp"] for r in recs]),
            }
        out[model] = {
            "registros_por_arvore_dim": records_out,
            "cv": cv_summary,
            "max_abs_erro_chi_recalculado": max(
                [
                    abs(r["chi_recalculado"] - float(r["chi_original"]))
                    for r in records_out
                    if r.get("chi_original") is not None
                ],
                default=None,
            ),
        }
    return out


def main() -> None:
    exp_dir = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="Auditoria retroativa r_tilde do run_01")
    parser.add_argument(
        "--run01-json",
        type=str,
        default=str(exp_dir / "resultados" / "run_01" / "resultado_exp001_run_01.json"),
    )
    parser.add_argument(
        "--out",
        type=str,
        default=str(exp_dir / "resultados" / "run_02" / "auditoria_r_tilde_run01.json"),
    )
    args = parser.parse_args()
    run01_path = Path(args.run01_json)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with open(run01_path, "r", encoding="utf-8") as fh:
        run01_payload = json.load(fh)

    audit = compute_audit(run01_path)
    result = {
        "experimento": "EXP-001-tropical-ternario-hiperbolico",
        "rodada_auditada": "run_01",
        "fonte_json": str(run01_path),
        "git_commit_run_01": run01_payload.get("git_commit"),
        "timestamp_auditoria": datetime.now(timezone.utc).isoformat(),
        "retreinamento": False,
        "seeds": run01_payload.get("seeds"),
        "definicoes": {
            "r_tilde": "sqrt(c*) * r_med",
            "sqrt_c_r_hyp": "sqrt(c*) * R_hyp, com R_hyp = (2/sqrt(c*)) * artanh(sqrt(c*) * r_med)",
            "cv": "std_populacional(ddof=0) / mean",
            "criterio_2b": "CV(r_tilde) < 0.15",
            "fonte_c_estrela": "c* por (modelo, arvore, dimensao) selecionado em run_01",
        },
        "modelos": MODELS_AUDIT,
        "resultado_por_modelo": audit,
    }
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=2, ensure_ascii=False)
    print(out_path)
    for model in MODELS_AUDIT:
        block = audit[model]["cv"]
        print(
            model,
            "CV rt(d<=16 todas)=",
            round(block["dims_4_8_16_todas_arvores"]["r_tilde"]["cv"], 4),
            "CV sqrtcRhyp=",
            round(block["dims_4_8_16_todas_arvores"]["sqrt_c_r_hyp"]["cv"], 4),
        )


if __name__ == "__main__":
    main()
