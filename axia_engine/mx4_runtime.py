"""Axia Engine MX4 — cartucho `.axk3.axpkg` paginado 256 KiB selado BLAKE3 + leitura LRU <= 200 MiB.

Formato:
  página 0 (256 KiB): header selado (magic AXK3PK01, versão, JSON manifest, BLAKE3(area))
  páginas seguintes: uma seção selada por tensor (pack_pages com magic AXT3 + rANS bit-exato),
  alinhada a 256 KiB; o manifest registra first_page/pages/raw/comp Blake3.
"""
from __future__ import annotations

import gc
import hashlib
import json
import math
import os
import struct
import threading
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np

PAGE_SIZE = 256 * 1024
SEAL_BYTES = 32
HEADER_MAGIC = b"AXK3PK01"
SECTION_MAGIC = b"AXT3"
HEADER_VERSION = 1
PAGE_HDR = 16
PAGE_DATA_FIRST = PAGE_SIZE - SEAL_BYTES - PAGE_HDR
PAGE_DATA_REST = PAGE_SIZE - SEAL_BYTES
CACHE_BUDGET_MAX_MIB = 200
CACHE_BUDGET_DEFAULT_MIB = 192
# Padrão do motor de inferência: 136 MiB de cache quente (<= 50% pinado +
# >= 50% janela LRU/prefetch) com baseline sem tokenizer (~33 MB) mantém o
# RSS total do processo <= 200 MiB com margem segura.
ENGINE_CACHE_DEFAULT_MIB = 136
PINNED_MAX_FRACTION = 0.5


class TamperError(RuntimeError):
    pass


def b3_digest(data: bytes) -> bytes:
    """BLAKE3 canônico; usa wheel blake3 (rápido) com fallback merkle_abt."""
    try:
        import blake3  # type: ignore
        return blake3.blake3(data).digest()
    except Exception:
        from axia_lang import merkle_abt
        return merkle_abt.blake3_digest(data)


def b3_hex(data: bytes) -> str:
    return b3_digest(data).hex()


def pack_sealed_pages(payload: bytes, magic: bytes = SECTION_MAGIC) -> bytes:
    """Idêntico a shardstream_k31.pack_pages, mas com BLAKE3 acelerado."""
    header = magic + len(payload).to_bytes(8, "little") + (0).to_bytes(4, "little")
    pages: List[bytes] = []
    pos = 0
    first = True
    while pos < len(payload) or first:
        cap = PAGE_DATA_FIRST if first else PAGE_DATA_REST
        chunk = payload[pos:pos + cap]
        pos += len(chunk)
        area = bytearray(PAGE_SIZE - SEAL_BYTES)
        if first:
            area[:PAGE_HDR] = header
            area[PAGE_HDR:PAGE_HDR + len(chunk)] = chunk
            first = False
        else:
            area[:len(chunk)] = chunk
        seal = b3_digest(bytes(area))
        pages.append(bytes(area) + seal)
        if pos >= len(payload) and not first:
            break
    blob = b"".join(pages)
    assert len(blob) % PAGE_SIZE == 0
    return blob


def verify_sealed_pages(blob: bytes, magic: bytes = SECTION_MAGIC) -> Dict[str, Any]:
    aligned = len(blob) % PAGE_SIZE == 0 and len(blob) >= PAGE_SIZE
    if not aligned:
        return {"ok": False, "aligned": False, "pages": 0, "seals_ok": False, "erro": "nao alinhado a 256 KiB"}
    pages = len(blob) // PAGE_SIZE
    seals_ok = True
    for i in range(pages):
        page = blob[i * PAGE_SIZE:(i + 1) * PAGE_SIZE]
        if page[PAGE_SIZE - SEAL_BYTES:] != b3_digest(page[:PAGE_SIZE - SEAL_BYTES]):
            seals_ok = False
            break
    first = blob[:PAGE_HDR]
    return {"ok": bool(seals_ok and first[:4] == magic), "aligned": True, "pages": pages,
            "seals_ok": seals_ok, "magic_ok": first[:4] == magic,
            "payload_len": int.from_bytes(first[4:12], "little"), "bytes": len(blob)}


def unpack_sealed_pages(blob: bytes, magic: bytes = SECTION_MAGIC) -> bytes:
    v = verify_sealed_pages(blob, magic)
    if not v["ok"]:
        raise TamperError("container selado invalido: " + str(v))
    out = bytearray()
    for i in range(v["pages"]):
        page = blob[i * PAGE_SIZE:(i + 1) * PAGE_SIZE]
        area = page[:PAGE_SIZE - SEAL_BYTES]
        out += area[PAGE_HDR:] if i == 0 else area
    return bytes(out[:v["payload_len"]])


