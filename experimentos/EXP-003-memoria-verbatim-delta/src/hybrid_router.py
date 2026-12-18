"""Roteador hibrido de memoria (EXP-003) acoplado ao micro-kernel Axia-Q16 v4 (MUL=0).

Carrega os parametros exportados do campeao AnisoCSD2-16 na Fase 3
(resultados/run_04/model_params_v4.npz) na DLL nativa build/axia_q16_v4.dll,
codifica simbolos/ASTs da memoria literal em Q16.16 e responde consultas
hierarquicas por vizinho mais proximo L1 no espaco tangente.
"""

from __future__ import annotations

import ctypes
import hashlib
import math
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

EPS_Q = 9830
ETA_Q = 3277
ONE = 1 << 16


def hash_feature_vec(key: str, dim: int = 32) -> np.ndarray:
    out: List[float] = []
    counter = 0
    while len(out) < dim:
        h = hashlib.md5(f"{key}|{counter}".encode("utf-8")).digest()
        for i in range(0, len(h), 2):
            if len(out) >= dim:
                break
            out.append(int.from_bytes(h[i:i + 2], "little") / 65535.0 * 2.0 - 1.0)
        counter += 1
    arr = np.asarray(out[:dim], dtype=np.float64)
    return arr / (np.linalg.norm(arr) + 1e-12)


def symbol_embedding(sym: Dict[str, Any]) -> np.ndarray:
    v = (
        0.55 * hash_feature_vec(f"ast:{sym.get('ast_type')}")
        + 0.55 * hash_feature_vec(f"name:{sym.get('name')}")
        + 0.50 * hash_feature_vec(f"parent:{sym.get('parent')}")
        + 0.45 * hash_feature_vec(f"root:{sym.get('parent_root')}")
    )
    return v


