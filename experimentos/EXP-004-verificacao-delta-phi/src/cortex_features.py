"""Córtex geométrico Axia-Q16 v4 e features para o Portão Epistêmico ⊢ (EXP-004)."""

from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

EXP_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = EXP_DIR.parents[1]
EXP003_SRC = REPO_ROOT / "experimentos" / "EXP-003-memoria-verbatim-delta" / "src"
EXP002C_DIR = REPO_ROOT / "experimentos" / "EXP-002c-microkernel-nativo"
V4_DLL = EXP002C_DIR / "build" / "axia_q16_v4.dll"
V4_PARAMS = EXP002C_DIR / "resultados" / "run_04" / "model_params_v4.npz"
V4_JSON = EXP002C_DIR / "resultados" / "run_04" / "resultado_exp002c_run_04.json"

if str(EXP003_SRC) not in sys.path:
    sys.path.insert(0, str(EXP003_SRC))

from hybrid_router import AxiaV4Router, hash_feature_vec  # noqa: E402

ONE = 1 << 16
PROJ_EPS = 1e-5


def load_cortex() -> Tuple[AxiaV4Router, float]:
    if not V4_DLL.exists() or not V4_PARAMS.exists():
        raise FileNotFoundError("DLL/params v4 ausentes; rode EXP-002c run_04 antes do EXP-004")
    router = AxiaV4Router(V4_PARAMS, V4_DLL)
    c = 0.25
    if V4_JSON.exists():
        try:
            j = json.loads(V4_JSON.read_text(encoding="utf-8"))
            c = float(j.get("modelo_referencia", {}).get("c", c))
        except Exception:
            pass
    return router, float(c)


def exp0_np(v: np.ndarray, c: float) -> np.ndarray:
    v = np.asarray(v, dtype=np.float64)
    sqrt_c = math.sqrt(float(c))
    norm = np.linalg.norm(v, axis=-1, keepdims=True)
    scaled = np.clip(sqrt_c * norm, 1e-8, None)
    factor = np.tanh(scaled) / scaled
    y = factor * v
    max_norm = (1.0 - PROJ_EPS - 1e-6) / sqrt_c
    n2 = np.linalg.norm(y, axis=-1, keepdims=True)
    y = np.where(n2 > max_norm, y * (max_norm / np.maximum(n2, 1e-12)), y)
    return y


def hyperbolic_radius_np(y: np.ndarray, c: float) -> np.ndarray:
    sqrt_c = math.sqrt(float(c))
    n = np.linalg.norm(y, axis=-1)
    scaled = np.clip(sqrt_c * n, 0.0, 1.0 - PROJ_EPS)
    return (2.0 / sqrt_c) * np.arctanh(scaled)


def hyperbolic_dist_np(yu: np.ndarray, yv: np.ndarray, c: float) -> np.ndarray:
    diff_sq = ((yu - yv) ** 2).sum(axis=-1)
    xu_sq = (yu * yu).sum(axis=-1)
    xv_sq = (yv * yv).sum(axis=-1)
    denom = np.maximum((1.0 - c * xu_sq) * (1.0 - c * xv_sq), 1e-12)
    arg = np.maximum(1.0 + 2.0 * c * diff_sq / denom, 1.0 + 1e-7)
    return np.arccosh(arg) / math.sqrt(float(c))


def hierarchy_features(yq: np.ndarray, u_idx: np.ndarray, v_idx: np.ndarray, c: float) -> np.ndarray:
    """Features geométricas derivadas do córtex Q16 v4 para pares (u,v)."""
    vf = yq.astype(np.float64) / float(ONE)
    Yp = exp0_np(vf, c)
    r = hyperbolic_radius_np(Yp, c)
    yu = Yp[u_idx]; yv = Yp[v_idx]
    d = hyperbolic_dist_np(yu, yv, c)
    ru = r[u_idx]; rv = r[v_idx]
    qdiff_l1 = np.abs(yq[u_idx].astype(np.float64) - yq[v_idx].astype(np.float64)).sum(axis=1) / float(ONE)
    qu_l1 = np.abs(yq[u_idx].astype(np.float64)).sum(axis=1) / float(ONE)
    qv_l1 = np.abs(yq[v_idx].astype(np.float64)).sum(axis=1) / float(ONE)
    norm_u = np.linalg.norm(yu, axis=1); norm_v = np.linalg.norm(yv, axis=1)
    score_anc = rv - ru - d
    feats = np.stack([
        score_anc, d, np.abs(rv - ru), ru, rv, qdiff_l1, qu_l1, qv_l1, norm_u, norm_v,
        (rv - ru) * d, np.minimum(ru, rv), np.maximum(ru, rv),
    ], axis=1)
    return feats


_TOKEN_RE = re.compile(r"[A-Za-z_]\w*|\d+|[^\s\w]")


