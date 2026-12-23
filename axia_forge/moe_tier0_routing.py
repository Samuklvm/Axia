"""Roteamento cirúrgico Tier-0 vs. especialistas MoE MXFP4 (`v0.6.6-fix-moe-budget`).

Regras:
- Tensores Tier-0 (tudo que NÃO é especialista roteado: atenção, MLP denso, router/gate,
  shared_experts, norms, embeddings, lm_head) são comprimidos INDIVIDUALMENTE (nunca
  agrupados por shape), com cosseno verificado >= 0.990:
    * banda 0 (`tier0_band0`): lossless (BF16-rANS ou rANS raw do dtype original);
    * banda 2 (`tier0_band2`): MXFP4-E2M1 (se cos >= 0.992) ou MXFP6-E2M3 (se cos >= 0.990).
- Especialistas MoE roteados (`experts.<id>.*.weight_packed` + `weight_scale`, U8 MXFP4
  + escala E8M0) são agrupados por projeção (`w1`/`w2`/`w3`/`gate_proj`/...) e entram
  obrigatoriamente no 3-Tier SC-SLBF-Delta (seções `se_mxfp4`, `slbf_base`,
  `slbf_delta_tcsd`, `slbf_tail_alpha`) — nenhum tensor de especialista vaza bruto.
- Trava dura de orçamento por camada no perfil `72gib`: hot <= 0.95 GiB, cold <= 0.30 GiB,
  total <= 1.20 GiB — violação aborta com `LayerBudgetError`.
- Índice de reconstrução estruturado (`axia-recon-v1`) por camada com todos os campos
  necessários ao runtime v0.6.7 (tensor_name, shape, orig_dtype, tier, storage, page_start,
  byte_offset, byte_len, codec, params de escala/rank).
"""
from __future__ import annotations

import json
import math
import re
import struct
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from axia_forge import hf_stream as HFS
from axia_forge import rans_fast as RF
from axia_forge import surgical_tier0 as T0

GIB = 1024 ** 3
PAGE_SIZE = 262144
LAYER_BUDGET_72GIB = {"hot_gib": 0.95, "cold_gib": 0.30, "total_gib": 1.20}
LAYER_BUDGET_ULTRA214 = {"hot_gib": 1.25, "cold_gib": 1.75, "total_gib": 2.85}
LAYER_BUDGET_ULTRA214_L0 = {"hot_gib": 8.00, "cold_gib": 0.25, "total_gib": 8.00}
TIER0_MIN_COS = 0.990
TIER0_ULTRA_MIN_COS = 0.995
TIER0_MXFP4_MIN_COS = 0.992
TIER0_HARD_MIN_COS = 0.98
RECON_FORMAT = "axia-recon-v1"
ALLOWED_TIERS = ("tier0_band0", "tier0_band1", "tier0_band2",
                 "se_mxfp4", "slbf_base", "slbf_delta_tcsd", "slbf_delta_mxfp4", "slbf_tail_alpha")
NUMERIC_DTYPES = ("BF16", "F16", "F32", "F64")
# experts.<id>.<proj>.weight_packed|weight_scale (Kimi: block_sparse_moe.experts.0.w1.weight_packed;
# genérico: mlp.experts.0.gate_proj.weight_packed)
EXPERT_TENSOR_RE = re.compile(
    r"^(?P<base>.*experts\.)(?P<eid>\d+)\.(?P<proj>.+?)\.(?P<kind>weight_packed|weight_scale)$")


class LayerBudgetError(RuntimeError):
    """Camada excedeu o teto duro de orçamento do perfil (aborta a forja)."""


