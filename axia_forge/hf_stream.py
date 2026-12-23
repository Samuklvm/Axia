"""Streaming Hugging Face safetensors index/reader (v0.6.6).

- `parse_hf_safetensors_index(index_path_or_url, hf_token=None, repo_id=None)`:
  reads an official `model.safetensors.index.json` (`metadata` + `weight_map`) or
  a single `.safetensors` file and maps every tensor to layers 0..N / globals / shards.
  Never silently creates synthetic layers: invalid schema raises ValueError.
- `StreamingSafetensorsReader`: mmap/seek tensor-at-a-time reader supporting
  BF16, F16, F32, U8 (packed MXFP4 + E8M0 scales), I8/U8 etc.  Never calls
  `read_bytes()` on the whole shard.
"""
from __future__ import annotations

import json
import os
import re
import struct
from pathlib import Path
from typing import Any, Dict, Iterable, Iterator, List, Optional, Sequence, Tuple

import numpy as np


def _dtype_itemsize(dtype: str) -> int:
    d = str(dtype).upper()
    if d in ("BF16", "F16", "I16", "U16"):
        return 2
    if d in ("F32", "I32", "U32"):
        return 4
    if d in ("F64", "I64", "U64"):
        return 8
    if d in ("I8", "U8", "BOOL", "F8_E4M3", "F8_E5M2"):
        return 1
    raise ValueError(f"dtype safetensors não suportado: {dtype}")


def _shape_numel(shape: Sequence[int]) -> int:
    n = 1
    for s in shape:
        n *= int(s)
    return int(n)


def raw_to_float32(raw: bytes | memoryview, dtype: str, shape: Sequence[int]) -> np.ndarray:
    d = str(dtype).upper()
    shape_t = tuple(int(x) for x in shape)
    if d == "BF16":
        u = np.frombuffer(raw, dtype="<u2").astype("<u4") << np.uint32(16)
        return u.view("<f4").reshape(shape_t).copy()
    if d == "F16":
        return np.frombuffer(raw, dtype="<f2").astype(np.float32).reshape(shape_t).copy()
    if d == "F32":
        return np.frombuffer(raw, dtype="<f4").reshape(shape_t).copy()
    if d == "F64":
        return np.frombuffer(raw, dtype="<f8").astype(np.float32).reshape(shape_t).copy()
    if d in ("I8", "U8", "BOOL", "F8_E4M3", "F8_E5M2"):
        return np.frombuffer(raw, dtype=np.uint8).astype(np.float32).reshape(shape_t).copy()
    if d in ("I16", "U16"):
        return np.frombuffer(raw, dtype="<i2" if d == "I16" else "<u2").astype(np.float32).reshape(shape_t).copy()
    if d in ("I32", "U32"):
        return np.frombuffer(raw, dtype="<i4" if d == "I32" else "<u4").astype(np.float32).reshape(shape_t).copy()
    if d in ("I64", "U64"):
        return np.frombuffer(raw, dtype="<i8" if d == "I64" else "<u8").astype(np.float32).reshape(shape_t).copy()
    raise ValueError(f"dtype safetensors não suportado: {dtype}")


def tensor_nbytes(dtype: str, shape: Sequence[int]) -> int:
    return int(_shape_numel(shape) * _dtype_itemsize(dtype))


