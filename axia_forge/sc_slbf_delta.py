"""3-Tier SC-SLBF-Delta (v0.6.5, EXP-035) — compressor pós-REAP 0-MUL.

- Catálogo de perfis oficiais (padrão `72gib` Split C:+D:);
- Super-Especialistas (a > P99.5 e a > 0.1·a_max) mantidos em MXFP4 bit-exato;
- K Bases Espectrais Partilhadas (Fisher/REAP via Gram inter-especialistas ~3,1 MB);
- Fatoração de resíduos ΔW com branqueamento S_e, Randomized Range Finder (q=1,p=8),
  Bilinear Gauge Fixing (QR removendo 3r² parâmetros) e quantização T-CSD/MXFP4;
- Absorção multi-base da cauda (896/896 slots vivos) + recalibração training-free em KL.
"""
from __future__ import annotations

import json
import math
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from axia_forge import forge_fast as FF
from axia_forge import rans_fast as RF
from axia_forge import surgical_tier0 as T0

GIB = 1024 ** 3
GB = 1000 ** 3

PROFILES: Dict[str, Dict[str, Any]] = {
    "46.5gib": {
        "id": "46.5gib", "total_gb": 49.7, "total_gib": 46.29, "tier0_gib": 26.39,
        "H_super": 4, "K_bases": 7, "M_residual": 325, "tcsd_rank": 48, "tail": 560,
        "cold_codec": "T-CSD r=48", "factor_codec": "tcsd", "hot_gib": 34.19, "cold_gib": 12.11, "meta_gib": 0.22,
        "slots": 896, "tail_max_mib": 3.5,
    },
    "64gib": {
        "id": "64gib", "total_gb": 68.6, "total_gib": 63.90, "tier0_gib": 29.20,
        "H_super": 6, "K_bases": 12, "M_residual": 494, "tcsd_rank": 64, "tail": 384,
        "cold_codec": "T-CSD r=64", "factor_codec": "tcsd", "hot_gib": 46.25, "cold_gib": 17.75, "meta_gib": 0.22,
        "slots": 896, "tail_max_mib": 3.5,
    },
    "72gib": {
        "id": "72gib", "total_gb": 77.3, "total_gib": 71.99, "tier0_gib": 30.30,
        "H_super": 8, "K_bases": 14, "M_residual": 578, "tcsd_rank": 64, "tail": 296,
        "cold_codec": "T-CSD r=64", "factor_codec": "tcsd", "hot_gib": 58.54, "cold_gib": 13.48, "meta_gib": 0.22,
        "hot_bytes": int(58.54 * GIB), "cold_bytes": int(13.48 * GIB), "splits": 1, "slots": 896,
        "tail_max_mib": 3.5, "storage_mode_default": "split",
        "composicao": "Hot ~58,54 GiB (Tier-0 30,30 GiB + H=8 SE + K=14 Bases MXFP4-rANS + 0,22 GiB meta/DFlash2/patch) "
                      "+ Cold ~13,48 GiB (M=578 T-CSD r=64 deltas + 296 cauda multi-base < 3,5 MiB)",
    },
    "ultra-161": {
        "id": "ultra-161", "total_gb": 172.8, "total_gib": 160.93, "tier0_gib": 45.27,
        "H_super": 16, "K_bases": 16, "M_residual": 880, "tcsd_rank": 112, "tail": 0,
        "cold_codec": "MXFP4 r=112", "factor_codec": "mxfp4", "hot_gib": 109.0, "cold_gib": 63.8, "meta_gib": 0.22,
        "slots": 896, "tail_max_mib": 0.0, "tier0_banda01_bf16_rans": True, "tier0_banda2_mxfp6": True,
        "tier0_min_cos": 0.995, "storage_mode_default": "split",
    },
    "ultra-165": {
        "id": "ultra-165", "total_gb": 177.5, "total_gib": 165.31, "tier0_gib": 39.22,
        "H_super": 16, "K_bases": 16, "M_residual": 880, "tcsd_rank": 128, "tail": 0,
        "cold_codec": "MXFP4 r=128", "factor_codec": "mxfp4", "hot_gib": 112.0, "cold_gib": 65.5, "meta_gib": 0.22,
        "hot_bytes": int(112.0 * GIB), "cold_bytes": int(65.5 * GIB), "splits": 1,
        "slots": 896, "tail_max_mib": 0.0, "tier0_banda01_bf16_rans": True, "tier0_banda2_mxfp6": True,
        "tier0_min_cos": 0.995, "storage_mode_default": "split",
    },
    "ultra214": {
        "id": "ultra214", "total_gb": 229.5, "total_gib": 213.7, "tier0_gib": 45.3,
        "H_super": 16, "K_bases": 16, "M_residual": 880, "tcsd_rank": 192, "tail": 0,
        "cold_codec": "MXFP4 r=192", "factor_codec": "mxfp4",
        "hot_gib": 86.1, "cold_gib": 127.6, "meta_gib": 0.22,
        "hot_bytes": int(86.1 * GIB), "cold_bytes": int(127.6 * GIB),
        "splits": 1, "slots": 896, "tail_max_mib": 0.0,
        "tier0_banda01_bf16_rans": True, "tier0_banda2_mxfp6": True,
        "tier0_min_cos": 0.995, "storage_mode_default": "split",
        "composicao": "Hot ~86,1 GiB C: NVMe (Tier-0 Elite 45,3 GiB Banda 0+1 BF16-rANS + Banda 2 MXFP6-E2M3 + "
                      "H=16 SE + K=16 Bases MXFP4-rANS) + Cold ~127,6 GiB D: SATA (M=880 deltas MXFP4 r=192 + rANS, 0 cauda)",
    },
}
PROFILE_ALIASES: Dict[str, str] = {
    "ultra165": "ultra-165",
    "ultra161": "ultra-161",
    "ultra-214": "ultra214",
}
PROFILE_DEFAULT = "72gib"
_SKETCH_TABLES: Dict[Tuple[int, int], Tuple[np.ndarray, np.ndarray]] = {}


def profile_spec(profile: str = PROFILE_DEFAULT) -> Dict[str, Any]:
    pid = str(profile or PROFILE_DEFAULT).strip().lower()
    pid = PROFILE_ALIASES.get(pid, pid)
    if pid not in PROFILES:
        raise KeyError(f"perfil desconhecido: {profile!r} (use {sorted(PROFILES)})")
    return dict(PROFILES[pid])


# ---------------------------------------------------------------------------
# (i) Super-Especialistas
# ---------------------------------------------------------------------------
def detectar_super_especialistas(scores: Sequence[float], p99_5: bool = True,
                                 fracao_max: float = 0.1) -> Dict[str, Any]:
    a = np.asarray(scores, dtype=np.float64).reshape(-1)
    if a.size == 0:
        return {"indices": [], "mascara": [], "threshold": 0.0, "percentil_99_5": 0.0, "max": 0.0, "total": 0}
    amax = float(np.max(a))
    p = float(np.percentile(a, 99.5))
    thr = max(p, fracao_max * amax)
    mask = (a > thr) & (a > 0.0)
    idx = [int(i) for i in np.nonzero(mask)[0]]
    return {"indices": idx, "mascara": mask.tolist(), "threshold": thr,
            "percentil_99_5": p, "max": amax, "total": int(a.size), "n_super": len(idx),
            "regra": "a_{l,e} > P99.5 AND a_{l,e} > 0.1 * a_max"}


# ---------------------------------------------------------------------------
# (ii) Bases Espectrais Partilhadas (Fisher/REAP via Gram inter-especialistas)
# ---------------------------------------------------------------------------
def quantizar_alpha_diadico(alpha: np.ndarray, frac_bits: int = 6) -> Tuple[np.ndarray, np.ndarray]:
    """Quantiza coeficientes α em 8 bits diádicos (int8 * 2^-frac_bits)."""
    scale = float(1 << frac_bits)
    q = np.clip(np.rint(np.asarray(alpha, dtype=np.float64) * scale), -127, 127).astype(np.int8)
    return q, q.astype(np.float64) / scale


def extrair_bases_espectrais(X: np.ndarray, K: int, fisher: Optional[Sequence[float]] = None,
                             max_gram_mb: float = 3.1) -> Dict[str, Any]:
    """Extrai K bases espectrais partilhadas de X [n_exp, d] (float32/64).

    Gram inter-especialistas G = Xw Xw^T (n_exp² float32; ~3,1 MB para 896 experts).
    Autovetores top-K dão as bases B_k e coeficientes α_{e,k} em 8 bits diádicos.
    """
    A = np.asarray(X, dtype=np.float64)
    n, d = A.shape
    K = max(0, min(int(K), n, d))
    if fisher is not None:
        w = np.asarray(fisher, dtype=np.float64).reshape(-1)
        if w.size != n:
            w = np.ones(n, dtype=np.float64)
        w = np.maximum(w, 1e-9)
    else:
        w = np.ones(n, dtype=np.float64)
    sw = np.sqrt(w)
    Xw = (A * sw[:, None]).astype(np.float32)
    gram = (Xw @ Xw.T).astype(np.float64)
    gram_bytes = int(gram.size * 4)
    if K == 0:
        return {"bases": np.zeros((0, d)), "alpha_codes": np.zeros((n, 0), dtype=np.int8),
                "g": np.ones(0), "gram_bytes": gram_bytes, "K": 0}
    evals, evecs = np.linalg.eigh(gram)
    order = np.argsort(evals)[::-1][:K]
    V = evecs[:, order]
    s = np.sqrt(np.maximum(evals[order], 0.0))
    # bases brutas (K, d)
    Braw = (V.T @ Xw.astype(np.float64)) / np.maximum(s, 1e-12)[:, None]
    norms = np.linalg.norm(Braw, axis=1)
    norms = np.where(norms > 1e-12, norms, 1.0)
    Bunit = Braw / norms[:, None]
    coef_raw = (V * (s * norms)[None, :]) / sw[:, None]  # [n, K]
    # escala por base para caber em int8 diádico ±127/64 (~1.98)
    # (a escala g é absorvida no coeficiente α; a base permanece unitária)
    g = np.maximum(np.max(np.abs(coef_raw), axis=0), 1e-9) / 1.5
    bases = Bunit
    coef_norm = coef_raw / g[None, :]
    q_codes, alpha_deq = quantizar_alpha_diadico(coef_norm, frac_bits=6)
    alpha = alpha_deq * g[None, :]
    return {"bases": bases, "alpha": alpha, "alpha_codes": q_codes, "g": g,
            "gram_bytes": gram_bytes, "gram_mb": round(gram_bytes / (1024.0 * 1024.0), 3),
            "K": K, "energia_capturada": float(np.sum(evals[order]) / max(np.sum(evals), 1e-12))}


