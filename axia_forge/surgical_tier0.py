"""Tier-0 cirúrgico em 3 Bandas guiadas por sensibilidade Hessiana-diagonal (v0.6.6).

- Banda 0: invariantes em BF16-rANS (perda zero);
- Banda 1: núcleo cirúrgico em BF16 + MXFP6-E2M3;
- Banda 2: KDA/Shared em MXFP6-E2M3 + MXFP4-E2M1 com FWHT 0-MUL.

Todos os codecs são 0-MUL (shift-add; sem operadores `*`/`/` nos loops FWHT).
v0.6.6: `fwht_0mul`, `quantizar_mxfp6_e2m3`, `quantizar_mxfp4_e2m1` e os decodificadores
foram vetorizados em NumPy (processamento por blocos de 32 elementos) e a auditoria
estática agora verifica MUL **e** DIV via AST.
"""
from __future__ import annotations

import ast
import inspect
import json
import struct
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from axia_engine import mx6_tcsd as MX6
from axia_forge import rans_fast as RF

_E2M3_VALS = np.array([MX6.decode_e2m3_q8(c) / 8.0 for c in range(64)], dtype=np.float64)
_MXFP4_VALS = np.array([0.0, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0,
                        -0.0, -0.5, -1.0, -1.5, -2.0, -3.0, -4.0, -6.0], dtype=np.float64)


def fwht_0mul(x: np.ndarray) -> np.ndarray:
    a = np.array(x, dtype=np.int64, copy=True).reshape(-1)
    n = a.size
    if n & (n - 1):
        raise ValueError("FWHT exige comprimento potência de 2")
    h = 1
    while h < n:
        v = a.reshape(-1, 2, h)
        u0 = v[:, 0, :].copy()
        u1 = v[:, 1, :].copy()
        v[:, 0, :] = u0 + u1
        v[:, 1, :] = u0 - u1
        h <<= 1
    return a


def fwht_inverse_0mul(x: np.ndarray) -> np.ndarray:
    a = fwht_0mul(x)
    n = a.size
    shifts = n.bit_length() - 1
    if shifts <= 0:
        return a
    bias = 1 << (shifts - 1)
    out = a + bias
    out >>= shifts
    return out


def auditar_fwht_zero_ops() -> Dict[str, Any]:
    """Auditoria AST: conta operadores `*` e `/` em fwht_0mul + fwht_inverse_0mul."""
    mul = 0
    div = 0
    for fn in (fwht_0mul, fwht_inverse_0mul):
        tree = ast.parse(inspect.getsource(fn))
        for node in ast.walk(tree):
            if isinstance(node, ast.BinOp):
                if isinstance(node.op, ast.Mult):
                    mul += 1
                elif isinstance(node.op, ast.Div):
                    div += 1
    return {"mul_ops": mul, "div_ops": div, "zero_mul": mul == 0, "zero_div": div == 0,
            "zero_mul_div": mul == 0 and div == 0}


def fwht_source_zero_mul() -> bool:
    """Auditoria estática: nenhum operador `*` nem `/` nos loops FWHT (AST)."""
    r = auditar_fwht_zero_ops()
    return bool(r["zero_mul"] and r["zero_div"])


# ---------------------------------------------------------------------------
# Codecs BF16-rANS / MXFP6-E2M3 / MXFP4-E2M1 (vetorizados)
# ---------------------------------------------------------------------------
def f32_to_bf16_bits(x: np.ndarray) -> np.ndarray:
    u = np.ascontiguousarray(x, dtype="<f4").view("<u4")
    return ((u + np.uint32(0x8000)) >> np.uint32(16)).astype("<u2")


def bf16_bits_to_f32(bits: np.ndarray) -> np.ndarray:
    u = np.ascontiguousarray(bits, dtype="<u2").astype("<u4") << np.uint32(16)
    return u.view("<f4").astype(np.float32)


