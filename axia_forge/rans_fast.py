"""rANS bit-exato acelerado em C99 (compatível byte-a-byte com shardstream_k31.py)."""
from __future__ import annotations

import ctypes
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

ROOT = Path(__file__).resolve().parent
CSRC = ROOT / "csrc" / "rans_exact.c"
BUILD = ROOT / "build" / "rans"
LIB_NAME = "rans_exact.dll" if os.name == "nt" else "rans_exact.so"
_LIB: Optional[ctypes.CDLL] = None


def build_rans_fast(force: bool = False) -> str:
    global _LIB
    if _LIB is not None and not force:
        return str(BUILD / LIB_NAME)
    from axia_native import dll_loader as DL

    lib = BUILD / LIB_NAME
    stamp = BUILD / "rans_exact.sha256"
    ok_reuse, _ = DL.can_reuse_packaged_dll(
        lib, [CSRC], stamp_path=stamp, key="rans_exact", force=force,
    )
    if not ok_reuse:
        cc = DL.require_zig_cc("rans_exact")
        BUILD.mkdir(parents=True, exist_ok=True)
        DL.run_cc([*cc, "-O3", "-march=native", "-shared", "-o", str(lib), str(CSRC)])
        stamp.write_text(DL.normalized_source_hash([CSRC]), encoding="utf-8", newline="\n")
    libc = ctypes.CDLL(str(lib))
    libc.axia_rans_encode_core.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_int,
                                           ctypes.c_char_p, ctypes.c_size_t]
    libc.axia_rans_encode_core.restype = ctypes.c_size_t
    libc.axia_rans_decode.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_char_p,
                                      ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
    libc.axia_rans_decode.restype = ctypes.c_int
    _LIB = libc
    return str(lib)


def rans_encode_fast(data: bytes, mode: str = "auto") -> Tuple[bytes, Dict[str, Any]]:
    libc = ctypes.CDLL(build_rans_fast()) if _LIB is None else _LIB
    n = len(data)
    if n == 0:
        return b"", {"mode": "order0", "bytes": 0, "ratio": 1.0, "raw_bytes": 0,
                     "order0_bytes": 0, "delta_bytes": 0}
    cap = n * 5 + 4096
    buf = ctypes.create_string_buffer(cap)
    src = ctypes.create_string_buffer(data, n)

    def enc(m: int) -> bytes:
        rc = libc.axia_rans_encode_core(src, n, m, buf, cap)
        if rc == ctypes.c_size_t(-1).value or rc > cap:
            raise RuntimeError("rANS encode C falhou")
        return bytes(buf.raw[:rc])

    if mode == "auto":
        o0 = enc(0)
        dl = enc(1)
        blob, mname = (o0, "order0") if len(o0) <= len(dl) else (dl, "delta")
        o0_len, dl_len = len(o0), len(dl)
    elif mode == "delta":
        blob = enc(1); mname = "delta"; o0_len = dl_len = len(blob)
        # ainda calcula order0 para metadados comparaveis (custo baixo em C)
        o0_len = len(enc(0)); dl_len = len(blob)
    else:
        blob = enc(0); mname = "order0"; o0_len = len(blob); dl_len = len(enc(1))
    return blob, {"mode": mname, "bytes": len(blob), "raw_bytes": n, "ratio": len(blob) / max(n, 1),
                  "order0_bytes": o0_len, "delta_bytes": dl_len}


def rans_decode_fast(blob: bytes) -> bytes:
    if not blob:
        return b""
    libc = ctypes.CDLL(build_rans_fast()) if _LIB is None else _LIB
    n = int.from_bytes(blob[1:5], "little")
    out = ctypes.create_string_buffer(max(1, n))
    outlen = ctypes.c_size_t(0)
    src = ctypes.create_string_buffer(blob, len(blob))
    rc = libc.axia_rans_decode(src, len(blob), out, n, ctypes.byref(outlen))
    if rc != 0:
        raise RuntimeError(f"rANS decode C falhou rc={rc}")
    return out.raw[:outlen.value]


__all__ = ["build_rans_fast", "rans_encode_fast", "rans_decode_fast"]