class PagedAxpkgReader:
    """Leitor paginado 256 KiB com verificação BLAKE3 por página e cache LRU estrito."""

    def __init__(self, path: Any, cache_budget_mib: int = CACHE_BUDGET_DEFAULT_MIB,
                 pin_pages: Optional[Iterable[int]] = None):
        if cache_budget_mib > CACHE_BUDGET_MAX_MIB:
            raise ValueError(f"cache_budget_mib={cache_budget_mib} excede o teto estrito de {CACHE_BUDGET_MAX_MIB} MiB")
        self.path = Path(path)
        self.cache_budget_mib = int(cache_budget_mib)
        self.cache_budget_bytes = int(cache_budget_mib) * 1024 * 1024
        self._cache: "OrderedDict[int, bytes]" = OrderedDict()
        self._cache_bytes = 0
        self._lock = threading.RLock()
        self._verified_tensors: set = set()
        self.stats = {"page_hits": 0, "page_misses": 0, "evictions": 0, "bytes_read_disk": 0,
                      "tamper_errors": 0, "tensors_read": 0, "rans_decodes": 0,
                      "prefetch_loaded": 0}
        self.file_size = self.path.stat().st_size
        self.page_count = self.file_size // PAGE_SIZE
        if self.file_size % PAGE_SIZE != 0 or self.page_count < 1:
            raise TamperError("arquivo .axpkg nao alinhado a 256 KiB")
        with self.path.open("rb") as f:
            header_page = f.read(PAGE_SIZE)
        if len(header_page) != PAGE_SIZE:
            raise TamperError("header page truncada")
        seal = header_page[PAGE_SIZE - SEAL_BYTES:]
        area = header_page[:PAGE_SIZE - SEAL_BYTES]
        if seal != b3_digest(area):
            self.stats["tamper_errors"] += 1
            raise TamperError("selo BLAKE3 invalido na pagina de header")
        if area[:8] != HEADER_MAGIC:
            raise TamperError("magic de header invalido")
        ver, jlen = struct.unpack("<II", area[8:16])
        if ver != HEADER_VERSION:
            raise TamperError(f"versao de header nao suportada: {ver}")
        try:
            self.manifest = json.loads(area[16:16 + jlen].decode("utf-8"))
        except Exception as exc:
            raise TamperError(f"manifest JSON invalido: {exc}")
        self.header_blake3 = seal.hex()
        self.tensors = {t["name"]: t for t in self.manifest.get("tensors", [])}
        self._per_page_area = PAGE_SIZE - SEAL_BYTES
        self.capacity_pages = self.cache_budget_bytes // self._per_page_area
        self.max_pinned_pages = int(self.capacity_pages * PINNED_MAX_FRACTION)
        self._pinned: set = set()
        for p in (pin_pages or []):
            p = int(p)
            if p < 1 or p >= self.page_count:
                raise ValueError(f"pagina fixada invalida: {p} (validas: 1..{self.page_count - 1})")
            self._pinned.add(p)
        if len(self._pinned) > self.max_pinned_pages:
            raise ValueError(
                f"paginas fixadas ({len(self._pinned)}) excedem 50% da cache "
                f"({self.max_pinned_pages} de {self.capacity_pages} paginas)")
        if len(self._pinned) * self._per_page_area > self.cache_budget_bytes:
            raise ValueError(
                f"paginas fixadas ({len(self._pinned)}) excedem cache_budget_mib={cache_budget_mib}")
        self.pin_plan = {"pinned_pages": len(self._pinned), "cache_budget_mib": self.cache_budget_mib,
                         "capacity_pages": self.capacity_pages,
                         "max_pinned_pages": self.max_pinned_pages,
                         "lru_capacity_pages": self.capacity_pages - len(self._pinned)}
        # v0.6.6: file handle persistente protegido por lock leve (evita open/close por página)
        self._io_lock = threading.RLock()
        self._fh = self.path.open("rb")
        self._open_count = 1

    def close(self) -> None:
        with getattr(self, "_io_lock", threading.RLock()):
            fh = getattr(self, "_fh", None)
            self._fh = None
            if fh is not None:
                try:
                    fh.close()
                except Exception:
                    pass

    def __del__(self) -> None:
        try:
            self.close()
        except Exception:
            pass

    def _read_page_uncached(self, page_idx: int) -> bytes:
        if page_idx < 0 or page_idx >= self.page_count:
            raise TamperError(f"pagina fora do arquivo: {page_idx}")
        with self._io_lock:
            if self._fh is None:
                self._fh = self.path.open("rb")
            self._fh.seek(int(page_idx) * PAGE_SIZE)
            raw = self._fh.read(PAGE_SIZE)
        with self._lock:
            self.stats["bytes_read_disk"] += len(raw)
        if len(raw) != PAGE_SIZE:
            with self._lock:
                self.stats["tamper_errors"] += 1
            raise TamperError(f"pagina {page_idx} truncada")
        seal = raw[PAGE_SIZE - SEAL_BYTES:]
        area = raw[:PAGE_SIZE - SEAL_BYTES]
        if seal != b3_digest(area):
            with self._lock:
                self.stats["tamper_errors"] += 1
            raise TamperError(f"selo BLAKE3 invalido na pagina {page_idx}")
        return area

    def _insert_cache_locked(self, page_idx: int, area: bytes) -> None:
        self._cache[page_idx] = area
        self._cache_bytes += len(area)
        while self._cache_bytes > self.cache_budget_bytes:
            old_key = None
            for k in self._cache.keys():
                if k not in self._pinned:
                    old_key = k
                    break
            if old_key is None:
                break
            old = self._cache.pop(old_key)
            self._cache_bytes -= len(old)
            self.stats["evictions"] += 1

    def read_page(self, page_idx: int) -> bytes:
        with self._lock:
            if page_idx in self._cache:
                self.stats["page_hits"] += 1
                self._cache.move_to_end(page_idx)
                return self._cache[page_idx]
        area = self._read_page_uncached(page_idx)
        with self._lock:
            if page_idx in self._cache:
                self.stats["page_hits"] += 1
                self._cache.move_to_end(page_idx)
                return self._cache[page_idx]
            self.stats["page_misses"] += 1
            self._insert_cache_locked(page_idx, area)
        return area

    def prefetch_pages(self, pages: Iterable[int]) -> int:
        """Prefetch assíncrono: carrega páginas ausentes no cache sem contar hits.

        Páginas já em cache são ignoradas (sem custo); páginas lidas do disco
        contam page_misses/bytes_read_disk/evictions como qualquer miss real.
        """
        loaded = 0
        for p in pages:
            p = int(p)
            with self._lock:
                if p in self._cache:
                    continue
            area = self._read_page_uncached(p)
            with self._lock:
                if p in self._cache:
                    continue
                self.stats["page_misses"] += 1
                self._insert_cache_locked(p, area)
                self.stats["prefetch_loaded"] += 1
                loaded += 1
        return loaded

    def cache_stats(self) -> Dict[str, Any]:
        with self._lock:
            total = self.stats["page_hits"] + self.stats["page_misses"]
            return {
                "page_hits": self.stats["page_hits"], "page_misses": self.stats["page_misses"],
                "hit_rate_pct": round(100.0 * self.stats["page_hits"] / total, 2) if total else 0.0,
                "evictions": self.stats["evictions"], "cache_bytes": self._cache_bytes,
                "cache_mib": round(self._cache_bytes / (1024 * 1024), 2),
                "cache_budget_mib": self.cache_budget_mib,
                "cache_budget_strict_ok": bool(self._cache_bytes <= 200 * 1024 * 1024),
                "pinned_pages": len(self._pinned), "cache_pages": len(self._cache),
                "max_pinned_pages": self.max_pinned_pages,
                "pinned_fraction": round(len(self._pinned) / max(self.capacity_pages, 1), 4),
                "prefetch_loaded": int(self.stats.get("prefetch_loaded", 0)),
                "bytes_read_disk": self.stats["bytes_read_disk"],
                "tamper_errors": self.stats["tamper_errors"],
            }

    def read_tensor_raw(self, name: str, verify_rans: bool = True) -> bytes:
        rec = self.tensors.get(name)
        if rec is None:
            raise KeyError(f"tensor ausente no cartucho: {name}")
        first_page = int(rec["first_page"])
        pages = int(rec["pages"])
        # Caminho rápido: páginas já validadas por selo BLAKE3 em read_page();
        # extrai o payload diretamente (sem reconstruir/reverificar 3x o blob selado).
        first_area = self.read_page(first_page)
        if first_area[:4] != SECTION_MAGIC:
            with self._lock:
                self.stats["tamper_errors"] += 1
            raise TamperError(f"magic de secao invalido em {name}")
        plen = int.from_bytes(first_area[4:12], "little")
        if plen < 0 or plen > pages * self._per_page_area:
            with self._lock:
                self.stats["tamper_errors"] += 1
            raise TamperError(f"tamanho de payload invalido em {name}: {plen}")
        chunks: List[bytes] = []
        remaining = plen
        take = min(remaining, len(first_area) - 16)
        if take > 0:
            chunks.append(first_area[16:16 + take])
            remaining -= take
        for k in range(1, pages):
            if remaining <= 0:
                break
            area = self.read_page(first_page + k)
            take = min(remaining, len(area))
            chunks.append(area[:take])
            remaining -= take
        if remaining != 0:
            with self._lock:
                self.stats["tamper_errors"] += 1
            raise TamperError(f"secao selada truncada para {name}")
        comp = chunks[0] if len(chunks) == 1 else b"".join(chunks)
        with self._lock:
            already_ok = name in self._verified_tensors
        if not already_ok and rec.get("blake3_comp") and b3_hex(comp) != rec["blake3_comp"]:
            with self._lock:
                self.stats["tamper_errors"] += 1
            raise TamperError(f"blake3 do payload comprimido divergente em {name}")
        from axia_forge.rans_fast import rans_decode_fast
        raw = rans_decode_fast(comp)
        with self._lock:
            self.stats["rans_decodes"] += 1
        if rec.get("raw_bytes") is not None and len(raw) != int(rec["raw_bytes"]):
            with self._lock:
                self.stats["tamper_errors"] += 1
            raise TamperError(f"tamanho decodificado divergente em {name}: {len(raw)} != {rec['raw_bytes']}")
        if (not already_ok) and verify_rans and rec.get("blake3_raw") and b3_hex(raw) != rec["blake3_raw"]:
            with self._lock:
                self.stats["tamper_errors"] += 1
            raise TamperError(f"blake3 do payload decodificado divergente em {name}")
        with self._lock:
            self._verified_tensors.add(name)
            self.stats["tensors_read"] += 1
        return raw

    def read_mxfp4(self, name: str) -> Tuple[np.ndarray, np.ndarray]:
        rec = self.tensors[name]
        raw = self.read_tensor_raw(name)
        nb = int(rec["n_blocks"])
        blocks = np.frombuffer(raw[: nb * 16], dtype=np.uint8).reshape(nb, 16).copy()
        scales = np.frombuffer(raw[nb * 16: nb * 16 + nb], dtype=np.uint8).reshape(nb).copy()
        return blocks, scales

    def read_bf16(self, name: str, shape: Sequence[int]) -> np.ndarray:
        raw = self.read_tensor_raw(name)
        arr = np.frombuffer(raw, dtype=np.uint16).astype(np.uint32) << 16
        return arr.view(np.float32).reshape(tuple(shape)).copy()


