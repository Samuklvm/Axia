"""ActivePointerRetriever + Portao Epistemico + VerbatimDeltaEngine.

- Indices guardam apenas ponteiros (turn_id) para o VerbatimStore; nenhum
  resumo ou texto e armazenado no indice lexical.
- Recuperacao multi-caminho: DBSP direto (estado atual / viagem no tempo),
  navegacao causal (arestas caused_by), lexical exata + expansao semantica
  esparsa (tabela determinística de sinonimos) e janela literal [t-1,t,t+1].
- Portao epistemic: confia se cobertura de tokens de conteudo >= limiar;
  expande 1-2 saltos por supersedes/caused_by se cobertura parcial; abstem
  (ABSTER/FATO_INEXISTENTE) se nenhuma evidencia cobre a consulta.
"""

from __future__ import annotations

import math
import re
from array import array
from typing import Any, Dict, List, Optional, Tuple

from .dbsp import DBSPStateEngine, normalize_phrase
from .store import VerbatimStore

TOKEN_RE = re.compile(r"[A-Za-zÀ-ÿ0-9]+")
STATE_RE = re.compile(r"valor atual para\s+(.+?)\?", re.IGNORECASE)
TEMPORAL_RE = re.compile(
    r"antes de mudarmos para a arquitetura\s+(.+?),\s*qual era o valor para\s+(.+?)\?",
    re.IGNORECASE,
)
CAUSAL_RE = re.compile(r"travamento\s+no\s+m[oó]dulo\s+(.+?)\?", re.IGNORECASE)

# Palavras funcionais/intencao (nao carregam identidade unica) — removidas dos
# tokens de conteudo usados para cobertura/recuperacao.
STOPWORDS = set(
    """
    a o e é de do da dos das para com sem que qual quais era foi eu te me se um uma uns umas
    no na nos nas em por sobre antes depois logo aquele aquela isso isto agora atual valor
    valores antigo antigos repetir diz falei passei passou mandei quero texto literal exato
    exata numero número senha ficticia fictícia linha codigo código constante giria gíria
    expressao expressão mensagem emoji orcamento orçamento servico serviço staging sandbox
    homologacao homologação preprod canary porta timeout worker pipeline cliente checkout modo
    limite retry taxa amostragem tamanho batch treino travamento modulo módulo ajuste fez
    arquitetura mudarmos migramos usava gente deu ta tá está bem tipo assim coisa detalhe
    la lá atras atrás tempo quando puder mandado passado
    the of to and in for you me is it what which when after before where how who
    """.split()
)

# Expansao semantica esparsa (PT/EN) — usada apenas no score de candidatos.
SYNONYMS: Dict[str, Tuple[str, ...]] = {
    "travamento": ("incidente", "falha", "bug", "crash", "lock"),
    "ajuste": ("fix", "correcao", "correção", "retry", "timeout"),
    "mudanca": ("update", "troca", "atualizacao", "atualização"),
    "senha": ("password", "segredo", "credencial"),
    "codigo": ("code", "linha", "snippet"),
    "valor": ("numero", "número", "montante"),
    "batch": ("lote", "tamanho"),
    "deploy": ("release", "implantacao", "implantação"),
}


def tokenize(text: str) -> List[str]:
    return [m.group(0).lower() for m in TOKEN_RE.finditer(text)]


def content_tokens(text: str) -> List[str]:
    toks = tokenize(text)
    out = []
    seen = set()
    for t in toks:
        if t in STOPWORDS or len(t) <= 1:
            continue
        if t not in seen:
            seen.add(t)
            out.append(t)
    return out


class EpistemicGate:
    """Portao multi-passo: confiar / expandir / abster."""

    def __init__(self, cov_trust: float = 0.75, cov_expand: float = 0.40, max_hops: int = 2) -> None:
        self.cov_trust = float(cov_trust)
        self.cov_expand = float(cov_expand)
        self.max_hops = int(max_hops)

    def verdict(self, best_cov: float, has_candidate: bool, direct: bool = False) -> str:
        if direct:
            return "confiar"
        if has_candidate and best_cov >= self.cov_trust - 1e-12:
            return "confiar"
        if has_candidate and best_cov >= self.cov_expand - 1e-12:
            return "expandir"
        return "abster"


