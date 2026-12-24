"""Wrapper Zero-Zig para `kimi_fused_infer.dll` (AVX2 + Multi-Thread C99).

Executa projecoes BF16-Split (exp8+sm8) e MXFP4 (packed+e8m0) diretamente em
registradores AVX2 sem materializar matrizes float32 de dezenas/centenas de MB.
"""
from __future__ import annotations

import ctypes
from pathlib import Path
from typing import Optional

import numpy as np

from axia_native import dll_loader as DL

REPO_ROOT = Path(__file__).resolve().parents[1]
CSRC = REPO_ROOT / "axia_engine" / "csrc" / "kimi_fused_infer.c"
BUILD_DIR = REPO_ROOT / "axia_engine" / "build" / "kimi_fused"
DLL_PATH = BUILD_DIR / "kimi_fused_infer.dll"
STAMP_PATH = BUILD_DIR / "kimi_fused_infer.sha256"

_LIB: Optional[ctypes.CDLL] = None


def build_kimi_fused_dll(force: bool = False) -> Path:
    ok, _ = DL.can_reuse_packaged_dll(
        DLL_PATH, [CSRC], stamp_path=STAMP_PATH, key="kimi_fused_infer", force=force,
    )
    if ok:
        return DLL_PATH
    cc = DL.require_zig_cc("kimi_fused_infer")
    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    cmd = cc + [
        "-O3", "-std=c99", "-mavx2", "-mfma", "-shared",
        str(CSRC), "-o", str(DLL_PATH),
    ]
    DL.run_cc(cmd, timeout=120)
    STAMP_PATH.write_text(DL.normalized_source_hash([CSRC]), encoding="utf-8", newline="\n")
    return DLL_PATH


def load_kimi_fused_dll(force: bool = False) -> ctypes.CDLL:
    global _LIB
    if _LIB is not None and not force:
        return _LIB
    dll = build_kimi_fused_dll(force=force)
    lib = ctypes.CDLL(str(dll))
    u8p = ctypes.POINTER(ctypes.c_uint8)
    f32p = ctypes.POINTER(ctypes.c_float)
    lib.kimi_bf16_split_matmul_mt.argtypes = [
        u8p, u8p, f32p, f32p,
        ctypes.c_size_t, ctypes.c_size_t, ctypes.c_size_t, ctypes.c_uint32,
    ]
    lib.kimi_bf16_split_matmul_mt.restype = ctypes.c_int
    lib.kimi_mxfp4_matvec_mt.argtypes = [
        u8p, u8p, f32p, f32p,
        ctypes.c_size_t, ctypes.c_size_t, ctypes.c_uint32,
    ]
    lib.kimi_mxfp4_matvec_mt.restype = ctypes.c_int
    lib.kimi_mxfp4_matmul_mt.argtypes = [
        u8p, u8p, f32p, f32p,
        ctypes.c_size_t, ctypes.c_size_t, ctypes.c_size_t, ctypes.c_uint32,
    ]
    lib.kimi_mxfp4_matmul_mt.restype = ctypes.c_int
    _LIB = lib
    return lib


def bf16_split_matmul(
    exp8: np.ndarray,
    sm8: np.ndarray,
    x: np.ndarray,
    rows: int,
    cols: int,
    n_threads: int = 6,
) -> np.ndarray:
    """Calcula X @ W^T diretamente de (exp8, sm8) sem alocar W float32."""
    lib = load_kimi_fused_dll()
    e_c = np.ascontiguousarray(exp8.ravel(), dtype=np.uint8)
    s_c = np.ascontiguousarray(sm8.ravel(), dtype=np.uint8)
    x_arr = np.ascontiguousarray(x, dtype=np.float32)
    is_1d = (x_arr.ndim == 1)
    if is_1d:
        batch_t = 1
        y = np.empty(int(rows), dtype=np.float32)
    else:
        batch_t = int(x_arr.shape[0])
        y = np.empty((batch_t, int(rows)), dtype=np.float32)
    rc = int(lib.kimi_bf16_split_matmul_mt(
        e_c.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
        s_c.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
        x_arr.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
        y.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
        int(rows), int(cols), int(batch_t), int(n_threads),
    ))
    if rc != 0:
        raise RuntimeError(f"kimi_bf16_split_matmul_mt falhou: rc={rc}")
    return y


def mxfp4_matvec(
    packed: np.ndarray,
    scales: np.ndarray,
    x: np.ndarray,
    rows: int,
    cols: int,
    n_threads: int = 6,
) -> np.ndarray:
    """Calcula W_mxfp4 @ x diretamente de (packed_u8, e8m0_u8) sem alocar W float32."""
    return mxfp4_matmul(packed, scales, x, rows, cols, n_threads=n_threads)


def mxfp4_matmul(
    packed: np.ndarray,
    scales: np.ndarray,
    x: np.ndarray,
    rows: int,
    cols: int,
    n_threads: int = 6,
) -> np.ndarray:
    """Calcula X @ W_mxfp4^T para 1D [cols] ou 2D [B, cols] sem alocar W float32."""
    lib = load_kimi_fused_dll()
    p_c = np.ascontiguousarray(packed.ravel(), dtype=np.uint8)
    s_c = np.ascontiguousarray(scales.ravel(), dtype=np.uint8)
    x_arr = np.ascontiguousarray(x, dtype=np.float32)
    is_1d = (x_arr.ndim == 1)
    if is_1d:
        batch_t = 1
        y = np.empty(int(rows), dtype=np.float32)
    else:
        batch_t = int(x_arr.shape[0])
        y = np.empty((batch_t, int(rows)), dtype=np.float32)
    rc = int(lib.kimi_mxfp4_matmul_mt(
        p_c.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
        s_c.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
        x_arr.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
        y.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
        int(rows), int(cols), int(batch_t), int(n_threads),
    ))
    if rc != 0:
        raise RuntimeError(f"kimi_mxfp4_matmul_mt falhou: rc={rc}")
    return y