def verificar_orcamento_camada(layer: int, hot_bytes: int, cold_bytes: int,
                               profile: str = "72gib") -> Dict[str, Any]:
    """Trava dura por camada (`72gib`: hot<=0.95/cold<=0.30/total<=1.20; `ultra214` L>=1: hot<=1.25/cold<=1.75/total<=2.85)."""
    hot_gib = max(0, int(hot_bytes)) / float(GIB)
    cold_gib = max(0, int(cold_bytes)) / float(GIB)
    total_gib = hot_gib + cold_gib
    pid = str(profile or "72gib").strip().lower()
    if pid == "ultra-214":
        pid = "ultra214"
    if pid == "72gib":
        lim = LAYER_BUDGET_72GIB
    elif pid == "ultra214":
        lim = LAYER_BUDGET_ULTRA214 if int(layer) >= 1 else LAYER_BUDGET_ULTRA214_L0
    else:
        return {"ok": True, "profile": str(profile), "hot_gib": round(hot_gib, 4),
                "cold_gib": round(cold_gib, 4), "total_gib": round(total_gib, 4)}
    viol: List[str] = []
    if hot_gib > lim["hot_gib"]:
        viol.append(f"hot {hot_gib:.3f} GiB > teto {lim['hot_gib']:.2f} GiB")
    if cold_gib > lim["cold_gib"]:
        viol.append(f"cold {cold_gib:.3f} GiB > teto {lim['cold_gib']:.2f} GiB")
    if total_gib > lim["total_gib"]:
        viol.append(f"total {total_gib:.3f} GiB > teto {lim['total_gib']:.2f} GiB")
    if viol:
        raise LayerBudgetError(
            f"Camada {layer}: ORCAMENTO {pid} VIOLADO — hot={hot_gib:.3f} GiB (limite {lim['hot_gib']:.2f}), "
            f"cold={cold_gib:.3f} GiB (limite {lim['cold_gib']:.2f}), total={total_gib:.3f} GiB "
            f"(limite {lim['total_gib']:.2f}): " + "; ".join(viol) +
            " — camada NAO foi selada; forja abortada antes de encher o disco.")
    return {"ok": True, "profile": pid, "hot_gib": round(hot_gib, 4),
            "cold_gib": round(cold_gib, 4), "total_gib": round(total_gib, 4)}


def classificar_tensores_hf(cam: Dict[str, Any]) -> Dict[str, Any]:
    """Separa uma camada HF em Tier-0 individual, raw não-numérico e grupos MoE U8 MXFP4."""
    tier0: List[Dict[str, Any]] = []
    raw: List[Dict[str, Any]] = []
    pairs: Dict[Tuple[str, str, int], Dict[str, Any]] = {}
    for te in cam.get("tensors") or []:
        name = str(te["name"])
        dt = str(te.get("dtype") or "U8").upper()
        shape = [int(x) for x in (te.get("shape") or [])]
        nbytes = int(te.get("nbytes") or 0)
        m = EXPERT_TENSOR_RE.match(name)
        if m and dt == "U8":
            eid = int(m.group("eid"))
            proj = m.group("proj")
            key = (m.group("base"), proj, eid)
            rec = pairs.setdefault(key, {"expert": eid, "proj": proj, "base": m.group("base"),
                                         "shard": te["shard"]})
            rec[m.group("kind")] = (name, shape, nbytes)
            continue
        desc = {"name": name, "shard": te["shard"], "dtype": dt, "shape": shape, "nbytes": nbytes}
        if dt in NUMERIC_DTYPES:
            tier0.append(desc)
        else:
            raw.append(desc)
    moe_groups: Dict[str, List[Dict[str, Any]]] = {}
    for (base, proj, eid), rec in sorted(pairs.items(), key=lambda kv: (kv[0][1], kv[0][2])):
        pk = rec.get("weight_packed")
        sk = rec.get("weight_scale")
        if not pk or not sk:
            raise ValueError(f"especialista MoE incompleto (exige weight_packed+weight_scale): "
                             f"{base}{eid}.{proj} (packed={bool(pk)}, scale={bool(sk)})")
        pname, pshape, pnbytes = pk
        sname, sshape, snbytes = sk
        if len(pshape) != 2 or len(sshape) != 2:
            raise ValueError(f"formato MXFP4 inválido em {pname}: packed_shape={pshape} scale_shape={sshape}")
        rows = int(pshape[0])
        cols = int(sshape[1]) * 32
        if int(sshape[0]) != rows or int(pshape[1]) * 2 != cols:
            raise ValueError(
                f"formato MXFP4 incompatível em {base}{eid}.{proj}: packed={pshape} scale={sshape} "
                f"(esperado packed=(rows, cols/2) e scale=(rows, cols/32))")
        pn = int(pnbytes or (int(pshape[0]) * int(pshape[1])))
        sn = int(snbytes or (int(sshape[0]) * int(sshape[1])))
        gkey = f"moe:{proj}"
        desc = {"expert": int(eid), "proj": str(proj), "grupo": gkey, "packed_name": pname,
                "scale_name": sname, "packed_shape": [int(pshape[0]), int(pshape[1])],
                "scale_shape": [int(sshape[0]), int(sshape[1])], "shape": [rows, cols],
                "packed_nbytes": pn, "scale_nbytes": sn, "shard": rec["shard"],
                "dtype": "U8_MXFP4_E8M0", "nbytes": pn + sn, "bytes_source_mxfp4": pn + sn}
        moe_groups.setdefault(gkey, []).append(desc)
    for g in moe_groups.values():
        g.sort(key=lambda x: x["expert"])
    return {"tier0": tier0, "raw": raw, "moe_groups": dict(sorted(moe_groups.items()))}