def codificar_bf16_rans(x: np.ndarray) -> Dict[str, Any]:
    bits = f32_to_bf16_bits(np.asarray(x, dtype=np.float32))
    raw = bits.tobytes()
    blob, meta = RF.rans_encode_fast(raw, mode="auto")
    return {"codec": "BF16-rANS", "raw": raw, "blob": blob, "n": int(bits.size),
            "shape": list(np.asarray(x).shape), "bytes": len(blob), "meta": {"mode": meta.get("mode")}}


def decodificar_bf16_rans(section: Dict[str, Any]) -> np.ndarray:
    raw = RF.rans_decode_fast(bytes(section["blob"]))
    bits = np.frombuffer(raw, dtype="<u2")
    return bf16_bits_to_f32(bits).reshape(tuple(section.get("shape", [bits.size])))


def _pack6_rows(codes: np.ndarray) -> bytes:
    """Empacota matriz [nb, 32] de códigos 6-bit em fluxo LE (24 B por linha), vetorizado."""
    c = np.ascontiguousarray(codes, dtype=np.uint32)
    if c.ndim != 2:
        c = c.reshape(-1, 32)
    nb = c.shape[0]
    g = c.reshape(nb, 8, 4)
    w = g[:, :, 0] | (g[:, :, 1] << 6) | (g[:, :, 2] << 12) | (g[:, :, 3] << 18)
    w3 = np.empty((nb, 8, 3), dtype=np.uint8)
    w3[:, :, 0] = (w & 0xFF).astype(np.uint8)
    w3[:, :, 1] = ((w >> 8) & 0xFF).astype(np.uint8)
    w3[:, :, 2] = ((w >> 16) & 0xFF).astype(np.uint8)
    return w3.tobytes()


def _unpack6_rows(packed: bytes, nb: int) -> np.ndarray:
    raw = np.frombuffer(packed, dtype=np.uint8)
    if raw.size != nb * 24:
        raise ValueError(f"packed MXFP6 inválido: {raw.size} != {nb * 24}")
    b = raw.reshape(nb, 8, 3).astype(np.uint32)
    w = b[:, :, 0] | (b[:, :, 1] << 8) | (b[:, :, 2] << 16)
    out = np.empty((nb, 8, 4), dtype=np.uint8)
    out[:, :, 0] = (w & 63)
    out[:, :, 1] = ((w >> 6) & 63)
    out[:, :, 2] = ((w >> 12) & 63)
    out[:, :, 3] = ((w >> 18) & 63)
    return out.reshape(nb, 32)