def build_axk3_cartridge(out_path: Any, model_info: Dict[str, Any],
                         tensors: Iterable[Tuple[str, str, bytes, Dict[str, Any]]],
                         *, compression: str = "rans_auto",
                         cache_budget_mib: int = CACHE_BUDGET_DEFAULT_MIB) -> Dict[str, Any]:
    """Cria `.axpkg` paginado selado BLAKE3 com tensores comprimidos por rANS bit-exato.

    tensors: iterável de (name, kind, raw_bytes, extra_meta). Retorna manifest + resumo.
    """
    from axia_forge.rans_fast import rans_encode_fast

    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(out.suffix + ".tmp")
    records: List[Dict[str, Any]] = []
    page_cursor = 1
    total_raw = 0
    total_comp = 0
    t0 = None
    import time as _time
    t0 = _time.perf_counter()
    with tmp.open("wb") as f:
        f.write(b"\x00" * PAGE_SIZE)  # placeholder header page
        for name, kind, raw, extra in tensors:
            blob, rmeta = rans_encode_fast(raw, mode="auto")
            section = pack_sealed_pages(blob, SECTION_MAGIC)
            pages = len(section) // PAGE_SIZE
            first_page = page_cursor
            f.write(section)
            page_cursor += pages
            rec = {
                "name": name, "kind": kind, "raw_bytes": len(raw), "comp_bytes": len(blob),
                "pages": pages, "first_page": first_page,
                "blake3_raw": b3_hex(raw), "blake3_comp": b3_hex(blob),
                "rans": rmeta, "first_page_offset": first_page * PAGE_SIZE,
            }
            rec.update(extra or {})
            records.append(rec)
            total_raw += len(raw)
            total_comp += len(blob)
    manifest = {
        "schema": "axk3_axpkg_v1", "header_version": HEADER_VERSION,
        "page_size": PAGE_SIZE, "page_alignment": "256KiB", "seal": "BLAKE3-256",
        "compression": compression, "model": dict(model_info or {}),
        "tensors": records,
        "summary": {"tensors": len(records), "pages": page_cursor, "file_bytes": page_cursor * PAGE_SIZE,
                    "raw_bytes": total_raw, "comp_bytes": total_comp,
                    "compression_ratio": round(total_comp / max(total_raw, 1), 4),
                    "cache_budget_mib": cache_budget_mib},
    }
    js = json.dumps(manifest, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    area = bytearray(PAGE_SIZE - SEAL_BYTES)
    if 16 + len(js) > len(area):
        raise ValueError("manifest excede a pagina de header de 256 KiB")
    area[:8] = HEADER_MAGIC
    area[8:16] = struct.pack("<II", HEADER_VERSION, len(js))
    area[16:16 + len(js)] = js
    seal = b3_digest(bytes(area))
    header_page = bytes(area) + seal
    with tmp.open("r+b") as f:
        f.seek(0)
        f.write(header_page)
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(out)
    manifest["header_blake3"] = seal.hex()
    manifest["file_sha256"] = hashlib.sha256(out.read_bytes()).hexdigest() if out.stat().st_size <= 4 * 1024 * 1024 else None
    manifest["build_seconds"] = round(_time.perf_counter() - t0, 2)
    return manifest


_LINEAR_SUFFIX_ORDER = {
    "self_attn.q_proj.weight": 0, "self_attn.k_proj.weight": 1, "self_attn.v_proj.weight": 2,
    "self_attn.o_proj.weight": 3, "mlp.gate_proj.weight": 4, "mlp.up_proj.weight": 5,
    "mlp.down_proj.weight": 6,
}


def _pin_sort_key(rec: Dict[str, Any]) -> Tuple[int, int, int, str]:
    name = str(rec.get("name", ""))
    kind = str(rec.get("kind", ""))
    if kind == "bf16_pack":
        return (0, 0, 0, name)
    if kind == "mxfp4_rows":
        return (1, int(rec.get("rows_start", 0)), 0, name)
    parts = name.split(".", 3)
    layer = 999
    suffix = name
    if len(parts) >= 4 and parts[0] == "model" and parts[1] == "layers":
        try:
            layer = int(parts[2])
        except Exception:
            layer = 999
        suffix = parts[3]
    return (2, layer, _LINEAR_SUFFIX_ORDER.get(suffix, 99), name)


def plan_engine_pins(manifest: Dict[str, Any], page_count: int,
                     cache_budget_mib: int = CACHE_BUDGET_DEFAULT_MIB) -> Tuple[List[int], Dict[str, Any]]:
    """Plano de cache quente: fixa no máximo 50% da cache com pack/normas + embedding.

    O restante (>= 50%) fica reservado à janela LRU dinâmica + prefetch assíncrono
    de 1 camada à frente. Páginas fixadas nunca são evictadas e o total respeita
    estritamente `cache_budget_mib <= 200`.
    """
    per_page = PAGE_SIZE - SEAL_BYTES
    budget_bytes = int(min(cache_budget_mib, CACHE_BUDGET_MAX_MIB)) * 1024 * 1024
    capacity = budget_bytes // per_page
    max_pinned = int(capacity * PINNED_MAX_FRACTION)
    records = sorted(manifest.get("tensors", []), key=_pin_sort_key)
    pins: List[int] = []
    names: List[str] = []
    kinds = {"bf16_pack": 0, "mxfp4_rows": 0, "mxfp4": 0}
    for rec in records:
        fp = int(rec.get("first_page", 0))
        npg = int(rec.get("pages", 0))
        if npg <= 0 or fp < 1 or fp + npg > page_count:
            continue
        if len(pins) + npg > max_pinned:
            continue
        pins.extend(range(fp, fp + npg))
        names.append(str(rec.get("name", "")))
        k = str(rec.get("kind", ""))
        kinds[k] = kinds.get(k, 0) + 1
    cacheable = max(int(page_count) - 1, 1)
    info = {
        "cache_budget_mib": int(cache_budget_mib), "capacity_pages": int(capacity),
        "max_pinned_pages": int(max_pinned),
        "pinned_pages": len(pins), "pinned_bytes_area": len(pins) * per_page,
        "pinned_mib": round(len(pins) * per_page / (1024 * 1024), 2),
        "pinned_fraction_of_cache": round(len(pins) / max(capacity, 1), 4),
        "lru_capacity_pages": int(capacity - len(pins)),
        "pinned_tensors": len(names), "pinned_kinds": kinds,
        "unpinned_pages": int(cacheable - len(pins)),
        "expected_page_hit_pct": round(100.0 * len(pins) / cacheable, 2),
    }
    return pins, info


def build_qwen_chat_prompt(user: str, system: Optional[str] = None) -> str:
    out = ""
    if system:
        out += f"<|im_start|>system\n{system}<|im_end|>\n"
    out += f"<|im_start|>user\n{user}<|im_end|>\n<|im_start|>assistant\n"
    return out


def _silu_np(x: np.ndarray) -> np.ndarray:
    xf = np.asarray(x, dtype=np.float64)
    out = np.empty_like(xf)
    pos = xf >= 0
    out[pos] = xf[pos] / (1.0 + np.exp(-xf[pos]))
    ex = np.exp(xf[~pos])
    out[~pos] = xf[~pos] * ex / (1.0 + ex)
    return out


def _rotate_half_np(x: np.ndarray) -> np.ndarray:
    hd = x.shape[-1]
    return np.concatenate([-x[..., hd // 2:], x[..., : hd // 2]], axis=-1)


class MX4Engine:
    """Axia Engine MX4 paginado 256 KiB: inferência real 0-MUL com batch prefill.

    Lê o cartucho `.axpkg` via `PagedAxpkgReader` (selo BLAKE3 por página, cache
    quente <= 200 MiB com pinos <= 50% + janela LRU e prefetch assíncrono de 1
    camada, rANS C nativo), quantiza ativações em ponto fixo Q22 e executa:
      - prefill em lote por `MX4Native.matmat_qfix_f64` (AVX2 0-MUL, 1 varredura
        de páginas para todo o prompt);
      - decode token-a-token por `MX4Native.matvec_qfix_f64` (0-MUL) com KV cache.
    """

    def __init__(self, axpkg_path: Any, cache_budget_mib: int = ENGINE_CACHE_DEFAULT_MIB,
                 pin_pages: Optional[Iterable[int]] = None, auto_pin: bool = True,
                 enable_prefetch: bool = True, kv_dtype: str = "float16",
                 kv_disk_dir: Optional[Any] = None) -> None:
        from .mx4_bitexact import MX4Native
        from .real_forge_proxy import load_small_pack, SMALL_PACK_NAME
        self.path = Path(axpkg_path)
        probe = PagedAxpkgReader(self.path, cache_budget_mib=cache_budget_mib)
        manifest = probe.manifest
        page_count = probe.page_count
        try:
            probe.close()
        except Exception:
            pass
        self.pin_info: Dict[str, Any] = {"auto_pin": False}
        if pin_pages is None and auto_pin:
            pin_pages, self.pin_info = plan_engine_pins(manifest, page_count, cache_budget_mib)
            self.pin_info["auto_pin"] = True
        self.reader = PagedAxpkgReader(self.path, cache_budget_mib=cache_budget_mib, pin_pages=pin_pages)
        self.manifest = self.reader.manifest
        self.model_info = dict(self.manifest.get("model", {}))
        cfg = dict(self.model_info.get("config", {}))
        self.cfg = cfg
        self.hidden = int(cfg["hidden_size"])
        self.n_layers = int(cfg["num_hidden_layers"])
        self.n_heads = int(cfg["num_attention_heads"])
        self.n_kv = int(cfg.get("num_key_value_heads", self.n_heads))
        self.head_dim = int(cfg.get("head_dim", self.hidden // self.n_heads))
        self.inter = int(cfg["intermediate_size"])
        self.vocab = int(cfg["vocab_size"])
        self.eps = float(cfg.get("rms_norm_eps", 1e-6))
        self.theta = float(cfg.get("rope_theta", 1000000.0))
        self.tie = bool(cfg.get("tie_word_embeddings", True))
        self.embed_rows_per_group = int(self.model_info.get("embed_rows_per_group", 512))
        self.small_pack_name = str(self.model_info.get("small_pack", SMALL_PACK_NAME))
        self.native = MX4Native()
        self.small = load_small_pack(self.reader, self.small_pack_name)
        self.embed_groups: Dict[int, Tuple[str, int, int]] = {}
        for name, rec in self.reader.tensors.items():
            if rec.get("kind") == "mxfp4_rows":
                g = int(rec.get("rows_start", 0)) // self.embed_rows_per_group
                self.embed_groups[g] = (name, int(rec.get("rows_start", 0)), int(rec.get("rows", 0)))
        self._group_keys = sorted(self.embed_groups.keys())
        for i in range(self.n_layers):
            for suf in _LINEAR_SUFFIX_ORDER:
                tn = f"model.layers.{i}.{suf}"
                if tn not in self.reader.tensors:
                    raise KeyError(f"tensor linear ausente no cartucho: {tn}")
        if len(self.embed_groups) == 0:
            raise KeyError("grupos de embedding ausentes no cartucho")
        self.cos_tab: Optional[np.ndarray] = None
        self.sin_tab: Optional[np.ndarray] = None
        self.enable_prefetch = bool(enable_prefetch)
        self.kv_dtype = np.float16 if str(kv_dtype).lower() in ("float16", "f16", "fp16") else np.float64
        self.kv_disk_dir = Path(str(kv_disk_dir)) if kv_disk_dir else None
        self._prefetch_pool: Optional[ThreadPoolExecutor] = (
            ThreadPoolExecutor(max_workers=2, thread_name_prefix="axia-mx4-prefetch")
            if self.enable_prefetch else None
        )
        self._prefetch_future = None
        self._prefetch_requested = 0
        self._closed = False
        self.stats = {"prefetch_threads": (2 if self.enable_prefetch else 0), "prefetch_tasks": 0,
                      "prefetch_pool_max_workers": 2, "prefill_calls": 0, "prefill_tokens": 0,
                      "matmat_calls": 0, "matvec_calls": 0}
        self._ensure_rope(max(64, 128))

    def close(self) -> None:
        if getattr(self, "_closed", False):
            return
        self._closed = True
        fut = getattr(self, "_prefetch_future", None)
        if fut is not None:
            try:
                fut.result(timeout=10)
            except Exception:
                pass
        self._prefetch_future = None
        pool = getattr(self, "_prefetch_pool", None)
        self._prefetch_pool = None
        if pool is not None:
            try:
                pool.shutdown(wait=True, cancel_futures=True)
            except Exception:
                pass
        try:
            self.reader.close()
        except Exception:
            pass
        gc.collect()

    def __del__(self) -> None:
        try:
            self.close()
        except Exception:
            pass

    # -- RoPE / cache --
    def _ensure_rope(self, max_len: int) -> None:
        if self.cos_tab is not None and self.cos_tab.shape[0] >= max_len:
            return
        T = max(int(max_len), 64)
        inv_freq = 1.0 / (self.theta ** (np.arange(0, self.head_dim, 2, dtype=np.float64) / float(self.head_dim)))
        freqs = np.outer(np.arange(T, dtype=np.float64), inv_freq)
        emb = np.concatenate([freqs, freqs], axis=-1)
        self.cos_tab = np.cos(emb)
        self.sin_tab = np.sin(emb)

    def _new_caches(self, max_len: int) -> List[Dict[str, np.ndarray]]:
        """KV cache float16 (4x menos RAM que float64); opcionalmente memmap em disco."""
        shape = (self.n_kv, int(max_len), self.head_dim)
        if self.kv_disk_dir is not None:
            self.kv_disk_dir.mkdir(parents=True, exist_ok=True)
            caches: List[Dict[str, np.ndarray]] = []
            for i in range(self.n_layers):
                kp = self.kv_disk_dir / f"kv_L{i}_k.npy"
                vp = self.kv_disk_dir / f"kv_L{i}_v.npy"
                caches.append({
                    "k": np.memmap(kp, dtype=self.kv_dtype, mode="w+", shape=shape),
                    "v": np.memmap(vp, dtype=self.kv_dtype, mode="w+", shape=shape),
                })
            return caches
        return [{"k": np.zeros(shape, dtype=self.kv_dtype),
                 "v": np.zeros(shape, dtype=self.kv_dtype)}
                for _ in range(self.n_layers)]

    # -- leitura MXFP4 paginada --
    def _read_mxfp4(self, name: str) -> Tuple[np.ndarray, np.ndarray, Dict[str, Any]]:
        rec = self.reader.tensors[name]
        raw = self.reader.read_tensor_raw(name)
        nb = int(rec["n_blocks"])
        blk = np.frombuffer(raw[: nb * 16], dtype=np.uint8).reshape(nb, 16)
        sc = np.frombuffer(raw[nb * 16: nb * 16 + nb], dtype=np.uint8)
        return blk, sc, rec

    def _read_mxfp4_raw_fast(self, name: str) -> Tuple[bytes, int, int]:
        """Returna (raw, n_blocks, bpr) sem decodificar rANS de novo (uso interno)."""
        rec = self.reader.tensors[name]
        raw = self.reader.read_tensor_raw(name)
        out_dim, in_dim = int(rec["shape"][0]), int(rec["shape"][1])
        return raw, int(rec["n_blocks"]), in_dim // 32

    def _quant_act_q(self, x: np.ndarray) -> Tuple[np.ndarray, int]:
        """Ativação em ponto fixo Q22 (x ~= q * 2^extra_exp), 24 bits efetivos."""
        xf = np.asarray(x, dtype=np.float64).reshape(-1)
        m = float(np.max(np.abs(xf))) if xf.size else 0.0
        if m == 0.0:
            return np.zeros(xf.size, dtype=np.int32), 0
        e = int(math.floor(math.log2(m))) - 22
        s = math.ldexp(1.0, e)
        q = np.rint(xf / s)
        q = np.clip(q, -2147483647.0, 2147483647.0).astype(np.int32)
        return np.ascontiguousarray(q), e

    def _matvec_raw(self, blocks: np.ndarray, scales: np.ndarray, x: np.ndarray,
                    out_dim: int, bpr: int) -> np.ndarray:
        acts_q, e = self._quant_act_q(x)
        if acts_q.size != bpr * 32:
            raise ValueError(f"ativação {acts_q.size} != {bpr * 32}")
        self.stats["matvec_calls"] += 1
        return self.native.matvec_qfix_f64(blocks, scales, acts_q, int(out_dim), int(bpr), int(e))

    def _linear(self, name: str, x: np.ndarray) -> np.ndarray:
        rec = self.reader.tensors[name]
        out_dim, in_dim = int(rec["shape"][0]), int(rec["shape"][1])
        blocks, scales, _ = self._read_mxfp4(name)
        y = self._matvec_raw(blocks, scales, x, out_dim, in_dim // 32)
        bias = self.small.get(name[:-7] + ".bias")
        if bias is not None:
            y = y + np.asarray(bias, dtype=np.float64)
        return y

    def _linear_pre(self, entry: Tuple[Any, ...], x: np.ndarray) -> np.ndarray:
        blocks, scales, out_dim, in_dim, bias = entry
        y = self._matvec_raw(blocks, scales, x, out_dim, in_dim // 32)
        if bias is not None:
            y = y + bias
        return y

    def _load_layer_mxfp4(self, layer: int) -> Dict[str, Tuple[Any, ...]]:
        """Carrega as 7 matrizes da camada uma única vez (decode e prefill em lote)."""
        mats: Dict[str, Tuple[Any, ...]] = {}
        pfx = f"model.layers.{layer}."
        for suf in _LINEAR_SUFFIX_ORDER:
            name = pfx + suf
            rec = self.reader.tensors[name]
            blocks, scales, _ = self._read_mxfp4(name)
            bias = self.small.get(name[:-7] + ".bias")
            b = np.asarray(bias, dtype=np.float64) if bias is not None else None
            mats[suf] = (blocks, scales, int(rec["shape"][0]), int(rec["shape"][1]), b)
        return mats

    def _layer_pages(self, layer: int) -> List[int]:
        if layer < 0 or layer >= self.n_layers:
            return []
        pfx = f"model.layers.{layer}."
        pages: List[int] = []
        for suf in _LINEAR_SUFFIX_ORDER:
            rec = self.reader.tensors.get(pfx + suf)
            if rec is not None:
                fp = int(rec["first_page"])
                npg = int(rec["pages"])
                pages.extend(range(fp, fp + npg))
        return pages

    def _prefetch_start(self, layer: int) -> None:
        if (not self.enable_prefetch) or self._prefetch_pool is None or layer < 0 or layer >= self.n_layers:
            return
        if self._prefetch_future is not None:
            self._prefetch_wait()
        pages = self._layer_pages(layer)
        if not pages:
            return
        self._prefetch_requested += len(pages)
        self.stats["prefetch_tasks"] = int(self.stats.get("prefetch_tasks", 0)) + 1
        self._prefetch_future = self._prefetch_pool.submit(self.reader.prefetch_pages, pages)

    def _prefetch_wait(self) -> None:
        fut = self._prefetch_future
        if fut is not None:
            try:
                fut.result()
            except Exception:
                pass
            self._prefetch_future = None

    def _rmsnorm(self, x: np.ndarray, w_name: str) -> np.ndarray:
        xf = np.asarray(x, dtype=np.float64)
        var = float(np.mean(xf * xf))
        w = np.asarray(self.small[w_name], dtype=np.float64)
        return xf * (1.0 / math.sqrt(var + self.eps)) * w

    def _rmsnorm_rows(self, X: np.ndarray, w_name: str) -> np.ndarray:
        Xf = np.asarray(X, dtype=np.float64)
        var = np.mean(Xf * Xf, axis=-1, keepdims=True)
        w = np.asarray(self.small[w_name], dtype=np.float64)
        return Xf * (1.0 / np.sqrt(var + self.eps)) * w[None, :]

    def _matmat_pre(self, entry: Tuple[Any, ...], X: np.ndarray) -> np.ndarray:
        blocks, scales, out_dim, in_dim, bias = entry
        Xf = np.asarray(X, dtype=np.float64)
        N = int(Xf.shape[0])
        aq = np.empty((N, in_dim), dtype=np.int32)
        ex = np.empty(N, dtype=np.int32)
        for t in range(N):
            q, e = self._quant_act_q(Xf[t])
            aq[t] = q
            ex[t] = e
        self.stats["matmat_calls"] += 1
        Y = self.native.matmat_qfix_f64(blocks, scales, aq, ex, out_dim, in_dim // 32)
        if bias is not None:
            Y = Y + bias[None, :]
        return Y

    def _embed_rows_batch(self, ids: Sequence[int]) -> np.ndarray:
        T = len(ids)
        X = np.empty((T, self.hidden), dtype=np.float64)
        by_g: Dict[int, List[Tuple[int, int]]] = {}
        for t, tid in enumerate(ids):
            by_g.setdefault(int(tid) // self.embed_rows_per_group, []).append((t, int(tid)))
        bpr = self.hidden // 32
        for g, items in by_g.items():
            name, r0, rows = self.embed_groups[g]
            rec = self.reader.tensors[name]
            raw = self.reader.read_tensor_raw(name)
            nb = int(rec["n_blocks"])
            blocks = np.frombuffer(raw[: nb * 16], dtype=np.uint8).reshape(rows, bpr, 16)
            scales = np.frombuffer(raw[nb * 16: nb * 16 + nb], dtype=np.uint8).reshape(rows, bpr)
            for t, tid in items:
                idx = tid - r0
                if idx < 0 or idx >= rows:
                    raise IndexError(f"token {tid} fora do grupo {g}")
                X[t] = self.native.row_f64(np.ascontiguousarray(blocks[idx]),
                                           np.ascontiguousarray(scales[idx]))
        return X

    def _embed_row(self, tid: int) -> np.ndarray:
        g = int(tid) // self.embed_rows_per_group
        name, r0, rows = self.embed_groups[g]
        idx = int(tid) - r0
        if idx < 0 or idx >= rows:
            raise IndexError(f"token {tid} fora do grupo {g}")
        rec = self.reader.tensors[name]
        raw = self.reader.read_tensor_raw(name)
        nb = int(rec["n_blocks"])
        bpr = self.hidden // 32
        blocks = np.frombuffer(raw[: nb * 16], dtype=np.uint8).reshape(rows, bpr, 16)
        scales = np.frombuffer(raw[nb * 16: nb * 16 + nb], dtype=np.uint8).reshape(rows, bpr)
        return self.native.row_f64(np.ascontiguousarray(blocks[idx]),
                                   np.ascontiguousarray(scales[idx]))

    def _attention(self, q: np.ndarray, k: np.ndarray, v: np.ndarray, pos: int,
                   cache: Dict[str, np.ndarray]) -> np.ndarray:
        cos = self.cos_tab[pos]
        sin = self.sin_tab[pos]
        q = q * cos + _rotate_half_np(q) * sin
        k = k * cos + _rotate_half_np(k) * sin
        cache["k"][:, pos, :] = k.astype(cache["k"].dtype, copy=False)
        cache["v"][:, pos, :] = v.astype(cache["v"].dtype, copy=False)
        T = pos + 1
        kc = cache["k"][:, :T, :].astype(np.float64)
        vc = cache["v"][:, :T, :].astype(np.float64)
        if self.n_kv != self.n_heads:
            rep = self.n_heads // self.n_kv
            kc = np.repeat(kc, rep, axis=0)
            vc = np.repeat(vc, rep, axis=0)
        scores = np.einsum("hd,htd->ht", q, kc) / math.sqrt(float(self.head_dim))
        m = np.max(scores, axis=1, keepdims=True)
        p = np.exp(scores - m)
        p = p / np.sum(p, axis=1, keepdims=True)
        ctx = np.einsum("ht,htd->hd", p, vc)
        return ctx.reshape(self.hidden)

    def _logits(self, xf: np.ndarray) -> np.ndarray:
        acts_q, e = self._quant_act_q(xf)
        bpr = self.hidden // 32
        logits = np.empty(self.vocab, dtype=np.float64)
        for g in self._group_keys:
            name, r0, rows = self.embed_groups[g]
            rec = self.reader.tensors[name]
            raw = self.reader.read_tensor_raw(name)
            nb = int(rec["n_blocks"])
            blocks = np.frombuffer(raw[: nb * 16], dtype=np.uint8).reshape(nb, 16)
            scales = np.frombuffer(raw[nb * 16: nb * 16 + nb], dtype=np.uint8)
            logits[r0:r0 + rows] = self.native.matvec_qfix_f64(
                blocks, scales, acts_q, int(rows), bpr, int(e))
        return logits

    def _logits_batch(self, Xf: np.ndarray) -> np.ndarray:
        """Logits [N, vocab] em uma passada pelas páginas dos grupos de embedding."""
        Xf = np.asarray(Xf, dtype=np.float64)
        N = int(Xf.shape[0])
        if N == 0:
            return np.zeros((0, self.vocab), dtype=np.float64)
        bpr = self.hidden // 32
        aq = np.empty((N, self.hidden), dtype=np.int32)
        ex = np.empty(N, dtype=np.int32)
        for t in range(N):
            q, e = self._quant_act_q(Xf[t])
            aq[t] = q
            ex[t] = e
        logits = np.empty((N, self.vocab), dtype=np.float64)
        for g in self._group_keys:
            name, r0, rows = self.embed_groups[g]
            rec = self.reader.tensors[name]
            raw = self.reader.read_tensor_raw(name)
            nb = int(rec["n_blocks"])
            blocks = np.frombuffer(raw[: nb * 16], dtype=np.uint8).reshape(nb, 16)
            scales = np.frombuffer(raw[nb * 16: nb * 16 + nb], dtype=np.uint8)
            logits[:, r0:r0 + rows] = self.native.matmat_qfix_f64(
                blocks, scales, aq, ex, int(rows), bpr)
        return logits

    def _logits_batch_argmax(self, Xf: np.ndarray) -> Dict[str, Any]:
        """Argmax (e max logit) por token sem materializar [N, vocab] (RSS baixo)."""
        Xf = np.asarray(Xf, dtype=np.float64)
        N = int(Xf.shape[0])
        if N == 0:
            return {"argmax": np.zeros(0, dtype=np.int64), "max_logit": np.zeros(0, dtype=np.float64)}
        bpr = self.hidden // 32
        aq = np.empty((N, self.hidden), dtype=np.int32)
        ex = np.empty(N, dtype=np.int32)
        for t in range(N):
            q, e = self._quant_act_q(Xf[t])
            aq[t] = q
            ex[t] = e
        best_val = np.full(N, -np.inf, dtype=np.float64)
        best_tok = np.zeros(N, dtype=np.int64)
        rows_idx = np.arange(N)
        for g in self._group_keys:
            name, r0, rows = self.embed_groups[g]
            rec = self.reader.tensors[name]
            raw = self.reader.read_tensor_raw(name)
            nb = int(rec["n_blocks"])
            blocks = np.frombuffer(raw[: nb * 16], dtype=np.uint8).reshape(nb, 16)
            scales = np.frombuffer(raw[nb * 16: nb * 16 + nb], dtype=np.uint8)
            out = self.native.matmat_qfix_f64(blocks, scales, aq, ex, int(rows), bpr)
            idx = np.argmax(out, axis=1)
            vals = out[rows_idx, idx]
            mask = vals > best_val
            best_val = np.where(mask, vals, best_val)
            best_tok = np.where(mask, r0 + idx, best_tok)
        return {"argmax": best_tok, "max_logit": best_val}

    def forward_token(self, token_id: int, pos: int, caches: List[Dict[str, np.ndarray]],
                      need_logits: bool = False) -> Optional[np.ndarray]:
        x = self._embed_row(int(token_id))
        self._prefetch_start(0)
        for i in range(self.n_layers):
            self._prefetch_wait()
            mats = self._load_layer_mxfp4(i)
            self._prefetch_start(i + 1)
            pfx = f"model.layers.{i}."
            xn = self._rmsnorm(x, pfx + "input_layernorm.weight")
            q = self._linear_pre(mats["self_attn.q_proj.weight"], xn).reshape(self.n_heads, self.head_dim)
            k = self._linear_pre(mats["self_attn.k_proj.weight"], xn).reshape(self.n_kv, self.head_dim)
            v = self._linear_pre(mats["self_attn.v_proj.weight"], xn).reshape(self.n_kv, self.head_dim)
            ctx = self._attention(q, k, v, pos, caches[i])
            attn_out = self._linear_pre(mats["self_attn.o_proj.weight"], ctx)
            x = x + attn_out
            x2 = self._rmsnorm(x, pfx + "post_attention_layernorm.weight")
            gate = self._linear_pre(mats["mlp.gate_proj.weight"], x2)
            up = self._linear_pre(mats["mlp.up_proj.weight"], x2)
            act = _silu_np(gate) * up
            x = x + self._linear_pre(mats["mlp.down_proj.weight"], act)
        self._prefetch_wait()
        if not need_logits:
            return None
        xf = self._rmsnorm(x, "model.norm.weight")
        return self._logits(xf)

    def prefill(self, prompt_ids: Sequence[int], caches: List[Dict[str, np.ndarray]],
                prefetch: Optional[bool] = None) -> np.ndarray:
        """Prefill em lote (matmat_qfix_f64 0-MUL): 1 passada de pesos para todo o prompt.

        Retorna os logits do último token do prompt; o KV cache fica preenchido
        para as posições 0..T-1.
        """
        ids = [int(x) for x in prompt_ids]
        T = len(ids)
        if T == 0:
            raise ValueError("prompt vazio")
        pf = self.enable_prefetch if prefetch is None else bool(prefetch)
        self._ensure_rope(T)
        self.stats["prefill_calls"] += 1
        self.stats["prefill_tokens"] += T
        if pf:
            self._prefetch_start(0)
        X = self._embed_rows_batch(ids)
        for i in range(self.n_layers):
            if pf:
                self._prefetch_wait()
            mats = self._load_layer_mxfp4(i)
            if pf:
                self._prefetch_start(i + 1)
            pfx = f"model.layers.{i}."
            Xn = self._rmsnorm_rows(X, pfx + "input_layernorm.weight")
            q = self._matmat_pre(mats["self_attn.q_proj.weight"], Xn)
            k = self._matmat_pre(mats["self_attn.k_proj.weight"], Xn)
            v = self._matmat_pre(mats["self_attn.v_proj.weight"], Xn)
            qh = q.reshape(T, self.n_heads, self.head_dim)
            kh = k.reshape(T, self.n_kv, self.head_dim)
            vh = v.reshape(T, self.n_kv, self.head_dim)
            cos = self.cos_tab[:T][:, None, :]
            sin = self.sin_tab[:T][:, None, :]
            qh = qh * cos + _rotate_half_np(qh) * sin
            kh = kh * cos + _rotate_half_np(kh) * sin
            caches[i]["k"][:, :T, :] = kh.transpose(1, 0, 2).astype(caches[i]["k"].dtype, copy=False)
            caches[i]["v"][:, :T, :] = vh.transpose(1, 0, 2).astype(caches[i]["v"].dtype, copy=False)
            kc = caches[i]["k"][:, :T, :].astype(np.float64)
            vc = caches[i]["v"][:, :T, :].astype(np.float64)
            if self.n_kv != self.n_heads:
                rep = self.n_heads // self.n_kv
                kc = np.repeat(kc, rep, axis=0)
                vc = np.repeat(vc, rep, axis=0)
            scores = np.einsum("thd,hsd->hts", qh, kc) / math.sqrt(float(self.head_dim))
            if T > 1:
                causal = np.triu(np.ones((T, T), dtype=bool), k=1)
                scores = np.where(causal[None, :, :], -1e9, scores)
            m = np.max(scores, axis=2, keepdims=True)
            p = np.exp(scores - m)
            p = p / np.sum(p, axis=2, keepdims=True)
            ctx = np.einsum("hts,hsd->thd", p, vc).reshape(T, self.hidden)
            attn_out = self._matmat_pre(mats["self_attn.o_proj.weight"], ctx)
            X = X + attn_out
            X2 = self._rmsnorm_rows(X, pfx + "post_attention_layernorm.weight")
            gate = self._matmat_pre(mats["mlp.gate_proj.weight"], X2)
            up = self._matmat_pre(mats["mlp.up_proj.weight"], X2)
            act = _silu_np(gate) * up
            X = X + self._matmat_pre(mats["mlp.down_proj.weight"], act)
            del mats, Xn, q, k, v, qh, kh, vh, scores, p, ctx, attn_out, X2, gate, up, act
        if pf:
            self._prefetch_wait()
        xf = self._rmsnorm(X[-1], "model.norm.weight")
        return self._logits(xf)

    def forward_batch(self, tokens: Sequence[int], start_pos: int,
                      caches: List[Dict[str, np.ndarray]],
                      need_logits: bool = True,
                      logits_mode: str = "full") -> Any:
        """Verifica L tokens em lote a partir de `start_pos` (prefixo no KV cache).

        Usado pelo DFlash2: uma única varredura de páginas com matmat_qfix_f64
        (0-MUL) devolve logits [L, vocab] para toda a janela especulativa.
        Quando `need_logits=False`, retorna None (apenas atualiza o KV cache).
        """
        ids = [int(t) for t in tokens]
        T = len(ids)
        P = int(start_pos)
        if T == 0:
            return np.zeros((0, self.vocab), dtype=np.float64) if need_logits else None
        self._ensure_rope(P + T)
        pf = self.enable_prefetch
        if pf:
            self._prefetch_start(0)
        X = self._embed_rows_batch(ids)
        for i in range(self.n_layers):
            if pf:
                self._prefetch_wait()
            mats = self._load_layer_mxfp4(i)
            if pf:
                self._prefetch_start(i + 1)
            pfx = f"model.layers.{i}."
            Xn = self._rmsnorm_rows(X, pfx + "input_layernorm.weight")
            q = self._matmat_pre(mats["self_attn.q_proj.weight"], Xn)
            k = self._matmat_pre(mats["self_attn.k_proj.weight"], Xn)
            v = self._matmat_pre(mats["self_attn.v_proj.weight"], Xn)
            qh = q.reshape(T, self.n_heads, self.head_dim)
            kh = k.reshape(T, self.n_kv, self.head_dim)
            vh = v.reshape(T, self.n_kv, self.head_dim)
            cos = self.cos_tab[P:P + T][:, None, :]
            sin = self.sin_tab[P:P + T][:, None, :]
            qh = qh * cos + _rotate_half_np(qh) * sin
            kh = kh * cos + _rotate_half_np(kh) * sin
            caches[i]["k"][:, P:P + T, :] = kh.transpose(1, 0, 2).astype(caches[i]["k"].dtype, copy=False)
            caches[i]["v"][:, P:P + T, :] = vh.transpose(1, 0, 2).astype(caches[i]["v"].dtype, copy=False)
            total = P + T
            kc = caches[i]["k"][:, :total, :].astype(np.float64)
            vc = caches[i]["v"][:, :total, :].astype(np.float64)
            if self.n_kv != self.n_heads:
                rep = self.n_heads // self.n_kv
                kc = np.repeat(kc, rep, axis=0)
                vc = np.repeat(vc, rep, axis=0)
            scores = np.einsum("thd,hsd->hts", qh, kc) / math.sqrt(float(self.head_dim))
            if total > 1:
                qpos = np.arange(P, P + T)[:, None]
                kpos = np.arange(total)[None, :]
                mask = kpos > qpos
                scores = np.where(mask[None, :, :], -1e9, scores)
            m = np.max(scores, axis=2, keepdims=True)
            p = np.exp(scores - m)
            p = p / np.sum(p, axis=2, keepdims=True)
            ctx = np.einsum("hts,hsd->thd", p, vc).reshape(T, self.hidden)
            attn_out = self._matmat_pre(mats["self_attn.o_proj.weight"], ctx)
            X = X + attn_out
            X2 = self._rmsnorm_rows(X, pfx + "post_attention_layernorm.weight")
            gate = self._matmat_pre(mats["mlp.gate_proj.weight"], X2)
            up = self._matmat_pre(mats["mlp.up_proj.weight"], X2)
            act = _silu_np(gate) * up
            X = X + self._matmat_pre(mats["mlp.down_proj.weight"], act)
            del mats, Xn, q, k, v, qh, kh, vh, scores, p, ctx, attn_out, X2, gate, up, act
        if pf:
            self._prefetch_wait()
        if not need_logits:
            return None
        Xf = self._rmsnorm_rows(X, "model.norm.weight")
        if str(logits_mode) == "argmax":
            return self._logits_batch_argmax(Xf)
        return self._logits_batch(Xf)

    def _sample(self, logits: np.ndarray, temperature: float, top_p: float,
                rng: np.random.Generator) -> Tuple[int, Dict[str, Any]]:
        if temperature is None or float(temperature) <= 0.0:
            top2 = np.argpartition(-logits, 1)[:2]
            top2 = top2[np.argsort(-logits[top2])]
            tok = int(top2[0])
            m = float(np.max(logits))
            ex = np.exp(logits - m)
            prob = float(ex[tok] / np.sum(ex))
            return tok, {"modo": "greedy", "prob_top1": prob,
                         "margem_top1_top2": float(logits[top2[0]] - logits[top2[1]])}
        z = np.asarray(logits, dtype=np.float64) / float(temperature)
        z = z - np.max(z)
        p = np.exp(z)
        p /= np.sum(p)
        if 0.0 < top_p < 1.0:
            order = np.argsort(-p)
            csum = np.cumsum(p[order])
            k = int(np.searchsorted(csum, top_p) + 1)
            keep = np.zeros(len(p), dtype=bool)
            keep[order[:k]] = True
            p = np.where(keep, p, 0.0)
            p /= np.sum(p)
        tok = int(rng.choice(len(p), p=p))
        return tok, {"modo": "sample", "prob": float(p[tok])}

    def generate(
        self,
        prompt_ids: Sequence[int],
        max_new_tokens: int = 16,
        temperature: float = 0.0,
        top_p: float = 0.9,
        seed: int = 42,
        stop_ids: Sequence[int] = (151645, 151643),
        tokenizer: Optional[Any] = None,
        prompt_text: Optional[str] = None,
        use_tri_guarda: bool = False,
        progress: bool = False,
    ) -> Dict[str, Any]:
        """Gera token-a-token com KV cache e mede tok/s, RSS e estatísticas de página."""
        import time as _time
        try:
            import psutil
            proc = psutil.Process()
            rss0 = int(proc.memory_info().rss)
        except Exception:
            proc = None
            rss0 = 0
        ids = [int(x) for x in prompt_ids]
        if not ids:
            raise ValueError("prompt_ids vazio")
        if max_new_tokens < 1:
            raise ValueError("max_new_tokens >= 1")
        max_len = len(ids) + int(max_new_tokens) + 1
        self._ensure_rope(max_len)
        rng = np.random.default_rng(int(seed))
        caches = self._new_caches(max_len)
        st0 = self.reader.cache_stats()
        peak = rss0
        t0 = _time.perf_counter()
        if progress:
            print(f"[engine] prefill em lote (matmat 0-MUL): {len(ids)} tokens", flush=True)
        logits = self.prefill(ids, caches)
        t_prompt = _time.perf_counter() - t0
        if proc is not None:
            peak = max(peak, int(proc.memory_info().rss))
        generated: List[int] = []
        meta_tokens: List[Dict[str, Any]] = []
        step_times: List[float] = []
        pos = len(ids) - 1
        t_dec_start = _time.perf_counter()
        for step in range(int(max_new_tokens)):
            tok, tinfo = self._sample(logits, temperature, top_p, rng)
            generated.append(tok)
            meta_tokens.append(tinfo)
            if progress:
                piece = tokenizer.decode([tok], skip_special_tokens=False) if tokenizer is not None else str(tok)
                print(f"[engine] token {step + 1}/{max_new_tokens}: {tok} {piece!r}", flush=True)
            if tok in set(int(s) for s in stop_ids):
                break
            if step + 1 >= int(max_new_tokens):
                break
            pos += 1
            tf0 = _time.perf_counter()
            logits = self.forward_token(tok, pos, caches, need_logits=True)
            step_times.append(_time.perf_counter() - tf0)
            if proc is not None:
                peak = max(peak, int(proc.memory_info().rss))
        t_decode = _time.perf_counter() - t_dec_start
        t_total = _time.perf_counter() - t0
        st1 = self.reader.cache_stats()
        text = tokenizer.decode(generated, skip_special_tokens=True) if tokenizer is not None else ""
        out: Dict[str, Any] = {
            "prompt_tokens": len(ids),
            "max_new_tokens": int(max_new_tokens),
            "generated_tokens": len(generated),
            "generated_ids": generated,
            "texto_bruto": text,
            "temperatura": float(temperature), "top_p": float(top_p), "seed": int(seed),
            "stop_ids": [int(x) for x in stop_ids],
            "parou_em_eos": bool(generated and generated[-1] in set(int(s) for s in stop_ids)),
            "tempos": {
                "prefill_s": round(t_prompt, 3),
                "decode_s": round(t_decode, 3),
                "total_s": round(t_total, 3),
                "step_forward_s": [round(x, 3) for x in step_times],
                "step_forward_mediano_ms": round(1000.0 * float(np.median(step_times)), 1) if step_times else None,
            },
            "tok_s_total": round(len(generated) / max(t_total, 1e-9), 4),
            "tok_s_decode": round(len(generated) / max(t_decode, 1e-9), 4),
            "tok_s_forward": round(len(step_times) / max(sum(step_times), 1e-9), 4) if step_times else None,
            "tokens_meta": meta_tokens[: min(len(meta_tokens), 16)],
            "rss": {
                "inicio_mb": round(rss0 / (1024 * 1024), 2),
                "pico_mb": round(peak / (1024 * 1024), 2),
                "delta_pico_mb": round((peak - rss0) / (1024 * 1024), 2),
            },
            "cache": {
                "antes": st0, "depois": st1,
                "durante": {
                    "page_hits": int(st1["page_hits"] - st0["page_hits"]),
                    "page_misses": int(st1["page_misses"] - st0["page_misses"]),
                    "evictions": int(st1["evictions"] - st0["evictions"]),
                    "bytes_read_disk": int(st1["bytes_read_disk"] - st0["bytes_read_disk"]),
                    "rans_decodes": int(st1.get("rans_decodes", self.reader.stats["rans_decodes"])
                                        - st0.get("rans_decodes", 0)),
                    "prefetch_loaded": int(st1.get("prefetch_loaded", 0) - st0.get("prefetch_loaded", 0)),
                },
                "pin_info": self.pin_info,
            },
            "prefill": {
                "modo": "batch_matmat_qfix_f64", "tokens": len(ids),
                "prefetch": bool(self.enable_prefetch),
                "prefetch_threads": int(self.stats.get("prefetch_threads", 0)),
                "prefetch_tasks": int(self.stats.get("prefetch_tasks", 0)),
                "prefetch_pool_max_workers": int(self.stats.get("prefetch_pool_max_workers", 2)),
                "prefetch_pages_requested": int(self._prefetch_requested),
            },
            "motor": {
                "classe": "MX4Engine", "axpkg": str(self.path.name),
                "kernel": "MX4Native.matmat_qfix_f64 (prefill) + matvec_qfix_f64 (decode) — C/AVX2 0-MUL, Q22",
                "zero_mul_assembly": bool(self.native.audit.get("zero_mul_assembly")),
                "div_instructions_total": int(self.native.audit.get("div_instructions_total", 0)),
                "multiplas_instrucoes_mul": int(self.native.audit.get("mul_instructions_total", -1)),
                "escopo_zero_mul": "kernels MX4Native; atenção/RMSNorm/RoPE/SiLU/amostragem em NumPy host (NÃO 0-MUL completo)",
                "quantizacao_ativacao": "ponto fixo Q22 diadico por vetor (24 bits efetivos)",
                "kv_dtype": str(np.dtype(self.kv_dtype)),
                "kv_disk_dir": str(self.kv_disk_dir) if self.kv_disk_dir else None,
                "page_size": PAGE_SIZE, "seal": "BLAKE3-256",
                "cache_budget_mib": self.reader.cache_budget_mib,
                "pinned_pages": len(self.reader._pinned),
                "max_pinned_pages": int(self.reader.max_pinned_pages),
                "pinned_fraction": round(len(self.reader._pinned) / max(self.reader.capacity_pages, 1), 4),
                "lru_capacity_pages": int(self.reader.capacity_pages - len(self.reader._pinned)),
            },
        }
        if use_tri_guarda and prompt_text is not None:
            try:
                from axia_lang import tri_guarda as TG
                tg = TG.executar_tri_guarda(prompt_text, text)
                out["tri_guarda"] = {
                    "ok": bool(tg.get("ok")),
                    "resposta_final": tg.get("resposta"),
                    "checks": tg.get("checks"),
                    "passo_timeline": tg.get("passo_timeline"),
                }
            except Exception as exc:
                out["tri_guarda"] = {"ok": False, "erro": f"{type(exc).__name__}: {exc}"}
        return out


__all__ = [
    "PAGE_SIZE", "SEAL_BYTES", "HEADER_MAGIC", "SECTION_MAGIC", "CACHE_BUDGET_MAX_MIB",
    "CACHE_BUDGET_DEFAULT_MIB", "TamperError", "b3_digest", "b3_hex", "pack_sealed_pages",
    "verify_sealed_pages", "unpack_sealed_pages", "PagedAxpkgReader", "build_axk3_cartridge",
    "plan_engine_pins", "build_qwen_chat_prompt", "MX4Engine",
]