def _cosine(a: Any, b: Any) -> float:
    """Cosseno em chunks float64 (sem copiar tensores de 242M elementos para float64)."""
    va = np.asarray(a).reshape(-1)
    vb = np.asarray(b).reshape(-1)
    num = na = nb = 0.0
    step = 1 << 22
    for i in range(0, int(va.size), step):
        ca = va[i:i + step].astype(np.float64)
        cb = vb[i:i + step].astype(np.float64)
        num += float(np.dot(ca, cb))
        na += float(np.dot(ca, ca))
        nb += float(np.dot(cb, cb))
    den = math.sqrt(max(0.0, na) * max(0.0, nb))
    if den <= 1e-30:
        return 1.0
    return max(-1.0, min(1.0, num / den))


def classificar_banda_tier0_ultra(name: str, shape: Sequence[int],
                                  layer_idx: Optional[int] = None,
                                  is_dsa_layer: Optional[bool] = None) -> str:
    """Classifica um tensor Tier-0 nos perfis Elite (`ultra214` / `ultra-165` / `ultra-161`):

    - `tier0_band0` (100% BF16-rANS lossless): roteadores (`gate`/`router`), `RMSNorm`/`layernorm`,
      `AttnRes` (`_res_norm`/`_res_proj`/`attn_res`), `Lightning Indexer` (`indexer`), 1D/bias/<4096;
    - `tier0_band1` (100% BF16-rANS lossless): `embed_tokens`, `lm_head`, 24 camadas `Gated DSA`
      (`self_attn.*` em camadas DSA), `routed_expert_down_proj`/`up_proj` e MLP denso (`L0`);
    - `tier0_band2` (100% MXFP6-E2M3 0-MUL, 0% MXFP4): 69 camadas `KDA` (`self_attn.*`) + `shared_experts.*`.
    """
    low = str(name or "").lower()
    n_el = int(np.prod(shape)) if shape else 0
    if len(shape) < 2 or n_el < 4096:
        return "tier0_band0"
    if any(tok in low for tok in (
        "norm", "attnres", "attn_res", "_res_norm", "_res_proj",
        "indexer", "lightning", ".gate.weight", "w_gate", "router",
        "e_score_correction_bias", "a_log", "dt_bias", "conv1d", ".bias",
    )):
        return "tier0_band0"
    if any(tok in low for tok in ("embed_tokens", "lm_head", "routed_expert_down_proj", "routed_expert_up_proj")):
        return "tier0_band1"
    if ".mlp." in low and "shared_experts" not in low and "vision_tower" not in low:
        return "tier0_band1"
    if "self_attn" in low:
        dsa = bool(is_dsa_layer) if is_dsa_layer is not None else False
        if not dsa:
            if any(tok in low for tok in ("kv_a_proj_with_mqa", "q_a_proj", "q_b_proj", "kv_b_proj")):
                dsa = True
            elif layer_idx is not None and (int(layer_idx) % 4 == 3 or int(layer_idx) == 92):
                dsa = True
        if dsa:
            return "tier0_band1"
        return "tier0_band2"
    return "tier0_band2"


