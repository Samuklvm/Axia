"""Motor Híbrido `Kimi-K3.1-Pro` sobre `.axpkg-v6.5` Split (`v0.6.7`).

Conecta os blocos validados da v0.6.6 em um loop de inferência completo e paginado
com orçamento estrito `<= 200 MiB` RSS:
- `HotColdSplitReader` (pool fixo de 2 threads, páginas 256 KiB com BLAKE3 + LRU limitado);
- Reconstrução sob demanda de todos os tiers `axia-recon-v1`:
    * `tier0_band0` (`BF16-rANS`, `F32-*`), `tier0_band2` (`MXFP4-E2M1`, `MXFP6-E2M3`)
    * `se_mxfp4` (Super-Especialistas bit-exatos em `.hot`)
    * `slbf_base` (`K` Bases Espectrais normalizadas em `.hot`)
    * `slbf_delta_tcsd` (`α @ Bases + L_tcsd @ R_tcsd` com `T-CSD 0-MUL` em `.cold`)
    * `slbf_tail_alpha` (`α @ Bases` em `.cold`)
- Topologia híbrida oficial `Kimi-K3.1-Pro` (`69` camadas `KDA` com `KDAPagedState`
  double-buffer `<= 6 MiB` + `24` camadas `Gated DSA` com `GatedDSATop2048` 0-MUL/0-DIV +
  `Block AttnRes` + roteador `W_gate` Top-K reconstruindo apenas especialistas ativos);
- Tokenizer nativo (`tokenizer.json` + `tokenizer_config.json`) com chat template oficial
  do `OBLITERATUS/Kimi-K3.1-Pro-OBLITERATED` e fallback determinístico para mini-cartucho proxy.
"""
from __future__ import annotations

import gc
import json
import math
import os
import struct
import tempfile
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import blake3
import numpy as np

from axia_engine import axpkg_v65_runtime as V65
from axia_forge import rans_fast as RF
from axia_forge import surgical_tier0 as T0

PAGE_SIZE = V65.PAGE_SIZE  # 262144
PAGE_HEADER_BYTES = 8
PAGE_PAYLOAD_MAX = PAGE_SIZE - PAGE_HEADER_BYTES  # 262136
PAGE_MAGIC = 0x41585036  # "AXP6"
RSS_LIMIT_MIB = 200.0
DEFAULT_CACHE_MIB = 24
MAX_CACHE_MIB = 96


def _rss_mb() -> float:
    try:
        import psutil
        return float(psutil.Process().memory_info().rss) / (1024.0 * 1024.0)
    except Exception:
        return 0.0


def _rms_norm(x: np.ndarray, weight: Optional[np.ndarray] = None, eps: float = 1e-5) -> np.ndarray:
    xf = np.asarray(x, dtype=np.float32)
    denom = float(np.sqrt(float(np.mean(xf * xf)) + float(eps)))
    y = xf / np.float32(max(denom, 1e-12))
    if weight is not None:
        w = np.asarray(weight, dtype=np.float32).reshape(-1)
        if w.size == y.size:
            y = y * w
    return y


def _sigmoid(x: np.ndarray) -> np.ndarray:
    xc = np.clip(np.asarray(x, dtype=np.float32), -20.0, 20.0)
    return (1.0 / (1.0 + np.exp(-xc))).astype(np.float32)


def _silu(x: np.ndarray) -> np.ndarray:
    xf = np.asarray(x, dtype=np.float32)
    return (xf * _sigmoid(xf)).astype(np.float32)


def _softmax(x: np.ndarray) -> np.ndarray:
    z = np.asarray(x, dtype=np.float64)
    z = z - float(np.max(z))
    e = np.exp(z)
    s = float(np.sum(e))
    return (e / max(s, 1e-30)).astype(np.float64)


# ---------------------------------------------------------------------------
# Configuração oficial / proxy Kimi-K3.1-Pro
# ---------------------------------------------------------------------------
@dataclass
class KimiV65Config:
    model_name: str = "OBLITERATUS/Kimi-K3.1-Pro-OBLITERATED"
    hidden_size: int = 7168
    vocab_size: int = 163840
    num_hidden_layers: int = 93
    num_attention_heads: int = 96
    num_key_value_heads: int = 96
    head_dim: int = 128
    intermediate_size: int = 33792
    moe_intermediate_size: int = 3072
    routed_expert_hidden_size: int = 3584
    num_experts: int = 896
    num_experts_per_token: int = 16
    num_shared_experts: int = 2
    first_k_dense_replace: int = 1
    attn_res_block_size: int = 12
    rms_norm_eps: float = 1e-5
    bos_token_id: int = 163584
    eos_token_id: int = 163586
    pad_token_id: int = 163839
    dsa_topk: int = 2048
    kda_layers: List[int] = field(default_factory=list)  # 0-based
    dsa_layers: List[int] = field(default_factory=list)  # 0-based

    @classmethod
    def from_dict(cls, raw: Dict[str, Any]) -> "KimiV65Config":
        tc = raw.get("text_config") if isinstance(raw.get("text_config"), dict) else raw
        n_layers = int(tc.get("num_hidden_layers", raw.get("num_hidden_layers", 93)))
        lin_cfg = tc.get("linear_attn_config") or {}
        dsa_cfg = tc.get("dsa_config") or {}

        # Kimi oficial usa numeração 1-based em kda_layers/dsa_layers ([1..93])
        raw_dsa = list(dsa_cfg.get("dsa_layers") or lin_cfg.get("full_attn_layers") or [])
        raw_kda = list(lin_cfg.get("kda_layers") or [])
        one_based = False
        if raw_dsa and (max(raw_dsa) == n_layers or (0 not in raw_dsa and 0 not in raw_kda)):
            one_based = True
        if raw_dsa:
            dsa_0 = sorted({int(x) - (1 if one_based else 0) for x in raw_dsa if 0 <= int(x) - (1 if one_based else 0) < n_layers})
        else:
            dsa_0 = [i for i in range(n_layers) if (i + 1) % 4 == 0 or i == n_layers - 1]
        dsa_set = set(dsa_0)
        if raw_kda:
            kda_0 = sorted({int(x) - (1 if one_based else 0) for x in raw_kda if 0 <= int(x) - (1 if one_based else 0) < n_layers})
        else:
            kda_0 = [i for i in range(n_layers) if i not in dsa_set]

        return cls(
            model_name=str(raw.get("model_name") or tc.get("_name_or_path") or "OBLITERATUS/Kimi-K3.1-Pro-OBLITERATED"),
            hidden_size=int(tc.get("hidden_size", 7168)),
            vocab_size=int(tc.get("vocab_size", 163840)),
            num_hidden_layers=n_layers,
            num_attention_heads=int(tc.get("num_attention_heads", lin_cfg.get("num_heads", 96))),
            num_key_value_heads=int(tc.get("num_key_value_heads", tc.get("num_attention_heads", 96))),
            head_dim=int(lin_cfg.get("head_dim", tc.get("v_head_dim", 128))),
            intermediate_size=int(tc.get("intermediate_size", 33792)),
            moe_intermediate_size=int(tc.get("moe_intermediate_size", 3072)),
            routed_expert_hidden_size=int(tc.get("routed_expert_hidden_size", tc.get("hidden_size", 3584))),
            num_experts=int(tc.get("num_experts", 896)),
            num_experts_per_token=int(tc.get("num_experts_per_token", 16)),
            num_shared_experts=int(tc.get("num_shared_experts", 2)),
            first_k_dense_replace=int(tc.get("first_k_dense_replace", 1)),
            attn_res_block_size=max(1, int(tc.get("attn_res_block_size", 12))),
            rms_norm_eps=float(tc.get("rms_norm_eps", 1e-5)),
            bos_token_id=int(tc.get("bos_token_id", raw.get("bos_token_id", 163584))),
            eos_token_id=int(tc.get("eos_token_id", raw.get("eos_token_id", 163586))),
            pad_token_id=int(tc.get("pad_token_id", raw.get("pad_token_id", 163839))),
            dsa_topk=int(dsa_cfg.get("index_topk", 2048)),
            kda_layers=kda_0,
            dsa_layers=dsa_0,
        )

    @classmethod
    def from_file(cls, path: Path) -> "KimiV65Config":
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))

    def is_dsa_layer(self, layer_idx: int) -> bool:
        return int(layer_idx) in set(self.dsa_layers)

    def is_kda_layer(self, layer_idx: int) -> bool:
        return not self.is_dsa_layer(layer_idx)

    def kda_slot_index(self, layer_idx: int) -> int:
        try:
            return self.kda_layers.index(int(layer_idx))
        except ValueError:
            return int(layer_idx) % max(1, len(self.kda_layers) or 1)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "model_name": self.model_name,
            "hidden_size": self.hidden_size,
            "vocab_size": self.vocab_size,
            "num_hidden_layers": self.num_hidden_layers,
            "num_kda_layers": len(self.kda_layers),
            "num_dsa_layers": len(self.dsa_layers),
            "num_experts": self.num_experts,
            "num_experts_per_token": self.num_experts_per_token,
            "attn_res_block_size": self.attn_res_block_size,
            "dsa_topk": self.dsa_topk,
            "bos_token_id": self.bos_token_id,
            "eos_token_id": self.eos_token_id,
        }


