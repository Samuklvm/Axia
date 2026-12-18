"""VerbatimStore: log literal imutavel em blocos comprimidos sem perda.

Cada turno e serializado (JSON canonico UTF-8 contendo role, timestamp,
texto literal e metadados) e persistido como bytes contiguos em blocos de
~block_target_bytes que sao comprimidos com zlib ao selar. Cada turno recebe
endereco exato (block_id, offset_start, offset_end, sha256) e a leitura
reconstroi os bytes exatos com verificacao de hash. O cache de blocos
descomprimidos e um LRU com teto rigido em bytes.
"""

from __future__ import annotations

import hashlib
import io
import json
import zlib
from array import array
from collections import OrderedDict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


def serialize_turn_fields(
    turn_id: int, role: str, text: str, ts: str, meta: Optional[Dict[str, Any]] = None
) -> bytes:
    """Serializacao canonica literal (UTF-8, sem perda) de um turno."""
    obj = {
        "turn_id": int(turn_id),
        "role": role,
        "ts": ts,
        "text": text,
    }
    if meta:
        obj["meta"] = meta
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8")


class VerbatimStore:
    def __init__(
        self,
        block_target_bytes: int = 32 * 1024,
        cache_max_bytes: int = 2 * 1024 * 1024,
        backing_path: Optional[str] = None,
        compress_level: int = 6,
    ) -> None:
        self.block_target_bytes = int(block_target_bytes)
        self.cache_max_bytes = int(cache_max_bytes)
        self.compress_level = int(compress_level)

        self._backing_path = Path(backing_path) if backing_path is not None else None
        if self._backing_path is not None:
            self._backing_path.parent.mkdir(parents=True, exist_ok=True)
            self._backing = open(self._backing_path, "w+b")
        else:
            self._backing = io.BytesIO()
        self._backing_pos = 0

        # Metadados dos blocos selados: file_offset, comp_len, raw_len
        self.blocks: List[Dict[str, int]] = []

        # Buffer do bloco aberto (nao selado ainda)
        self._buf = bytearray()
        self._buf_turn_ids: List[int] = []

        # Indice de turnos (ponteiro-only + sha256)
        self.turn_blocks = array("I")
        self.turn_starts = array("I")
        self.turn_ends = array("I")
        self.turn_digests: List[bytes] = []  # sha256 raw (32 bytes)
        self.n_turns = 0

        # Cache LRU de blocos descomprimidos
        self._cache: "OrderedDict[int, bytes]" = OrderedDict()
        self._cache_bytes = 0
        self.max_cache_observed_bytes = 0
        self.cache_misses = 0
        self.cache_hits = 0

    # ------------------------------------------------------------------
    # Escrita
    # ------------------------------------------------------------------

    def append_turn_bytes(self, payload: bytes, turn_id: Optional[int] = None) -> Dict[str, Any]:
        """Appenda bytes literais ja serializados de um turno."""
        if turn_id is None:
            turn_id = self.n_turns
        if turn_id != self.n_turns:
            raise ValueError(f"turn_id fora de ordem: {turn_id} != {self.n_turns}")
        b = bytes(payload)
        start = len(self._buf)
        self._buf.extend(b)
        end = len(self._buf)
        digest = hashlib.sha256(b).digest()
        block_id = len(self.blocks)  # bloco aberto (sera selado por flush/overflow)
        self.turn_blocks.append(block_id)
        self.turn_starts.append(start)
        self.turn_ends.append(end)
        self.turn_digests.append(digest)
        self._buf_turn_ids.append(turn_id)
        self.n_turns += 1
        addr = {
            "turn_id": int(turn_id),
            "block_id": int(block_id),
            "offset_start": int(start),
            "offset_end": int(end),
            "sha256": digest.hex(),
            "n_bytes": int(end - start),
        }
        if len(self._buf) >= self.block_target_bytes:
            self.seal_block()
        return addr

    def append_turn(
        self, turn_id: int, role: str, text: str, ts: str, meta: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        payload = serialize_turn_fields(turn_id, role, text, ts, meta)
        return self.append_turn_bytes(payload, turn_id=turn_id)

    def seal_block(self) -> None:
        if len(self._buf) == 0:
            return
        raw = bytes(self._buf)
        comp = zlib.compress(raw, self.compress_level)
        self._backing.seek(self._backing_pos)
        self._backing.write(comp)
        self._backing.flush()
        block_id = len(self.blocks)
        self.blocks.append(
            {
                "file_offset": int(self._backing_pos),
                "comp_len": int(len(comp)),
                "raw_len": int(len(raw)),
                "n_turns": int(len(self._buf_turn_ids)),
            }
        )
        self._backing_pos += len(comp)
        self._buf = bytearray()
        self._buf_turn_ids = []
        # se o cache tiver entrada antiga para este block_id (nao deve ocorrer), descarta
        self._cache.pop(block_id, None)

    def flush(self) -> None:
        self.seal_block()

    # ------------------------------------------------------------------
    # Cache LRU rigido
    # ------------------------------------------------------------------

    def _cache_put(self, block_id: int, raw: bytes) -> None:
        if block_id in self._cache:
            return
        if len(raw) > self.cache_max_bytes:
            # bloco maior que o teto: nao armazena em cache
            return
        while self._cache and self._cache_bytes + len(raw) > self.cache_max_bytes:
            _, evicted = self._cache.popitem(last=False)
            self._cache_bytes -= len(evicted)
        self._cache[block_id] = raw
        self._cache_bytes += len(raw)
        if self._cache_bytes > self.max_cache_observed_bytes:
            self.max_cache_observed_bytes = self._cache_bytes

    def _get_raw_block(self, block_id: int) -> bytes:
        if block_id in self._cache:
            self.cache_hits += 1
            self._cache.move_to_end(block_id)
            return self._cache[block_id]
        self.cache_misses += 1
        if len(self.blocks) == block_id:
            # bloco ainda aberto
            return bytes(self._buf)
        if block_id < 0 or block_id >= len(self.blocks):
            raise IndexError(f"block_id invalido: {block_id}")
        meta = self.blocks[block_id]
        self._backing.seek(meta["file_offset"])
        comp = self._backing.read(meta["comp_len"])
        raw = zlib.decompress(comp)
        if len(raw) != meta["raw_len"]:
            raise ValueError(f"bloco {block_id} corrompido: raw_len {len(raw)} != {meta['raw_len']}")
        self._cache_put(block_id, raw)
        return raw

    @property
    def cache_bytes(self) -> int:
        return self._cache_bytes

    # ------------------------------------------------------------------
    # Leitura / verificacao
    # ------------------------------------------------------------------

    def load_turn_bytes(self, turn_id: int) -> bytes:
        if turn_id < 0 or turn_id >= self.n_turns:
            raise IndexError(f"turn_id invalido: {turn_id}")
        block_id = int(self.turn_blocks[turn_id])
        start = int(self.turn_starts[turn_id])
        end = int(self.turn_ends[turn_id])
        raw = self._get_raw_block(block_id)
        chunk = bytes(raw[start:end])
        digest = self.turn_digests[turn_id]
        if hashlib.sha256(chunk).digest() != digest:
            raise ValueError(f"SHA-256 divergente no turno {turn_id}")
        return chunk

    def load_turn_fields(self, turn_id: int) -> Dict[str, Any]:
        return json.loads(self.load_turn_bytes(turn_id).decode("utf-8"))

    def load_turn_text(self, turn_id: int) -> str:
        return self.load_turn_fields(turn_id)["text"]

    def load_window_text(self, turn_id: int, radius: int = 1, sep: str = "\n") -> Tuple[str, List[int]]:
        lo = max(0, turn_id - radius)
        hi = min(self.n_turns - 1, turn_id + radius)
        ids = list(range(lo, hi + 1))
        texts = [self.load_turn_text(i) for i in ids]
        return sep.join(texts), ids

    def verify_all(self) -> Dict[str, Any]:
        """Reconstroi e verifica SHA-256 de 100% dos turnos."""
        h_all = hashlib.sha256()
        n_ok = 0
        for t in range(self.n_turns):
            chunk = self.load_turn_bytes(t)
            h_all.update(self.turn_digests[t])
            n_ok += 1
        return {
            "n_turns": int(self.n_turns),
            "n_verified": int(n_ok),
            "all_ok": bool(n_ok == self.n_turns),
            "fidelity": float(n_ok / self.n_turns) if self.n_turns else 1.0,
            "aggregate_sha256": h_all.hexdigest(),
            "compressed_bytes": int(self._backing_pos),
            "raw_bytes": int(sum(b["raw_len"] for b in self.blocks) + len(self._buf)),
            "n_blocks": int(len(self.blocks) + (1 if len(self._buf) else 0)),
            "cache_max_observed_bytes": int(self.max_cache_observed_bytes),
            "cache_limit_bytes": int(self.cache_max_bytes),
            "cache_misses": int(self.cache_misses),
            "cache_hits": int(self.cache_hits),
        }

    def compressed_size_bytes(self) -> int:
        return int(self._backing_pos)

    def alias_block(self, block_id: int) -> Dict[str, Any]:
        """Endereco exato (b, start, end, sha) de um turno (para auditoria)."""
        t = int(block_id)
        return {
            "block_id": int(self.turn_blocks[t]),
            "offset_start": int(self.turn_starts[t]),
            "offset_end": int(self.turn_ends[t]),
            "sha256": self.turn_digests[t].hex(),
        }

    def close(self) -> None:
        try:
            self._backing.flush()
        except Exception:
            pass
        try:
            self._backing.close()
        except Exception:
            pass
