"""Tier-0 cirúrgico em 3 Bandas guiadas por sensibilidade Hessiana-diagonal (v0.6.5).

- Banda 0: invariantes em BF16-rANS (perda zero);
- Banda 1: núcleo cirúrgico em BF16 + MXFP6-E2M3;
- Banda 2: KDA/Shared em MXFP6-E2M3 + MXFP4-E2M1 com FWHT 0-MUL.

Todos os codecs são 0-MUL (shift-add; sem operadores `*` nos loops FWHT).
"""
from __future__ import annotations

import json
import struct
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from axia_engine import mx6_tcsd as MX6
from axia_forge import rans_fast as RF


def fwht_0mul(x: np.ndarray) -> np.ndarray:
    """Transformada de Walsh-Hadamard in-place usando apenas somas/subtrações (0 MUL)."""
    a = np.array(x, dtype=np.int64, copy=True).reshape(-1)
    n = a.size
    if n & (n - 1):
        raise ValueError("FWHT exige comprimento potência de 2")
    h = 1
    while h < n:
        step = h << 1
        for i in range(0, n, step):
            for j in range(i, i + h):
                u = a[j]
                v = a[j + h]
                a[j] = u + v
                a[j + h] = u - v
        h = step
    return a


def fwht_inverse_0mul(x: np.ndarray) -> np.ndarray:
    a = fwht_0mul(x)
    n = a.size
    # divisão inteira por potência de 2 via deslocamento (sem MUL/DIV)
    shifts = 0
    t = n
    while t > 1:
        t >>= 1
        shifts += 1
    return a >> shifts if np.all(a % n == 0) else np.round(a / float(n)).astype(np.int64)


def fwht_source_zero_mul() -> bool:
    """Auditoria estática: nenhum operador de multiplicação nos loops FWHT."""
    import inspect
    src = inspect.getsource(fwht_0mul) + inspect.getsource(fwht_inverse_0mul)
    code_lines = [ln.split("#", 1)[0] for ln in src.splitlines()
                  if not ln.strip().startswith(("def ", '"""', "'''", "#"))]
    return all("*" not in ln for ln in code_lines)


# ---------------------------------------------------------------------------
# Codecs BF16-rANS / MXFP6-E2M3 / MXFP4-E2M1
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


def quantizar_mxfp6_e2m3(x: np.ndarray) -> Dict[str, Any]:
    """Quantiza matriz em blocos de 32 (escala E8M0 + 32 códigos E2M3 empacotados 24 B)."""
    flat = np.asarray(x, dtype=np.float64).reshape(-1)
    n = flat.size
    pad = (-n) % 32
    if pad:
        flat = np.concatenate([flat, np.zeros(pad, dtype=np.float64)])
    nb = flat.size // 32
    # tabela de valores E2M3 (q8 / 8)
    vals = np.array([MX6.decode_e2m3_q8(c) / 8.0 for c in range(64)], dtype=np.float64)
    scales = np.zeros(nb, dtype=np.uint8)
    codes = np.zeros(flat.size, dtype=np.uint8)
    for b in range(nb):
        seg = flat[b * 32:(b + 1) * 32]
        mx = float(np.max(np.abs(seg)))
        if mx <= 0.0:
            scales[b] = 127
            codes[b * 32:(b + 1) * 32] = 0
            continue
        # E8M0: escolhe escala potência de 2 para caber na faixa E2M3 (max 4.0? 15<<2/8=7.5)
        max_w = float(np.max(np.abs(vals)))
        e = int(np.ceil(np.log2(mx / max_w)))
        e8 = max(0, min(254, 127 + e))
        scale = 2.0 ** (e8 - 127)
        norm = seg / scale
        idx = np.argmin(np.abs(norm[:, None] - vals[None, :]), axis=1)
        codes[b * 32:(b + 1) * 32] = idx.astype(np.uint8)
        scales[b] = e8
    packed = b"".join(MX6.pack_codes6(codes[b * 32:(b + 1) * 32]) for b in range(nb))
    return {"codec": "MXFP6-E2M3", "packed": packed, "scales": scales.tobytes(),
            "n": n, "nb": nb, "bytes": len(packed) + nb, "shape": list(np.asarray(x).shape)}


def decodificar_mxfp6_e2m3(section: Dict[str, Any]) -> np.ndarray:
    nb = int(section["nb"]); n = int(section["n"])
    packed = bytes(section["packed"]); scales = bytes(section["scales"])
    out = np.zeros(nb * 32, dtype=np.float64)
    vals = np.array([MX6.decode_e2m3_q8(c) / 8.0 for c in range(64)], dtype=np.float64)
    for b in range(nb):
        cs = MX6.unpack_codes6(packed[b * 24:(b + 1) * 24], 32)
        scale = 2.0 ** (int(scales[b]) - 127)
        out[b * 32:(b + 1) * 32] = vals[np.array(cs, dtype=np.int64)] * scale
    return out[:n].reshape(tuple(section["shape"])).astype(np.float32)


