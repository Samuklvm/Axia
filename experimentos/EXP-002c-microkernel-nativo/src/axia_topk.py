"""Índice Q16 opcional para muitas consultas L1 sobre os mesmos vetores."""
from __future__ import annotations

import ctypes as ct
from operator import index as as_int
from pathlib import Path

import numpy as np


def _avx2_supported():
    # Detectar com o NumPy já instalado. Um detector ausente usa a DLL x64 básica.
    try:
        from numpy._core._multiarray_umath import __cpu_features__
    except ImportError:
        try:
            from numpy.core._multiarray_umath import __cpu_features__
        except ImportError:
            return False
    return bool(__cpu_features__.get("AVX2", False))


def packaged_kernel(exp: Path, version: str):
    """No instalador, não inferir a idade das DLLs pelo horário de extração do ZIP."""
    if not (exp.parents[1] / "INSTALLER_VERSION.txt").is_file():
        return None
    avx = exp / "build" / f"axia_q16_{version}_avx2.dll"
    if avx.is_file() and _avx2_supported():
        return avx
    return exp / "build" / f"axia_q16_{version}.dll"


def _snapshot(values):
    a = np.asarray(values)
    if (a.ndim != 2 or a.shape[1] != 32 or not 1 <= len(a) <= 1 << 20
            or a.dtype.kind not in "iu" or int(a.min()) < -(1 << 24)
            or int(a.max()) > 1 << 24):
        raise ValueError("Esperada matriz inteira (1..2^20, 32) com |x| <= 2^24")
    out = np.array(a, dtype=np.int32, copy=True, order="C")
    out.flags.writeable = False
    return out


def _bind(lib):
    ptr, i = ct.c_void_p, ct.c_int32
    lib.axia_q16_index_width.argtypes = []
    lib.axia_q16_index_width.restype = i
    lib.axia_q16_group.argtypes = [ptr, i, ptr, ptr, ptr, i]
    lib.axia_q16_group.restype = i
    lib.axia_q16_pack.argtypes = [ptr, i, ptr, ptr]
    lib.axia_q16_pack.restype = None
    lib.axia_q16_search_index.argtypes = [i, ptr, i, ptr, i, ptr, ptr, ptr, i, i, ptr, ptr]
    lib.axia_q16_search_index.restype = ct.c_int64


class PreparedTopK:
    """Cópia independente do índice. Recrie-a para incorporar qualquer alteração."""

    def __init__(self, dll, vectors):
        _bind(dll)
        self._lib = dll
        self._base = _snapshot(vectors)
        n = len(self._base)
        width = dll.axia_q16_index_width()
        if width not in (1, 8, 16):
            raise RuntimeError("Versão incompatível da DLL Q16")
        self._first = np.empty(n, np.int32)
        self._next = np.empty(n, np.int32)
        scratch = np.empty(1 << (2 * n - 1).bit_length(), np.int32)
        m = dll.axia_q16_group(self._base.ctypes.data, n, self._first.ctypes.data,
                               self._next.ctypes.data, scratch.ctypes.data, len(scratch))
        if not 1 <= m <= n:
            raise RuntimeError("Falha na preparação dos grupos Q16")
        self._groups = m
        self._codes = np.zeros(((m + width - 1) & -width, 32), np.uint8)
        dll.axia_q16_pack(self._base.ctypes.data, m, self._first.ctypes.data,
                          self._codes.ctypes.data)
        self._params = (self._base.ctypes.data, n, self._codes.ctypes.data,
                        self._first.ctypes.data, self._next.ctypes.data, m)
        for buf in (self._first, self._next, self._codes):
            buf.flags.writeable = False

    @property
    def groups(self):
        return self._groups

    @property
    def nbytes(self):
        """Buffers persistentes, incluindo a cópia dos vetores originais."""
        return sum(a.nbytes for a in (self._base, self._codes, self._first, self._next))

    def _validate_k(self, k):
        if isinstance(k, (bool, np.bool_)):
            raise ValueError("k deve ser inteiro")
        try:
            k = as_int(k)
        except TypeError as exc:
            raise ValueError("k deve ser inteiro") from exc
        if not 1 <= k <= min(64, len(self._base)):
            raise ValueError("k fora do intervalo do índice")
        return k

    def prepare(self, queries, k=10):
        """Aloca uma execução repetível. Cada chamada sobrescreve as duas saídas."""
        k = self._validate_k(k)
        q = _snapshot(queries)
        ids = np.empty((len(q), k), np.int32)
        distances = np.empty_like(ids)
        # Os ponteiros do NumPy mantêm os respectivos buffers vivos.
        args = (q.ctypes.data_as(ct.c_void_p), len(q), *self._params, k, ids.ctypes.data_as(ct.c_void_p),
                distances.ctypes.data_as(ct.c_void_p))

        def run(filtered=True):
            count = self._lib.axia_q16_search_index(int(bool(filtered)), *args)
            if count < 0:
                raise RuntimeError("Falha na busca Q16")
            return count

        return run, ids, distances

    def search(self, queries, k=10):
        """Recebe uma matriz Q16 (Q, 32) e devolve IDs e distâncias de forma (Q, k)."""
        k = self._validate_k(k)
        q = _snapshot(queries)
        out = np.empty((2, len(q), k), np.int32)
        addr = out.ctypes.data
        count = self._lib.axia_q16_search_index(1, q.ctypes.data, len(q), *self._params,
                                              k, addr, addr + (out.nbytes >> 1))
        if count < 0:
            raise RuntimeError("Falha na busca Q16")
        return out[0], out[1]
