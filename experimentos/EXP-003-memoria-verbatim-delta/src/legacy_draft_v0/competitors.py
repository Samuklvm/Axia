"""Competidores do benchmark EXP-003.

- SlidingWindow: janela deslizante bruta dos ultimos 64 turnos.
- RollingSummary: resumo destrutivo progressivo de blocos antigos de 100
  turnos (mantem apenas os 5 tokens mais frequentes e a contagem; descarta
  numeros, pontuacao, girias, codigo e detalhe literal) + ultimos 64 brutos.
- NaiveRAGTop5: chunks de 5 turnos indexados por BM25 classico, top-5 chunks.
- Verbatim-Delta: importado de retriever.py.
"""

from __future__ import annotations

import math
import re
from collections import Counter, deque
from typing import Any, Dict, List, Optional, Tuple

from .retriever import tokenize

BM25_QUERY_STOP = set(
    """
    a o e é de do da dos das para com sem que qual quais era foi eu te me se um uma uns umas
    no na nos nas em por sobre antes depois logo aquele aquela isso isto agora the of to and in
    for you is it what which when after before where how who
    """.split()
)

_SUMMARY_WORD_RE = re.compile(r"[a-zà-ÿ]{4,}")


class SlidingWindow:
    name = "SlidingWindow"

    def __init__(self, window: int = 64) -> None:
        self.window = int(window)
        self.buf: deque = deque(maxlen=self.window)

    def ingest(self, turn: Any) -> None:
        self.buf.append(turn.text)

    def finalize(self) -> None:
        pass

    def answer(self, query_text: str) -> Dict[str, Any]:
        evidence = "\n".join(self.buf)
        return {
            "evidence": evidence,
            "answer": None,
            "abstained": False,
            "pointers": [],
            "path": "sliding_window",
            "coverage": None,
            "hops": 0,
            "reason": None,
        }

    def close(self) -> None:
        pass


class RollingSummary:
    name = "RollingSummary"

    def __init__(self, window: int = 64, block_size: int = 100) -> None:
        self.window = int(window)
        self.block_size = int(block_size)
        self.recent: deque = deque(maxlen=self.window)
        self._block_buf: List[str] = []
        self.summaries: List[str] = []
        self._block_idx = 0

    def _summarize_block(self) -> None:
        if not self._block_buf:
            return
        words = _SUMMARY_WORD_RE.findall(" ".join(self._block_buf).lower())
        top = [w for w, _ in Counter(words).most_common(5)]
        n = len(self._block_buf)
        self.summaries.append(
            f"[resumo bloco {self._block_idx}: {' '.join(top)}] ({n} turnos)"
        )
        self._block_idx += 1
        self._block_buf = []

    def ingest(self, turn: Any) -> None:
        if len(self.recent) == self.window:
            old = self.recent.popleft()
            self._block_buf.append(old)
            if len(self._block_buf) >= self.block_size:
                self._summarize_block()
        self.recent.append(turn.text)

    def finalize(self) -> None:
        self._summarize_block()

    def answer(self, query_text: str) -> Dict[str, Any]:
        parts = list(self.summaries)
        if self.recent:
            parts.append("\n".join(self.recent))
        evidence = "\n".join(parts)
        return {
            "evidence": evidence,
            "answer": None,
            "abstained": False,
            "pointers": [],
            "path": "rolling_summary",
            "coverage": None,
            "hops": 0,
            "reason": None,
        }

    def close(self) -> None:
        pass


class NaiveRAGTop5:
    name = "NaiveRAG-Top5"

    def __init__(self, chunk_turns: int = 5, top_k: int = 5, k1: float = 1.2, b: float = 0.75) -> None:
        self.chunk_turns = int(chunk_turns)
        self.top_k = int(top_k)
        self.k1 = float(k1)
        self.b = float(b)
        self.chunks: List[str] = []
        self.doc_len: List[int] = []
        self.postings: Dict[str, List[Tuple[int, int]]] = {}
        self.df: Dict[str, int] = {}
        self._cur: List[str] = []
        self._cur_len = 0

    def _add_chunk(self, text: str) -> None:
        cid = len(self.chunks)
        self.chunks.append(text)
        toks = tokenize(text)
        dl = len(toks)
        self.doc_len.append(dl)
        counts = Counter(toks)
        for tok, tf in counts.items():
            self.postings.setdefault(tok, []).append((cid, int(tf)))
            self.df[tok] = self.df.get(tok, 0) + 1

    def ingest(self, turn: Any) -> None:
        self._cur.append(turn.text)
        if len(self._cur) >= self.chunk_turns:
            self._add_chunk("\n".join(self._cur))
            self._cur = []

    def finalize(self) -> None:
        if self._cur:
            self._add_chunk("\n".join(self._cur))
            self._cur = []

    def answer(self, query_text: str) -> Dict[str, Any]:
        if not self.chunks:
            return {
                "evidence": "",
                "answer": None,
                "abstained": False,
                "pointers": [],
                "path": "bm25_top5",
                "coverage": None,
                "hops": 0,
                "reason": None,
            }
        q_toks = []
        seen = set()
        for t in tokenize(query_text):
            if t in BM25_QUERY_STOP or len(t) <= 1 or t in seen:
                continue
            seen.add(t)
            q_toks.append(t)
        n_docs = len(self.chunks)
        avgdl = (sum(self.doc_len) / n_docs) if n_docs else 1.0
        scores: Dict[int, float] = {}
        for tok in q_toks:
            plist = self.postings.get(tok)
            if not plist:
                continue
            df = self.df.get(tok, 0)
            idf = math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))
            for cid, tf in plist:
                dl = self.doc_len[cid]
                denom = tf + self.k1 * (1.0 - self.b + self.b * dl / max(avgdl, 1e-9))
                scores[cid] = scores.get(cid, 0.0) + idf * (tf * (self.k1 + 1.0) / max(denom, 1e-9))
        top = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))[: self.top_k]
        cids = [c for c, _ in top]
        evidence = "\n".join(self.chunks[c] for c in cids)
        return {
            "evidence": evidence,
            "answer": None,
            "abstained": False,
            "pointers": cids,
            "path": "bm25_top5",
            "coverage": None,
            "hops": 0,
            "reason": None,
        }

    def close(self) -> None:
        pass