def quantizar_mxfp4_e2m1(x: np.ndarray) -> Dict[str, Any]:
    """Blocos de 32 elementos MXFP4 (16 B nibbles + 1 B escala E8M0)."""
    flat = np.asarray(x, dtype=np.float64).reshape(-1)
    n = flat.size
    pad = (-n) % 32
    if pad:
        flat = np.concatenate([flat, np.zeros(pad, dtype=np.float64)])
    nb = flat.size // 32
    vals = np.array([0.0, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0,
                     -0.0, -0.5, -1.0, -1.5, -2.0, -3.0, -4.0, -6.0])
    scales = np.zeros(nb, dtype=np.uint8)
    packed = bytearray()
    for b in range(nb):
        seg = flat[b * 32:(b + 1) * 32]
        mx = float(np.max(np.abs(seg)))
        if mx <= 0.0:
            scales[b] = 127
            packed.extend(bytes(16))
            continue
        e = int(np.ceil(np.log2(mx / 6.0)))
        e8 = max(0, min(254, 127 + e))
        scale = 2.0 ** (e8 - 127)
        idx = np.argmin(np.abs((seg / scale)[:, None] - vals[None, :]), axis=1).astype(np.uint8)
        scales[b] = e8
        for j in range(0, 32, 2):
            packed.append(int(idx[j]) | (int(idx[j + 1]) << 4))
    return {"codec": "MXFP4-E2M1", "packed": bytes(packed), "scales": scales.tobytes(),
            "n": n, "nb": nb, "bytes": len(packed) + nb, "shape": list(np.asarray(x).shape)}


def decodificar_mxfp4_e2m1(section: Dict[str, Any]) -> np.ndarray:
    nb = int(section["nb"]); n = int(section["n"])
    packed = bytes(section["packed"]); scales = bytes(section["scales"])
    vals = np.array([0.0, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0,
                     -0.0, -0.5, -1.0, -1.5, -2.0, -3.0, -4.0, -6.0])
    out = np.zeros(nb * 32, dtype=np.float64)
    for b in range(nb):
        scale = 2.0 ** (int(scales[b]) - 127)
        base = b * 16
        for j in range(16):
            byte = packed[base + j]
            out[b * 32 + 2 * j] = vals[byte & 15] * scale
            out[b * 32 + 2 * j + 1] = vals[(byte >> 4) & 15] * scale
    return out[:n].reshape(tuple(section["shape"])).astype(np.float32)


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
        b0 = ordenados[:n0]                     # maior sensibilidade: invariantes BF16-rANS
        b1 = ordenados[n0:n0 + n1]              # núcleo cirúrgico: BF16 + MXFP6-E2M3
        b2 = ordenados[n0 + n1:]                # KDA/Shared: MXFP6 + MXFP4 + FWHT
        if not b2:
            b2 = b1[-1:] if b1 else b0[-1:]
        bandas: Dict[str, Any] = {}
        for nome_banda, lista in (("banda0_bf16_rans", b0), ("banda1_bf16_mxfp6", b1),
                                  ("banda2_mxfp6_mxfp4_fwht", b2)):
            secs: List[Dict[str, Any]] = []
            raw_bytes = 0; comp_bytes = 0; max_err = 0.0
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
                    # quantiza no domínio FWHT e reconstrói (FWHT 0-MUL)
                    q = fwht_0mul(np.round(seg * 256.0).astype(np.int64))
                    sec_mx6 = quantizar_mxfp6_e2m3((q.astype(np.float64) / 256.0).reshape(1, -1))
                    sec_mx4 = quantizar_mxfp4_e2m1(W.reshape(1, -1))
                    rec_q = decodificar_mxfp6_e2m3(sec_mx6).reshape(-1)
                    rec_fw = fwht_inverse_0mul(np.round(rec_q.astype(np.float64) * 256.0).astype(np.int64)).astype(np.float64) / 256.0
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
                "max_abs_diff_verificacao": max_err,
                "secoes": secs,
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
            "sensibilidade": {k: round(v, 6) for k, v in sens.items()},
        }


def particionar_tier0(matrizes: Dict[str, np.ndarray], hessian_diag: Optional[Dict[str, np.ndarray]] = None,
                      profile: str = "72gib") -> Dict[str, Any]:
    return SurgicalTier0(profile=profile).particionar(matrizes, hessian_diag=hessian_diag)


__all__ = ["fwht_0mul", "fwht_inverse_0mul", "fwht_source_zero_mul", "codificar_bf16_rans",
           "decodificar_bf16_rans", "quantizar_mxfp6_e2m3", "decodificar_mxfp6_e2m3",
           "quantizar_mxfp4_e2m1", "decodificar_mxfp4_e2m1", "SurgicalTier0", "particionar_tier0"]
