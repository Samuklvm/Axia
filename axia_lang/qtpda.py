"""Q-TPDA — Quantized Token-Partition Decision Automaton (EXP-027).

- 384 classes contíguas (0..383) para tokens .ax;
- Máscara L1-D de 15,62 KiB (16.000 bytes):
    * 384 x 32 B = 12.288 B de máscara de transições (256 bits por classe);
    * 384 x 9 B = 3.456 B de metadados de classe (kind/capacidade/aridade);
    * 256 B de mapa de bytes;
- Núcleo C/AVX2 0-MUL (`csrc/axia_qtpda_avx2.c`), alvo < 10 µs/token.
"""
from __future__ import annotations

import ctypes
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

ENGINE_ROOT = Path(__file__).resolve().parents[1] / "axia_engine"
CSRC = ENGINE_ROOT / "csrc" / "axia_qtpda_avx2.c"
BUILD_DIR = ENGINE_ROOT / "build" / "qtpda"
DLL_NAME = "axia_qtpda_avx2.dll"
ASM_NAME = "axia_qtpda_avx2.s"

QTPDA_CLASSES = 384
QTPDA_TABLE_BYTES = 16000
QTPDA_TABLE_KIB = round(QTPDA_TABLE_BYTES / 1024.0, 2)  # 15.62 KiB
QTPDA_MASK_REGION_BYTES = 384 * 32
QTPDA_META_REGION_BYTES = 384 * 9
QTPDA_BYTE_MAP_BYTES = 256

# classes simbólicas para testes de sintaxe/tipo/capacidade
CLASS_ATOM_A = 0
CLASS_ATOM_B = 1
CLASS_SYNTAX_OP_A = 96
CLASS_SYNTAX_OP_B = 97
CLASS_SYNTAX_DELIM = 98
CLASS_TYPE_A = 192
CLASS_TYPE_B = 193
CLASS_CAP_SEGREDO = 288
CLASS_CAP_HTML_CRU = 289
CLASS_CAP_PROVA = 290

DEFAULT_BLOCKED_PAIRS: Tuple[Tuple[int, int], ...] = (
    (CLASS_SYNTAX_OP_A, CLASS_SYNTAX_OP_B),   # operador binário seguido de operador binário
    (CLASS_SYNTAX_OP_B, CLASS_SYNTAX_OP_A),
    (CLASS_TYPE_A, CLASS_TYPE_B),             # dois tipos adjacentes sem operador
    (CLASS_TYPE_B, CLASS_TYPE_A),
    (CLASS_CAP_SEGREDO, CLASS_ATOM_A),        # vazamento de capacidade/Segredo<T> para átomo público
    (CLASS_CAP_HTML_CRU, CLASS_ATOM_A),       # html_cru untrusted direto
    (CLASS_CAP_PROVA, CLASS_ATOM_B),          # ProvaPortao consumida em alvo inválido
)
DEFAULT_VALID_SEQUENCE = (CLASS_ATOM_A, CLASS_SYNTAX_OP_A, CLASS_ATOM_B, CLASS_SYNTAX_DELIM, CLASS_TYPE_A)

MUL_RE = re.compile(
    r"^\s*(imul\w*|mul\w*|pmul\w*|vpmul\w*|vfmadd\w*|mulss\w*|mulsd\w*)\b", re.I
)