class StreamingSafetensorsReader:
    """Leitor `.safetensors` streaming com `seek()` + `readinto()` em buffer reutilizável.

    v0.6.7 (Forja Anti-Crash): proibido `mmap` de shard inteiro (16,99 GB). Lê apenas
    os 8 B iniciais + cabeçalho JSON e busca 1 tensor/especialista por vez via
    `file.seek(data_start + offset)` + `file.readinto(reusable_buffer)` usando um
    buffer fixo pré-alocado (padrão 32 MiB, sob demanda).
    """

    DEFAULT_REUSABLE_BUFFER_BYTES = 32 * 1024 * 1024
    MIN_REUSABLE_BUFFER_BYTES = 1 * 1024 * 1024
    MAX_REUSABLE_BUFFER_BYTES = 64 * 1024 * 1024

    def __init__(self, path: Any, reusable_buffer_bytes: int = DEFAULT_REUSABLE_BUFFER_BYTES) -> None:
        self.path = Path(path)
        if not self.path.exists():
            raise FileNotFoundError(f"safetensors ausente: {self.path}")
        self._fh = None
        self._lock = None
        try:
            import threading
            self._lock = threading.RLock()
        except Exception:
            self._lock = None
        cap = int(reusable_buffer_bytes or self.DEFAULT_REUSABLE_BUFFER_BYTES)
        self.reusable_buffer_bytes = max(self.MIN_REUSABLE_BUFFER_BYTES,
                                         min(cap, self.MAX_REUSABLE_BUFFER_BYTES))
        self._reusable_buf: Optional[bytearray] = None
        self.mmap_used = False
        self.readinto_calls = 0
        self.bytes_read_total = 0
        with self.path.open("rb") as f:
            n = struct.unpack("<Q", f.read(8))[0]
            if n <= 0 or n > 128 * 1024 * 1024:
                raise ValueError(f"header safetensors inválido: {n} bytes")
            hdr = json.loads(f.read(n).decode("utf-8"))
        self.header = hdr
        self.metadata = hdr.get("__metadata__", {}) or {}
        self.tensors: Dict[str, Dict[str, Any]] = {k: v for k, v in hdr.items() if k != "__metadata__"}
        self.data_start = 8 + n
        self.file_size = self.path.stat().st_size
        for name, ent in self.tensors.items():
            if not isinstance(ent, dict) or "data_offsets" not in ent or "dtype" not in ent or "shape" not in ent:
                raise ValueError(f"entrada de tensor inválida em {self.path.name}: {name}")
            a, b = (int(x) for x in ent["data_offsets"])
            expected = tensor_nbytes(ent["dtype"], ent["shape"])
            if a < 0 or b < a or self.data_start + b > self.file_size or (b - a) < 0:
                raise ValueError(f"offsets inválidos em {name}: {a}..{b}")
            ent["_nbytes"] = b - a
            ent["_expected_nbytes"] = expected

    def _ensure_fh(self) -> None:
        if self._fh is None or getattr(self._fh, "closed", False):
            self._fh = self.path.open("rb")

    def _ensure_buf(self) -> bytearray:
        if self._reusable_buf is None:
            self._reusable_buf = bytearray(self.reusable_buffer_bytes)
        return self._reusable_buf

    def _readinto_exact(self, mv: memoryview) -> int:
        """Lê exatamente `len(mv)` bytes do file handle atual usando `readinto`."""
        total = 0
        want = len(mv)
        while total < want:
            n = self._fh.readinto(mv[total:])
            self.readinto_calls += 1
            if not n:
                break
            total += int(n)
        self.bytes_read_total += total
        return total

    def _read_at(self, offset: int, size: int) -> bytes:
        """Lê exatamente `size` bytes a partir de `offset` via `seek()` + `readinto()`."""
        if size <= 0:
            return b""
        lock = self._lock
        if lock is not None:
            lock.acquire()
        try:
            self._ensure_fh()
            self._fh.seek(int(offset))
            buf = self._ensure_buf()
            cap = len(buf)
            if size <= cap:
                mv = memoryview(buf)[:size]
                got = self._readinto_exact(mv)
                return bytes(mv[:got])
            out = bytearray(size)
            mv_out = memoryview(out)
            pos = 0
            while pos < size:
                take = min(cap, size - pos)
                mv_chunk = memoryview(buf)[:take]
                got = self._readinto_exact(mv_chunk)
                if got <= 0:
                    break
                mv_out[pos:pos + got] = mv_chunk[:got]
                pos += got
                if got < take:
                    break
            return bytes(mv_out[:pos])
        finally:
            if lock is not None:
                lock.release()

    def stats(self) -> Dict[str, Any]:
        return {
            "path": str(self.path),
            "file_size": int(self.file_size),
            "tensors": len(self.tensors),
            "mmap_used": False,
            "reusable_buffer_bytes": int(self.reusable_buffer_bytes),
            "buffer_allocated": self._reusable_buf is not None,
            "readinto_calls": int(self.readinto_calls),
            "bytes_read_total": int(self.bytes_read_total),
        }

    def keys(self) -> List[str]:
        return list(self.tensors.keys())

    def __contains__(self, name: str) -> bool:
        return name in self.tensors

    def shape(self, name: str) -> Tuple[int, ...]:
        return tuple(int(x) for x in self.tensors[name]["shape"])

    def dtype(self, name: str) -> str:
        return str(self.tensors[name]["dtype"])

    def nbytes(self, name: str) -> int:
        return int(self.tensors[name]["_nbytes"])

    def read_raw(self, name: str) -> bytes:
        ent = self.tensors[name]
        a, b = (int(x) for x in ent["data_offsets"])
        n = b - a
        data = self._read_at(self.data_start + a, n)
        if len(data) != n:
            raise IOError(f"leitura truncada de {name}: {len(data)} != {n}")
        return data

    def iter_raw(self, name: str, chunk_bytes: int = 1 << 20) -> Iterator[bytes]:
        """Itera bytes brutos do tensor em blocos (sem carregar o tensor inteiro)."""
        ent = self.tensors[name]
        a, b = (int(x) for x in ent["data_offsets"])
        size = b - a
        off = 0
        while off < size:
            n = min(int(chunk_bytes), size - off)
            data = self._read_at(self.data_start + a + off, n)
            if len(data) != n:
                raise IOError(f"leitura truncada em streaming de {name}")
            yield data
            off += n

    def read_raw_rows(self, name: str, start: int, count: int) -> bytes:
        ent = self.tensors[name]
        shape = self.shape(name)
        if len(shape) < 1 or shape[0] <= 0:
            raise ValueError(f"tensor {name} sem dimensão de linhas")
        if start < 0 or count < 0 or start + count > shape[0]:
            raise IndexError(f"linhas fora do intervalo em {name}: {start}+{count} > {shape[0]}")
        row_bytes = int(_shape_numel(shape[1:]) * _dtype_itemsize(ent["dtype"]))
        a, b = (int(x) for x in ent["data_offsets"])
        off = a + start * row_bytes
        nbytes = count * row_bytes
        if off + nbytes > b:
            raise ValueError(f"linhas excedem o tensor {name}")
        data = self._read_at(self.data_start + off, nbytes)
        if len(data) != nbytes:
            raise IOError(f"leitura truncada de linhas de {name}")
        return data

    def read(self, name: str) -> np.ndarray:
        ent = self.tensors[name]
        raw = self.read_raw(name)
        return raw_to_float32(raw, ent["dtype"], self.shape(name))

    def read_uint8(self, name: str) -> np.ndarray:
        ent = self.tensors[name]
        raw = self.read_raw(name)
        return np.frombuffer(raw, dtype=np.uint8).reshape(self.shape(name)).copy()

    def read_rows(self, name: str, start: int, count: int) -> np.ndarray:
        ent = self.tensors[name]
        raw = self.read_raw_rows(name, start, count)
        shape = self.shape(name)
        return raw_to_float32(raw, ent["dtype"], (count,) + shape[1:])

    def blake3_tensor(self, name: str, chunk_bytes: int = 1 << 20) -> str:
        import blake3
        h = blake3.blake3()
        for chunk in self.iter_raw(name, chunk_bytes):
            h.update(chunk)
        return h.hexdigest()

    def close(self) -> None:
        fh = self._fh
        self._fh = None
        self._reusable_buf = None
        if fh is not None:
            try:
                fh.close()
            except Exception:
                pass

    def __enter__(self) -> "StreamingSafetensorsReader":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()


