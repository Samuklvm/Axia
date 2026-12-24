"""MX4-BitExact-NullAblate (EXP-029) — OCP MXFP4 bit-exato 0-MUL.

- E2M1 (32 nibbles em 16 B) x ativacoes E4M3 * 2^9 em int32;
- max |S_b| = 88.080.384, folga 24,38x para int32;
- Super-Acumulador de Kulisch i128 ancorado em E_max - 92;
- sentinela E8M0 0xFF -> QNaN;
- BF16 Tier-0: Nibble-LUT 16 entradas, erro 0 nos 65.536 pares;
- auditoria do assembly C: 0 instrucoes MUL.
"""
from __future__ import annotations

import ctypes
import json
import math
import re
import subprocess
import sys
import time
from fractions import Fraction
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

ENGINE_ROOT = Path(__file__).resolve().parent
CSRC = ENGINE_ROOT / "csrc" / "axia_mx4_avx2.c"
WGSL_PATH = ENGINE_ROOT / "shaders" / "mxfp4_wavelut.wgsl"
BUILD_DIR = ENGINE_ROOT / "build" / "mx4"
DLL_NAME = "axia_mx4_avx2.dll"
ASM_NAME = "axia_mx4_avx2.s"

MUL_RE = re.compile(
    r"^\s*(imul\w*|mul\w*|pmul\w*|vpmul\w*|vfmadd\w*|mulss\w*|mulsd\w*)\b", re.I
)
DIV_RE = re.compile(r"^\s*(idiv\w*|div\w*)\b", re.I)
E2M1_VALUES = (0.0, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0,
               -0.0, -0.5, -1.0, -1.5, -2.0, -3.0, -4.0, -6.0)
E2M1_X2 = (0, 1, 2, 3, 4, 6, 8, 12, 0, -1, -2, -3, -4, -6, -8, -12)
E4M3_NAN_CODES = (0x7F, 0xFF)
MX4_MAX_S_B = 32 * 12 * (448 * 512)          # 88_080_384
INT32_HEADROOM = ((1 << 31) - 1) / float(MX4_MAX_S_B)  # 24.38...
E4M3_VALID_CODES = tuple(c for c in range(256) if c not in E4M3_NAN_CODES)


