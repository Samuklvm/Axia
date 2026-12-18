"""VerbatimBlockStore (EXP-003): log literal append-only em blocos contíguos >=256 KB.

Cada turno e serializado em JSON canonico UTF-8 e anexado cru (sem compressao)
em um buffer de bloco; quando o buffer atinge >= block_size (default 256 KiB),
o bloco inteiro e escrito sequencialmente no arquivo local (I/O real), com
CRC32 e SHA-256 registrados no indice compacto de offsets. A leitura reconstroi
o turno bit-a-bit a partir de (block_id, offset_start, offset_end) com
verificacao de hash; um cache LRU de blocos com teto rigido em bytes limita a
RAM residente.
"""

from __future__ import annotations

import hashlib
import json
import zlib
from array import array
from collections import OrderedDict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


def serialize_turn(turn: Dict[str, Any]) -> bytes:
    """Serializacao canonica sem perda de um turno (UTF-8, JSON ordenado)."""
    obj = {
        "turn_id": int(turn["turn_id"]),
        "role": str(turn.get("role", "user")),
        "ts": str(turn.get("ts", "")),
        "text": str(turn["text"]),
        "source": str(turn.get("source", "trusted")),
    }
    if turn.get("meta"):
        obj["meta"] = turn["meta"]
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8")


def deserialize_turn(raw: bytes) -> Dict[str, Any]:
    return json.loads(raw.decode("utf-8"))


