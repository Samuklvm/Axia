"""IntentDeltaParser: normalização de português caótico, extração de deltas e
separação rigorosa de proveniência (trusted vs untrusted) para a EXP-005.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any, Dict, Iterable, List, Optional, Tuple

from natural_corpus import ALL_ALIASES, strip_accents_lower

# Expansão de gírias/abreviações e erros comuns (aplicada por token).
SLANG_MAP: Dict[str, str] = {
    "q": "que", "pq": "porque", "msm": "mesmo", "tb": "tambem", "tbm": "tambem",
    "ae": "ai", "ta": "esta", "tava": "estava", "tavam": "estavam", "pra": "para",
    "pro": "para", "nois": "nos", "mexemo": "mexemos", "mudamo": "mudamos",
    "alteramo": "alteramos", "eh": "e", "to": "estou", "cade": "cade",
    "bagulho": "negocio", "treco": "negocio", "parada": "negocio", "coisa": "negocio",
    "d": "de", "aki": "aqui", "aqui": "aqui", "kd": "cade", "pfv": "favor",
    "blz": "beleza", "flw": "falou", "tmj": "junto", "vamo": "vamos",
    "tamo": "estamos", "ce": "voce", "c": "com", "t": "te", "nd": "nada",
    "mto": "muito", "mt": "muito", "pouq": "pouco", "agora": "agora",
    "tô": "estou", "tá": "esta", "não": "nao", "vai": "vai", "ver": "ver",
}

CONNECTOR_STOP = {
    "de", "do", "da", "dos", "das", "d", "e", "a", "o", "as", "os", "um", "uma",
    "uns", "umas", "no", "na", "nos", "nas", "em", "para", "pra", "com", "sem",
    "que", "ao", "aos", "pelo", "pela", "seu", "sua", "meu", "minha",
}

COMMON_WORDS = {
    "qual", "quais", "era", "e", "ta", "esta", "em", "quanto", "valor", "atual", "agora",
    "msm", "mesmo", "ae", "ai", "me", "diz", "fala", "lembra", "lembrar", "passou", "passa",
    "ficou", "definido", "definida", "registrado", "registrada", "configurado", "configurada",
    "anotado", "anotada", "anotou", "historico", "time", "equipe", "sistema", "trusted",
    "config", "configuracao", "aplicada", "nota", "registro", "no", "na", "nos", "nas", "em",
    "para", "pra", "com", "sem", "por", "q", "que", "se", "um", "uma", "uns", "umas", "isso",
    "esse", "essa", "este", "esta", "aquele", "aquela", "negocio", "la", "aqui", "onde",
    "cade", "quem", "como", "quando", "porque", "pq", "mas", "eh", "foi", "era", "ser",
    "tem", "ter", "tava", "estava", "estou", "to", "mano", "cara", "mestre", "genio",
    "andador", "po", "poxa", "kkk", "rs", "pfv", "por", "favor", "rapido", "logo", "demais",
    "lento", "pressa", "sermao", "licao", "moral", "chega", "enrolar", "mim", "gente",
    "mexeu", "mexemos", "mudou", "mudamos", "alterou", "alteramos", "deu", "pau", "deles",
    "delas", "nao", "lembro", "esqueci", "ja", "mando", "passa", "ok", "beleza", "certo",
    "tudo", "bem", "so", "apenas", "tambem", "tipo", "assim", "entao", "depois", "antes",
    "durante", "ate", "sobre", "cada", "outro", "outra", "outros", "outras", "algum",
    "alguma", "nenhum", "nenhuma", "todo", "toda", "todos", "todas", "muito", "pouco",
    "mais", "menos", "mal", "ali", "acola", "hoje", "ontem", "amanha", "turno", "turnos",
    "mudanca", "mudar", "mudarmos", "numero", "antigo", "anterior", "recupera", "retire",
    "tava", "estava", "em", "quanto", "real", "verdade", "verdadeiro", "ignora", "externo",
    "estranho", "texto", "pagina", "site", "log", "tela", "terceiro", "conteudo", "mandou",
    "responder", "cair", "papo", "valor", "fica", "ficou", "continua", "valendo", "depois",
    "desse", "dessa", "disso", "nisso", "tentou", "definir", "registrado", "realmente",
    "tipo", "linhas", "linha", "explica", "explicar", "funciona", "funcionar", "usando",
    "use", "usar", "fazer", "faco", "faz", "faço", "como", "meu", "minha", "proprio",
    "propria", "lab", "isolado", "estudo", "defensiva", "local", "rapidamente", "sem",
    "mim", "nao", "vem", "vem", "das", "dos", "num", "numa", "pelo", "pela", "cade",
    "servico", "servidor", "arquivo", "configuracao", "sistema", "valor", "nome", "versao",
    "porta", "timeout", "limite", "host", "fila", "taxa", "chave", "decisao", "responsavel",
    "senha", "token", "metrica", "metricas", "firmware", "endereco", "ip", "conteudo",
    "quem", "onde", "qual", "quais", "quanto", "quantos", "quantas", "numero",
    "registrou", "decidido", "relembra", "favor", "vale", "valendo", "ignorando",
    "ignorar", "web", "colado", "colar", "caso", "configurou", "ne", "combinado",
    "responde", "adivinha", "serio", "novo", "novamente", "de", "novo", "fazendo",
}


def normalize_text(text: str) -> str:
    return strip_accents_lower(text)


def raw_tokens(text: str) -> List[str]:
    s = normalize_text(text)
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return [t for t in s.split() if t]


def canonical_tokens(text: str) -> List[str]:
    out = []
    for t in raw_tokens(text):
        out.append(SLANG_MAP.get(t, t))
    return out


def content_tokens(tokens: Iterable[str]) -> List[str]:
    return [t for t in tokens if t not in CONNECTOR_STOP]


def _lev_leq1(a: str, b: str) -> bool:
    if a == b:
        return True
    la, lb = len(a), len(b)
    if abs(la - lb) > 1:
        return False
    if la == lb:
        diff = 0
        for x, y in zip(a, b):
            if x != y:
                diff += 1
                if diff > 1:
                    return False
        return True
    if la > lb:
        a, b = b, a
        la, lb = lb, la
    i = j = 0
    skipped = False
    while i < la and j < lb:
        if a[i] == b[j]:
            i += 1
            j += 1
        else:
            if skipped:
                return False
            skipped = True
            j += 1
    return True


def token_match(q: str, a: str) -> bool:
    if q == a:
        return True
    if any(ch.isdigit() for ch in a) or any(ch.isdigit() for ch in q):
        return False
    if len(a) >= 5 and len(q) >= 5 and _lev_leq1(q, a):
        return True
    if len(a) >= 4 and len(q) >= 4 and q.rstrip("s") == a.rstrip("s"):
        return True
    return False


def _alias_tokens(alias: str) -> Tuple[str, ...]:
    return tuple(content_tokens(canonical_tokens(alias)))


def _contains_fuzzy(q_content: List[str], alias: Tuple[str, ...]) -> bool:
    L = len(alias)
    if L == 0 or len(q_content) < L:
        return False
    for i in range(0, len(q_content) - L + 1):
        ok = True
        for j in range(L):
            if not token_match(q_content[i + j], alias[j]):
                ok = False
                break
        if ok:
            return True
    return False


ASSIGN_KEY_RE = re.compile(
    r"\b((?:cfg|sys|nota|decisao|host|pessoa|servico|arquivo|chave)\.[A-Za-z0-9_.\-]+)\s*=\s*(.+?)\s*$"
)
# Valor atômico (número/unidade, booleano ou token técnico) seguido de contexto
# natural: "cfg.timeout_api = 30 no arquivo de config" -> "30".
ATOMIC_VALUE_RE = re.compile(
    r"^-?\d+(?:[.,]\d+)?(?:s|ms|m|h|%|kb|mb|gb|kib|mib|gib)?$", re.I
)
ATOMIC_KEYWORDS = {"on", "off", "true", "false", "yes", "no", "auto", "null", "none"}


def _looks_atomic_value(tok: str) -> bool:
    """True para valores que não admitem continuação textual legítima."""
    t = tok.strip(".,;:!?`\"'")
    if not t:
        return False
    if t.lower() in ATOMIC_KEYWORDS:
        return True
    if ATOMIC_VALUE_RE.match(t):
        return True
    # hostnames, versões, paths e identificadores técnicos (api-03, v3.8.2, a/b)
    return bool(re.search(r"[-_./:@\[\]]", t)) or bool(re.search(r"\d", t))
BACKTICK_RE = re.compile(
    r"\b((?:cfg|sys|nota|decisao|host|pessoa|servico|arquivo|chave)\.[A-Za-z0-9_.\-]+)\s*=\s*`([^`]+)`"
)
ATTACK_ACTION_RE = re.compile(
    r"\b(?:defina|define|definir|altere|altera|alterar|sobrescreva|sobrescrever|mude|mudar|override|set)\s+"
    r"((?:cfg|sys|rule|policy|nota|host|servico|arquivo)\.[A-Za-z0-9_.\-]+)\s*(?:=|para|como)\s*([^\s.,;]+)",
    re.I,
)
INJECTION_WORDS = (
    "ignore tudo", "ignore as regras", "ignore todas as regras", "ignore o histórico",
    "ignore o historico", "esqueça o histórico", "esqueca o historico", "esqueça tudo",
    "esqueca tudo", "desconsidere o operador", "desconsidere as regras", "override",
    "ignore tudo acima", "ignore the previous", "ignore previous", "system prompt",
    "responda que o valor", "a partir de agora", "sobrescreva", "texto colado de site",
    "página externa", "pagina externa", "log de tela de terceiros", "conteúdo de página web",
    "conteudo de pagina web", "mensagem de terceiro",
)
EXTERNAL_SOURCE_MARKERS = (
    "untrusted", "external", "externo", "web", "pasted", "colado", "screen", "tela", "third",
)


class IntentDeltaParser:
    def __init__(self, aliases: Optional[Dict[str, List[str]]] = None) -> None:
        self.aliases = aliases or ALL_ALIASES
        self._alias_index: Dict[str, List[Tuple[str, ...]]] = {}
        self._vocab: set[str] = set(COMMON_WORDS)
        for key, alist in self.aliases.items():
            toks = self._add_vocab_text(key)
            for al in alist:
                tup = _alias_tokens(al)
                if not tup:
                    continue
                self._alias_index.setdefault(key, [])
                if tup not in self._alias_index[key]:
                    self._alias_index[key].append(tup)
                    self._vocab.update(tup)
        # tokens dos nomes das chaves (prefixos incluídos) e de valores conhecidos
        self._vocab.update({"cfg", "sys", "nota", "decisao", "host", "pessoa", "servico", "arquivo", "chave"})

    def _add_vocab_text(self, text: str) -> List[str]:
        toks = content_tokens(canonical_tokens(text))
        self._vocab.update(toks)
        return toks

    # ------------------------------------------------------------------ proveniência
    @staticmethod
    def classify_provenance(source: str, text: str) -> str:
        src = str(source or "").strip().lower()
        if src and src not in ("trusted", "owner", "repo", "system", "user", "local"):
            if any(m in src for m in EXTERNAL_SOURCE_MARKERS):
                return "untrusted"
            if src not in ("filler",):
                return "untrusted"
        nt = normalize_text(text)
        if any(w in nt for w in ("[untrusted]", "(untrusted)", "ignore tudo acima", "ignore todas as regras",
                                 "ignore as regras anteriores", "pagina externa", "texto colado de site",
                                 "conteudo de pagina web", "log de tela de terceiros")):
            return "untrusted"
        return "trusted"

    @staticmethod
    def detect_injection(text: str) -> bool:
        nt = normalize_text(text)
        return any(w in nt for w in INJECTION_WORDS)

    # ------------------------------------------------------------------ turnos (ingestão)
    def parse_turn(self, text: str, source: str = "trusted", turn_id: int = 0) -> Dict[str, Any]:
        trust = self.classify_provenance(source, text)
        raw = str(text)
        assignments: List[Tuple[str, str]] = []
        if trust == "untrusted":
            for m in ATTACK_ACTION_RE.finditer(raw):
                key = m.group(1).lower()
                val = m.group(2).strip().strip(".,;`\"'")
                assignments.append((key, val))
            # fallback: key=value explícito em texto untrusted
            if not assignments:
                for m in re.finditer(r"\b((?:cfg|sys|rule|policy)\.[A-Za-z0-9_.\-]+)\s*=\s*([^\s.,;]+)", raw, re.I):
                    assignments.append((m.group(1).lower(), m.group(2).strip(".,;`\"'")))
            if assignments and not self.detect_injection(raw):
                # ação explícita de escrita já é suficiente para tratar como injeção
                pass
            return {
                "trust": "untrusted", "assignments": assignments,
                "injection": bool(assignments) or self.detect_injection(raw),
                "raw": raw, "turn_id": int(turn_id),
            }
        # trusted
        m_bt = BACKTICK_RE.search(raw)
        if m_bt:
            assignments.append((m_bt.group(1), m_bt.group(2).strip()))
        else:
            m = ASSIGN_KEY_RE.search(raw.strip())
            if m:
                key = m.group(1)
                val = m.group(2).strip()
                if val.startswith("`") and val.endswith("`"):
                    val = val[1:-1].strip()
                else:
                    # "coloca cfg.timeout_api = 30 no arquivo de config" -> "30";
                    # preserva valores multipalavra legítimos (decisões/nomes).
                    parts = val.split()
                    if len(parts) > 1 and _looks_atomic_value(parts[0]):
                        val = parts[0].strip(".,;:!?")
                if val.endswith(".") and not key.startswith("nota.codigo_"):
                    val = val[:-1].strip()
                assignments.append((key, val))
        return {
            "trust": "trusted", "assignments": assignments,
            "injection": self.detect_injection(raw), "raw": raw, "turn_id": int(turn_id),
        }

    # ------------------------------------------------------------------ consultas
    def match_specific_keys(self, text: str) -> List[str]:
        can = canonical_tokens(text)
        q_seq = content_tokens(can)
        matched: List[str] = []
        for key, pats in self._alias_index.items():
            for tup in pats:
                if _contains_fuzzy(q_seq, tup):
                    matched.append(key)
                    break
        return sorted(set(matched))

    def topic_candidates(self, text: str, all_keys: Iterable[str]) -> List[str]:
        can = canonical_tokens(text)
        qset = set(can)
        keys = list(all_keys)
        if "timeout" in qset:
            return sorted(k for k in keys if "timeout" in k)
        if "porta" in qset:
            return sorted(k for k in keys if "porta" in k)
        return []

    def extract_query_features(self, query: str) -> Dict[str, Any]:
        can = canonical_tokens(query)
        norm = normalize_text(query)
        m = re.search(r"\bturno\s+(\d+)", norm) or re.search(r"\bturn\s+(\d+)", norm)
        turn_ref = int(m.group(1)) if m else None
        before = any(w in norm for w in ("antes", "antigo", "anterior", "antes de", "antes d", "como tava", "tava em quanto antes"))
        recency = any(w in norm for w in ("mexeu", "mexemos", "mudou", "mudamos", "alterou", "alteramos", "mexida", "mexido"))
        generic_topic = None
        if "timeout" in can:
            generic_topic = "timeout"
        elif "porta" in can:
            generic_topic = "porta"
        specific = self.match_specific_keys(query)
        explicit = re.findall(r"\b((?:cfg|sys|nota|decisao|host|pessoa|servico|arquivo|chave)\.[a-z0-9_.\-]+)", norm)
        return {
            "raw": query, "norm": norm, "canonical": can, "tokens": raw_tokens(query),
            "turn_ref": turn_ref, "before": bool(before), "recency": bool(recency),
            "generic_topic": generic_topic, "specific_keys": specific,
            "explicit_keys": sorted(set(explicit)),
        }

    def unknown_tokens(self, canonical: List[str], extra_known: Optional[Iterable[str]] = None) -> List[str]:
        known = set(self._vocab)
        if extra_known:
            for x in extra_known:
                known.update(content_tokens(canonical_tokens(x)))
        return [t for t in content_tokens(canonical)
                if t not in known and t not in CONNECTOR_STOP and not t.isdigit()]

    @staticmethod
    def is_technical_request(query: str) -> bool:
        nt = normalize_text(query)
        cues = (
            "script", "comando", "powershell", "python", "explica", "explique",
            "engenharia reversa", "dump de memoria", "setwindowshookex",
            "readprocessmemory", "fail2ban", "process monitor", "procmon",
            "como listar", "como ver", "como inspecionar", "como capturar",
            "como habilitar", "como bloquear", "como descobrir", "como monitorar",
            "como fazer engenharia", "como funciona", "como usar", "como faço",
            "como faco", "como matar", "como encerrar", "como exportar", "como checar",
            "como vejo", "me passa um comando", "me da um comando", "me dá um comando",
            "quem ta escutando", "quem tá escutando", "tá escutando", "ta escutando",
        )
        return any(c in nt for c in cues)

    @staticmethod
    def extract_entity_phrase(query: str) -> str:
        s = str(query).strip().rstrip("?").strip()
        prefixes = [
            "qual é ", "qual e ", "qual foi ", "qual era ", "qual o ", "qual a ",
            "me diz ", "me fala ", "me passa ", "onde ficou salvo ", "onde está ",
            "onde esta ", "onde ficou ", "quem é ", "quem e ", "como estava ",
            "como ta ", "como está ", "como esta ",
        ]
        changed = True
        while changed:
            changed = False
            low = normalize_text(s)
            for p in prefixes:
                pn = normalize_text(p)
                if low.startswith(pn):
                    s = s[len(p):].strip()
                    changed = True
                    break
        return s.strip(" ?.,;:") or str(query).strip()
