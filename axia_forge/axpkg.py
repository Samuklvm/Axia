"""Formato binário Axia-Forge `.axpkg` v1 (páginas contíguas de 256 KiB, LRU, codecs 0-MUL).

Layout do arquivo:
  [header 80 B: AXPK\\x01, versão, manifesto, offset de dados, tamanho, SHA-256 global]
  [manifesto JSON UTF-8 + padding até a primeira página de 256 KiB]
  [páginas de dados contíguas de 256 KiB; cada tensor começa em uma página alinhada]

O SHA-256 global cobre `manifesto || dados` (sem o header). Cada tensor também tem
SHA-256 próprio verificado na leitura. Codecs disponíveis (todos sem multiplicação):
  - Q8_EMBED       : int8 quantizado (pesos/embeddings; shift diádico no manifesto)
  - T3_DYADIC_LUT  : códigos 2-bit empacotados (4/peso) + LUT ternária [0,+1,-1,0]
  - GHP_BANACH_V1  : camada lossless nibble-plane (0 MUL) compatível com o pipeline GHP-Banach
  - Q16_FIXED      : inteiros int16 fixos (normas/bias)
"""
from __future__ import annotations

from collections import OrderedDict
from pathlib import Path
import hashlib
import json
import os
import struct
import tempfile
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

AXPKG_MAGIC = b"AXPK\x01\x00\x00\x00"
AXPKG_VERSION = 1
PAGE_SIZE = 256 * 1024
HEADER_FMT = "<8sIIQQQ32sII"
HEADER_SIZE = struct.calcsize(HEADER_FMT)
CODECS = ("Q8_EMBED", "T3_DYADIC_LUT", "GHP_BANACH_V1", "Q16_FIXED")


