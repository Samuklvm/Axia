"""DeltaSyncEngine: sincronizacao incremental por deltas estilo Git.

Cada commit contem apenas os turnos novos desde o commit anterior, serializados
de forma canonica e comprimidos com zlib. O hash de estado encadeia
H_c = SHA256(H_{c-1} || payload_c). Com zero turnos novos, o payload e b"" e
nenhum byte e emitido (invariancia zero-delta de rede).
"""

from __future__ import annotations

import hashlib
import json
import struct
import zlib
from typing import Any, Dict, List, Optional, Tuple


def serialize_turns_block(turns: List[Tuple[int, str, str, str, Optional[Dict[str, Any]]]]) -> bytes:
    """Serializa uma lista de turnos (turn_id, role, text, ts, meta) sem perda.

    Formato: sequencia de registros [turn_id uint32][len uint32][payload utf8]
    onde payload e o JSON canonico do turno.
    """
    buf = bytearray()
    for turn_id, role, text, ts, meta in turns:
        obj = {"turn_id": int(turn_id), "role": role, "ts": ts, "text": text}
        if meta:
            obj["meta"] = meta
        b = json.dumps(obj, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8")
        buf.extend(struct.pack("<II", int(turn_id), len(b)))
        buf.extend(b)
    return bytes(buf)


class DeltaSyncEngine:
    GENESIS = "0" * 64

    def __init__(self, compress_level: int = 6) -> None:
        self.head_hash = self.GENESIS
        self.compress_level = int(compress_level)
        self.total_bytes = 0
        self.total_turns = 0
        self.commits = 0
        self.last_commit: Optional[Dict[str, Any]] = None

    def commit(
        self, turns: List[Tuple[int, str, str, str, Optional[Dict[str, Any]]]]
    ) -> Dict[str, Any]:
        base_hash = self.head_hash
        n = len(turns)
        if n == 0:
            # Invariancia zero-delta: nenhum byte emitido, hash inalterado.
            result = {
                "base_hash": base_hash,
                "new_hash": base_hash,
                "payload": b"",
                "bytes": 0,
                "n_turns": 0,
                "compressed_ratio": None,
            }
            self.last_commit = result
            return result
        raw = serialize_turns_block(turns)
        payload = zlib.compress(raw, self.compress_level)
        new_hash = hashlib.sha256(base_hash.encode("ascii") + payload).hexdigest()
        self.head_hash = new_hash
        self.total_bytes += len(payload)
        self.total_turns += n
        self.commits += 1
        result = {
            "base_hash": base_hash,
            "new_hash": new_hash,
            "payload": payload,
            "bytes": int(len(payload)),
            "n_turns": int(n),
            "raw_bytes": int(len(raw)),
            "compressed_ratio": float(len(payload) / max(len(raw), 1)),
        }
        self.last_commit = result
        return result

    def commit_empty(self) -> Dict[str, Any]:
        res = self.commit([])
        return {
            "base_hash": res["base_hash"],
            "new_hash": res["new_hash"],
            "bytes": int(res["bytes"]),
            "n_turns": int(res["n_turns"]),
            "payload_empty": res["payload"] == b"",
            "hash_unchanged": res["base_hash"] == res["new_hash"],
        }


def full_snapshot_bytes(
    turns: List[Tuple[int, str, str, str, Optional[Dict[str, Any]]]], compress_level: int = 6
) -> int:
    raw = serialize_turns_block(turns)
    return int(len(zlib.compress(raw, compress_level)))
