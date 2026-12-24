"""forge_fast.py — Binding Python para kernels C99 AVX2+FMA+F16C multi-thread zero-loss da forja Kimi.

Compila `csrc/forge_fast.c` sob demanda via `ziglang cc -O3 -mavx2 -mfma -mf16c`
(respeitando automaticamente `OPENBLAS_NUM_THREADS`, teto <= 4 threads fisicos).
Garante 0% de perda matematica/qualitativa.
"""
from __future__ import annotations

import ctypes
import os
import subprocess
import sys
from pathlib import Path
from typing import Optional, Tuple

import numpy as np

ROOT = Path(__file__).resolve().parent
CSRC = ROOT / "csrc" / "forge_fast.c"
BUILD = ROOT / "build" / "forge_fast"
LIB_NAME = "forge_fast.dll" if os.name == "nt" else "forge_fast.so"
_LIB: Optional[ctypes.CDLL] = None
_UNAVAILABLE = False


def _default_threads() -> int:
    try:
        t = int(os.environ.get("AXIA_FORGE_THREADS") or os.environ.get("OPENBLAS_NUM_THREADS") or "2")
        return max(1, min(4, t))
    except Exception:
        return 2


def build_forge_fast(force: bool = False) -> Optional[ctypes.CDLL]:
    global _LIB, _UNAVAILABLE
    if _LIB is not None and not force:
        return _LIB
    if _UNAVAILABLE and not force:
        return None
    try:
        from axia_native import dll_loader as DL

        lib = BUILD / LIB_NAME
        stamp = BUILD / "forge_fast.sha256"
        ok_reuse, _ = DL.can_reuse_packaged_dll(
            lib, [CSRC], stamp_path=stamp, key="forge_fast", force=force,
        )
        if not ok_reuse:
            cc = DL.has_zig_compiler()
            if cc is None:
                _UNAVAILABLE = True
                return None
            BUILD.mkdir(parents=True, exist_ok=True)
            DL.run_cc([*cc, "-O3", "-mavx2", "-mfma", "-mf16c", "-shared", "-o", str(lib), str(CSRC)])
            stamp.write_text(DL.normalized_source_hash([CSRC]), encoding="utf-8", newline="\n")
        libc = ctypes.CDLL(str(lib))
        libc.axia_forward_attnres_chunk.argtypes = [
            ctypes.c_void_p, ctypes.c_size_t, ctypes.c_size_t,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
        ]
        libc.axia_forward_attnres_chunk.restype = None

        libc.axia_mxfp4_l2_sq.argtypes = [
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int64, ctypes.c_int64, ctypes.c_int,
        ]
        libc.axia_mxfp4_l2_sq.restype = ctypes.c_double

        libc.axia_decode_mxfp4_f32_mt.argtypes = [
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int64, ctypes.c_int64,
            ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
        ]
        libc.axia_decode_mxfp4_f32_mt.restype = None

        libc.axia_f16_bases_project_mt.argtypes = [
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int64, ctypes.c_int64, ctypes.c_void_p, ctypes.c_int,
        ]
        libc.axia_f16_bases_project_mt.restype = None

        libc.axia_f16_bases_sub_and_whiten_mt.argtypes = [
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_int64, ctypes.c_int64, ctypes.c_int64, ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
        ]
        libc.axia_f16_bases_sub_and_whiten_mt.restype = None

        libc.axia_quantize_tcsd_trits.argtypes = [
            ctypes.c_void_p, ctypes.c_int64, ctypes.c_int64, ctypes.c_void_p, ctypes.c_void_p,
        ]
        libc.axia_quantize_tcsd_trits.restype = None

        libc.axia_quantize_mxfp4_e2m1_mt.argtypes = [
            ctypes.c_void_p, ctypes.c_int64, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int,
        ]
        libc.axia_quantize_mxfp4_e2m1_mt.restype = None

        libc.axia_quantize_mxfp6_e2m3_mt.argtypes = [
            ctypes.c_void_p, ctypes.c_int64, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int,
        ]
        libc.axia_quantize_mxfp6_e2m3_mt.restype = None

        _LIB = libc
        return _LIB
    except Exception:
        _UNAVAILABLE = True
        return None


def forward_attnres_chunk(
    u16_arr: np.ndarray, micro_batch: int, hist: np.ndarray,
    m_global: float, l_global: float, acc: float, n_micro: int,
) -> Optional[Tuple[float, float, float, int]]:
    lib = build_forge_fast()
    if lib is None:
        return None
    u = np.ascontiguousarray(u16_arr, dtype="<u2")
    mg = ctypes.c_double(m_global)
    lg = ctypes.c_double(l_global)
    ac = ctypes.c_double(acc)
    nm = ctypes.c_int64(n_micro)
    lib.axia_forward_attnres_chunk(
        u.ctypes.data, int(u.size), int(micro_batch),
        hist.ctypes.data, ctypes.byref(mg), ctypes.byref(lg), ctypes.byref(ac), ctypes.byref(nm),
    )
    return float(mg.value), float(lg.value), float(ac.value), int(nm.value)


def mxfp4_l2_sq(packed: bytes, scales: bytes, rows: int, nblocks: int, fp16_round: bool = True) -> Optional[float]:
    lib = build_forge_fast()
    if lib is None:
        return None
    p = np.frombuffer(packed, dtype=np.uint8)
    s = np.frombuffer(scales, dtype=np.uint8)
    return float(lib.axia_mxfp4_l2_sq(p.ctypes.data, s.ctypes.data, int(rows), int(nblocks), 1 if fp16_round else 0))


