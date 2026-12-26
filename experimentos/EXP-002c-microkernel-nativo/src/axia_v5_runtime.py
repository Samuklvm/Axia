"""Runtime Python/ctypes do córtex nativo Axia-Q16 v5 (EXP-002c run_05).

Carrega build/axia_q16_v5.dll (compilada sob demanda por build_native_v5.py),
os parâmetros AnisoCSD2-16 do campeão congelados em resultados/run_04/
model_params_v4.npz e expõe:
  - encode_static / encode_static_q: codificação fixa R=8;
  - adaptive_batch: parada Delta + CoordFreeze;
  - topk_l1: busca exata L1 top-k em AVX2 inteiro (0 MUL).

Nunca modifica os artefatos v3/v4: apenas lê o npz congelado da run_04.
"""

from __future__ import annotations

import ctypes
import sys
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import numpy as np

EXP_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = EXP_DIR / "src"
BUILD = EXP_DIR / "build"
PARAMS_V4 = EXP_DIR / "resultados" / "run_04" / "model_params_v4.npz"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from build_native_v5 import build_v5
from axia_topk import PreparedTopK, packaged_kernel

ONE = 1 << 16
D = 32
EPS_Q = int(round(0.15 * ONE))
ETA_Q = int(round(0.05 * ONE))
PARAM_KEYS = (
    ("W_in", np.int8), ("k_in", np.int32), ("bias_in", np.int32),
    ("W_core", np.int8), ("bias_core", np.int32), ("k1", np.int32),
    ("k2", np.int32), ("sign", np.int32), ("active", np.int32),
    ("p_damp", np.int32), ("e1", np.int32), ("e2", np.int32), ("s2", np.int32),
)


def f2q(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, dtype=np.float64)
    q = np.rint(x * float(ONE)).astype(np.int64)
    q = np.clip(q, -(1 << 31), (1 << 31) - 1)
    return q.astype(np.int32)


def ensure_v5_built() -> Dict[str, Any]:
    # Uma DLL já existente pode ser anterior à correção do cache.
    outputs = (BUILD / "axia_q16_v5.dll", BUILD / "kernel_axia_q16_v5.s")
    sources = (SRC_DIR / "axia_topk_index.h", SRC_DIR / "kernel_axia_q16_v5.c",)
    newest = max((p.stat().st_mtime_ns for p in sources if p.is_file()), default=0)
    if any(not p.is_file() or p.stat().st_mtime_ns < newest for p in outputs):
        return build_v5()
    return {
        "dll_axia_v5": str((BUILD / "axia_q16_v5.dll").relative_to(EXP_DIR)).replace("\\", "/"),
        "asm_axia_v5": str((BUILD / "kernel_axia_q16_v5.s").relative_to(EXP_DIR)).replace("\\", "/"),
        "built_now": False,
    }