def align_up(x: int, align: int) -> int:
    return ((int(x) + int(align) - 1) // int(align)) * int(align)


def _sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


# ---------------------------------------------------------------------------
# Codecs 0-MUL
# ---------------------------------------------------------------------------
def encode_q8_embed(arr: Any) -> Tuple[np.ndarray, int]:
    """Converte float/int para int8 + shift diádico (2^shift) sem multiplicação no decode."""
    a = np.asarray(arr)
    if a.dtype == np.int8:
        return a.copy(), 0
    if np.issubdtype(a.dtype, np.floating):
        mx = float(np.max(np.abs(a))) if a.size else 0.0
        if mx == 0.0:
            return np.zeros(a.shape, dtype=np.int8), 0
        exp = int(np.floor(np.log2(mx / 127.0))) if mx > 127.0 else int(np.floor(np.log2(max(mx, 1e-12) / 127.0)))
        exp = max(-12, min(12, exp))
        scale = 2.0 ** exp
        q = np.clip(np.rint(a / scale), -127, 127).astype(np.int8)
        return q, -exp
    return np.clip(a, -127, 127).astype(np.int8), 0


T3_LUT = np.array([0, 1, -1, 0], dtype=np.int8)


def encode_t3_dyadic_lut(arr: Any) -> np.ndarray:
    """Empacota valores ternários {-1,0,+1} em códigos 2-bit (4 por byte), LUT 0-MUL."""
    a = np.asarray(arr)
    flat = a.reshape(-1)
    if not np.all(np.isin(flat, (-1, 0, 1))):
        raise ValueError("T3_DYADIC_LUT exige valores em {-1, 0, +1}")
    codes = np.zeros(flat.size, dtype=np.uint8)
    codes[flat == 1] = 1
    codes[flat == -1] = 2
    pad = (-flat.size) % 4
    if pad:
        codes = np.concatenate([codes, np.zeros(pad, dtype=np.uint8)])
    codes = codes.reshape(-1, 4)
    packed = (codes[:, 0] | (codes[:, 1] << 2) | (codes[:, 2] << 4) | (codes[:, 3] << 6)).astype(np.uint8)
    return packed


def decode_t3_dyadic_lut(blob: bytes, shape: List[int], nbytes: Optional[int] = None) -> np.ndarray:
    packed = np.frombuffer(blob, dtype=np.uint8)
    n = int(np.prod(shape)) if shape else 0
    if nbytes is not None:
        n = int(nbytes)
    if n == 0:
        return np.zeros(shape or [0], dtype=np.int8)
    codes = np.empty((packed.size, 4), dtype=np.uint8)
    codes[:, 0] = packed & 3
    codes[:, 1] = (packed >> 2) & 3
    codes[:, 2] = (packed >> 4) & 3
    codes[:, 3] = (packed >> 6) & 3
    vals = T3_LUT[codes.reshape(-1)[:n]]
    return vals.reshape(shape)


def encode_ghp_banach(arr: Any) -> bytes:
    """GHP_BANACH_V1 (lossless, 0 MUL): separa plano baixo/alto de nibbles (2 por byte)."""
    a = np.asarray(arr, dtype=np.int8).reshape(-1)
    u = a.view(np.uint8)
    n = u.size
    lo = (u & 0x0F).astype(np.uint8)
    hi = ((u >> 4) & 0x0F).astype(np.uint8)
    pad = n % 2
    if pad:
        lo = np.concatenate([lo, np.zeros(1, dtype=np.uint8)])
        hi = np.concatenate([hi, np.zeros(1, dtype=np.uint8)])
    lo_p = (lo[0::2] | (lo[1::2] << 4)).astype(np.uint8)
    hi_p = (hi[0::2] | (hi[1::2] << 4)).astype(np.uint8)
    return lo_p.tobytes() + hi_p.tobytes()


def decode_ghp_banach(blob: bytes, shape: List[int]) -> np.ndarray:
    n = int(np.prod(shape)) if shape else 0
    if n == 0:
        return np.zeros(shape or [0], dtype=np.int8)
    half = (len(blob) + 1) // 2
    lo_p = np.frombuffer(blob[:half], dtype=np.uint8)
    hi_p = np.frombuffer(blob[half:], dtype=np.uint8)
    lo = np.empty(lo_p.size * 2, dtype=np.uint8)
    lo[0::2] = lo_p & 0x0F
    lo[1::2] = (lo_p >> 4) & 0x0F
    hi = np.empty(hi_p.size * 2, dtype=np.uint8)
    hi[0::2] = hi_p & 0x0F
    hi[1::2] = (hi_p >> 4) & 0x0F
    u = (lo[:n] | (hi[:n] << 4)).astype(np.uint8)
    return u.view(np.int8).reshape(shape)


# ---------------------------------------------------------------------------
# Writer em streaming
# ---------------------------------------------------------------------------
class AxpkgWriter:
    """Escritor streaming de `.axpkg` v1: tensores são gravados em páginas de 256 KiB."""

    def __init__(self, path: Any, model: Optional[Dict[str, Any]] = None,
                 tokenizer: Optional[Dict[str, Any]] = None, *, page_size: int = PAGE_SIZE,
                 meta: Optional[Dict[str, Any]] = None) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.page_size = int(page_size)
        if self.page_size <= 0 or (self.page_size & (self.page_size - 1)) != 0:
            raise ValueError("page_size deve ser potência de dois")
        self.model = dict(model or {})
        self.tokenizer = dict(tokenizer or {})
        self.meta = dict(meta or {})
        self.entries: List[Dict[str, Any]] = []
        self._names: set = set()
        self._next_offset = 0
        self._tmp = tempfile.NamedTemporaryFile(delete=False, dir=str(self.path.parent), prefix=".axpkg_tmp_")
        self._closed = False

    def add_tensor(self, name: str, array: Any, codec: str = "Q8_EMBED", **params: Any) -> Dict[str, Any]:
        if self._closed:
            raise RuntimeError("writer já finalizado")
        if name in self._names:
            raise ValueError(f"tensor duplicado: {name}")
        if codec not in CODECS:
            raise ValueError(f"codec desconhecido: {codec}")
        arr = np.asarray(array)
        if codec == "Q8_EMBED":
            q, shift_q = encode_q8_embed(arr)
            arr_out = q
            blob = q.tobytes()
            dtype = "int8"
            params.setdefault("shift", 0)
            if arr.dtype != np.int8 and "shift_quant" not in params:
                params["shift_quant"] = int(shift_q)
        elif codec == "T3_DYADIC_LUT":
            arr_out = arr.astype(np.int8)
            if not np.all(np.isin(arr_out, (-1, 0, 1))):
                raise ValueError("T3_DYADIC_LUT exige {-1,0,+1}")
            blob = encode_t3_dyadic_lut(arr_out).tobytes()
            dtype = "int8"
            params.setdefault("lut", [0, 1, -1, 0])
            params.setdefault("numel", int(arr_out.size))
        elif codec == "GHP_BANACH_V1":
            arr_out = arr.astype(np.int8)
            blob = encode_ghp_banach(arr_out)
            dtype = "int8"
            params.setdefault("mode", "nibble_plane_v1")
        elif codec == "Q16_FIXED":
            arr_out = arr.astype(np.int16)
            blob = arr_out.tobytes()
            dtype = "int16"
        else:  # pragma: no cover
            raise ValueError(codec)
        shape = [int(s) for s in arr_out.shape]
        offset = align_up(self._next_offset, self.page_size)
        pad = offset - self._next_offset
        if pad:
            # preenche páginas com zeros em blocos (streaming)
            left = pad
            zero_chunk = b"\x00" * min(left, 1024 * 1024)
            while left > 0:
                n = min(left, len(zero_chunk))
                self._tmp.write(zero_chunk[:n])
                left -= n
        self._tmp.write(blob)
        self._next_offset = offset + len(blob)
        self._names.add(name)
        entry: Dict[str, Any] = {
            "name": name, "codec": codec, "shape": shape, "dtype": dtype,
            "offset": int(offset), "page_index": int(offset // self.page_size),
            "nbytes": int(len(blob)), "pages": int((len(blob) + self.page_size - 1) // self.page_size) or 1,
            "sha256": _sha256_bytes(blob),
        }
        entry.update(params)
        self.entries.append(entry)
        return entry

    def finalize(self) -> Dict[str, Any]:
        if self._closed:
            raise RuntimeError("writer já finalizado")
        self._closed = True
        self._tmp.flush()
        self._tmp.close()
        tmp_name = self._tmp.name
        manifest: Dict[str, Any] = {
            "format": "axpkg", "version": AXPKG_VERSION, "page_size": self.page_size,
            "model": self.model, "tokenizer": self.tokenizer, "tensors": self.entries,
            "meta": self.meta,
        }
        manifest_bytes = json.dumps(manifest, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        data_offset = align_up(HEADER_SIZE + len(manifest_bytes), self.page_size)
        h = hashlib.sha256()
        h.update(manifest_bytes)
        with open(tmp_name, "rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                h.update(chunk)
        digest = h.digest()
        total_size = data_offset + self._next_offset
        header = struct.pack(HEADER_FMT, AXPKG_MAGIC, AXPKG_VERSION, HEADER_SIZE,
                             len(manifest_bytes), data_offset, total_size, digest, self.page_size, 0)
        final_tmp = self.path.with_suffix(self.path.suffix + ".writing")
        try:
            with open(final_tmp, "wb") as out:
                out.write(header)
                out.write(manifest_bytes)
                pad = data_offset - HEADER_SIZE - len(manifest_bytes)
                if pad:
                    zero_chunk = b"\x00" * min(pad, 1024 * 1024)
                    left = pad
                    while left > 0:
                        n = min(left, len(zero_chunk))
                        out.write(zero_chunk[:n])
                        left -= n
                with open(tmp_name, "rb") as f:
                    for chunk in iter(lambda: f.read(1024 * 1024), b""):
                        out.write(chunk)
            os.replace(final_tmp, self.path)
        finally:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            try:
                if final_tmp.exists():
                    final_tmp.unlink()
            except OSError:
                pass
        return {
            "path": str(self.path), "total_size": int(total_size), "data_offset": int(data_offset),
            "page_size": self.page_size, "tensors": len(self.entries),
            "sha256": digest.hex(), "manifest": manifest,
        }


# ---------------------------------------------------------------------------
# Reader com cache LRU de páginas 256 KiB
# ---------------------------------------------------------------------------
class AxpkgError(Exception):
    pass


class AxpkgReader:
    """Leitor `.axpkg` v1 com verificação SHA-256 e cache LRU respeitando `max_hot_mib`."""

    def __init__(self, path: Any, *, max_hot_mib: float = 16.0, verify: bool = True) -> None:
        self.path = Path(path)
        if not self.path.is_file():
            raise AxpkgError(f"arquivo .axpkg não encontrado: {self.path}")
        self._f = open(self.path, "rb")
        try:
            raw_header = self._f.read(HEADER_SIZE)
            if len(raw_header) != HEADER_SIZE:
                raise AxpkgError("header .axpkg truncado")
            (magic, version, header_size, manifest_len, data_offset, total_size,
             digest, page_size, flags) = struct.unpack(HEADER_FMT, raw_header)
            if not magic.startswith(b"AXPK\x01"):
                raise AxpkgError("magic inválido (esperado AXPK\\x01)")
            if version != AXPKG_VERSION:
                raise AxpkgError(f"versão .axpkg não suportada: {version}")
            if header_size != HEADER_SIZE or page_size <= 0 or (page_size & (page_size - 1)) != 0:
                raise AxpkgError("header .axpkg inconsistente")
            file_size = self.path.stat().st_size
            if total_size != file_size or data_offset > total_size or data_offset < HEADER_SIZE + manifest_len:
                raise AxpkgError("tamanho/offset .axpkg inconsistentes")
            self.magic = magic
            self.version = version
            self.page_size = int(page_size)
            self.data_offset = int(data_offset)
            self.total_size = int(total_size)
            self.digest = digest.hex()
            self.flags = flags
            manifest_bytes = self._f.read(int(manifest_len))
            try:
                manifest = json.loads(manifest_bytes.decode("utf-8"))
            except Exception as exc:
                raise AxpkgError(f"manifesto JSON inválido: {exc}") from exc
            if not isinstance(manifest, dict) or manifest.get("format") != "axpkg":
                raise AxpkgError("manifesto sem format=axpkg")
            self.manifest: Dict[str, Any] = manifest
            self.model: Dict[str, Any] = dict(manifest.get("model") or {})
            self.tokenizer: Dict[str, Any] = dict(manifest.get("tokenizer") or {})
            self.meta: Dict[str, Any] = dict(manifest.get("meta") or {})
            self.entries: List[Dict[str, Any]] = list(manifest.get("tensors") or [])
            self._by_name: Dict[str, Dict[str, Any]] = {str(e["name"]): e for e in self.entries}
            self._manifest_bytes = manifest_bytes
            if verify:
                h = hashlib.sha256()
                h.update(manifest_bytes)
                self._f.seek(self.data_offset)
                for chunk in iter(lambda: self._f.read(1024 * 1024), b""):
                    h.update(chunk)
                if h.hexdigest() != self.digest:
                    raise AxpkgError("SHA-256 global do .axpkg diverge do header")
            self._max_hot_mib = max(0.0, float(max_hot_mib))
            self._max_pages = max(1, int((self._max_hot_mib * 1024 * 1024) // self.page_size))
            self._cache: "OrderedDict[int, bytes]" = OrderedDict()
            self.stats: Dict[str, int] = {"pages_loaded": 0, "hits": 0, "misses": 0, "evictions": 0}
            # valida alinhamento de páginas dos tensores
            for e in self.entries:
                if int(e.get("offset", 0)) % self.page_size != 0:
                    raise AxpkgError(f"tensor fora do alinhamento de página: {e.get('name')}")
        except Exception:
            self._f.close()
            raise

    def __enter__(self) -> "AxpkgReader":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def close(self) -> None:
        try:
            self._f.close()
        except Exception:
            pass

    # -- LRU -----------------------------------------------------------------
    def _load_page(self, page_offset: int) -> bytes:
        page_offset = int(page_offset)
        if page_offset in self._cache:
            self._cache.move_to_end(page_offset)
            self.stats["hits"] += 1
            return self._cache[page_offset]
        self.stats["misses"] += 1
        self._f.seek(self.data_offset + page_offset)
        data = self._f.read(self.page_size)
        if not data:
            raise AxpkgError(f"página ausente no .axpkg: offset {page_offset}")
        self._cache[page_offset] = data
        self.stats["pages_loaded"] += 1
        while len(self._cache) > self._max_pages:
            self._cache.popitem(last=False)
            self.stats["evictions"] += 1
        return data

    def get_tensor_raw(self, name: str) -> bytes:
        if name not in self._by_name:
            raise KeyError(name)
        e = self._by_name[name]
        off = int(e["offset"])
        nbytes = int(e["nbytes"])
        start = (off // self.page_size) * self.page_size
        end = off + nbytes
        out = bytearray()
        cur = start
        first = True
        while cur < end:
            page = self._load_page(cur)
            lo = (off - cur) if first else 0
            hi = min(len(page), end - cur)
            out.extend(page[lo:hi])
            first = False
            cur += self.page_size
        blob = bytes(out[:nbytes])
        if _sha256_bytes(blob) != str(e.get("sha256", "")):
            raise AxpkgError(f"SHA-256 do tensor '{name}' diverge")
        return blob

    def get_tensor(self, name: str) -> np.ndarray:
        e = self._by_name[name]
        blob = self.get_tensor_raw(name)
        codec = str(e.get("codec"))
        shape = [int(s) for s in e.get("shape") or []]
        if codec in ("Q8_EMBED", "Q16_FIXED"):
            dtype = np.int8 if e.get("dtype") == "int8" else np.int16
            arr = np.frombuffer(blob, dtype=dtype).copy()
        elif codec == "T3_DYADIC_LUT":
            arr = decode_t3_dyadic_lut(blob, shape, int(e.get("numel", int(np.prod(shape)))))
        elif codec == "GHP_BANACH_V1":
            arr = decode_ghp_banach(blob, shape)
        else:
            raise AxpkgError(f"codec desconhecido no manifesto: {codec}")
        return arr.reshape(shape)

    def list_tensors(self) -> List[Dict[str, Any]]:
        return [dict(e) for e in self.entries]

    def cache_stats(self) -> Dict[str, Any]:
        hot_bytes = len(self._cache) * self.page_size
        return {**self.stats, "hot_pages": len(self._cache), "max_hot_pages": self._max_pages,
                "hot_bytes": hot_bytes, "max_hot_mib": self._max_hot_mib,
                "page_size": self.page_size}


def inspect_axpkg(path: Any, *, verify: bool = True, max_hot_mib: float = 1.0) -> Dict[str, Any]:
    """Inspeção leve: header, manifesto, codecs, páginas e verificação SHA-256."""
    with AxpkgReader(path, max_hot_mib=max_hot_mib, verify=verify) as r:
        codecs: Dict[str, int] = {}
        pages = 0
        for e in r.entries:
            codecs[str(e["codec"])] = codecs.get(str(e["codec"]), 0) + 1
            pages += int(e.get("pages", 1))
        return {
            "path": str(path), "magic": "AXPK\\x01", "version": r.version,
            "page_size": r.page_size, "data_offset": r.data_offset, "total_size": r.total_size,
            "global_sha256": r.digest, "tensors": len(r.entries), "codecs": codecs,
            "data_pages": pages, "model": r.model, "tokenizer": r.tokenizer,
            "entry_preview": r.entries[:8], "cache": r.cache_stats(),
        }


__all__ = [
    "AXPKG_MAGIC", "AXPKG_VERSION", "PAGE_SIZE", "HEADER_FMT", "HEADER_SIZE", "CODECS",
    "AxpkgWriter", "AxpkgReader", "AxpkgError", "inspect_axpkg",
    "encode_t3_dyadic_lut", "decode_t3_dyadic_lut", "encode_ghp_banach", "decode_ghp_banach",
    "encode_q8_embed", "T3_LUT",
]