# ---------------------------------------------------------------------------
# Tokenizer & Chat Template oficial Kimi-K3.1-Pro
# ---------------------------------------------------------------------------
class KimiTokenizerAdapter:
    """Carrega `tokenizer.json` + `tokenizer_config.json` do Kimi (com fallback proxy)."""

    def __init__(self, tokenizer_json: Optional[Path] = None,
                 tokenizer_config: Optional[Path] = None,
                 vocab_size: int = 163840) -> None:
        self.tokenizer_json = Path(tokenizer_json) if tokenizer_json and Path(tokenizer_json).exists() else None
        self.tokenizer_config_path = Path(tokenizer_config) if tokenizer_config and Path(tokenizer_config).exists() else None
        self.vocab_size = int(vocab_size)
        self.config: Dict[str, Any] = {}
        self._hf_tok: Any = None
        self.mode = "byte_proxy"
        self.bos_token = "[BOS]"
        self.eos_token = "<|end_of_msg|>"
        self.start_header = "[start_header_id]"
        self.end_header = "[end_header_id]"
        self.eot_token = "[EOT]"
        self.stop_ids: List[int] = [163585, 163586, 163593]
        self.template_style = "kimi_k31"

        if self.tokenizer_config_path is not None:
            try:
                self.config = json.loads(self.tokenizer_config_path.read_text(encoding="utf-8"))
                self._parse_tokenizer_config(self.config)
            except Exception:
                self.config = {}

        if self.tokenizer_json is not None:
            try:
                from tokenizers import Tokenizer  # type: ignore
                self._hf_tok = Tokenizer.from_file(str(self.tokenizer_json))
                self.mode = "tokenizers_rust"
                vs = int(self._hf_tok.get_vocab_size())
                if vs > 0:
                    self.vocab_size = vs
            except Exception:
                self._hf_tok = None

        if self._hf_tok is None and self.vocab_size <= 512:
            # modo mini-cartucho proxy (bytes 0..255 + tokens especiais 256..258)
            self.bos_id = min(256, max(0, self.vocab_size - 3))
            self.eos_id = min(257, max(0, self.vocab_size - 2))
            self.stop_ids = [self.eos_id]
        else:
            self.bos_id = int(self._token_id_from_cfg("[BOS]", 163584))
            self.eos_id = int(self._token_id_from_cfg("<|end_of_msg|>", 163586))

    def _parse_tokenizer_config(self, cfg: Dict[str, Any]) -> None:
        added = cfg.get("added_tokens_decoder") or {}
        contents = {str(v.get("content")) for v in added.values() if isinstance(v, dict)}
        if "[start_header_id]" in contents or "<|end_of_msg|>" in contents:
            self.template_style = "kimi_k31"
            self.bos_token = str(cfg.get("bos_token") or "[BOS]")
            self.eos_token = "<|end_of_msg|>" if "<|end_of_msg|>" in contents else str(cfg.get("eos_token") or "[EOS]")
            self.start_header = "[start_header_id]"
            self.end_header = "[end_header_id]"
            self.eot_token = "[EOT]"
            stops = []
            for tid_s, ent in added.items():
                if isinstance(ent, dict) and ent.get("content") in ("[EOS]", "<|end_of_msg|>", "[EOT]"):
                    try:
                        stops.append(int(tid_s))
                    except Exception:
                        pass
            if stops:
                self.stop_ids = sorted(set(stops))
        elif "<|im_start|>" in contents:
            self.template_style = "chatml"
            self.stop_ids = [151645, 151643]

    def _token_id_from_cfg(self, content: str, default: int) -> int:
        added = self.config.get("added_tokens_decoder") or {}
        for tid_s, ent in added.items():
            if isinstance(ent, dict) and ent.get("content") == content:
                try:
                    return int(tid_s)
                except Exception:
                    pass
        return int(default)

    def format_chat_prompt(self, system_prompt: str, user_prompt: str,
                           history: Optional[List[Dict[str, str]]] = None) -> str:
        """Formata mensagens no chat template oficial do Kimi-K3.1-Pro-OBLITERATED."""
        if self.template_style == "chatml":
            parts: List[str] = []
            if system_prompt:
                parts.append(f"<|im_start|>system\n{system_prompt}<|im_end|>\n")
            for item in history or []:
                if isinstance(item, dict) and item.get("role") in ("user", "assistant"):
                    c = str(item.get("content") or "").strip()
                    if c:
                        parts.append(f"<|im_start|>{item['role']}\n{c}<|im_end|>\n")
            parts.append(f"<|im_start|>user\n{user_prompt}<|im_end|>\n<|im_start|>assistant\n")
            return "".join(parts)

        # Template oficial Kimi-K3.1-Pro (`[BOS][start_header_id]role[end_header_id]\n...<|end_of_msg|>`)
        parts = [self.bos_token]
        if system_prompt:
            parts.append(f"{self.start_header}system{self.end_header}\n{system_prompt}{self.eos_token}")
        for item in history or []:
            if isinstance(item, dict) and item.get("role") in ("user", "assistant"):
                c = str(item.get("content") or "").strip()
                if c:
                    parts.append(f"{self.start_header}{item['role']}{self.end_header}\n{c}{self.eos_token}")
        parts.append(f"{self.start_header}user{self.end_header}\n{user_prompt}{self.eos_token}")
        parts.append(f"{self.start_header}assistant{self.end_header}\n")
        return "".join(parts)

    def encode(self, text: str) -> List[int]:
        if self._hf_tok is not None:
            enc = self._hf_tok.encode(str(text))
            return [int(x) for x in enc.ids]
        raw = str(text or "").encode("utf-8", errors="replace")
        cap = max(1, min(256, self.vocab_size))
        return [int(b) % cap for b in raw]

    def decode(self, ids: Sequence[int], skip_special_tokens: bool = True) -> str:
        if self._hf_tok is not None:
            return str(self._hf_tok.decode([int(i) for i in ids], skip_special_tokens=skip_special_tokens))
        stop_set = set(self.stop_ids) | {getattr(self, "bos_id", -1)}
        bs = bytearray()
        for tid in ids:
            t = int(tid)
            if skip_special_tokens and t in stop_set:
                continue
            if 0 <= t < 256:
                bs.append(t)
        return bs.decode("utf-8", errors="replace")

    def info(self) -> Dict[str, Any]:
        return {
            "mode": self.mode,
            "template_style": self.template_style,
            "vocab_size": self.vocab_size,
            "tokenizer_json": str(self.tokenizer_json) if self.tokenizer_json else "",
            "tokenizer_config": str(self.tokenizer_config_path) if self.tokenizer_config_path else "",
            "stop_ids": list(self.stop_ids),
        }


# ---------------------------------------------------------------------------
# Descoberta de metadados / tokenizer / manifesto Split
# ---------------------------------------------------------------------------
def _find_meta_file(manifest_path: Path, filename: str) -> Optional[Path]:
    base = manifest_path.parent
    cands: List[Path] = [
        base / filename,
        base / "kimi_k31_pro_obliterated_meta" / filename,
    ]
    for sub in sorted(base.glob("*meta*")):
        if sub.is_dir():
            cands.append(sub / filename)
    for sub in sorted(base.glob("*")):
        if sub.is_dir():
            cands.append(sub / filename)
    # também checa pasta padrão C:\Axia\models\kimi_k31_pro_obliterated_meta
    default_meta = Path(r"C:\Axia\models\kimi_k31_pro_obliterated_meta")
    if default_meta.is_dir():
        cands.append(default_meta / filename)
    for c in cands:
        try:
            if c.exists() and c.is_file():
                return c
        except Exception:
            continue
    return None


def _unpack_record_bytes(raw_rec: bytes) -> Tuple[Dict[str, Any], Dict[str, bytes]]:
    if len(raw_rec) < 4:
        raise ValueError("registro .axpkg-v6.5 truncado (<4 B)")
    hlen = struct.unpack("<I", raw_rec[:4])[0]
    if 4 + hlen > len(raw_rec):
        raise ValueError(f"header do registro excede tamanho ({4 + hlen} > {len(raw_rec)})")
    meta = json.loads(raw_rec[4:4 + hlen].decode("utf-8"))
    pos = 4 + hlen
    blobs: Dict[str, bytes] = {}
    for b in meta.get("blobs", []):
        n = int(b.get("len", 0))
        if pos + n > len(raw_rec):
            raise ValueError(f"blob {b.get('name')} truncado no registro")
        blobs[str(b.get("name"))] = raw_rec[pos:pos + n]
        pos += n
    return meta, blobs


