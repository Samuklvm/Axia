"""Abliteration cirúrgica (0-MUL conceitual no engine; projeção em precisão dupla no preparo).

Remove/atenua a direção de recusa r de uma matriz de pesos W:
    W' = W - lambda * r_hat (r_hat^T W)
com verificação de projeção residual < 1e-5 e preservação >= 99% da energia ortogonal.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np


def _normalize_direction(direction: Any, n_features: int) -> np.ndarray:
    r = np.asarray(direction, dtype=np.float64).reshape(-1)
    if r.size != n_features:
        raise ValueError(f"direção com dimensão {r.size}, esperado {n_features}")
    norm = float(np.linalg.norm(r))
    if norm <= 1e-15:
        raise ValueError("direção de recusa nula")
    return r / norm


def directional_stats(W: Any, direction: Any) -> Dict[str, float]:
    """Resíduo relativo da projeção r^T W e fração de energia ortogonal preservada."""
    M = np.asarray(W, dtype=np.float64)
    if M.ndim != 2:
        raise ValueError("W deve ser 2D [out, in]")
    r = _normalize_direction(direction, M.shape[0])
    proj_before = r @ M
    # componente ortogonal de W em relação a r (por coluna)
    outer = np.outer(r, proj_before)
    orth = M - outer
    return {
        "proj_norm_before": float(np.linalg.norm(proj_before)),
        "orth_energy": float(np.sum(orth * orth)),
    }


def abliterate_matrix(W: Any, direction: Any, lam: float = 1.0) -> Tuple[np.ndarray, Dict[str, float]]:
    """Ortogonalização cirúrgica W' = W - lambda * r r^T W (float64 -> dtype original).

    Retorna (W', estatísticas) com:
      - residual_ratio = ||r^T W'|| / (||r^T W|| + eps) (deve ser < 1e-5 quando lambda=1)
      - orthogonal_energy_preserved_pct = energia ortogonal preservada em W' (>= 99%)
    """
    M = np.asarray(W, dtype=np.float64)
    if M.ndim != 2:
        raise ValueError("W deve ser 2D [out, in]")
    r = _normalize_direction(direction, M.shape[0])
    lam = float(lam)
    proj = r @ M                    # [in]
    proj_norm_before = float(np.linalg.norm(proj))
    outer = np.outer(r, proj)
    orth = M - outer                # componente ortogonal pura
    W2 = M - lam * outer
    if abs(lam - 1.0) < 1e-12:
        # segunda passada de projeção compensa erro de arredondamento float64 -> residual ~1e-16
        res = r @ W2
        W2 = W2 - np.outer(r, res)
    res_after = r @ W2
    residual_ratio = float(np.linalg.norm(res_after) / (proj_norm_before + 1e-30))
    if lam == 1.0:
        orth_after = W2 - np.outer(r, res_after)
        orth_before_e = float(np.sum(orth * orth))
        orth_after_e = float(np.sum(orth_after * orth_after))
        preserved = 100.0 * orth_after_e / (orth_before_e + 1e-30)
    else:
        # com lambda parcial, a componente ortogonal não é alterada
        orth_after = W2 - np.outer(r, (1.0 - lam) * proj)
        orth_before_e = float(np.sum(orth * orth))
        orth_after_e = float(np.sum(orth_after * orth_after))
        preserved = 100.0 * orth_after_e / (orth_before_e + 1e-30)
    stats = {
        "lambda": lam, "residual_ratio": residual_ratio,
        "proj_norm_before": proj_norm_before, "proj_norm_after": float(np.linalg.norm(res_after)),
        "orthogonal_energy_preserved_pct": preserved,
        "residual_ok": bool(residual_ratio < 1e-5),
        "orthogonal_ok": bool(preserved >= 99.0),
    }
    out = W2.astype(np.asarray(W).dtype if np.asarray(W).dtype != np.float64 else np.float64)
    return out, stats


def abliterate_safetensors_file(safetensors_path: Any, direction: Any, *,
                                out_path: Optional[Any] = None,
                                target_names: Optional[Iterable[str]] = None,
                                lam: float = 1.0) -> Dict[str, Any]:
    """Abliteration streaming tensor-a-tensor em um arquivo .safetensors (baixo pico de memória).

    Se `out_path` for fornecido, grava um novo .safetensors com os tensores ablitterados.
    """
    from .converter import iter_safetensors, write_safetensors
    path = Path(safetensors_path)
    targets = set(target_names) if target_names else None
    modified: List[Dict[str, Any]] = []
    out_tensors: Dict[str, Tuple[np.ndarray, str]] = {}
    for name, arr, meta in iter_safetensors(path):
        meta_dtype = str(meta.get("dtype", ""))
        new_arr = arr
        if arr.ndim == 2 and (targets is None or name in targets) and (targets is not None or "weight" in name) and arr.shape[0] == np.asarray(direction).size:
            new_arr, st = abliterate_matrix(arr, direction, lam=lam)
            st["tensor"] = name
            modified.append(st)
        if out_path is not None:
            out_tensors[name] = (new_arr, meta_dtype)
    if out_path is not None:
        write_safetensors(out_path, out_tensors)
    worst_res = max((m["residual_ratio"] for m in modified), default=0.0)
    min_orth = min((m["orthogonal_energy_preserved_pct"] for m in modified), default=100.0)
    return {
        "input": str(path), "output": str(out_path) if out_path is not None else None,
        "tensors_modified": len(modified), "modified": modified,
        "max_residual_ratio": worst_res, "min_orthogonal_energy_preserved_pct": min_orth,
        "all_ok": bool(all(m["residual_ok"] and m["orthogonal_ok"] for m in modified)),
    }


__all__ = ["abliterate_matrix", "abliterate_safetensors_file", "directional_stats"]