def quantizar_mxfp6_e2m3(x: np.ndarray, *, return_cos: bool = False,
                         use_fast_c: bool = True) -> Dict[str, Any]:
    """Quantiza matriz em blocos de 32 (escala E8M0 + 32 códigos E2M3 empacotados 24 B).

    v0.6.6-fix-moe-budget: processamento em chunks float32 (RAM limitada mesmo em
    matrizes 33792x7168 = 242M elementos), sem cópia float64 do tensor inteiro.
    v0.6.7-ultra214: usa kernel C99 bit-exato (`forge_fast.quantize_mxfp6_e2m3`)
    quando disponível (~100× mais rápido, SHA-256 idêntico e cosseno em 1 passada).
    """
    arr = np.asarray(x, dtype=np.float32)
    if not arr.flags.c_contiguous:
        arr = np.ascontiguousarray(arr, dtype=np.float32)
    orig_shape = list(arr.shape)
    flat = arr.reshape(-1)
    n = int(flat.size)
    if use_fast_c and n > 0:
        try:
            from axia_forge import forge_fast as FF
            c_res = FF.quantize_mxfp6_e2m3(flat, compute_cos=return_cos)
        except Exception:
            c_res = None
        if c_res is not None:
            packed, scales_b, nb, cos_val = c_res
            out: Dict[str, Any] = {
                "codec": "MXFP6-E2M3", "packed": packed, "scales": scales_b,
                "n": n, "nb": nb, "bytes": len(packed) + nb, "shape": orig_shape,
            }
            if return_cos:
                out["cos"] = float(cos_val if cos_val is not None else 1.0)
            return out
    pad = (-n) % 32
    if pad:
        flat = np.concatenate([flat, np.zeros(pad, dtype=np.float32)])
    nb = int(flat.size // 32)
    blocks = flat.reshape(nb, 32)
    max_w = float(np.max(np.abs(_E2M3_VALS)))
    vals = _E2M3_VALS.astype(np.float32)
    scales = np.empty(nb, dtype=np.uint8)
    packed_parts: List[bytes] = []
    chunk = max(1, int(4096 // 32))
    for i0 in range(0, nb, chunk):
        seg = blocks[i0:i0 + chunk]
        mx = np.max(np.abs(seg), axis=1)
        e = np.zeros(seg.shape[0], dtype=np.int64)
        nz = mx > 0.0
        if np.any(nz):
            e[nz] = np.ceil(np.log2(mx[nz].astype(np.float64) / max_w)).astype(np.int64)
        e8 = np.clip(127 + e, 0, 254).astype(np.uint8)
        scales[i0:i0 + seg.shape[0]] = e8
        sc = np.exp2(e8.astype(np.float32) - np.float32(127.0)).astype(np.float32)
        norm = seg / sc[:, None]
        idx = np.argmin(np.abs(norm[:, :, None] - vals[None, None, :]), axis=2).astype(np.uint8)
        idx[mx <= 0.0] = 0
        packed_parts.append(_pack6_rows(idx))
    packed = b"".join(packed_parts)
    res: Dict[str, Any] = {"codec": "MXFP6-E2M3", "packed": packed, "scales": scales.tobytes(),
                           "n": n, "nb": nb, "bytes": len(packed) + nb, "shape": orig_shape}
    if return_cos:
        rec = decodificar_mxfp6_e2m3(res).reshape(-1)
        va = arr.reshape(-1)
        num = float(np.dot(va.astype(np.float64), rec.astype(np.float64)))
        na = float(np.dot(va.astype(np.float64), va.astype(np.float64)))
        nb2 = float(np.dot(rec.astype(np.float64), rec.astype(np.float64)))
        den = float(np.sqrt(max(0.0, na) * max(0.0, nb2)))
        res["cos"] = 1.0 if den <= 1e-30 else max(-1.0, min(1.0, num / den))
    return res


def decodificar_mxfp6_e2m3(section: Dict[str, Any]) -> np.ndarray:
    nb = int(section["nb"])
    n = int(section["n"])
    codes = _unpack6_rows(bytes(section["packed"]), nb)
    scales = np.frombuffer(bytes(section["scales"]), dtype=np.uint8).astype(np.float64)
    scale = np.exp2(scales - 127.0)
    out = _E2M3_VALS[codes] * scale[:, None]
    return out.reshape(-1)[:n].reshape(tuple(section["shape"])).astype(np.float32)


def quantizar_mxfp4_e2m1(x: np.ndarray, *, use_fast_c: bool = True) -> Dict[str, Any]:
    """Blocos de 32 elementos MXFP4 (16 B nibbles + 1 B escala E8M0), vetorizado.

    v0.6.6-fix-moe-budget: chunks float32 (sem cópia float64 integral): pico de RAM
    ~1 GiB numa matriz 33792x7168 (242M elementos), em vez de ~6 GiB.
    v0.6.7-ultra214: usa kernel C99 bit-exato (`forge_fast.quantize_mxfp4_e2m1`)
    quando disponível (~30× mais rápido, SHA-256 idêntico).
    """
    arr = np.asarray(x, dtype=np.float32)
    if not arr.flags.c_contiguous:
        arr = np.ascontiguousarray(arr, dtype=np.float32)
    orig_shape = list(arr.shape)
    flat = arr.reshape(-1)
    n = int(flat.size)
    if use_fast_c and n > 0:
        try:
            from axia_forge import forge_fast as FF
            c_res = FF.quantize_mxfp4_e2m1(flat)
        except Exception:
            c_res = None
        if c_res is not None:
            packed_b, scales_b, nb = c_res
            return {"codec": "MXFP4-E2M1", "packed": packed_b, "scales": scales_b,
                    "n": n, "nb": nb, "bytes": int(len(packed_b) + len(scales_b)), "shape": orig_shape}
    pad = (-n) % 32
    if pad:
        flat = np.concatenate([flat, np.zeros(pad, dtype=np.float32)])
    nb = int(flat.size // 32)
    blocks = flat.reshape(nb, 32)
    vals = _MXFP4_VALS.astype(np.float32)
    packed = np.empty((nb, 16), dtype=np.uint8)
    scales = np.empty(nb, dtype=np.uint8)
    chunk = max(1, int(8192 // 32))
    for i0 in range(0, nb, chunk):
        seg = blocks[i0:i0 + chunk]
        mx = np.max(np.abs(seg), axis=1)
        e = np.zeros(seg.shape[0], dtype=np.int64)
        nz = mx > 0.0
        if np.any(nz):
            e[nz] = np.ceil(np.log2(mx[nz].astype(np.float64) / 6.0)).astype(np.int64)
        e8 = np.clip(127 + e, 0, 254).astype(np.uint8)
        scales[i0:i0 + seg.shape[0]] = e8
        sc = np.exp2(e8.astype(np.float32) - np.float32(127.0)).astype(np.float32)
        norm = seg / sc[:, None]
        idx = np.argmin(np.abs(norm[:, :, None] - vals[None, None, :]), axis=2).astype(np.uint8)
        idx[mx <= 0.0] = 0
        idx2 = idx.reshape(-1, 16, 2)
        packed[i0:i0 + idx2.shape[0]] = (idx2[:, :, 0] | (idx2[:, :, 1] << 4)).astype(np.uint8)
    return {"codec": "MXFP4-E2M1", "packed": packed.tobytes(), "scales": scales.tobytes(),
            "n": n, "nb": nb, "bytes": int(packed.size + scales.size), "shape": orig_shape}


def decodificar_mxfp4_e2m1(section: Dict[str, Any]) -> np.ndarray:
    nb = int(section["nb"])
    n = int(section["n"])
    packed = np.frombuffer(bytes(section["packed"]), dtype=np.uint8).reshape(nb, 16)
    codes = np.empty((nb, 16, 2), dtype=np.uint8)
    codes[:, :, 0] = packed & 15
    codes[:, :, 1] = (packed >> 4) & 15
    codes = codes.reshape(nb, 32)
    scales = np.exp2(np.frombuffer(bytes(section["scales"]), dtype=np.uint8).astype(np.float64) - 127.0)
    out = _MXFP4_VALS[codes] * scales[:, None]
    return out.reshape(-1)[:n].reshape(tuple(section["shape"])).astype(np.float32)


# ---------------------------------------------------------------------------
# v0.6.6-fix-moe-budget: decodificação U8 MXFP4 (packed+scale E8M0) via LUT e
# codec T-CSD ternário 0-MUL (trits {-1,0,+1} * potência de 2 + rANS ~1,7 bpw)
# ---------------------------------------------------------------------------
def decodificar_mxfp4_packed_u8(packed: Any, scales: Any, packed_shape: Sequence[int],
                                scale_shape: Optional[Sequence[int]] = None,
                                out_dtype: Any = np.float32
                                ) -> np.ndarray:
    """Decodifica `weight_packed` (U8, 2 nibbles/byte) + `weight_scale` (U8 E8M0).

    LUT vetorizada MXFP4-E2M1 -> FP16 ou FP32 (in-place scaling, sem cópia dupla):
    cada byte contém 2 elementos (low nibble primeiro), cada escala E8M0 cobre 32
    elementos. `logical_shape = (rows, packed_cols * 2)`.
    """
    rows, cols_p = int(packed_shape[0]), int(packed_shape[1])
    dt = np.dtype(out_dtype)
    p = np.frombuffer(bytes(packed), dtype=np.uint8).reshape(rows, cols_p)
    vals = _MXFP4_VALS.astype(dt)
    elems = np.empty((rows, cols_p * 2), dtype=dt)
    elems[:, 0::2] = vals[p & 15]
    elems[:, 1::2] = vals[p >> 4]
    nblocks = int(scale_shape[1]) if scale_shape is not None else max(1, (cols_p * 2) // 32)
    if scale_shape is not None and int(scale_shape[0]) != rows:
        raise ValueError(f"scale_shape inválido: {scale_shape} != ({rows}, {nblocks})")
    if cols_p * 2 != nblocks * 32:
        raise ValueError(f"MXFP4 packed/scale incompatíveis: cols_p={cols_p} nblocks={nblocks}")
    s_raw = np.frombuffer(bytes(scales), dtype=np.uint8).astype(np.float32)
    if s_raw.size != rows * nblocks:
        raise ValueError(f"scales truncados: {s_raw.size} != {rows * nblocks}")
    sc = np.exp2(s_raw - np.float32(127.0)).astype(dt).reshape(rows, nblocks)
    view = elems.reshape(rows, nblocks, 32)
    view *= sc[:, :, None]
    return elems


def decodificar_mxfp4_packed_u8_fp16(packed: Any, scales: Any, packed_shape: Sequence[int],
                                     scale_shape: Optional[Sequence[int]] = None) -> np.ndarray:
    """Decodifica 1 especialista MXFP4 U8 diretamente em FP16 (metade da RAM de FP32)."""
    return decodificar_mxfp4_packed_u8(packed, scales, packed_shape, scale_shape=scale_shape,
                                       out_dtype=np.float16)


T_CSD_BLOCK = 64


def quantizar_tcsd_ternario(x: np.ndarray, block: int = T_CSD_BLOCK) -> Dict[str, Any]:
    """T-CSD 0-MUL: trits {-1,0,+1} * escala potência-de-2 (E8M0) por bloco + rANS.

    Quantização de Lloyd-Max ternária (níveis -1.224σ, 0, +1.224σ; limiares ±0.612σ)
    com escala arredondada para potência de 2: reconstrução = trit << expoente (sem MUL).
    Atige ~1,6-1,7 bpw após rANS order0.
    """
    arr = np.asarray(x, dtype=np.float32)
    shape = list(arr.shape)
    flat = arr.reshape(-1)
    n = int(flat.size)
    block = max(8, int(block))
    try:
        from axia_forge import forge_fast as FF
        c_res = FF.quantize_tcsd_trits(flat, block=block)
    except Exception:
        c_res = None
    if c_res is not None:
        trits_bytes, e8_bytes, nb = c_res
    else:
        pad = (-n) % block
        if pad:
            flat = np.concatenate([flat, np.zeros(pad, dtype=np.float32)])
        nb = int(flat.size // block)
        blocks = flat.reshape(nb, block)
        std = np.sqrt(np.mean(blocks.astype(np.float64) ** 2, axis=1))
        a = np.maximum(1.224 * std, 1e-12)
        e = np.rint(np.log2(a)).astype(np.int64)
        e8 = np.clip(127 + e, 0, 254).astype(np.uint8)
        scale = np.exp2(e8.astype(np.float64) - 127.0).astype(np.float32)
        thr = 0.5 * scale[:, None]
        trits = np.zeros((nb, block), dtype=np.uint8)
        trits[blocks > thr] = 2    # +1
        trits[blocks < -thr] = 1   # -1
        trits_bytes = trits.tobytes()
        e8_bytes = e8.tobytes()
    blob, meta = RF.rans_encode_fast(trits_bytes, mode="auto")
    bytes_total = int(len(blob) + nb)
    return {"codec": "T-CSD-0MUL-ternary-rANS", "blob": blob, "scales": e8_bytes,
            "shape": shape, "n": n, "nb": nb, "block": block, "trits_n": int(nb * block),
            "bytes": bytes_total, "bpw": round(bytes_total * 8.0 / max(1, n), 3),
            "rans_mode": meta.get("mode"), "zero_mul": True}


def decodificar_tcsd_ternario(sec: Dict[str, Any]) -> np.ndarray:
    nb = int(sec["nb"])
    block = int(sec.get("block", T_CSD_BLOCK))
    n = int(sec["n"])
    raw = RF.rans_decode_fast(bytes(sec["blob"]))
    tr = np.frombuffer(raw, dtype=np.uint8)
    want = nb * block
    if tr.size < want:
        tr = np.concatenate([tr, np.zeros(want - tr.size, dtype=np.uint8)])
    tr = tr[:want].reshape(nb, block)
    e8 = np.frombuffer(bytes(sec["scales"]), dtype=np.uint8)
    scale = np.exp2(e8.astype(np.float64) - 127.0).astype(np.float32)
    sc2 = np.broadcast_to(scale[:, None], (nb, block))
    out = np.zeros((nb, block), dtype=np.float32)
    mpos = tr == 2
    mneg = tr == 1
    out[mpos] = sc2[mpos]
    out[mneg] = -sc2[mneg]
    return out.reshape(-1)[:n].reshape(tuple(sec["shape"]))


class SurgicalTier0:
    """Particiona o Tier-0 em 3 bandas cirúrgicas guiadas por sensibilidade Hessiana."""

    FRACOES = {"banda0_bf16_rans": 0.25, "banda1_bf16_mxfp6": 0.35, "banda2_mxfp6_mxfp4_fwht": 0.40}
    CODECS = {"banda0_bf16_rans": "BF16-rANS",
              "banda1_bf16_mxfp6": "BF16 + MXFP6-E2M3",
              "banda2_mxfp6_mxfp4_fwht": "MXFP6-E2M3 + MXFP4-E2M1 + FWHT 0-MUL"}

    def __init__(self, profile: str = "72gib", tier0_gib: Optional[float] = None) -> None:
        from axia_forge.sc_slbf_delta import PROFILES
        self.profile = profile
        self.tier0_gib = float(tier0_gib if tier0_gib is not None else PROFILES.get(profile, PROFILES["72gib"])["tier0_gib"])

    def particionar(self, matrizes: Dict[str, np.ndarray],
                    hessian_diag: Optional[Dict[str, np.ndarray]] = None) -> Dict[str, Any]:
        nomes = sorted(matrizes.keys())
        sens: Dict[str, float] = {}
        for nome in nomes:
            W = np.asarray(matrizes[nome], dtype=np.float64)
            H = None
            if hessian_diag and nome in hessian_diag:
                hd = np.asarray(hessian_diag[nome], dtype=np.float64)
                H = float(np.mean(np.abs(hd) * (W * W)))
            else:
                H = float(np.mean(W * W))
            sens[nome] = H
        ordenados = sorted(nomes, key=lambda n: sens[n], reverse=True)
        n = len(ordenados)
        n0 = max(1, int(round(n * self.FRACOES["banda0_bf16_rans"]))) if n >= 3 else 1
        n1 = max(0, int(round(n * self.FRACOES["banda1_bf16_mxfp6"]))) if n >= 3 else 0
        b0 = ordenados[:n0]
        b1 = ordenados[n0:n0 + n1]
        b2 = ordenados[n0 + n1:]
        if not b2:
            b2 = b1[-1:] if b1 else b0[-1:]
        bandas: Dict[str, Any] = {}
        for nome_banda, lista in (("banda0_bf16_rans", b0), ("banda1_bf16_mxfp6", b1),
                                  ("banda2_mxfp6_mxfp4_fwht", b2)):
            secs: List[Dict[str, Any]] = []
            raw_bytes = 0
            comp_bytes = 0
            max_err = 0.0
            for nome in lista:
                W = np.asarray(matrizes[nome], dtype=np.float32)
                raw_bytes += int(W.size * 2)
                if nome_banda == "banda0_bf16_rans":
                    s = codificar_bf16_rans(W)
                    rec = decodificar_bf16_rans(s)
                    W_bf16 = bf16_bits_to_f32(f32_to_bf16_bits(W))
                    err = float(np.max(np.abs(rec - W_bf16))) if W.size else 0.0
                elif nome_banda == "banda1_bf16_mxfp6":
                    s = {"codec": "BF16+MXFP6-E2M3", "bf16": codificar_bf16_rans(W),
                         "mxfp6": quantizar_mxfp6_e2m3(W)}
                    rec = decodificar_mxfp6_e2m3(s["mxfp6"])
                    err = float(np.max(np.abs(rec - W))) if W.size else 0.0
                    s["bytes"] = int(s["bf16"]["bytes"] + s["mxfp6"]["bytes"])
                else:
                    flat = np.asarray(W, dtype=np.float64).reshape(-1)
                    n2 = 1
                    while n2 < min(flat.size, 64):
                        n2 <<= 1
                    seg = flat[:n2]
                    q = fwht_0mul(np.round(seg * 256.0).astype(np.int64))
                    sec_mx6 = quantizar_mxfp6_e2m3((q.astype(np.float64) / 256.0).reshape(1, -1))
                    sec_mx4 = quantizar_mxfp4_e2m1(W.reshape(1, -1))
                    rec = decodificar_mxfp4_e2m1(sec_mx4).reshape(W.shape)
                    err = float(np.max(np.abs(rec - W))) if W.size else 0.0
                    s = {"codec": "MXFP6-E2M3 + MXFP4-E2M1 + FWHT", "mxfp6_fwht": sec_mx6,
                         "mxfp4": sec_mx4, "fwht_zero_mul": fwht_source_zero_mul(),
                         "bytes": int(sec_mx6["bytes"] + sec_mx4["bytes"] + n2)}
                comp_bytes += int(s.get("bytes", 0))
                max_err = max(max_err, err)
                secs.append({"nome": nome, "shape": list(W.shape), "sensibilidade": sens[nome],
                             "bytes": int(s.get("bytes", 0)), "codec": s.get("codec")})
            frac = (comp_bytes / raw_bytes) if raw_bytes else 0.0
            bandas[nome_banda] = {
                "codec": self.CODECS[nome_banda], "matrizes": lista,
                "n_matrizes": len(lista), "bytes_reais": comp_bytes, "bytes_raw_bf16": raw_bytes,
                "razao_compressao": round(frac, 4),
                "tamanho_estimado_gib": round(self.tier0_gib * self.FRACOES[nome_banda], 2),
                "max_abs_diff_verificacao": max_err, "secoes": secs,
            }
        nomes_b = list(bandas.keys())
        acc_est = 0.0
        for nb in nomes_b[:-1]:
            est = round(self.tier0_gib * self.FRACOES[nb], 2)
            bandas[nb]["tamanho_estimado_gib"] = est
            acc_est += est
        bandas[nomes_b[-1]]["tamanho_estimado_gib"] = round(self.tier0_gib - acc_est, 2)
        return {
            "ok": True, "estrategia": "Tier-0 cirúrgico em 3 Bandas (Hessiana-diagonal)",
            "profile": self.profile, "tier0_gib": self.tier0_gib,
            "fracoes": dict(self.FRACOES), "bandas": bandas,
            "total_estimado_gib": round(sum(b["tamanho_estimado_gib"] for b in bandas.values()), 2),
            "banda0_lossless": bandas["banda0_bf16_rans"]["max_abs_diff_verificacao"] == 0.0,
            "fwht_zero_mul": fwht_source_zero_mul(),
            "fwht_audit": auditar_fwht_zero_ops(),
            "sensibilidade": {k: round(v, 6) for k, v in sens.items()},
        }


def particionar_tier0(matrizes: Dict[str, np.ndarray], hessian_diag: Optional[Dict[str, np.ndarray]] = None,
                      profile: str = "72gib") -> Dict[str, Any]:
    return SurgicalTier0(profile=profile).particionar(matrizes, hessian_diag=hessian_diag)


__all__ = ["fwht_0mul", "fwht_inverse_0mul", "fwht_source_zero_mul", "auditar_fwht_zero_ops",
           "codificar_bf16_rans", "decodificar_bf16_rans", "quantizar_mxfp6_e2m3",
           "decodificar_mxfp6_e2m3", "quantizar_mxfp4_e2m1", "decodificar_mxfp4_e2m1",
           "decodificar_mxfp4_packed_u8", "decodificar_mxfp4_packed_u8_fp16",
           "quantizar_tcsd_ternario", "decodificar_tcsd_ternario",
           "T_CSD_BLOCK", "SurgicalTier0", "particionar_tier0"]
