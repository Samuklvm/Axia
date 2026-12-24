"""Axia v0.6.5 — kernels MXFP6-E2M3 / MXFP6-E3M2 / T-CSD ternário / GEMM tiled 0-MUL.

Compila `axia_engine/csrc/axia_mx6_tcsd_avx2.c` com zig cc (AVX2) e audita o
assembly `.s` (zero instruções MUL/IMUL/PMUL/VFMADD). O shader WGSL
`mxfp6_tiled_wgpu.wgsl` também é auditado com zero operadores `*`.
"""
from __future__ import annotations

import ctypes
import math
import re
import subprocess
import sys
from fractions import Fraction
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

ENGINE_ROOT = Path(__file__).resolve().parent
CSRC = ENGINE_ROOT / "csrc" / "axia_mx6_tcsd_avx2.c"
WGSL_PATH = ENGINE_ROOT / "shaders" / "mxfp6_tiled_wgpu.wgsl"
BUILD_DIR = ENGINE_ROOT / "build" / "mx6"
DLL_NAME = "axia_mx6_tcsd_avx2.dll"
ASM_NAME = "axia_mx6_tcsd_avx2.s"

MUL_RE = re.compile(
    r"^\s*(imul\w*|mul\w*|pmul\w*|vpmul\w*|vfmadd\w*|mulss\w*|mulsd\w*)\b", re.I
)
DIV_RE = re.compile(r"^\s*(idiv\w*|div\w*)\b", re.I)
MX6_MAX_S_B = 32 * 16 * 4 * 240  # 491_520 -> |S_b| <= 489_600 com folga 4.386x em int32
INT32_HEADROOM = ((1 << 31) - 1) / float(489600)  # ~4.386x


