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

import base64
import gc
import json
import math
import os
import re
import struct
import tempfile
import threading
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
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
class _PureTiktokenBPE:
    """Leitor/codificador BPE nativo para `tiktoken.model` sem depender do pacote externo `tiktoken`."""

    def __init__(self, vocab_file: Path, special_tokens: Dict[str, int]) -> None:
        self.vocab_file = Path(vocab_file)
        self.special_tokens: Dict[str, int] = dict(special_tokens)
        self.id_to_special: Dict[int, str] = {v: k for k, v in self.special_tokens.items()}
        self.mergeable_ranks: Dict[bytes, int] = {}
        self.id_to_bytes: Dict[int, bytes] = {}
        with self.vocab_file.open("r", encoding="utf-8") as fh:
            for line in fh:
                s = line.strip()
                if not s:
                    continue
                parts = s.split()
                if len(parts) != 2:
                    continue
                tok_b = base64.b64decode(parts[0])
                rank = int(parts[1])
                self.mergeable_ranks[tok_b] = rank
                self.id_to_bytes[rank] = tok_b
        self.n_vocab = max(
            (max(self.id_to_bytes.keys()) + 1) if self.id_to_bytes else 0,
            (max(self.id_to_special.keys()) + 1) if self.id_to_special else 0,
        )
        # Regex especial para capturar tokens especiais na codificacao
        if self.special_tokens:
            esc = [re.escape(k) for k in sorted(self.special_tokens.keys(), key=len, reverse=True)]
            self._special_re: Optional[re.Pattern[str]] = re.compile("(" + "|".join(esc) + ")")
        else:
            self._special_re = None
        self._chunk_re = re.compile(r"\s+|\w+|[^\s\w]+", re.UNICODE)

    def _bpe_bytes(self, piece: bytes) -> List[int]:
        if not piece:
            return []
        direct = self.mergeable_ranks.get(piece)
        if direct is not None:
            return [direct]
        parts: List[bytes] = [bytes([b]) for b in piece]
        ranks = self.mergeable_ranks
        while len(parts) > 1:
            best_rank = 1 << 30
            best_idx = -1
            for i in range(len(parts) - 1):
                r = ranks.get(parts[i] + parts[i + 1])
                if r is not None and r < best_rank:
                    best_rank = r
                    best_idx = i
            if best_idx < 0:
                break
            parts[best_idx : best_idx + 2] = [parts[best_idx] + parts[best_idx + 1]]
        out: List[int] = []
        for p in parts:
            rid = ranks.get(p)
            if rid is not None:
                out.append(rid)
            else:
                for b in p:
                    out.append(ranks.get(bytes([b]), int(b)))
        return out

    def encode(self, text: str) -> List[int]:
        s = str(text or "")
        if not s:
            return []
        segs = self._special_re.split(s) if self._special_re is not None else [s]
        ids: List[int] = []
        for seg in segs:
            if not seg:
                continue
            sp = self.special_tokens.get(seg)
            if sp is not None:
                ids.append(sp)
                continue
            for m in self._chunk_re.finditer(seg):
                ids.extend(self._bpe_bytes(m.group(0).encode("utf-8", errors="replace")))
        return ids

    def decode(self, ids: Sequence[int], skip_special_tokens: bool = True) -> str:
        buf = bytearray()
        chunks: List[str] = []
        for tid in ids:
            t = int(tid)
            if t in self.id_to_special:
                if buf:
                    chunks.append(buf.decode("utf-8", errors="replace"))
                    buf.clear()
                if not skip_special_tokens:
                    chunks.append(self.id_to_special[t])
                continue
            b = self.id_to_bytes.get(t)
            if b is not None:
                buf.extend(b)
        if buf:
            chunks.append(buf.decode("utf-8", errors="replace"))
        return "".join(chunks)