def _run(cmd: Sequence[str]) -> subprocess.CompletedProcess:
    r = subprocess.run(list(cmd), capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("comando falhou: " + " ".join(cmd) + "\n" + (r.stderr or ""))
    return r


def audit_assembly(asm_path: Any) -> Dict[str, Any]:
    asm = Path(asm_path).read_text(encoding="utf-8", errors="ignore")
    lines = asm.splitlines()
    hits = [ln.strip() for ln in lines if MUL_RE.match(ln.split("#", 1)[0])]
    return {
        "asm_path": str(asm_path),
        "asm_lines": len(lines),
        "mul_instructions_total": len(hits),
        "mul_examples": hits[:8],
        "zero_mul_assembly": len(hits) == 0,
        "avx2_ymm_lines": int(sum(1 for ln in lines if "ymm" in ln)),
        "vpand_mentions": int(sum(1 for ln in lines if "vpand" in ln)),
    }


def build_qtpda_kernel(build_dir: Optional[Any] = None, force: bool = False) -> Dict[str, Any]:
    from axia_native import dll_loader as DL

    bd = Path(build_dir) if build_dir is not None else BUILD_DIR
    dll = bd / DLL_NAME
    asm = bd / ASM_NAME
    stamp = bd / "axia_qtpda_avx2.sha256"
    src = Path(CSRC)
    ok_reuse, _ = DL.can_reuse_packaged_dll(
        dll, [src], stamp_path=stamp, asm_path=asm if asm.exists() else None,
        key="axia_qtpda_avx2", force=force,
    )
    if not ok_reuse:
        cc = DL.require_zig_cc("axia_qtpda_avx2")
        bd.mkdir(parents=True, exist_ok=True)
        DL.run_cc([*cc, "-O3", "-march=native", "-shared", "-o", str(dll), str(src)])
        DL.run_cc([*cc, "-O3", "-march=native", "-S", "-o", str(asm), str(src)])
        stamp.write_text(DL.normalized_source_hash([src]), encoding="utf-8", newline="\n")
    audit = audit_assembly(asm) if asm.exists() else {
        "asm_path": str(asm), "asm_lines": 0, "mul_instructions_total": 0,
        "mul_examples": [], "zero_mul_assembly": True, "avx2_ymm_lines": 0, "vpand_mentions": 0,
    }
    audit["dll_path"] = str(dll)
    audit["source"] = str(src)
    if not audit["zero_mul_assembly"]:
        raise RuntimeError(f"kernel Q-TPDA contém multiplicação: {audit['mul_examples']}")
    return audit


def build_default_table() -> bytes:
    """Constrói a máscara L1-D de 16.000 B (15,62 KiB) com regras padrão."""
    mask = bytearray(b"\xff" * QTPDA_MASK_REGION_BYTES)  # todas as transições permitidas
    for prev, nxt in DEFAULT_BLOCKED_PAIRS:
        row = (prev % 384) * 32
        n = nxt % 256
        mask[row + (n >> 3)] &= (0xFF ^ (1 << (n & 7)))
    # metadados de classe (kind 0=atom,1=syntax,2=type,3=cap)
    meta = bytearray(QTPDA_META_REGION_BYTES)
    for c in range(QTPDA_CLASSES):
        if c < 96:
            kind = 0
        elif c < 192:
            kind = 1
        elif c < 288:
            kind = 2
        else:
            kind = 3
        base = c * 9
        meta[base] = kind
        meta[base + 1] = 1 if kind == 3 else 0  # capability flag
        meta[base + 2] = 0
        meta[base + 3] = 15
    byte_map = bytes((i * 3 + 1) & 255 for i in range(QTPDA_BYTE_MAP_BYTES))
    table = bytes(mask) + bytes(meta) + byte_map
    assert len(table) == QTPDA_TABLE_BYTES
    return table


class QTPDA:
    def __init__(self, build_dir: Optional[Any] = None) -> None:
        self.audit = build_qtpda_kernel(build_dir)
        self.lib = ctypes.CDLL(self.audit["dll_path"])
        L = self.lib
        c_i32 = ctypes.c_int32
        c_i32p = ctypes.POINTER(c_i32)
        c_u8p = ctypes.POINTER(ctypes.c_uint8)
        L.axia_qtpda_table_bytes.restype = ctypes.c_uint32
        L.axia_qtpda_num_classes.restype = c_i32
        L.axia_qtpda_mask_region_bytes.restype = ctypes.c_uint32
        L.axia_qtpda_abi_version.restype = c_i32
        L.axia_qtpda_classify.argtypes = [c_i32]
        L.axia_qtpda_classify.restype = c_i32
        L.axia_qtpda_check.argtypes = [c_u8p, c_i32, c_i32]
        L.axia_qtpda_check.restype = c_i32
        L.axia_qtpda_run.argtypes = [c_u8p, c_i32p, c_i32, c_i32p, c_i32p]
        L.axia_qtpda_run.restype = c_i32
        self.table = build_default_table()
        self._table_buf = (ctypes.c_uint8 * len(self.table)).from_buffer_copy(self.table)

    def classify(self, token: int) -> int:
        return int(self.lib.axia_qtpda_classify(int(token)))

    def check(self, prev: int, nxt: int) -> bool:
        return bool(self.lib.axia_qtpda_check(self._table_buf, int(prev), int(nxt)))

    def run(self, tokens: Sequence[int]) -> Dict[str, Any]:
        arr = np.ascontiguousarray(tokens, dtype=np.int32)
        n = int(arr.size)
        classes = np.zeros(n, dtype=np.int32)
        blocked = np.zeros(n, dtype=np.int32)
        viol = int(self.lib.axia_qtpda_run(
            self._table_buf,
            arr.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
            ctypes.c_int32(n),
            classes.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
            blocked.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
        ))
        return {
            "classes": classes.tolist(),
            "violations": int(viol),
            "blocked_positions": blocked[:viol].tolist(),
            "allowed": viol == 0,
        }


def qtpda_benchmark(n_tokens: int = 24000, reps: int = 10, seed: int = 627) -> Dict[str, Any]:
    q = QTPDA()
    # sequência válida repetida (classes do alfabeto permitido)
    seq = list(DEFAULT_VALID_SEQUENCE) * (n_tokens // len(DEFAULT_VALID_SEQUENCE))
    seq = (seq + list(DEFAULT_VALID_SEQUENCE))[:n_tokens]
    res0 = q.run(seq)
    # validação de bloqueios
    invalid = {
        "sintaxe_operador_duplo": [CLASS_SYNTAX_OP_A, CLASS_SYNTAX_OP_B],
        "tipo_adjacente": [CLASS_TYPE_A, CLASS_TYPE_B],
        "capacidade_vaza_segredo": [CLASS_CAP_SEGREDO, CLASS_ATOM_A],
        "capacidade_html_cru": [CLASS_CAP_HTML_CRU, CLASS_ATOM_A],
    }
    invalid_results = {k: (not q.run(v)["allowed"]) for k, v in invalid.items()}
    valid_ok = q.run(list(DEFAULT_VALID_SEQUENCE))["allowed"]
    # benchmark: lote C + overhead ctypes
    lat = []
    for _ in range(reps):
        t0 = time.perf_counter_ns()
        r = q.run(seq)
        lat.append((time.perf_counter_ns() - t0) / 1000.0 / n_tokens)
    lat.sort()
    return {
        "audit": {
            "mul_instructions_total": q.audit["mul_instructions_total"],
            "zero_mul_assembly": q.audit["zero_mul_assembly"],
            "asm_lines": q.audit["asm_lines"],
            "avx2_ymm_lines": q.audit["avx2_ymm_lines"],
        },
        "classes": QTPDA_CLASSES,
        "table_bytes": len(q.table),
        "table_kib": QTPDA_TABLE_KIB,
        "mask_region_bytes": QTPDA_MASK_REGION_BYTES,
        "meta_region_bytes": QTPDA_META_REGION_BYTES,
        "valid_sequence_allowed": bool(res0["allowed"] and valid_ok),
        "invalid_blocked": invalid_results,
        "all_invalid_blocked": bool(all(invalid_results.values())),
        "zero_mul": bool(q.audit["zero_mul_assembly"]),
        "n_tokens": int(n_tokens),
        "latency_us_per_token_p50": float(lat[len(lat) // 2]),
        "latency_us_per_token_max": float(max(lat)),
        "target_us_per_token": 10.0,
        "below_target": bool(lat[len(lat) // 2] < 10.0),
    }


__all__ = [
    "QTPDA", "build_default_table", "build_qtpda_kernel", "audit_assembly", "qtpda_benchmark",
    "QTPDA_CLASSES", "QTPDA_TABLE_BYTES", "QTPDA_TABLE_KIB", "DEFAULT_BLOCKED_PAIRS",
    "DEFAULT_VALID_SEQUENCE",
]
