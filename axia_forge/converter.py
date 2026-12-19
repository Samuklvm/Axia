"""Conversor streaming shard-a-shard `Safetensors -> .axpkg` v1 (densos + MoE) e helpers safetensors."""
from __future__ import annotations

import json
import re
import struct
from pathlib import Path
from typing import Any, Dict, Iterable, Iterator, List, Optional, Sequence, Tuple

import numpy as np

from .axpkg import AxpkgWriter, encode_q8_embed

ST_DTYPE_MAP = {
    "F64": np.float64, "F32": np.float32, "F16": np.float16, "BF16": None,
    "I64": np.int64, "I32": np.int32, "I16": np.int16, "I8": np.int8,
    "U8": np.uint8, "BOOL": np.bool_,
}


def _bf16_to_f32(raw: np.ndarray) -> np.ndarray:
    u = raw.astype(np.uint16).astype(np.uint32) << 16
    return u.view(np.float32)


def read_safetensors_header(path: Any) -> Tuple[Dict[str, Any], int]:
    p = Path(path)
    with open(p, "rb") as f:
        n = struct.unpack("<Q", f.read(8))[0]
        header = json.loads(f.read(n).decode("utf-8"))
    return header, 8 + int(n)


def iter_safetensors(path: Any) -> Iterator[Tuple[str, np.ndarray, Dict[str, Any]]]:
    """Itera tensores um a um (streaming; aloca apenas o tensor corrente)."""
    p = Path(path)
    header, data_start = read_safetensors_header(p)
    with open(p, "rb") as f:
        for name, meta in header.items():
            if name == "__metadata__":
                continue
            offs = meta.get("data_offsets") or [0, 0]
            start, end = int(offs[0]), int(offs[1])
            dtype_name = str(meta.get("dtype", ""))
            shape = [int(s) for s in meta.get("shape") or []]
            f.seek(data_start + start)
            raw = f.read(max(0, end - start))
            if dtype_name == "BF16":
                arr = _bf16_to_f32(np.frombuffer(raw, dtype="<u2"))
            else:
                dt = ST_DTYPE_MAP.get(dtype_name)
                if dt is None:
                    raise ValueError(f"dtype safetensors não suportado: {dtype_name}")
                arr = np.frombuffer(raw, dtype=np.dtype(dt).newbyteorder("<")).copy()
            yield name, arr.reshape(shape), meta


def write_safetensors(path: Any, tensors: Dict[str, Tuple[np.ndarray, str]],
                      metadata: Optional[Dict[str, str]] = None) -> None:
    """Escreve um .safetensors simples (usado em testes e receitas de nuvem)."""
    header: Dict[str, Any] = {}
    chunks: List[bytes] = []
    offset = 0
    rev = {"float64": "F64", "float32": "F32", "float16": "F16", "int64": "I64",
           "int32": "I32", "int16": "I16", "int8": "I8", "uint8": "U8", "bool": "BOOL"}
    for name, (arr, dtype_name) in tensors.items():
        a = np.ascontiguousarray(arr)
        if not dtype_name:
            dtype_name = rev.get(str(a.dtype), "F32")
        if dtype_name == "BF16":
            f32 = a.astype(np.float32)
            raw = (f32.view(np.uint32) >> 16).astype("<u2").tobytes()
        else:
            dt = ST_DTYPE_MAP.get(dtype_name) or ST_DTYPE_MAP.get(rev.get(str(a.dtype), "F32"))
            raw = a.astype(np.dtype(dt)).tobytes()
        header[name] = {"dtype": dtype_name, "shape": [int(s) for s in a.shape],
                        "data_offsets": [offset, offset + len(raw)]}
        chunks.append(raw)
        offset += len(raw)
    if metadata:
        header["__metadata__"] = {str(k): str(v) for k, v in metadata.items()}
    hb = json.dumps(header, separators=(",", ":")).encode("utf-8")
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "wb") as f:
        f.write(struct.pack("<Q", len(hb)))
        f.write(hb)
        for c in chunks:
            f.write(c)


def _is_moe_tensor(name: str) -> bool:
    low = name.lower()
    return ("expert" in low or ".moe." in low or "experts." in low or "router" in low or "gate_in" in low)