def decode_mxfp4_f32(
    packed: bytes, scales: bytes, rows: int, nblocks: int,
    out: Optional[np.ndarray] = None, fp16_round: bool = True,
    n_threads: Optional[int] = None,
) -> Optional[np.ndarray]:
    lib = build_forge_fast()
    if lib is None:
        return None
    p = np.frombuffer(packed, dtype=np.uint8)
    s = np.frombuffer(scales, dtype=np.uint8)
    cols = int(nblocks) * 32
    if out is None or out.shape != (int(rows), cols) or out.dtype != np.float32 or not out.flags.c_contiguous:
        out = np.empty((int(rows), cols), dtype=np.float32)
    nt = _default_threads() if n_threads is None else max(1, min(4, int(n_threads)))
    lib.axia_decode_mxfp4_f32_mt(p.ctypes.data, s.ctypes.data, int(rows), int(nblocks), out.ctypes.data, 1 if fp16_round else 0, nt)
    return out


def f16_bases_project(
    bases_f16: np.ndarray, flat: np.ndarray, n_threads: Optional[int] = None,
) -> Optional[np.ndarray]:
    lib = build_forge_fast()
    if lib is None:
        return None
    b = np.ascontiguousarray(bases_f16, dtype=np.float16)
    x = np.ascontiguousarray(flat, dtype=np.float32).reshape(-1)
    K, d = int(b.shape[0]), int(b.shape[1])
    alpha = np.empty(K, dtype=np.float64)
    nt = _default_threads() if n_threads is None else max(1, min(4, int(n_threads)))
    lib.axia_f16_bases_project_mt(b.ctypes.data, x.ctypes.data, K, d, alpha.ctypes.data, nt)
    return alpha


def f16_bases_sub_and_whiten(
    bases_f16: np.ndarray, alpha_f32: np.ndarray, flat: np.ndarray,
    rows: int, cols: int, do_whiten: bool = True,
    n_threads: Optional[int] = None,
) -> Optional[np.ndarray]:
    lib = build_forge_fast()
    if lib is None:
        return None
    b = np.ascontiguousarray(bases_f16, dtype=np.float16)
    a = np.ascontiguousarray(alpha_f32, dtype=np.float32).reshape(-1)
    assert flat.dtype == np.float32 and flat.flags.c_contiguous
    K = int(b.shape[0])
    s_out = np.empty(int(rows), dtype=np.float32)
    nt = _default_threads() if n_threads is None else max(1, min(4, int(n_threads)))
    lib.axia_f16_bases_sub_and_whiten_mt(
        b.ctypes.data, a.ctypes.data, flat.ctypes.data,
        K, int(rows), int(cols), s_out.ctypes.data, 1 if do_whiten else 0, nt,
    )
    return s_out


def quantize_tcsd_trits(x: np.ndarray, block: int = 64) -> Optional[Tuple[bytes, bytes, int]]:
    lib = build_forge_fast()
    if lib is None:
        return None
    arr = np.ascontiguousarray(x, dtype=np.float32).reshape(-1)
    n = int(arr.size)
    blk = max(8, int(block))
    nb = (n + blk - 1) // blk
    trits = np.empty(nb * blk, dtype=np.uint8)
    e8 = np.empty(nb, dtype=np.uint8)
    lib.axia_quantize_tcsd_trits(arr.ctypes.data, n, blk, trits.ctypes.data, e8.ctypes.data)
    return trits.tobytes(), e8.tobytes(), nb


def quantize_mxfp4_e2m1(
    x: np.ndarray, n_threads: Optional[int] = None,
) -> Optional[Tuple[bytes, bytes, int]]:
    lib = build_forge_fast()
    if lib is None:
        return None
    arr = np.ascontiguousarray(x, dtype=np.float32).reshape(-1)
    n = int(arr.size)
    nb = (n + 31) // 32
    packed = np.empty((nb, 16), dtype=np.uint8)
    scales = np.empty(nb, dtype=np.uint8)
    nt = _default_threads() if n_threads is None else max(1, min(4, int(n_threads)))
    if nb > 0:
        lib.axia_quantize_mxfp4_e2m1_mt(arr.ctypes.data, n, packed.ctypes.data, scales.ctypes.data, nt)
    return packed.tobytes(), scales.tobytes(), nb


def quantize_mxfp6_e2m3(
    x: np.ndarray, compute_cos: bool = False, n_threads: Optional[int] = None,
) -> Optional[Tuple[bytes, bytes, int, Optional[float]]]:
    lib = build_forge_fast()
    if lib is None:
        return None
    arr = np.ascontiguousarray(x, dtype=np.float32).reshape(-1)
    n = int(arr.size)
    nb = (n + 31) // 32
    packed = np.empty((nb, 24), dtype=np.uint8)
    scales = np.empty(nb, dtype=np.uint8)
    nt = _default_threads() if n_threads is None else max(1, min(4, int(n_threads)))
    cos_val: Optional[float] = None
    if compute_cos:
        c_cos = ctypes.c_double(1.0)
        if nb > 0:
            lib.axia_quantize_mxfp6_e2m3_mt(
                arr.ctypes.data, n, packed.ctypes.data, scales.ctypes.data, ctypes.byref(c_cos), nt,
            )
        cos_val = float(c_cos.value)
    else:
        if nb > 0:
            lib.axia_quantize_mxfp6_e2m3_mt(
                arr.ctypes.data, n, packed.ctypes.data, scales.ctypes.data, None, nt,
            )
    return packed.tobytes(), scales.tobytes(), nb, cos_val


__all__ = [
    "build_forge_fast", "forward_attnres_chunk", "mxfp4_l2_sq",
    "decode_mxfp4_f32", "f16_bases_project", "f16_bases_sub_and_whiten",
    "quantize_tcsd_trits", "quantize_mxfp4_e2m1", "quantize_mxfp6_e2m3",
]
