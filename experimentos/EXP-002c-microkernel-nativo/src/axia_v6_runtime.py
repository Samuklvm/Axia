"""Runtime Python/ctypes do córtex nativo Axia-Q16 v6 (EXP-002c run_06).

Carrega build/axia_q16_v6.dll (compilada sob demanda por build_native_v6.py),
os parâmetros congelados da run_04 e expõe:
  - encode_static / encode_static_q;
  - adaptive_batch / adaptive_mt (despachante Win32 nativo sem GIL);
  - topk_l1 / topk_l1_batch (busca top-10 exata em lote AVX2 multi-thread);
  - raw_l1_topk_reference para validação exata.

Nunca modifica v3/v4/v5: apenas lê model_params_v4.npz da run_04.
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

from build_native_v6 import build_v6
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


def ensure_v6_built() -> Dict[str, Any]:
    # Uma DLL já existente pode ser anterior à correção do cache.
    outputs = (BUILD / "axia_q16_v6.dll", BUILD / "kernel_axia_q16_v6.s")
    sources = (SRC_DIR / "axia_topk_index.h", SRC_DIR / "kernel_axia_q16_v5.c", SRC_DIR / "make_v6_source.py",
               SRC_DIR / "kernel_axia_q16_v6.c")
    newest = max((p.stat().st_mtime_ns for p in sources if p.is_file()), default=0)
    if any(not p.is_file() or p.stat().st_mtime_ns < newest for p in outputs):
        return build_v6()
    return {
        "dll_axia_v6": str((BUILD / "axia_q16_v6.dll").relative_to(EXP_DIR)).replace("\\", "/"),
        "asm_axia_v6": str((BUILD / "kernel_axia_q16_v6.s").relative_to(EXP_DIR)).replace("\\", "/"),
        "built_now": False,
    }


class AxiaQ16V6:
    """Kernel v6: córtex Q16 + despachante MT Win32 nativo + topk em lote AVX2."""

    def __init__(self, params_path: Optional[Path] = None, dll_path: Optional[Path] = None,
                 auto_build: bool = True) -> None:
        packaged = packaged_kernel(EXP_DIR, "v6")
        if auto_build and packaged is None:
            ensure_v6_built()
        self.dll_path = Path(dll_path) if dll_path else (packaged or BUILD / "axia_q16_v6.dll")
        self.params_path = Path(params_path) if params_path else PARAMS_V4
        if not self.dll_path.exists():
            raise FileNotFoundError(f"DLL v6 ausente: {self.dll_path}")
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
        d.axia_q16_adaptive_mt.argtypes = (
            [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int32] + [ctypes.c_int32] * 5
            + [ctypes.c_void_p] * 3
        )
        d.axia_q16_adaptive_mt.restype = ctypes.c_int32
        d.axia_q16_topk_l1_avx2.argtypes = [
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int32, ctypes.c_int32,
            ctypes.c_void_p, ctypes.c_void_p,
        ]
        d.axia_q16_topk_l1_avx2.restype = ctypes.c_int32
        d.axia_q16_topk_l1_batch_avx2.argtypes = [
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int32, ctypes.c_int32,
            ctypes.c_int32, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int32,
        ]
        d.axia_q16_topk_l1_batch_avx2.restype = ctypes.c_int32

    # -- codificação ---------------------------------------------------------
    def encode_static_q(self, xq: np.ndarray) -> np.ndarray:
        xq = np.ascontiguousarray(xq, dtype=np.int32)
        if xq.ndim == 1:
            xq = xq[None, :]
        n = int(xq.shape[0])
        Y = np.zeros((n, D), dtype=np.int32)
        for s in range(0, n, 64):
            m = min(64, n - s)
            block = np.ascontiguousarray(xq[s:s + m], dtype=np.int32)
            self.dll.axia_q16_static_r8_batch(block.ctypes.data, Y[s:s + m].ctypes.data, m)
        return Y

    def encode_static(self, features: np.ndarray) -> np.ndarray:
        feats = np.asarray(features, dtype=np.float32)
        if feats.ndim == 1:
            feats = feats[None, :]
        return self.encode_static_q(f2q(feats))

    def adaptive_batch(self, xq: np.ndarray, eps_q: int = EPS_Q, eta_q: int = ETA_Q,
                       max_steps: int = 8, use_freeze: int = 1) -> Tuple[np.ndarray, np.ndarray, int, int, int]:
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
            int(use_freeze), steps.ctypes.data, rf.ctypes.data, re.ctypes.data))
        return Y, steps, total, int(rf[0]), int(re[0])

    def adaptive_mt(self, xq: np.ndarray, eps_q: int = EPS_Q, eta_q: int = ETA_Q,
                    max_steps: int = 8, use_freeze: int = 1, n_threads: int = 4
                    ) -> Tuple[np.ndarray, np.ndarray, int, int, int]:
        xq = np.ascontiguousarray(xq, dtype=np.int32)
        if xq.ndim == 1:
            xq = xq[None, :]
        n = int(xq.shape[0])
        Y = np.zeros((n, D), dtype=np.int32)
        steps = np.zeros(n, dtype=np.int32)
        rf = np.zeros(1, dtype=np.int32)
        re = np.zeros(1, dtype=np.int32)
        total = int(self.dll.axia_q16_adaptive_mt(
            xq.ctypes.data, Y.ctypes.data, n, int(eps_q), int(eta_q), int(max_steps),
            int(use_freeze), int(n_threads), steps.ctypes.data, rf.ctypes.data, re.ctypes.data))
        if total < 0:
            raise RuntimeError(f"axia_q16_adaptive_mt retornou erro {total}")
        return Y, steps, total, int(rf[0]), int(re[0])

    # -- top-k L1 ------------------------------------------------------------
    def prepare_topk(self, index_q: np.ndarray) -> PreparedTopK:
        """Prepara uma cópia do índice para consultas repetidas com desempate por ID."""
        return PreparedTopK(self.dll, index_q)

    def topk_l1(self, query_q: np.ndarray, index_q: np.ndarray, top_k: int = 10) -> Tuple[np.ndarray, np.ndarray]:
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
            q.ctypes.data, idx.ctypes.data, n, int(top_k), out_i.ctypes.data, out_d.ctypes.data))
        return out_i[:got].copy(), out_d[:got].copy()

    def topk_l1_batch(self, queries_q: np.ndarray, index_q: np.ndarray, top_k: int = 10,
                      n_threads: int = 1) -> Tuple[np.ndarray, np.ndarray]:
        qs = np.ascontiguousarray(queries_q, dtype=np.int32)
        if qs.ndim != 2 or qs.shape[1] != D:
            raise ValueError(f"queries deve ter shape (Q,{D}), recebido {qs.shape}")
        idx = np.ascontiguousarray(index_q, dtype=np.int32)
        if idx.ndim != 2 or idx.shape[1] != D:
            raise ValueError(f"index deve ter shape (N,{D}), recebido {idx.shape}")
        nq = int(qs.shape[0]); ni = int(idx.shape[0]); k = int(top_k)
        out_i = np.zeros((nq, k), dtype=np.int32)
        out_d = np.zeros((nq, k), dtype=np.int32)
        ret = int(self.dll.axia_q16_topk_l1_batch_avx2(
            qs.ctypes.data, idx.ctypes.data, ni, nq, k,
            out_i.ctypes.data, out_d.ctypes.data, int(n_threads)))
        if ret != nq * k:
            raise RuntimeError(f"axia_q16_topk_l1_batch_avx2 retornou {ret} != {nq * k}")
        return out_i, out_d


def raw_l1_topk_reference(query_q: np.ndarray, index_q: np.ndarray, top_k: int = 10
                          ) -> Tuple[np.ndarray, np.ndarray]:
    q = np.asarray(query_q, dtype=np.int64).reshape(-1)
    idx = np.asarray(index_q, dtype=np.int64)
    dist = np.abs(idx - q[None, :]).sum(axis=1)
    order = np.lexsort((np.arange(idx.shape[0], dtype=np.int64), dist))[: int(top_k)]
    return order.astype(np.int32), dist[order].astype(np.int32)