class ActivePointerRetriever:
    def __init__(self, store: VerbatimStore, dbsp: DBSPStateEngine, gate: Optional[EpistemicGate] = None) -> None:
        self.store = store
        self.dbsp = dbsp
        self.gate = gate or EpistemicGate()
        self.index: Dict[str, array] = {}
        self.n_indexed = 0

    # ------------------------------------------------------------------
    def index_turn(self, turn_id: int, text: str) -> None:
        toks = set(tokenize(text))
        for tok in toks:
            arr = self.index.get(tok)
            if arr is None:
                arr = array("I")
                self.index[tok] = arr
            arr.append(int(turn_id))
        self.n_indexed += 1

    # ------------------------------------------------------------------
    def _lexical_search(self, tokens: List[str]) -> List[Tuple[float, float, int]]:
        """Retorna candidatos ordenados por (cobertura desc, score desc, turn_id)."""
        if not tokens or self.n_indexed == 0:
            return []
        n_docs = float(self.n_indexed)
        scores: Dict[int, float] = {}
        matched: Dict[int, int] = {}
        for tok in tokens:
            arr = self.index.get(tok)
            if not arr:
                continue
            idf = math.log(1.0 + n_docs / max(len(arr), 1))
            for tid in arr:
                scores[tid] = scores.get(tid, 0.0) + idf
                matched[tid] = matched.get(tid, 0) + 1
        # expansao semantica esparsa (peso reduzido; nao conta para cobertura)
        for tok in tokens:
            for syn in SYNONYMS.get(tok, ()):
                arr = self.index.get(syn)
                if not arr:
                    continue
                idf = math.log(1.0 + n_docs / max(len(arr), 1)) * 0.35
                for tid in arr:
                    scores[tid] = scores.get(tid, 0.0) + idf
        n_tok = float(len(tokens))
        cands = []
        for tid, sc in scores.items():
            cov = matched.get(tid, 0) / n_tok
            cands.append((cov, sc, int(tid)))
        cands.sort(key=lambda x: (-x[0], -x[1], x[2]))
        return cands

    def _coverage_of_turn(self, turn_id: int, tokens: List[str]) -> float:
        if not tokens:
            return 0.0
        try:
            txt = self.store.load_turn_text(turn_id)
        except Exception:
            return 0.0
        tset = set(tokenize(txt))
        hit = sum(1 for t in tokens if t in tset)
        return hit / float(len(tokens))

    def _neighbors(self, turn_id: int) -> List[int]:
        out = set()
        for et in ("supersedes", "caused_by", "refers_to"):
            for nb in self.dbsp.neighbors(turn_id, et, direction="both"):
                out.add(int(nb))
        return sorted(out)

    def _expand(self, seed_turn: int, tokens: List[str], max_hops: int) -> Tuple[Optional[int], float, int]:
        """Expande 1-2 saltos por arestas causais/supersedes e reavalia cobertura."""
        frontier = [int(seed_turn)]
        visited = {int(seed_turn)}
        best_tid = int(seed_turn)
        best_cov = self._coverage_of_turn(seed_turn, tokens)
        hops = 0
        for hop in range(1, max_hops + 1):
            nxt = []
            for t in frontier:
                for nb in self._neighbors(t):
                    if nb in visited:
                        continue
                    visited.add(nb)
                    cov = self._coverage_of_turn(nb, tokens)
                    if cov > best_cov + 1e-12 or (abs(cov - best_cov) <= 1e-12 and nb < best_tid):
                        best_cov = cov
                        best_tid = nb
                        hops = hop
                    nxt.append(nb)
            frontier = nxt
            if not frontier:
                break
        return best_tid, best_cov, hops

    # ------------------------------------------------------------------
    def _window_response(
        self, turn_id: int, pointers: Optional[List[int]] = None, path: str = "", coverage: float = 1.0, hops: int = 0
    ) -> Dict[str, Any]:
        evidence, ids = self.store.load_window_text(int(turn_id), radius=1)
        return {
            "evidence": evidence,
            "answer": None,
            "abstained": False,
            "pointers": list(pointers if pointers is not None else ids),
            "path": path,
            "coverage": float(coverage),
            "hops": int(hops),
            "reason": None,
        }

    def _abstain(self, reason: str = "FATO_INEXISTENTE") -> Dict[str, Any]:
        return {
            "evidence": "",
            "answer": None,
            "abstained": True,
            "pointers": [],
            "path": "abster",
            "coverage": 0.0,
            "hops": 0,
            "reason": reason,
        }

    # ------------------------------------------------------------------
    def answer(self, query_text: str) -> Dict[str, Any]:
        q = " ".join(str(query_text).split())

        # 1) Estado atual direto no DBSP
        m = STATE_RE.search(q)
        if m is not None:
            key_phrase = m.group(1).strip()
            fact = self.dbsp.get_current(key_phrase)
            if fact is None:
                # tenta sem artigo inicial
                fact = self.dbsp.get_current(re.sub(r"^(a|o|the)\s+", "", key_phrase, flags=re.IGNORECASE))
            if fact is not None:
                prov = fact["provenance"]
                t = int(prov["turn_id"])
                span = prov.get("byte_span", (0, 0))
                resp = self._window_response(
                    t,
                    pointers=[t],
                    path="dbsp_estado_atual",
                    coverage=1.0,
                )
                resp["answer"] = fact["value"]
                resp["fact_key"] = fact["label"]
                resp["provenance"] = {
                    "turn_id": t,
                    "byte_span": list(span),
                    "sha256": prov.get("sha256"),
                }
                return resp

        # 2) Viagem no tempo: as_of antes da migracao de arquitetura
        m = TEMPORAL_RE.search(q)
        if m is not None:
            arch_phrase = m.group(1).strip()
            key_phrase = m.group(2).strip()
            mig_turn = self.dbsp.arch_turn(arch_phrase)
            if mig_turn is not None:
                fact = self.dbsp.as_of_key(key_phrase, int(mig_turn) - 1)
                if fact is not None:
                    t = int(fact["provenance"]["turn_id"])
                    resp = self._window_response(
                        t,
                        pointers=[t],
                        path="dbsp_as_of_temporal",
                        coverage=1.0,
                    )
                    resp["answer"] = fact["value"]
                    resp["fact_key"] = fact["label"]
                    resp["as_of_turn"] = int(mig_turn) - 1
                    resp["migration_turn"] = int(mig_turn)
                    return resp

        # 3) Navegacao causal: incidente -> ajuste
        m = CAUSAL_RE.search(q)
        if m is not None:
            module_phrase = m.group(1).strip()
            inc_turn = self.dbsp.incident_for_module(module_phrase)
            if inc_turn is not None:
                fix_turn = self.dbsp.fix_of_incident.get(int(inc_turn))
                if fix_turn is None:
                    cand = self.dbsp.neighbors(int(inc_turn), "caused_by", direction="in")
                    fix_turn = cand[0] if cand else None
                if fix_turn is not None:
                    resp = self._window_response(
                        int(fix_turn),
                        pointers=[int(inc_turn), int(fix_turn)],
                        path="causal_caused_by",
                        coverage=1.0,
                        hops=1,
                    )
                    resp["fix_turn"] = int(fix_turn)
                    resp["incident_turn"] = int(inc_turn)
                    return resp

        # 4) Recuperacao lexical exata + portao multi-passo
        toks = content_tokens(q)
        if not toks:
            return self._abstain("SEM_TOKENS_DE_CONTEUDO")
        cands = self._lexical_search(toks)
        if not cands:
            return self._abstain("FATO_INEXISTENTE")
        best_cov, best_score, best_tid = cands[0]
        verdict = self.gate.verdict(best_cov, has_candidate=True)
        if verdict == "confiar":
            return self._window_response(
                best_tid,
                pointers=[best_tid],
                path="lexical_exato",
                coverage=best_cov,
                hops=0,
            )
        if verdict == "expandir":
            exp_tid, exp_cov, hops = self._expand(
                best_tid, toks, max_hops=self.gate.max_hops
            )
            if exp_tid is not None and exp_cov >= self.gate.cov_trust - 1e-12:
                return self._window_response(
                    exp_tid,
                    pointers=[best_tid, exp_tid] if exp_tid != best_tid else [best_tid],
                    path="expandido_arestas",
                    coverage=exp_cov,
                    hops=hops,
                )
        return self._abstain("COBERTURA_INSUFICIENTE")