class AxiaV4Router:
    def __init__(self, params_path: str | Path, dll_path: str | Path) -> None:
        self.params_path = Path(params_path)
        self.dll_path = Path(dll_path)
        if not self.params_path.exists():
            raise FileNotFoundError(f"params v4 ausente: {self.params_path} (rode EXP-002c run_04 antes)")
        if not self.dll_path.exists():
            raise FileNotFoundError(f"DLL v4 ausente: {self.dll_path} (compile com build_native.py)")
        z = np.load(self.params_path, allow_pickle=False)
        self._arrs: Dict[str, np.ndarray] = {}
        dll = ctypes.CDLL(str(self.dll_path))
        specs = (
            ("W_in", np.int8), ("k_in", np.int32), ("bias_in", np.int32),
            ("W_core", np.int8), ("bias_core", np.int32), ("k1", np.int32),
            ("k2", np.int32), ("sign", np.int32), ("active", np.int32),
            ("p_damp", np.int32), ("e1", np.int32), ("e2", np.int32), ("s2", np.int32),
        )
        for key, dt in specs:
            self._arrs[key] = np.ascontiguousarray(z[key], dtype=dt)
        dll.axia_q16_load_params_v4.argtypes = [ctypes.c_void_p] * 13
        dll.axia_q16_load_params_v4.restype = None
        dll.axia_q16_load_params_v4(*[self._arrs[k].ctypes.data for k, _ in specs])
        dll.axia_q16_static_r8_batch.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int32]
        dll.axia_q16_static_r8_batch.restype = None
        dll.axia_q16_adaptive_batch.argtypes = (
            [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int32] + [ctypes.c_int32] * 4
            + [ctypes.c_void_p] * 3
        )
        dll.axia_q16_adaptive_batch.restype = ctypes.c_int32
        self.dll = dll
        self.index_ids: List[int] = []
        self.index_emb: Optional[np.ndarray] = None
        self.index_names: List[str] = []

    @staticmethod
    def f2q(x: np.ndarray) -> np.ndarray:
        return np.clip(np.rint(np.asarray(x, dtype=np.float64) * ONE).astype(np.int64),
                       -(1 << 31), (1 << 31) - 1).astype(np.int32)

    def encode_static(self, feats: np.ndarray) -> np.ndarray:
        xq = np.ascontiguousarray(self.f2q(feats), dtype=np.int32)
        n = xq.shape[0]
        out = np.zeros((n, 32), dtype=np.int32)
        for s in range(0, n, 64):
            m = min(64, n - s)
            self.dll.axia_q16_static_r8_batch(
                xq[s:s + m].ctypes.data, out[s:s + m].ctypes.data, m
            )
        return out

    def encode_adaptive(self, feats: np.ndarray) -> np.ndarray:
        xq = np.ascontiguousarray(self.f2q(feats), dtype=np.int32)
        n = xq.shape[0]
        out = np.zeros((n, 32), dtype=np.int32)
        steps = np.zeros(max(n, 64), dtype=np.int32)
        rf = np.zeros(1, dtype=np.int32)
        re = np.zeros(1, dtype=np.int32)
        for s in range(0, n, 64):
            m = min(64, n - s)
            self.dll.axia_q16_adaptive_batch(
                xq[s:s + m].ctypes.data, out[s:s + m].ctypes.data, m,
                EPS_Q, ETA_Q, 8, 1,
                steps[s:s + m].ctypes.data, rf.ctypes.data, re.ctypes.data,
            )
        return out

    def build_index(self, symbols: List[Dict[str, Any]]) -> None:
        feats = np.stack([symbol_embedding(s) for s in symbols]).astype(np.float32)
        self.index_emb = self.encode_static(feats)
        self.index_ids = [int(s["id"]) for s in symbols]
        self.index_names = [str(s["name"]) for s in symbols]

    def search_topk(self, q_emb: np.ndarray, k: int = 10) -> List[List[int]]:
        assert self.index_emb is not None
        res: List[List[int]] = []
        for r in range(q_emb.shape[0]):
            dist = np.abs(self.index_emb - q_emb[r]).sum(axis=1, dtype=np.int32)
            kk = min(k, dist.shape[0])
            top = np.argpartition(dist, kk - 1)[:kk]
            top = top[np.argsort(dist[top])]
            res.append([int(i) for i in top])
        return res

    def query_hierarchical(self, symbols: List[Dict[str, Any]], query_ids: List[int],
                           noise: float = 0.0, seed: int = 2026, k: int = 10) -> Dict[str, Any]:
        by_id = {int(s["id"]): s for s in symbols}
        rng = np.random.default_rng(seed)
        feats = []
        for qid in query_ids:
            f = symbol_embedding(by_id[qid])
            if noise > 0:
                f = f + rng.normal(0.0, noise, size=f.shape)
            feats.append(f)
        qf = np.stack(feats).astype(np.float32)
        t0 = time.perf_counter()
        q_emb = self.encode_adaptive(qf)
        top_lists = self.search_topk(q_emb, k=k)
        wall = time.perf_counter() - t0
        hits = 0
        lat_ms: List[float] = []
        for i, qid in enumerate(query_ids):
            t1 = time.perf_counter()
            dist = np.abs(self.index_emb - q_emb[i]).sum(axis=1, dtype=np.int32)
            top = np.argpartition(dist, min(k, len(dist)) - 1)[:k]
            top = top[np.argsort(dist[top])]
            pred_id = self.index_ids[int(top[0])]
            if pred_id == int(qid):
                hits += 1
            lat_ms.append((time.perf_counter() - t1) * 1e3)
        lat_arr = np.asarray(lat_ms, dtype=np.float64)
        return {
            "n_queries": len(query_ids), "top_k": k, "noise": float(noise),
            "accuracy_top1": float(hits / max(len(query_ids), 1)),
            "hits_top1": int(hits),
            "batch_wall_sec": float(wall),
            "us_per_query_batch": float(wall / max(len(query_ids), 1) * 1e6),
            "search_only_p50_ms": float(np.percentile(lat_arr, 50)),
            "search_only_p95_ms": float(np.percentile(lat_arr, 95)),
            "index_size": len(self.index_ids),
            "kernel_calls": {
                "static_r8_batch": True, "adaptive_batch": True, "MUL": 0,
                "params_source": str(self.params_path),
            },
        }