def choose_codec_for_tensor(name: str, arr: np.ndarray, *, moe_codec: str = "Q8_EMBED") -> Tuple[str, Dict[str, Any]]:
    """Política de codecs: embeddings/lineares densos -> Q8_EMBED; experts MoE -> codec escolhido; 1D -> Q16."""
    low = name.lower()
    if arr.ndim == 1:
        return "Q16_FIXED", {}
    if _is_moe_tensor(name):
        return moe_codec, {}
    return "Q8_EMBED", {"shift": 0}


def convert_safetensors_to_axpkg(shards: Sequence[Any] | Any, out_path: Any, *,
                                 model: Optional[Dict[str, Any]] = None,
                                 tokenizer: Optional[Dict[str, Any]] = None,
                                 page_size: Optional[int] = None,
                                 lambdas: Optional[Dict[str, float]] = None,
                                 max_tensors: Optional[int] = None,
                                 codec: Optional[str] = None) -> Dict[str, Any]:
    """Converte um ou mais shards Safetensors em `.axpkg` streaming (sem carregar todos os shards)."""
    from .axpkg import PAGE_SIZE
    codec_requested = resolve_codec(codec) if codec else None
    if isinstance(shards, (str, Path)):
        shard_list = [Path(shards)]
    else:
        shard_list = [Path(s) for s in shards]
    kwargs: Dict[str, Any] = {}
    if page_size:
        kwargs["page_size"] = int(page_size)
    writer = AxpkgWriter(out_path, model=model or {}, tokenizer=tokenizer or {},
                         meta={"source_format": "safetensors", "shards": [s.name for s in shard_list],
                               "streaming": True}, **kwargs)
    stats: Dict[str, Any] = {"tensors": [], "moe_tensors": 0, "dense_tensors": 0,
                             "source_bytes": 0, "codecs": {}, "layers_moe": set()}
    n_done = 0
    for shard in shard_list:
        stats["source_bytes"] += shard.stat().st_size
        for name, arr, _meta in iter_safetensors(shard):
            if max_tensors is not None and n_done >= int(max_tensors):
                break
            codec, params = choose_codec_for_tensor(name, arr)
            arr_write = arr
            if (codec_requested == "T3_DYADIC_LUT" and not _is_moe_tensor(name)
                    and np.asarray(arr).ndim == 2 and np.issubdtype(np.asarray(arr).dtype, np.floating)):
                tq, tshift, talpha = quantize_t3_dyadic(arr)
                codec = "T3_DYADIC_LUT"
                params = {"shift": tshift, "alpha": talpha, "numel": int(tq.size)}
                arr_write = tq
            elif (codec_requested in ("GHP_BANACH_V1", "Q8_EMBED") and not _is_moe_tensor(name)
                  and np.asarray(arr).ndim == 2):
                codec, params = codec_requested, (dict(params) if codec_requested == "Q8_EMBED" else {})
            if _is_moe_tensor(name):
                stats["moe_tensors"] += 1
                parts = name.split(".")
                for i, p in enumerate(parts):
                    if p in ("layers", "layer") and i + 1 < len(parts) and parts[i + 1].isdigit():
                        stats["layers_moe"].add(int(parts[i + 1]))
            else:
                stats["dense_tensors"] += 1
            entry = writer.add_tensor(name, arr_write, codec=codec, **params)
            stats["codecs"][codec] = stats["codecs"].get(codec, 0) + 1
            stats["tensors"].append({"name": name, "shape": entry["shape"], "codec": codec,
                                     "dtype": entry["dtype"], "nbytes": entry["nbytes"],
                                     "pages": entry["pages"]})
            n_done += 1
        if max_tensors is not None and n_done >= int(max_tensors):
            break
    info = writer.finalize()
    stats["layers_moe"] = sorted(stats["layers_moe"])
    return {
        "out_path": str(out_path), "total_size": info["total_size"], "data_offset": info["data_offset"],
        "page_size": info["page_size"], "tensors": len(stats["tensors"]),
        "moe_tensors": stats["moe_tensors"], "dense_tensors": stats["dense_tensors"],
        "layers_moe": stats["layers_moe"], "codecs": stats["codecs"],
        "source_bytes": stats["source_bytes"], "sha256": info["sha256"],
        "tensor_summary": stats["tensors"],
    }


