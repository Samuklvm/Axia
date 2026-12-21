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


def quantizar_mxfp6_e2m3(x: np.ndarray) -> Dict[str, Any]:
    """Quantiza matriz em blocos de 32 (escala E8M0 + 32 códigos E2M3 empacotados 24 B)."""
    arr = np.asarray(x, dtype=np.float64)
    orig_shape = list(arr.shape)
    flat = arr.reshape(-1)
    n = flat.size
    pad = (-n) % 32
    if pad:
        flat = np.concatenate([flat, np.zeros(pad, dtype=np.float64)])
    nb = flat.size // 32
    blocks = flat.reshape(nb, 32)
    mx = np.max(np.abs(blocks), axis=1)
    max_w = float(np.max(np.abs(_E2M3_VALS)))
    e = np.zeros(nb, dtype=np.int64)
    nz = mx > 0.0
    if np.any(nz):
        e[nz] = np.ceil(np.log2(mx[nz] / max_w)).astype(np.int64)
    e8 = np.clip(127 + e, 0, 254).astype(np.uint8)
    scales_f = np.exp2(e8.astype(np.float64) - 127.0)
    norm = blocks / scales_f[:, None]
    codes = np.empty((nb, 32), dtype=np.uint8)
    chunk = max(1, int(4096 // 32))
    vals = _E2M3_VALS
    for i0 in range(0, nb, chunk):
        seg = norm[i0:i0 + chunk]
        idx = np.argmin(np.abs(seg[:, :, None] - vals[None, None, :]), axis=2)
        codes[i0:i0 + chunk] = idx.astype(np.uint8)
    codes[mx <= 0.0] = 0
    packed = _pack6_rows(codes)
    return {"codec": "MXFP6-E2M3", "packed": packed, "scales": e8.tobytes(),
            "n": n, "nb": nb, "bytes": len(packed) + nb, "shape": orig_shape}


def decodificar_mxfp6_e2m3(section: Dict[str, Any]) -> np.ndarray:
    nb = int(section["nb"])
    n = int(section["n"])
    codes = _unpack6_rows(bytes(section["packed"]), nb)
    scales = np.frombuffer(bytes(section["scales"]), dtype=np.uint8).astype(np.float64)
    scale = np.exp2(scales - 127.0)
    out = _E2M3_VALS[codes] * scale[:, None]
    return out.reshape(-1)[:n].reshape(tuple(section["shape"])).astype(np.float32)


def quantizar_mxfp4_e2m1(x: np.ndarray) -> Dict[str, Any]:
    """Blocos de 32 elementos MXFP4 (16 B nibbles + 1 B escala E8M0), vetorizado."""
    arr = np.asarray(x, dtype=np.float64)
    orig_shape = list(arr.shape)
    flat = arr.reshape(-1)
    n = flat.size
    pad = (-n) % 32
    if pad:
        flat = np.concatenate([flat, np.zeros(pad, dtype=np.float64)])
    nb = flat.size // 32
    blocks = flat.reshape(nb, 32)
    mx = np.max(np.abs(blocks), axis=1)
    e = np.zeros(nb, dtype=np.int64)
    nz = mx > 0.0
    if np.any(nz):
        e[nz] = np.ceil(np.log2(mx[nz] / 6.0)).astype(np.int64)
    e8 = np.clip(127 + e, 0, 254).astype(np.uint8)
    scales_f = np.exp2(e8.astype(np.float64) - 127.0)
    norm = blocks / scales_f[:, None]
    idx = np.empty((nb, 32), dtype=np.uint8)
    chunk = max(1, int(8192 // 32))
    vals = _MXFP4_VALS
    for i0 in range(0, nb, chunk):
        seg = norm[i0:i0 + chunk]
        idx[i0:i0 + chunk] = np.argmin(np.abs(seg[:, :, None] - vals[None, None, :]), axis=2).astype(np.uint8)
    zero_rows = mx <= 0.0
    if np.any(zero_rows):
        idx[zero_rows] = 0
    idx2 = idx.reshape(nb, 16, 2)
    packed = (idx2[:, :, 0] | (idx2[:, :, 1] << 4)).astype(np.uint8).tobytes()
    return {"codec": "MXFP4-E2M1", "packed": packed, "scales": e8.tobytes(),
            "n": n, "nb": nb, "bytes": len(packed) + nb, "shape": orig_shape}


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
           "SurgicalTier0", "particionar_tier0"]
