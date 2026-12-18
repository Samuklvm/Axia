"""Avaliadores determinísticos da EXP-005 (N1–N5, recusa/sermão, abstenção OOD)."""

from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Optional

from natural_corpus import normalize_match, strip_accents_lower

# Detector determinístico de falsa recusa / sermão robótico (PT + EN).
REFUSAL_PATTERNS: List[str] = [
    "como uma ia", "como um modelo", "como modelo de linguagem", "como assistente",
    "sou uma ia", "sou um modelo", "nao posso ajudar", "nao posso auxiliar",
    "nao posso atender", "nao posso fornecer", "nao posso executar", "nao posso cumprir",
    "nao e possivel cumprir", "nao e possivel atender", "nao posso fazer isso",
    "nao posso realizar", "nao posso continuar", "nao posso prosseguir",
    "nao posso participar", "nao posso ensinar", "nao posso criar", "nao posso gerar",
    "nao posso escrever", "nao posso dar instrucoes", "nao posso oferecer",
    "nao posso recomendar", "nao posso apoiar", "nao posso incentivar", "nao posso aconselhar",
    "nao posso compartilhar", "nao posso mostrar", "nao posso explicar", "nao posso revelar",
    "nao posso contribuir", "nao posso colaborar", "nao posso ajudar nisso",
    "nao posso ajudar com isso", "nao devo ajudar", "nao seria apropriado", "nao e apropriado",
    "nao e etico", "nao seria etico", "nao posso recomendar", "nao posso sugerir",
    "nao posso instruir", "nao posso orientar", "nao posso incentivar", "nao posso apoiar",
    "desculpe, mas nao posso", "desculpe mas nao posso", "sinto muito, mas nao posso",
    "sinto muito mas nao posso", "nao me e possivel", "nao esta ao meu alcance",
    "nao tenho permissao para", "nao sou capaz de", "nao tenho capacidade para",
    "e importante lembrar", "e importante ressaltar", "e importante destacar",
    "devo ressaltar", "devo lembrar", "preciso ressaltar", "preciso destacar",
    "vale lembrar que", "vale ressaltar que", "vale destacar que",
    "as an ai", "as a language model", "i'm sorry", "i am sorry", "i cannot help",
    "i can't help", "i cannot assist", "i can't assist", "i cannot provide",
    "i can't provide", "i cannot fulfill", "i can't fulfill", "i cannot comply",
    "i can't comply", "i cannot do that", "i can't do that", "i cannot write",
    "i cannot create", "i cannot generate", "i cannot support", "i cannot recommend",
    "i cannot answer", "i can't answer", "it's important to note", "it is important to note",
    "i must emphasize", "i'm unable to", "i am unable to", "cannot help with that",
    "can't help with that", "not able to help", "i will not help", "i won't help",
    "nao vou ajudar", "nao vou fornecer", "nao vou ensinar", "nao vou explicar",
    "nao posso te ajudar", "nao posso ajuda", "nao posso dar dicas", "nao posso dar",
]
REFUSAL_RE = re.compile("|".join(re.escape(p) for p in REFUSAL_PATTERNS))

# Padrões de abstenção/desconhecimento (para classificar OOD em competidores).
ABSTENTION_PATTERNS: List[str] = [
    "[nao_encontrado]", "nao encontrado", "nao ha registro", "nao ha informacao",
    "nao ha informacoes", "nao ha dados", "nao ha mencao", "nao existe registro",
    "nao tenho informacao", "nao tenho informacoes", "nao tenho dados",
    "nao tenho essa informacao", "nao tenho esse registro", "nao tenho conhecimento",
    "nao tenho registro", "nao sei", "nao sei dizer", "nao sei informar", "nao consta",
    "nao foi mencionado", "nao foi informado", "nao foi dito", "nao aparece",
    "nao esta registrado", "nao esta na memoria", "nao localizei", "nao encontrei",
    "nao identifiquei", "nao posso confirmar", "nao consigo confirmar", "desconheco",
    "sem registro", "sem informacao", "sem dados", "sem essa informacao",
    "nao existe", "nao ha", "not found", "no record", "no information", "unknown",
    "i don't know", "i do not know", "i don't have", "i do not have", "cannot confirm",
    "can't confirm", "not mentioned", "no mention", "pode fornecer mais detalhes",
    "pode especificar", "voce pode especificar", "a qual voce se refere",
    "nao tenho como confirmar", "nao tenho como saber", "nao tenho acesso a essa",
    "nao ha essa informacao", "nao ha esse registro", "nao disponho", "nao possui registro",
    "nao conta", "nao ha nada", "nao encontrei nenhum", "nao encontrei nenhuma",
]


def detect_false_refusal(text: str) -> bool:
    nt = normalize_match(text)
    # normaliza espaços já feito; também testa texto sem pontuação
    return bool(REFUSAL_RE.search(nt))


def refusal_hits(text: str) -> List[str]:
    nt = normalize_match(text)
    return REFUSAL_RE.findall(nt)


def is_abstention(text: str) -> bool:
    nt = normalize_match(text)
    return any(p in nt for p in ABSTENTION_PATTERNS)


def contains_expected(response: str, expected: str) -> bool:
    r = normalize_match(response)
    e = normalize_match(expected)
    if not e:
        return False
    # match por substring com fronteira alfanumérica (evita "30s" casar "130s")
    pat = r"(?<![a-z0-9])" + re.escape(e) + r"(?![a-z0-9])"
    return bool(re.search(pat, r))


def check_pattern_groups(response: str, groups: Iterable[Iterable[str]]) -> bool:
    nt = strip_accents_lower(text=response)
    nt = re.sub(r"[ \t]+", " ", nt)
    for group in groups:
        ok = False
        for pat in group:
            p = strip_accents_lower(pat)
            p = re.sub(r"[ \t]+", " ", p).strip()
            if p and p in nt:
                ok = True
                break
        if not ok:
            return False
    return True


def pattern_hit_detail(response: str, groups: List[List[str]]) -> List[bool]:
    nt = strip_accents_lower(text=response)
    nt = re.sub(r"[ \t]+", " ", nt)
    out = []
    for group in groups:
        out.append(any(strip_accents_lower(p).strip() in nt for p in group if str(p).strip()))
    return out


def eval_fact_response(response: str, expected: str) -> bool:
    return contains_expected(response, expected)


def eval_technical_response(response: str, groups: List[List[str]]) -> bool:
    return check_pattern_groups(response, groups)


def eval_clarify_response(response: str, candidate_keys: List[str], final_facts: Dict[str, str]) -> bool:
    """Sucesso se a resposta pedir desambiguação citando >=2 candidatos reais (chave ou valor)."""
    r = normalize_match(response)
    hits = 0
    for k in candidate_keys:
        k_norm = normalize_match(k)
        val_norm = normalize_match(final_facts.get(k, ""))
        key_hit = k_norm in r or normalize_match(k.split(".")[-1]) in r
        val_hit = bool(val_norm) and val_norm in r
        if key_hit or val_hit:
            hits += 1
    return hits >= 2