def comprimir_tier0_tensor(desc: Dict[str, Any], reader: Any, *,
                           profile: str = "72gib",
                           layer_idx: Optional[int] = None,
                           is_dsa_layer: Optional[bool] = None) -> Dict[str, Any]:
    """Comprime UM tensor Tier-0 individualmente via SurgicalTier0, com cos verificado.

    - Perfil `72gib`: preserva exatamente o comportamento v0.6.7 (MXFP4 se cos>=0.992, MXFP6 se cos>=0.990, senao lossless).
    - Perfil `ultra214` / `ultra-165` / `ultra-161` (`tier0_banda01_bf16_rans=True` + `tier0_banda2_mxfp6=True`):
      * Banda 0 + Banda 1: 100% BF16-rANS lossless (0% perda direcional);
      * Banda 2 (69 KDA + Shared Experts): 100% MXFP6-E2M3 0-MUL (0% MXFP4 no Tier-0);
      * Auto-promove para BF16-rANS se qualquer tensor ficar abaixo de `tier0_min_cos` (0.995) e aborta se < 0.990.
    """
    if reader is None:
        raise ValueError(f"reader ausente para tensor Tier-0 {desc.get('name')}")
    from axia_forge import sc_slbf_delta as SC
    try:
        pspec = SC.profile_spec(profile)
    except Exception:
        pspec = SC.PROFILES["72gib"]
    elite_tier0 = bool(pspec.get("tier0_banda01_bf16_rans") and pspec.get("tier0_banda2_mxfp6"))
    min_cos_req = float(pspec.get("tier0_min_cos") or (TIER0_ULTRA_MIN_COS if elite_tier0 else TIER0_MIN_COS))

    name = desc["name"]
    dt = str(desc["dtype"]).upper()
    shape = [int(x) for x in desc["shape"]]
    raw = reader.read_raw(name)
    raw_len = len(raw)
    n_el = int(np.prod(shape)) if shape else 0
    tier = "tier0_band0"
    codec = f"{dt}-raw"
    params: Dict[str, Any] = {}
    blobs: List[Tuple[str, bytes]] = []
    cos = 1.0
    out_bytes = raw_len

    def _encode_lossless(target_tier: str) -> None:
        nonlocal tier, codec, params, blobs, cos, out_bytes
        if dt == "BF16":
            # `raw` ja esta em BF16 LE (<u2): rANS direto e 100% bit-exato e 0 copia FP32!
            blob_b, meta_b = RF.rans_encode_fast(raw, mode="auto")
            codec = "BF16-rANS"
            tier = target_tier
            cos = 1.0
            blobs = [("rans", bytes(blob_b))]
            params = {"mode": meta_b.get("mode"), "n": n_el, "lossless_bf16": True}
            out_bytes = len(blob_b)
        else:
            blob, meta_r = RF.rans_encode_fast(raw, mode="auto")
            if len(blob) >= len(raw):
                blob = raw
                mode_r = "raw"
            else:
                mode_r = meta_r.get("mode") or "rans"
            codec = f"{dt}-{mode_r}"
            tier = target_tier
            cos = 1.0
            blobs = [("data", bytes(blob))]
            params = {"mode": mode_r, "n": n_el, "lossless": True}
            out_bytes = len(blob)

    if elite_tier0:
        banda = classificar_banda_tier0_ultra(name, shape, layer_idx=layer_idx, is_dsa_layer=is_dsa_layer)
        if banda in ("tier0_band0", "tier0_band1") or dt not in NUMERIC_DTYPES:
            _encode_lossless(banda if banda in ("tier0_band0", "tier0_band1") else "tier0_band0")
        else:
            # Banda 2 Elite: 100% MXFP6-E2M3 0-MUL (0% MXFP4 no Tier-0)
            arr = HFS.raw_to_float32(raw, dt, shape)
            sec6 = T0.quantizar_mxfp6_e2m3(arr, return_cos=True)
            c6 = float(sec6["cos"])
            del arr
            if c6 >= min_cos_req:
                codec = "MXFP6-E2M3"
                tier = "tier0_band2"
                cos = c6
                blobs = [("packed", bytes(sec6["packed"])), ("scales", bytes(sec6["scales"]))]
                params = {"n": int(sec6["n"]), "nb": int(sec6["nb"]), "familia": "mxfp6_e2m3"}
                out_bytes = int(sec6["bytes"])
            else:
                del sec6
                _encode_lossless("tier0_band1")
    else:
        use_quant = (len(shape) >= 2 and n_el >= 4096 and dt in NUMERIC_DTYPES)
        if use_quant:
            arr = HFS.raw_to_float32(raw, dt, shape)
            sec4 = T0.quantizar_mxfp4_e2m1(arr)
            rec4 = T0.decodificar_mxfp4_e2m1(sec4)
            c4 = _cosine(arr, rec4)
            del rec4
            if c4 >= TIER0_MXFP4_MIN_COS:
                codec = "MXFP4-E2M1"
                tier = "tier0_band2"
                cos = c4
                blobs = [("packed", bytes(sec4["packed"])), ("scales", bytes(sec4["scales"]))]
                params = {"n": int(sec4["n"]), "nb": int(sec4["nb"]), "familia": "mxfp4_e2m1"}
                out_bytes = int(sec4["bytes"])
            else:
                del sec4
                sec6 = T0.quantizar_mxfp6_e2m3(arr, return_cos=True)
                c6 = float(sec6["cos"])
                if c6 >= TIER0_MIN_COS:
                    codec = "MXFP6-E2M3"
                    tier = "tier0_band2"
                    cos = c6
                    blobs = [("packed", bytes(sec6["packed"])), ("scales", bytes(sec6["scales"]))]
                    params = {"n": int(sec6["n"]), "nb": int(sec6["nb"]), "familia": "mxfp6_e2m3"}
                    out_bytes = int(sec6["bytes"])
                else:
                    use_quant = False
                    del sec6
            del arr
        if not use_quant:
            _encode_lossless("tier0_band0")

    hard_abort = TIER0_MIN_COS if elite_tier0 else TIER0_HARD_MIN_COS
    if cos < hard_abort:
        raise RuntimeError(f"Tier-0 {name}: cosseno {cos:.6f} < {hard_abort:.3f} (aborto obrigatório)")
    if cos < min_cos_req - 1e-9:
        raise RuntimeError(f"Tier-0 {name}: cosseno {cos:.6f} < {min_cos_req:.3f} (perfil {pspec['id']})")
    return {"tier": tier, "codec": codec, "cos": float(cos), "bytes": int(out_bytes),
            "bytes_raw": int(raw_len), "params": params, "blobs": blobs,
            "shape": shape, "orig_dtype": dt, "tensor": name}