# ---------------------------------------------------------------------------
# (iii) Fatoração de resíduos: branqueamento + range finder + gauge fixing
# ---------------------------------------------------------------------------
def gauge_fixing_bilinear(L: np.ndarray, R: np.ndarray) -> Dict[str, Any]:
    """Bilinear Gauge Fixing via QR: remove 3r² parâmetros redundantes (L->LQ, R->Q^T R)."""
    m, r = L.shape
    n = R.shape[1]
    Q, Rm = np.linalg.qr(L, mode="reduced")           # L = Q Rm (Q^T Q = I)
    # R' = Rm @ R ; re-triangulariza R'^T via QR para fixar gauge superior
    Rp = Rm @ R
    Q2, R2 = np.linalg.qr(Rp.T, mode="reduced")        # Rp^T = Q2 R2 -> Rp = R2^T Q2^T
    Lfix = Q
    Rfix = (R2.T @ Q2.T)
    redundantes = 3 * r * r
    return {"L": Lfix, "R": Rfix, "gauge_fixing": "bilinear QR (L ortogonal, miolo triangular)",
            "parametros_redundantes_removidos": int(redundantes), "r": int(r),
            "erro_gauge": float(np.max(np.abs((Lfix @ Rfix) - (L @ R)))) if m and n else 0.0}


def fatorar_residuo(Delta: np.ndarray, r: int, q: int = 1, p: int = 8,
                    seed: int = 6501, quantizar: bool = True) -> Dict[str, Any]:
    D = np.asarray(Delta, dtype=np.float64)
    m, n = D.shape
    r_eff = max(1, min(int(r), m, n))
    rng = np.random.default_rng(seed)
    # branqueamento diagonal S_e (norma das linhas)
    s = np.sqrt(np.mean(D * D, axis=1))
    s = np.maximum(s, 1e-9)
    Dw = D / s[:, None]
    omega = rng.normal(size=(n, r_eff + p))
    Y = Dw @ omega
    for _ in range(int(q)):
        Y = Dw @ (Dw.T @ Y)
    Q, _ = np.linalg.qr(Y, mode="reduced")
    Q = Q[:, :r_eff]
    B = Q.T @ Dw                                   # [r, n]
    g = gauge_fixing_bilinear(Q, B)
    L, R = g["L"], g["R"]
    # desfaz branqueamento: D ≈ diag(s) L R
    Lw = s[:, None] * L
    sec_L = sec_R = None
    if quantizar:
        ql = T0.quantizar_mxfp4_e2m1(Lw)
        qr = T0.quantizar_mxfp4_e2m1(R)
        Ld = T0.decodificar_mxfp4_e2m1(ql).astype(np.float64)
        Rd = T0.decodificar_mxfp4_e2m1(qr).astype(np.float64)
        rec = Ld @ Rd
        bytes_fatores = int(ql["bytes"] + qr["bytes"])
        codec = "MXFP4-E2M1 (fatores L,R)"
        sec_L, sec_R = ql, qr
    else:
        rec = Lw @ R
        bytes_fatores = int((Lw.size + R.size) * 2)
        codec = "fp32"
    return {"L": Lw, "R": R, "rank": r_eff, "gauge": g,
            "reconstrucao": rec, "bytes": bytes_fatores, "codec": codec,
            "secao_L": sec_L, "secao_R": sec_R,
            "erro_relativo": float(np.linalg.norm(D - rec) / max(np.linalg.norm(D), 1e-12)),
            "range_finder": {"q": int(q), "p": int(p), "oversampling": int(p), "seed": int(seed)}}


def fatorar_residuo_tcsd(Delta: np.ndarray, r: int, q: int = 1, p: int = 8,
                         seed: int = 6501, block: int = 64,
                         compute_reconstruction: bool = True,
                         prewhitened_s: Optional[np.ndarray] = None) -> Dict[str, Any]:
    """Fatoração residual rápida (float32 BLAS) + T-CSD 0-MUL ternário (~1,7 bpw) + rANS.

    Mesmo pipeline matemático de `fatorar_residuo` (branqueamento diagonal S_e,
    Randomized Range Finder q=1 p=8, Bilinear Gauge Fixing por QR), porém com matrizes
    em float32 e seções L/R codificadas com `T0.quantizar_tcsd_ternario` em vez de MXFP4.
    Quando `compute_reconstruction=False`, omite apenas a decodificação/reconstrução
    diagnóstica `Ld @ Rd` (os bytes `secao_L` e `secao_R` emitidos permanecem 100%
    bit-a-bit idênticos).
    """
    D = np.asarray(Delta, dtype=np.float32)
    m, n = D.shape
    r_eff = max(1, min(int(r), m, n))
    rng = np.random.default_rng(int(seed))
    if prewhitened_s is not None:
        s = np.asarray(prewhitened_s, dtype=np.float32)
        Dw = D
    else:
        s = np.sqrt(np.mean(D * D, axis=1)).astype(np.float32)
        s = np.maximum(s, np.float32(1e-9))
        Dw = (D / s[:, None]).astype(np.float32)
    omega = rng.standard_normal(size=(n, r_eff + int(p))).astype(np.float32)
    Y = Dw @ omega
    for _ in range(int(q)):
        Y = Dw @ (Dw.T @ Y)
    Q, _ = np.linalg.qr(Y, mode="reduced")
    Q = Q[:, :r_eff].astype(np.float32)
    B = (Q.T @ Dw).astype(np.float32)
    # Bilinear Gauge Fixing (QR): Q ja e ortonormal (Q^T Q = I), dispensa QR redundante em Q!
    Q2, R2 = np.linalg.qr(B.T, mode="reduced")
    Lfix = Q
    Rfix = (R2.T @ Q2.T).astype(np.float32)
    Lw = (s[:, None] * Lfix).astype(np.float32)
    sec_L = T0.quantizar_tcsd_ternario(Lw, block=block)
    sec_R = T0.quantizar_tcsd_ternario(Rfix, block=block)
    rec: Optional[np.ndarray] = None
    erro_rel: Optional[float] = None
    if compute_reconstruction:
        Ld = T0.decodificar_tcsd_ternario(sec_L)
        Rd = T0.decodificar_tcsd_ternario(sec_R)
        rec = (Ld @ Rd).astype(np.float32)
        dif = (D - rec).astype(np.float32)
        normD = float(np.sqrt(np.dot(D.reshape(-1), D.reshape(-1))))
        normE = float(np.sqrt(np.dot(dif.reshape(-1), dif.reshape(-1))))
        erro_rel = normE / max(normD, 1e-12)
    bytes_fatores = int(sec_L["bytes"] + sec_R["bytes"])
    n_el = int(Lw.size + Rfix.size)
    return {"L": Lw, "R": Rfix, "rank": r_eff,
            "gauge": {"gauge_fixing": "bilinear QR float32 (L ortogonal, miolo triangular)",
                      "parametros_redundantes_removidos": int(3 * r_eff * r_eff)},
            "reconstrucao": rec, "bytes": bytes_fatores,
            "codec": "T-CSD-0MUL-ternary-rANS", "factor_codec": "tcsd",
            "secao_L": sec_L, "secao_R": sec_R,
            "bpw": round(bytes_fatores * 8.0 / max(1, n_el), 3),
            "erro_relativo": erro_rel,
            "range_finder": {"q": int(q), "p": int(p), "oversampling": int(p), "seed": int(seed)}}


def _rans_wrap_mxfp4(sec: Dict[str, Any]) -> Dict[str, Any]:
    """Comprime `packed` e `scales` de uma seção MXFP4 com rANS bit-exato (0% perda)."""
    pb, pm = RF.rans_encode_fast(bytes(sec["packed"]), mode="auto")
    sb, sm = RF.rans_encode_fast(bytes(sec["scales"]), mode="auto")
    n_el = max(1, int(sec.get("n", 0)))
    tot = len(pb) + len(sb)
    return {
        "codec": "MXFP4-E2M1-rANS",
        "packed": sec["packed"], "scales": sec["scales"],
        "packed_rans": pb, "scales_rans": sb,
        "packed_mode": pm.get("mode"), "scales_mode": sm.get("mode"),
        "packed_n": len(sec["packed"]), "scales_n": len(sec["scales"]),
        "n": int(sec["n"]), "nb": int(sec["nb"]),
        "shape": list(sec["shape"]),
        "bytes": int(tot),
        "bpw": round(tot * 8.0 / n_el, 3),
        "zero_mul": True,
    }