class VerbatimBlockStore:
    def __init__(
        self,
        path: str | Path,
        block_size: int = 256 * 1024,
        cache_max_bytes: int = 8 * 1024 * 1024,
    ) -> None:
        if int(block_size) < 256 * 1024:
            raise ValueError("block_size deve ser >= 256 KiB (262144 bytes)")
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.block_size = int(block_size)
        self.cache_max_bytes = int(cache_max_bytes)
        self._fh = open(self.path, "w+b", buffering=0)
        self._buf = bytearray()
        self._buf_turn_ids: List[int] = []
        self.blocks: List[Dict[str, Any]] = []
        self.turn_block = array("I")
        self.turn_start = array("I")
        self.turn_end = array("I")
        self.turn_digest: List[bytes] = []
        self.turn_raw_len = array("I")
        self.n_turns = 0
        self.disk_bytes = 0
        self._cache: "OrderedDict[int, bytes]" = OrderedDict()
        self._cache_bytes = 0
        self.max_cache_observed_bytes = 0
        self.cache_hits = 0
        self.cache_misses = 0
        self.write_calls = 0
        self.read_calls = 0
        self.write_ns_total = 0
        self._sealed = False

    def append_raw(self, turn_id: int, raw: bytes) -> Dict[str, Any]:
        if self._sealed:
            raise RuntimeError("store ja selado")
        if int(turn_id) != self.n_turns:
            raise ValueError(f"turn_id fora de ordem: {turn_id} != {self.n_turns}")
        b = bytes(raw)
        start = len(self._buf)
        self._buf.extend(b)
        end = len(self._buf)
        digest = hashlib.sha256(b).digest()
        block_id = len(self.blocks)
        self.turn_block.append(block_id)
        self.turn_start.append(start)
        self.turn_end.append(end)
        self.turn_raw_len.append(len(b))
        self.turn_digest.append(digest)
        self._buf_turn_ids.append(int(turn_id))
        self.n_turns += 1
        addr = {
            "turn_id": int(turn_id), "block_id": int(block_id),
            "offset_start": int(start), "offset_end": int(end),
            "n_bytes": int(end - start), "sha256": digest.hex(),
        }
        if len(self._buf) >= self.block_size:
            self.seal_block()
        return addr

    def append_turn(self, turn: Dict[str, Any]) -> Dict[str, Any]:
        return self.append_raw(int(turn["turn_id"]), serialize_turn(turn))

    def seal_block(self) -> Optional[Dict[str, Any]]:
        if len(self._buf) == 0:
            return None
        raw = bytes(self._buf)
        blk_id = len(self.blocks)
        offset = self.disk_bytes
        # I/O real contiguo: uma unica escrita sequencial do bloco inteiro
        import time as _time
        _tw0 = _time.perf_counter_ns()
        written = self._fh.write(raw)
        if written != len(raw):
            raise IOError(f"escrita curta no bloco {blk_id}: {written} != {len(raw)}")
        self._fh.flush()
        self.write_ns_total += _time.perf_counter_ns() - _tw0
        self.write_calls += 1
        self.disk_bytes += len(raw)
        meta = {
            "block_id": int(blk_id), "file_offset": int(offset), "n_bytes": int(len(raw)),
            "crc32": int(zlib.crc32(raw) & 0xFFFFFFFF),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "first_turn": int(self._buf_turn_ids[0]) if self._buf_turn_ids else -1,
            "last_turn": int(self._buf_turn_ids[-1]) if self._buf_turn_ids else -1,
            "n_turns": int(len(self._buf_turn_ids)),
        }
        self.blocks.append(meta)
        self._buf.clear()
        self._buf_turn_ids.clear()
        return meta

    def flush(self) -> Optional[Dict[str, Any]]:
        meta = self.seal_block()
        self._sealed = True
        return meta

    def _load_block(self, block_id: int) -> bytes:
        if block_id in self._cache:
            self._cache.move_to_end(block_id)
            self.cache_hits += 1
            return self._cache[block_id]
        meta = self.blocks[block_id]
        self._fh.seek(int(meta["file_offset"]))
        raw = self._fh.read(int(meta["n_bytes"]))
        self.read_calls += 1
        if len(raw) != int(meta["n_bytes"]):
            raise IOError(f"leitura curta bloco {block_id}")
        if (zlib.crc32(raw) & 0xFFFFFFFF) != int(meta["crc32"]):
            raise ValueError(f"CRC32 invalido bloco {block_id}")
        if hashlib.sha256(raw).hexdigest() != meta["sha256"]:
            raise ValueError(f"SHA-256 invalido bloco {block_id}")
        self.cache_misses += 1
        self._cache[block_id] = raw
        self._cache_bytes += len(raw)
        # LRU rigido: evicta ate caber no teto
        while self._cache_bytes > self.cache_max_bytes and self._cache:
            _old_id, old_raw = self._cache.popitem(last=False)
            self._cache_bytes -= len(old_raw)
        if self._cache_bytes > self.max_cache_observed_bytes:
            self.max_cache_observed_bytes = self._cache_bytes
        return raw

    def read_raw(self, turn_id: int, verify: bool = True) -> bytes:
        tid = int(turn_id)
        if tid < 0 or tid >= self.n_turns:
            raise IndexError(f"turn_id invalido: {tid}")
        block_id = int(self.turn_block[tid])
        start = int(self.turn_start[tid])
        end = int(self.turn_end[tid])
        block = self._load_block(block_id)
        raw = block[start:end]
        if verify:
            dig = hashlib.sha256(raw).digest()
            if dig != self.turn_digest[tid]:
                raise ValueError(f"SHA-256 do turno {tid} invalido")
        return raw

    def read_turn(self, turn_id: int) -> Dict[str, Any]:
        return deserialize_turn(self.read_raw(turn_id, verify=True))

    def read_text(self, turn_id: int) -> str:
        return str(self.read_turn(turn_id)["text"])

    def clear_cache(self) -> None:
        self._cache.clear()
        self._cache_bytes = 0

    def stats(self) -> Dict[str, Any]:
        full_sizes = [b["n_bytes"] for b in self.blocks[:-1]] if len(self.blocks) > 1 else []
        all_sizes = [b["n_bytes"] for b in self.blocks]
        return {
            "path": str(self.path),
            "block_size_alvo_bytes": int(self.block_size),
            "n_blocks": len(self.blocks),
            "n_turns": int(self.n_turns),
            "disk_bytes": int(self.disk_bytes),
            "n_escritas_contiguas": int(self.write_calls),
            "write_ns_total": int(self.write_ns_total),
            "n_leituras_disco": int(self.read_calls),
            "min_full_block_bytes": int(min(full_sizes)) if full_sizes else None,
            "max_block_bytes": int(max(all_sizes)) if all_sizes else None,
            "last_block_bytes": int(all_sizes[-1]) if all_sizes else None,
            "todos_blocos_full_ge_256kb": bool(all(s >= self.block_size for s in full_sizes)) if full_sizes else True,
            "cache_max_bytes": int(self.cache_max_bytes),
            "cache_bytes_atual": int(self._cache_bytes),
            "cache_max_observed_bytes": int(self.max_cache_observed_bytes),
            "cache_hits": int(self.cache_hits),
            "cache_misses": int(self.cache_misses),
        }

    def close(self) -> None:
        if not self._sealed:
            self.flush()
        if not self._fh.closed:
            self._fh.close()

    def __enter__(self) -> "VerbatimBlockStore":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()