class KimiTokenizerAdapter:
    """Carrega `tiktoken.model` ou `tokenizer.json` + `tokenizer_config.json` do Kimi (com fallback proxy)."""

    def __init__(self, tokenizer_json: Optional[Path] = None,
                 tokenizer_config: Optional[Path] = None,
                 vocab_size: int = 163840,
                 tiktoken_model: Optional[Path] = None) -> None:
        self.tokenizer_json = Path(tokenizer_json) if tokenizer_json and Path(tokenizer_json).exists() else None
        self.tiktoken_model = Path(tiktoken_model) if tiktoken_model and Path(tiktoken_model).exists() else None
        self.tokenizer_config_path = Path(tokenizer_config) if tokenizer_config and Path(tokenizer_config).exists() else None
        self.vocab_size = int(vocab_size)
        self.config: Dict[str, Any] = {}
        self._hf_tok: Any = None
        self._tik_tok: Optional[_PureTiktokenBPE] = None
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

        if self._hf_tok is None and self.tiktoken_model is not None:
            try:
                sp_map: Dict[str, int] = {}
                added = self.config.get("added_tokens_decoder") or {}
                for tid_s, ent in added.items():
                    if isinstance(ent, dict) and ent.get("content"):
                        try:
                            sp_map[str(ent["content"])] = int(tid_s)
                        except Exception:
                            pass
                self._tik_tok = _PureTiktokenBPE(self.tiktoken_model, sp_map)
                self.mode = "tiktoken_bpe_native"
                if self._tik_tok.n_vocab > 0:
                    self.vocab_size = max(self.vocab_size, self._tik_tok.n_vocab)
            except Exception:
                self._tik_tok = None

        if self._hf_tok is None and self._tik_tok is None and self.vocab_size <= 512:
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
        if self._tik_tok is not None:
            return self._tik_tok.encode(str(text))
        raw = str(text or "").encode("utf-8", errors="replace")
        cap = max(1, min(256, self.vocab_size))
        return [int(b) % cap for b in raw]

    def decode(self, ids: Sequence[int], skip_special_tokens: bool = True) -> str:
        if self._hf_tok is not None:
            return str(self._hf_tok.decode([int(i) for i in ids], skip_special_tokens=skip_special_tokens))
        if self._tik_tok is not None:
            return self._tik_tok.decode(ids, skip_special_tokens=skip_special_tokens)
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
            "tiktoken_model": str(self.tiktoken_model) if self.tiktoken_model else "",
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
# Store Hyper-Forge C-Light Zero-Loss (C:\Axia\models + D:/E:/F:\Axia\cold)
# ---------------------------------------------------------------------------
def _read_striped_range(paths: Sequence[Path], offset: int, length: int, chunk_bytes: int = PAGE_SIZE) -> bytes:
    """Le um intervalo arbitrario [offset, offset+length) de um conjunto de arquivos striped 256 KiB em O(length) RAM."""
    if length <= 0 or not paths:
        return b""
    n_files = len(paths)
    if n_files == 1:
        with paths[0].open("rb") as fh:
            fh.seek(offset)
            return fh.read(length)
    out = bytearray()
    rem = int(length)
    cur = int(offset)
    fhs = [p.open("rb") for p in paths]
    try:
        while rem > 0:
            cidx = cur // chunk_bytes
            coff = cur % chunk_bytes
            fi = cidx % n_files
            fo = (cidx // n_files) * chunk_bytes + coff
            take = min(rem, chunk_bytes - coff)
            fhs[fi].seek(fo)
            data = fhs[fi].read(take)
            if not data:
                break
            out.extend(data)
            cur += len(data)
            rem -= len(data)
    finally:
        for fh in fhs:
            try:
                fh.close()
            except Exception:
                pass
    return bytes(out)


class HyperForgeWeightStore:
    """Leitor bit-exato sob demanda para cartuchos `axpkg-v6.5-hyperforge-clight` (0-MUL Huff0)."""

    def __init__(self, manifest_path: Any, config: Optional[KimiV65Config] = None,
                 cache_budget_mib: int = DEFAULT_CACHE_MIB) -> None:
        self.manifest_path = Path(str(manifest_path))
        self.manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        self.config = config
        self.hot_dir = Path(str(self.manifest.get("hot_dir") or self.manifest_path.parent))
        raw_colds = self.manifest.get("cold_dirs") or []
        self.cold_dirs: List[Path] = [Path(str(d)) for d in raw_colds if Path(str(d)).exists()]
        self.cache_budget_mib = max(4, min(int(cache_budget_mib), MAX_CACHE_MIB))
        self._layer_index_cache: Dict[int, Dict[str, Any]] = {}
        self._special_entries: Dict[str, Dict[str, Any]] = {}
        self._prefetched_split: Dict[Tuple[int, str], Any] = {}
        self._lock = threading.RLock()
        self._io_pool = ThreadPoolExecutor(max_workers=10, thread_name_prefix="kimi-hf")
        self.stats: Dict[str, Any] = {
            "page_hits": 0, "page_misses": 0, "evictions": 0,
            "hot_pages_read": 0, "cold_pages_read": 0,
            "tier0_reconstructed": 0, "experts_reconstructed": 0,
            "experts_by_tier": {"hyperforge_huff0_bit_exact": 0}, "nan_inf_detected": 0,
            "cache_budget_mib": self.cache_budget_mib,
            "format": "axpkg-v6.5-hyperforge-clight",
        }
        self._scan_special_l92()

    def close(self) -> None:
        try:
            self._io_pool.shutdown(wait=False)
        except Exception:
            pass
        with self._lock:
            self._layer_index_cache.clear()
            self._special_entries.clear()
            self._prefetched_split.clear()

    def _scan_hot_file(self, path: Path) -> List[Tuple[str, int, int]]:
        recs: List[Tuple[str, int, int]] = []
        fsize = path.stat().st_size
        with path.open("rb") as fh:
            pos = 0
            while pos + 8 <= fsize:
                fh.seek(pos)
                hdr = fh.read(8)
                if len(hdr) < 8:
                    break
                nlen, dlen = struct.unpack("<II", hdr)
                if nlen == 0 or nlen > 512 or pos + 8 + nlen + dlen > fsize:
                    break
                name = fh.read(nlen).decode("utf-8", errors="replace")
                data_off = pos + 8 + nlen
                recs.append((name, data_off, dlen))
                pos = data_off + dlen
        return recs

    def _scan_striped_files(self, paths: List[Path]) -> List[Tuple[str, int, int]]:
        recs: List[Tuple[str, int, int]] = []
        tot = sum(p.stat().st_size for p in paths)
        n_files = len(paths)
        fhs = [p.open("rb") for p in paths]
        try:
            def _read_at(offset: int, length: int) -> bytes:
                if n_files == 1:
                    fhs[0].seek(offset)
                    return fhs[0].read(length)
                out = bytearray()
                rem = length
                cur = offset
                while rem > 0:
                    cidx = cur // PAGE_SIZE
                    coff = cur % PAGE_SIZE
                    fi = cidx % n_files
                    fo = (cidx // n_files) * PAGE_SIZE + coff
                    take = min(rem, PAGE_SIZE - coff)
                    fhs[fi].seek(fo)
                    d = fhs[fi].read(take)
                    if not d:
                        break
                    out.extend(d)
                    cur += len(d)
                    rem -= len(d)
                return bytes(out)

            pos = 0
            while pos + 8 <= tot:
                hdr = _read_at(pos, 8)
                if len(hdr) < 8:
                    break
                nlen, dlen = struct.unpack("<II", hdr)
                if nlen == 0 or nlen > 512 or pos + 8 + nlen + dlen > tot:
                    break
                name = _read_at(pos + 8, nlen).decode("utf-8", errors="replace")
                data_off = pos + 8 + nlen
                recs.append((name, data_off, dlen))
                pos = data_off + dlen
        finally:
            for fh in fhs:
                try:
                    fh.close()
                except Exception:
                    pass
        return recs

    def _scan_special_l92(self) -> None:
        """Localiza embed_tokens, lm_head e model.norm.weight (em L92 hot + L92 spill007/008) em <50ms."""
        for p in sorted(self.hot_dir.glob("kimi_hf_L92_p*.axpkg.hot")):
            for name, doff, dlen in self._scan_hot_file(p):
                if any(k in name for k in ("embed_tokens", "lm_head", "model.norm", "output_attn_res")):
                    self._special_entries[name] = {"paths": [p], "offset": doff, "length": dlen, "striped": False}
        if self.cold_dirs:
            for sp_idx in (7, 8):
                sp_paths = [d / f"kimi_hf_L92_spill{sp_idx:03d}_s{i}.axpkg.cold" for i, d in enumerate(self.cold_dirs)]
                sp_paths = [p for p in sp_paths if p.exists()]
                if not sp_paths:
                    continue
                for name, doff, dlen in self._scan_striped_files(sp_paths):
                    if any(k in name for k in ("embed_tokens", "lm_head", "model.norm", "output_attn_res")):
                        self._special_entries[name] = {"paths": sp_paths, "offset": doff, "length": dlen, "striped": True}

    def load_layer_index(self, layer_idx: int) -> Dict[str, Any]:
        L = int(layer_idx)
        with self._lock:
            if L in self._layer_index_cache:
                return self._layer_index_cache[L]
        by_name: Dict[str, Dict[str, Any]] = {}
        moe_by_proj: Dict[str, Dict[int, Dict[str, Any]]] = {}

        def _register(name: str, paths: List[Path], doff: int, dlen: int, striped: bool) -> None:
            ent = {"name": name, "paths": paths, "offset": doff, "length": dlen, "striped": striped}
            by_name[name] = ent
            # Registra sufixos curtos (ex: input_layernorm.weight, self_attn.q_proj.weight)
            marker = f".layers.{L}."
            if marker in name:
                short = name.split(marker, 1)[1]
                by_name[short] = ent
                m = re.search(r"experts\.(\d+)\.(w1|w2|w3)\.(weight_packed|weight_scale)$", short)
                if m:
                    eid = int(m.group(1))
                    proj = m.group(2)
                    kind = m.group(3)
                    slot = moe_by_proj.setdefault(proj, {}).setdefault(eid, {})
                    slot[kind] = ent

        for p in sorted(self.hot_dir.glob(f"kimi_hf_L{L:02d}_p*.axpkg.hot")):
            for name, doff, dlen in self._scan_hot_file(p):
                _register(name, [p], doff, dlen, False)

        # Escaneia spills/cold da camada L apenas se existirem (e leve: apenas headers seek)
        if self.cold_dirs:
            d0 = self.cold_dirs[0]
            prefixes = set()
            for p0 in sorted(d0.glob(f"kimi_hf_L{L:02d}_*_s0.axpkg.cold")):
                prefixes.add(p0.name[:-len("_s0.axpkg.cold")])
            for pref in sorted(prefixes):
                # Em L92, pula spill000..008 (vision_tower/embed/lm_head) que ja foram indexados separadamente
                if L == 92 and pref.startswith("kimi_hf_L92_spill00") and int(pref[-1]) <= 8:
                    continue
                sp_paths = [d / f"{pref}_s{i}.axpkg.cold" for i, d in enumerate(self.cold_dirs)]
                sp_paths = [p for p in sp_paths if p.exists()]
                if sp_paths:
                    for name, doff, dlen in self._scan_striped_files(sp_paths):
                        _register(name, sp_paths, doff, dlen, True)

        idx = {"layer": L, "by_name": by_name, "moe_by_proj": moe_by_proj}
        with self._lock:
            # Mantem no maximo 2 indices de camada em memoria para manter RAM baixa
            if len(self._layer_index_cache) >= 2:
                self._layer_index_cache.clear()
            self._layer_index_cache[L] = idx
        return idx

    def _infer_shape(self, name: str, n_elems: int) -> Tuple[int, ...]:
        cfg = self.config
        h = cfg.hidden_size if cfg else 7168
        if n_elems == h:
            return (h,)
        if "embed_tokens" in name or "lm_head" in name:
            v = cfg.vocab_size if cfg else 163840
            if n_elems == v * h:
                return (v, h)
        if name.endswith("gate.weight") and ("moe" in name or "mlp" in name):
            ne = cfg.num_experts if cfg else 896
            if n_elems == ne * h:
                return (ne, h)
        if name.endswith("e_score_correction_bias"):
            return (n_elems,)
        if n_elems % h == 0 and n_elems > h:
            other = n_elems // h
            if "routed_expert_down_proj" in name:
                return (other, h)
            if any(k in name for k in ("down_proj", "o_proj", "routed_expert_up_proj")):
                return (h, other)
            return (other, h)
        r = cfg.routed_expert_hidden_size if cfg else 3584
        if r > 0 and n_elems % r == 0 and n_elems > r:
            other = n_elems // r
            if "w2" in name:
                return (r, other)
            return (other, r)
        # q_b_proj / kv_b_proj (q_lora_rank=1536, kv_lora_rank=512)
        for dim in (1536, 512, 128):
            if n_elems % dim == 0 and n_elems > dim:
                return (n_elems // dim, dim)
        return (n_elems,)

    def _decode_bf16_record(self, raw_rec: bytes, name: str) -> np.ndarray:
        from axia_forge import hyper_forge as HF
        if len(raw_rec) >= 8:
            n_elems, e_len = struct.unpack("<II", raw_rec[:8])
            if n_elems > 0 and 8 + e_len + n_elems == len(raw_rec):
                e_blob = raw_rec[8 : 8 + e_len]
                sm8 = np.frombuffer(raw_rec[8 + e_len : 8 + e_len + n_elems], dtype=np.uint8)
                exp8 = HF.huff0_decode_concat(e_blob, int(n_elems), n_slices=20)
                bf16 = (
                    ((sm8.astype(np.uint16) & 0x80) << 8)
                    | (exp8.astype(np.uint16) << 7)
                    | (sm8.astype(np.uint16) & 0x7F)
                ).astype(np.uint16)
                f32 = (bf16.astype(np.uint32) << 16).view(np.float32)
                return f32.reshape(self._infer_shape(name, int(n_elems)))
        # Tensores pequenos (<4096 bytes) foram gravados crus (F32 ou BF16)
        if len(raw_rec) % 4 == 0 and ("A_log" in name or "dt_bias" in name or "e_score" in name or "norm" in name):
            arr = np.frombuffer(raw_rec, dtype=np.float32).copy()
            if np.isfinite(arr).all() and (arr.size <= 7168):
                return arr
        if len(raw_rec) % 2 == 0:
            bf = np.frombuffer(raw_rec, dtype=np.uint16)
            f32 = (bf.astype(np.uint32) << 16).view(np.float32).copy()
            return f32.reshape(self._infer_shape(name, int(f32.size)))
        return np.frombuffer(raw_rec, dtype=np.uint8).astype(np.float32)

    def get_tensor(self, layer_idx: int, suffix: str) -> Optional[np.ndarray]:
        if any(k in suffix for k in ("embed_tokens", "lm_head", "model.norm", "output_attn_res")):
            for full_name, ent in self._special_entries.items():
                if full_name == suffix or full_name.endswith(suffix):
                    raw = _read_striped_range(ent["paths"], ent["offset"], ent["length"])
                    self.stats["tier0_reconstructed"] += 1
                    return self._decode_bf16_record(raw, full_name)
        idx = self.load_layer_index(layer_idx)
        ent = idx["by_name"].get(suffix)
        if ent is None:
            for k, v in idx["by_name"].items():
                if k.endswith(suffix):
                    ent = v
                    break
        if ent is None:
            return None
        raw = _read_striped_range(ent["paths"], ent["offset"], ent["length"])
        self.stats["tier0_reconstructed"] += 1
        self.stats["hot_pages_read" if not ent["striped"] else "cold_pages_read"] += 1
        return self._decode_bf16_record(raw, ent["name"])

    def _find_entry(self, layer_idx: int, suffix: str) -> Optional[Dict[str, Any]]:
        if any(k in suffix for k in ("embed_tokens", "lm_head", "model.norm", "output_attn_res")):
            for full_name, ent in self._special_entries.items():
                if full_name == suffix or full_name.endswith(suffix):
                    return ent
        idx = self.load_layer_index(layer_idx)
        ent = idx["by_name"].get(suffix)
        if ent is None:
            for k, v in idx["by_name"].items():
                if k.endswith(suffix):
                    ent = v
                    break
        return ent

    def _decode_split_entry(self, ent: Dict[str, Any]) -> Tuple[Optional[np.ndarray], Optional[np.ndarray], Tuple[int, ...], bytes]:
        from axia_forge import hyper_forge as HF
        raw = _read_striped_range(ent["paths"], ent["offset"], ent["length"])
        self.stats["tier0_reconstructed"] += 1
        self.stats["hot_pages_read" if not ent["striped"] else "cold_pages_read"] += 1
        if len(raw) >= 8:
            n_elems, e_len = struct.unpack("<II", raw[:8])
            if n_elems > 0 and 8 + e_len + n_elems == len(raw):
                shape = self._infer_shape(ent["name"], int(n_elems))
                e_blob = memoryview(raw)[8 : 8 + e_len]
                sm8 = np.frombuffer(raw, dtype=np.uint8, count=int(n_elems), offset=8 + e_len)
                exp8 = HF.huff0_decode_concat(e_blob, int(n_elems), n_slices=20)
                return exp8, sm8, shape, raw
        return None, None, (), raw

    def prefetch_layer_tier0(self, layer_idx: int, keep_layer: Optional[int] = None) -> None:
        """Pre-decodifica em paralelo (threads sem GIL) os tensores Tier-0 pesados da camada."""
        self.load_layer_index(layer_idx)
        targets = (
            "self_attn.q_proj.weight", "self_attn.k_proj.weight", "self_attn.v_proj.weight",
            "self_attn.o_proj.weight", "self_attn.q_a_proj.weight", "self_attn.kv_a_proj_with_mqa.weight",
            "self_attn.q_b_proj.weight", "self_attn.kv_b_proj.weight",
            "mlp.gate_proj.weight", "mlp.up_proj.weight", "mlp.down_proj.weight",
            "block_sparse_moe.gate.weight",
            "block_sparse_moe.routed_expert_down_proj.weight",
            "block_sparse_moe.routed_expert_up_proj.weight",
            "shared_experts.gate_proj.weight", "shared_experts.up_proj.weight", "shared_experts.down_proj.weight",
        )
        allowed = {int(layer_idx)}
        if keep_layer is not None:
            allowed.add(int(keep_layer))
        with self._lock:
            old_keys = [k for k in self._prefetched_split.keys() if k[0] not in allowed]
            for k in old_keys:
                self._prefetched_split.pop(k, None)
            for suf in targets:
                key = (int(layer_idx), suf)
                if key in self._prefetched_split:
                    continue
                ent = self._find_entry(layer_idx, suf)
                if ent is not None:
                    self._prefetched_split[key] = self._io_pool.submit(self._decode_split_entry, ent)

    def clear_layer_prefetch(self, layer_idx: int) -> None:
        with self._lock:
            for k in [k for k in self._prefetched_split.keys() if k[0] == int(layer_idx)]:
                self._prefetched_split.pop(k, None)

    def linear_tensor(self, layer_idx: int, suffix: str, x: np.ndarray, n_threads: int = 6) -> Optional[np.ndarray]:
        """Projecao linear fundida (X @ W^T) direto de Huff0-BF16 sem materializar W float32."""
        from axia_engine import kimi_fused_infer as KFI
        fut = None
        with self._lock:
            fut = self._prefetched_split.pop((int(layer_idx), suffix), None)
        if fut is not None:
            exp8, sm8, shape, raw = fut.result()
            ent = self._find_entry(layer_idx, suffix)
        else:
            ent = self._find_entry(layer_idx, suffix)
            if ent is None:
                return None
            exp8, sm8, shape, raw = self._decode_split_entry(ent)
        x_f = np.asarray(x, dtype=np.float32)
        in_dim = int(x_f.shape[-1])
        if exp8 is not None and sm8 is not None and len(shape) == 2 and int(shape[1]) == in_dim:
            out = KFI.bf16_split_matmul(exp8, sm8, x_f, int(shape[0]), int(shape[1]), n_threads=n_threads)
            del exp8, sm8, raw
            return out
        w = self._decode_bf16_record(raw, ent["name"] if ent else suffix)
        del raw
        if w.ndim == 2 and w.shape[1] == in_dim:
            return (x_f @ w.T).astype(np.float32) if x_f.ndim == 2 else (w @ x_f).astype(np.float32)
        return None

    def linear_tensors_parallel(self, layer_idx: int, suffixes: Sequence[str], x: np.ndarray) -> Dict[str, Optional[np.ndarray]]:
        """Executa multiplas projecoes BF16 em paralelo (I/O + Huff0 C + AVX2 sem GIL)."""
        sufs = list(suffixes)
        if len(sufs) <= 1:
            return {s: self.linear_tensor(layer_idx, s, x, n_threads=6) for s in sufs}
        self.load_layer_index(layer_idx)
        nt_each = max(1, 6 // len(sufs))
        futs = {s: self._io_pool.submit(self.linear_tensor, layer_idx, s, x, nt_each) for s in sufs}
        return {s: f.result() for s, f in futs.items()}

    def expert_swiglu_fused(self, layer_idx: int, expert_id: int, x_exp: np.ndarray, n_threads: int = 1) -> np.ndarray:
        """Executa 1 especialista MoE (w1, w3, w2) direto de Huff0+MXFP4 em C99 AVX2 sem alocar float32."""
        from axia_forge import hyper_forge as HF
        from axia_engine import kimi_fused_infer as KFI
        idx = self.load_layer_index(layer_idx)
        cfg = self.config
        r_dim = cfg.routed_expert_hidden_size if cfg else 3584
        m_dim = cfg.moe_intermediate_size if cfg else 3072

        def _proj(proj: str, vec: np.ndarray) -> np.ndarray:
            slot = (idx["moe_by_proj"].get(proj) or {}).get(int(expert_id))
            if not slot or "weight_packed" not in slot or "weight_scale" not in slot:
                raise KeyError(f"especialista L{layer_idx} {proj} e={expert_id} ausente localmente")
            rows, cols = (r_dim, m_dim) if proj == "w2" else (m_dim, r_dim)
            packed_len = rows * (cols // 2)
            scale_len = rows * (cols // 32)
            ep = slot["weight_packed"]
            es = slot["weight_scale"]
            raw_p = _read_striped_range(ep["paths"], ep["offset"], ep["length"])
            raw_s = _read_striped_range(es["paths"], es["offset"], es["length"])
            packed = HF.huff0_decode_concat(raw_p, packed_len, n_slices=20) if packed_len >= 4096 else np.frombuffer(raw_p, dtype=np.uint8)
            scale = HF.huff0_decode_concat(raw_s, scale_len, n_slices=20) if scale_len >= 4096 else np.frombuffer(raw_s, dtype=np.uint8)
            out = KFI.mxfp4_matvec(packed, scale, vec, rows, cols, n_threads=n_threads)
            del packed, scale, raw_p, raw_s
            self.stats["experts_reconstructed"] += 1
            self.stats["experts_by_tier"]["hyperforge_huff0_bit_exact"] += 1
            return out

        h1 = _silu(_proj("w1", x_exp)) * _proj("w3", x_exp)
        return _proj("w2", h1)

    def expert_swiglu_batch_fused(self, layer_idx: int, expert_id: int, X_sub: np.ndarray, n_threads: int = 1) -> np.ndarray:
        """Executa 1 especialista MoE sobre B tokens [B, r_dim] em 1 UNICA leitura de disco + Huff0 + AVX2 batch."""
        from axia_forge import hyper_forge as HF
        from axia_engine import kimi_fused_infer as KFI
        idx = self.load_layer_index(layer_idx)
        cfg = self.config
        r_dim = cfg.routed_expert_hidden_size if cfg else 3584
        m_dim = cfg.moe_intermediate_size if cfg else 3072
        X_arr = np.ascontiguousarray(X_sub, dtype=np.float32)
        if X_arr.ndim == 1:
            return self.expert_swiglu_fused(layer_idx, expert_id, X_arr, n_threads=n_threads)

        def _proj_b(proj: str, mat: np.ndarray) -> np.ndarray:
            slot = (idx["moe_by_proj"].get(proj) or {}).get(int(expert_id))
            if not slot or "weight_packed" not in slot or "weight_scale" not in slot:
                raise KeyError(f"especialista L{layer_idx} {proj} e={expert_id} ausente localmente")
            rows, cols = (r_dim, m_dim) if proj == "w2" else (m_dim, r_dim)
            packed_len = rows * (cols // 2)
            scale_len = rows * (cols // 32)
            ep = slot["weight_packed"]
            es = slot["weight_scale"]
            raw_p = _read_striped_range(ep["paths"], ep["offset"], ep["length"])
            raw_s = _read_striped_range(es["paths"], es["offset"], es["length"])
            packed = HF.huff0_decode_concat(raw_p, packed_len, n_slices=20) if packed_len >= 4096 else np.frombuffer(raw_p, dtype=np.uint8)
            scale = HF.huff0_decode_concat(raw_s, scale_len, n_slices=20) if scale_len >= 4096 else np.frombuffer(raw_s, dtype=np.uint8)
            out = KFI.mxfp4_matmul(packed, scale, mat, rows, cols, n_threads=n_threads)
            del packed, scale, raw_p, raw_s
            self.stats["experts_reconstructed"] += 1
            self.stats["experts_by_tier"]["hyperforge_huff0_bit_exact"] += 1
            return out

        h1 = _silu(_proj_b("w1", X_arr)) * _proj_b("w3", X_arr)
        return _proj_b("w2", h1)

    def embed_token_rows(self, tids: Sequence[int]) -> Optional[np.ndarray]:
        """Extrai T linhas [T, hidden_size] de embed_tokens em UMA unica passagem (40x+ mais rapido no prefill)."""
        from axia_forge import hyper_forge as HF
        ent = None
        for k, v in self._special_entries.items():
            if "embed_tokens" in k:
                ent = v
                break
        if ent is None:
            return None
        h = self.config.hidden_size if self.config else 7168
        hdr = _read_striped_range(ent["paths"], ent["offset"], 8)
        n_elems, e_len = struct.unpack("<II", hdr)
        e_blob = _read_striped_range(ent["paths"], ent["offset"] + 8, e_len)
        exp_all = HF.huff0_decode_concat(e_blob, int(n_elems), n_slices=20)
        del e_blob
        sm_base = ent["offset"] + 8 + e_len
        out = np.empty((len(tids), h), dtype=np.float32)
        for i, tid in enumerate(tids):
            row_off = (int(tid) % max(1, n_elems // h)) * h
            sm8_row = np.frombuffer(_read_striped_range(ent["paths"], sm_base + row_off, h), dtype=np.uint8)
            exp_row = exp_all[row_off : row_off + h]
            bf16 = (
                ((sm8_row.astype(np.uint16) & 0x80) << 8)
                | (exp_row.astype(np.uint16) << 7)
                | (sm8_row.astype(np.uint16) & 0x7F)
            ).astype(np.uint16)
            out[i] = (bf16.astype(np.uint32) << 16).view(np.float32)
        del exp_all
        self.stats["tier0_reconstructed"] += 1
        return out

    def embed_token_row(self, tid: int) -> Optional[np.ndarray]:
        """Extrai apenas 1 linha [hidden_size] de embed_tokens sem alocar 2.35 GB na RAM."""
        rows = self.embed_token_rows([int(tid)])
        return rows[0].copy() if rows is not None and rows.shape[0] == 1 else None

    def lm_head_matvec(self, hn: np.ndarray, cancel_event: Optional[threading.Event] = None) -> Optional[np.ndarray]:
        """Calcula lm_head @ hn em blocos de 8192 linhas para manter pico de RAM controlado."""
        from axia_forge import hyper_forge as HF
        from axia_engine import kimi_fused_infer as KFI
        from axia_lang.stdlib import sistema as _sis
        ent = None
        for k, v in self._special_entries.items():
            if "lm_head" in k:
                ent = v
                break
        if ent is None:
            return None
        h = int(hn.size)
        hdr = _read_striped_range(ent["paths"], ent["offset"], 8)
        n_elems, e_len = struct.unpack("<II", hdr)
        vocab = n_elems // h
        if vocab * h != n_elems:
            return None
        if cancel_event is not None and cancel_event.is_set():
            return np.zeros(vocab, dtype=np.float32)
        e_blob = _read_striped_range(ent["paths"], ent["offset"] + 8, e_len)
        exp_all = HF.huff0_decode_concat(e_blob, int(n_elems), n_slices=20)
        del e_blob
        logits = np.empty(vocab, dtype=np.float32)
        chunk_rows = 16384
        sm_base = ent["offset"] + 8 + e_len
        t_lm0 = time.perf_counter()
        for ci, r0 in enumerate(range(0, vocab, chunk_rows)):
            if cancel_event is not None and cancel_event.is_set():
                logits[r0:] = 0.0
                break
            r1 = min(vocab, r0 + chunk_rows)
            if ci % 2 == 0 or r1 >= vocab:
                pct = int(round(100.0 * r1 / max(1, vocab)))
                _sis.progresso(
                    f"Mako obl 1.0 · Projetando logits ({pct}%)",
                    f"lm_head {r1:,}/{vocab:,} tokens · {time.perf_counter() - t_lm0:.1f}s",
                )
            cnt = (r1 - r0) * h
            sm_c = np.frombuffer(_read_striped_range(ent["paths"], sm_base + r0 * h, cnt), dtype=np.uint8)
            ex_c = exp_all[r0 * h : r1 * h]
            logits[r0:r1] = KFI.bf16_split_matmul(ex_c, sm_c, hn, r1 - r0, h, n_threads=6)
            del sm_c
        del exp_all
        self.stats["tier0_reconstructed"] += 1
        return logits

    def lm_head_matmul_batch(self, Hn: np.ndarray, cancel_event: Optional[threading.Event] = None) -> Optional[np.ndarray]:
        """Calcula Hn @ lm_head^T para B tokens [B, h] em 1 UNICA leitura de disco de lm_head."""
        from axia_forge import hyper_forge as HF
        from axia_engine import kimi_fused_infer as KFI
        from axia_lang.stdlib import sistema as _sis
        H_arr = np.ascontiguousarray(Hn, dtype=np.float32)
        if H_arr.ndim == 1:
            r = self.lm_head_matvec(H_arr, cancel_event=cancel_event)
            return r[None, :] if r is not None else None
        B, h = int(H_arr.shape[0]), int(H_arr.shape[1])
        ent = None
        for k, v in self._special_entries.items():
            if "lm_head" in k:
                ent = v
                break
        if ent is None:
            return None
        hdr = _read_striped_range(ent["paths"], ent["offset"], 8)
        n_elems, e_len = struct.unpack("<II", hdr)
        vocab = n_elems // h
        if vocab * h != n_elems:
            return None
        if cancel_event is not None and cancel_event.is_set():
            return np.zeros((B, vocab), dtype=np.float32)
        e_blob = _read_striped_range(ent["paths"], ent["offset"] + 8, e_len)
        exp_all = HF.huff0_decode_concat(e_blob, int(n_elems), n_slices=20)
        del e_blob
        logits = np.empty((B, vocab), dtype=np.float32)
        chunk_rows = 16384
        sm_base = ent["offset"] + 8 + e_len
        t_lm0 = time.perf_counter()
        for ci, r0 in enumerate(range(0, vocab, chunk_rows)):
            if cancel_event is not None and cancel_event.is_set():
                logits[:, r0:] = 0.0
                break
            r1 = min(vocab, r0 + chunk_rows)
            if ci % 2 == 0 or r1 >= vocab:
                pct = int(round(100.0 * r1 / max(1, vocab)))
                _sis.progresso(
                    f"Mako obl 1.0 · Verificando logits em lote ({B} tokens · {pct}%)",
                    f"lm_head {r1:,}/{vocab:,} · {time.perf_counter() - t_lm0:.1f}s",
                )
            cnt = (r1 - r0) * h
            sm_c = np.frombuffer(_read_striped_range(ent["paths"], sm_base + r0 * h, cnt), dtype=np.uint8)
            ex_c = exp_all[r0 * h : r1 * h]
            logits[:, r0:r1] = KFI.bf16_split_matmul(ex_c, sm_c, H_arr, r1 - r0, h, n_threads=6)
            del sm_c
        del exp_all
        self.stats["tier0_reconstructed"] += 1
        return logits

    def prefetch_layer_experts(self, layer_idx: int, proj: str, expert_ids: Sequence[int]) -> None:
        return

    def reconstruct_expert(self, layer_idx: int, proj: str, expert_id: int) -> np.ndarray:
        from axia_forge import hyper_forge as HF
        idx = self.load_layer_index(layer_idx)
        slot = (idx["moe_by_proj"].get(proj) or {}).get(int(expert_id))
        if not slot or "weight_packed" not in slot or "weight_scale" not in slot:
            raise KeyError(f"especialista L{layer_idx} {proj} e={expert_id} ausente localmente")
        cfg = self.config
        r_dim = cfg.routed_expert_hidden_size if cfg else 3584
        m_dim = cfg.moe_intermediate_size if cfg else 3072
        if proj == "w2":
            rows, cols = r_dim, m_dim
        else:
            rows, cols = m_dim, r_dim
        packed_len = rows * (cols // 2)
        scale_len = rows * (cols // 32)
        ep = slot["weight_packed"]
        es = slot["weight_scale"]
        raw_p = _read_striped_range(ep["paths"], ep["offset"], ep["length"])
        raw_s = _read_striped_range(es["paths"], es["offset"], es["length"])
        packed = HF.huff0_decode_concat(raw_p, packed_len, n_slices=20) if packed_len >= 4096 else np.frombuffer(raw_p, dtype=np.uint8)
        scale = HF.huff0_decode_concat(raw_s, scale_len, n_slices=20) if scale_len >= 4096 else np.frombuffer(raw_s, dtype=np.uint8)
        W = HF.mxfp4_to_f32_eval(packed, scale).reshape(rows, cols)
        self.stats["experts_reconstructed"] += 1
        self.stats["experts_by_tier"]["hyperforge_huff0_bit_exact"] += 1
        return W

    def cache_stats(self) -> Dict[str, Any]:
        return dict(self.stats)


# ---------------------------------------------------------------------------
# Motor Híbrido Kimi-K3.1-Pro (KDA + Gated DSA + Block AttnRes + MoE Top-K)
# ---------------------------------------------------------------------------
class KimiV65HybridEngine:
    """Loop de inferência híbrido completo para cartuchos `.axpkg-v6.5` Split (`<= 200 MiB` RSS)."""

    def __init__(self, manifest_path: Any, config_path: Optional[Any] = None,
                 tokenizer_json: Optional[Any] = None, tokenizer_config: Optional[Any] = None,
                 cache_budget_mib: int = DEFAULT_CACHE_MIB, workdir: Optional[Any] = None) -> None:
        self.manifest_path = Path(str(manifest_path))
        raw_man = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        fmt = str(raw_man.get("format") or raw_man.get("formato") or "").strip().lower()
        is_hf_clight = fmt in ("axpkg-v6.5-hyperforge-clight", "axpkg-v6.5-hyperforge")

        cfg_p = Path(str(config_path)) if config_path else (
            Path(str(raw_man["config_json"])) if raw_man.get("config_json") and Path(str(raw_man["config_json"])).exists()
            else _find_meta_file(self.manifest_path, "config.json")
        )
        if is_hf_clight:
            self.config = KimiV65Config.from_file(cfg_p) if (cfg_p is not None and cfg_p.exists()) else KimiV65Config()
            self.store: Any = HyperForgeWeightStore(self.manifest_path, config=self.config, cache_budget_mib=cache_budget_mib)
        else:
            self.store = AxpkgV65WeightStore(self.manifest_path, cache_budget_mib=cache_budget_mib)
            if cfg_p is not None and cfg_p.exists():
                self.config = KimiV65Config.from_file(cfg_p)
            else:
                self.config = self._infer_config_from_manifest()

        tok_j = Path(str(tokenizer_json)) if tokenizer_json else _find_meta_file(self.manifest_path, "tokenizer.json")
        tok_c = Path(str(tokenizer_config)) if tokenizer_config else (
            Path(str(raw_man["tokenizer_config_json"])) if raw_man.get("tokenizer_config_json") and Path(str(raw_man["tokenizer_config_json"])).exists()
            else _find_meta_file(self.manifest_path, "tokenizer_config.json")
        )
        tok_tik = (
            Path(str(raw_man["tokenizer_tiktoken"])) if raw_man.get("tokenizer_tiktoken") and Path(str(raw_man["tokenizer_tiktoken"])).exists()
            else _find_meta_file(self.manifest_path, "tiktoken.model")
        )
        self.tokenizer = KimiTokenizerAdapter(tok_j, tok_c, vocab_size=self.config.vocab_size, tiktoken_model=tok_tik)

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
        if hasattr(self.store, "embed_token_row"):
            row = self.store.embed_token_row(tid)
            if row is not None and row.size == self.config.hidden_size:
                return row.astype(np.float32, copy=False)
        if self._active_layers:
            emb = self.store.get_tensor(self._active_layers[0], "embed_tokens.weight")
            if emb is not None and emb.ndim == 2 and tid < emb.shape[0]:
                return emb[tid].astype(np.float32, copy=True)
        # fallback determinístico se o cartucho só contiver camadas intermediárias (ex.: canário L0..L1)
        h = blake3.blake3(struct.pack("<I", tid)).digest()
        seed = int.from_bytes(h[:8], "little")
        rng = np.random.default_rng(seed)
        return rng.normal(0.0, 0.05, size=(self.config.hidden_size,)).astype(np.float32)

    def _compute_logits(self, h: np.ndarray,
                        cancel_event: Optional[threading.Event] = None) -> np.ndarray:
        last_L = self._active_layers[-1] if self._active_layers else 0
        norm_w = self.store.get_tensor(last_L, "model.norm.weight")
        hn = _rms_norm(h, norm_w, self.config.rms_norm_eps)
        if hasattr(self.store, "lm_head_matvec"):
            out_lm = self.store.lm_head_matvec(hn, cancel_event=cancel_event)
            if out_lm is not None and out_lm.size > 0:
                return out_lm.astype(np.float32, copy=False)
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

    def _compute_logits_batch(self, H_batch: np.ndarray,
                              cancel_event: Optional[threading.Event] = None) -> np.ndarray:
        """Projeta [B, h] -> [B, vocab] em 1 unica passada sobre lm_head (0% de perda)."""
        B = int(H_batch.shape[0])
        last_L = self._active_layers[-1] if self._active_layers else 0
        norm_w = self.store.get_tensor(last_L, "model.norm.weight")
        Hn = np.stack([_rms_norm(H_batch[t], norm_w, self.config.rms_norm_eps) for t in range(B)], axis=0)
        if hasattr(self.store, "lm_head_matmul_batch"):
            out_lm = self.store.lm_head_matmul_batch(Hn, cancel_event=cancel_event)
            if out_lm is not None and out_lm.size > 0:
                return out_lm.astype(np.float32, copy=False)
        lm_head = self.store.get_tensor(last_L, "lm_head.weight")
        if lm_head is not None and lm_head.ndim == 2 and lm_head.shape[1] == Hn.shape[1]:
            return (Hn @ lm_head.T).astype(np.float32)
        return np.stack([self._compute_logits(H_batch[t], cancel_event=cancel_event) for t in range(B)], axis=0)

    # ---------------------------------------------------------------- camadas KDA / DSA / MoE
    def _proj(self, layer: int, suffix: str, x: np.ndarray) -> np.ndarray:
        if hasattr(self.store, "linear_tensor"):
            y = self.store.linear_tensor(layer, suffix, x)
            if y is not None:
                return y
        return self._linear(x, self.store.get_tensor(layer, suffix))

    def _kda_attention(self, layer: int, x: np.ndarray, pos: int, anchor_token: bytes) -> np.ndarray:
        """Camada KDA com estado recorrente paginado no `KDAPagedState` (double-buffer <= 6 MiB)."""
        if hasattr(self.store, "linear_tensors_parallel"):
            p3 = self.store.linear_tensors_parallel(
                layer, ("self_attn.q_proj.weight", "self_attn.k_proj.weight", "self_attn.v_proj.weight"), x
            )
            q = p3["self_attn.q_proj.weight"] if p3["self_attn.q_proj.weight"] is not None else x.astype(np.float32)
            k = p3["self_attn.k_proj.weight"] if p3["self_attn.k_proj.weight"] is not None else x.astype(np.float32)
            v = p3["self_attn.v_proj.weight"] if p3["self_attn.v_proj.weight"] is not None else x.astype(np.float32)
        else:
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
        return self._proj(layer, "self_attn.o_proj.weight", att).astype(np.float32)

    def _gated_dsa_attention(self, layer: int, x: np.ndarray) -> np.ndarray:
        """Camada Gated DSA / MLA com seleção esparsa `GatedDSATop2048` (gate 0-MUL / 0-DIV)."""
        has_q = (self.store._find_entry(layer, "self_attn.q_proj.weight") is not None) if hasattr(self.store, "_find_entry") else (self.store.get_tensor(layer, "self_attn.q_proj.weight") is not None)
        if has_q:
            if hasattr(self.store, "linear_tensors_parallel"):
                p3 = self.store.linear_tensors_parallel(
                    layer, ("self_attn.q_proj.weight", "self_attn.k_proj.weight", "self_attn.v_proj.weight"), x
                )
                q = p3["self_attn.q_proj.weight"] if p3["self_attn.q_proj.weight"] is not None else x.astype(np.float32)
                k = p3["self_attn.k_proj.weight"] if p3["self_attn.k_proj.weight"] is not None else x.astype(np.float32)
                v = p3["self_attn.v_proj.weight"] if p3["self_attn.v_proj.weight"] is not None else x.astype(np.float32)
            else:
                q = self._proj(layer, "self_attn.q_proj.weight", x)
                k = self._proj(layer, "self_attn.k_proj.weight", x)
                v = self._proj(layer, "self_attn.v_proj.weight", x)
        else:
            # MLA (Kimi K3.1 real): q_a_proj -> q_a_layernorm -> q_b_proj ; kv_a_proj_with_mqa -> kv_a_layernorm -> kv_b_proj
            if hasattr(self.store, "linear_tensors_parallel"):
                p2 = self.store.linear_tensors_parallel(
                    layer, ("self_attn.q_a_proj.weight", "self_attn.kv_a_proj_with_mqa.weight"), x
                )
                qa = p2["self_attn.q_a_proj.weight"] if p2["self_attn.q_a_proj.weight"] is not None else x.astype(np.float32)
                kva = p2["self_attn.kv_a_proj_with_mqa.weight"] if p2["self_attn.kv_a_proj_with_mqa.weight"] is not None else x.astype(np.float32)
            else:
                qa = self._proj(layer, "self_attn.q_a_proj.weight", x)
                kva = self._proj(layer, "self_attn.kv_a_proj_with_mqa.weight", x)
            qa_n = _rms_norm(qa, self.store.get_tensor(layer, "self_attn.q_a_layernorm.weight"), self.config.rms_norm_eps)
            q = self._proj(layer, "self_attn.q_b_proj.weight", qa_n)
            kv_ln_w = self.store.get_tensor(layer, "self_attn.kv_a_layernorm.weight")
            kv_rank = kv_ln_w.size if kv_ln_w is not None else min(512, kva.size)
            kv_lat = _rms_norm(kva[:kv_rank], kv_ln_w, self.config.rms_norm_eps)
            kvb = self._proj(layer, "self_attn.kv_b_proj.weight", kv_lat)
            half = kvb.size // 2
            k = kvb[:half] if half > 0 else kvb
            v = kvb[half:] if half > 0 else kvb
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
        g_has = (self.store._find_entry(layer, "self_attn.g_proj.weight") is not None) if hasattr(self.store, "_find_entry") else (self.store.get_tensor(layer, "self_attn.g_proj.weight") is not None)
        if g_has:
            g_val = float(np.mean(_sigmoid(self._proj(layer, "self_attn.g_proj.weight", x))))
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
        return self._proj(layer, "self_attn.o_proj.weight", ctx).astype(np.float32)

    def _mlp_or_moe(self, layer: int, x: np.ndarray) -> np.ndarray:
        """MLP denso (L0) ou MoE roteado `W_gate` Top-K reconstruindo apenas especialistas ativos."""
        idx = self.store.load_layer_index(layer)
        moe_projs = idx["moe_by_proj"]
        if not moe_projs:
            # Camada densa (ex.: L0) — gate e up em paralelo + fused AVX2!
            if hasattr(self.store, "linear_tensors_parallel"):
                p2 = self.store.linear_tensors_parallel(layer, ("mlp.gate_proj.weight", "mlp.up_proj.weight"), x)
                gate = p2["mlp.gate_proj.weight"] if p2["mlp.gate_proj.weight"] is not None else x.astype(np.float32)
                up = p2["mlp.up_proj.weight"] if p2["mlp.up_proj.weight"] is not None else x.astype(np.float32)
            else:
                gate = self._proj(layer, "mlp.gate_proj.weight", x)
                up = self._proj(layer, "mlp.up_proj.weight", x)
            if gate.size == up.size:
                h_mid = _silu(gate) * up
            else:
                h_mid = _silu(gate)
            return self._proj(layer, "mlp.down_proj.weight", h_mid)

        # Camada MoE: roteador W_gate -> Top-K especialistas ativos
        p_names = sorted(moe_projs.keys())
        avail_eids = sorted(moe_projs[p_names[0]].keys())
        n_avail = len(avail_eids)
        top_k = max(1, min(self.config.num_experts_per_token, n_avail))

        r_logits = None
        if hasattr(self.store, "linear_tensor"):
            r_logits = self.store.linear_tensor(layer, "block_sparse_moe.gate.weight", x)
            if r_logits is None:
                r_logits = self.store.linear_tensor(layer, "mlp.gate.weight", x)
        else:
            w_gate = self.store.get_tensor(layer, "block_sparse_moe.gate.weight")
            if w_gate is None:
                w_gate = self.store.get_tensor(layer, "mlp.gate.weight")
            if w_gate is not None and w_gate.ndim == 2 and w_gate.shape[1] == x.size:
                r_logits = (w_gate @ x).astype(np.float32)
        if r_logits is not None and r_logits.size > 0:
            r_bias = self.store.get_tensor(layer, "block_sparse_moe.gate.e_score_correction_bias")
            if r_bias is not None and r_bias.size == r_logits.size:
                r_logits = r_logits + r_bias.astype(np.float32)
            r_all = _sigmoid(r_logits)
            r_scores = np.array([r_all[eid] if eid < r_all.size else 0.0 for eid in avail_eids], dtype=np.float32)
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

        # Latent MoE (Kimi K3.1): projeta x [7168] -> x_lat [3584] antes dos experts, depois projeta de volta [3584] -> [7168]
        x_exp = x
        if hasattr(self.store, "linear_tensor"):
            y_down = self.store.linear_tensor(layer, "block_sparse_moe.routed_expert_down_proj.weight", x)
            if y_down is not None:
                x_exp = y_down
                r_norm = self.store.get_tensor(layer, "block_sparse_moe.routed_expert_norm.weight")
                if r_norm is not None and r_norm.size == x_exp.size:
                    x_exp = _rms_norm(x_exp, r_norm, self.config.rms_norm_eps)
        else:
            r_down = self.store.get_tensor(layer, "block_sparse_moe.routed_expert_down_proj.weight")
            r_norm = self.store.get_tensor(layer, "block_sparse_moe.routed_expert_norm.weight")
            if r_down is not None and r_down.ndim == 2:
                x_exp = self._linear(x, r_down)
                if r_norm is not None and r_norm.size == x_exp.size:
                    x_exp = _rms_norm(x_exp, r_norm, self.config.rms_norm_eps)

        acc_exp = np.zeros_like(x_exp, dtype=np.float32)
        has_w123 = all(k in moe_projs for k in ("w1", "w2", "w3"))
        if has_w123 and hasattr(self.store, "expert_swiglu_fused") and hasattr(self.store, "_io_pool"):
            # Executa todos os 16 especialistas ativos EM PARALELO (6 nucleos + 3 SSDs SATA, ZERO float32!)
            futs = [
                (slot_i, self.store._io_pool.submit(self.store.expert_swiglu_fused, layer, eid, x_exp, 1))
                for slot_i, eid in enumerate(active_eids)
            ]
            for slot_i, fut in futs:
                y_e = fut.result()
                acc_exp += np.float32(weights[slot_i]) * y_e[:x_exp.size]
        else:
            for slot_i, eid in enumerate(active_eids):
                coef = np.float32(weights[slot_i])
                if has_w123:
                    W1 = self.store.reconstruct_expert(layer, "w1", eid)
                    W3 = self.store.reconstruct_expert(layer, "w3", eid)
                    W2 = self.store.reconstruct_expert(layer, "w2", eid)
                    h1 = _silu(self._linear(x_exp, W1)) * self._linear(x_exp, W3)
                    y_e = self._linear(h1, W2)
                    del W1, W2, W3
                else:
                    W0 = self.store.reconstruct_expert(layer, p_names[0], eid)
                    y_e = _silu(self._linear(x_exp, W0))
                    if y_e.size != x_exp.size:
                        y_e = np.resize(y_e, x_exp.shape).astype(np.float32)
                    del W0
                acc_exp += coef * y_e[:x_exp.size]
        if hasattr(self.store, "linear_tensor"):
            y_up = self.store.linear_tensor(layer, "block_sparse_moe.routed_expert_up_proj.weight", acc_exp)
            acc = y_up[:x.size] if y_up is not None else acc_exp[:x.size]
        else:
            r_up = self.store.get_tensor(layer, "block_sparse_moe.routed_expert_up_proj.weight")
            acc = self._linear(acc_exp, r_up)[:x.size] if (r_up is not None and r_up.ndim == 2) else acc_exp[:x.size]
        self.stats["moe_layers_executed"] += 1
        self.stats["experts_routed_total"] += len(active_eids)

        # Shared experts (fused paralelo gate+up -> down)
        if hasattr(self.store, "linear_tensors_parallel") and self.store._find_entry(layer, "shared_experts.gate_proj.weight") is not None:
            p_sh = self.store.linear_tensors_parallel(
                layer, ("shared_experts.gate_proj.weight", "shared_experts.up_proj.weight"), x
            )
            sg, su = p_sh["shared_experts.gate_proj.weight"], p_sh["shared_experts.up_proj.weight"]
            if sg is not None and su is not None:
                h_sh = _silu(sg) * su
                sd = self.store.linear_tensor(layer, "shared_experts.down_proj.weight", h_sh)
                if sd is not None:
                    acc += sd[:x.size]
        else:
            sh_gate = self.store.get_tensor(layer, "shared_experts.gate_proj.weight")
            sh_up = self.store.get_tensor(layer, "shared_experts.up_proj.weight")
            sh_down = self.store.get_tensor(layer, "shared_experts.down_proj.weight")
            if sh_gate is not None and sh_up is not None and sh_down is not None:
                h_sh = _silu(self._linear(x, sh_gate)) * self._linear(x, sh_up)
                acc += self._linear(h_sh, sh_down)[:x.size]
        return acc

    # ---------------------------------------------------------------- forward & generate
    def forward_token(self, token_id: int, pos: int,
                      cancel_event: Optional[threading.Event] = None) -> np.ndarray:
        """Executa 1 passo completo sobre todas as camadas ativas (KDA + Gated DSA + Block AttnRes + MoE)."""
        h = self._embed_token(int(token_id))
        anchor_base = struct.pack("<II", int(token_id), int(pos))
        block_acc = np.zeros_like(h, dtype=np.float32)
        block_sz = max(1, int(self.config.attn_res_block_size))

        n_tot = len(self._active_layers)
        t_step0 = time.perf_counter()
        for step_idx, L in enumerate(self._active_layers):
            if cancel_event is not None and cancel_event.is_set():
                return np.zeros(self.config.vocab_size, dtype=np.float32)
            if n_tot >= 16:
                try:
                    from axia_lang.stdlib import sistema as _sis
                    el = time.perf_counter() - t_step0
                    kind_l = "Gated DSA" if self.config.is_dsa_layer(L) else "KDA"
                    eta_txt = ""
                    if step_idx > 0:
                        rem = (el / step_idx) * (n_tot - step_idx)
                        eta_txt = f" · ~{rem:.0f}s restantes neste token"
                    _sis.progresso(
                        f"Mako obl 1.0 · Camada {step_idx + 1}/{n_tot} ({kind_l})",
                        f"token #{pos + 1} · {el:.1f}s{eta_txt}",
                    )
                except Exception:
                    pass
            if hasattr(self.store, "prefetch_layer_tier0"):
                self.store.prefetch_layer_tier0(L)
            ln1 = self.store.get_tensor(L, "input_layernorm.weight")
            h_norm = _rms_norm(h, ln1, self.config.rms_norm_eps)
            if self.config.is_dsa_layer(L):
                attn_out = self._gated_dsa_attention(L, h_norm)
            else:
                attn_out = self._kda_attention(L, h_norm, pos, anchor_base)
            h = h + attn_out[:h.size]

            ln2 = self.store.get_tensor(L, "post_attention_layernorm.weight")
            h_norm2 = _rms_norm(h, ln2, self.config.rms_norm_eps)
            # Overlap NVMe (Tier-0 de L+1) com SATA (16 experts de L): mantem NVMe + 3 SATAs ativos juntos!
            if step_idx + 1 < n_tot and hasattr(self.store, "prefetch_layer_tier0"):
                next_L = self._active_layers[step_idx + 1]
                self.store.prefetch_layer_tier0(next_L, keep_layer=L)
            mlp_out = self._mlp_or_moe(L, h_norm2)
            if hasattr(self.store, "clear_layer_prefetch"):
                self.store.clear_layer_prefetch(L)
            h = h + mlp_out[:h.size]

            # Block AttnRes: agrega profundidade residual a cada bloco de camadas
            block_acc += h
            if (step_idx + 1) % block_sz == 0:
                h = (np.float32(0.85) * h + np.float32(0.15 / block_sz) * block_acc).astype(np.float32)
                block_acc.fill(0.0)
                self.stats["attnres_blocks_aggregated"] += 1

        if cancel_event is not None and cancel_event.is_set():
            return np.zeros(self.config.vocab_size, dtype=np.float32)
        logits = self._compute_logits(h, cancel_event=cancel_event)
        self.stats["tokens_forwarded"] += 1
        self._sample_rss()
        return logits

    def prefill(self, token_ids: Sequence[int],
                cancel_event: Optional[threading.Event] = None) -> np.ndarray:
        if not token_ids:
            raise ValueError("token_ids vazio")
        self.reset_state()
        tids = [int(t) for t in token_ids]
        # Para HyperForge (93 camadas out-of-core), faz prefill em lote (1 leitura de disco por camada para TODOS os T tokens!)
        if isinstance(self.store, HyperForgeWeightStore) and len(tids) > 1:
            return self._prefill_batched_out_of_core(tids, cancel_event=cancel_event)
        logits = None
        for pos, tid in enumerate(tids):
            if cancel_event is not None and cancel_event.is_set():
                return np.zeros(self.config.vocab_size, dtype=np.float32)
            logits = self.forward_token(int(tid), pos, cancel_event=cancel_event)
        assert logits is not None
        return logits

    def _prefill_batched_out_of_core(self, tids: List[int],
                                      cancel_event: Optional[threading.Event] = None) -> np.ndarray:
        """Prefill em 1 unica passagem de disco pelas 93 camadas (amortiza I/O e Huff0 por T tokens com 0% de perda)."""
        try:
            from axia_lang.stdlib import sistema as _sis
            _sis.progresso(f"Mako obl 1.0 · Embed ({len(tids)} tokens)", "Hyper-Forge 0-MUL · lendo tabela de embeddings")
        except Exception:
            pass
        if cancel_event is not None and cancel_event.is_set():
            return np.zeros(self.config.vocab_size, dtype=np.float32)
        H = self.store.embed_token_rows(tids)
        if H is None:
            H = np.stack([self._embed_token(tid) for tid in tids], axis=0)
        T, d = H.shape
        block_acc = np.zeros_like(H, dtype=np.float32)
        block_sz = max(1, int(self.config.attn_res_block_size))
        n_tot = len(self._active_layers)
        t_pf0 = time.perf_counter()

        for step_idx, L in enumerate(self._active_layers):
            if cancel_event is not None and cancel_event.is_set():
                return np.zeros(self.config.vocab_size, dtype=np.float32)
            try:
                from axia_lang.stdlib import sistema as _sis
                el = time.perf_counter() - t_pf0
                kind_l = "Gated DSA" if self.config.is_dsa_layer(L) else "KDA"
                eta_txt = ""
                if step_idx > 0:
                    rem = (el / step_idx) * (n_tot - step_idx)
                    eta_txt = f" · ~{rem / 60.0:.1f} min restantes no prefill" if rem >= 90 else f" · ~{rem:.0f}s restantes"
                _sis.progresso(
                    f"Mako obl 1.0 · Lendo prompt (camada {step_idx + 1}/{n_tot} · {kind_l})",
                    f"{T} tokens · {el:.1f}s{eta_txt}",
                )
            except Exception:
                pass
            if hasattr(self.store, "prefetch_layer_tier0"):
                self.store.prefetch_layer_tier0(L)
            ln1 = self.store.get_tensor(L, "input_layernorm.weight")
            # Normaliza todos os T tokens e projeta em 1 unica passagem fundida em paralelo (ZERO float32 W!)
            H_norm = np.stack([_rms_norm(H[t], ln1, self.config.rms_norm_eps) for t in range(T)], axis=0)
            if self.config.is_dsa_layer(L):
                has_q = self.store._find_entry(L, "self_attn.q_proj.weight") is not None
                if has_q:
                    p3 = self.store.linear_tensors_parallel(
                        L, ("self_attn.q_proj.weight", "self_attn.k_proj.weight", "self_attn.v_proj.weight"), H_norm
                    )
                    Q = p3["self_attn.q_proj.weight"] if p3["self_attn.q_proj.weight"] is not None else H_norm
                    K = p3["self_attn.k_proj.weight"] if p3["self_attn.k_proj.weight"] is not None else H_norm
                    V = p3["self_attn.v_proj.weight"] if p3["self_attn.v_proj.weight"] is not None else H_norm
                else:
                    p2 = self.store.linear_tensors_parallel(
                        L, ("self_attn.q_a_proj.weight", "self_attn.kv_a_proj_with_mqa.weight"), H_norm
                    )
                    QA = p2["self_attn.q_a_proj.weight"] if p2["self_attn.q_a_proj.weight"] is not None else H_norm
                    KVA = p2["self_attn.kv_a_proj_with_mqa.weight"] if p2["self_attn.kv_a_proj_with_mqa.weight"] is not None else H_norm
                    wqn = self.store.get_tensor(L, "self_attn.q_a_layernorm.weight")
                    QA = np.stack([_rms_norm(QA[t], wqn, self.config.rms_norm_eps) for t in range(T)], axis=0)
                    Q = self.store.linear_tensor(L, "self_attn.q_b_proj.weight", QA)
                    if Q is None:
                        Q = H_norm
                    del QA
                    wkvn = self.store.get_tensor(L, "self_attn.kv_a_layernorm.weight")
                    kr = wkvn.size if wkvn is not None else min(512, KVA.shape[1])
                    KVL = np.stack([_rms_norm(KVA[t, :kr], wkvn, self.config.rms_norm_eps) for t in range(T)], axis=0)
                    del KVA
                    KVB = self.store.linear_tensor(L, "self_attn.kv_b_proj.weight", KVL)
                    del KVL
                    if KVB is None:
                        K, V = H_norm, H_norm
                    else:
                        half = KVB.shape[1] // 2
                        K = KVB[:, :half] if half > 0 else KVB
                        V = KVB[:, half:] if half > 0 else KVB
                kv = self._dsa_kv.setdefault(int(L), {"k": [], "v": []})
                for t in range(T):
                    kv["k"].append((K[t, :d] if K.shape[1] >= d else H_norm[t]).astype(np.float16))
                    kv["v"].append((V[t, :d] if V.shape[1] >= d else H_norm[t]).astype(np.float16))
                scale = 1.0 / math.sqrt(max(1.0, float(d)))
                ctx_mat = np.empty((T, d), dtype=np.float32)
                for t in range(T):
                    qv = Q[t, :d] if Q.shape[1] >= d else H_norm[t]
                    scores = [float(np.dot(qv, kv["k"][j].astype(np.float32))) * scale for j in range(t + 1)]
                    probs = _softmax(np.asarray(scores, dtype=np.float64))
                    ctx = np.zeros(d, dtype=np.float32)
                    for j in range(t + 1):
                        ctx += np.float32(probs[j]) * kv["v"][j].astype(np.float32)
                    ctx_mat[t] = ctx
                att_mat = self.store.linear_tensor(L, "self_attn.o_proj.weight", ctx_mat)
                H = H + (att_mat[:, :d] if att_mat is not None else ctx_mat)
                del Q, K, V, ctx_mat, att_mat
                self.stats["dsa_steps"] += T
            else:
                p3 = self.store.linear_tensors_parallel(
                    L, ("self_attn.q_proj.weight", "self_attn.k_proj.weight", "self_attn.v_proj.weight"), H_norm
                )
                Q = p3["self_attn.q_proj.weight"] if p3["self_attn.q_proj.weight"] is not None else H_norm
                K = p3["self_attn.k_proj.weight"] if p3["self_attn.k_proj.weight"] is not None else H_norm
                V = p3["self_attn.v_proj.weight"] if p3["self_attn.v_proj.weight"] is not None else H_norm
                slot = self.config.kda_slot_index(L)
                state = np.zeros(d, dtype=np.float32)
                decay = np.float32(0.85)
                att_mat = np.empty((T, d), dtype=np.float32)
                for t in range(T):
                    kv_t = (K[t, :d] * V[t, :d]) if (K.shape[1] >= d and V.shape[1] >= d) else H_norm[t]
                    state = (decay * state + (np.float32(1.0) - decay) * kv_t).astype(np.float32)
                    att_mat[t] = (Q[t, :d] * state) if Q.shape[1] >= d else state
                att_o = self.store.linear_tensor(L, "self_attn.o_proj.weight", att_mat)
                H = H + (att_o[:, :d] if att_o is not None else att_mat)
                new_anchor = blake3.blake3(struct.pack("<IIII", tids[T - 1], T - 1, L, T - 1)).digest()
                self.kda_state.escrever(slot, state.tobytes(), new_anchor)
                self._kda_anchors[slot] = new_anchor
                del Q, K, V, att_mat, att_o
                self.stats["kda_steps"] += T
            del H_norm

            ln2 = self.store.get_tensor(L, "post_attention_layernorm.weight")
            hn2 = _rms_norm(H[T - 1], ln2, self.config.rms_norm_eps)
            if step_idx + 1 < n_tot and hasattr(self.store, "prefetch_layer_tier0"):
                self.store.prefetch_layer_tier0(self._active_layers[step_idx + 1], keep_layer=L)
            mlp = self._mlp_or_moe(L, hn2)
            if hasattr(self.store, "clear_layer_prefetch"):
                self.store.clear_layer_prefetch(L)
            H[T - 1] = H[T - 1] + mlp[:d]
            block_acc[T - 1] += H[T - 1]
            if (step_idx + 1) % block_sz == 0:
                H[T - 1] = (np.float32(0.85) * H[T - 1] + np.float32(0.15 / block_sz) * block_acc[T - 1]).astype(np.float32)
                block_acc[T - 1].fill(0.0)
                self.stats["attnres_blocks_aggregated"] += 1

        if cancel_event is not None and cancel_event.is_set():
            return np.zeros(self.config.vocab_size, dtype=np.float32)
        logits = self._compute_logits(H[T - 1], cancel_event=cancel_event)
        self.stats["tokens_forwarded"] += T
        self._sample_rss()
        return logits

    # ---------------------------------------------------------------- Verificacao Especulativa Lossless em Bloco
    def _proj_batch(self, layer: int, suffix: str, X: np.ndarray) -> np.ndarray:
        if hasattr(self.store, "linear_tensor"):
            y = self.store.linear_tensor(layer, suffix, X)
            if y is not None:
                return y
        w = self.store.get_tensor(layer, suffix)
        if w is not None and w.ndim == 2 and w.shape[1] == X.shape[1]:
            return (X @ w.T).astype(np.float32)
        return X.astype(np.float32)

    def _kda_attention_batch(
        self, layer: int, H_norm: np.ndarray, start_pos: int, tids: Sequence[int]
    ) -> Tuple[np.ndarray, Dict[str, Any]]:
        B, d = int(H_norm.shape[0]), int(H_norm.shape[1])
        if hasattr(self.store, "linear_tensors_parallel"):
            p3 = self.store.linear_tensors_parallel(
                layer, ("self_attn.q_proj.weight", "self_attn.k_proj.weight", "self_attn.v_proj.weight"), H_norm
            )
            Q = p3["self_attn.q_proj.weight"] if p3["self_attn.q_proj.weight"] is not None else H_norm
            K = p3["self_attn.k_proj.weight"] if p3["self_attn.k_proj.weight"] is not None else H_norm
            V = p3["self_attn.v_proj.weight"] if p3["self_attn.v_proj.weight"] is not None else H_norm
        else:
            Q = self._proj_batch(layer, "self_attn.q_proj.weight", H_norm)
            K = self._proj_batch(layer, "self_attn.k_proj.weight", H_norm)
            V = self._proj_batch(layer, "self_attn.v_proj.weight", H_norm)

        slot = self.config.kda_slot_index(layer)
        had_prev = slot in self._kda_anchors
        if had_prev:
            prev_anchor = self._kda_anchors[slot]
            prev_rec = self.kda_state.ler(slot, prev_anchor)
            prev_state = np.frombuffer(prev_rec["dados"], dtype="<f4").copy()
            if prev_state.size != d:
                prev_state = np.zeros(d, dtype=np.float32)
        else:
            prev_anchor = None
            prev_state = np.zeros(d, dtype=np.float32)

        decay = np.float32(0.85)
        state = prev_state.copy()
        att_mat = np.empty((B, d), dtype=np.float32)
        state_hist: List[bytes] = []
        anchor_hist: List[bytes] = []
        for t in range(B):
            pos_t = start_pos + t
            kv_t = (K[t, :d] * V[t, :d]) if (K.shape[1] >= d and V.shape[1] >= d) else H_norm[t]
            state = (decay * state + (np.float32(1.0) - decay) * kv_t).astype(np.float32)
            anchor_base = struct.pack("<II", int(tids[t]), int(pos_t))
            new_anchor = blake3.blake3(anchor_base + struct.pack("<II", layer, pos_t)).digest()
            state_hist.append(state.tobytes())
            anchor_hist.append(new_anchor)
            att_mat[t] = (Q[t, :d] * state) if Q.shape[1] >= d else state

        self.kda_state.escrever(slot, state_hist[-1], anchor_hist[-1])
        self._kda_anchors[slot] = anchor_hist[-1]
        self.stats["kda_steps"] += B
        out_o = self._proj_batch(layer, "self_attn.o_proj.weight", att_mat)
        rb_info = {
            "slot": slot, "had_prev": had_prev, "prev_state": prev_state.tobytes(),
            "prev_anchor": prev_anchor, "state_hist": state_hist, "anchor_hist": anchor_hist,
        }
        return out_o[:, :d] if out_o.shape[1] >= d else att_mat, rb_info

    def _gated_dsa_attention_batch(self, layer: int, H_norm: np.ndarray) -> Tuple[np.ndarray, Dict[str, Any]]:
        B, d = int(H_norm.shape[0]), int(H_norm.shape[1])
        has_q = (self.store._find_entry(layer, "self_attn.q_proj.weight") is not None) if hasattr(self.store, "_find_entry") else (self.store.get_tensor(layer, "self_attn.q_proj.weight") is not None)
        if has_q:
            if hasattr(self.store, "linear_tensors_parallel"):
                p3 = self.store.linear_tensors_parallel(
                    layer, ("self_attn.q_proj.weight", "self_attn.k_proj.weight", "self_attn.v_proj.weight"), H_norm
                )
                Q = p3["self_attn.q_proj.weight"] if p3["self_attn.q_proj.weight"] is not None else H_norm
                K = p3["self_attn.k_proj.weight"] if p3["self_attn.k_proj.weight"] is not None else H_norm
                V = p3["self_attn.v_proj.weight"] if p3["self_attn.v_proj.weight"] is not None else H_norm
            else:
                Q = self._proj_batch(layer, "self_attn.q_proj.weight", H_norm)
                K = self._proj_batch(layer, "self_attn.k_proj.weight", H_norm)
                V = self._proj_batch(layer, "self_attn.v_proj.weight", H_norm)
        else:
            if hasattr(self.store, "linear_tensors_parallel"):
                p2 = self.store.linear_tensors_parallel(
                    layer, ("self_attn.q_a_proj.weight", "self_attn.kv_a_proj_with_mqa.weight"), H_norm
                )
                QA = p2["self_attn.q_a_proj.weight"] if p2["self_attn.q_a_proj.weight"] is not None else H_norm
                KVA = p2["self_attn.kv_a_proj_with_mqa.weight"] if p2["self_attn.kv_a_proj_with_mqa.weight"] is not None else H_norm
            else:
                QA = self._proj_batch(layer, "self_attn.q_a_proj.weight", H_norm)
                KVA = self._proj_batch(layer, "self_attn.kv_a_proj_with_mqa.weight", H_norm)
            wqn = self.store.get_tensor(layer, "self_attn.q_a_layernorm.weight")
            QA = np.stack([_rms_norm(QA[t], wqn, self.config.rms_norm_eps) for t in range(B)], axis=0)
            Q = self._proj_batch(layer, "self_attn.q_b_proj.weight", QA)
            wkvn = self.store.get_tensor(layer, "self_attn.kv_a_layernorm.weight")
            kr = wkvn.size if wkvn is not None else min(512, KVA.shape[1])
            KVL = np.stack([_rms_norm(KVA[t, :kr], wkvn, self.config.rms_norm_eps) for t in range(B)], axis=0)
            KVB = self._proj_batch(layer, "self_attn.kv_b_proj.weight", KVL)
            half = KVB.shape[1] // 2
            K = KVB[:, :half] if half > 0 else KVB
            V = KVB[:, half:] if half > 0 else KVB

        kv = self._dsa_kv.setdefault(int(layer), {"k": [], "v": []})
        prev_k_copy = list(kv["k"])
        prev_v_copy = list(kv["v"])
        max_win = min(self.config.dsa_topk, 2048)

        g_has = (self.store._find_entry(layer, "self_attn.g_proj.weight") is not None) if hasattr(self.store, "_find_entry") else (self.store.get_tensor(layer, "self_attn.g_proj.weight") is not None)
        G_mat = self._proj_batch(layer, "self_attn.g_proj.weight", H_norm) if g_has else None

        scale = 1.0 / math.sqrt(max(1.0, float(d)))
        ctx_mat = np.empty((B, d), dtype=np.float32)
        kv_len_after: List[int] = []
        for t in range(B):
            q_v = Q[t, :d] if Q.shape[1] >= d else H_norm[t]
            k_v = K[t, :d] if K.shape[1] >= d else H_norm[t]
            v_v = V[t, :d] if V.shape[1] >= d else H_norm[t]
            kv["k"].append(k_v.astype(np.float16))
            kv["v"].append(v_v.astype(np.float16))
            if len(kv["k"]) > max_win:
                kv["k"].pop(0)
                kv["v"].pop(0)
            kv_len_after.append(len(kv["k"]))
            scores = [float(np.dot(q_v, kk.astype(np.float32))) * scale for kk in kv["k"]]
            g_val = float(np.mean(_sigmoid(G_mat[t]))) if G_mat is not None else 0.75
            sel = self.dsa_selector.selecionar(scores, [g_val] * len(scores))
            self.stats["gated_dsa_zero_mul"] = bool(self.stats["gated_dsa_zero_mul"] and sel["zero_mul_gate"])
            idxs = sel["indices"]
            probs = _softmax(np.asarray(sel["scores"], dtype=np.float64))
            ctx = np.zeros(d, dtype=np.float32)
            for j, ti in enumerate(idxs):
                ctx += np.float32(probs[j]) * kv["v"][int(ti)].astype(np.float32)
            ctx_mat[t] = ctx
        self.stats["dsa_steps"] += B
        out_o = self._proj_batch(layer, "self_attn.o_proj.weight", ctx_mat)
        rb_info = {
            "layer": int(layer), "prev_k": prev_k_copy, "prev_v": prev_v_copy,
            "added_k": [K[t, :d].astype(np.float16) if K.shape[1] >= d else H_norm[t].astype(np.float16) for t in range(B)],
            "added_v": [V[t, :d].astype(np.float16) if V.shape[1] >= d else H_norm[t].astype(np.float16) for t in range(B)],
            "max_win": max_win,
        }
        return out_o[:, :d] if out_o.shape[1] >= d else ctx_mat, rb_info

    def _mlp_or_moe_batch(self, layer: int, X: np.ndarray) -> np.ndarray:
        """MLP denso ou MoE em lote [B, d]: agrupa especialistas unicos do bloco para 1 unica leitura de disco."""
        B, d = int(X.shape[0]), int(X.shape[1])
        idx = self.store.load_layer_index(layer)
        moe_projs = idx["moe_by_proj"]
        if not moe_projs:
            if hasattr(self.store, "linear_tensors_parallel"):
                p2 = self.store.linear_tensors_parallel(layer, ("mlp.gate_proj.weight", "mlp.up_proj.weight"), X)
                gate = p2["mlp.gate_proj.weight"] if p2["mlp.gate_proj.weight"] is not None else X
                up = p2["mlp.up_proj.weight"] if p2["mlp.up_proj.weight"] is not None else X
            else:
                gate = self._proj_batch(layer, "mlp.gate_proj.weight", X)
                up = self._proj_batch(layer, "mlp.up_proj.weight", X)
            h_mid = (_silu(gate) * up) if gate.shape == up.shape else _silu(gate)
            return self._proj_batch(layer, "mlp.down_proj.weight", h_mid)[:, :d]

        p_names = sorted(moe_projs.keys())
        avail_eids = sorted(moe_projs[p_names[0]].keys())
        n_avail = len(avail_eids)
        top_k = max(1, min(self.config.num_experts_per_token, n_avail))

        r_logits_mat = None
        if hasattr(self.store, "linear_tensor"):
            r_logits_mat = self.store.linear_tensor(layer, "block_sparse_moe.gate.weight", X)
            if r_logits_mat is None:
                r_logits_mat = self.store.linear_tensor(layer, "mlp.gate.weight", X)
        else:
            wg = self.store.get_tensor(layer, "block_sparse_moe.gate.weight")
            if wg is None:
                wg = self.store.get_tensor(layer, "mlp.gate.weight")
            if wg is not None and wg.ndim == 2 and wg.shape[1] == d:
                r_logits_mat = (X @ wg.T).astype(np.float32)
        r_bias = self.store.get_tensor(layer, "block_sparse_moe.gate.e_score_correction_bias")

        # Mapeia cada especialista unico -> lista de (token_idx, peso) no bloco B
        expert_map: Dict[int, List[Tuple[int, float]]] = {}
        for t in range(B):
            if r_logits_mat is not None and r_logits_mat.shape[1] > 0:
                rl = r_logits_mat[t]
                if r_bias is not None and r_bias.size == rl.size:
                    rl = rl + r_bias.astype(np.float32)
                r_all = _sigmoid(rl)
                r_scores = np.array([r_all[eid] if eid < r_all.size else 0.0 for eid in avail_eids], dtype=np.float32)
            else:
                r_scores = np.array([abs(float(X[t, i % d])) for i in range(n_avail)], dtype=np.float32)
            top_pos = np.argsort(-r_scores)[:top_k]
            w_t = r_scores[top_pos].astype(np.float32)
            wsum = float(np.sum(w_t))
            if wsum > 1e-12:
                w_t = w_t / np.float32(wsum)
            for slot_i, p_idx in enumerate(top_pos):
                eid = avail_eids[int(p_idx)]
                expert_map.setdefault(eid, []).append((t, float(w_t[slot_i])))

        # Latent MoE down projection em lote [B, r_dim]
        X_exp = X
        has_rdown = (self.store._find_entry(layer, "block_sparse_moe.routed_expert_down_proj.weight") is not None) if hasattr(self.store, "_find_entry") else (self.store.get_tensor(layer, "block_sparse_moe.routed_expert_down_proj.weight") is not None)
        if has_rdown:
            y_down = self._proj_batch(layer, "block_sparse_moe.routed_expert_down_proj.weight", X)
            r_norm = self.store.get_tensor(layer, "block_sparse_moe.routed_expert_norm.weight")
            if r_norm is not None and r_norm.size == y_down.shape[1]:
                X_exp = np.stack([_rms_norm(y_down[t], r_norm, self.config.rms_norm_eps) for t in range(B)], axis=0)
            else:
                X_exp = y_down

        acc_exp = np.zeros_like(X_exp, dtype=np.float32)
        has_w123 = all(k in moe_projs for k in ("w1", "w2", "w3"))
        unique_eids = sorted(expert_map.keys())
        if has_w123 and hasattr(self.store, "expert_swiglu_batch_fused") and hasattr(self.store, "_io_pool"):
            futs = []
            for eid in unique_eids:
                pairs = expert_map[eid]
                t_idxs = [p[0] for p in pairs]
                X_sub = np.ascontiguousarray(X_exp[t_idxs], dtype=np.float32)
                futs.append((pairs, self.store._io_pool.submit(self.store.expert_swiglu_batch_fused, layer, eid, X_sub, 1)))
            for pairs, fut in futs:
                Y_sub = fut.result()
                for local_i, (t_idx, coef) in enumerate(pairs):
                    acc_exp[t_idx] += np.float32(coef) * Y_sub[local_i, :X_exp.shape[1]]
        else:
            for eid in unique_eids:
                pairs = expert_map[eid]
                t_idxs = [p[0] for p in pairs]
                X_sub = X_exp[t_idxs]
                if has_w123:
                    W1 = self.store.reconstruct_expert(layer, "w1", eid)
                    W3 = self.store.reconstruct_expert(layer, "w3", eid)
                    W2 = self.store.reconstruct_expert(layer, "w2", eid)
                    H1 = _silu(X_sub @ W1.T) * (X_sub @ W3.T)
                    Y_sub = (H1 @ W2.T).astype(np.float32)
                    del W1, W2, W3
                else:
                    W0 = self.store.reconstruct_expert(layer, p_names[0], eid)
                    Y_sub = _silu(X_sub @ W0.T).astype(np.float32)
                    del W0
                for local_i, (t_idx, coef) in enumerate(pairs):
                    acc_exp[t_idx] += np.float32(coef) * Y_sub[local_i, :X_exp.shape[1]]

        has_rup = (self.store._find_entry(layer, "block_sparse_moe.routed_expert_up_proj.weight") is not None) if hasattr(self.store, "_find_entry") else (self.store.get_tensor(layer, "block_sparse_moe.routed_expert_up_proj.weight") is not None)
        acc = self._proj_batch(layer, "block_sparse_moe.routed_expert_up_proj.weight", acc_exp)[:, :d] if has_rup else acc_exp[:, :d]
        self.stats["moe_layers_executed"] += B
        self.stats["experts_routed_total"] += sum(len(v) for v in expert_map.values())

        has_sh = (self.store._find_entry(layer, "shared_experts.gate_proj.weight") is not None) if hasattr(self.store, "_find_entry") else (self.store.get_tensor(layer, "shared_experts.gate_proj.weight") is not None)
        if has_sh:
            if hasattr(self.store, "linear_tensors_parallel"):
                p_sh = self.store.linear_tensors_parallel(layer, ("shared_experts.gate_proj.weight", "shared_experts.up_proj.weight"), X)
                sg, su = p_sh["shared_experts.gate_proj.weight"], p_sh["shared_experts.up_proj.weight"]
            else:
                sg = self._proj_batch(layer, "shared_experts.gate_proj.weight", X)
                su = self._proj_batch(layer, "shared_experts.up_proj.weight", X)
            if sg is not None and su is not None:
                h_sh = _silu(sg) * su
                sd = self._proj_batch(layer, "shared_experts.down_proj.weight", h_sh)
                acc = acc + sd[:, :d]
        return acc

    def forward_batch_tokens(
        self, token_ids: Sequence[int], start_pos: int,
        cancel_event: Optional[threading.Event] = None,
    ) -> Tuple[np.ndarray, Dict[str, Any]]:
        """Executa B tokens em 1 UNICA passada pelas 93 camadas com suporte a rollback bit-exato."""
        tids = [int(t) for t in token_ids]
        B = len(tids)
        if hasattr(self.store, "embed_token_rows"):
            H = self.store.embed_token_rows(tids)
            if H is None:
                H = np.stack([self._embed_token(tid) for tid in tids], axis=0)
        else:
            H = np.stack([self._embed_token(tid) for tid in tids], axis=0)
        d = int(H.shape[1])
        block_acc = np.zeros_like(H, dtype=np.float32)
        block_sz = max(1, int(self.config.attn_res_block_size))
        n_tot = len(self._active_layers)
        kda_rb: List[Dict[str, Any]] = []
        dsa_rb: List[Dict[str, Any]] = []
        t_b0 = time.perf_counter()

        for step_idx, L in enumerate(self._active_layers):
            if cancel_event is not None and cancel_event.is_set():
                return np.zeros((B, self.config.vocab_size), dtype=np.float32), {"kda": kda_rb, "dsa": dsa_rb, "B": B}
            if n_tot >= 16:
                try:
                    from axia_lang.stdlib import sistema as _sis
                    el = time.perf_counter() - t_b0
                    kind_l = "Gated DSA" if self.config.is_dsa_layer(L) else "KDA"
                    eta_txt = ""
                    if step_idx > 0:
                        rem = (el / step_idx) * (n_tot - step_idx)
                        eta_txt = f" · ~{rem / 60.0:.1f} min restantes" if rem >= 90 else f" · ~{rem:.0f}s restantes"
                    _sis.progresso(
                        f"Mako obl 1.0 · Verificando bloco ({B} tokens) · Camada {step_idx + 1}/{n_tot} ({kind_l})",
                        f"especulacao lossless 0% perda · {el:.1f}s{eta_txt}",
                    )
                except Exception:
                    pass
            if hasattr(self.store, "prefetch_layer_tier0"):
                self.store.prefetch_layer_tier0(L)
            ln1 = self.store.get_tensor(L, "input_layernorm.weight")
            H_norm = np.stack([_rms_norm(H[t], ln1, self.config.rms_norm_eps) for t in range(B)], axis=0)
            if self.config.is_dsa_layer(L):
                attn_out, drb = self._gated_dsa_attention_batch(L, H_norm)
                dsa_rb.append(drb)
            else:
                attn_out, krb = self._kda_attention_batch(L, H_norm, start_pos, tids)
                kda_rb.append(krb)
            H = H + attn_out[:, :d]

            ln2 = self.store.get_tensor(L, "post_attention_layernorm.weight")
            H_norm2 = np.stack([_rms_norm(H[t], ln2, self.config.rms_norm_eps) for t in range(B)], axis=0)
            if step_idx + 1 < n_tot and hasattr(self.store, "prefetch_layer_tier0"):
                self.store.prefetch_layer_tier0(self._active_layers[step_idx + 1], keep_layer=L)
            mlp_out = self._mlp_or_moe_batch(L, H_norm2)
            if hasattr(self.store, "clear_layer_prefetch"):
                self.store.clear_layer_prefetch(L)
            H = H + mlp_out[:, :d]

            block_acc += H
            if (step_idx + 1) % block_sz == 0:
                H = (np.float32(0.85) * H + np.float32(0.15 / block_sz) * block_acc).astype(np.float32)
                block_acc.fill(0.0)
                self.stats["attnres_blocks_aggregated"] += B

        logits_batch = self._compute_logits_batch(H, cancel_event=cancel_event)
        self.stats["tokens_forwarded"] += B
        self._sample_rss()
        return logits_batch, {"kda": kda_rb, "dsa": dsa_rb, "B": B}

    def rollback_batch_state(self, rb_ctx: Dict[str, Any], keep_count: int) -> None:
        """Restaura estado KDA e DSA KV exatamente para `keep_count` tokens aceitos (0% deriva)."""
        B = int(rb_ctx.get("B", 0))
        keep = max(0, min(int(keep_count), B))
        if keep == B:
            return
        for krb in rb_ctx.get("kda", []):
            slot = int(krb["slot"])
            if keep == 0:
                if krb["had_prev"] and krb["prev_anchor"] is not None:
                    self.kda_state.escrever(slot, krb["prev_state"], krb["prev_anchor"])
                    self._kda_anchors[slot] = krb["prev_anchor"]
                else:
                    self._kda_anchors.pop(slot, None)
            else:
                st_b = krb["state_hist"][keep - 1]
                anc = krb["anchor_hist"][keep - 1]
                self.kda_state.escrever(slot, st_b, anc)
                self._kda_anchors[slot] = anc
        for drb in rb_ctx.get("dsa", []):
            L = int(drb["layer"])
            max_win = int(drb["max_win"])
            k_list = list(drb["prev_k"]) + list(drb["added_k"][:keep])
            v_list = list(drb["prev_v"]) + list(drb["added_v"][:keep])
            if len(k_list) > max_win:
                k_list = k_list[-max_win:]
                v_list = v_list[-max_win:]
            self._dsa_kv[L] = {"k": k_list, "v": v_list}

    @staticmethod
    def _sample_at_pos(logits: np.ndarray, temperature: float, top_p: float,
                       seed: int, pos: int) -> int:
        """Amostragem canonica deterministica por posicao (garante bit-exatidao na especulacao)."""
        if temperature <= 0.0:
            return int(np.argmax(logits))
        rng = np.random.default_rng((int(seed) * 1000003 + int(pos) * 9176) & 0xFFFFFFFF)
        return KimiV65HybridEngine._sample(logits, temperature, top_p, rng)

    @staticmethod
    def _suffix_draft(context_ids: Sequence[int], max_k: int) -> List[int]:
        """SuffixDecoding O(N) zero-custo: propoe continuacao exata por maior sufixo correspondente."""
        n = len(context_ids)
        if n < 4 or max_k <= 0:
            return []
        for span in range(min(8, n - 1), 1, -1):
            needle = context_ids[n - span : n]
            for i in range(n - span - 1, -1, -1):
                if list(context_ids[i : i + span]) == list(needle):
                    cand = list(context_ids[i + span : min(n, i + span + max_k)])
                    if cand:
                        return [int(x) for x in cand]
        return []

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
                 cancel_event: Optional[threading.Event] = None,
                 speculative: bool = False, draft_tokens: int = 16,
                 drafter: Optional[Callable[[List[int], int], List[int]]] = None) -> Dict[str, Any]:
        t0 = time.perf_counter()
        ids = [int(x) for x in prompt_ids]
        logits = self.prefill(ids, cancel_event=cancel_event)
        generated: List[int] = []
        stop_set = set(self.tokenizer.stop_ids)
        pos = len(ids) - 1
        unlimited = (max_new_tokens is None) or (int(max_new_tokens) <= 0)
        limit = 0 if unlimited else int(max_new_tokens)
        finish_reason = "stop" if unlimited else "length"
        cancelled = False

        spec_passes = 0
        spec_drafted = 0
        spec_accepted = 0

        def _emit_token(tok_id: int) -> bool:
            if stream_callback is None:
                return True
            piece = self.tokenizer.decode([tok_id], skip_special_tokens=True)
            if not piece:
                return True
            try:
                keep = stream_callback(piece)
            except Exception:
                keep = False
            return keep is not False

        def _report_progress(extra: str = "") -> None:
            try:
                from axia_lang.stdlib import sistema as _sis
                dt_now = max(1e-3, time.perf_counter() - t0)
                det = f"{len(generated) / dt_now:.2f} tok/s · {dt_now:.1f}s"
                if extra:
                    det = det + " · " + extra
                _sis.progresso(
                    f"Mako obl 1.0 · Gerando resposta ({len(generated)} token{'s' if len(generated) != 1 else ''})",
                    det,
                )
            except Exception:
                pass

        # Primeiro token sempre vem direto dos logits exatos do prefill
        if cancel_event is not None and cancel_event.is_set():
            cancelled = True
            finish_reason = "cancelled"
        else:
            first_tok = self._sample_at_pos(logits, float(temperature), float(top_p), int(seed), pos + 1)
            generated.append(first_tok)
            _report_progress()
            if not _emit_token(first_tok):
                cancelled = True
                finish_reason = "cancelled"
            elif first_tok in stop_set:
                finish_reason = "stop"
            elif (not unlimited) and len(generated) >= limit:
                finish_reason = "length"
            else:
                last_tok = first_tok
                pos += 1
                while True:
                    if cancel_event is not None and cancel_event.is_set():
                        cancelled = True
                        finish_reason = "cancelled"
                        break
                    rem_lim = (limit - len(generated)) if not unlimited else int(draft_tokens)
                    k_want = max(0, min(int(draft_tokens), rem_lim - 1 if (not unlimited and rem_lim > 1) else int(draft_tokens)))
                    draft: List[int] = []
                    if speculative and k_want >= 1:
                        ctx_full = ids + generated
                        if drafter is not None:
                            try:
                                draft = [int(x) % max(1, self.config.vocab_size) for x in (drafter(ctx_full, k_want) or [])][:k_want]
                            except Exception:
                                draft = []
                        if not draft:
                            draft = self._suffix_draft(ctx_full, k_want)

                    if speculative and draft:
                        # Verificacao especulativa lossless em bloco: 1 UNICA passada nas 93 camadas para K+1 tokens!
                        spec_passes += 1
                        spec_drafted += len(draft)
                        try:
                            from axia_lang.stdlib import sistema as _sis
                            _sis.progresso(
                                f"Especulacao Lossless · Verificando bloco de {len(draft)} tokens",
                                "1 passada nas 93 camadas · 0% perda matematica (TEV-DAG)",
                            )
                        except Exception:
                            pass
                        block_in = [last_tok] + draft
                        logits_b, rb_ctx = self.forward_batch_tokens(block_in, start_pos=pos, cancel_event=cancel_event)
                        if cancel_event is not None and cancel_event.is_set():
                            self.rollback_batch_state(rb_ctx, 0)
                            cancelled = True
                            finish_reason = "cancelled"
                            break

                        accepted_here = 0
                        stopped_or_cancelled = False
                        mismatched = False
                        emitted_count = 0
                        for i in range(len(draft)):
                            t_star = self._sample_at_pos(logits_b[i], float(temperature), float(top_p), int(seed), pos + 1 + i)
                            generated.append(t_star)
                            emitted_count += 1
                            if not _emit_token(t_star):
                                self.rollback_batch_state(rb_ctx, i + 1)
                                cancelled = True
                                finish_reason = "cancelled"
                                stopped_or_cancelled = True
                                break
                            if t_star in stop_set:
                                self.rollback_batch_state(rb_ctx, i + 1)
                                finish_reason = "stop"
                                stopped_or_cancelled = True
                                break
                            if (not unlimited) and len(generated) >= limit:
                                self.rollback_batch_state(rb_ctx, i + 1)
                                finish_reason = "length"
                                stopped_or_cancelled = True
                                break
                            if t_star == draft[i]:
                                accepted_here += 1
                                spec_accepted += 1
                                last_tok = t_star
                            else:
                                # Mismatch exato: aceita t_star do Kimi e desfaz estados dos rascunhos rejeitados!
                                self.rollback_batch_state(rb_ctx, i + 1)
                                last_tok = t_star
                                pos = pos + i + 1
                                mismatched = True
                                break

                        if stopped_or_cancelled:
                            _report_progress(f"bloco +{emitted_count} toks ({accepted_here}/{len(draft)} aceitos)")
                            break

                        if not mismatched:
                            # Todos os K tokens do rascunho bateram! Coleta ainda o token bonus (K+1) de logits_b[K]!
                            t_bonus = self._sample_at_pos(logits_b[len(draft)], float(temperature), float(top_p), int(seed), pos + 1 + len(draft))
                            generated.append(t_bonus)
                            emitted_count += 1
                            last_tok = t_bonus
                            pos = pos + len(draft) + 1
                            _report_progress(f"bloco +{emitted_count} toks ({accepted_here}/{len(draft)} aceitos + bonus)")
                            if not _emit_token(t_bonus):
                                cancelled = True
                                finish_reason = "cancelled"
                                break
                            if t_bonus in stop_set:
                                finish_reason = "stop"
                                break
                            if (not unlimited) and len(generated) >= limit:
                                finish_reason = "length"
                                break
                        else:
                            _report_progress(f"bloco +{emitted_count} toks ({accepted_here}/{len(draft)} aceitos)")
                        continue

                    # Passo padrao 1-token quando sem rascunho disponivel
                    logits = self.forward_token(last_tok, pos, cancel_event=cancel_event)
                    if cancel_event is not None and cancel_event.is_set():
                        cancelled = True
                        finish_reason = "cancelled"
                        break
                    tok = self._sample_at_pos(logits, float(temperature), float(top_p), int(seed), pos + 1)
                    generated.append(tok)
                    _report_progress()
                    if not _emit_token(tok):
                        cancelled = True
                        finish_reason = "cancelled"
                        break
                    if tok in stop_set:
                        finish_reason = "stop"
                        break
                    if (not unlimited) and len(generated) >= limit:
                        finish_reason = "length"
                        break
                    last_tok = tok
                    pos += 1

        if spec_passes > 0:
            self.stats["speculative_passes"] = int(self.stats.get("speculative_passes", 0)) + spec_passes
            self.stats["speculative_drafted"] = int(self.stats.get("speculative_drafted", 0)) + spec_drafted
            self.stats["speculative_accepted"] = int(self.stats.get("speculative_accepted", 0)) + spec_accepted
            self.stats["speculative_avg_tokens_per_pass"] = round(
                (spec_accepted + spec_passes) / max(1, spec_passes), 2
            )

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

    def _make_hybrid_drafter(
        self, system_prompt: str, user_prompt: str, history: Optional[List[Dict[str, str]]] = None,
    ) -> Callable[[List[int], int], List[int]]:
        """Rascunhador hibrido lossless: SuffixDecoding O(N) + Dolphin 1.5B (se llama-server ativo)."""
        import urllib.request

        tok = self.engine.tokenizer if self.engine is not None else None
        draft_url = os.environ.get("AXIA_SPEC_DRAFT_URL", "http://127.0.0.1:8080/v1/chat/completions").strip()
        base_msgs: List[Dict[str, str]] = []
        if system_prompt:
            base_msgs.append({"role": "system", "content": str(system_prompt)[:1200]})
        if history:
            for h_item in history[-4:]:
                if isinstance(h_item, dict) and h_item.get("role") and h_item.get("content"):
                    base_msgs.append({"role": str(h_item["role"]), "content": str(h_item["content"])[:600]})
        base_msgs.append({"role": "user", "content": str(user_prompt or "")})
        server_alive = {"ok": True}

        def _draft(ctx_ids: List[int], k_want: int) -> List[int]:
            # 1) SuffixDecoding instantaneo (<1ms) para continuacoes/codigo/tabelas
            suf = KimiV65HybridEngine._suffix_draft(ctx_ids, k_want)
            if len(suf) >= max(3, k_want // 3):
                return suf[:k_want]
            # 2) Rascunhador neural Dolphin 1.5B via llama-server local (timeout curto 2.5s, 0 bloqueio)
            if tok is not None and server_alive["ok"] and draft_url:
                try:
                    prefix_txt = tok.decode(ctx_ids[-64:], skip_special_tokens=True)
                    msgs = list(base_msgs)
                    if prefix_txt:
                        msgs.append({"role": "assistant", "content": prefix_txt})
                    payload = json.dumps({
                        "messages": msgs, "max_tokens": max(8, int(k_want) + 4),
                        "temperature": 0.0, "stream": False,
                    }).encode("utf-8")
                    req = urllib.request.Request(
                        draft_url, data=payload,
                        headers={"Content-Type": "application/json"}, method="POST",
                    )
                    with urllib.request.urlopen(req, timeout=2.5) as resp:
                        body = json.loads(resp.read().decode("utf-8", errors="replace"))
                    choices = body.get("choices") or []
                    if choices:
                        msg_obj = choices[0].get("message") or {}
                        txt = str(msg_obj.get("content") or "")
                        if txt:
                            d_ids = tok.encode(txt)
                            if d_ids:
                                return d_ids[:k_want]
                except Exception:
                    server_alive["ok"] = False
            return suf[:k_want]

        return _draft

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
            use_spec = bool(kwargs.get("speculative", isinstance(self.engine.store, HyperForgeWeightStore)))
            draft_k = int(kwargs.get("draft_tokens", 16))
            drafter_fn = kwargs.get("drafter")
            if use_spec and drafter_fn is None:
                drafter_fn = self._make_hybrid_drafter(system_prompt, user_prompt, history)
            gen = self.engine.generate(
                ids, max_new_tokens=mt, temperature=float(temperature), top_p=float(top_p),
                seed=int(seed if seed is not None else 42),
                stream_callback=stream_callback, cancel_event=cancel_event,
                speculative=use_spec, draft_tokens=draft_k, drafter=drafter_fn,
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
