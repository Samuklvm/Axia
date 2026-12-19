"""Conversor streaming shard-a-shard `Safetensors -> .axpkg` v1 (densos + MoE) e helpers safetensors."""
from __future__ import annotations

import json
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
                                 max_tensors: Optional[int] = None) -> Dict[str, Any]:
    """Converte um ou mais shards Safetensors em `.axpkg` streaming (sem carregar todos os shards)."""
    from .axpkg import PAGE_SIZE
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
            if _is_moe_tensor(name):
                stats["moe_tensors"] += 1
                parts = name.split(".")
                for i, p in enumerate(parts):
                    if p in ("layers", "layer") and i + 1 < len(parts) and parts[i + 1].isdigit():
                        stats["layers_moe"].add(int(parts[i + 1]))
            else:
                stats["dense_tensors"] += 1
            entry = writer.add_tensor(name, arr, codec=codec, **params)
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


__all__ = [
    "iter_safetensors", "write_safetensors", "read_safetensors_header",
    "convert_safetensors_to_axpkg", "choose_codec_for_tensor",
]