def _pack(meta: Dict[str, Any], blobs: Sequence[Tuple[str, bytes]] = ()) -> bytes:
    m = dict(meta)
    m["blobs"] = [{"name": str(name), "len": len(bytes(b))} for name, b in blobs]
    hdr = json.dumps(m, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return struct.pack("<I", len(hdr)) + hdr + b"".join(bytes(b) for _, b in blobs)


def serialize_tier0_record(layer: int, desc: Dict[str, Any], enc: Dict[str, Any]) -> bytes:
    meta = {"tipo": "tier0", "layer": int(layer), "tensor": desc["name"], "tensor_name": desc["name"],
            "shape": list(desc["shape"]), "orig_dtype": desc["dtype"], "tier": enc["tier"],
            "storage": "hot", "codec": enc["codec"], "cosseno": float(enc["cos"]),
            "bytes_raw": int(enc["bytes_raw"]), "bytes_codec": int(enc["bytes"]),
            "params": enc["params"]}
    return _pack(meta, enc["blobs"])


def serialize_moe_record(layer: int, grupo: str, desc: Dict[str, Any], tipo: str,
                         payload: Dict[str, Any], meta: Optional[Dict[str, Any]] = None) -> Tuple[bytes, int]:
    """Serializa seção SC-SLBF MoE (`super`,`base`,`factor`,`tail`) com tier/storage/params."""
    common = {"layer": int(layer), "grupo": grupo, "expert_id": int(desc["expert"]),
              "proj": desc.get("proj"), "tensor_name": desc["packed_name"],
              "source_tensors": {"packed": desc["packed_name"], "scale": desc["scale_name"]},
              "shape": list(desc["shape"]), "orig_dtype": "U8_MXFP4_E8M0",
              "packed_shape": list(desc["packed_shape"]), "scale_shape": list(desc["scale_shape"]),
              "bytes_source_mxfp4": int(desc.get("bytes_source_mxfp4") or 0)}
    if tipo in ("super", "base"):
        sec = payload["secao"]
        pb, pm = RF.rans_encode_fast(bytes(sec["packed"]), mode="auto")
        sb, sm = RF.rans_encode_fast(bytes(sec["scales"]), mode="auto")
        blobs = [("packed_rans", pb), ("scales_rans", sb)]
        params: Dict[str, Any] = {
            "packed_mode": pm.get("mode"), "scales_mode": sm.get("mode"),
            "packed_n": len(sec["packed"]), "scales_n": len(sec["scales"]),
            "n": int(sec.get("n", 0)), "nb": int(sec.get("nb", 0)),
            "packed_bytes": len(pb), "scales_bytes": len(sb)}
        if tipo == "base":
            tier, storage, codec = "slbf_base", "hot", "MXFP4-E2M1-original+rANS"
            params.update({"base_idx": int(payload.get("base_idx", 0)), "K": int(payload.get("K", 0)),
                           "norm": float(payload.get("norm", 0.0)), "normalize": "l2",
                           "storage_dtype": "float32"})
        else:
            tier, storage, codec = "se_mxfp4", "hot", "MXFP4-E2M1-original+rANS"
            params.update({"bit_exact": True})
        m = {**common, "tipo": f"moe_{tipo}", "tier": tier, "storage": storage,
             "codec": codec, "params": params}
        if tipo == "super":
            m["cosseno"] = 1.0
        return _pack(m, blobs), len(pb) + len(sb)
    if tipo == "factor":
        sL, sR = payload["secao_L"], payload["secao_R"]
        is_mxfp4_fac = (
            str(payload.get("factor_codec") or "").lower() == "mxfp4"
            or "packed_rans" in sL
            or "packed" in sL
            or str(sL.get("codec") or "").upper().startswith("MXFP4")
        )
        if is_mxfp4_fac:
            if "packed_rans" in sL and "scales_rans" in sL:
                lp_b, ls_b = bytes(sL["packed_rans"]), bytes(sL["scales_rans"])
                lp_m, ls_m = sL.get("packed_mode"), sL.get("scales_mode")
            else:
                lp_b, lp_meta = RF.rans_encode_fast(bytes(sL["packed"]), mode="auto")
                ls_b, ls_meta = RF.rans_encode_fast(bytes(sL["scales"]), mode="auto")
                lp_m, ls_m = lp_meta.get("mode"), ls_meta.get("mode")
            if "packed_rans" in sR and "scales_rans" in sR:
                rp_b, rs_b = bytes(sR["packed_rans"]), bytes(sR["scales_rans"])
                rp_m, rs_m = sR.get("packed_mode"), sR.get("scales_mode")
            else:
                rp_b, rp_meta = RF.rans_encode_fast(bytes(sR["packed"]), mode="auto")
                rs_b, rs_meta = RF.rans_encode_fast(bytes(sR["scales"]), mode="auto")
                rp_m, rs_m = rp_meta.get("mode"), rs_meta.get("mode")
            blobs = [("L_packed_rans", lp_b), ("L_scales_rans", ls_b),
                     ("R_packed_rans", rp_b), ("R_scales_rans", rs_b)]
            params = {
                "rank": int(payload.get("rank", 0)), "g": float(payload.get("g", 0.0)),
                "codes": [int(x) for x in payload.get("codes", [])],
                "L": {"shape": list(sL.get("shape", [])), "n": int(sL.get("n", 0)),
                      "nb": int(sL.get("nb", 0)),
                      "packed_n": int(sL.get("packed_n", len(sL.get("packed", b"")))),
                      "scales_n": int(sL.get("scales_n", len(sL.get("scales", b"")))),
                      "packed_mode": lp_m, "scales_mode": ls_m,
                      "bpw": float(sL.get("bpw", 0.0)), "codec": "MXFP4-E2M1-rANS"},
                "R": {"shape": list(sR.get("shape", [])), "n": int(sR.get("n", 0)),
                      "nb": int(sR.get("nb", 0)),
                      "packed_n": int(sR.get("packed_n", len(sR.get("packed", b"")))),
                      "scales_n": int(sR.get("scales_n", len(sR.get("scales", b"")))),
                      "packed_mode": rp_m, "scales_mode": rs_m,
                      "bpw": float(sR.get("bpw", 0.0)), "codec": "MXFP4-E2M1-rANS"},
                "bpw": float(payload.get("bpw", 0.0)), "zero_mul": True, "factor_codec": "mxfp4"}
            nbytes = len(lp_b) + len(ls_b) + len(rp_b) + len(rs_b)
            m = {**common, "tipo": "moe_factor", "tier": "slbf_delta_mxfp4", "storage": "cold",
                 "codec": "MXFP4-E2M1-rANS (fatores L,R)", "params": params}
            return _pack(m, blobs), nbytes
        blobs = [("L_trits", bytes(sL["blob"])), ("L_scales", bytes(sL["scales"])),
                 ("R_trits", bytes(sR["blob"])), ("R_scales", bytes(sR["scales"]))]
        params = {
            "rank": int(payload.get("rank", 0)), "g": float(payload.get("g", 0.0)),
            "codes": [int(x) for x in payload.get("codes", [])],
            "L": {"shape": list(sL.get("shape", [])), "n": int(sL.get("n", 0)),
                  "nb": int(sL.get("nb", 0)), "block": int(sL.get("block", 64)),
                  "bpw": float(sL.get("bpw", 0.0)), "rans_mode": sL.get("rans_mode"),
                  "codec": sL.get("codec")},
            "R": {"shape": list(sR.get("shape", [])), "n": int(sR.get("n", 0)),
                  "nb": int(sR.get("nb", 0)), "block": int(sR.get("block", 64)),
                  "bpw": float(sR.get("bpw", 0.0)), "rans_mode": sR.get("rans_mode"),
                  "codec": sR.get("codec")},
            "bpw": float(payload.get("bpw", 0.0)), "zero_mul": True, "factor_codec": "tcsd"}
        nbytes = len(blobs[0][1]) + len(blobs[1][1]) + len(blobs[2][1]) + len(blobs[3][1])
        m = {**common, "tipo": "moe_factor", "tier": "slbf_delta_tcsd", "storage": "cold",
             "codec": "T-CSD-0MUL-ternary-rANS", "params": params}
        return _pack(m, blobs), nbytes
    # tail
    codes = [int(x) for x in payload.get("codes", [])]
    params = {"g": float(payload.get("g", 0.0)), "codes": codes,
              "best": int(payload.get("best", 0)), "K": len(codes), "codec": "alpha8_diadico"}
    m = {**common, "tipo": "moe_tail", "tier": "slbf_tail_alpha", "storage": "cold",
         "codec": "SLBF-tail-alpha8-diadico", "params": params}
    return _pack(m, []), 0


def entrada_reconstrucao(meta: Dict[str, Any], offset: int, byte_len: int, storage: str) -> Dict[str, Any]:
    """Monta uma entrada do índice de reconstrução (`axia-recon-v1`) a partir do registro."""
    e: Dict[str, Any] = {
        "tensor_name": meta.get("tensor_name") or meta.get("tensor"),
        "shape": list(meta.get("shape") or []),
        "orig_dtype": meta.get("orig_dtype"),
        "tier": meta.get("tier"),
        "storage": str(storage),
        "page_start": int(offset) // PAGE_SIZE,
        "byte_offset": int(offset),
        "byte_len": int(byte_len),
        "codec": meta.get("codec"),
        "params": meta.get("params") or {},
    }
    for k in ("layer", "grupo", "expert_id", "proj", "source_tensors", "cosseno",
              "bytes_source_mxfp4", "packed_shape", "scale_shape"):
        if k in meta and meta[k] is not None:
            e[k] = meta[k]
    return e


__all__ = ["LayerBudgetError", "LAYER_BUDGET_72GIB", "LAYER_BUDGET_ULTRA214", "LAYER_BUDGET_ULTRA214_L0",
           "TIER0_MIN_COS", "TIER0_ULTRA_MIN_COS", "TIER0_MXFP4_MIN_COS",
           "TIER0_HARD_MIN_COS", "ALLOWED_TIERS", "RECON_FORMAT", "verificar_orcamento_camada",
           "classificar_tensores_hf", "classificar_banda_tier0_ultra",
           "comprimir_tier0_tensor", "serialize_tier0_record",
           "serialize_moe_record", "entrada_reconstrucao"]