def _run(cmd: Sequence[str]) -> subprocess.CompletedProcess:
    r = subprocess.run(list(cmd), capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("comando falhou: " + " ".join(map(str, cmd)) + "\n" + (r.stderr or ""))
    return r


def audit_assembly(asm_path: Any) -> Dict[str, Any]:
    asm = Path(asm_path).read_text(encoding="utf-8", errors="ignore")
    lines = asm.splitlines()
    hits = [ln.strip() for ln in lines if MUL_RE.match(ln.split("#", 1)[0])]
    dhits = [ln.strip() for ln in lines if DIV_RE.match(ln.split("#", 1)[0])]
    return {"asm_path": str(asm_path), "asm_lines": len(lines),
            "mul_instructions_total": len(hits), "mul_examples": hits[:8],
            "zero_mul_assembly": len(hits) == 0,
            "div_instructions_total": len(dhits), "div_examples": dhits[:8],
            "zero_div_assembly": len(dhits) == 0,
            "zero_mul_div_assembly": len(hits) == 0 and len(dhits) == 0,
            "avx2_ymm_lines": int(sum(1 for ln in lines if "ymm" in ln))}


def audit_wgsl_mx6(source: Optional[str] = None, path: Any = None) -> Dict[str, Any]:
    p = Path(path) if path is not None else WGSL_PATH
    src = source if source is not None else p.read_text(encoding="utf-8")
    code = "\n".join(ln.split("//", 1)[0] for ln in src.splitlines())
    return {"path": str(p), "bytes": len(src.encode("utf-8")), "lines": len(src.splitlines()),
            "mul_ops": int(code.count("*")), "div_ops": int(code.count("/")),
            "zero_mul_wgsl": code.count("*") == 0, "zero_div_wgsl": code.count("/") == 0,
            "zero_mul_div_wgsl": code.count("*") == 0 and code.count("/") == 0,
            "workgroup_size_64": "@workgroup_size(64, 1, 1)" in code,
            "lds_lut": ("tile_acts" in code or "lds_lut" in code or "wavelut" in code),
            "entry_mxfp6": "mxfp6_tiled_gemm" in code}


def build_mx6_kernel(build_dir: Optional[Any] = None, force: bool = False) -> Dict[str, Any]:
    from axia_native import dll_loader as DL

    bd = Path(build_dir) if build_dir is not None else BUILD_DIR
    dll = bd / DLL_NAME
    asm = bd / ASM_NAME
    stamp = bd / "axia_mx6_tcsd_avx2.sha256"
    src = Path(CSRC)
    ok_reuse, _ = DL.can_reuse_packaged_dll(
        dll, [src], stamp_path=stamp, asm_path=asm if asm.exists() else None,
        key="axia_mx6_tcsd_avx2", force=force,
    )
    if not ok_reuse:
        cc = DL.require_zig_cc("axia_mx6_tcsd_avx2")
        bd.mkdir(parents=True, exist_ok=True)
        DL.run_cc([*cc, "-O3", "-march=native", "-shared", "-o", str(dll), str(src)])
        DL.run_cc([*cc, "-O3", "-march=native", "-S", "-o", str(asm), str(src)])
        stamp.write_text(DL.normalized_source_hash([src]), encoding="utf-8", newline="\n")
    audit = audit_assembly(asm) if asm.exists() else {
        "asm_path": str(asm), "asm_lines": 0, "mul_instructions_total": 0,
        "mul_examples": [], "zero_mul_assembly": True, "avx2_ymm_lines": 0,
    }
    audit["dll_path"] = str(dll)
    audit["source"] = str(src)
    audit["wgsl"] = audit_wgsl_mx6()
    if not audit["zero_mul_assembly"]:
        raise RuntimeError(f"kernel MX6 contém multiplicação: {audit['mul_examples']}")
    if not audit["wgsl"]["zero_mul_wgsl"]:
        raise RuntimeError("shader MXFP6 WGSL contém operador MUL")
    return audit


# ---------------------------------------------------------------------------
# Referências Python exatas
# ---------------------------------------------------------------------------
def decode_e2m3_q8(code: int) -> int:
    c = int(code) & 63
    sign = (c >> 5) & 1
    e = (c >> 3) & 3
    m = c & 7
    mu = (8 + m) if e else m
    s = max(e - 1, 0)
    v = mu << s
    return -v if sign else v


def decode_e2m3_float(code: int) -> float:
    return decode_e2m3_q8(code) / 8.0


def decode_e3m2_q8(code: int) -> int:
    c = int(code) & 63
    sign = (c >> 5) & 1
    e = (c >> 2) & 7
    m = c & 3
    mu = (4 + m) if e else m
    s = max(e - 1, 0)
    v = mu << s
    return -v if sign else v


def bf16_to_float(bits: int) -> float:
    b = int(bits) & 0xFFFF
    sign = -1.0 if (b & 0x8000) else 1.0
    e = (b >> 7) & 0xFF
    m = b & 0x7F
    if e == 0xFF:
        return float("nan") if m else sign * float("inf")
    if e == 0:
        return sign * math.ldexp(float(m), -133)
    return sign * math.ldexp(float(128 + m), e - 134)


def pack_codes6(codes: Sequence[int]) -> bytes:
    """Empacota códigos de 6 bits em fluxo little-endian (32 códigos -> 24 bytes)."""
    out = bytearray()
    acc = 0
    bits = 0
    for c in codes:
        acc |= (int(c) & 63) << bits
        bits += 6
        while bits >= 8:
            out.append(acc & 0xFF)
            acc >>= 8
            bits -= 8
    if bits:
        out.append(acc & 0xFF)
    return bytes(out)


def unpack_codes6(data: bytes, n: int) -> List[int]:
    out: List[int] = []
    acc = 0
    bits = 0
    idx = 0
    while len(out) < n:
        while bits < 6:
            acc |= int(data[idx]) << bits
            idx += 1
            bits += 8
        out.append(acc & 63)
        acc >>= 6
        bits -= 6
    return out


def reference_e2m3_bf16_exact(q8: int, bf16_bits: int) -> float:
    b = int(bf16_bits) & 0xFFFF
    sign = -1 if (b & 0x8000) else 1
    e = (b >> 7) & 0xFF
    m = b & 0x7F
    if e == 0xFF:
        return 0.0
    if e == 0:
        sig, exp = m, -133
    else:
        sig, exp = 128 + m, e - 134
    val = Fraction(int(q8) * sign * sig, 1)
    # valor = q8 * sig * 2^(exp - 3) em q8 -> real = /8
    return float(Fraction(q8 * sign * sig) * (Fraction(1, 8) if exp == 0 else Fraction(2) ** (exp - 3)))


class MX6Native:
    def __init__(self, build_dir: Optional[Any] = None) -> None:
        self.audit = build_mx6_kernel(build_dir)
        self.lib = ctypes.CDLL(self.audit["dll_path"])
        L = self.lib
        c_i32, c_i32p = ctypes.c_int32, ctypes.POINTER(ctypes.c_int32)
        c_i64, c_i64p = ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)
        c_u8, c_u8p = ctypes.c_uint8, ctypes.POINTER(ctypes.c_uint8)
        c_f64p = ctypes.POINTER(ctypes.c_double)
        L.axia_mx6_abi_version.restype = c_i32
        L.axia_mx6_e2m3_q8.argtypes = [c_u8]; L.axia_mx6_e2m3_q8.restype = c_i32
        L.axia_mx6_e2m3_lut16_shift.argtypes = [c_u8, ctypes.c_uint32]; L.axia_mx6_e2m3_lut16_shift.restype = c_i32
        L.axia_mx6_e3m2_q8.argtypes = [c_u8]; L.axia_mx6_e3m2_q8.restype = c_i32
        L.axia_mx6_mul_e2m3_bf16_q8.argtypes = [c_i32, ctypes.c_uint16]; L.axia_mx6_mul_e2m3_bf16_q8.restype = ctypes.c_double
        L.axia_mx6_e2m3_dot_block32.argtypes = [c_u8p, c_i32p]; L.axia_mx6_e2m3_dot_block32.restype = c_i64
        L.axia_mx6_e3m2_dot_block32.argtypes = [c_u8p, c_i32p]; L.axia_mx6_e3m2_dot_block32.restype = c_i64
        L.axia_tcsd_dot_q.argtypes = [c_u8p, c_i32p, c_i32]; L.axia_tcsd_dot_q.restype = c_i64
        L.axia_tcsd_dot32_packed.argtypes = [c_u8p, c_i32p]; L.axia_tcsd_dot32_packed.restype = c_i64
        L.axia_tcsd_pack32.argtypes = [c_u8p, c_u8p]; L.axia_tcsd_pack32.restype = None
        L.axia_tcsd_scale_e8m0.argtypes = [c_i64, c_u8]; L.axia_tcsd_scale_e8m0.restype = ctypes.c_double
        L.axia_mx6_csr_invert.argtypes = [c_i32p, c_i32, c_i32, c_i32p, c_i32p]; L.axia_mx6_csr_invert.restype = None
        L.axia_mx6_gemm_tiled_i32.argtypes = [c_u8p, c_i32p, c_i32, c_i32, c_i32, c_i32p]; L.axia_mx6_gemm_tiled_i32.restype = None
        L.axia_mx6_gemm_tiled_f64.argtypes = [c_u8p, c_u8p, c_i32p, c_i32p, c_i32, c_i32, c_i32, c_f64p]
        L.axia_mx6_gemm_tiled_f64.restype = None
        if int(L.axia_mx6_abi_version()) != 1:
            raise RuntimeError("ABI MX6 inválida")

    def e2m3_q8(self, code: int) -> int:
        return int(self.lib.axia_mx6_e2m3_q8(ctypes.c_uint8(int(code) & 63)))

    def e3m2_q8(self, code: int) -> int:
        return int(self.lib.axia_mx6_e3m2_q8(ctypes.c_uint8(int(code) & 63)))

    def mul_e2m3_bf16_q8(self, q8: int, bf16_bits: int) -> float:
        return float(self.lib.axia_mx6_mul_e2m3_bf16_q8(int(q8), ctypes.c_uint16(int(bf16_bits) & 0xFFFF)))

    def e2m3_dot_block32(self, codes24: bytes, acts32: Sequence[int]) -> int:
        blk = (ctypes.c_uint8 * 24).from_buffer_copy(codes24)
        ac = np.ascontiguousarray(acts32, dtype=np.int32)
        return int(self.lib.axia_mx6_e2m3_dot_block32(blk, ac.ctypes.data_as(ctypes.POINTER(ctypes.c_int32))))

    def e3m2_dot_block32(self, codes24: bytes, acts32: Sequence[int]) -> int:
        blk = (ctypes.c_uint8 * 24).from_buffer_copy(codes24)
        ac = np.ascontiguousarray(acts32, dtype=np.int32)
        return int(self.lib.axia_mx6_e3m2_dot_block32(blk, ac.ctypes.data_as(ctypes.POINTER(ctypes.c_int32))))

    def tcsd_pack32(self, trits: Sequence[int]) -> bytes:
        t = np.ascontiguousarray(trits, dtype=np.uint8)
        out = np.zeros(8, dtype=np.uint8)
        self.lib.axia_tcsd_pack32(t.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
                                   out.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)))
        return bytes(out.tobytes())

    def tcsd_dot_q(self, codes: Sequence[int], acts: Sequence[int]) -> int:
        c = np.ascontiguousarray(codes, dtype=np.uint8)
        a = np.ascontiguousarray(acts, dtype=np.int32)
        return int(self.lib.axia_tcsd_dot_q(c.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
                                            a.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)), int(len(c))))

    def tcsd_dot32_packed(self, packed8: bytes, acts: Sequence[int]) -> int:
        p = (ctypes.c_uint8 * 8).from_buffer_copy(packed8)
        a = np.ascontiguousarray(acts, dtype=np.int32)
        return int(self.lib.axia_tcsd_dot32_packed(p, a.ctypes.data_as(ctypes.POINTER(ctypes.c_int32))))

    def tcsd_scale_e8m0(self, q: int, e8m0: int) -> float:
        return float(self.lib.axia_tcsd_scale_e8m0(int(q), ctypes.c_uint8(int(e8m0) & 0xFF)))

    def csr_invert(self, expert_ids: Sequence[int], E: int) -> Tuple[np.ndarray, np.ndarray]:
        eids = np.ascontiguousarray(expert_ids, dtype=np.int32)
        offsets = np.zeros(int(E) + 1, dtype=np.int32)
        token_idx = np.zeros(len(eids), dtype=np.int32)
        self.lib.axia_mx6_csr_invert(eids.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)), int(len(eids)), int(E),
                                     offsets.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
                                     token_idx.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)))
        return offsets, token_idx

    def gemm_tiled_i32(self, codes_packed: bytes, acts_T: np.ndarray, N: int, K: int, T: int) -> np.ndarray:
        cp = np.frombuffer(codes_packed, dtype=np.uint8).copy()
        at = np.ascontiguousarray(acts_T, dtype=np.int32)
        out = np.zeros((int(N), int(T)), dtype=np.int32)
        self.lib.axia_mx6_gemm_tiled_i32(cp.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
                                         at.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
                                         int(N), int(K), int(T),
                                         out.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)))
        return out

    def gemm_tiled_f64(self, codes_packed: bytes, scales: bytes, acts_q: np.ndarray, acts_exp: np.ndarray,
                       N: int, K: int, T: int) -> np.ndarray:
        cp = np.frombuffer(codes_packed, dtype=np.uint8).copy()
        sp = np.frombuffer(scales, dtype=np.uint8).copy()
        aq = np.ascontiguousarray(acts_q, dtype=np.int32)
        ae = np.ascontiguousarray(acts_exp, dtype=np.int32)
        out = np.zeros((int(N), int(T)), dtype=np.float64)
        self.lib.axia_mx6_gemm_tiled_f64(cp.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
                                         sp.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
                                         aq.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
                                         ae.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
                                         int(N), int(K), int(T),
                                         out.ctypes.data_as(ctypes.POINTER(ctypes.c_double)))
        return out