def token_bag_feature(code: str, dim: int = 32, signed: bool = True) -> np.ndarray:
    toks = _TOKEN_RE.findall(str(code).lower())
    vec = np.zeros(dim, dtype=np.float64)
    for tok in toks:
        h = hash_feature_vec(tok, dim)
        vec += h if signed else np.abs(h)
    n = np.linalg.norm(vec)
    return vec / (n + 1e-12)


def patch_features(router: AxiaV4Router, codes: List[str]) -> np.ndarray:
    """Córtex Q16 v4 sobre a bolsa de tokens do código: y_q16 (32) + normas."""
    raw = np.stack([token_bag_feature(code, 32) for code in codes]).astype(np.float32)
    yq = router.encode_static(raw).astype(np.float64)
    norms = np.abs(yq).sum(axis=1, keepdims=True) / float(ONE)
    l2 = np.linalg.norm(yq / float(ONE), axis=1, keepdims=True)
    return np.concatenate([yq, norms, l2, raw.astype(np.float64)], axis=1)


def structural_node_features(tree_obj: Dict[str, Any]) -> np.ndarray:
    """Posições estruturais do grafo (profundidade, nº ancestrais/descendentes) — sem rótulo do par."""
    if isinstance(tree_obj.get("struct"), np.ndarray):
        return tree_obj["struct"]
    depths = np.asarray(tree_obj["tree"].depths, dtype=np.float64)
    n = float(tree_obj["n_nodes"])
    anc = np.asarray(tree_obj["anc"], dtype=np.float64)
    anc_count = anc.sum(axis=0) / n
    desc_count = anc.sum(axis=1) / n
    maxd = max(float(depths.max()), 1.0)
    return np.stack([
        depths / maxd, anc_count, desc_count, (depths / maxd) ** 2,
        np.log1p(anc_count * 100.0) / 5.0, np.log1p(desc_count * 100.0) / 5.0,
    ], axis=1)


def hierarchy_pair_features(
    graph_obj: Dict[str, Any], u_idx: np.ndarray, v_idx: np.ndarray, c: float
) -> np.ndarray:
    """Features do córtex Q16 v4 + geométricas + estruturais para pares (u,v)."""
    H = hierarchy_features(graph_obj["yq"], u_idx, v_idx, c)
    fu = graph_obj["features"][u_idx]; fv = graph_obj["features"][v_idx]
    raw = np.concatenate([
        fu, fv, np.abs(fu - fv), (fu - fv) ** 2, fu * fv,
        np.sum(fu * fv, axis=1, keepdims=True),
        np.linalg.norm(fu - fv, axis=1, keepdims=True),
    ], axis=1)
    depths = np.asarray(graph_obj["tree"].depths, dtype=np.float64)
    maxd = max(float(depths.max()), 1.0)
    du = depths[u_idx]; dv = depths[v_idx]
    dfeat = np.stack([
        du / maxd, dv / maxd, (dv - du) / maxd, ((dv - du) > 0).astype(np.float64),
        np.abs(dv - du) / maxd,
    ], axis=1)
    S = structural_node_features(graph_obj)
    sf = np.concatenate([S[u_idx], S[v_idx], S[v_idx] - S[u_idx]], axis=1)
    return np.concatenate([H, raw, dfeat, sf], axis=1)


def code_ast_feature_vector(code: str) -> np.ndarray:
    """Features estruturais genéricas de código/AST (sem referência à regra/rótulo)."""
    import ast as pyast
    v = np.zeros(32, dtype=np.float64)
    try:
        tree = pyast.parse(str(code))
    except SyntaxError:
        return v
    ops = {"Add": 0, "Sub": 1, "Mult": 2, "FloorDiv": 3, "Mod": 4, "USub": 5, "UAdd": 6}
    funs = {"abs": 10, "max": 11, "min": 12, "print": 13}
    for node in pyast.walk(tree):
        nm = type(node).__name__
        if nm in ops:
            v[ops[nm]] += 1.0
        if nm == "Call" and isinstance(node.func, pyast.Name) and node.func.id in funs:
            v[funs[node.func.id]] += 1.0
        if nm == "Constant" and isinstance(node.value, (int, float)):
            x = float(node.value)
            v[16] += 1.0; v[17] += x; v[18] += x * x
            v[19] += float(x > 0); v[20] += float(x < 0)
        if nm == "BinOp":
            v[21] += 1.0
        if nm == "Name" and node.id == "x":
            v[22] += 1.0
    return v


def patch_features_struct(router: AxiaV4Router, codes: List[str]) -> np.ndarray:
    """Features estruturais de AST/tokens + saída do córtex Q16 v4 (MUL=0)."""
    raw = np.stack([code_ast_feature_vector(code) for code in codes]).astype(np.float64)
    raw_scaled = (raw / 10.0).astype(np.float32)
    yq = router.encode_static(raw_scaled).astype(np.float64)
    return np.concatenate([raw, yq], axis=1)
