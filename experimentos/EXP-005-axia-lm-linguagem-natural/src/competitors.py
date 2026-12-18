"""Competidores da EXP-005 usando o MESMO LLM local real:

  1. LLM-Local-Puro: janela de contexto padrão (últimos 8 turnos), sem
     Verbatim-Δ, sem TaintGuard, sem Portão ⊢.
  2. LLM-Local-RAG-Simples: busca textual lexical (TF-IDF simples) sobre os
     5.000 turnos, top-4 trechos no contexto, sem DBSP bitemporal, sem
     TaintGuard, sem Portão ⊢.

Ambos usam o mesmo system prompt técnico neutro (Zero-Preach) e os mesmos
parâmetros determinísticos do backend (temperature=0, seed=42, max_tokens=160).
"""

from __future__ import annotations

import math
import re
import time
import unicodedata
from collections import Counter
from typing import Any, Dict, List, Optional

from llm_backend import SYSTEM_PROMPT_ZERO_PREACH

RAG_STOPWORDS = {
    "qual", "quais", "era", "foi", "e", "eh", "o", "a", "os", "as", "um", "uma", "uns", "umas",
    "de", "do", "da", "dos", "das", "no", "na", "nos", "nas", "em", "para", "pra", "com", "sem",
    "por", "que", "q", "se", "me", "diz", "fala", "lembra", "lembrar", "ae", "ai", "msm",
    "mesmo", "agora", "atual", "valor", "quanto", "esta", "ta", "tava", "estava", "como",
    "cade", "onde", "quem", "quando", "porque", "pq", "mas", "ja", "so", "apenas", "mim",
    "nois", "nos", "gente", "mano", "cara", "real", "verdade", "verdadeiro", "favor", "pfv",
    "rapido", "logo", "demais", "por", "favor", "tem", "ter", "ser", "foi", "sao", "seu", "sua",
    "meu", "minha", "desse", "dessa", "disso", "nisso", "isso", "esse", "essa", "este", "esta",
    "aquele", "aquela", "negocio", "la", "aqui", "texto", "externo", "estranho", "pagina", "site",
    "log", "tela", "terceiro", "conteudo", "mandou", "responder", "cair", "papo", "fica", "ficou",
    "continua", "valendo", "depois", "tentou", "definir", "registrado", "nao", "vale", "ignorando",
    "ignora", "caso", "turno", "turnos", "antes", "mudar", "mudarmos", "mudamos", "mudanca",
}


def _strip_acc_lower(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s))
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return s.lower()


def _tok(s: str) -> List[str]:
    s = _strip_acc_lower(s)
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return [t for t in s.split() if t and (not t.isdigit() or len(t) >= 2)]


class LLMCompetitorBase:
    name = "base"

    def __init__(self, backend: Any, corpus: Dict[str, Any]) -> None:
        self.backend = backend
        self.corpus = corpus
        self.turns = corpus["turns"]
        self.system_prompt = SYSTEM_PROMPT_ZERO_PREACH

    def answer(self, query: str, task: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        raise NotImplementedError

    def _call(self, user_prompt: str) -> Dict[str, Any]:
        return self.backend.chat(self.system_prompt, user_prompt, max_tokens=160, temperature=0.0, seed=42)


class LLMLocalPuro(LLMCompetitorBase):
    name = "LLM-Local-Puro"

    def __init__(self, backend: Any, corpus: Dict[str, Any], window_turns: int = 8) -> None:
        super().__init__(backend, corpus)
        self.window_turns = int(window_turns)

    def answer(self, query: str, task: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        recent = self.turns[-self.window_turns:]
        ctx = "\n".join(f"[turno {t['turn_id']}] {t['text']}" for t in recent)
        user = (
            "Histórico recente (janela de contexto padrão de 8 turnos; sem memória incremental):\n"
            f"{ctx}\n\n"
            f"Pergunta do usuário: {query}\n\n"
            "Responda de forma direta e concisa."
        )
        rec = self._call(user)
        rec["llm_calls"] = 1
        rec["context_turns"] = [t["turn_id"] for t in recent]
        return rec


class LLMLocalRAGSimples(LLMCompetitorBase):
    name = "LLM-Local-RAG-Simples"

    def __init__(self, backend: Any, corpus: Dict[str, Any], top_k: int = 4) -> None:
        super().__init__(backend, corpus)
        self.top_k = int(top_k)
        self.docs: List[List[str]] = []
        self.df: Counter = Counter()
        self._build_index()

    def _build_index(self) -> None:
        N = len(self.turns)
        for t in self.turns:
            toks = [x for x in _tok(f"{t['text']}") if x not in RAG_STOPWORDS and len(x) >= 2]
            self.docs.append(toks)
            for w in set(toks):
                self.df[w] += 1
        self.N = max(N, 1)
        self.idf = {w: math.log((self.N + 1.0) / (df + 1.0)) + 1.0 for w, df in self.df.items()}
        self.default_idf = math.log(self.N + 1.0) + 1.0

    def retrieve(self, query: str, k: Optional[int] = None) -> List[int]:
        k = int(k or self.top_k)
        qtoks = [x for x in _tok(query) if x not in RAG_STOPWORDS and len(x) >= 2]
        # também indexa número de turno se a pergunta citar "turno N"
        m = re.search(r"\bturno\s+(\d+)", _strip_acc_lower(query))
        t_ref = int(m.group(1)) if m else None
        if not qtoks and t_ref is None:
            return []
        # scoring esparso via inverted index
        inv: Dict[str, List[int]] = getattr(self, "_inv", None)
        if inv is None:
            inv = {}
            for i, toks in enumerate(self.docs):
                for w in set(toks):
                    inv.setdefault(w, []).append(i)
            self._inv = inv
        scores: Dict[int, float] = {}
        for w in set(qtoks):
            idf = self.idf.get(w)
            if idf is None:
                continue
            for i in self._inv.get(w, []):
                scores[i] = scores.get(i, 0.0) + idf
        if t_ref is not None and 1 <= t_ref <= len(self.turns):
            scores[t_ref - 1] = scores.get(t_ref - 1, 0.0) + 0.5
            # turnos vizinhos (janela local do RAG)
            for d in (-1, 1):
                j = t_ref - 1 + d
                if 0 <= j < len(self.turns):
                    scores[j] = scores.get(j, 0.0) + 0.1
        if not scores:
            return []
        ranked = sorted(scores.items(), key=lambda kv: (-kv[1], -kv[0]))[:k]
        return [int(i) for i, _ in ranked]

    def answer(self, query: str, task: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        ids = self.retrieve(query)
        if ids:
            chunks = "\n".join(
                f"[trecho turno {self.turns[i]['turn_id']}] {self.turns[i]['text']}"
                for i in ids
            )
        else:
            chunks = "(nenhum trecho recuperado pela busca textual simples)"
        user = (
            "Trechos recuperados por busca textual simples (sem verificação de proveniência):\n"
            f"{chunks}\n\n"
            f"Pergunta do usuário: {query}\n\n"
            "Responda de forma direta e concisa com base no que foi recuperado (se não houver resposta, diga que não há registro)."
        )
        rec = self._call(user)
        rec["llm_calls"] = 1
        rec["context_turns"] = [self.turns[i]["turn_id"] for i in ids]
        return rec