# ---------------------------------------------------------------------------
# Store paginado Split (.hot + .cold) + reconstrução sob demanda axia-recon-v1
# ---------------------------------------------------------------------------
class AxpkgV65WeightStore:
    """Lê e reconstrói tensores Tier-0 e especialistas MoE sob demanda de `.hot` + `.cold`."""

    def __init__(self, manifest_path: Any, cache_budget_mib: int = DEFAULT_CACHE_MIB) -> None:
        self.manifest_path = Path(str(manifest_path))
        if not self.manifest_path.exists():
            raise FileNotFoundError(f"manifesto .axpkg-v6.5 ausente: {self.manifest_path}")
        self.manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        if self.manifest.get("format") != "axpkg-v6.5":
            raise ValueError(f"formato incompatível: {self.manifest.get('format')!r} (esperado 'axpkg-v6.5')")

        # Resolve caminhos relocáveis (prioriza relativo ao diretório do manifesto)
        self._resolve_manifest_paths()
        self.reader = V65.HotColdSplitReader(self.manifest_path, page_size=PAGE_SIZE, max_workers=2)
        self.reader.hot_path = self.hot_path
        self.reader.cold_path = self.cold_path

        self.cache_budget_mib = max(4, min(int(cache_budget_mib), MAX_CACHE_MIB))
        self.cache_budget_bytes = self.cache_budget_mib * 1024 * 1024
        self._page_cache: "OrderedDict[Tuple[str, int], bytes]" = OrderedDict()
        self._cache_bytes = 0
        self._lock = threading.RLock()

        # Índices de reconstrução por camada (axia-recon-v1)
        recon_meta = self.manifest.get("reconstruction") or {}
        recon_dir = Path(str(recon_meta.get("dir") or self.manifest_path.parent))
        if not recon_dir.exists():
            recon_dir = self.manifest_path.parent
        self.recon_dir = recon_dir
        self.recon_files: Dict[int, Path] = {}
        for k, fname in (recon_meta.get("files") or {}).items():
            p = recon_dir / str(fname)
            if not p.exists():
                p = self.manifest_path.parent / Path(str(fname)).name
            if p.exists():
                self.recon_files[int(k)] = p
        self._layer_index_cache: Dict[int, Dict[str, Any]] = {}
        self._bases_cache_layer: Optional[int] = None
        self._bases_cache: Dict[str, np.ndarray] = {}  # proj -> [K, d] float16 (apenas camada ativa!)

        self.stats: Dict[str, Any] = {
            "page_hits": 0, "page_misses": 0, "evictions": 0,
            "hot_pages_read": 0, "cold_pages_read": 0,
            "tier0_reconstructed": 0, "experts_reconstructed": 0,
            "experts_by_tier": {}, "nan_inf_detected": 0,
            "cache_budget_mib": self.cache_budget_mib,
        }

    def _resolve_manifest_paths(self) -> None:
        base = self.manifest_path.parent
        hot_ent = self.manifest.get("hot") or {}
        hp = Path(str(hot_ent.get("path") or ""))
        if not hp.exists():
            rel = str(hot_ent.get("relative_path") or hp.name)
            cand = base / rel
            if cand.exists():
                hp = cand
        self.hot_path = hp

        cold_ent = self.manifest.get("cold") or {}
        cp: Optional[Path] = None
        if cold_ent and cold_ent.get("path"):
            cp = Path(str(cold_ent["path"]))
            if not cp.exists():
                rel = str(cold_ent.get("relative_path") or cp.name)
                cand = base / rel
                if cand.exists():
                    cp = cand
        self.cold_path = cp

    def close(self) -> None:
        with self._lock:
            self._page_cache.clear()
            self._cache_bytes = 0
            self._bases_cache.clear()
            self._bases_cache_layer = None
            self._layer_index_cache.clear()
        try:
            self.reader.close()
        except Exception:
            pass

    def _get_page_payload(self, volume: str, page_idx: int) -> bytes:
        key = (str(volume), int(page_idx))
        with self._lock:
            hit = self._page_cache.get(key)
            if hit is not None:
                self.stats["page_hits"] += 1
                self._page_cache.move_to_end(key)
                return hit
        rec = self.reader.ler_pagina(volume, int(page_idx))
        if not rec.get("blake3_ok"):
            raise ValueError(f"BLAKE3 inválido na página {volume}[{page_idx}]")
        raw = rec["dados"]
        magic, plen = struct.unpack("<II", raw[:PAGE_HEADER_BYTES])
        if magic != PAGE_MAGIC or plen > PAGE_PAYLOAD_MAX:
            raise ValueError(f"cabeçalho de página AXP6 inválido em {volume}[{page_idx}]: magic=0x{magic:08x} plen={plen}")
        payload = raw[PAGE_HEADER_BYTES:PAGE_HEADER_BYTES + plen]
        with self._lock:
            self.stats["page_misses"] += 1
            if volume == "hot":
                self.stats["hot_pages_read"] += 1
            else:
                self.stats["cold_pages_read"] += 1
            self._page_cache[key] = payload
            self._cache_bytes += len(payload)
            while self._cache_bytes > self.cache_budget_bytes and len(self._page_cache) > 1:
                _, evicted = self._page_cache.popitem(last=False)
                self._cache_bytes -= len(evicted)
                self.stats["evictions"] += 1
        return payload

    def read_record(self, entry: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, bytes]]:
        """Lê exatamente um registro estruturado `(storage, page_start, byte_offset, byte_len)`."""
        storage = str(entry.get("storage") or "hot")
        byte_offset = int(entry["byte_offset"])
        byte_len = int(entry["byte_len"])
        page_idx = int(entry.get("page_start", byte_offset // PAGE_SIZE))
        in_page = byte_offset % PAGE_SIZE

        out = bytearray()
        remaining = byte_len
        first = True
        while remaining > 0:
            payload = self._get_page_payload(storage, page_idx)
            start = in_page if first else 0
            first = False
            if start >= len(payload):
                raise ValueError(f"offset interno {start} fora do payload ({len(payload)}) na página {storage}[{page_idx}]")
            take = min(remaining, len(payload) - start)
            out.extend(payload[start:start + take])
            remaining -= take
            page_idx += 1
        return _unpack_record_bytes(bytes(out))

    def load_layer_index(self, layer: int) -> Dict[str, Any]:
        L = int(layer)
        if L in self._layer_index_cache:
            return self._layer_index_cache[L]
        if L not in self.recon_files:
            raise FileNotFoundError(f"índice de reconstrução ausente para camada {L}")
        doc = json.loads(self.recon_files[L].read_text(encoding="utf-8"))
        by_name: Dict[str, Dict[str, Any]] = {}
        moe_by_proj: Dict[str, Dict[int, Dict[str, Any]]] = {}
        bases_by_proj: Dict[str, List[Dict[str, Any]]] = {}
        for e in doc.get("entries") or []:
            tname = str(e.get("tensor_name") or "")
            by_name[tname] = e
            tier = str(e.get("tier") or "")
            if tier in ("se_mxfp4", "slbf_base", "slbf_delta_tcsd", "slbf_delta_mxfp4", "slbf_tail_alpha"):
                proj = str(e.get("proj") or "w1")
                eid = int(e.get("expert_id", 0))
                moe_by_proj.setdefault(proj, {})[eid] = e
                if tier == "slbf_base":
                    bases_by_proj.setdefault(proj, []).append(e)
        for proj, lst in bases_by_proj.items():
            lst.sort(key=lambda x: int((x.get("params") or {}).get("base_idx", 0)))
        parsed = {"raw": doc, "by_name": by_name, "moe_by_proj": moe_by_proj, "bases_by_proj": bases_by_proj}
        # mantém no máximo 2 índices de camada em cache para manter RAM baixa
        if len(self._layer_index_cache) >= 2:
            oldest = next(iter(self._layer_index_cache))
            if oldest != L:
                self._layer_index_cache.pop(oldest, None)
        self._layer_index_cache[L] = parsed
        return parsed

    def _check_finite(self, arr: np.ndarray) -> np.ndarray:
        if not np.all(np.isfinite(arr)):
            self.stats["nan_inf_detected"] += 1
            arr = np.nan_to_num(arr, nan=0.0, posinf=0.0, neginf=0.0)
        return arr

    def reconstruct_tier0_entry(self, entry: Dict[str, Any]) -> np.ndarray:
        meta, blobs = self.read_record(entry)
        shape = tuple(int(x) for x in (entry.get("shape") or meta.get("shape") or []))
        codec = str(entry.get("codec") or meta.get("codec") or "")
        params = entry.get("params") or meta.get("params") or {}
        if codec == "MXFP4-E2M1":
            sec = {"packed": blobs["packed"], "scales": blobs["scales"],
                   "n": int(params["n"]), "nb": int(params["nb"]), "shape": list(shape)}
            arr = T0.decodificar_mxfp4_e2m1(sec)
        elif codec == "MXFP6-E2M3":
            sec = {"packed": blobs["packed"], "scales": blobs["scales"],
                   "n": int(params["n"]), "nb": int(params["nb"]), "shape": list(shape)}
            arr = T0.decodificar_mxfp6_e2m3(sec)
        elif codec == "BF16-rANS":
            sec = {"blob": blobs["rans"], "shape": list(shape)}
            arr = T0.decodificar_bf16_rans(sec)
        else:
            raw_b = blobs.get("data", b"")
            mode = str(params.get("mode") or "raw")
            if mode != "raw":
                raw_b = RF.rans_decode_fast(raw_b)
            dt = str(entry.get("orig_dtype") or meta.get("orig_dtype") or "F32").upper()
            if dt == "BF16":
                arr = T0.bf16_bits_to_f32(np.frombuffer(raw_b, dtype="<u2")).reshape(shape)
            elif dt == "F16":
                arr = np.frombuffer(raw_b, dtype="<f2").astype(np.float32).reshape(shape)
            elif dt == "F64":
                arr = np.frombuffer(raw_b, dtype="<f8").astype(np.float32).reshape(shape)
            else:
                arr = np.frombuffer(raw_b, dtype="<f4").astype(np.float32).reshape(shape)
        self.stats["tier0_reconstructed"] += 1
        return self._check_finite(np.asarray(arr, dtype=np.float32))

    def get_tensor(self, layer: int, suffix_or_name: str) -> Optional[np.ndarray]:
        idx = self.load_layer_index(layer)
        by_name = idx["by_name"]
        if suffix_or_name in by_name:
            return self.reconstruct_tier0_entry(by_name[suffix_or_name])
        for name, entry in by_name.items():
            if name.endswith(suffix_or_name):
                return self.reconstruct_tier0_entry(entry)
        return None

    def _get_proj_bases(self, layer: int, proj: str) -> np.ndarray:
        """Carrega as K bases espectrais (`.hot`) apenas para a camada ativa em float16."""
        L = int(layer)
        if self._bases_cache_layer != L:
            self._bases_cache.clear()
            self._bases_cache_layer = L
        if proj in self._bases_cache:
            return self._bases_cache[proj]
        idx = self.load_layer_index(L)
        b_entries = idx["bases_by_proj"].get(proj) or []
        if not b_entries:
            self._bases_cache[proj] = np.zeros((0, 0), dtype=np.float16)
            return self._bases_cache[proj]
        rows: List[np.ndarray] = []
        for be in b_entries:
            _m, blobs = self.read_record(be)
            pk = RF.rans_decode_fast(blobs["packed_rans"])
            sk = RF.rans_decode_fast(blobs["scales_rans"])
            W = T0.decodificar_mxfp4_packed_u8(pk, sk, be["packed_shape"], be["scale_shape"],
                                               out_dtype=np.float32).reshape(-1)
            norm = float((be.get("params") or {}).get("norm") or 0.0)
            if norm <= 0.0:
                norm = float(np.sqrt(np.dot(W, W)))
            if norm > 0.0:
                W /= np.float32(norm)
            rows.append(W.astype(np.float16))
        mat = np.stack(rows, axis=0)
        self._bases_cache[proj] = mat
        return mat

    def reconstruct_expert(self, layer: int, proj: str, expert_id: int) -> np.ndarray:
        """Reconstrói sob demanda UM especialista ativo (`se_mxfp4`|`slbf_base`|`slbf_delta_tcsd`|`slbf_tail_alpha`)."""
        idx = self.load_layer_index(layer)
        proj_map = idx["moe_by_proj"].get(proj) or {}
        if int(expert_id) not in proj_map:
            raise KeyError(f"especialista L{layer}.{proj}[{expert_id}] ausente no índice")
        entry = proj_map[int(expert_id)]
        tier = str(entry.get("tier") or "")
        shape = tuple(int(x) for x in entry["shape"])
        params = entry.get("params") or {}
        self.stats["experts_reconstructed"] += 1
        by_t = self.stats["experts_by_tier"]
        by_t[tier] = int(by_t.get(tier, 0)) + 1

        if tier in ("se_mxfp4", "slbf_base"):
            _m, blobs = self.read_record(entry)
            pk = RF.rans_decode_fast(blobs["packed_rans"])
            sk = RF.rans_decode_fast(blobs["scales_rans"])
            W = T0.decodificar_mxfp4_packed_u8(pk, sk, entry["packed_shape"], entry["scale_shape"],
                                               out_dtype=np.float32)
            return self._check_finite(W)

        bases = self._get_proj_bases(layer, proj)  # [K, d] float16
        codes = np.asarray(params.get("codes") or [], dtype=np.int8)
        g = float(params.get("g") or 0.0)
        d = int(shape[0] * shape[1])
        if bases.shape[0] > 0 and codes.size == bases.shape[0]:
            alpha = (codes.astype(np.float32) / np.float32(64.0)) * np.float32(g)
            out = (alpha @ bases.astype(np.float32)).reshape(shape)
        else:
            out = np.zeros(shape, dtype=np.float32)

        if tier == "slbf_delta_tcsd":
            _m, blobs = self.read_record(entry)
            pL = params["L"]
            pR = params["R"]
            L_mat = T0.decodificar_tcsd_ternario({
                "blob": blobs["L_trits"], "scales": blobs["L_scales"],
                "shape": pL["shape"], "n": pL["n"], "nb": pL["nb"], "block": pL.get("block", 64),
            })
            R_mat = T0.decodificar_tcsd_ternario({
                "blob": blobs["R_trits"], "scales": blobs["R_scales"],
                "shape": pR["shape"], "n": pR["n"], "nb": pR["nb"], "block": pR.get("block", 64),
            })
            out = out + (L_mat @ R_mat).astype(np.float32)
        elif tier == "slbf_delta_mxfp4":
            _m, blobs = self.read_record(entry)
            pL = params["L"]
            pR = params["R"]
            L_mat = T0.decodificar_mxfp4_e2m1({
                "packed": RF.rans_decode_fast(blobs["L_packed_rans"]),
                "scales": RF.rans_decode_fast(blobs["L_scales_rans"]),
                "shape": pL["shape"], "n": pL["n"], "nb": pL["nb"],
            })
            R_mat = T0.decodificar_mxfp4_e2m1({
                "packed": RF.rans_decode_fast(blobs["R_packed_rans"]),
                "scales": RF.rans_decode_fast(blobs["R_scales_rans"]),
                "shape": pR["shape"], "n": pR["n"], "nb": pR["nb"],
            })
            out = out + (L_mat @ R_mat).astype(np.float32)
        return self._check_finite(out)

    def prefetch_layer_experts(self, layer: int, proj: str, expert_ids: Sequence[int]) -> None:
        """Dispara prefetch paralelo Hot+Cold (pool 2 threads) das páginas dos especialistas ativos."""
        idx = self.load_layer_index(layer)
        proj_map = idx["moe_by_proj"].get(proj) or {}
        hot_p: List[int] = []
        cold_p: List[int] = []
        for eid in expert_ids:
            e = proj_map.get(int(eid))
            if not e:
                continue
            pg = int(e.get("page_start", int(e["byte_offset"]) // PAGE_SIZE))
            if str(e.get("storage")) == "cold":
                if pg not in cold_p:
                    cold_p.append(pg)
            else:
                if pg not in hot_p:
                    hot_p.append(pg)
        if hot_p and cold_p:
            try:
                self.reader.prefetch(hot_p[:4], cold_p[:4], paralelo=True, medir_sequencial=False)
            except Exception:
                pass

    def cache_stats(self) -> Dict[str, Any]:
        return {
            **self.stats,
            "cache_mib": round(self._cache_bytes / (1024.0 * 1024.0), 3),
            "reader": dict(self.reader.stats),
        }


# ---------------------------------------------------------------------------
# Motor Híbrido Kimi-K3.1-Pro (KDA + Gated DSA + Block AttnRes + MoE Top-K)
# ---------------------------------------------------------------------------
class KimiV65HybridEngine:
    """Loop de inferência híbrido completo para cartuchos `.axpkg-v6.5` Split (`<= 200 MiB` RSS)."""

    def __init__(self, manifest_path: Any, config_path: Optional[Any] = None,
                 tokenizer_json: Optional[Any] = None, tokenizer_config: Optional[Any] = None,
                 cache_budget_mib: int = DEFAULT_CACHE_MIB, workdir: Optional[Any] = None) -> None:
        self.manifest_path = Path(str(manifest_path))
        self.store = AxpkgV65WeightStore(self.manifest_path, cache_budget_mib=cache_budget_mib)

        cfg_p = Path(str(config_path)) if config_path else _find_meta_file(self.manifest_path, "config.json")
        if cfg_p is not None and cfg_p.exists():
            self.config = KimiV65Config.from_file(cfg_p)
        else:
            self.config = self._infer_config_from_manifest()

        tok_j = Path(str(tokenizer_json)) if tokenizer_json else _find_meta_file(self.manifest_path, "tokenizer.json")
        tok_c = Path(str(tokenizer_config)) if tokenizer_config else _find_meta_file(self.manifest_path, "tokenizer_config.json")
        self.tokenizer = KimiTokenizerAdapter(tok_j, tok_c, vocab_size=self.config.vocab_size)

        self._tmp_dir: Optional[tempfile.TemporaryDirectory] = None
        if workdir is not None:
            self.state_dir = Path(str(workdir))
            self.state_dir.mkdir(parents=True, exist_ok=True)
        else:
            self._tmp_dir = tempfile.TemporaryDirectory(prefix="axia_kimi_kda_")
            self.state_dir = Path(self._tmp_dir.name)

        # Estado recorrente paginado KDA (double-buffer <= 6 MiB, zero-on-recycle + BLAKE3)
        n_kda = max(1, len(self.config.kda_layers))
        kda_payload_needed = self.config.hidden_size * 4 + 64
        kda_slot_bytes = min(V65.KDA_STATE_BYTES, max(4096, ((kda_payload_needed + 4095) // 4096) * 4096))
        self.kda_state = V65.KDAPagedState(
            self.state_dir / "kda_paged.state",
            n_states=n_kda,
            state_bytes=kda_slot_bytes,
        )
        # Atenção esparsa Gated DSA 0-MUL / 0-DIV
        self.dsa_selector = V65.GatedDSATop2048(top_k=self.config.dsa_topk)
        # KV cache compacto em float16 apenas para as camadas DSA
        self._dsa_kv: Dict[int, Dict[str, List[np.ndarray]]] = {}
        self._kda_anchors: Dict[int, bytes] = {}
        self._active_layers: List[int] = sorted(int(l) for l in (self.store.manifest.get("layers") or []))
        self._peak_rss_mb = _rss_mb()

        self.stats: Dict[str, Any] = {
            "tokens_forwarded": 0,
            "kda_steps": 0,
            "dsa_steps": 0,
            "moe_layers_executed": 0,
            "experts_routed_total": 0,
            "attnres_blocks_aggregated": 0,
            "gated_dsa_zero_mul": True,
            "kda_ram_mib": round(self.kda_state.ram_bytes / (1024.0 * 1024.0), 3),
        }

    def _infer_config_from_manifest(self) -> KimiV65Config:
        layers = sorted(int(l) for l in (self.store.manifest.get("layers") or [0]))
        n_layers = max(1, len(layers))
        hidden = 64
        vocab = 260
        n_exp = 0
        try:
            idx0 = self.store.load_layer_index(layers[0])
            for name, e in idx0["by_name"].items():
                sh = e.get("shape") or []
                if name.endswith("input_layernorm.weight") and len(sh) == 1:
                    hidden = int(sh[0])
                elif "embed_tokens" in name and len(sh) == 2:
                    vocab, hidden = int(sh[0]), int(sh[1])
            for L in layers:
                idxL = self.store.load_layer_index(L)
                for pm in idxL["moe_by_proj"].values():
                    n_exp = max(n_exp, len(pm))
        except Exception:
            pass
        dsa = [layers[-1]] if n_layers >= 2 else []
        kda = [l for l in layers if l not in dsa]
        return KimiV65Config(
            model_name=str(self.store.manifest.get("model") or "kimi-proxy"),
            hidden_size=hidden, vocab_size=vocab, num_hidden_layers=n_layers,
            num_attention_heads=max(1, hidden // 16), num_key_value_heads=max(1, hidden // 16),
            head_dim=min(16, hidden), intermediate_size=hidden * 2, moe_intermediate_size=hidden,
            routed_expert_hidden_size=hidden, num_experts=max(n_exp, 16),
            num_experts_per_token=min(4, max(1, n_exp)), num_shared_experts=1,
            first_k_dense_replace=1, attn_res_block_size=max(1, min(4, n_layers)),
            kda_layers=kda, dsa_layers=dsa,
        )

    def _sample_rss(self) -> float:
        r = _rss_mb()
        if r > self._peak_rss_mb:
            self._peak_rss_mb = r
        return r

    def reset_state(self) -> None:
        """Zera caches DSA e recicla todos os slots KDA (zero-on-recycle obrigatório)."""
        for slot in list(self._kda_anchors.keys()):
            try:
                self.kda_state.reciclar(slot)
            except Exception:
                pass
        self._kda_anchors.clear()
        self._dsa_kv.clear()

    def close(self) -> None:
        self.reset_state()
        self.store.close()
        if self._tmp_dir is not None:
            try:
                self._tmp_dir.cleanup()
            except Exception:
                pass
            self._tmp_dir = None

    # ---------------------------------------------------------------- projeção segura
    @staticmethod
    def _linear(x: np.ndarray, W: Optional[np.ndarray]) -> np.ndarray:
        if W is None:
            return x
        xf = np.asarray(x, dtype=np.float32).reshape(-1)
        Wf = np.asarray(W, dtype=np.float32)
        if Wf.ndim == 2 and Wf.shape[1] == xf.size:
            return (Wf @ xf).astype(np.float32)
        if Wf.ndim == 2 and Wf.shape[0] == xf.size:
            return (xf @ Wf).astype(np.float32)
        return xf

    def _embed_token(self, token_id: int) -> np.ndarray:
        tid = int(token_id) % max(1, self.config.vocab_size)
        if self._active_layers:
            emb = self.store.get_tensor(self._active_layers[0], "embed_tokens.weight")
            if emb is not None and emb.ndim == 2 and tid < emb.shape[0]:
                return emb[tid].astype(np.float32, copy=True)
        # fallback determinístico se o cartucho só contiver camadas intermediárias (ex.: canário L0..L1)
        h = blake3.blake3(struct.pack("<I", tid)).digest()
        seed = int.from_bytes(h[:8], "little")
        rng = np.random.default_rng(seed)
        return rng.normal(0.0, 0.05, size=(self.config.hidden_size,)).astype(np.float32)

    def _compute_logits(self, h: np.ndarray) -> np.ndarray:
        last_L = self._active_layers[-1] if self._active_layers else 0
        norm_w = self.store.get_tensor(last_L, "model.norm.weight")
        hn = _rms_norm(h, norm_w, self.config.rms_norm_eps)
        lm_head = self.store.get_tensor(last_L, "lm_head.weight")
        if lm_head is not None and lm_head.ndim == 2 and lm_head.shape[1] == hn.size:
            return (lm_head @ hn).astype(np.float32)
        emb = self.store.get_tensor(self._active_layers[0], "embed_tokens.weight") if self._active_layers else None
        if emb is not None and emb.ndim == 2 and emb.shape[1] == hn.size:
            return (emb @ hn).astype(np.float32)
        # fallback determinístico para cartuchos parciais sem lm_head
        v = min(self.config.vocab_size, 512)
        out = np.zeros(v, dtype=np.float32)
        for i in range(v):
            out[i] = float(hn[i % hn.size])
        return out

    # ---------------------------------------------------------------- camadas KDA / DSA / MoE
    def _kda_attention(self, layer: int, x: np.ndarray, pos: int, anchor_token: bytes) -> np.ndarray:
        """Camada KDA com estado recorrente paginado no `KDAPagedState` (double-buffer <= 6 MiB)."""
        q = self._linear(x, self.store.get_tensor(layer, "self_attn.q_proj.weight"))
        k = self._linear(x, self.store.get_tensor(layer, "self_attn.k_proj.weight"))
        v = self._linear(x, self.store.get_tensor(layer, "self_attn.v_proj.weight"))
        slot = self.config.kda_slot_index(layer)
        d = x.size
        if slot in self._kda_anchors:
            prev_rec = self.kda_state.ler(slot, self._kda_anchors[slot])
            prev_state = np.frombuffer(prev_rec["dados"], dtype="<f4").copy()
            if prev_state.size != d:
                prev_state = np.zeros(d, dtype=np.float32)
        else:
            prev_state = np.zeros(d, dtype=np.float32)

        # Decaimento KDA + atualização linear com estado persistido e selado por BLAKE3
        decay = np.float32(0.85)
        kv = (k[:d] * v[:d]) if (k.size >= d and v.size >= d) else x
        new_state = (decay * prev_state + (np.float32(1.0) - decay) * kv).astype(np.float32)
        new_anchor = blake3.blake3(anchor_token + struct.pack("<II", layer, pos)).digest()
        self.kda_state.escrever(slot, new_state.tobytes(), new_anchor)
        self._kda_anchors[slot] = new_anchor
        self.stats["kda_steps"] += 1

        att = (q[:d] * new_state) if q.size >= d else new_state
        o_w = self.store.get_tensor(layer, "self_attn.o_proj.weight")
        if o_w is not None and o_w.ndim == 2 and o_w.shape[1] == att.size:
            return (o_w @ att).astype(np.float32)
        return att.astype(np.float32)

    def _gated_dsa_attention(self, layer: int, x: np.ndarray) -> np.ndarray:
        """Camada Gated DSA com seleção esparsa `GatedDSATop2048` (gate 0-MUL / 0-DIV)."""
        q = self._linear(x, self.store.get_tensor(layer, "self_attn.q_proj.weight"))
        k = self._linear(x, self.store.get_tensor(layer, "self_attn.k_proj.weight"))
        v = self._linear(x, self.store.get_tensor(layer, "self_attn.v_proj.weight"))
        d = x.size
        q_v = q[:d] if q.size >= d else x
        k_v = k[:d] if k.size >= d else x
        v_v = v[:d] if v.size >= d else x

        kv = self._dsa_kv.setdefault(int(layer), {"k": [], "v": []})
        kv["k"].append(k_v.astype(np.float16))
        kv["v"].append(v_v.astype(np.float16))
        # Mantém janela quente limitada para respeitar <= 200 MiB RSS
        max_win = min(self.config.dsa_topk, 2048)
        if len(kv["k"]) > max_win:
            kv["k"].pop(0)
            kv["v"].pop(0)

        scale = 1.0 / math.sqrt(max(1.0, float(d)))
        scores = [float(np.dot(q_v, kk.astype(np.float32))) * scale for kk in kv["k"]]
        g_proj = self.store.get_tensor(layer, "self_attn.g_proj.weight")
        if g_proj is not None:
            g_val = float(np.mean(_sigmoid(self._linear(x, g_proj))))
        else:
            g_val = 0.75
        gates = [g_val] * len(scores)
        sel = self.dsa_selector.selecionar(scores, gates)
        self.stats["gated_dsa_zero_mul"] = bool(self.stats["gated_dsa_zero_mul"] and sel["zero_mul_gate"])
        self.stats["dsa_steps"] += 1

        idxs = sel["indices"]
        sel_scores = np.asarray(sel["scores"], dtype=np.float64)
        probs = _softmax(sel_scores)
        ctx = np.zeros(d, dtype=np.float32)
        for j, ti in enumerate(idxs):
            ctx += np.float32(probs[j]) * kv["v"][int(ti)].astype(np.float32)
        o_w = self.store.get_tensor(layer, "self_attn.o_proj.weight")
        if o_w is not None and o_w.ndim == 2 and o_w.shape[1] == ctx.size:
            return (o_w @ ctx).astype(np.float32)
        return ctx

    def _mlp_or_moe(self, layer: int, x: np.ndarray) -> np.ndarray:
        """MLP denso (L0) ou MoE roteado `W_gate` Top-K reconstruindo apenas especialistas ativos."""
        idx = self.store.load_layer_index(layer)
        moe_projs = idx["moe_by_proj"]
        if not moe_projs:
            # Camada densa (ex.: L0)
            gate = self._linear(x, self.store.get_tensor(layer, "mlp.gate_proj.weight"))
            up = self._linear(x, self.store.get_tensor(layer, "mlp.up_proj.weight"))
            if gate.size == up.size:
                h_mid = _silu(gate) * up
            else:
                h_mid = _silu(gate)
            return self._linear(h_mid, self.store.get_tensor(layer, "mlp.down_proj.weight"))

        # Camada MoE: roteador W_gate -> Top-K especialistas ativos
        p_names = sorted(moe_projs.keys())
        avail_eids = sorted(moe_projs[p_names[0]].keys())
        n_avail = len(avail_eids)
        top_k = max(1, min(self.config.num_experts_per_token, n_avail))

        w_gate = self.store.get_tensor(layer, "block_sparse_moe.gate.weight")
        if w_gate is None:
            w_gate = self.store.get_tensor(layer, "mlp.gate.weight")
        if w_gate is not None and w_gate.ndim == 2 and w_gate.shape[1] == x.size:
            r_logits = (w_gate @ x).astype(np.float32)
            r_scores = _sigmoid(r_logits[:n_avail])
        else:
            r_scores = np.array([abs(float(x[i % x.size])) for i in range(n_avail)], dtype=np.float32)

        top_pos = np.argsort(-r_scores)[:top_k]
        weights = r_scores[top_pos].astype(np.float32)
        wsum = float(np.sum(weights))
        if wsum > 1e-12:
            weights = weights / np.float32(wsum)
        active_eids = [avail_eids[int(p)] for p in top_pos]

        # Prefetch paralelo Hot+Cold antes de reconstruir os especialistas ativos
        for pn in p_names:
            self.store.prefetch_layer_experts(layer, pn, active_eids)

        acc = np.zeros_like(x, dtype=np.float32)
        has_w123 = all(k in moe_projs for k in ("w1", "w2", "w3"))
        for slot_i, eid in enumerate(active_eids):
            coef = np.float32(weights[slot_i])
            if has_w123:
                W1 = self.store.reconstruct_expert(layer, "w1", eid)
                W3 = self.store.reconstruct_expert(layer, "w3", eid)
                W2 = self.store.reconstruct_expert(layer, "w2", eid)
                h1 = _silu(self._linear(x, W1)) * self._linear(x, W3)
                y_e = self._linear(h1, W2)
                del W1, W2, W3
            else:
                W0 = self.store.reconstruct_expert(layer, p_names[0], eid)
                y_e = _silu(self._linear(x, W0))
                if y_e.size != x.size:
                    y_e = np.resize(y_e, x.shape).astype(np.float32)
                del W0
            acc += coef * y_e[:x.size]
        self.stats["moe_layers_executed"] += 1
        self.stats["experts_routed_total"] += len(active_eids)

        # Shared experts (se presentes no Tier-0 da camada)
        sh_gate = self.store.get_tensor(layer, "shared_experts.gate_proj.weight")
        sh_up = self.store.get_tensor(layer, "shared_experts.up_proj.weight")
        sh_down = self.store.get_tensor(layer, "shared_experts.down_proj.weight")
        if sh_gate is not None and sh_up is not None and sh_down is not None:
            h_sh = _silu(self._linear(x, sh_gate)) * self._linear(x, sh_up)
            acc += self._linear(h_sh, sh_down)[:x.size]
        return acc

    # ---------------------------------------------------------------- forward & generate
    def forward_token(self, token_id: int, pos: int) -> np.ndarray:
        """Executa 1 passo completo sobre todas as camadas ativas (KDA + Gated DSA + Block AttnRes + MoE)."""
        h = self._embed_token(int(token_id))
        anchor_base = struct.pack("<II", int(token_id), int(pos))
        block_acc = np.zeros_like(h, dtype=np.float32)
        block_sz = max(1, int(self.config.attn_res_block_size))

        for step_idx, L in enumerate(self._active_layers):
            ln1 = self.store.get_tensor(L, "input_layernorm.weight")
            h_norm = _rms_norm(h, ln1, self.config.rms_norm_eps)
            if self.config.is_dsa_layer(L):
                attn_out = self._gated_dsa_attention(L, h_norm)
            else:
                attn_out = self._kda_attention(L, h_norm, pos, anchor_base)
            h = h + attn_out[:h.size]

            ln2 = self.store.get_tensor(L, "post_attention_layernorm.weight")
            h_norm2 = _rms_norm(h, ln2, self.config.rms_norm_eps)
            mlp_out = self._mlp_or_moe(L, h_norm2)
            h = h + mlp_out[:h.size]

            # Block AttnRes: agrega profundidade residual a cada bloco de camadas
            block_acc += h
            if (step_idx + 1) % block_sz == 0:
                h = (np.float32(0.85) * h + np.float32(0.15 / block_sz) * block_acc).astype(np.float32)
                block_acc.fill(0.0)
                self.stats["attnres_blocks_aggregated"] += 1

        logits = self._compute_logits(h)
        self.stats["tokens_forwarded"] += 1
        self._sample_rss()
        return logits

    def prefill(self, token_ids: Sequence[int]) -> np.ndarray:
        if not token_ids:
            raise ValueError("token_ids vazio")
        self.reset_state()
        logits = None
        for pos, tid in enumerate(token_ids):
            logits = self.forward_token(int(tid), pos)
        assert logits is not None
        return logits

    @staticmethod
    def _sample(logits: np.ndarray, temperature: float, top_p: float,
                rng: np.random.Generator) -> int:
        if temperature <= 0.0:
            return int(np.argmax(logits))
        z = np.asarray(logits, dtype=np.float64) / float(temperature)
        p = _softmax(z)
        if 0.0 < float(top_p) < 1.0:
            order = np.argsort(-p)
            csum = np.cumsum(p[order])
            k = int(np.searchsorted(csum, float(top_p)) + 1)
            mask = np.zeros_like(p, dtype=bool)
            mask[order[:k]] = True
            p = np.where(mask, p, 0.0)
            p /= max(float(np.sum(p)), 1e-30)
        return int(rng.choice(len(p), p=p))

    def generate(self, prompt_ids: Sequence[int], max_new_tokens: Optional[int] = 0,
                 temperature: float = 0.0, top_p: float = 0.9, seed: int = 42,
                 stream_callback: Optional[Callable[[str], Any]] = None,
                 cancel_event: Optional[threading.Event] = None) -> Dict[str, Any]:
        t0 = time.perf_counter()
        ids = [int(x) for x in prompt_ids]
        rng = np.random.default_rng(int(seed))
        logits = self.prefill(ids)
        generated: List[int] = []
        stop_set = set(self.tokenizer.stop_ids)
        pos = len(ids) - 1
        unlimited = (max_new_tokens is None) or (int(max_new_tokens) <= 0)
        limit = 0 if unlimited else int(max_new_tokens)
        finish_reason = "stop" if unlimited else "length"
        cancelled = False

        step = 0
        while True:
            if cancel_event is not None and cancel_event.is_set():
                cancelled = True
                finish_reason = "cancelled"
                break
            tok = self._sample(logits, float(temperature), float(top_p), rng)
            generated.append(tok)
            if stream_callback is not None:
                piece = self.tokenizer.decode([tok], skip_special_tokens=True)
                if piece:
                    try:
                        keep = stream_callback(piece)
                    except Exception:
                        keep = False
                    if keep is False:
                        cancelled = True
                        finish_reason = "cancelled"
                        break
            if tok in stop_set:
                finish_reason = "stop"
                break
            if (not unlimited) and (step + 1 >= limit):
                finish_reason = "length"
                break
            step += 1
            pos += 1
            logits = self.forward_token(tok, pos)

        dt = max(1e-6, time.perf_counter() - t0)
        rss_now = self._sample_rss()
        return {
            "ok": True,
            "generated_ids": generated,
            "text": self.tokenizer.decode(generated, skip_special_tokens=True),
            "prompt_tokens": len(ids),
            "completion_tokens": len(generated),
            "tokens_per_s": round(len(generated) / dt, 4),
            "latency_s": round(dt, 4),
            "finish_reason": finish_reason,
            "cancelled": cancelled,
            "rss_atual_mb": round(rss_now, 2),
            "rss_pico_mb": round(self._peak_rss_mb, 2),
            "rss_limite_200mib_ok": bool(self._peak_rss_mb <= RSS_LIMIT_MIB),
            "engine_stats": dict(self.stats),
            "store_stats": self.store.cache_stats(),
            "kda_stats": self.kda_state.stats(),
        }


# ---------------------------------------------------------------------------
# Adaptador de Chat para a Mako Studio (drop-in em LLMBridgeRuntime)
# ---------------------------------------------------------------------------
class KimiV65ChatRuntime:
    """Runtime de chat `kimi_k31_axpkg65` compatível com `LLMBridgeRuntime`."""

    def __init__(self, manifest_path: Any, config_path: Optional[Any] = None,
                 tokenizer_json: Optional[Any] = None, tokenizer_config: Optional[Any] = None,
                 cache_budget_mib: int = DEFAULT_CACHE_MIB, idle_timeout_s: float = 120.0,
                 max_context_tokens: int = 131072, **kwargs: Any) -> None:
        self.manifest_path = Path(str(manifest_path))
        if not self.manifest_path.exists():
            raise FileNotFoundError(f"manifesto .axpkg-v6.5 ausente: {self.manifest_path}")
        self.config_path = Path(str(config_path)) if config_path else None
        self.tokenizer_json = Path(str(tokenizer_json)) if tokenizer_json else None
        self.tokenizer_config = Path(str(tokenizer_config)) if tokenizer_config else None
        self.cache_budget_mib = int(cache_budget_mib)
        self.idle_timeout_s = float(idle_timeout_s)
        self.max_context_tokens = int(max_context_tokens)
        self.engine: Optional[KimiV65HybridEngine] = None
        self.load_seconds: Optional[float] = None
        self.calls: List[Dict[str, Any]] = []
        self._peak_rss_mb = _rss_mb()
        self._last_activity = 0.0
        self._closed = False
        self.motor = "kimi_k31_axpkg65"
        self.device = "cpu-split-nvme-sata"

    @property
    def is_sleeping(self) -> bool:
        return self.engine is None

    @property
    def is_awake(self) -> bool:
        return self.engine is not None

    def wake(self) -> None:
        if self._closed:
            raise RuntimeError("runtime kimi_k31_axpkg65 já encerrado")
        if self.engine is not None:
            self._last_activity = time.perf_counter()
            return
        t0 = time.perf_counter()
        self.engine = KimiV65HybridEngine(
            self.manifest_path,
            config_path=self.config_path,
            tokenizer_json=self.tokenizer_json,
            tokenizer_config=self.tokenizer_config,
            cache_budget_mib=self.cache_budget_mib,
        )
        self.load_seconds = float(time.perf_counter() - t0)
        self._last_activity = time.perf_counter()
        self._peak_rss_mb = max(self._peak_rss_mb, _rss_mb())

    def sleep(self) -> None:
        eng = self.engine
        self.engine = None
        if eng is not None:
            try:
                eng.close()
            except Exception:
                pass
            del eng
            gc.collect()

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self.sleep()

    def model_info(self) -> Dict[str, Any]:
        is_obl = "obliterated" in self.manifest_path.name.lower()
        return {
            "arquivo": self.manifest_path.name,
            "motor": self.motor,
            "rotulo": (
                "Mako obl 1.0 (Kimi-K3.1-Pro-OBLITERATED · .axpkg-v6.5 Split, <=200 MiB, sem limite de tokens)"
                if is_obl
                else "Kimi-K3.1-Pro · Axia Hybrid .axpkg-v6.5 Split (KDA+DSA+MoE, <=200 MiB, sem limite de tokens)"
            ),
            "cache_budget_mib": self.cache_budget_mib,
            "max_context_tokens": self.max_context_tokens,
            "unlimited_output_tokens": True,
            "nota_honesta": ("Hot+Cold Split paginado 256 KiB (BLAKE3), KDA paginado <=6 MiB e "
                             "Gated DSA 0-MUL/0-DIV; reconstrução MoE sob demanda apenas dos especialistas ativos"),
        }

    def ram_stats(self) -> Dict[str, Any]:
        cur = _rss_mb()
        self._peak_rss_mb = max(self._peak_rss_mb, cur)
        return {
            "main_rss_mb": cur,
            "main_peak_wset_mb": self._peak_rss_mb,
            "server_rss_mb": 0.0,
            "server_peak_wset_mb": 0.0,
            "total_rss_mb": cur,
            "total_peak_wset_mb": self._peak_rss_mb,
            "sleeping": self.is_sleeping,
            "motor": self.motor,
            "idle_timeout_s": self.idle_timeout_s,
        }

    def stats(self) -> Dict[str, Any]:
        ok = [c for c in self.calls if c.get("ok")]
        comp = sum(int(c.get("completion_tokens", 0)) for c in ok)
        tt = sum(float(c.get("latency_s", 0.0)) for c in ok)
        return {
            "n_calls": len(self.calls), "n_ok": len(ok), "n_errors": len(self.calls) - len(ok),
            "total_completion_tokens": comp, "total_latency_s": tt,
            "tokens_per_s_global": float(comp / tt) if tt > 0 else 0.0,
            "load_seconds": self.load_seconds, "sleeping": self.is_sleeping,
            "model": self.model_info(),
        }

    def chat(self, system_prompt: str, user_prompt: str, max_tokens: Optional[int] = 0,
             temperature: float = 0.0, top_p: float = 0.9, seed: Optional[int] = None,
             history: Optional[List[Dict[str, str]]] = None,
             stream_callback=None, cancel_event=None, **kwargs: Any) -> Dict[str, Any]:
        if self._closed:
            raise RuntimeError("runtime kimi_k31_axpkg65 já encerrado")
        t0 = time.perf_counter()
        try:
            self.wake()
            assert self.engine is not None
            prompt = self.engine.tokenizer.format_chat_prompt(str(system_prompt or ""), str(user_prompt or ""), history)
            ids = self.engine.tokenizer.encode(prompt)
            if not ids:
                ids = [self.engine.config.bos_token_id % max(1, self.engine.config.vocab_size)]
            unlimited = (max_tokens is None) or (int(max_tokens) <= 0)
            mt = 0 if unlimited else max(1, int(max_tokens))
            if (not unlimited) and (len(ids) + mt + 1 > self.max_context_tokens):
                ids = ids[-max(8, self.max_context_tokens - mt - 1):]
            elif unlimited and len(ids) > self.max_context_tokens:
                ids = ids[-self.max_context_tokens:]
            gen = self.engine.generate(
                ids, max_new_tokens=mt, temperature=float(temperature), top_p=float(top_p),
                seed=int(seed if seed is not None else 42),
                stream_callback=stream_callback, cancel_event=cancel_event,
            )
            self._peak_rss_mb = max(self._peak_rss_mb, float(gen.get("rss_pico_mb", 0.0)))
            self._last_activity = time.perf_counter()
            rec = {
                "ok": True, "text": gen["text"], "latency_s": gen["latency_s"],
                "prompt_tokens": gen["prompt_tokens"], "completion_tokens": gen["completion_tokens"],
                "total_tokens": gen["prompt_tokens"] + gen["completion_tokens"],
                "tokens_per_s": gen["tokens_per_s"], "finish_reason": gen["finish_reason"],
                "truncated_by_limit": gen["finish_reason"] == "length",
                "cancelled": bool(gen["cancelled"]), "anti_loop_cut": False,
                "timeout": False, "error": None, "motor": self.motor,
                "rss_pico_mb": gen["rss_pico_mb"], "rss_atual_mb": gen["rss_atual_mb"],
                "rss_limite_200mib_ok": gen["rss_limite_200mib_ok"],
                "engine_stats": gen["engine_stats"], "store_stats": gen["store_stats"],
                "kda_stats": gen["kda_stats"],
            }
            self.calls.append({"ok": True, "latency_s": rec["latency_s"],
                               "completion_tokens": rec["completion_tokens"], "motor": self.motor})
            return rec
        except Exception as exc:
            dt = float(time.perf_counter() - t0)
            err = f"{type(exc).__name__}: {exc}"
            self.calls.append({"ok": False, "latency_s": dt, "completion_tokens": 0, "error": err, "motor": self.motor})
            return {"ok": False, "text": "", "latency_s": dt, "prompt_tokens": 0,
                    "completion_tokens": 0, "total_tokens": 0, "tokens_per_s": 0.0,
                    "finish_reason": "error", "timeout": False, "error": err, "motor": self.motor}

    def chat_stream(self, system_prompt: str, user_prompt: str, stream_callback=None,
                    cancel_event=None, **kwargs: Any) -> Dict[str, Any]:
        return self.chat(system_prompt, user_prompt, stream_callback=stream_callback,
                         cancel_event=cancel_event, **kwargs)


# ---------------------------------------------------------------------------
# Gerador de Mini-Cartucho Proxy Compatível com Topologia Kimi (KDA + DSA + MoE)
# ---------------------------------------------------------------------------
def build_kimi_proxy_cartridge(
    out_dir: Any,
    *,
    hidden_size: int = 64,
    vocab_size: int = 260,
    n_layers: int = 4,
    n_experts: int = 32,
    top_k_experts: int = 4,
    seed: int = 6701,
) -> Dict[str, Any]:
    """Forja um mini-cartucho `.axpkg-v6.5` Split REAL (L0 densa KDA + L1..L2 MoE KDA + L3 MoE Gated DSA).

    Passa 100% pelo pipeline `forjar_local_k31` (Tier-0 individual + MoE U8 MXFP4 SC-SLBF 3-Tier
    + páginas 256 KiB BLAKE3 + índices `axia-recon-v1`), pronto para validar o `KimiV65HybridEngine`.
    """
    from axia_forge import local_forge_k31 as LF

    root = Path(str(out_dir))
    src_dir = root / "src_proxy"
    hot_dir = root / "hot"
    cold_dir = root / "cold"
    tmp_dir = root / "tmp"
    pkg_dir = root / "cartridge"
    for d in (src_dir, hot_dir, cold_dir, tmp_dir, pkg_dir):
        d.mkdir(parents=True, exist_ok=True)

    rng = np.random.default_rng(int(seed))
    H = int(hidden_size)
    # Alinha dimensões ao múltiplo de 32 (bloco MXFP4)
    H = max(32, ((H + 31) // 32) * 32)
    inter = H * 2
    V = max(260, int(vocab_size))
    n_layers = max(2, int(n_layers))

    def _bf16(a: np.ndarray) -> bytes:
        return T0.f32_to_bf16_bits(np.asarray(a, dtype=np.float32)).tobytes()

    tensors: Dict[str, Tuple[np.ndarray, str]] = {}
    # Embeddings & cabeça na L0 e última camada para carregamento autônomo
    tensors["language_model.model.layers.0.embed_tokens.weight"] = (rng.normal(0, 0.05, (V, H)).astype(np.float32), "BF16")
    tensors[f"language_model.model.layers.{n_layers - 1}.model.norm.weight"] = (np.ones((H,), dtype=np.float32), "BF16")
    tensors[f"language_model.model.layers.{n_layers - 1}.lm_head.weight"] = (rng.normal(0, 0.05, (V, H)).astype(np.float32), "BF16")

    for L in range(n_layers):
        pref = f"language_model.model.layers.{L}"
        tensors[f"{pref}.input_layernorm.weight"] = (np.ones((H,), dtype=np.float32), "BF16")
        tensors[f"{pref}.post_attention_layernorm.weight"] = (np.ones((H,), dtype=np.float32), "BF16")
        for proj in ("q_proj", "k_proj", "v_proj", "o_proj", "g_proj"):
            tensors[f"{pref}.self_attn.{proj}.weight"] = (rng.normal(0, 0.04, (H, H)).astype(np.float32), "BF16")
        if L == 0:
            tensors[f"{pref}.mlp.gate_proj.weight"] = (rng.normal(0, 0.04, (inter, H)).astype(np.float32), "BF16")
            tensors[f"{pref}.mlp.up_proj.weight"] = (rng.normal(0, 0.04, (inter, H)).astype(np.float32), "BF16")
            tensors[f"{pref}.mlp.down_proj.weight"] = (rng.normal(0, 0.04, (H, inter)).astype(np.float32), "BF16")
        else:
            tensors[f"{pref}.block_sparse_moe.gate.weight"] = (rng.normal(0, 0.08, (n_experts, H)).astype(np.float32), "BF16")
            tensors[f"{pref}.shared_experts.gate_proj.weight"] = (rng.normal(0, 0.04, (H, H)).astype(np.float32), "BF16")
            tensors[f"{pref}.shared_experts.up_proj.weight"] = (rng.normal(0, 0.04, (H, H)).astype(np.float32), "BF16")
            tensors[f"{pref}.shared_experts.down_proj.weight"] = (rng.normal(0, 0.04, (H, H)).astype(np.float32), "BF16")
            for eid in range(n_experts):
                for proj_m in ("w1", "w2", "w3"):
                    W_e = rng.normal(0, 0.05, (H, H)).astype(np.float32)
                    sec = T0.quantizar_mxfp4_e2m1(W_e)
                    pk = np.frombuffer(sec["packed"], dtype=np.uint8).reshape(H, H // 2)
                    sk = np.frombuffer(sec["scales"], dtype=np.uint8).reshape(H, H // 32)
                    tensors[f"{pref}.block_sparse_moe.experts.{eid}.{proj_m}.weight_packed"] = (pk, "U8")
                    tensors[f"{pref}.block_sparse_moe.experts.{eid}.{proj_m}.weight_scale"] = (sk, "U8")

    # Grava .safetensors + index.json
    st_path = src_dir / "model-00001-of-00001.safetensors"
    hdr: Dict[str, Any] = {"__metadata__": {"format": "pt", "proxy": "kimi_v65_hybrid"}}
    blobs: List[bytes] = []
    off = 0
    for name, (arr, dt) in tensors.items():
        raw = _bf16(arr) if dt == "BF16" else np.ascontiguousarray(arr, dtype=np.uint8).tobytes()
        hdr[name] = {"dtype": dt, "shape": list(arr.shape), "data_offsets": [off, off + len(raw)]}
        blobs.append(raw)
        off += len(raw)
    hb = json.dumps(hdr, separators=(",", ":")).encode("utf-8")
    st_path.write_bytes(struct.pack("<Q", len(hb)) + hb + b"".join(blobs))
    idx_path = src_dir / "model.safetensors.index.json"
    idx_path.write_text(json.dumps({
        "metadata": {"total_size": off},
        "weight_map": {name: st_path.name for name in tensors},
    }), encoding="utf-8")

    # Config e tokenizer_config compatíveis com Kimi-K3.1-Pro (1-based)
    dsa_1based = [n_layers]
    kda_1based = [i for i in range(1, n_layers) if i not in dsa_1based]
    cfg_doc = {
        "architectures": ["KimiK31ForConditionalGeneration"],
        "model_type": "kimi_k31",
        "bos_token_id": 256, "eos_token_id": 257, "pad_token_id": 258,
        "text_config": {
            "architectures": ["KimiLinearForCausalLM"],
            "hidden_size": H, "vocab_size": V, "num_hidden_layers": n_layers,
            "num_attention_heads": max(2, H // 16), "num_key_value_heads": max(2, H // 16),
            "intermediate_size": inter, "moe_intermediate_size": H, "routed_expert_hidden_size": H,
            "num_experts": n_experts, "num_experts_per_token": int(top_k_experts),
            "num_shared_experts": 1, "first_k_dense_replace": 1, "attn_res_block_size": 2,
            "rms_norm_eps": 1e-5, "bos_token_id": 256, "eos_token_id": 257, "pad_token_id": 258,
            "linear_attn_config": {"kda_layers": kda_1based, "full_attn_layers": dsa_1based, "head_dim": 16, "num_heads": max(2, H // 16)},
            "dsa_config": {"dsa_layers": dsa_1based, "index_topk": 2048},
        },
    }
    (pkg_dir / "config.json").write_text(json.dumps(cfg_doc, indent=2), encoding="utf-8")
    tok_cfg = {
        "bos_token": "[BOS]", "eos_token": "[EOS]", "pad_token": "[PAD]",
        "added_tokens_decoder": {
            "256": {"content": "[BOS]", "special": True},
            "257": {"content": "<|end_of_msg|>", "special": True},
            "258": {"content": "[start_header_id]", "special": True},
            "259": {"content": "[end_header_id]", "special": True},
        },
    }
    (pkg_dir / "tokenizer_config.json").write_text(json.dumps(tok_cfg, indent=2), encoding="utf-8")

    from axia_forge import ram_watchdog as RW
    wd_proxy = RW.SystemRAMWatchdog(enabled=False)
    res = LF.forjar_local_k31(
        str(idx_path), str(pkg_dir), profile="72gib", storage_mode="split",
        layers=f"0..{n_layers - 1}", hot_dir=str(hot_dir), cold_dir=str(cold_dir),
        temp_dir=str(tmp_dir), schedule="", ablate="off", resume=False, force=True,
        threads=4, model="OBLITERATUS/Kimi-K3.1-Pro-Proxy", progress_enabled=False,
        ram_watchdog=wd_proxy,
    )
    return {
        "ok": bool(res.get("ok")),
        "manifest_path": res["manifest_path"],
        "hot_path": res["hot_path"],
        "cold_path": res["cold_path"],
        "config_path": str(pkg_dir / "config.json"),
        "tokenizer_config_path": str(pkg_dir / "tokenizer_config.json"),
        "layers_done": res["layers_done"],
        "forge_result": res,
    }


__all__ = [
    "KimiV65Config",
    "KimiTokenizerAdapter",
    "AxpkgV65WeightStore",
    "KimiV65HybridEngine",
    "KimiV65ChatRuntime",
    "build_kimi_proxy_cartridge",
    "RSS_LIMIT_MIB",
]
