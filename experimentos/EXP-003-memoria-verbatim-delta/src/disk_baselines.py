"""Baselines reais da EXP-003 (Fase 4).

  - SlidingWindow4K: janela deslizante fixa de 4096 tokens (descarta o antigo).
  - LossySummaryBuffer: resumo destrutivo incremental (frequencia de tokens
    frequentes) + detalhe recente curto; perde numeros, codigo e pontuacao.
  - Random4KDiskStore: armazenamento literal em slots de 4 KB (seek+read
    aleatorio por turno, sem empacotamento em blocos de 256 KB), para medir
    o ganho fisico do BlockStore no SSD local.
"""

from __future__ import annotations

import hashlib
import re
import time
from collections import Counter, deque
from pathlib import Path
from typing import Any, Dict, List, Optional


class SlidingWindow4K:
    def __init__(self, max_tokens: int = 4096) -> None:
        self.max_tokens = int(max_tokens)
        self._turns: "deque[tuple[int, List[str]]]" = deque()
        self._n_tokens = 0
        self.n_added = 0
        self.evicted_turns = 0

    def add_turn(self, turn: Dict[str, Any]) -> None:
        toks = str(turn["text"]).split()
        if len(toks) > self.max_tokens:
            toks = toks[-self.max_tokens:]
        self._turns.append((int(turn["turn_id"]), toks))
        self._n_tokens += len(toks)
        self.n_added += 1
        while self._n_tokens > self.max_tokens and self._turns:
            _tid, old = self._turns.popleft()
            self._n_tokens -= len(old)
            self.evicted_turns += 1

    def visible_text(self) -> str:
        return " ".join(" ".join(toks) for _tid, toks in self._turns)

    def contains(self, substr: str) -> bool:
        return substr in self.visible_text()

    def stats(self) -> Dict[str, Any]:
        return {
            "max_tokens": self.max_tokens, "tokens_current": int(self._n_tokens),
            "turns_kept": len(self._turns), "turns_evicted": int(self.evicted_turns),
            "approx_bytes": int(sum(len(" ".join(t)) for _tid, t in self._turns)),
        }


class LossySummaryBuffer:
    def __init__(self, detail_tokens: int = 128, summary_top_k: int = 64) -> None:
        self.detail_tokens = int(detail_tokens)
        self.summary_top_k = int(summary_top_k)
        self._detail: "deque[List[str]]" = deque()
        self._detail_n = 0
        self._counts: Counter = Counter()
        self._summary_text = ""
        self.n_added = 0
        self.n_compacted = 0

    def _compact_one(self) -> None:
        if not self._detail:
            return
        toks = self._detail.popleft()
        self._detail_n -= len(toks)
        for tok in toks:
            # resume destrutivo: preserva apenas token alfanumerico frequente
            clean = re.sub(r"[^A-Za-zÀ-ÿ]", "", tok.lower())
            if clean and len(clean) >= 3:
                self._counts[clean] += 1
        self.n_compacted += 1
        top = self._counts.most_common(self.summary_top_k)
        self._summary_text = " ".join(f"{w}:{c}" for w, c in top)

    def add_turn(self, turn: Dict[str, Any]) -> None:
        toks = str(turn["text"]).split()
        self._detail.append(toks)
        self._detail_n += len(toks)
        self.n_added += 1
        while self._detail_n > self.detail_tokens and self._detail:
            self._compact_one()

    def visible_text(self) -> str:
        detail = " ".join(" ".join(t) for t in self._detail)
        return self._summary_text + " " + detail

    def contains(self, substr: str) -> bool:
        return substr in self.visible_text()

    def stats(self) -> Dict[str, Any]:
        return {
            "detail_tokens": self.detail_tokens, "summary_top_k": self.summary_top_k,
            "turns_compacted": int(self.n_compacted), "detail_turns": len(self._detail),
            "approx_bytes": int(len(self.visible_text())),
        }


class Random4KDiskStore:
    """Armazenamento literal em slots de 4 KB com leitura aleatoria por seek+read."""

    def __init__(self, path: str | Path, slot_size: int = 4096) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.slot_size = int(slot_size)
        self._fh = open(self.path, "w+b", buffering=0)
        self.n_turns = 0
        self.write_calls = 0
        self.read_calls = 0
        self.disk_bytes = 0
        self.write_ns_total = 0
        self.read_ns_total = 0
        self.turn_hashes: List[bytes] = []

    def append_turn(self, turn: Dict[str, Any], raw: bytes) -> None:
        tid = int(turn["turn_id"])
        if tid != self.n_turns:
            raise ValueError(f"turn_id fora de ordem: {tid} != {self.n_turns}")
        if len(raw) > self.slot_size - 4:
            raise ValueError("turno excede slot de 4 KB")
        slot = bytearray(self.slot_size)
        slot[0:4] = len(raw).to_bytes(4, "little")
        slot[4:4 + len(raw)] = raw
        t0 = time.perf_counter_ns()
        self._fh.seek(tid * self.slot_size)
        self._fh.write(bytes(slot))
        self.write_ns_total += time.perf_counter_ns() - t0
        self.write_calls += 1
        self.disk_bytes += self.slot_size
        self.turn_hashes.append(hashlib.sha256(raw).digest())
        self.n_turns += 1

    def read_raw(self, turn_id: int) -> bytes:
        tid = int(turn_id)
        if tid < 0 or tid >= self.n_turns:
            raise IndexError(tid)
        t0 = time.perf_counter_ns()
        self._fh.seek(tid * self.slot_size)
        slot = self._fh.read(self.slot_size)
        self.read_ns_total += time.perf_counter_ns() - t0
        self.read_calls += 1
        if len(slot) != self.slot_size:
            raise IOError(f"leitura curta slot {tid}")
        n = int.from_bytes(slot[0:4], "little")
        raw = bytes(slot[4:4 + n])
        if hashlib.sha256(raw).digest() != self.turn_hashes[tid]:
            raise ValueError(f"hash invalido turno {tid}")
        return raw

    def stats(self) -> Dict[str, Any]:
        return {
            "path": str(self.path), "slot_size_bytes": self.slot_size,
            "n_turns": int(self.n_turns), "disk_bytes": int(self.disk_bytes),
            "write_calls": int(self.write_calls), "read_calls": int(self.read_calls),
            "write_ns_total": int(self.write_ns_total), "read_ns_total": int(self.read_ns_total),
            "amplificacao_vs_256kb_em_bytes": None,
        }

    def close(self) -> None:
        if not self._fh.closed:
            self._fh.close()