# ---------------------------------------------------------------------------
# Conversor canônico HuggingFace (Llama / Qwen2 / Qwen3) -> Axia Engine v1
# ---------------------------------------------------------------------------
CODEC_ALIASES = {
    "q8": "Q8_EMBED", "q8_embed": "Q8_EMBED",
    "t3": "T3_DYADIC_LUT", "t3_dyadic_lut": "T3_DYADIC_LUT", "t3-dyadic-lut": "T3_DYADIC_LUT",
    "ghp": "GHP_BANACH_V1", "ghp_banach": "GHP_BANACH_V1", "ghp-banach": "GHP_BANACH_V1",
    "q16": "Q16_FIXED", "q16_fixed": "Q16_FIXED",
}

HF_EMBED_SCALE_EXP = 12   # x_fixed = 2^12 * embedding_real (alinha residual com RMSNorm diádica ~2^12)
HF_MATVEC_SHIFT_BASE = 0  # y_fixed = (W_t3 @ h_fixed) >> (-e);  W ≈ 2^e * W_t3 (e<=0)


def resolve_codec(codec: Optional[str]) -> str:
    """Normaliza aliases de CLI (`t3`, `q8`, `ghp`, `q16`) para o nome canônico do .axpkg."""
    if not codec:
        return "Q8_EMBED"
    key = str(codec).strip().lower()
    if key in CODEC_ALIASES:
        return CODEC_ALIASES[key]
    up = key.upper()
    if up in ("Q8_EMBED", "T3_DYADIC_LUT", "GHP_BANACH_V1", "Q16_FIXED"):
        return up
    raise ValueError(f"codec desconhecido: {codec} (use q8 | t3 | ghp | q16)")


def quantize_norm_q6(arr: Any) -> np.ndarray:
    """RMSNorm do Axia Engine usa peso int8 em Q6 (64 = 1.0)."""
    a = np.asarray(arr, dtype=np.float32)
    return np.clip(np.rint(a * 64.0), -127, 127).astype(np.int8)


def quantize_linear_q8_dyadic(arr: Any) -> Tuple[np.ndarray, int]:
    """Linear densa em Q8_EMBED com shift de matvec diádico (W ≈ q * 2^-shift)."""
    q, shift_q = encode_q8_embed(np.asarray(arr, dtype=np.float32))
    return q.astype(np.int8), int(shift_q)


def quantize_t3_dyadic(arr: Any) -> Tuple[np.ndarray, int, float]:
    """Ternariza W (float) em {-1,0,+1} com escala diádica 2^e: W ≈ 2^e * T.

    Retorna (T int8, shift_matvec = HF_MATVEC_SHIFT_BASE - e, alpha = 2^e).
    """
    a = np.asarray(arr, dtype=np.float32)
    if a.size == 0:
        return np.zeros(a.shape, dtype=np.int8), 0, 0.0
    alpha = float(np.mean(np.abs(a)))
    if alpha <= 0.0 or not np.isfinite(alpha):
        return np.zeros(a.shape, dtype=np.int8), 0, 0.0
    thr = 0.5 * alpha
    t = np.zeros(a.shape, dtype=np.int8)
    t[a > thr] = 1
    t[a < -thr] = -1
    e = int(np.floor(np.log2(alpha)))
    e = max(-12, min(6, e))
    shift = int(HF_MATVEC_SHIFT_BASE - e)
    return t, shift, float(2.0 ** e)