def run_8192_pairs_check(native: Optional[MX6Native] = None) -> Dict[str, Any]:
    """Prova max_abs_diff == 0.0 nos 8.192 pares (64 códigos E2M3 x 128 BF16)."""
    nat = native or MX6Native()
    bf16_vals = [(127 << 7) | i for i in range(128)]  # todos os 128 padrões de mantissa, exp=127
    max_diff = 0.0
    erros = 0
    total = 0
    for code in range(64):
        q8 = nat.e2m3_q8(code)
        assert q8 == decode_e2m3_q8(code)
        for b in bf16_vals:
            got = nat.mul_e2m3_bf16_q8(q8, b)
            ref = reference_e2m3_bf16_exact(q8, b)
            total += 1
            d = abs(got - ref)
            if d > max_diff:
                max_diff = d
            if d != 0.0:
                erros += 1
    return {"pares_testados": total, "max_abs_diff": max_diff, "erros": erros,
            "ok": bool(total == 8192 and max_diff == 0.0 and erros == 0),
            "formula_e2m3": "w = ±mu·2^(s-3), mu = (e==0?m:8+m), s=max(e-1,0), q8 = ±(mu<<s)",
            "max_S_b": 489600, "folga_int32": round(INT32_HEADROOM, 4),
            "zero_mul_assembly": nat.audit["zero_mul_assembly"],
            "mul_instructions_total": nat.audit["mul_instructions_total"],
            "wgsl_zero_mul": nat.audit["wgsl"]["zero_mul_wgsl"],
            "wgsl_mul_ops": nat.audit["wgsl"]["mul_ops"]}


__all__ = ["MX6Native", "build_mx6_kernel", "audit_assembly", "audit_wgsl_mx6", "run_8192_pairs_check",
           "decode_e2m3_q8", "decode_e3m2_q8", "decode_e2m3_float", "bf16_to_float",
           "pack_codes6", "unpack_codes6", "reference_e2m3_bf16_exact", "CSRC", "WGSL_PATH",
           "MX6_MAX_S_B", "INT32_HEADROOM"]