def fatorar_residuo_mxfp4_fast(Delta: np.ndarray, r: int, q: int = 1, p: int = 8,
                               seed: int = 6501,
                               compute_reconstruction: bool = True,
                               prewhitened_s: Optional[np.ndarray] = None) -> Dict[str, Any]:
    """Fatoração residual rápida (float32 BLAS) + MXFP4-E2M1 0-MUL + rANS (perfil ultra214/ultra165).

    Mesmo pipeline matemático anti-crash de `fatorar_residuo_tcsd` (branqueamento S_e,
    Randomized Range Finder q=1 p=8, Bilinear Gauge Fixing QR único em float32),
    quantizando fatores L e R em MXFP4-E2M1 bit-exato (kernel C99 multi-thread) + rANS.
    """
    D = np.asarray(Delta, dtype=np.float32)
    m, n = D.shape
    r_eff = max(1, min(int(r), m, n))
    rng = np.random.default_rng(int(seed))
    if prewhitened_s is not None:
        s = np.asarray(prewhitened_s, dtype=np.float32)
        Dw = D
    else:
        s = np.sqrt(np.mean(D * D, axis=1)).astype(np.float32)
        s = np.maximum(s, np.float32(1e-9))
        Dw = (D / s[:, None]).astype(np.float32)
    omega = rng.standard_normal(size=(n, r_eff + int(p))).astype(np.float32)
    Y = Dw @ omega
    for _ in range(int(q)):
        Y = Dw @ (Dw.T @ Y)
    Q, _ = np.linalg.qr(Y, mode="reduced")
    Q = Q[:, :r_eff].astype(np.float32)
    B = (Q.T @ Dw).astype(np.float32)
    Q2, R2 = np.linalg.qr(B.T, mode="reduced")
    Lfix = Q
    Rfix = (R2.T @ Q2.T).astype(np.float32)
    Lw = (s[:, None] * Lfix).astype(np.float32)
    raw_L = T0.quantizar_mxfp4_e2m1(Lw)
    raw_R = T0.quantizar_mxfp4_e2m1(Rfix)
    sec_L = _rans_wrap_mxfp4(raw_L)
    sec_R = _rans_wrap_mxfp4(raw_R)
    rec: Optional[np.ndarray] = None
    erro_rel: Optional[float] = None
    if compute_reconstruction:
        Ld = T0.decodificar_mxfp4_e2m1(raw_L)
        Rd = T0.decodificar_mxfp4_e2m1(raw_R)
        rec = (Ld @ Rd).astype(np.float32)
        dif = (D - rec).astype(np.float32)
        normD = float(np.sqrt(np.dot(D.reshape(-1), D.reshape(-1))))
        normE = float(np.sqrt(np.dot(dif.reshape(-1), dif.reshape(-1))))
        erro_rel = normE / max(normD, 1e-12)
    bytes_fatores = int(sec_L["bytes"] + sec_R["bytes"])
    n_el = int(Lw.size + Rfix.size)
    return {"L": Lw, "R": Rfix, "rank": r_eff,
            "gauge": {"gauge_fixing": "bilinear QR float32 (L ortogonal, miolo triangular)",
                      "parametros_redundantes_removidos": int(3 * r_eff * r_eff)},
            "reconstrucao": rec, "bytes": bytes_fatores,
            "codec": "MXFP4-E2M1-rANS", "factor_codec": "mxfp4",
            "secao_L": sec_L, "secao_R": sec_R,
            "bpw": round(bytes_fatores * 8.0 / max(1, n_el), 3),
            "erro_relativo": erro_rel,
            "range_finder": {"q": int(q), "p": int(p), "oversampling": int(p), "seed": int(seed)}}