def build_canonical_config_from_hf(hf_cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Traduz config.json HF (Llama/Qwen2/Qwen3) para o contrato `axia_engine_v1`."""
    archs = [str(a) for a in (hf_cfg.get("architectures") or [])]
    mtype = str(hf_cfg.get("model_type") or "").lower()
    supported = any(a in ("LlamaForCausalLM", "Qwen2ForCausalLM", "Qwen3ForCausalLM") for a in archs) \
        or mtype in ("llama", "qwen2", "qwen3")
    if not supported:
        raise ValueError(f"arquitetura HF não suportada pelo conversor canônico: architectures={archs} model_type={mtype}")
    d_model = int(hf_cfg.get("hidden_size") or hf_cfg.get("d_model") or 0)
    n_layers = int(hf_cfg.get("num_hidden_layers") or hf_cfg.get("n_layers") or 0)
    n_heads = int(hf_cfg.get("num_attention_heads") or hf_cfg.get("n_heads") or 0)
    n_kv = int(hf_cfg.get("num_key_value_heads") or hf_cfg.get("n_kv_heads") or n_heads)
    ffn_dim = int(hf_cfg.get("intermediate_size") or hf_cfg.get("ffn_dim") or 0)
    vocab = int(hf_cfg.get("vocab_size") or 0)
    if min(d_model, n_layers, n_heads, n_kv, ffn_dim, vocab) <= 0:
        raise ValueError("config HF incompleta (hidden_size/num_hidden_layers/num_attention_heads/intermediate_size/vocab_size)")
    if d_model % n_heads != 0 or n_heads % n_kv != 0:
        raise ValueError("dimensões incompatíveis: hidden_size % num_attention_heads != 0 ou num_attention_heads % num_key_value_heads != 0")
    head_dim = d_model // n_heads
    if head_dim > 64:
        raise ValueError(f"head_dim={head_dim} excede o limite 64 do Axia Engine nativo")
    max_pos = int(hf_cfg.get("max_position_embeddings") or 1024)
    max_seq = max(16, min(1024, max_pos))
    return {
        "arch": "axia_engine_v1", "vocab_size": vocab, "d_model": d_model,
        "n_layers": n_layers, "n_heads": n_heads, "n_kv_heads": n_kv,
        "ffn_dim": ffn_dim, "max_seq": max_seq,
        "attention_score_shift": int(hf_cfg.get("attention_score_shift") or 22),
        "rope_theta": float(hf_cfg.get("rope_theta") or 10000.0),
        "tie_word_embeddings": bool(hf_cfg.get("tie_word_embeddings", False)),
        "source_architectures": archs, "source_model_type": mtype,
        "source_max_position_embeddings": max_pos,
        "head_dim": head_dim, "kv_dim": n_kv * head_dim,
    }


_HF_LAYER_PATTERNS = (
    (re.compile(r"^model\.layers\.(\d+)\.input_layernorm\.weight$"), "{p}attn_norm", "norm"),
    (re.compile(r"^model\.layers\.(\d+)\.post_attention_layernorm\.weight$"), "{p}ffn_norm", "norm"),
    (re.compile(r"^model\.layers\.(\d+)\.self_attn\.q_proj\.weight$"), "{p}wq", "linear"),
    (re.compile(r"^model\.layers\.(\d+)\.self_attn\.k_proj\.weight$"), "{p}wk", "linear"),
    (re.compile(r"^model\.layers\.(\d+)\.self_attn\.v_proj\.weight$"), "{p}wv", "linear"),
    (re.compile(r"^model\.layers\.(\d+)\.self_attn\.o_proj\.weight$"), "{p}wo", "linear"),
    (re.compile(r"^model\.layers\.(\d+)\.mlp\.gate_proj\.weight$"), "{p}w_gate", "linear"),
    (re.compile(r"^model\.layers\.(\d+)\.mlp\.up_proj\.weight$"), "{p}w_up", "linear"),
    (re.compile(r"^model\.layers\.(\d+)\.mlp\.down_proj\.weight$"), "{p}w_down", "linear"),
)


def map_hf_tensor_name(name: str) -> Tuple[Optional[str], str, int]:
    """Mapeia tensor HF -> (nome canônico `ax.*`, tipo, índice da camada)."""
    if name == "model.embed_tokens.weight":
        return "ax.token_emb", "embed", -1
    if name == "model.norm.weight":
        return "ax.final_norm", "norm", -1
    if name == "lm_head.weight":
        return "ax.lm_head", "linear", -1
    for rx, tpl, kind in _HF_LAYER_PATTERNS:
        m = rx.match(name)
        if m:
            li = int(m.group(1))
            return tpl.format(p=f"ax.layers.{li}."), kind, li
    return None, "skip", -1


def convert_hf_to_axia_engine_axpkg(
    shards: Sequence[Any] | Any, out_path: Any, *,
    hf_config: Dict[str, Any], hf_config_path: Optional[str] = None,
    tokenizer: Optional[Dict[str, Any]] = None, codec: str = "t3",
    page_size: Optional[int] = None, max_tensors: Optional[int] = None,
    meta: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Converte um modelo HuggingFace Llama/Qwen (safetensors) em `.axpkg` canônico do Axia Engine.

    - embeddings/token_emb e lm_head (quando não empatado): Q8_EMBED diádico (shift de embedding);
    - RMSNorm: int8 Q6 (64 = 1.0);
    - lineares (q/k/v/o, gate/up/down, lm_head): T3_DYADIC_LUT (--codec t3) com escala diádica;
    - lm_head ausente + tie_word_embeddings: reusa o Q8 do embedding (shard único de pesos);
    - streaming: um tensor por vez, sem carregar o modelo inteiro em RAM.
    """
    canonical_codec = resolve_codec(codec)
    cfg = build_canonical_config_from_hf(hf_config)
    if isinstance(shards, (str, Path)):
        shard_list = [Path(shards)]
    else:
        shard_list = [Path(s) for s in shards]
    shard_list = [s for s in shard_list if s.suffix.lower() == ".safetensors"]
    if not shard_list:
        raise ValueError("nenhum shard .safetensors informado")
    tok = dict(tokenizer or {"type": "byte_fallback", "vocab": [], "bos_id": 1, "eos_id": 2})
    package_meta: Dict[str, Any] = {
        "source_format": "safetensors_hf",
        "source_architectures": cfg.get("source_architectures"),
        "source_model_type": cfg.get("source_model_type"),
        "codec_requested": str(codec),
        "codec_dense": canonical_codec,
        "quantization": {
            "embed": "Q8_EMBED dyadic (shift = 12 - shift_q)",
            "norm": "Q6 int8 (64 = 1.0)",
            "linear": canonical_codec,
            "scale_exp": HF_EMBED_SCALE_EXP,
        },
        "shards": [s.name for s in shard_list],
    }
    if hf_config_path:
        package_meta["hf_config_path"] = Path(hf_config_path).name
    if meta:
        package_meta.update(meta)
    # páginas de 16 KiB por padrão na conversão HF reduzem o padding de alinhamento
    # (o formato .axpkg v1 aceita qualquer potência de dois; o default histórico do
    # AxpkgWriter continua 256 KiB).
    eff_page_size = int(page_size) if page_size else 16384
    writer_kwargs: Dict[str, Any] = {"page_size": eff_page_size}
    writer = AxpkgWriter(out_path, model=cfg, tokenizer=tok, meta=package_meta, **writer_kwargs)

    n_layers = int(cfg["n_layers"])
    emb_q8 = None
    emb_shift = 0
    emb_shift_q = 0
    wrote_lm_head = False
    stats: Dict[str, Any] = {
        "tensors_in": 0, "skipped": [], "codecs": {}, "source_bytes": 0,
        "linear_params": 0, "t3_params": 0, "layers_seen": set(),
    }
    done = False
    for shard in shard_list:
        stats["source_bytes"] += shard.stat().st_size
        for name, arr, _m in iter_safetensors(shard):
            if max_tensors is not None and stats["tensors_in"] >= int(max_tensors):
                done = True
                break
            stats["tensors_in"] += 1
            canon, kind, li = map_hf_tensor_name(name)
            if canon is None:
                stats["skipped"].append(name)
                continue
            if li >= n_layers:
                stats["skipped"].append(name)
                continue
            if kind == "embed":
                q, shift_q = encode_q8_embed(np.asarray(arr, dtype=np.float32))
                emb_q8 = q.astype(np.int8)
                emb_shift_q = int(shift_q)
                emb_shift = int(HF_EMBED_SCALE_EXP - emb_shift_q)
                writer.add_tensor("ax.token_emb", emb_q8, codec="Q8_EMBED", shift=emb_shift)
                stats["codecs"]["Q8_EMBED"] = stats["codecs"].get("Q8_EMBED", 0) + 1
            elif kind == "norm":
                wq = quantize_norm_q6(arr)
                writer.add_tensor(canon, wq, codec="Q8_EMBED", shift=0)
                stats["codecs"]["Q8_EMBED"] = stats["codecs"].get("Q8_EMBED", 0) + 1
            else:
                if canon == "ax.lm_head":
                    wrote_lm_head = True
                a = np.asarray(arr)
                if canonical_codec == "T3_DYADIC_LUT" and a.ndim == 2:
                    tq, tshift, talpha = quantize_t3_dyadic(a)
                    writer.add_tensor(canon, tq, codec="T3_DYADIC_LUT", shift=tshift,
                                      alpha=talpha, numel=int(tq.size))
                    stats["codecs"]["T3_DYADIC_LUT"] = stats["codecs"].get("T3_DYADIC_LUT", 0) + 1
                    stats["t3_params"] += int(tq.size)
                elif a.ndim == 1:
                    writer.add_tensor(canon, a.astype(np.int16), codec="Q16_FIXED")
                    stats["codecs"]["Q16_FIXED"] = stats["codecs"].get("Q16_FIXED", 0) + 1
                else:
                    q, shift_q = quantize_linear_q8_dyadic(a)
                    writer.add_tensor(canon, q, codec="Q8_EMBED", shift=shift_q)
                    stats["codecs"]["Q8_EMBED"] = stats["codecs"].get("Q8_EMBED", 0) + 1
                stats["linear_params"] += int(a.size)
                if li >= 0:
                    stats["layers_seen"].add(li)
        if done:
            break

    # lm_head empatado com embeddings (tie_word_embeddings=true)
    lm_head_tied = False
    if not wrote_lm_head:
        if emb_q8 is None:
            raise ValueError("lm_head.weight ausente e model.embed_tokens.weight não encontrado no shard")
        # matvec: y = q @ h >> shift_q (W = E ≈ q * 2^-shift_q); h_fixed ~ 2^12 * h_real
        writer.add_tensor("ax.lm_head", emb_q8, codec="Q8_EMBED", shift=int(emb_shift_q))
        lm_head_tied = True
        stats["codecs"]["Q8_EMBED"] = stats["codecs"].get("Q8_EMBED", 0) + 1

    # valida os tensores canônicos obrigatórios
    required = ["ax.token_emb", "ax.final_norm", "ax.lm_head"]
    for li in range(n_layers):
        pre = f"ax.layers.{li}."
        required += [pre + n for n in ("attn_norm", "wq", "wk", "wv", "wo", "ffn_norm", "w_gate", "w_up", "w_down")]
    missing = [n for n in required if n not in writer._names]
    if missing:
        raise ValueError(f"tensores HF ausentes/incompatíveis para axia_engine_v1: {missing[:8]}")

    info = writer.finalize()
    total_size = int(info["total_size"])
    compression = (stats["source_bytes"] / total_size) if total_size > 0 else 0.0
    return {
        "out_path": str(out_path), "total_size": total_size, "data_offset": info["data_offset"],
        "page_size": info["page_size"], "tensors": len(writer.entries),
        "codecs": stats["codecs"], "source_bytes": int(stats["source_bytes"]),
        "compression_ratio": float(compression), "sha256": info["sha256"],
        "config": cfg, "lm_head_tied": lm_head_tied, "t3_params": int(stats["t3_params"]),
        "linear_params": int(stats["linear_params"]), "embed_shift": int(emb_shift),
        "skipped": stats["skipped"], "tensors_in": int(stats["tensors_in"]),
        "codec_requested": str(codec), "codec_dense": canonical_codec,
    }


__all__ = [
    "iter_safetensors", "write_safetensors", "read_safetensors_header",
    "convert_safetensors_to_axpkg", "choose_codec_for_tensor",
    "convert_hf_to_axia_engine_axpkg", "build_canonical_config_from_hf",
    "map_hf_tensor_name", "resolve_codec", "quantize_t3_dyadic",
    "quantize_norm_q6", "quantize_linear_q8_dyadic", "CODEC_ALIASES",
]