class AxiaQ16V5:
    """Córtex Axia-Q16 v5 + busca exata L1 top-k AVX2 (0 MUL)."""

    def __init__(
        self, params_path: Optional[Path] = None, dll_path: Optional[Path] = None,
        auto_build: bool = True,
    ) -> None:
        packaged = packaged_kernel(EXP_DIR, "v5")
        if auto_build and packaged is None:
            ensure_v5_built()
        self.dll_path = Path(dll_path) if dll_path else (packaged or BUILD / "axia_q16_v5.dll")
        self.params_path = Path(params_path) if params_path else PARAMS_V4
        if not self.dll_path.exists():
            raise FileNotFoundError(f"DLL v5 ausente: {self.dll_path}")
        raw = np.load(self.params_path)
        self.params: Dict[str, np.ndarray] = {}
        self._arrs: Dict[str, np.ndarray] = {}
        for key, dt in PARAM_KEYS:
            self.params[key] = np.asarray(raw[key])
            self._arrs[key] = np.ascontiguousarray(raw[key], dtype=dt)
        self.dll = ctypes.CDLL(str(self.dll_path))
        d = self.dll
        d.axia_q16_load_params_v4.argtypes = [ctypes.c_void_p] * 13
        d.axia_q16_load_params_v4.restype = None
        d.axia_q16_load_params_v4(*[self._arrs[k].ctypes.data for k, _ in PARAM_KEYS])
        d.axia_q16_static_r8_batch.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int32]
        d.axia_q16_static_r8_batch.restype = None
        d.axia_q16_adaptive_batch.argtypes = (
            [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int32] + [ctypes.c_int32] * 4
            + [ctypes.c_void_p] * 3
        )
        d.axia_q16_adaptive_batch.restype = ctypes.c_int32
        d.axia_q16_zero_delta_batch.argtypes = [ctypes.c_void_p, ctypes.c_void_p] + [ctypes.c_int32] * 5
        d.axia_q16_zero_delta_batch.restype = ctypes.c_int32
        d.axia_q16_static_r8_one.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        d.axia_q16_static_r8_one.restype = None
        d.axia_q16_adaptive_cf_one.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        d.axia_q16_adaptive_cf_one.restype = ctypes.c_int32
        d.axia_q16_zero_delta_one.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        d.axia_q16_zero_delta_one.restype = ctypes.c_int32
        d.axia_q16_topk_l1_avx2.argtypes = [
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int32, ctypes.c_int32,
            ctypes.c_void_p, ctypes.c_void_p,
        ]
        d.axia_q16_topk_l1_avx2.restype = ctypes.c_int32

    # -- codificação ---------------------------------------------------------
    def encode_static_q(self, xq: np.ndarray) -> np.ndarray:
        xq = np.ascontiguousarray(xq, dtype=np.int32)
        if xq.ndim == 1:
            xq = xq[None, :]
        n = int(xq.shape[0])
        Y = np.zeros((n, D), dtype=np.int32)
        step = 64
        for s in range(0, n, step):
            m = min(step, n - s)
            block = np.ascontiguousarray(xq[s:s + m], dtype=np.int32)
            self.dll.axia_q16_static_r8_batch(block.ctypes.data, Y[s:s + m].ctypes.data, m)
        return Y

    def encode_static(self, features: np.ndarray) -> np.ndarray:
        feats = np.asarray(features, dtype=np.float32)
        if feats.ndim == 1:
            feats = feats[None, :]
        return self.encode_static_q(f2q(feats))

    def encode_static_one_q(self, xq: np.ndarray) -> np.ndarray:
        x = np.ascontiguousarray(xq, dtype=np.int32).reshape(-1)
        if x.size != D:
            raise ValueError(f"esperado vetor de {D} int32, recebido {x.size}")
        y = np.zeros(D, dtype=np.int32)
        self.dll.axia_q16_static_r8_one(x.ctypes.data, y.ctypes.data)
        return y

    def encode_adaptive_one_q(self, xq: np.ndarray) -> Tuple[np.ndarray, int]:
        x = np.ascontiguousarray(xq, dtype=np.int32).reshape(-1)
        if x.size != D:
            raise ValueError(f"esperado vetor de {D} int32, recebido {x.size}")
        y = np.zeros(D, dtype=np.int32)
        steps = int(self.dll.axia_q16_adaptive_cf_one(x.ctypes.data, y.ctypes.data))
        return y, steps

    def adaptive_batch(
        self, xq: np.ndarray, eps_q: int = EPS_Q, eta_q: int = ETA_Q,
        max_steps: int = 8, use_freeze: int = 1,
    ) -> Tuple[np.ndarray, np.ndarray, int, int, int]:
        xq = np.ascontiguousarray(xq, dtype=np.int32)
        if xq.ndim == 1:
            xq = xq[None, :]
        n = int(xq.shape[0])
        Y = np.zeros((n, D), dtype=np.int32)
        steps = np.zeros(n, dtype=np.int32)
        rf = np.zeros(1, dtype=np.int32)
        re = np.zeros(1, dtype=np.int32)
        total = int(self.dll.axia_q16_adaptive_batch(
            xq.ctypes.data, Y.ctypes.data, n, int(eps_q), int(eta_q), int(max_steps),
            int(use_freeze), steps.ctypes.data, rf.ctypes.data, re.ctypes.data,
        ))
        return Y, steps, total, int(rf[0]), int(re[0])

    # -- busca exata top-k L1 ------------------------------------------------
    def prepare_topk(self, index_q: np.ndarray) -> PreparedTopK:
        """Prepara uma cópia do índice para consultas repetidas com desempate por ID."""
        return PreparedTopK(self.dll, index_q)

    def topk_l1(
        self, query_q: np.ndarray, index_q: np.ndarray, top_k: int = 10,
    ) -> Tuple[np.ndarray, np.ndarray]:
        q = np.ascontiguousarray(query_q, dtype=np.int32).reshape(-1)
        if q.size != D:
            raise ValueError(f"query deve ter {D} int32, recebido {q.size}")
        idx = np.ascontiguousarray(index_q, dtype=np.int32)
        if idx.ndim != 2 or idx.shape[1] != D:
            raise ValueError(f"index deve ter shape (N,{D}), recebido {idx.shape}")
        n = int(idx.shape[0])
        k = int(max(0, min(int(top_k), 64, n)))
        out_i = np.full(max(k, 1), -1, dtype=np.int32)
        out_d = np.full(max(k, 1), 0, dtype=np.int32)
        got = int(self.dll.axia_q16_topk_l1_avx2(
            q.ctypes.data, idx.ctypes.data, n, int(top_k), out_i.ctypes.data, out_d.ctypes.data,
        ))
        return out_i[:got].copy(), out_d[:got].copy()

    def topk_l1_batch(
        self, queries_q: np.ndarray, index_q: np.ndarray, top_k: int = 10,
    ) -> Tuple[np.ndarray, np.ndarray]:
        queries_q = np.ascontiguousarray(queries_q, dtype=np.int32)
        idx = np.ascontiguousarray(index_q, dtype=np.int32)
        nq = int(queries_q.shape[0])
        k = int(min(int(top_k), 64, idx.shape[0]))
        out_i = np.zeros((nq, k), dtype=np.int32)
        out_d = np.zeros((nq, k), dtype=np.int32)
        for r in range(nq):
            ri = np.zeros(k, dtype=np.int32)
            rd = np.zeros(k, dtype=np.int32)
            got = int(self.dll.axia_q16_topk_l1_avx2(
                queries_q[r].ctypes.data, idx.ctypes.data, int(idx.shape[0]),
                int(top_k), ri.ctypes.data, rd.ctypes.data,
            ))
            out_i[r, :got] = ri[:got]
            out_d[r, :got] = rd[:got]
        return out_i, out_d


def raw_l1_topk_reference(
    query_q: np.ndarray, index_q: np.ndarray, top_k: int = 10,
) -> Tuple[np.ndarray, np.ndarray]:
    """Referência L1 bruta em int64 com desempate por menor índice."""
    q = np.asarray(query_q, dtype=np.int64).reshape(-1)
    idx = np.asarray(index_q, dtype=np.int64)
    dist = np.abs(idx - q[None, :]).sum(axis=1)
    order = np.lexsort((np.arange(idx.shape[0], dtype=np.int64), dist))[:top_k]
    return order.astype(np.int32), dist[order].astype(np.int32)