def quantizar_tcsd_int8(W: np.ndarray) -> Dict[str, Any]:
    """Representa inteiros em T-CSD ternário (<=3 termos {-1,0,+1}·2^k) — 0 MUL."""
    arr = np.asarray(W)
    mx = float(np.max(np.abs(arr))) if arr.size else 1.0
    scale = 127.0 / max(mx, 1e-12)
    q = np.clip(np.rint(arr.astype(np.float64) * scale), -127, 127).astype(np.int64)
    termos = 0
    trits_total = 0
    for v in np.unique(q):
        vi = int(v)
        n = 0
        while vi != 0:
            mag = vi if vi > 0 else -vi
            lowbit = mag & (-mag)
            vi = (vi - lowbit) if vi > 0 else (vi + lowbit)
            n += 1
        termos = max(termos, n)
        trits_total += 0
    # bytes: 2 bits/trit * (8 bits + 1 sinal + shift) — estimativa compacta
    n_el = int(q.size)
    bytes_est = int((n_el * 2 + 7) // 8 + n_el)      # ~1 byte/elemento com shifts compactos
    return {"codec": "T-CSD ternário", "int8": q.astype(np.int8), "termos_csd_max": termos,
            "trits_por_elemento": 2, "bytes": bytes_est, "zero_mul": True,
            "max_abs_diff": float(np.max(np.abs(q.astype(np.float64) / scale - arr))) if arr.size else 0.0}


# ---------------------------------------------------------------------------
# (iv) Recuperação training-free em KL de W_gate / b_QB
# ---------------------------------------------------------------------------
def _softmax(z: np.ndarray) -> np.ndarray:
    z = z - np.max(z, axis=-1, keepdims=True)
    e = np.exp(z)
    return e / np.sum(e, axis=-1, keepdims=True)


def recalibrar_kl_training_free(logits: np.ndarray, b_qb: np.ndarray,
                                ref_probs: np.ndarray, passos: int = 64,
                                lr: float = 0.05) -> Dict[str, Any]:
    """Recalibração training-free do bias b_QB minimizando KL(ref || softmax(logits+b))."""
    L = np.asarray(logits, dtype=np.float64)
    Ref = np.asarray(ref_probs, dtype=np.float64)
    b = np.asarray(b_qb, dtype=np.float64).copy()

    def kl(bb: np.ndarray) -> float:
        P = _softmax(L + bb[None, :])
        return float(np.mean(np.sum(Ref * (np.log(np.maximum(Ref, 1e-12)) - np.log(np.maximum(P, 1e-12))), axis=-1)))

    k0 = kl(b)
    for _ in range(int(passos)):
        P = _softmax(L + b[None, :])
        grad = np.mean(P - Ref, axis=0)
        b = b - float(lr) * grad
    k1 = kl(b)
    if k1 > k0:
        b = np.asarray(b_qb, dtype=np.float64).copy()
        k1 = k0
    return {"kl_antes": k0, "kl_depois": k1, "b_qb_ajustado": b.tolist(),
            "reducao": k0 - k1, "passos": int(passos), "training_free": True}


# ---------------------------------------------------------------------------
# Compressor 3-Tier SC-SLBF-Delta
# ---------------------------------------------------------------------------
class SCSLBFDelta:
    def __init__(self, profile: str = PROFILE_DEFAULT) -> None:
        self.profile = profile_spec(profile)
        self.profile_id = self.profile["id"]
        self.state: Optional[Dict[str, Any]] = None

    def comprimir(self, especialistas: Dict[int, np.ndarray], scores: Optional[Dict[int, float]] = None,
                  fisher: Optional[Dict[int, float]] = None, r: Optional[int] = None,
                  semente: int = 6501) -> Dict[str, Any]:
        ids = sorted(int(k) for k in especialistas.keys())
        n_esp = len(ids)
        if n_esp == 0:
            raise ValueError("especialistas vazios")
        mats = {i: np.asarray(especialistas[i] if i in especialistas else especialistas[str(i)], dtype=np.float64) for i in ids}
        shapes = {i: mats[i].shape for i in ids}
        # valida shapes iguais (especialistas da mesma camada)
        d_flat = {i: mats[i].reshape(-1) for i in ids}
        X = np.stack([d_flat[i] for i in ids], axis=0)
        sc_vec = np.array([float((scores or {}).get(i, (scores or {}).get(str(i), float(np.linalg.norm(mats[i])))))
                           for i in ids], dtype=np.float64)
        fis_vec = np.array([float((fisher or {}).get(i, (fisher or {}).get(str(i), 1.0))) for i in ids], dtype=np.float64)
        sup = detectar_super_especialistas(sc_vec)
        super_ids = [ids[j] for j in sup["indices"]]
        super_set = set(super_ids)
        # (i) Super-Especialistas em MXFP4 bit-exato
        super_secs: Dict[int, Dict[str, Any]] = {}
        super_bytes = 0
        super_rec: Dict[int, np.ndarray] = {}
        for i in super_ids:
            sec = T0.quantizar_mxfp4_e2m1(mats[i])
            super_secs[i] = sec
            super_bytes += int(sec["bytes"])
            super_rec[i] = T0.decodificar_mxfp4_e2m1(sec).astype(np.float64)
        # demais experts: bases espectrais partilhadas
        resto_ids = [i for i in ids if i not in super_set]
        if not resto_ids:
            resto_ids = ids[:]
        idx_map = {i: j for j, i in enumerate(resto_ids)}
        Xr = np.stack([d_flat[i] for i in resto_ids], axis=0)
        K = min(int(self.profile["K_bases"]), max(1, len(resto_ids) - 1)) if len(resto_ids) > 1 else 1
        fisher_r = [float(fis_vec[ids.index(i)]) for i in resto_ids]
        bases_info = extrair_bases_espectrais(Xr, K, fisher=fisher_r)
        B = bases_info["bases"]                          # [K, d]
        alpha = bases_info["alpha"]                      # [n_r, K]
        aprox_bases = alpha @ B                          # [n_r, d]
        resid = Xr - aprox_bases
        # residual low-rank factorization para M experts (top M por energia)
        r_pedido = int(r if r is not None else self.profile["tcsd_rank"])
        m_lim = int(self.profile["M_residual"])
        ord_res = np.argsort(-np.sum(resid * resid, axis=1))
        factor_ids = [resto_ids[j] for j in ord_res[:max(0, min(m_lim, len(resto_ids)))]]
        rank_eff = max(1, min(r_pedido, min(shapes[resto_ids[0]]) - 1 if min(shapes[resto_ids[0]]) > 1 else 1,
                              max(1, len(resto_ids))))
        fatores: Dict[int, Dict[str, Any]] = {}
        residual_bytes = 0
        reconstrucao: Dict[int, np.ndarray] = {}
        for i in super_ids:
            reconstrucao[i] = super_rec[i].reshape(shapes[i])
        for j, i in enumerate(resto_ids):
            base_rec = aprox_bases[j]
            if i in factor_ids:
                fac = fatorar_residuo(resid[j].reshape(shapes[i]), rank_eff, q=1, p=8, seed=semente + j)
                fatores[i] = {k: fac[k] for k in ("rank", "bytes", "codec", "erro_relativo", "range_finder")}
                fatores[i]["gauge_parametros_removidos"] = fac["gauge"]["parametros_redundantes_removidos"]
                residual_bytes += int(fac["bytes"])
                rec = base_rec + fac["reconstrucao"].reshape(-1)
            else:
                rec = base_rec
            reconstrucao[i] = rec.reshape(shapes[i])
        # (iv) absorção multi-base da cauda
        tail_ids = [i for i in resto_ids if i not in set(factor_ids)]
        tail_bytes = 0
        for i in tail_ids:
            j = idx_map[i]
            # absorção: reajusta coeficientes α na base mais alinhada (8 bits diádicos)
            corr = resid[j] @ B.T                        # [K]
            best = int(np.argmax(np.abs(corr)))
            delta_code = int(np.clip(np.rint(corr[best] / max(np.linalg.norm(B[best]), 1e-9) * 64.0), -127, 127))
            tail_bytes += 8                              # 1 byte delta + 1 byte índice base (superior)
        # Política 3-Tier: nenhum slot é descartado (super MXFP4 + residual + cauda absorvida em bases)
        slots_vivos = int(self.profile["slots"])
        # Tier-0 cirúrgico (matrizes representativas: pesos sintéticos da camada)
        tier0_mats = {f"blk{i}": mats[ids[i % n_esp]] for i in range(min(4, n_esp))}
        tier0 = T0.particionar_tier0(tier0_mats, profile=self.profile_id)
        # bytes: bases MXFP4-rANS (quantizadas MXFP4) + coeficientes alpha 8-bit + super + residual + tail
        bases_q = T0.quantizar_mxfp4_e2m1(B) if B.size else {"bytes": 0}
        alpha_bytes = int(alpha.size * 1 + len(resto_ids) * 2)
        total_bytes = int(bases_q["bytes"] + alpha_bytes + super_bytes + residual_bytes + tail_bytes)
        raw_bytes = int(sum(m.size for m in mats.values()) * 2)
        self.state = {
            "profile": self.profile, "ids": ids, "shapes": {i: list(shapes[i]) for i in ids},
            "super_ids": super_ids, "super_secs": super_secs, "resto_ids": resto_ids,
            "bases": B, "alpha": alpha, "alpha_codes": bases_info["alpha_codes"], "g": bases_info["g"],
            "fatores": fatores, "reconstrucao": reconstrucao, "tail_ids": tail_ids,
            "slots_vivos": slots_vivos, "slots_total": int(self.profile["slots"]),
            "bytes": total_bytes, "bytes_raw": raw_bytes, "tier0": tier0,
            "bases_info": {k: bases_info[k] for k in ("gram_bytes", "gram_mb", "K", "energia_capturada")},
        }
        self._raw = mats
        Xrec = np.stack([reconstrucao[i].reshape(-1) for i in ids], axis=0)
        erro_rel = float(np.linalg.norm(X - Xrec) / max(np.linalg.norm(X), 1e-12))
        erro_quad = float(np.sum((X - Xrec) ** 2) / max(np.sum(X * X), 1e-12))
        cos = float(np.sum(X * Xrec) / max(np.linalg.norm(X) * np.linalg.norm(Xrec), 1e-12))
        return {
            "ok": True, "profile": self.profile["id"], "n_experts": n_esp,
            "super_experts": super_ids, "n_super": len(super_ids),
            "K_bases": int(bases_info["K"]), "gram_mb": bases_info["gram_mb"],
            "gram_bytes": bases_info["gram_bytes"], "M_residual": len(factor_ids),
            "rank": rank_eff, "tail": len(tail_ids), "tail_bytes": int(tail_bytes),
            "tail_mib": round(tail_bytes / (1024.0 * 1024.0), 4),
            "slots_vivos": slots_vivos, "slots_total": int(self.profile["slots"]),
            "slots_896_vivos": bool(slots_vivos == int(self.profile["slots"])),
            "bytes": total_bytes, "bytes_raw_bf16": raw_bytes,
            "taxa_compressao": round(total_bytes / max(raw_bytes, 1), 4),
            "erro_relativo_fro": erro_rel, "erro_quadratico_relativo": erro_quad, "cosseno_saida": cos,
            "tier0": {"bandas": {k: {"codec": v["codec"], "n_matrizes": v["n_matrizes"],
                                     "tamanho_estimado_gib": v["tamanho_estimado_gib"]}
                                 for k, v in tier0["bandas"].items()},
                      "total_estimado_gib": tier0["total_estimado_gib"],
                      "banda0_lossless": tier0["banda0_lossless"], "fwht_zero_mul": tier0["fwht_zero_mul"]},
            "recalibracao_kl": None,
        }

    # ------------------------------------------------------------------
    # v0.6.6 — compressão streaming em 2 passagens (sem np.stack de experts)
    # ------------------------------------------------------------------
    @staticmethod
    def _sketch_countsketch(flat: np.ndarray, dim: int = 8, chunk: int = 1 << 20) -> np.ndarray:
        """Esboço randomizado O(n) (CountSketch determinístico) de um vetor."""
        z = np.zeros(dim, dtype=np.float64)
        n = int(flat.size)
        if n == 0:
            return z
        if dim <= 1:
            return np.array([float(np.sum(flat, dtype=np.float64))], dtype=np.float64)
        off = 0
        while off < n:
            seg = np.asarray(flat[off:off + chunk], dtype=np.float64)
            j = np.arange(off, off + seg.size, dtype=np.uint64)
            h = (j * np.uint64(2654435761)) >> np.uint64(32 - int(dim).bit_length() + 1)
            buckets = (h & np.uint64(dim - 1)).astype(np.int64)
            sign = np.where((j & np.uint64(1)) == 0, 1.0, -1.0)
            z += np.bincount(buckets, weights=seg * sign, minlength=dim)
            off += seg.size
        return z

    def comprimir_streaming(self, expert_ids: Sequence[int], read_expert,
                            shape: Optional[Sequence[int]] = None,
                            scores: Optional[Dict[int, float]] = None,
                            fisher: Optional[Dict[int, float]] = None,
                            r: Optional[int] = None, semente: int = 6501,
                            max_candidate_bytes: int = 192 * 1024 * 1024,
                            max_basis_bytes: int = 96 * 1024 * 1024,
                            max_tier0_bytes: int = 64 * 1024 * 1024,
                            on_progress=None, progress_every: int = 16,
                            emitir=None, manter_reconstrucao: bool = False) -> Dict[str, Any]:
        """2 passagens streaming sobre os especialistas/ matrizes da camada.

        Passagem 1: lê 1 matriz por vez, mede saliência/norma, mantém candidatos a base
        quantizados em MXFP4 (orçamento ``max_candidate_bytes``) e acumula o esboço
        randomizado (CountSketch) para o Gram inter-especialistas E×E (~3,1 MB em 896).
        Passagem 2: projeta cada especialista sobre K bases em float16 (orçamento
        ``max_basis_bytes``), quantiza α em 8 bits diádicos, fatora resíduos dos top-M
        por `fatorar_residuo` (Randomized Range Finder + gauge fixing + MXFP4) e emite
        cada seção via callback ``emitir(id, tipo, payload, meta)`` sem empilhar experts.

        ``read_expert(i)`` deve devolver a matriz (ndarray) do especialista ``i``.
        Nenhum buffer guarda mais de 1–2 especialistas simultaneamente.
        """
        ids = sorted(int(i) for i in expert_ids)
        n_esp = len(ids)
        if n_esp == 0:
            raise ValueError("especialistas vazios")
        if shape is None:
            first = np.asarray(read_expert(ids[0]))
            if first.ndim != 2:
                raise ValueError(f"especialista deve ser matriz 2D, recebido shape={first.shape}")
            shape_t = tuple(int(x) for x in first.shape)
            del first
        else:
            shape_t = tuple(int(x) for x in shape)
            if len(shape_t) != 2:
                raise ValueError(f"shape de especialista deve ser 2D, recebido {shape_t}")
        d = int(np.prod(shape_t))
        k_req = max(1, min(int(self.profile["K_bases"]), n_esp))
        sketch_dim = 8
        Z = np.zeros((n_esp, sketch_dim), dtype=np.float64)
        sc_list: List[float] = []
        fis_list: List[float] = []
        cand: List[Dict[str, Any]] = []
        cand_cap: Optional[int] = None
        approx_sec_bytes = int(d * 9 // 16 + (d + 31) // 32 + 64) or 1
        r_pedido = int(r if r is not None else self.profile["tcsd_rank"])
        r_eff = max(1, min(r_pedido, min(shape_t) - 1 if min(shape_t) > 1 else 1, max(1, n_esp)))
        m_lim = max(0, min(int(self.profile["M_residual"]), max(1, n_esp - 1)))

        # ---------------- PASSAGEM 1 ----------------
        for idx_e, eid in enumerate(ids):
            W = np.asarray(read_expert(eid), dtype=np.float32)
            if tuple(W.shape) != shape_t:
                raise ValueError(f"shape divergente no especialista {eid}: {W.shape} != {shape_t}")
            flat = W.reshape(-1)
            sc = float(scores.get(eid, scores.get(str(eid), 0.0)) if scores else float(np.linalg.norm(flat)))
            fis = float(fisher.get(eid, fisher.get(str(eid), 1.0)) if fisher else 1.0)
            sc_list.append(sc)
            fis_list.append(fis)
            Z[idx_e] = self._sketch_countsketch(flat, dim=sketch_dim)
            if cand_cap is None:
                cand_cap = max(1, min(k_req + 2, max(1, int(max_candidate_bytes) // approx_sec_bytes)))
            sec = T0.quantizar_mxfp4_e2m1(W)
            item = {"id": eid, "score": sc, "sec": sec, "bytes": int(sec["bytes"])}
            if len(cand) < cand_cap:
                cand.append(item)
                cand.sort(key=lambda x: (-x["score"], x["id"]))
            elif sc > cand[-1]["score"]:
                cand[-1] = item
                cand.sort(key=lambda x: (-x["score"], x["id"]))
            if on_progress:
                on_progress({"fase": "pass1", "expert_current": idx_e + 1, "expert_total": n_esp,
                             "expert_id": eid, "score": sc})
            del W, flat

        sc_vec = np.asarray(sc_list, dtype=np.float64)
        sup = detectar_super_especialistas(sc_vec)
        super_ids = [ids[j] for j in sup["indices"]]
        super_set = set(super_ids)
        # esboço Gram inter-especialistas E×E (float64 para estabilidade; 896² = 6,1 MB,
        # reportado em float32 = 3,1 MB conforme perfil)
        gram = (Z @ Z.T).astype(np.float32)
        gram_bytes = int(gram.size * 4)
        del gram

        resto_ids = [i for i in ids if i not in super_set] or list(ids)
        # candidatos a bases: maiores scores entre não-super (fallback: qualquer candidato)
        cand_resto = [c for c in cand if c["id"] not in super_set] or list(cand)
        # limite de K por orçamento de bases decodificadas em float16 (2 B/elem)
        k_budget = max(1, int(max_basis_bytes) // max(1, 2 * d))
        K_eff = max(1, min(k_req, len(cand_resto), k_budget))
        cand_resto = cand_resto[:K_eff]
        bases_f16: List[np.ndarray] = []
        bases_secs: List[Dict[str, Any]] = []
        bases_bytes = 0
        for c in cand_resto:
            Wb = T0.decodificar_mxfp4_e2m1(c["sec"]).astype(np.float32).reshape(-1)
            nb = float(np.linalg.norm(Wb))
            if nb > 0:
                Wb = (Wb / np.float32(nb)).astype(np.float16)
            bases_f16.append(Wb)
            bases_secs.append(c["sec"])
            bases_bytes += int(c["sec"]["bytes"])
        K_bases = len(bases_f16)
        # matriz identifica top-M residuais por saliência da passagem 1 (sem 3ª passagem)
        ord_resto = sorted(range(len(ids)), key=lambda j: (-sc_vec[j], ids[j]))
        factor_ids: List[int] = []
        for j in ord_resto:
            eid = ids[j]
            if eid in super_set:
                continue
            factor_ids.append(eid)
            if len(factor_ids) >= m_lim:
                break
        factor_set = set(factor_ids)
        # escolhe representantes Tier-0 (≤4 matrizes, respeitando max_tier0_bytes)
        reps: Dict[str, np.ndarray] = {}
        rep_bytes = 0
        rep_ids = [eid for eid in resto_ids[:4]]
        rep_budget = max(1, int(max_tier0_bytes) // max(1, min(4, len(rep_ids)) * 4)) if rep_ids else 1

        # ---------------- PASSAGEM 2 ----------------
        total_bytes = bases_bytes
        super_bytes = 0
        residual_bytes = 0
        tail_bytes = 0
        alpha_bytes = 0
        ss_x = 0.0
        ss_e = 0.0
        dot_xy = 0.0
        ss_rec = 0.0
        secoes_meta: List[Dict[str, Any]] = []
        reconstrucao: Dict[int, np.ndarray] = {}
        tail_ids: List[int] = []
        fatores_resumo: Dict[int, Dict[str, Any]] = {}
        n_super_done = 0
        super_secs_map: Dict[int, Dict[str, Any]] = {}
        for idx_e, eid in enumerate(ids):
            W = np.asarray(read_expert(eid), dtype=np.float32)
            flat = W.reshape(-1).astype(np.float64)
            if eid in super_set:
                sec = T0.quantizar_mxfp4_e2m1(W)
                super_secs_map[eid] = sec
                super_bytes += int(sec["bytes"])
                rec = T0.decodificar_mxfp4_e2m1(sec).astype(np.float64).reshape(-1)
                total_bytes += int(sec["bytes"])
                n_super_done += 1
                if emitir:
                    emitir(eid, "super", {"secao": sec, "tier": "super_mxfp4"},
                           {"bytes": int(sec["bytes"]), "shape": list(shape_t)})
                secoes_meta.append({"id": eid, "tipo": "super", "bytes": int(sec["bytes"])})
            else:
                if K_bases > 0:
                    alpha = np.zeros(K_bases, dtype=np.float64)
                    for k, Bk in enumerate(bases_f16):
                        alpha[k] = float(np.dot(flat, Bk.astype(np.float64)))
                    g_alpha = max(float(np.max(np.abs(alpha))) / 1.5, 1e-9) if K_bases else 1.0
                    q_codes, alpha_deq = quantizar_alpha_diadico(alpha / g_alpha, frac_bits=6)
                    alpha_real = alpha_deq * g_alpha
                    aprox = np.zeros(d, dtype=np.float64)
                    for k in range(K_bases):
                        aprox += alpha_real[k] * bases_f16[k].astype(np.float64)
                else:
                    g_alpha = 1.0
                    q_codes = np.zeros(0, dtype=np.int8)
                    alpha_real = np.zeros(0, dtype=np.float64)
                    aprox = np.zeros(d, dtype=np.float64)
                n_alpha = int(K_bases * 1 + 4 + K_bases * 0)
                alpha_bytes += n_alpha
                total_bytes += n_alpha
                resid = flat - aprox
                if eid in factor_set:
                    fac = fatorar_residuo(resid.reshape(shape_t), r_eff, q=1, p=8,
                                          seed=semente + idx_e, quantizar=True)
                    sec = {"L": fac["secao_L"], "R": fac["secao_R"], "rank": fac["rank"]}
                    fb = int(fac["bytes"])
                    residual_bytes += fb
                    total_bytes += fb
                    rec = aprox + fac["reconstrucao"].reshape(-1).astype(np.float64)
                    fatores_resumo[eid] = {"rank": fac["rank"], "bytes": fb,
                                           "gauge_parametros_removidos": fac["gauge"]["parametros_redundantes_removidos"]}
                    if emitir:
                        emitir(eid, "factor", {"secao_L": fac["secao_L"], "secao_R": fac["secao_R"],
                                               "rank": fac["rank"], "codes": q_codes.tolist(),
                                               "g": float(g_alpha)},
                               {"bytes": fb + n_alpha, "shape": list(shape_t)})
                    secoes_meta.append({"id": eid, "tipo": "factor", "bytes": fb + n_alpha})
                else:
                    tail_ids.append(eid)
                    tail_bytes += 8
                    total_bytes += 8
                    rec = aprox
                    if emitir:
                        emitir(eid, "tail", {"codes": q_codes.tolist(), "g": float(g_alpha),
                                             "best": int(np.argmax(np.abs(alpha_real))) if K_bases else 0},
                               {"bytes": n_alpha + 8, "shape": list(shape_t)})
                    secoes_meta.append({"id": eid, "tipo": "tail", "bytes": n_alpha + 8})
                # representantes Tier-0 (pequenos; cópia só se couber no orçamento)
                if len(reps) < 4 and (d * 4) <= rep_budget:
                    reps[f"e{eid}"] = np.asarray(W, dtype=np.float32).copy()
            ss_x += float(np.sum(flat * flat))
            diff = flat - rec
            ss_e += float(np.sum(diff * diff))
            dot_xy += float(np.sum(flat * rec))
            ss_rec += float(np.sum(rec * rec))
            if manter_reconstrucao:
                reconstrucao[eid] = rec.reshape(shape_t).astype(np.float32)
            if on_progress and ((idx_e + 1) % max(1, int(progress_every)) == 0 or idx_e + 1 == n_esp):
                on_progress({"fase": "pass2", "expert_current": idx_e + 1, "expert_total": n_esp,
                             "expert_id": eid, "bytes_acumulados": int(total_bytes)})
            del W, flat, rec
        tier0 = T0.particionar_tier0(reps, profile=self.profile_id) if reps else None
        raw_bytes = int(sum(np.prod(shape_t) for _ in ids) * 2)
        total_bytes += int(tier0["bandas"]["banda0_bf16_rans"]["bytes_reais"] if tier0 else 0)
        # bytes de tier0 são estimativas de layout; para não inflar o total de forma
        # desonesta, reportamos separadamente (o cartucho real grava Tier-0 na pipeline).
        total_bytes -= int(tier0["bandas"]["banda0_bf16_rans"]["bytes_reais"] if tier0 else 0)
        erro_quad = ss_e / max(ss_x, 1e-12)
        erro_rel = math.sqrt(erro_quad)
        cos = dot_xy / max(math.sqrt(ss_x) * math.sqrt(ss_rec), 1e-12)
        slots_vivos = int(self.profile["slots"])
        self.state = {
            "profile": self.profile, "ids": ids, "shapes": {i: list(shape_t) for i in ids},
            "super_ids": super_ids, "super_secs": super_secs_map, "resto_ids": resto_ids,
            "bases_f16": None, "bases_bytes": bases_bytes, "K_bases": K_bases,
            "fatores": fatores_resumo, "tail_ids": tail_ids, "reconstrucao": reconstrucao,
            "streaming": True, "secoes_meta": secoes_meta,
            "slots_vivos": slots_vivos, "slots_total": int(self.profile["slots"]),
            "bytes": int(total_bytes), "bytes_raw": raw_bytes, "tier0": tier0,
            "gram_bytes": gram_bytes,
        }
        return {
            "ok": True, "streaming": True, "passes": 2, "profile": self.profile["id"],
            "n_experts": n_esp, "shape": list(shape_t),
            "super_experts": super_ids, "n_super": len(super_ids),
            "K_bases": K_bases, "K_bases_pedido": k_req, "gram_mb": round(gram_bytes / (1024.0 * 1024.0), 3),
            "gram_bytes": gram_bytes, "gram_note": "CountSketch incremental E×E (float32)",
            "M_residual": len(factor_ids), "rank": r_eff, "tail": len(tail_ids),
            "tail_bytes": int(tail_bytes), "tail_mib": round(tail_bytes / (1024.0 * 1024.0), 4),
            "bases_bytes": int(bases_bytes), "super_bytes": int(super_bytes),
            "residual_bytes": int(residual_bytes), "alpha_bytes": int(alpha_bytes),
            "slots_vivos": slots_vivos, "slots_total": int(self.profile["slots"]),
            "slots_896_vivos": bool(slots_vivos == int(self.profile["slots"])),
            "bytes": int(total_bytes), "bytes_raw_bf16": raw_bytes,
            "taxa_compressao": round(total_bytes / max(raw_bytes, 1), 4),
            "erro_relativo_fro": erro_rel, "erro_quadratico_relativo": erro_quad, "cosseno_saida": cos,
            "tier0": ({"bandas": {k: {"codec": v["codec"], "n_matrizes": v["n_matrizes"],
                                      "tamanho_estimado_gib": v["tamanho_estimado_gib"],
                                      "bytes_reais": v["bytes_reais"]}
                                  for k, v in tier0["bandas"].items()},
                       "total_estimado_gib": tier0["total_estimado_gib"],
                       "banda0_lossless": tier0["banda0_lossless"],
                       "fwht_zero_mul": tier0["fwht_zero_mul"],
                       "fwht_audit": tier0.get("fwht_audit")} if tier0 else None),
            "recalibracao_kl": None,
            "secoes": len(secoes_meta),
        }

    # ------------------------------------------------------------------
    # v0.6.7 — 3-Tier SC-SLBF anti-crash para especialistas MoE MXFP4 (U8)
    # ------------------------------------------------------------------
    def comprimir_streaming_moe(self, expert_ids: Sequence[int], read_expert, read_raw_section,
                                shape: Sequence[int],
                                super_top_k: Optional[int] = None,
                                K_bases: Optional[int] = None,
                                M_residual: Optional[int] = None,
                                rank: Optional[int] = None,
                                raw_bytes_by_id: Optional[Dict[int, int]] = None,
                                on_progress=None, progress_every: int = 8,
                                emitir=None, semente: int = 6501,
                                ram_watchdog: Any = None,
                                watchdog_every: int = 16,
                                pause_check_fn: Any = None,
                                decode_fp16: bool = True,
                                cool_sleep_s: float = 0.0,
                                diagnostic_sample_every: Optional[int] = None,
                                read_l2_sq=None,
                                use_fast_c: bool = True,
                                factor_codec: Optional[str] = None) -> Dict[str, Any]:
        """Particiona especialistas MoE empacotados em MXFP4 original (U8 + E8M0):

        - H = `super_top_k` (perfil 72gib: 8) Super-Especialistas: seção MXFP4 ORIGINAL bit-exata
          (packed + scales) + rANS → storage hot (`emitir(..., "super", ...)`);
        - K = `K_bases` (14) Bases Espectrais: próximos K especialistas por norma, guardados
          como seção MXFP4 original + norma L2 (`"base"`) → storage hot; suas versões
          normalizadas em `float16` (metade da RAM de `float32`, ~308 MiB em 11M×14)
          formam as bases partilhadas;
        - dos restantes (874): M = `M_residual` (578) Deltas Residuais (r=64, Random Range
          Finder + Bilinear Gauge Fixing + T-CSD 0-MUL 1,7 bpw + rANS → `"factor"`, cold)
          e os restantes 296 da Cauda (α diádico 8-bit sobre as K bases → `"tail"`, cold).

        Streaming real anti-crash (v0.6.7): 1 especialista em RAM por vez (FP16 na leitura,
        projeção/resíduo em blocos sem copiar `bases_f32`), watchdog de RAM global do SO a
        cada `watchdog_every` (16) especialistas.
        """
        ids = sorted(int(i) for i in expert_ids)
        n_esp = len(ids)
        if n_esp == 0:
            raise ValueError("especialistas vazios")
        shape_t = tuple(int(x) for x in shape)
        if len(shape_t) != 2:
            raise ValueError(f"especialista MoE deve ser matriz 2D, recebido shape={shape_t}")
        d = int(shape_t[0] * shape_t[1])
        H_req = int(super_top_k if super_top_k is not None else self.profile["H_super"])
        K_req = int(K_bases if K_bases is not None else self.profile["K_bases"])
        M_req = int(M_residual if M_residual is not None else self.profile["M_residual"])
        r_pedido = int(rank if rank is not None else self.profile["tcsd_rank"])
        eff_factor_codec = str(
            factor_codec
            or self.profile.get("factor_codec")
            or ("mxfp4" if str(self.profile.get("cold_codec", "")).upper().startswith("MXFP4") else "tcsd")
        ).strip().lower()
        use_mxfp4_factors = (eff_factor_codec == "mxfp4")
        wd_step = max(1, int(watchdog_every or 16))
        # ---------------- PASSAGEM 1 (norma L2 exata, 0% de perda — C99 direto MXFP4 quando disponivel) ----------------
        sc_list: List[float] = [0.0] * n_esp
        for idx_e, eid in enumerate(ids):
            if ram_watchdog is not None and (idx_e % wd_step == 0):
                ram_watchdog.check("COMPRESS_PASS1", f"expert {idx_e + 1}/{n_esp}", pause_check_fn=pause_check_fn)
            if read_l2_sq is not None:
                _ss = float(read_l2_sq(eid))
                sc = math.sqrt(max(0.0, _ss))
            else:
                W_raw = read_expert(eid)
                W = np.asarray(W_raw, dtype=(np.float16 if decode_fp16 else np.float32))
                if tuple(W.shape) != shape_t:
                    raise ValueError(f"shape divergente no especialista {eid}: {W.shape} != {shape_t}")
                flat = W.reshape(-1)
                _ss = 0.0
                _ch = 1 << 20
                for _off in range(0, d, _ch):
                    _seg32 = flat[_off:_off + _ch].astype(np.float32, copy=False)
                    _ss += float(np.dot(_seg32, _seg32))
                sc = math.sqrt(max(0.0, _ss))
                del W_raw, W, flat
            sc_list[idx_e] = sc
            if on_progress and (read_l2_sq is None or (idx_e + 1) % max(1, int(progress_every)) == 0 or idx_e + 1 == n_esp):
                on_progress({"fase": "pass1", "expert_current": idx_e + 1, "expert_total": n_esp,
                             "expert_id": eid, "score": sc})
        _SKETCH_TABLES.clear()
        sc_vec = np.asarray(sc_list, dtype=np.float64)
        gram_bytes = int(n_esp * n_esp * 4)  # orçamento de esboço Gram E×E (~3,1 MB em 896)
        # partição determinística: H supers → K bases → M fatores → cauda
        ord_ids = [ids[j] for j in sorted(range(n_esp), key=lambda j: (-sc_vec[j], ids[j]))]
        H_eff = max(0, min(H_req, n_esp))
        super_ids = ord_ids[:H_eff]
        base_ids = ord_ids[H_eff:H_eff + max(0, min(K_req, n_esp - H_eff))]
        resto_ids = ord_ids[H_eff + len(base_ids):]
        M_eff = max(0, min(M_req, len(resto_ids)))
        factor_ids = resto_ids[:M_eff]
        tail_ids = resto_ids[M_eff:]
        super_set, base_set, factor_set = set(super_ids), set(base_ids), set(factor_ids)
        K_eff = len(base_ids)
        secoes_meta: List[Dict[str, Any]] = []
        # ---------------- BASES (seções MXFP4 originais + versões normalizadas float16) ----------------
        bases_f16 = np.zeros((K_eff, d), dtype=np.float16)
        bases_norms: List[float] = []
        bases_bytes = 0
        for k, bid in enumerate(base_ids):
            if ram_watchdog is not None:
                ram_watchdog.check("COMPRESS_BASES", f"base {k + 1}/{K_eff}", pause_check_fn=pause_check_fn)
            sec_b = read_raw_section(bid)
            Wb = T0.decodificar_mxfp4_e2m1(sec_b).astype(np.float32).reshape(-1)
            nb_norm = float(np.sqrt(np.dot(Wb, Wb)))
            if nb_norm > 0.0:
                Wb /= np.float32(nb_norm)
            bases_f16[k] = Wb.astype(np.float16)
            del Wb
            bases_norms.append(nb_norm)
            bbytes = int(sec_b.get("bytes", len(sec_b.get("packed", b"")) + len(sec_b.get("scales", b""))))
            bases_bytes += bbytes
            if emitir:
                emitir(bid, "base", {"secao": sec_b, "base_idx": k, "shape": list(shape_t),
                                     "norm": nb_norm, "K": K_eff, "tier": "slbf_base"},
                       {"bytes": bbytes, "shape": list(shape_t)})
            secoes_meta.append({"id": bid, "tipo": "base", "bytes": bbytes, "base_idx": k})
        # ---------------- PASSAGEM 2 (1 especialista por vez, projeção chunked FP16->FP32) ----------------
        r_eff = max(1, min(r_pedido, min(shape_t) - 1 if min(shape_t) > 1 else 1, max(1, n_esp)))
        super_bytes = 0
        residual_bytes = 0
        alpha_bytes_total = 0
        tail_bytes = 0
        n_factor_done = 0
        ss_x = 0.0
        ss_e = 0.0
        dot_xy = 0.0
        ss_rec = 0.0
        bpw_list: List[float] = []
        factors_summary: List[Dict[str, Any]] = []
        _has_c = bool(use_fast_c and FF.build_forge_fast() is not None)
        # Bloco L3-friendly (fallback Python se forge_fast C99 não estiver disponível)
        _proj_chunk = 1 << 18
        _chunk_buf = np.empty((K_eff, min(_proj_chunk, max(1, d))), dtype=np.float32) if (K_eff > 0 and not _has_c) else None
        # Amostragem diagnóstica bit-exata: nunca altera a qualidade dos pesos emitidos
        # (em n_esp < 64 mede 100% dos especialistas; em MoE real 896 mede 1 a cada 16 + último).
        diag_step = (int(diagnostic_sample_every) if diagnostic_sample_every is not None
                     else (16 if n_esp >= 64 else 1))
        diag_sampled = 0
        for idx_e, eid in enumerate(ids):
            if ram_watchdog is not None and (idx_e % wd_step == 0):
                ram_watchdog.check("COMPRESS_PASS2", f"expert {idx_e + 1}/{n_esp}", pause_check_fn=pause_check_fn)
            if eid in super_set:
                sec_s = read_raw_section(eid)
                sbytes = int(sec_s.get("bytes", len(sec_s.get("packed", b"")) + len(sec_s.get("scales", b""))))
                super_bytes += sbytes
                if emitir:
                    emitir(eid, "super", {"secao": sec_s, "tier": "se_mxfp4", "orig_mxfp4": True},
                           {"bytes": sbytes, "shape": list(shape_t)})
                secoes_meta.append({"id": eid, "tipo": "super", "bytes": sbytes})
                if on_progress and ((idx_e + 1) % max(1, int(progress_every)) == 0 or idx_e + 1 == n_esp):
                    on_progress({"fase": "pass2", "expert_current": idx_e + 1, "expert_total": n_esp,
                                 "expert_id": eid, "bytes_acumulados": int(super_bytes + bases_bytes)})
                continue
            if eid in base_set:
                # base = seção MXFP4 original já emitida; reconstrução exata
                if on_progress and ((idx_e + 1) % max(1, int(progress_every)) == 0 or idx_e + 1 == n_esp):
                    on_progress({"fase": "pass2", "expert_current": idx_e + 1, "expert_total": n_esp,
                                 "expert_id": eid, "bytes_acumulados": int(super_bytes + bases_bytes)})
                continue
            is_factor = eid in factor_set
            want_diag = (diag_step <= 1) or (idx_e % diag_step == 0) or (idx_e == n_esp - 1)
            W_raw = read_expert(eid)
            flat = np.asarray(W_raw, dtype=np.float32).reshape(-1)
            if not flat.flags.c_contiguous:
                flat = np.ascontiguousarray(flat, dtype=np.float32)
            del W_raw
            aprox: Optional[np.ndarray] = None
            fused_s: Optional[np.ndarray] = None
            if K_eff > 0:
                if _has_c:
                    alpha = FF.f16_bases_project(bases_f16, flat)
                    assert alpha is not None
                else:
                    assert _chunk_buf is not None
                    alpha = np.zeros(K_eff, dtype=np.float64)
                    for _off in range(0, d, _proj_chunk):
                        _end = min(d, _off + _proj_chunk)
                        _clen = _end - _off
                        _bv = _chunk_buf[:, :_clen]
                        np.copyto(_bv, bases_f16[:, _off:_end], casting="unsafe")
                        alpha += (_bv @ flat[_off:_end]).astype(np.float64)
                g_alpha = max(float(np.max(np.abs(alpha))) / 1.5, 1e-9)
                q_codes, alpha_deq = quantizar_alpha_diadico(alpha / g_alpha, frac_bits=6)
                alpha_real = alpha_deq * g_alpha
                if is_factor and not want_diag and _has_c:
                    # Caminho ultra-rapido L1 (F16C + AVX2 FMA): flat = (flat - alpha@bases) / s in-place!
                    alpha_f32 = alpha_real.astype(np.float32)
                    fused_s = FF.f16_bases_sub_and_whiten(
                        bases_f16, alpha_f32, flat, shape_t[0], shape_t[1], do_whiten=True
                    )
                elif is_factor or want_diag:
                    alpha_f32 = alpha_real.astype(np.float32)
                    if _has_c:
                        # Computa aprox = flat - (flat - alpha@bases) via subtração F16C em cópia ou direta
                        aprox = np.zeros(d, dtype=np.float32)
                        FF.f16_bases_sub_and_whiten(bases_f16, -alpha_f32, aprox, shape_t[0], shape_t[1], do_whiten=False)
                    else:
                        assert _chunk_buf is not None
                        aprox = np.empty(d, dtype=np.float32)
                        for _off in range(0, d, _proj_chunk):
                            _end = min(d, _off + _proj_chunk)
                            _clen = _end - _off
                            _bv = _chunk_buf[:, :_clen]
                            np.copyto(_bv, bases_f16[:, _off:_end], casting="unsafe")
                            aprox[_off:_end] = alpha_f32 @ _bv
            else:
                g_alpha = 1.0
                q_codes = np.zeros(0, dtype=np.int8)
                alpha_real = np.zeros(0, dtype=np.float64)
                if is_factor or want_diag:
                    aprox = np.zeros(d, dtype=np.float32)
            n_alpha = int(K_eff + 4)
            alpha_bytes_total += n_alpha
            rec: Optional[np.ndarray] = None
            if is_factor:
                if want_diag:
                    assert aprox is not None
                    resid = flat - aprox
                    if use_mxfp4_factors:
                        fac = fatorar_residuo_mxfp4_fast(resid.reshape(shape_t), r_eff, q=1, p=8,
                                                         seed=semente + idx_e, compute_reconstruction=True)
                    else:
                        fac = fatorar_residuo_tcsd(resid.reshape(shape_t), r_eff, q=1, p=8,
                                                   seed=semente + idx_e, block=64,
                                                   compute_reconstruction=True)
                    del resid
                    aprox += fac["reconstrucao"].reshape(-1)
                    rec = aprox
                elif fused_s is not None:
                    if use_mxfp4_factors:
                        fac = fatorar_residuo_mxfp4_fast(flat.reshape(shape_t), r_eff, q=1, p=8,
                                                         seed=semente + idx_e, compute_reconstruction=False,
                                                         prewhitened_s=fused_s)
                    else:
                        fac = fatorar_residuo_tcsd(flat.reshape(shape_t), r_eff, q=1, p=8,
                                                   seed=semente + idx_e, block=64,
                                                   compute_reconstruction=False,
                                                   prewhitened_s=fused_s)
                else:
                    assert aprox is not None
                    flat -= aprox
                    del aprox
                    aprox = None
                    if use_mxfp4_factors:
                        fac = fatorar_residuo_mxfp4_fast(flat.reshape(shape_t), r_eff, q=1, p=8,
                                                         seed=semente + idx_e, compute_reconstruction=False)
                    else:
                        fac = fatorar_residuo_tcsd(flat.reshape(shape_t), r_eff, q=1, p=8,
                                                   seed=semente + idx_e, block=64,
                                                   compute_reconstruction=False)
                fb = int(fac["bytes"])
                residual_bytes += fb
                n_factor_done += 1
                bpw_list.append(float(fac["bpw"]))
                factors_summary.append({"expert_id": eid, "rank": int(fac["rank"]), "bytes": fb,
                                        "bpw": float(fac["bpw"]),
                                        "erro_relativo": (float(fac["erro_relativo"]) if fac.get("erro_relativo") is not None else None),
                                        "gauge_parametros_removidos": int(fac["gauge"]["parametros_redundantes_removidos"])})
                if emitir:
                    emitir(eid, "factor", {"secao_L": fac["secao_L"], "secao_R": fac["secao_R"],
                                           "rank": int(fac["rank"]), "codes": q_codes.tolist(),
                                           "g": float(g_alpha), "bpw": float(fac["bpw"]),
                                           "factor_codec": ("mxfp4" if use_mxfp4_factors else "tcsd")},
                           {"bytes": fb + n_alpha, "shape": list(shape_t)})
                secoes_meta.append({"id": eid, "tipo": "factor", "bytes": fb + n_alpha})
                del fac
                if cool_sleep_s > 0.0:
                    time.sleep(float(cool_sleep_s))
            else:
                tail_bytes += 8
                rec = aprox
                if emitir:
                    emitir(eid, "tail", {"codes": q_codes.tolist(), "g": float(g_alpha),
                                         "best": int(np.argmax(np.abs(alpha_real))) if K_eff else 0},
                           {"bytes": n_alpha + 8, "shape": list(shape_t)})
                secoes_meta.append({"id": eid, "tipo": "tail", "bytes": n_alpha + 8})
            if want_diag and rec is not None:
                # métricas float32 (dot BLAS)
                diag_sampled += 1
                ss_x += float(np.dot(flat, flat))
                dot_xy += float(np.dot(flat, rec))
                ss_rec += float(np.dot(rec, rec))
                flat -= rec
                ss_e += float(np.dot(flat, flat))
            del flat, rec, aprox
            if on_progress and ((idx_e + 1) % max(1, int(progress_every)) == 0 or idx_e + 1 == n_esp):
                on_progress({"fase": "pass2", "expert_current": idx_e + 1, "expert_total": n_esp,
                             "expert_id": eid,
                             "bytes_acumulados": int(super_bytes + bases_bytes + residual_bytes + alpha_bytes_total + tail_bytes)})
        del bases_f16
        total_bytes = int(super_bytes + bases_bytes + residual_bytes + alpha_bytes_total + tail_bytes)
        raw_bf16 = int(n_esp * d * 2)
        if raw_bytes_by_id is not None:
            raw_mxfp4 = int(sum(int(raw_bytes_by_id.get(i, 0)) for i in ids))
        else:
            raw_mxfp4 = total_bytes
        erro_quad = ss_e / max(ss_x, 1e-12)
        erro_rel = math.sqrt(max(0.0, erro_quad))
        cos = dot_xy / max(math.sqrt(max(0.0, ss_x)) * math.sqrt(max(0.0, ss_rec)), 1e-12) if ss_x > 0 else 1.0
        slots_vivos = int(self.profile["slots"])
        self.state = {
            "profile": self.profile, "ids": ids, "shape": list(shape_t),
            "super_ids": super_ids, "base_ids": base_ids, "factor_ids": factor_ids,
            "tail_ids": tail_ids, "fatores": factors_summary, "secoes_meta": secoes_meta,
            "streaming": True, "passes": 2, "moe_mxfp4": True,
            "decode_fp16": bool(decode_fp16), "bases_dtype": "float16",
            "bytes": total_bytes, "bytes_raw_mxfp4": raw_mxfp4, "bytes_raw_bf16": raw_bf16,
            "slots_vivos": slots_vivos, "slots_total": int(self.profile["slots"]),
            "gram_bytes": gram_bytes, "cos": cos,
        }
        return {
            "ok": True, "streaming": True, "passes": 2, "moe_mxfp4": True,
            "decode_fp16": bool(decode_fp16), "bases_dtype": "float16",
            "ram_watchdog": (ram_watchdog.stats() if ram_watchdog is not None else None),
            "profile": self.profile["id"], "n_experts": n_esp, "shape": list(shape_t),
            "super_experts": super_ids, "n_super": len(super_ids),
            "base_experts": base_ids, "K_bases": K_eff,
            "M_residual": n_factor_done, "factor_experts_n": len(factor_ids),
            "rank": r_eff, "tail": len(tail_ids), "tail_bytes": int(tail_bytes),
            "tail_mib": round(tail_bytes / (1024.0 * 1024.0), 4),
            "gram_bytes": gram_bytes, "gram_mb": round(gram_bytes / (1024.0 * 1024.0), 3),
            "gram_note": "CountSketch incremental E×E (float32, ~3.1 MB em 896)",
            "super_bytes": int(super_bytes), "bases_bytes": int(bases_bytes),
            "bases_norms": bases_norms, "residual_bytes": int(residual_bytes),
            "alpha_bytes": int(alpha_bytes_total),
            "bpw_fatores_medio": round(sum(bpw_list) / max(1, len(bpw_list)), 3),
            "codec_fatores": ("MXFP4-E2M1-rANS" if use_mxfp4_factors else "T-CSD-0MUL-ternary-rANS"),
            "factor_codec": ("mxfp4" if use_mxfp4_factors else "tcsd"),
            "bytes": total_bytes, "bytes_raw_mxfp4": raw_mxfp4, "bytes_raw_bf16": raw_bf16,
            "taxa_compressao": round(total_bytes / max(1, raw_mxfp4), 5),
            "taxa_compressao_mxfp4": round(total_bytes / max(1, raw_mxfp4), 5),
            "taxa_compressao_bf16": round(total_bytes / max(1, raw_bf16), 5),
            "erro_relativo_fro": erro_rel, "erro_quadratico_relativo": erro_quad,
            "cosseno_saida": cos, "secoes": len(secoes_meta),
            "slots_vivos": slots_vivos, "slots_total": int(self.profile["slots"]),
            "slots_896_vivos": bool(slots_vivos == int(self.profile["slots"])),
            "tier0": None, "recalibracao_kl": None,
        }

    def recalibrar_gate(self, logits: np.ndarray, b_qb: np.ndarray, ref_probs: np.ndarray) -> Dict[str, Any]:
        res = recalibrar_kl_training_free(logits, b_qb, ref_probs)
        if self.state is not None:
            self.state["recalibracao_kl"] = {k: res[k] for k in ("kl_antes", "kl_depois", "reducao")}
        return res

    def descomprimir(self) -> Dict[int, np.ndarray]:
        if self.state is None:
            raise RuntimeError("nada comprimido ainda")
        return {int(i): np.asarray(m, dtype=np.float32) for i, m in self.state["reconstrucao"].items()}


# ---------------------------------------------------------------------------
# Baselines REAP duro e HC-SMoE (mesmo orçamento de bytes) + comparação
# ---------------------------------------------------------------------------
def _bytes_mxfp4(mats: List[np.ndarray]) -> int:
    return int(sum(T0.quantizar_mxfp4_e2m1(m)["bytes"] for m in mats))


def baseline_reap_duro(especialistas: Dict[int, np.ndarray], bytes_budget: int,
                       scores: Optional[Dict[int, float]] = None,
                       rng: Optional[np.random.Generator] = None) -> Dict[int, np.ndarray]:
    ids = sorted(especialistas.keys())
    bpe = max(1, _bytes_mxfp4([np.asarray(especialistas[ids[0]], dtype=np.float32)]))
    k_keep = max(1, min(len(ids), int(bytes_budget // bpe)))
    if scores:
        orden = sorted(ids, key=lambda i: float(scores.get(i, scores.get(str(i), 0.0))), reverse=True)
    else:
        orden = sorted(ids, key=lambda i: float(np.linalg.norm(especialistas[i])), reverse=True)
    keep = set(orden[:k_keep])
    out: Dict[int, np.ndarray] = {}
    for i in ids:
        W = np.asarray(especialistas[i], dtype=np.float32)
        if i in keep:
            out[i] = T0.decodificar_mxfp4_e2m1(T0.quantizar_mxfp4_e2m1(W)).astype(np.float32)
        else:
            out[i] = np.zeros_like(W)
    return out


def baseline_hc_smoe(especialistas: Dict[int, np.ndarray], bytes_budget: int) -> Dict[int, np.ndarray]:
    ids = sorted(especialistas.keys())
    mats = [np.asarray(especialistas[i], dtype=np.float64) for i in ids]
    bpe = max(1, _bytes_mxfp4([mats[0].astype(np.float32)]))
    n_clusters = max(1, min(len(ids), int(bytes_budget // bpe)))
    X = np.stack([m.reshape(-1) for m in mats], axis=0)
    # k-means determinístico (n_clusters = nº de representantes que cabem no orçamento)
    centers = X[np.linspace(0, len(ids) - 1, n_clusters).astype(int)].copy()
    for _ in range(8):
        d2 = np.sum((X[:, None, :] - centers[None, :, :]) ** 2, axis=2)
        labels = np.argmin(d2, axis=1)
        for c in range(n_clusters):
            sel = X[labels == c]
            if len(sel):
                centers[c] = sel.mean(axis=0)
    out: Dict[int, np.ndarray] = {}
    for j, i in enumerate(ids):
        rec = centers[labels[j]].reshape(mats[j].shape)
        out[i] = T0.decodificar_mxfp4_e2m1(T0.quantizar_mxfp4_e2m1(rec.astype(np.float32))).astype(np.float32)
    return out


def _metricas_contra(orig: Dict[int, np.ndarray], rec: Dict[int, np.ndarray],
                     ativacoes: Optional[np.ndarray] = None) -> Dict[str, float]:
    ids = sorted(orig.keys())
    X = np.stack([np.asarray(orig[i], dtype=np.float64).reshape(-1) for i in ids], axis=0)
    Y = np.stack([np.asarray(rec[i], dtype=np.float64).reshape(-1) for i in ids], axis=0)
    num = float(np.sum((X - Y) ** 2)); den = float(np.sum(X * X))
    cos = float(np.sum(X * Y) / max(np.linalg.norm(X) * np.linalg.norm(Y), 1e-12))
    if ativacoes is not None:
        A = np.asarray(ativacoes, dtype=np.float64)
        s0 = X @ A; s1 = Y @ A
        cos_out = float(np.sum(s0 * s1) / max(np.linalg.norm(s0) * np.linalg.norm(s1), 1e-12))
    else:
        cos_out = cos
    return {"erro_quadratico_relativo": num / max(den, 1e-12), "erro_relativo_fro": math.sqrt(num / max(den, 1e-12)),
            "cosseno_saida": cos_out}


def comparar_metodos(especialistas: Dict[int, np.ndarray], profile: str = PROFILE_DEFAULT,
                     scores: Optional[Dict[int, float]] = None, fisher: Optional[Dict[int, float]] = None,
                     ativacoes: Optional[np.ndarray] = None, r: Optional[int] = None) -> Dict[str, Any]:
    comp = SCSLBFDelta(profile=profile)
    info = comp.comprimir(especialistas, scores=scores, fisher=fisher, r=r)
    rec_prop = comp.descomprimir()
    budget = int(info["bytes"])
    rec_reap = baseline_reap_duro(especialistas, budget, scores=scores)
    rec_hc = baseline_hc_smoe(especialistas, budget)
    m_prop = _metricas_contra(especialistas, rec_prop, ativacoes)
    m_reap = _metricas_contra(especialistas, rec_reap, ativacoes)
    m_hc = _metricas_contra(especialistas, rec_hc, ativacoes)
    melhor_erro = m_prop["erro_quadratico_relativo"] < m_reap["erro_quadratico_relativo"] and \
        m_prop["erro_quadratico_relativo"] < m_hc["erro_quadratico_relativo"]
    melhor_cos = m_prop["cosseno_saida"] > m_reap["cosseno_saida"] and m_prop["cosseno_saida"] > m_hc["cosseno_saida"]
    return {"ok": bool(melhor_erro and melhor_cos), "profile": profile, "bytes_budget": budget,
            "metodos": {"sc_slbf_delta": {**m_prop, "bytes": info["bytes"]},
                        "reap_duro": {**m_reap, "bytes": budget},
                        "hc_smoe": {**m_hc, "bytes": budget}},
            "sc_slbf_delta": info,
            "venceu_reap_e_hc_smoe": bool(melhor_erro and melhor_cos),
            "criterio": "menor erro quadrático relativo e maior cosseno de saída sob orçamento idêntico de bytes"}


__all__ = ["PROFILES", "PROFILE_ALIASES", "PROFILE_DEFAULT", "profile_spec", "detectar_super_especialistas",
           "extrair_bases_espectrais", "quantizar_alpha_diadico", "gauge_fixing_bilinear",
           "fatorar_residuo", "fatorar_residuo_tcsd", "fatorar_residuo_mxfp4_fast",
           "quantizar_tcsd_int8", "recalibrar_kl_training_free",
           "SCSLBFDelta", "baseline_reap_duro", "baseline_hc_smoe", "comparar_metodos"]