_LAYER_RE = re.compile(r"(?:^|\.)layers\.(\d+)\.|(?:^|\.)layer_?(\d+)\.")


def _layer_of_tensor(name: str) -> Optional[int]:
    m = _LAYER_RE.search(name)
    if not m:
        return None
    return int(m.group(1) if m.group(1) is not None else m.group(2))


def _nbytes_from_entry(name: str, ent: Dict[str, Any]) -> int:
    try:
        return int(ent.get("nbytes") or ent.get("_nbytes") or tensor_nbytes(ent["dtype"], ent["shape"]))
    except Exception:
        return int(ent.get("nbytes") or 0)


def _single_safetensors_to_index(path: Path, repo_id: Optional[str]) -> Dict[str, Any]:
    with StreamingSafetensorsReader(path) as rd:
        weight_map: Dict[str, str] = {}
        meta: Dict[str, Any] = {"__metadata__": dict(rd.metadata)}
        for name, ent in rd.tensors.items():
            weight_map[name] = path.name
            meta[name] = {"dtype": ent["dtype"], "shape": list(ent["shape"]),
                          "nbytes": int(ent.get("_nbytes") or 0)}
    name = repo_id or path.parent.name or path.stem
    return {"_single": True, "_path": str(path), "name": name, "model": name,
            "metadata": meta, "weight_map": weight_map}


