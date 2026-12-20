"""Axia Engine MX4 — cartucho `.axk3.axpkg` paginado 256 KiB selado BLAKE3 + leitura LRU <= 200 MiB.

Formato:
  página 0 (256 KiB): header selado (magic AXK3PK01, versão, JSON manifest, BLAKE3(area))
  páginas seguintes: uma seção selada por tensor (pack_pages com magic AXT3 + rANS bit-exato),
  alinhada a 256 KiB; o manifest registra first_page/pages/raw/comp Blake3.
"""
from __future__ import annotations

import hashlib
import json
import os
import struct
from collections import OrderedDict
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

    def __init__(self, path: Any, cache_budget_mib: int = CACHE_BUDGET_DEFAULT_MIB):
        if cache_budget_mib > CACHE_BUDGET_MAX_MIB:
            raise ValueError(f"cache_budget_mib={cache_budget_mib} excede o teto estrito de {CACHE_BUDGET_MAX_MIB} MiB")
        self.path = Path(path)
        self.cache_budget_mib = int(cache_budget_mib)
        self.cache_budget_bytes = int(cache_budget_mib) * 1024 * 1024
        self._cache: "OrderedDict[int, bytes]" = OrderedDict()
        self._cache_bytes = 0
        self.stats = {"page_hits": 0, "page_misses": 0, "evictions": 0, "bytes_read_disk": 0,
                      "tamper_errors": 0, "tensors_read": 0, "rans_decodes": 0}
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
        self._page_index = {i: None for i in range(0)}  # reservado

    def _read_page_uncached(self, page_idx: int) -> bytes:
        if page_idx < 0 or page_idx >= self.page_count:
            raise TamperError(f"pagina fora do arquivo: {page_idx}")
        with self.path.open("rb") as f:
            f.seek(page_idx * PAGE_SIZE)
            raw = f.read(PAGE_SIZE)
        self.stats["bytes_read_disk"] += len(raw)
        if len(raw) != PAGE_SIZE:
            self.stats["tamper_errors"] += 1
            raise TamperError(f"pagina {page_idx} truncada")
        seal = raw[PAGE_SIZE - SEAL_BYTES:]
        area = raw[:PAGE_SIZE - SEAL_BYTES]
        if seal != b3_digest(area):
            self.stats["tamper_errors"] += 1
            raise TamperError(f"selo BLAKE3 invalido na pagina {page_idx}")
        return area

    def read_page(self, page_idx: int) -> bytes:
        if page_idx in self._cache:
            self.stats["page_hits"] += 1
            self._cache.move_to_end(page_idx)
            return self._cache[page_idx]
        self.stats["page_misses"] += 1
        area = self._read_page_uncached(page_idx)
        self._cache[page_idx] = area
        self._cache_bytes += len(area)
        while self._cache_bytes > self.cache_budget_bytes and self._cache:
            _, old = self._cache.popitem(last=False)
            self._cache_bytes -= len(old)
            self.stats["evictions"] += 1
        return area

    def cache_stats(self) -> Dict[str, Any]:
        total = self.stats["page_hits"] + self.stats["page_misses"]
        return {
            "page_hits": self.stats["page_hits"], "page_misses": self.stats["page_misses"],
            "hit_rate_pct": round(100.0 * self.stats["page_hits"] / total, 2) if total else 0.0,
            "evictions": self.stats["evictions"], "cache_bytes": self._cache_bytes,
            "cache_mib": round(self._cache_bytes / (1024 * 1024), 2),
            "cache_budget_mib": self.cache_budget_mib,
            "cache_budget_strict_ok": bool(self._cache_bytes <= 200 * 1024 * 1024),
            "bytes_read_disk": self.stats["bytes_read_disk"],
            "tamper_errors": self.stats["tamper_errors"],
        }

    def read_tensor_raw(self, name: str, verify_rans: bool = True) -> bytes:
        rec = self.tensors.get(name)
        if rec is None:
            raise KeyError(f"tensor ausente no cartucho: {name}")
        first_page = int(rec["first_page"])
        pages = int(rec["pages"])
        # monta blob de páginas seladas a partir do cache paginado
        blob = bytearray()
        for k in range(pages):
            area = self.read_page(first_page + k)
            # recomputa selo? a página já foi validada na leitura; guardamos o selo derivado
            blob += area
            blob += b3_digest(area)
        v = verify_sealed_pages(bytes(blob), SECTION_MAGIC)
        if not v["ok"]:
            self.stats["tamper_errors"] += 1
            raise TamperError(f"secao selada invalida para {name}: {v}")
        comp = unpack_sealed_pages(bytes(blob), SECTION_MAGIC)
        if rec.get("blake3_comp") and b3_hex(comp) != rec["blake3_comp"]:
            self.stats["tamper_errors"] += 1
            raise TamperError(f"blake3 do payload comprimido divergente em {name}")
        from axia_forge.rans_fast import rans_decode_fast
        raw = rans_decode_fast(comp)
        self.stats["rans_decodes"] += 1
        if rec.get("raw_bytes") is not None and len(raw) != int(rec["raw_bytes"]):
            self.stats["tamper_errors"] += 1
            raise TamperError(f"tamanho decodificado divergente em {name}: {len(raw)} != {rec['raw_bytes']}")
        if verify_rans and rec.get("blake3_raw") and b3_hex(raw) != rec["blake3_raw"]:
            self.stats["tamper_errors"] += 1
            raise TamperError(f"blake3 do payload decodificado divergente em {name}")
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


__all__ = [
    "PAGE_SIZE", "SEAL_BYTES", "HEADER_MAGIC", "SECTION_MAGIC", "CACHE_BUDGET_MAX_MIB",
    "CACHE_BUDGET_DEFAULT_MIB", "TamperError", "b3_digest", "b3_hex", "pack_sealed_pages",
    "verify_sealed_pages", "unpack_sealed_pages", "PagedAxpkgReader", "build_axk3_cartridge",
]