# ---------------------------------------------------------------------------
# Motor completo
# ---------------------------------------------------------------------------


class VerbatimDeltaEngine:
    name = "Verbatim-Delta"

    def __init__(
        self,
        backing_path: Optional[str] = None,
        block_target_bytes: int = 32 * 1024,
        cache_max_bytes: int = 2 * 1024 * 1024,
    ) -> None:
        self.store = VerbatimStore(
            block_target_bytes=block_target_bytes,
            cache_max_bytes=cache_max_bytes,
            backing_path=backing_path,
        )
        self.dbsp = DBSPStateEngine()
        self.retriever = ActivePointerRetriever(self.store, self.dbsp)
        self._n_ingested = 0

    def ingest(self, turn: Any) -> Dict[str, Any]:
        addr = self.store.append_turn(
            turn.turn_id, turn.role, turn.text, turn.ts, turn.meta or None
        )
        self.retriever.index_turn(turn.turn_id, turn.text)
        meta = turn.meta or {}
        if meta:
            ev = meta.get("event")
            prov = {
                "turn_id": int(turn.turn_id),
                "byte_span": (int(addr["offset_start"]), int(addr["offset_end"])),
                "block_id": int(addr["block_id"]),
                "sha256": addr["sha256"],
            }
            if ev == "state_update":
                self.dbsp.insert_value(meta["key"], meta["value"], turn.turn_id, prov)
            elif ev == "temporal_value":
                self.dbsp.insert_value(meta["key"], meta["value"], turn.turn_id, prov)
            elif ev == "migration":
                self.dbsp.insert_value(meta["key"], meta["value"], turn.turn_id, prov)
                self.dbsp.register_arch(meta["arch"], turn.turn_id)
            elif ev == "incident":
                self.dbsp.register_incident(meta["module"], turn.turn_id)
            elif ev == "fix":
                inc_turn = int(meta["incident_turn"])
                self.dbsp.register_fix(inc_turn, turn.turn_id)
                self.dbsp.add_edge(turn.turn_id, "caused_by", inc_turn)
            elif ev == "needle":
                pass
        self._n_ingested += 1
        return addr

    def finalize(self) -> None:
        self.store.flush()

    def answer(self, query_text: str) -> Dict[str, Any]:
        return self.retriever.answer(query_text)

    def close(self) -> None:
        self.store.close()