def parse_hf_safetensors_index(index_path_or_url: Any, hf_token: Any = None,
                               repo_id: Optional[str] = None,
                               timeout: float = 30.0) -> Dict[str, Any]:
    """Parseia `model.safetensors.index.json` real (ou URL / `.safetensors` único).

    Retorna ``{name, model, layers:[{layer, tensors, shards}], globals:{tensors, shards},
    shards:{shard:{path,url,bytes}}, weight_map, source}``.  Levanta ValueError se o
    schema não tiver ``weight_map`` nem ``layers`` válidos — nunca cria camadas sintéticas.
    """
    import requests

    src = str(index_path_or_url)
    token = ""
    if hf_token is not None:
        try:
            token = str(hf_token.revelar() if hasattr(hf_token, "revelar") else hf_token).strip()
        except Exception:
            token = ""
    if not token:
        token = (os.environ.get("HF_TOKEN") or os.environ.get("HUGGING_FACE_HUB_TOKEN") or "").strip()
    headers = {"User-Agent": "axia-localforge-v066"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    base_url = None
    local_base = None
    source_url = None
    idx = None
    if not src.startswith("http://") and not src.startswith("https://") and src.lower().endswith(".safetensors"):
        sp = Path(src)
        if not sp.exists():
            raise FileNotFoundError(f"safetensors não encontrado: {sp}")
        idx = _single_safetensors_to_index(sp, repo_id)
        local_base = sp.parent
    elif src.startswith("http://") or src.startswith("https://"):
        source_url = src
        with requests.get(src, headers=headers, timeout=timeout, stream=False) as r:
            if r.status_code != 200:
                raise RuntimeError(f"HTTP {r.status_code} ao baixar índice {src}")
            raw_text = r.text
        base_url = src.rsplit("/", 1)[0] + "/"
        if repo_id is None:
            m = re.search(r"huggingface\.co/([^/]+/[^/]+)/", src)
            if m:
                repo_id = m.group(1)
    else:
        p = Path(src)
        if not p.exists():
            raise FileNotFoundError(f"índice não encontrado: {p}")
        raw_text = p.read_text(encoding="utf-8")
        local_base = p.parent
    if idx is None:
        try:
            idx = json.loads(raw_text)
        except Exception as exc:
            raise ValueError(f"índice JSON inválido: {exc}") from exc
    if not isinstance(idx, dict):
        raise ValueError("índice safetensors deve ser objeto JSON")

    weight_map = idx.get("weight_map")
    layers_raw = idx.get("layers")
    if not (isinstance(weight_map, dict) and weight_map) and not (isinstance(layers_raw, list) and layers_raw):
        raise ValueError(
            "índice sem 'weight_map' nem 'layers' válidos: recusando fallback sintético "
            "(use allow_synthetic=True explicitamente em testes unitários)"
        )
    if repo_id is None:
        repo_id = idx.get("model") or idx.get("name") or (Path(src).stem if not source_url else "model")
    name = idx.get("name") or (repo_id.split("/")[-1] if repo_id else Path(src).stem)
    if not name:
        name = Path(src).stem
    meta = dict(idx.get("metadata") or {})
    # metadata may include per-tensor records produced by our own single-file helper
    meta_tensors = {k: v for k, v in meta.items() if k != "__metadata__" and isinstance(v, dict)}
    hf_base = f"https://huggingface.co/{repo_id}/resolve/main/" if repo_id else None

    def _resolve_shard(shard: str) -> Tuple[str, Optional[str], Optional[str]]:
        """Retorna (path_local_ou_url, url, caminho_local_existente)."""
        if shard.startswith("http://") or shard.startswith("https://"):
            return shard, shard, None
        if local_base is not None:
            lp = local_base / shard
            if lp.exists():
                return str(lp), None, str(lp)
        url = (base_url + shard) if base_url else ((hf_base + shard) if hf_base else None)
        if url:
            return url, url, None
        if local_base is not None:
            return str(local_base / shard), None, None
        return shard, None, None

    shards: Dict[str, Dict[str, Any]] = {}
    layers_map: Dict[int, Dict[str, Any]] = {}
    globals_tensors: List[Dict[str, Any]] = []

    def _add_tensor(name_t: str, info: Dict[str, Any]) -> None:
        shard = str(info["shard"])
        if shard not in shards:
            path, url, local = _resolve_shard(shard)
            shards[shard] = {"name": shard, "path": path, "url": url, "local_existing": local,
                             "bytes": None, "tensors": []}
        ent = dict(info); ent["shard"] = shard
        shards[shard]["tensors"].append(name_t)
        L = _layer_of_tensor(name_t)
        if L is None:
            globals_tensors.append(ent)
        else:
            rec = layers_map.setdefault(L, {"layer": L, "tensors": [], "shards": []})
            rec["tensors"].append(ent)
            if shard not in rec["shards"]:
                rec["shards"].append(shard)

    if isinstance(weight_map, dict) and weight_map:
        for name_t, shard in weight_map.items():
            ent = {"name": name_t, "shard": str(shard)}
            if name_t in meta_tensors:
                m = meta_tensors[name_t]
                ent.update({"dtype": m.get("dtype"), "shape": list(m.get("shape") or []),
                            "nbytes": int(m.get("nbytes") or 0)})
            else:
                ent.update({"dtype": None, "shape": None, "nbytes": 0})
            _add_tensor(name_t, ent)
    else:
        for cam in layers_raw:
            if not isinstance(cam, dict) or "layer" not in cam:
                raise ValueError("entrada de camada inválida em layers")
            L = int(cam["layer"])
            for sh in cam.get("shards") or []:
                shard = str(sh.get("path") or sh.get("source") or sh.get("name") or "")
                if not shard:
                    continue
                tensors = sh.get("tensors")
                if tensors:
                    for t in tensors:
                        if isinstance(t, dict) and t.get("name"):
                            _add_tensor(t["name"], {"name": t["name"], "shard": shard,
                                                    "dtype": t.get("dtype"), "shape": t.get("shape"),
                                                    "nbytes": int(t.get("nbytes") or 0)})
                else:
                    # legacy shard-level entry: registra shard no layer sem tensor nominal
                    path, url, local = _resolve_shard(shard)
                    shards.setdefault(shard, {"name": shard, "path": path, "url": url,
                                              "local_existing": local, "bytes": int(sh.get("bytes") or 0),
                                              "tensors": []})
                    layers_map.setdefault(L, {"layer": L, "tensors": [], "shards": []})
                    if shard not in layers_map[L]["shards"]:
                        layers_map[L]["shards"].append(shard)

    # fill dtype/shape/nbytes from local safetensors headers when available
    for sh in shards.values():
        if sh.get("local_existing"):
            try:
                with StreamingSafetensorsReader(sh["local_existing"]) as rd:
                    for tname in list(sh.get("tensors") or []):
                        if tname in rd.tensors:
                            ent = rd.tensors[tname]
                            for Lrec in layers_map.values():
                                for te in Lrec["tensors"]:
                                    if te["name"] == tname:
                                        te["dtype"] = ent["dtype"]
                                        te["shape"] = list(ent["shape"])
                                        te["nbytes"] = int(ent.get("_nbytes") or tensor_nbytes(ent["dtype"], ent["shape"]))
                            for te in globals_tensors:
                                if te["name"] == tname:
                                    te["dtype"] = ent["dtype"]
                                    te["shape"] = list(ent["shape"])
                                    te["nbytes"] = int(ent.get("_nbytes") or tensor_nbytes(ent["dtype"], ent["shape"]))
                    sh["bytes"] = int(rd.file_size)
            except Exception as exc:
                raise ValueError(f"safetensors inválido/corrompido em {sh.get('local_existing')}: {exc}") from exc
        elif sh.get("bytes") is None:
            # nbytes soma dos tensores conhecidos (peso total do shard); se 0, fetcher fará HEAD
            pass

    layers = [layers_map[k] for k in sorted(layers_map)]
    for Lrec in layers:
        # enriquece shards da camada com bytes e resolução
        Lrec["shard_meta"] = [dict(shards[s]) for s in Lrec["shards"]]
    return {
        "format": "hf_safetensors_index_v1",
        "name": name, "model": repo_id or name, "repo_id": repo_id,
        "metadata": idx.get("metadata") or {},
        "weight_map": weight_map or {},
        "layers": layers,
        "globals": {"tensors": globals_tensors, "shards": sorted({t["shard"] for t in globals_tensors})},
        "shards": shards,
        "source": source_url or str(index_path_or_url),
        "single_file": bool(idx.get("_single")),
    }


def load_hf_token(vault: Any = None) -> Tuple[Any, str]:
    """Obtém HF_TOKEN opcional do cofre DPAPI ou ambiente, sem jamais logar o valor.

    Retorna `(segredo_ou_str, origem)`.  ``Segredo<T>`` é preservado quando vem do cofre.
    """
    if vault is None:
        try:
            from axia_connectors.secret_vault import SecretVault
            vault = SecretVault()
        except Exception:
            vault = None
    if vault is not None:
        try:
            seg = vault.obter_ou_none("huggingface.token")
            if seg is not None:
                return seg, "vault_dpapi"
        except Exception:
            pass
    env_tok = (os.environ.get("HF_TOKEN") or os.environ.get("HUGGING_FACE_HUB_TOKEN") or "").strip()
    if env_tok:
        return env_tok, "env"
    if os.name == "nt":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Environment") as key:
                for kname in ("HF_TOKEN", "HUGGING_FACE_HUB_TOKEN"):
                    try:
                        val, _ = winreg.QueryValueEx(key, kname)
                        s = str(val or "").strip()
                        if s:
                            return s, "win_user_env"
                    except FileNotFoundError:
                        continue
        except Exception:
            pass
    return None, "sem_token"


def fetch_remote_safetensors_header(url: str, hf_token: Any = None, timeout: float = 30.0) -> Dict[str, Any]:
    """Lê somente o header JSON de um `.safetensors` remoto via HTTP Range (zero download do shard)."""
    import requests
    token = ""
    if hf_token is not None:
        try:
            token = str(hf_token.revelar() if hasattr(hf_token, "revelar") else hf_token).strip()
        except Exception:
            token = ""
    if not token:
        token = (os.environ.get("HF_TOKEN") or os.environ.get("HUGGING_FACE_HUB_TOKEN") or "").strip()
    def _get_range(byte_range: str, want: int) -> bytes:
        hdrs = {"User-Agent": "axia-localforge-v066", "Range": byte_range}
        if token:
            hdrs["Authorization"] = f"Bearer {token}"
        with requests.get(url, headers=hdrs, stream=True, timeout=timeout) as r:
            if r.status_code not in (200, 206):
                raise RuntimeError(f"HTTP {r.status_code} ao ler header Range de {url.split('?')[0]}")
            out = b""
            while len(out) < want:
                part = r.raw.read(min(1 << 20, want - len(out)), decode_content=True)
                if not part:
                    break
                out += part
            return out

    # v0.6.6: two-step Range (8 B de comprimento -> header exato), suporta headers >64 KiB
    first = _get_range("bytes=0-7", 8)
    if len(first) != 8:
        raise ValueError("header safetensors remoto truncado (<8 B)")
    n = struct.unpack("<Q", first)[0]
    if n <= 0 or n > 128 * 1024 * 1024:
        raise ValueError(f"header safetensors remoto inválido: {n} bytes")
    raw = _get_range(f"bytes=8-{8 + n - 1}", n)
    if len(raw) != n:
        raise ValueError(f"header safetensors remoto truncado: {len(raw)}/{n}")
    hdr = json.loads(raw.decode("utf-8"))
    return hdr


__all__ = ["StreamingSafetensorsReader", "parse_hf_safetensors_index", "load_hf_token",
           "fetch_remote_safetensors_header", "raw_to_float32", "tensor_nbytes"]