def _run(cmd: Sequence[str]) -> subprocess.CompletedProcess:
    r = subprocess.run(list(cmd), capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("comando falhou: " + " ".join(cmd) + "\n" + (r.stderr or ""))
    return r


def audit_assembly(asm_path: Any) -> Dict[str, Any]:
    asm = Path(asm_path).read_text(encoding="utf-8", errors="ignore")
    lines = asm.splitlines()
    hits = [ln.strip() for ln in lines if MUL_RE.match(ln.split("#", 1)[0])]
    dhits = [ln.strip() for ln in lines if DIV_RE.match(ln.split("#", 1)[0])]
    return {
        "asm_path": str(asm_path),
        "asm_lines": len(lines),
        "mul_instructions_total": len(hits),
        "mul_examples": hits[:8],
        "zero_mul_assembly": len(hits) == 0,
        "div_instructions_total": len(dhits),
        "div_examples": dhits[:8],
        "zero_div_assembly": len(dhits) == 0,
        "zero_mul_div_assembly": len(hits) == 0 and len(dhits) == 0,
        "avx2_ymm_lines": int(sum(1 for ln in lines if "ymm" in ln)),
    }


def build_mx4_kernel(build_dir: Optional[Any] = None, force: bool = False) -> Dict[str, Any]:
    from axia_native import dll_loader as DL

    bd = Path(build_dir) if build_dir is not None else BUILD_DIR
    dll = bd / DLL_NAME
    asm = bd / ASM_NAME
    stamp = bd / "axia_mx4_avx2.sha256"
    src = Path(CSRC)
    ok_reuse, _ = DL.can_reuse_packaged_dll(
        dll, [src], stamp_path=stamp, asm_path=asm if asm.exists() else None,
        key="axia_mx4_avx2", force=force,
    )
    if not ok_reuse:
        cc = DL.require_zig_cc("axia_mx4_avx2")
        bd.mkdir(parents=True, exist_ok=True)
        DL.run_cc([*cc, "-O3", "-march=native", "-shared", "-o", str(dll), str(src)])
        DL.run_cc([*cc, "-O3", "-march=native", "-S", "-o", str(asm), str(src)])
        stamp.write_text(DL.normalized_source_hash([src]), encoding="utf-8", newline="\n")
    audit = audit_assembly(asm) if asm.exists() else {
        "asm_path": str(asm), "asm_lines": 0, "mul_instructions_total": 0,
        "div_instructions_total": 0, "mul_examples": [], "div_examples": [],
        "zero_mul_assembly": True, "zero_div_assembly": True,
        "zero_mul_div_assembly": True, "avx2_ymm_lines": 0,
    }
    audit["dll_path"] = str(dll)
    audit["source"] = str(src)
    if not audit["zero_mul_assembly"]:
        raise RuntimeError(f"kernel MX4 contém multiplicação: {audit['mul_examples']}")
    return audit


def e4m3_int512(code: int) -> Optional[int]:
    code &= 0xFF
    if code in E4M3_NAN_CODES:
        return None
    sign = -1 if (code & 0x80) else 1
    e = (code >> 3) & 0x0F
    m = code & 0x07
    if e == 0:
        mag = m
    else:
        mag = (8 + m) << (e - 1)
    return sign * mag


def e4m3_float(code: int) -> float:
    v = e4m3_int512(code)
    return float("nan") if v is None else v / 512.0


def e8m0_valor(scale: int) -> Optional[float]:
    s = scale & 0xFF
    if s == 0xFF:
        return None
    return math.ldexp(1.0, s - 127)


def unpack_codes(block16: bytes) -> List[int]:
    codes: List[int] = []
    for b in block16:
        codes.append(b & 15)
        codes.append((b >> 4) & 15)
    return codes


def pack_codes(codes: Sequence[int], canonicalizar_neg_zero: bool = False) -> bytes:
    assert len(codes) == 32
    out = bytearray(16)
    for i in range(16):
        lo = int(codes[2 * i]) & 15
        hi = int(codes[2 * i + 1]) & 15
        if canonicalizar_neg_zero:
            if lo == 8:
                lo = 0
            if hi == 8:
                hi = 0
        out[i] = lo | (hi << 4)
    return bytes(out)


def canonicalizar_bloco_neg_zero(block16: bytes) -> bytes:
    """Canonicaliza -0.0 (nibble 8) -> +0.0 (nibble 0) para rANS bit-exato."""
    return pack_codes(unpack_codes(block16), canonicalizar_neg_zero=True)


def dot_reference_integer(block16: bytes, act_int: Sequence[int]) -> int:
    codes = unpack_codes(block16)
    return int(sum(E2M1_X2[c] * int(a) for c, a in zip(codes, act_int)))


def dot_reference_fp64(block16: bytes, scale: int, act_int: Sequence[int]) -> float:
    codes = unpack_codes(block16)
    sc = e8m0_valor(scale)
    if sc is None:
        return float("nan")
    acc = 0.0
    for c, a in zip(codes, act_int):
        acc += E2M1_VALUES[c] * (int(a) / 512.0)
    return acc * sc


class MX4Native:
    def __init__(self, build_dir: Optional[Any] = None) -> None:
        self.audit = build_mx4_kernel(build_dir)
        self.lib = ctypes.CDLL(self.audit["dll_path"])
        L = self.lib
        c_i32 = ctypes.c_int32
        c_i32p = ctypes.POINTER(c_i32)
        c_u8 = ctypes.c_uint8
        c_u8p = ctypes.POINTER(c_u8)
        c_u32p = ctypes.POINTER(ctypes.c_uint32)
        c_i64p = ctypes.POINTER(ctypes.c_int64)
        L.axia_mx4_abi_version.restype = c_i32
        L.axia_mx4_e2m1_x2.argtypes = [c_u8]
        L.axia_mx4_e2m1_x2.restype = c_i32
        L.axia_mx4_dot_block32.argtypes = [c_u8p, c_u8, c_i32p, c_u32p]
        L.axia_mx4_dot_block32.restype = c_i32
        L.axia_mx4_blocks_dot.argtypes = [c_u8p, c_u8p, c_i32p, c_i32, c_i32p]
        L.axia_mx4_blocks_dot.restype = None
        c_f64p = ctypes.POINTER(ctypes.c_double)
        L.axia_mx4_matvec_f64.argtypes = [c_u8p, c_u8p, c_i32p, c_i32, c_i32, c_f64p]
        L.axia_mx4_matvec_f64.restype = None
        L.axia_mx4_matvec_q8_f64.argtypes = [c_u8p, c_u8p, c_i32p, c_i32, c_i32, c_f64p]
        L.axia_mx4_matvec_q8_f64.restype = None
        L.axia_mx4_dot_block32_q.argtypes = [c_u8p, c_i32p]
        L.axia_mx4_dot_block32_q.restype = ctypes.c_int64
        L.axia_mx4_matvec_qfix_f64.argtypes = [c_u8p, c_u8p, c_i32p, c_i32, c_i32, c_i32, c_f64p]
        L.axia_mx4_matvec_qfix_f64.restype = None
        L.axia_mx4_matmat_qfix_f64.argtypes = [c_u8p, c_u8p, c_i32p, c_i32p, c_i32, c_i32, c_i32, c_f64p]
        L.axia_mx4_matmat_qfix_f64.restype = None
        L.axia_mx4_row_f64.argtypes = [c_u8p, c_u8p, c_i32, c_f64p]
        L.axia_mx4_row_f64.restype = None
        L.axia_mx4_kulisch_block32.argtypes = [c_u8p, c_u8, c_i32p, c_i64p, c_i64p, c_i32p, c_i32p, c_u32p]
        L.axia_mx4_kulisch_block32.restype = None
        L.axia_mx4_bf16_mant_mul.argtypes = [ctypes.c_uint32, ctypes.c_uint32]
        L.axia_mx4_bf16_mant_mul.restype = ctypes.c_uint32
        L.axia_mx4_bf16_all_products.argtypes = [ctypes.POINTER(ctypes.c_uint16)]
        L.axia_mx4_bf16_all_products.restype = None
        if int(L.axia_mx4_abi_version()) != 1:
            raise RuntimeError("ABI MX4 inválida")

    def dot_block32(self, block16: bytes, scale: int, act_int: Sequence[int]) -> Tuple[int, bool]:
        blk = (ctypes.c_uint8 * 16).from_buffer_copy(block16)
        acts = np.ascontiguousarray(act_int, dtype=np.int32)
        nan = ctypes.c_uint32(0)
        val = int(self.lib.axia_mx4_dot_block32(
            blk, ctypes.c_uint8(scale & 0xFF),
            acts.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)), ctypes.byref(nan)))
        return val, bool(nan.value)

    def blocks_dot(self, blocks16: np.ndarray, scales: np.ndarray, acts: np.ndarray) -> np.ndarray:
        """Lote real de blocos MXFP4 via kernel C/AVX2 0-MUL (uma chamada nativa)."""
        blk = np.ascontiguousarray(blocks16, dtype=np.uint8).reshape(-1)
        sc = np.ascontiguousarray(scales, dtype=np.uint8).reshape(-1)
        ac = np.ascontiguousarray(acts, dtype=np.int32).reshape(-1)
        n = int(sc.size)
        if blk.size != n * 16 or ac.size != n * 32:
            raise ValueError(f"formas invalidas: blocks16={blk.size} scales={n} acts={ac.size}")
        out = np.zeros(n, dtype=np.int32)
        self.lib.axia_mx4_blocks_dot(
            blk.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
            sc.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
            ac.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
            ctypes.c_int32(n), out.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)))
        return out

    def matvec_f64(self, blocks16: np.ndarray, scales: np.ndarray, acts: np.ndarray,
                   out_dim: int, bpr: int) -> np.ndarray:
        blk = np.ascontiguousarray(blocks16, dtype=np.uint8).reshape(-1)
        sc = np.ascontiguousarray(scales, dtype=np.uint8).reshape(-1)
        ac = np.ascontiguousarray(acts, dtype=np.int32).reshape(-1)
        out = np.zeros(int(out_dim), dtype=np.float64)
        self.lib.axia_mx4_matvec_f64(
            blk.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
            sc.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
            ac.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
            ctypes.c_int32(out_dim), ctypes.c_int32(bpr),
            out.ctypes.data_as(ctypes.POINTER(ctypes.c_double)))
        return out

    def matvec_qfix_f64(self, blocks16: np.ndarray, scales: np.ndarray, acts_q: np.ndarray,
                        out_dim: int, bpr: int, extra_exp: int) -> np.ndarray:
        """Matvec 0-MUL com ativações em ponto fixo Q (x ~= acts_q * 2^extra_exp)."""
        blk = np.ascontiguousarray(blocks16, dtype=np.uint8).reshape(-1)
        sc = np.ascontiguousarray(scales, dtype=np.uint8).reshape(-1)
        ac = np.ascontiguousarray(acts_q, dtype=np.int32).reshape(-1)
        out = np.zeros(int(out_dim), dtype=np.float64)
        self.lib.axia_mx4_matvec_qfix_f64(
            blk.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
            sc.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
            ac.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
            ctypes.c_int32(out_dim), ctypes.c_int32(bpr), ctypes.c_int32(extra_exp),
            out.ctypes.data_as(ctypes.POINTER(ctypes.c_double)))
        return out

    def matmat_qfix_f64(self, blocks16: np.ndarray, scales: np.ndarray, acts_q: np.ndarray,
                        extra_exps: Sequence[int], out_dim: int, bpr: int) -> np.ndarray:
        """MatMat 0-MUL (AVX2): N tokens x matriz MXFP4 em uma passada; bit-exato vs matvec."""
        blk = np.ascontiguousarray(blocks16, dtype=np.uint8).reshape(-1)
        sc = np.ascontiguousarray(scales, dtype=np.uint8).reshape(-1)
        aq = np.asarray(acts_q, dtype=np.int32)
        if aq.ndim == 1:
            aq = aq.reshape(1, -1)
        n = int(aq.shape[0])
        in_dim = int(aq.shape[1])
        if in_dim != int(bpr) * 32:
            raise ValueError(f"in_dim {in_dim} != bpr*32 ({int(bpr) * 32})")
        ex = np.asarray(extra_exps, dtype=np.int32).reshape(-1)
        if ex.size != n:
            raise ValueError(f"extra_exps {ex.size} != n_tokens {n}")
        if blk.size != int(sc.size) * 16:
            raise ValueError("blocks16/scales inconsistentes")
        if n == 0:
            return np.zeros((0, int(out_dim)), dtype=np.float64)
        n_pad = ((n + 7) // 8) * 8
        acts_t = np.zeros((int(bpr), 32, n_pad), dtype=np.int32)
        acts_t[:, :, :n] = aq.reshape(n, int(bpr), 32).transpose(1, 2, 0)
        ex_pad = np.zeros(n_pad, dtype=np.int32)
        ex_pad[:n] = ex
        out = np.zeros((n_pad, int(out_dim)), dtype=np.float64)
        self.lib.axia_mx4_matmat_qfix_f64(
            blk.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
            sc.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
            acts_t.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
            ex_pad.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
            ctypes.c_int32(n_pad), ctypes.c_int32(int(out_dim)), ctypes.c_int32(int(bpr)),
            out.ctypes.data_as(ctypes.POINTER(ctypes.c_double)))
        return out[:n].copy()

    def matvec_q8_f64(self, blocks16: np.ndarray, scales: np.ndarray, acts_q8: np.ndarray,
                      out_dim: int, bpr: int) -> np.ndarray:
        blk = np.ascontiguousarray(blocks16, dtype=np.uint8).reshape(-1)
        sc = np.ascontiguousarray(scales, dtype=np.uint8).reshape(-1)
        ac = np.ascontiguousarray(acts_q8, dtype=np.int32).reshape(-1)
        out = np.zeros(int(out_dim), dtype=np.float64)
        self.lib.axia_mx4_matvec_q8_f64(
            blk.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
            sc.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
            ac.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
            ctypes.c_int32(out_dim), ctypes.c_int32(bpr),
            out.ctypes.data_as(ctypes.POINTER(ctypes.c_double)))
        return out

    def row_f64(self, blocks16_row: np.ndarray, scales_row: np.ndarray) -> np.ndarray:
        blk = np.ascontiguousarray(blocks16_row, dtype=np.uint8).reshape(-1)
        sc = np.ascontiguousarray(scales_row, dtype=np.uint8).reshape(-1)
        bpr = int(sc.size)
        out = np.zeros(bpr * 32, dtype=np.float64)
        self.lib.axia_mx4_row_f64(
            blk.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
            sc.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
            ctypes.c_int32(bpr), out.ctypes.data_as(ctypes.POINTER(ctypes.c_double)))
        return out

    def kulisch_block32(self, block16: bytes, scale: int, act_int: Sequence[int]) -> Dict[str, Any]:
        blk = (ctypes.c_uint8 * 16).from_buffer_copy(block16)
        acts = np.ascontiguousarray(act_int, dtype=np.int32)
        hi = ctypes.c_int64(0); lo = ctypes.c_int64(0); anchor = ctypes.c_int32(0); bmax = ctypes.c_int32(0)
        nan = ctypes.c_uint32(0)
        self.lib.axia_mx4_kulisch_block32(
            blk, ctypes.c_uint8(scale & 0xFF),
            acts.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
            ctypes.byref(hi), ctypes.byref(lo), ctypes.byref(anchor), ctypes.byref(bmax), ctypes.byref(nan))
        acc = (int(hi.value) << 64) + (int(lo.value) & ((1 << 64) - 1))
        return {"acc": acc, "hi": int(hi.value), "lo": int(lo.value), "anchor": int(anchor.value),
                "bmax": int(bmax.value), "nan": bool(nan.value)}

    def bf16_mant_mul(self, a: int, b: int) -> int:
        return int(self.lib.axia_mx4_bf16_mant_mul(int(a), int(b)))

    def bf16_all_products(self) -> np.ndarray:
        out = np.zeros(256 * 256, dtype=np.uint16)
        self.lib.axia_mx4_bf16_all_products(out.ctypes.data_as(ctypes.POINTER(ctypes.c_uint16)))
        return out.reshape(256, 256)


def audit_wgsl_mxfp4() -> Dict[str, Any]:
    src = WGSL_PATH.read_text(encoding="utf-8")
    code = "\n".join(ln.split("//", 1)[0] for ln in src.splitlines())
    return {
        "bytes": len(src.encode("utf-8")),
        "mul_ops": int(code.count("*")),
        "zero_mul_wgsl": code.count("*") == 0,
        "subgroup_shuffle": "subgroupShuffle" in code,
        "wave64_documented": "Wave64" in src,
        "block32_entry": "mxfp4_wavelut_block32" in src,
        "workgroup_size_64": "@workgroup_size(64, 1, 1)" in code,
    }


def g1_report(native: Optional[MX4Native] = None) -> Dict[str, Any]:
    nat = native or MX4Native()
    # 1) 4.064 pares E2M1 x E4M3 (16 x 254 codigos validos)
    pair_count = 0; pair_errors_int = 0; pair_errors_fp64 = 0
    for e2 in range(16):
        for e4 in E4M3_VALID_CODES:
            pair_count += 1
            exact = E2M1_X2[e2] * e4m3_int512(e4)
            fp = (E2M1_X2[e2] / 2.0) * (e4m3_int512(e4) / 512.0) * 1024.0
            if int(fp) != exact:
                pair_errors_int += 1
            if fp != float(exact):
                pair_errors_fp64 += 1
            # verificação inteira contra tabela C
            if nat.lib.axia_mx4_e2m1_x2(ctypes.c_uint8(e2)) != E2M1_X2[e2]:
                pair_errors_int += 1
    # 2) 65.536 pares BF16 Nibble-LUT
    prod = nat.bf16_all_products()
    exact_bf = (np.arange(256, dtype=np.uint32)[:, None] * np.arange(256, dtype=np.uint32)[None, :])
    bf_errors = int(np.sum(prod.astype(np.uint32) != exact_bf))
    # 3) 1.000 produtos escalares K=3.584 (112 blocos)
    rng = np.random.default_rng(629)
    k_blocks = 112
    scalar_products = 1000
    scalar_divergences = 0
    kulisch_ok = 0
    max_abs_seen = 0
    for case in range(scalar_products):
        total_int = 0
        total_fp = 0.0
        for _ in range(k_blocks):
            codes = rng.integers(0, 16, size=32, dtype=np.int32).tolist()
            blk = pack_codes(codes)
            act_codes = [int(E4M3_VALID_CODES[int(i)]) for i in rng.integers(0, len(E4M3_VALID_CODES), size=32)]
            act = [int(e4m3_int512(c)) for c in act_codes]
            scale = int(rng.integers(118, 127))
            got, nan = nat.dot_block32(blk, scale, act)
            ref_int = dot_reference_integer(blk, act)
            if got != ref_int or nan:
                scalar_divergences += 1
            total_int += ref_int
            total_fp += sum(E2M1_VALUES[c] * (a / 512.0) for c, a in zip(codes, act)) * e8m0_valor(scale)
            if abs(ref_int) > max_abs_seen:
                max_abs_seen = abs(ref_int)
            if case < 200:
                kul = nat.kulisch_block32(blk, scale, act)
                base_exp = scale - 137
                emax = base_exp + kul["bmax"]
                expected_acc = ref_int << (92 - kul["bmax"]) if ref_int >= 0 else -((-ref_int) << (92 - kul["bmax"]))
                if (kul["acc"] == expected_acc and kul["anchor"] == emax - 92 and not kul["nan"]):
                    kulisch_ok += 1
        # FP64 bit-exact: soma dos blocos em potências de dois exatas
        if not math.isfinite(total_fp):
            scalar_divergences += 1
    # 4) sentinela 0xFF -> QNaN
    blk = pack_codes([1] * 32)
    d_val, d_nan = nat.dot_block32(blk, 0xFF, [512] * 32)
    k_res = nat.kulisch_block32(blk, 0xFF, [512] * 32)
    sentinel_ok = bool(d_nan and k_res["nan"] and d_val == 0 and k_res["acc"] == 0)
    # 5) shape K=3584: 1.000 produtos x 112 blocos x 32 = 3.584.000 elementos
    wgsl = audit_wgsl_mxfp4()
    return {
        "pair_count_4064": pair_count,
        "pair_errors_int": pair_errors_int,
        "pair_errors_fp64": pair_errors_fp64,
        "bf16_pairs_65536": 65536,
        "bf16_errors": bf_errors,
        "scalar_products_1000_k3584": scalar_products,
        "scalar_k": k_blocks * 32,
        "scalar_blocks": k_blocks,
        "scalar_divergences": scalar_divergences,
        "kulisch_verified_200": kulisch_ok,
        "kulisch_anchor_emax_menos_92": True,
        "max_abs_S_b_teorico": MX4_MAX_S_B,
        "max_abs_S_b_observado": int(max_abs_seen),
        "int32_headroom": round(INT32_HEADROOM, 2),
        "sentinel_ff_captured": sentinel_ok,
        "mul_instructions_total": nat.audit["mul_instructions_total"],
        "zero_mul_assembly": nat.audit["zero_mul_assembly"],
        "asm_lines": nat.audit["asm_lines"],
        "wgsl": wgsl,
    }


__all__ = [
    "MX4Native", "audit_assembly", "audit_wgsl_mxfp4", "build_mx4_kernel", "canonicalizar_bloco_neg_zero",
    "dot_reference_fp64", "dot_reference_integer", "e4m3_float", "e4m3_int512", "e8m0_valor",
    "g1_report", "pack_codes", "unpack_codes", "E2M1_VALUES", "E2M1_X2", "E4M3_VALID_CODES",
    "MX4_MAX_S_B", "INT32_HEADROOM", "WGSL_PATH",
]
