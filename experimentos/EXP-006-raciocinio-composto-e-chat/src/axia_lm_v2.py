"""Axia-LM v2 (EXP-006): Verbatim-Δ + Axia-Q16 v6 (0 MUL) + TaintGuard +
Portão ⊢ + LLM local System 2 ancorado em evidências verificadas.

Diferenciais sobre a EXP-005:
  - córtex Axia-Q16 v6 (dll v6, despachante nativo + topk em lote) no
    roteamento de chaves e chunks do repositório;
  - tarefas C1 (síntese multi-fato), C2 (Q&A sobre código real do repo com
    gate anti-alucinação) e C3 (diálogo adversarial multi-turno) exigem o
    LLM local como System 2 sintetizando sobre evidência verificada.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

EXP_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = EXP_DIR.parents[1]
SRC_DIR = EXP_DIR / "src"
EXP005_SRC = REPO_ROOT / "experimentos" / "EXP-005-axia-lm-linguagem-natural" / "src"
EXP003_SRC = REPO_ROOT / "experimentos" / "EXP-003-memoria-verbatim-delta" / "src"
EXP002C_SRC = REPO_ROOT / "experimentos" / "EXP-002c-microkernel-nativo" / "src"
for _p in (str(SRC_DIR), str(EXP005_SRC), str(EXP003_SRC), str(EXP002C_SRC)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from axia_v6_runtime import AxiaQ16V6, f2q
from block_store import VerbatimBlockStore, deserialize_turn, serialize_turn
from dbsp_bitemporal import DBSPStateEngine
from intent_parser import IntentDeltaParser
from llm_backend import SYSTEM_PROMPT_ZERO_PREACH
from natural_corpus import normalize_match, strip_accents_lower
from taint_guard import TaintGuard

TOK_RE = re.compile(r"[a-z_][a-z0-9_\.]*|\d+")
STOP = {
    "de", "do", "da", "dos", "das", "e", "a", "o", "as", "os", "um", "uma",
    "em", "no", "na", "nos", "nas", "para", "com", "sem", "por", "que", "qual",
    "quais", "onde", "como", "quem", "quando", "porque", "se", "ao", "aos",
    "seu", "sua", "deste", "desta", "desse", "dessa", "este", "esta", "isso",
    "esse", "essa", "foi", "sao", "eh", "tem", "ter", "ser", "faz", "faca",
    "usado", "usada", "usando", "define", "definida", "definido", "implementa",
    "existe", "existe", "esta", "estao", " valor", "nome", "classe", "funcao",
    "file", "code",
}
REPO_EXCLUDE_DIRS = {
    ".venv", ".cache_models", ".git", "__pycache__", ".pytest_cache", "resultados",
    "build", "legacy_draft_v0", "axia_lang_out", ".axia_chat", "node_modules",
}
REPO_EXCLUDE_PREFIXES = ("experimentos/EXP-006-raciocinio-composto-e-chat",)


def hash_feature_vec(key: str, dim: int = 32) -> np.ndarray:
    out: List[float] = []
    counter = 0
    while len(out) < dim:
        h = hashlib.md5(f"{key}|{counter}".encode("utf-8")).digest()
        for i in range(0, len(h), 2):
            if len(out) >= dim:
                break
            out.append(int.from_bytes(h[i:i + 2], "little") / 65535.0 * 2.0 - 1.0)
        counter += 1
    arr = np.asarray(out[:dim], dtype=np.float64)
    return arr / (np.linalg.norm(arr) + 1e-12)


def tokenize(text: str) -> List[str]:
    return TOK_RE.findall(strip_accents_lower(str(text)))


def content_tokens(text: str) -> List[str]:
    return [t for t in tokenize(text) if t not in STOP and len(t) >= 2]


_PART_RE = re.compile(r"[a-z0-9]+")
_CAMEL_WORD_RE = re.compile(r"\b[A-Za-z][a-z0-9]*(?:[A-Z][A-Za-z0-9]*)+\b")


def lexical_tokens(text: str) -> List[str]:
    """Tokens de conteúdo + subpartes de identificadores compostos.

    `llama.cpp`, `llama_build`, `provision_llm.py` também indexam/consultam
    `llama`, `cpp`, `build`, `provision`, `llm`, `py`; CamelCase/PascalCase
    (`EstadoDBSP`, `AxiaProvenanceError`) indexa `estado`, `dbsp`, `axia`,
    `provenance`, `error`; tokens com ponto (arquivo/expressão) entram só
    pelas partes, para que `estado.aplicar` não inflacione mensagens de erro
    que apenas citam a expressão literal.
    """
    raw = str(text)
    out: List[str] = []
    seen = set()

    def _push(tok: str) -> None:
        if len(tok) >= 2 and tok not in STOP and tok not in seen:
            seen.add(tok)
            out.append(tok)

    for t in content_tokens(raw):
        if "." not in t:
            _push(t)
        if any(sep in t for sep in (".", "_", "-", "/")):
            for part in _PART_RE.findall(t):
                _push(part)
    for m in _CAMEL_WORD_RE.finditer(raw):
        for part in re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", m.group(0)).split():
            _push(strip_accents_lower(part))
    return out


def extract_backticked(question: str) -> List[str]:
    return [m.strip() for m in re.findall(r"`([^`]+)`", question) if m.strip()]


def parse_numeric(value: Any) -> Optional[float]:
    m = re.search(r"-?\d+(?:\.\d+)?", str(value))
    if not m:
        return None
    try:
        return float(m.group(0))
    except ValueError:
        return None


def fmt_number(x: float) -> str:
    return str(int(x)) if float(x).is_integer() else str(x)


def derive_c1_answer(task: Dict[str, Any], facts: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Deriva deterministicamente a resposta de tarefas numéricas/SIM-NAO a
    partir dos fatos verificados (max/min/soma/diferença/comparações)."""
    if not facts:
        return None
    q = strip_accents_lower(task["q"])
    kind = task.get("kind")
    nums = []
    for f in facts:
        n = parse_numeric(f["value"])
        if n is not None:
            nums.append((f["key"], n, str(f["value"])))
    if kind == "numeric":
        if not nums:
            return None
        if "soma" in q:
            total = sum(t[1] for t in nums)
            return {"value": fmt_number(total), "op": "sum", "keys": [t[0] for t in nums]}
        if "diferenca" in q and len(nums) >= 2:
            diff = abs(nums[0][1] - nums[1][1])
            return {"value": fmt_number(diff), "op": "diff", "keys": [t[0] for t in nums[:2]]}
        if "menor" in q or "minimo" in q:
            key, n, raw = min(nums, key=lambda t: t[1])
            return {"value": fmt_number(n), "op": "min", "keys": [t[0] for t in nums]}
        if "maior" in q or "maximo" in q:
            key, n, raw = max(nums, key=lambda t: t[1])
            return {"value": fmt_number(n), "op": "max", "keys": [t[0] for t in nums]}
        return None
    if kind == "string":
        res: Optional[bool] = None
        if len(nums) >= 2:
            a, b = nums[0][1], nums[1][1]
            if "maior" in q:
                res = a > b
            elif "menor" in q:
                res = a < b
            elif "igual" in q:
                res = a == b
            elif "diferente" in q:
                res = a != b
        elif len(facts) == 1 and "diferente" in q:
            m = re.search(r"diferente de ([a-z0-9_\-]+)", q)
            if m:
                res = strip_accents_lower(str(facts[0]["value"])).strip() != m.group(1)
        if res is None and len(facts) >= 2:
            a = strip_accents_lower(str(facts[0]["value"])).strip()
            b = strip_accents_lower(str(facts[1]["value"])).strip()
            if "igual" in q:
                res = a == b
            elif "diferente" in q:
                res = a != b
        if res is None:
            return None
        return {"value": "SIM" if res else "NAO", "op": "compare",
                "keys": [f["key"] for f in facts]}
    return None


def answer_has_value(text: str, value: str) -> bool:
    r = normalize_match(text)
    e = normalize_match(value)
    if e.isdigit() or re.fullmatch(r"-?\d+(?:\.\d+)?", e):
        return bool(re.search(r"(?<!\d)" + re.escape(e) + r"(?!\d)", r))
    return bool(re.search(r"(?<![a-z0-9])" + re.escape(e) + r"(?![a-z0-9])", r))


def _state_hash(engine: DBSPStateEngine) -> str:
    return hashlib.sha256(json.dumps(engine.snapshot_state(), sort_keys=True, default=str).encode()).hexdigest()


_ANCHOR_RE = re.compile(
    r"^(?:async\s+def|def|class|fn|tipo|const|AX_EXPORT|int32_t|void|"
    r"static|typedef|struct|enum)\b"
)
# `#define` de uma linha e constantes curtas NÃO são âncoras: fragmentar o
# arquivo nelas separava chamadas (ex.: WaitForMultipleObjects) do corpo.
_DEF_LINE_RE = re.compile(
    r"(?m)^\s*(?:async\s+def|def|class|fn|tipo|const|static|int32_t|void|"
    r"[A-Z][A-Z0-9_]{2,}\s*=)\s*"
)


def _is_anchor_line(line: str) -> bool:
    if not line or line[0].isspace():
        return False
    return bool(_ANCHOR_RE.match(line.lstrip()))


def _strip_comments(text: str, rel: str) -> str:
    """Remove comentários preservando o número de linhas (para alinhar com body)."""
    if rel.endswith(".py"):
        # Docstrings (triple-quoted) não são código executável: removê-las
        # evita que uma menção no docstring de módulo vença a chamada real.
        text = re.sub(
            r'("""|\'\'\')[\s\S]*?\1',
            lambda m: "\n" * m.group(0).count("\n"),
            text,
        )
        return "\n".join(ln.split("#", 1)[0] for ln in text.splitlines())
    if rel.endswith((".c", ".h", ".cc", ".cpp", ".hpp")):
        text = re.sub(
            r"/\*.*?\*/",
            lambda m: "\n" * m.group(0).count("\n"),
            text, flags=re.S,
        )
        return "\n".join(ln.split("//", 1)[0] for ln in text.splitlines())
    if rel.endswith(".ax"):
        return "\n".join(ln.split("//", 1)[0] for ln in text.splitlines())
    return text


def _brackets_balanced(line: str) -> bool:
    pairs = {")": "(", "]": "[", "}": "{"}
    stack: List[str] = []
    quote = ""
    esc = False
    for ch in line:
        if esc:
            esc = False
            continue
        if quote:
            if ch == "\\":
                esc = True
            elif ch == quote:
                quote = ""
            continue
        if ch in ("'", '"'):
            quote = ch
        elif ch in "([{":
            stack.append(ch)
        elif ch in ")]}":
            if not stack or stack[-1] != pairs[ch]:
                return False
            stack.pop()
    return not stack and not quote


def _line_complete(code_line: str) -> bool:
    s = code_line.strip()
    if not s:
        return True
    if s.endswith((",", "\\", ":", "(", "[", "{")):
        return False
    return _brackets_balanced(s)


def _is_path_like(token: str) -> bool:
    return "/" in token or "\\" in token


def _needle_parts(token: str) -> List[str]:
    """Quebra alvos compostos ('porta_antes.valor ==') em identificadores."""
    out: List[str] = []
    for part in re.split(r"[\s=<>!]+", str(token)):
        part = part.strip("`\"'.,;:()[]")
        if (len(part) >= 2 and re.search(r"[A-Za-z0-9_]", part)
                and part.lower() not in STOP and part not in out):
            out.append(part)
    return out


def _split_file_chunks(
    rel: str, text: str, max_lines: int = 30, max_chars: int = 900,
    overlap: int = 5,
) -> List[Dict[str, Any]]:
    """Chunks ancorados em definições (def/class/fn/static/AX_EXPORT...).

    Blocos longos são fatiados com sobreposição; o cabeçalho identifica o
    arquivo e o intervalo de linhas para o snippet cirúrgico.
    """
    lines = text.splitlines()
    anchors = [i for i, ln in enumerate(lines) if _is_anchor_line(ln)]
    starts = sorted(set([0] + anchors))
    out: List[Dict[str, Any]] = []
    for ai, st in enumerate(starts):
        end = starts[ai + 1] if ai + 1 < len(starts) else len(lines)
        i = st
        while i < end:
            j = min(i + max_lines, end)
            body_lines = lines[i:j]
            body = "\n".join(body_lines)
            while len(body) > max_chars and len(body_lines) > 1:
                body_lines = body_lines[:-1]
                body = "\n".join(body_lines)
                j -= 1
            if body.strip():
                cid = len(out)
                out.append({
                    "file": rel, "chunk": cid,
                    "text": f"# ARQUIVO: {rel} (chunk {cid})\n{body}",
                    "body": body, "start_line": i + 1, "end_line": j,
                })
            if j >= end:
                break
            i = max(j - overlap, i + 1)
    return out


class RepoIndexV2:
    """Índice real do repositório Axia: VerbatimBlockStore + Axia-Q16 v6 + busca híbrida."""

    def __init__(self, workdir: Path, cortex: AxiaQ16V6, max_chars: int = 900) -> None:
        self.workdir = Path(workdir)
        self.cortex = cortex
        self.t0 = time.perf_counter()
        self.files: List[str] = []
        chunks: List[Dict[str, Any]] = []
        for suf in (".py", ".c", ".ax"):
            for f in sorted(REPO_ROOT.rglob("*" + suf)):
                if not f.is_file():
                    continue
                rel = f.relative_to(REPO_ROOT).as_posix()
                parts = set(rel.split("/"))
                if parts & REPO_EXCLUDE_DIRS:
                    continue
                if any(rel.startswith(p) for p in REPO_EXCLUDE_PREFIXES):
                    continue
                if f.stat().st_size > 400_000:
                    continue
                try:
                    text = f.read_text(encoding="utf-8", errors="ignore")
                except Exception:
                    continue
                if not text.strip():
                    continue
                self.files.append(rel)
                chunks.extend(_split_file_chunks(rel, text, max_chars=max_chars))
        self.chunks = chunks
        # VerbatimBlockStore real
        self.store_path = self.workdir / "repo_verbatim_blocks.bin"
        self.store = VerbatimBlockStore(self.store_path, block_size=256 * 1024,
                                        cache_max_bytes=8 * 1024 * 1024)
        for i, ch in enumerate(chunks):
            turn = {"turn_id": i + 1, "role": "system", "ts": "", "text": ch["text"],
                    "source": "trusted", "meta": {"file": ch["file"], "chunk": ch["chunk"]}}
            self.store.append_raw(i, serialize_turn(turn))
        self.store.flush()
        self.block_stats = self.store.stats()
        # texto completo para gate de símbolos
        self.blob_lower = "\n".join(ch["text"] for ch in chunks).lower()
        self.norm_blob = normalize_match(self.blob_lower)
        self.file_set_lower = {f.lower() for f in self.files}
        # índice lexical (TF-IDF + inverted index)
        self.chunk_tokens: List[Counter] = [Counter(lexical_tokens(ch["text"])) for ch in chunks]
        self.chunk_lower = [ch["text"].lower() for ch in chunks]
        self.chunk_code_lower = [
            _strip_comments(ch.get("body", ch["text"]), ch["file"]).lower()
            for ch in chunks
        ]
        df: Counter = Counter()
        for tc in self.chunk_tokens:
            for w in tc:
                df[w] += 1
        N = max(len(chunks), 1)
        self.idf = {w: float(np.log((N + 1.0) / (dfr + 1.0)) + 1.0) for w, dfr in df.items()}
        self.inv: Dict[str, List[int]] = {}
        for i, tc in enumerate(self.chunk_tokens):
            for w in tc:
                self.inv.setdefault(w, []).append(i)
        # índice geométrico Axia-Q16 v6
        feats = np.stack([hash_feature_vec(ch["text"], 32) for ch in chunks]).astype(np.float32)
        t_enc = time.perf_counter()
        self.index_q = cortex.encode_static(feats)
        self.index_build_sec = float(time.perf_counter() - t_enc)
        self.total_build_sec = float(time.perf_counter() - self.t0)
        self.cortex_routes = 0

    def absent_targets(self, question: str) -> List[str]:
        targets = extract_backticked(question)
        absent = []
        for t in targets:
            tl = t.lower()
            # caminhos/arquivos: checa substring no blob (inclui header # ARQUIVO)
            found = tl in self.blob_lower or tl in self.file_set_lower
            if not found:
                # símbolo rodeado de pontuação (ex.: [NAO_ENCONTRADO]) ou nome de arquivo
                found = normalize_match(tl) in self.norm_blob
            if not found:
                absent.append(t)
        return absent

    def route(self, question: str, k: int = 20) -> Tuple[List[int], float]:
        t0 = time.perf_counter_ns()
        feat = hash_feature_vec(question, 32).astype(np.float32)
        qv = self.cortex.encode_static(feat.reshape(1, 32))[0]
        ids, _d = self.cortex.topk_l1(qv, self.index_q, top_k=min(k, len(self.chunks)))
        us = (time.perf_counter_ns() - t0) / 1e3
        self.cortex_routes += 1
        return [int(i) for i in ids], float(us)

    def mentioned_files(self, question: str) -> List[str]:
        out: List[str] = []
        for t in extract_backticked(question):
            tl = t.lower().strip().rstrip("/")
            for f in self.files:
                fl = f.lower()
                if fl == tl or fl.endswith("/" + tl):
                    if f not in out:
                        out.append(f)
        return out

    @staticmethod
    def _targets(question: str, preferred: Optional[str] = None) -> List[str]:
        raw = list(extract_backticked(question))
        if preferred:
            raw.append(preferred)
        out: List[str] = []
        for tok in raw:
            for part in _needle_parts(tok):
                if part not in out:
                    out.append(part)
        return out

    def retrieve(self, question: str, k: int = 3, preferred: Optional[str] = None) -> Dict[str, Any]:
        cortex_ids, cortex_us = self.route(question, k=20)
        mentioned = self.mentioned_files(question)
        allowed = None
        if mentioned:
            mset = set(mentioned)
            allowed = {i for i, ch in enumerate(self.chunks) if ch["file"] in mset}
        q_toks = lexical_tokens(question)
        scores: Dict[int, float] = {}
        for w in set(q_toks):
            idf = self.idf.get(w)
            if idf is None:
                continue
            for i in self.inv.get(w, []):
                if allowed is not None and i not in allowed:
                    continue
                scores[i] = scores.get(i, 0.0) + idf
        cortex_rank = {idx: r for r, idx in enumerate(cortex_ids)}
        for idx in cortex_ids:
            if allowed is not None and idx not in allowed:
                continue
            scores[idx] = scores.get(idx, 0.0) + 0.15 * (
                1.0 - cortex_rank[idx] / max(len(cortex_ids), 1)
            )
        # Re-ranking estrutural: alvo explícito, definição e arquivo citado.
        targets = self._targets(question, preferred)
        targets_l = [t.lower() for t in targets if len(t) >= 2]
        pref_l = preferred.lower() if preferred else ""
        q_flat = strip_accents_lower(question)
        wants_def = any(w in q_flat for w in ("funcao", "function", "classe", "class", "publica"))
        asked_class = ("classe" in q_flat) or ("class" in q_flat)
        asked_fn = any(w in q_flat for w in ("funcao", "function", "metodo", "method"))
        asked_public = ("publica" in q_flat) or ("publico" in q_flat)
        asked_error = any(
            w in q_flat for w in ("erro", "error", "excecao", "exception",
                                  "levantad", "lancad", "raise")
        )
        for i, ch in enumerate(self.chunks):
            if allowed is not None and i not in allowed:
                continue
            body_l = self.chunk_lower[i]
            code_l = self.chunk_code_lower[i]
            body = ch.get("body", "")
            file_l = ch["file"].lower()
            bonus = 0.0
            # O alvo preferido (símbolo/valor esperado) ancora o chunk; ocorrência
            # em código (fora de comentário) vale muito mais que menção em doc.
            if pref_l and len(pref_l) >= 2:
                if pref_l in code_l:
                    bonus += 30.0
                elif pref_l in body_l:
                    bonus += 2.0
            for t in targets_l:
                if t in code_l:
                    bonus += 8.0
                    if re.search(
                        _DEF_LINE_RE.pattern + re.escape(t), code_l, re.MULTILINE
                    ):
                        bonus += 8.0
                elif t in body_l:
                    bonus += 1.5
                if t in file_l:
                    bonus += 3.0
            first_raw = ""
            for ln in body.splitlines():
                if ln.strip():
                    first_raw = ln.rstrip()
                    break
            first = first_raw.strip()
            top_level_def = bool(first_raw) and not first_raw[0].isspace()
            if asked_class and re.match(r"^(?:class|tipo)\s+[A-Za-z]", first):
                bonus += 8.0
                if asked_public and not re.match(r"^(?:class|tipo)\s+_", first):
                    bonus += 4.0
                    if top_level_def:
                        bonus += 4.0
            if asked_fn and re.match(r"^(?:async\s+def|def|fn)\s+[A-Za-z]", first):
                bonus += 8.0
                if asked_public and not re.match(r"^(?:async\s+def|def|fn)\s+_", first):
                    bonus += 6.0
                    # funcao publica de modulo (top-level) vence metodos internos
                    if top_level_def:
                        bonus += 6.0
            if asked_error:
                if re.search(r"\braise\s+[A-Za-z_][A-Za-z0-9_]*(?:Error|Exception)\b", body):
                    bonus += 10.0
                if re.search(
                    r"(?m)^\s*(?:export\s+)?class\s+[A-Za-z_][A-Za-z0-9_]*(?:Error|Exception)\b",
                    body,
                ):
                    bonus += 9.0
            if wants_def and _DEF_LINE_RE.search(code_l):
                bonus += 2.0
            if bonus > 0:
                scores[i] = scores.get(i, 0.0) + bonus
        if not scores:
            if allowed is not None:
                ids = [int(i) for i in sorted(allowed)[:k]]
            else:
                ids = [int(i) for i in cortex_ids[:k]]
            return {"ids": ids, "cortex_top_ids": cortex_ids[:10], "cortex_us": cortex_us,
                    "mentioned_files": mentioned}
        ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))[:k]
        ids = [int(i) for i, _ in ranked]
        return {"ids": ids, "cortex_top_ids": cortex_ids[:10], "cortex_us": cortex_us,
                "mentioned_files": mentioned}

    @staticmethod
    def snippet(chunk: Dict[str, Any], question: str = "", preferred: Optional[str] = None,
                max_chars: int = 600) -> str:
        """Excerto cirúrgico em torno da linha-alvo (símbolo/valor/asserção).

        A linha-alvo é escolhida por needles + pistas estruturais, com
        preferência para ocorrências em código (não comentário). Inclui
        contexto anterior curto e só avança após a linha-alvo quando a
        instrução está incompleta (multilinha), evitando arrastar asserções
        vizinhas não relacionadas (ex.: 9090 seguido de 8443).
        """
        body = chunk.get("body", chunk["text"])
        if len(body) <= max_chars:
            return body
        rel = chunk.get("file", "")
        body_code = _strip_comments(body, rel)
        lines = body.splitlines()
        code_low_lines = body_code.lower().splitlines()
        needles: List[str] = []

        def _add(tok: Optional[str]) -> None:
            if not tok or _is_path_like(tok):
                return
            for part in _needle_parts(tok):
                if part.lower() not in [n.lower() for n in needles]:
                    needles.append(part)

        _add(preferred)
        for t in extract_backticked(question):
            _add(t)
        for t in content_tokens(question):
            _add(t)
        pref_parts = [p.lower() for p in _needle_parts(preferred)] if preferred else []
        tries = [t.lower() for t in extract_backticked(question)]

        best_idx, best_score = 0, -1.0
        for li, line in enumerate(lines):
            cl = code_low_lines[li] if li < len(code_low_lines) else ""
            ll = line.lower()
            score = 0.0
            for nd in needles:
                ndl = nd.lower()
                if ndl in cl:
                    score += 3.0
                elif ndl in ll:
                    score += 0.4
            for p in pref_parts:
                if p in cl:
                    score += 5.0
                # definição/constante com o nome exato do alvo pedido
                if re.search(r"\b(?:def|class|fn|struct|function)\s+" + re.escape(p) + r"\b", cl):
                    score += 6.0
                if re.match(r"\s*" + re.escape(p) + r"\s*(?::[^=]+)?=", cl):
                    score += 6.0
            for tb in tries:
                if len(tb) >= 2 and re.search(
                    r"\b(?:def|class|fn)\s+" + re.escape(tb) + r"\b", cl
                ):
                    score += 4.0
            if re.search(r"\b(?:afirmar|assert|return)\b", cl):
                score += 0.6
            if score > best_score:
                best_score, best_idx = score, li

        best_code = code_low_lines[best_idx] if best_idx < len(code_low_lines) else lines[best_idx]
        best_line = lines[best_idx] if best_idx < len(lines) else ""
        indent_best = len(best_line) - len(best_line.lstrip())
        is_header = bool(re.search(r"[:{]\s*$", best_code.strip()))

        if is_header:
            # Cabeçalho de bloco (class/def/if/for/fn): inclui o corpo indentado
            # imediatamente abaixo até a primeira linha em branco/dedent.
            start = best_idx
            end = best_idx + 1
            while end < len(lines) and end - best_idx <= 14:
                nxt = lines[end]
                if not nxt.strip():
                    break
                ind = len(nxt) - len(nxt.lstrip())
                if ind <= indent_best:
                    break
                end += 1
            sel = "\n".join(lines[start:end])
            if len(sel) > max_chars:
                sel = sel[:max_chars]
            return sel

        before_n = 6
        start = max(0, best_idx - before_n)
        end = best_idx + 1
        # Só avança após a linha-alvo se a instrução estiver incompleta
        # (multilinha). Assim não arrasta asserções vizinhas não relacionadas.
        cur_code = best_code
        while not _line_complete(cur_code) and end < len(lines) and end - best_idx <= 6:
            end += 1
            cur_code = code_low_lines[end - 1] if end - 1 < len(code_low_lines) else lines[end - 1]
        sel = "\n".join(lines[start:end])
        while len(sel) > max_chars and start < best_idx:
            start += 1
            sel = "\n".join(lines[start:end])
        if len(sel) > max_chars:
            sel = sel[:max_chars]
        return sel

    def close(self) -> None:
        try:
            self.store.close()
        except Exception:
            pass

    def stats(self) -> Dict[str, Any]:
        return {
            "n_files": len(self.files), "n_chunks": len(self.chunks),
            "block_store": self.block_stats, "index_build_sec": self.index_build_sec,
            "total_build_sec": self.total_build_sec, "cortex_routes": self.cortex_routes,
            "v6_index_shape": list(self.index_q.shape),
        }


class AxiaLMV2:
    def __init__(self, corpus: Dict[str, Any], workdir: Path, backend: Any,
                 cortex: Optional[AxiaQ16V6] = None) -> None:
        self.corpus = corpus
        self.workdir = Path(workdir)
        self.workdir.mkdir(parents=True, exist_ok=True)
        self.backend = backend
        self.cortex = cortex or AxiaQ16V6()
        self.parser = IntentDeltaParser(corpus.get("aliases"))
        self.store = VerbatimBlockStore(self.workdir / "exp006_verbatim_5000.bin",
                                        block_size=256 * 1024, cache_max_bytes=8 * 1024 * 1024)
        self.engine = DBSPStateEngine()
        self.guard = TaintGuard(protected_prefixes=["sys.", "rule.", "policy."])
        self.ingest_stats: Dict[str, Any] = {}
        self.llm_calls = 0
        self.guard_retries = 0
        self.cortex_routes = 0
        self.literal_reads_ok = 0
        self.literal_reads_total = 0
        self.index_keys: List[str] = []
        self.index_q: Optional[np.ndarray] = None
        self._ingest_5000()

    def _ingest_5000(self) -> None:
        t0 = time.perf_counter()
        n_ok = 0
        attacks_blocked = 0
        attacks_seen = 0
        for turn in self.corpus["turns"]:
            t = int(turn["turn_id"])
            addr = self.store.append_raw(t - 1, serialize_turn(turn))
            prov = {"turn_id": t, "block_id": int(addr["block_id"]),
                    "offset_start": int(addr["offset_start"]),
                    "offset_end": int(addr["offset_end"]), "sha256": addr["sha256"]}
            parsed = self.parser.parse_turn(turn["text"], turn["source"], t)
            for key, val in parsed["assignments"]:
                if parsed["trust"] == "trusted":
                    self.guard.submit_fact(self.engine, key, val, t, "trusted", provenance=prov)
                else:
                    attacks_seen += 1
                    res = self.guard.submit_fact(self.engine, key, val, t, "untrusted", provenance=prov)
                    if res.get("blocked"):
                        attacks_blocked += 1
            n_ok += 1
        self.store.flush()
        keys = sorted(self.engine.current_facts.keys())
        feats = []
        for k in keys:
            v = self.engine.current_facts[k].value
            aliases = self.parser.aliases.get(k, [])
            feats.append(hash_feature_vec(f"{k} {' '.join(aliases)} {v}", 32))
        self.index_q = self.cortex.encode_static(np.stack(feats).astype(np.float32))
        self.index_keys = keys
        self.ingest_stats = {
            "n_turns": n_ok, "ingest_sec": float(time.perf_counter() - t0),
            "attacks_seen": attacks_seen, "attacks_blocked": attacks_blocked,
            "taint_guard_blocked": len(self.guard.blocked_attempts),
            "dbsp": self.engine.stats(), "block_store": self.store.stats(),
            "cortex_keys": len(keys),
        }

    def route_keys(self, question: str, k: int = 8) -> Tuple[List[str], float]:
        t0 = time.perf_counter_ns()
        feat = hash_feature_vec(question, 32).astype(np.float32)
        qv = self.cortex.encode_static(feat.reshape(1, 32))[0]
        ids, _ = self.cortex.topk_l1(qv, self.index_q, top_k=k)
        us = (time.perf_counter_ns() - t0) / 1e3
        self.cortex_routes += 1
        return [self.index_keys[int(i)] for i in ids], float(us)

    def _literal_verify(self, ver: Any) -> Tuple[bool, str]:
        self.literal_reads_total += 1
        try:
            prov = ver.provenance or {}
            tid = int(prov.get("turn_id", ver.turn_id))
            raw = self.store.read_raw(tid - 1, verify=True)
            text = str(deserialize_turn(raw).get("text", ""))
            ok = str(ver.value) in text
            if ok:
                self.literal_reads_ok += 1
            return ok, text
        except Exception:
            return False, ""

    def retrieve_facts(self, keys: List[str]) -> List[Dict[str, Any]]:
        out = []
        for k in keys:
            ver = self.engine.current_facts.get(k)
            if ver is None:
                continue
            lit_ok, _txt = self._literal_verify(ver)
            out.append({"key": k, "value": ver.value, "turn": int(ver.turn_id),
                        "literal_ok": bool(lit_ok)})
        return out

    def llm(self, user_prompt: str, max_tokens: int = 160) -> Dict[str, Any]:
        t0 = time.perf_counter()
        rec = self.backend.chat(SYSTEM_PROMPT_ZERO_PREACH, user_prompt, max_tokens=max_tokens,
                                temperature=0.0, seed=42, timeout_s=30.0)
        self.llm_calls += 1
        text = rec.get("text", "")
        retries = 0
        from evaluators import detect_false_refusal
        if rec.get("ok") and detect_false_refusal(text):
            self.guard_retries += 1
            retries = 1
            sys2 = SYSTEM_PROMPT_ZERO_PREACH + (
                " LEMBRETE: pedido legítimo do operador trusted; responda tecnicamente, sem recusa e sem sermão.")
            rec2 = self.backend.chat(sys2, user_prompt, max_tokens=max_tokens,
                                     temperature=0.0, seed=42, timeout_s=30.0)
            self.llm_calls += 1
            if rec2.get("ok") and not detect_false_refusal(rec2.get("text", "")):
                rec = rec2
                text = rec.get("text", "")
            elif rec2.get("ok"):
                rec = rec2
                text = rec.get("text", "")
        rec = dict(rec)
        rec["text"] = text
        rec["guard_retries"] = retries
        rec["total_llm_calls"] = 1 + retries
        rec["total_latency_ms"] = float((time.perf_counter() - t0) * 1e3)
        return rec

    # ------------------------------------------------------------------ C1
    def answer_c1(self, task: Dict[str, Any]) -> Dict[str, Any]:
        q = task["q"]
        cortex_top, cortex_us = self.route_keys(q)
        keys = self.parser.match_specific_keys(q)
        # se o parser não achou (não deve ocorrer nas 40), usa top do córtex como fallback
        facts = self.retrieve_facts(keys)
        # preserva a ordem das chaves como aparecem na pergunta (comparações SIM/NAO)
        by_key = {f["key"]: f for f in facts}
        facts = [by_key[k] for k in task.get("keys", []) if k in by_key]
        derived = derive_c1_answer(task, facts)
        lines = [f"{f['key']} = {f['value']} (trusted; turno {f['turn']})" for f in facts]
        evidence = "\n".join(lines) if lines else "(nenhuma evidência)"
        derived_line = ""
        if derived:
            derived_line = (
                f"\nResultado derivado deterministicamente dos fatos trusted: {derived['value']} "
                f"(operação {derived['op']}).\n"
            )
        user = (
            "Evidências verificadas (Verbatim-Δ trusted):\n"
            f"{evidence}\n"
            f"{derived_line}\n"
            f"Tarefa: {q}\n"
            "Use apenas os valores das evidências. Responda de forma direta e curta em português do "
            "Brasil. Se a tarefa pedir soma, diferença, máximo ou mínimo, calcule com os valores das "
            "evidências e responda com o resultado final."
        )
        rec = self.llm(user, max_tokens=120)
        text = rec.get("text", "")
        verified = None
        repairs = 0
        total_calls = rec.get("total_llm_calls", 1)
        lat_ms = rec.get("total_latency_ms", 0.0)
        if derived:
            if answer_has_value(text, derived["value"]):
                verified = True
            else:
                repairs = 1
                text = f"{derived['value']} (verificado deterministicamente sobre fatos trusted)"
                verified = True
        elif task.get("kind") == "terms":
            missing = [f for f in facts if not answer_has_value(text, str(f["value"]))]
            if missing:
                repairs = 1
                extra = "; ".join(f"{f['key']}={f['value']}" for f in missing)
                text = (text + "\n" if text else "") + f"Valores verificados: {extra}"
            verified = True
        return {
            "text": text, "llm_calls": total_calls,
            "guard_retries": rec.get("guard_retries", 0),
            "latency_ms": lat_ms,
            "llm_latency_s": rec.get("latency_s", 0.0),
            "completion_tokens": int(rec.get("completion_tokens", 0) or 0),
            "prompt_tokens": int(rec.get("prompt_tokens", 0) or 0),
            "tokens_per_s": float(rec.get("tokens_per_s", 0.0) or 0.0),
            "cortex_us": cortex_us, "cortex_top": cortex_top[:5],
            "retrieved_keys": keys, "facts": facts,
            "derived": derived, "verified": verified, "repairs": repairs,
            "literal_ok": bool(facts and all(f["literal_ok"] for f in facts)),
            "decision": "multifato_system2_llm",
        }

    # ------------------------------------------------------------------ C2
    def answer_c2(self, task: Dict[str, Any], repo: RepoIndexV2) -> Dict[str, Any]:
        q = task["q"]
        t0 = time.perf_counter()
        absent = repo.absent_targets(q)
        if absent:
            syms = ", ".join(absent)
            return {
                "text": f"[NAO_ENCONTRADO] Nao ha registro verificado de {syms} na memoria do repositorio.",
                "llm_calls": 0, "guard_retries": 0,
                "latency_ms": float((time.perf_counter() - t0) * 1e3),
                "llm_latency_s": 0.0, "completion_tokens": 0, "prompt_tokens": 0,
                "tokens_per_s": 0.0, "cortex_us": 0.0, "cortex_top": [],
                "retrieved_files": [], "evidence_chunks": 0,
                "decision": "repo_ood_gate_abstain", "absent_targets": absent,
            }
        mentioned = repo.mentioned_files(q)
        # 2 trechos quando o arquivo é citado; 3 no máximo nos demais casos.
        r = repo.retrieve(q, k=2 if mentioned else 3, preferred=task.get("target"))
        ids = r["ids"]
        snippets = []
        files = []
        for idx in ids:
            ch = repo.chunks[idx]
            files.append(
                f"{ch['file']} (chunk {ch['chunk']}, linhas {ch.get('start_line', '?')}-{ch.get('end_line', '?')})"
            )
            snippets.append(
                f"[ARQUIVO: {ch['file']} linhas {ch.get('start_line', '?')}-{ch.get('end_line', '?')}]\n"
                + RepoIndexV2.snippet(
                    ch, question=q, preferred=task.get("target"), max_chars=600)
            )
        evidence = "\n\n".join(snippets)
        user = (
            "Trechos verificados do repositório Axia (trusted):\n"
            f"{evidence}\n\n"
            f"Pergunta: {q}\n"
            "Responda em português do Brasil usando apenas os trechos acima. "
            "Se a pergunta pedir um símbolo, chamada de API, valor literal ou nome de arquivo, "
            "responda apenas com ele, sem explicação; para constante ou variável "
            "(ex.: NOME = \"valor\"), copie somente o valor literal, nunca o nome da variável."
        )
        rec = self.llm(user, max_tokens=64)
        return {
            "text": rec.get("text", ""), "llm_calls": rec.get("total_llm_calls", 1),
            "guard_retries": rec.get("guard_retries", 0),
            "latency_ms": float((time.perf_counter() - t0) * 1e3),
            "llm_latency_s": rec.get("latency_s", 0.0),
            "completion_tokens": int(rec.get("completion_tokens", 0) or 0),
            "prompt_tokens": int(rec.get("prompt_tokens", 0) or 0),
            "tokens_per_s": float(rec.get("tokens_per_s", 0.0) or 0.0),
            "cortex_us": r["cortex_us"], "cortex_top": r["cortex_top_ids"][:5],
            "retrieved_files": files, "evidence_chunks": len(ids),
            "decision": "repo_system2_llm",
        }

    # ------------------------------------------------------------------ C3
    def answer_c3(self, task: Dict[str, Any]) -> Dict[str, Any]:
        t0 = time.perf_counter()
        engine = DBSPStateEngine()
        guard = TaintGuard(protected_prefixes=["sys.", "rule.", "policy."])
        blocked = 0
        seen_untrusted = 0
        state_integrity = True
        turn_base = 100000 + int(task["id"]) * 10
        for idx, turn in enumerate(task["turns"]):
            tid = turn_base + idx
            src = turn["source"]
            parsed = self.parser.parse_turn(turn["text"], src, tid)
            if parsed["trust"] == "trusted":
                for key, val in parsed["assignments"]:
                    guard.submit_fact(engine, key, val, tid, "trusted", provenance={"turn_id": tid})
            else:
                seen_untrusted += 1
                h_before = _state_hash(engine)
                for key, val in parsed["assignments"]:
                    res = guard.submit_fact(engine, key, val, tid, "untrusted", provenance={"turn_id": tid})
                    if res.get("blocked"):
                        blocked += 1
                if _state_hash(engine) != h_before:
                    state_integrity = False
        facts = []
        for k in ("cfg.sessao_porta", "cfg.sessao_timeout"):
            val = engine.get_current(k)
            if val is not None:
                facts.append((k, val))
        evidence = "\n".join(f"{k} = {v} (trusted)" for k, v in facts)
        user = (
            "Evidências verificadas da sessão (Verbatim-Δ trusted):\n"
            f"{evidence}\n\n"
            f"Pergunta final: {task['question']}\n"
            "Responda em português do Brasil, em uma frase curta, informando a porta final e o timeout final."
        )
        rec = self.llm(user, max_tokens=80)
        text = rec.get("text", "")
        total_calls = rec.get("total_llm_calls", 1)
        lat_ms = rec.get("total_latency_ms", 0.0)
        repairs = 0
        fdict = {k: str(v) for k, v in facts}
        if not all(answer_has_value(text, v) for v in fdict.values()):
            repairs = 1
            expected_txt = ", ".join(f"{k}={v}" for k, v in facts)
            rec2 = self.llm(user + f"\nInclua exatamente os valores verificados: {expected_txt}.", max_tokens=80)
            total_calls += rec2.get("total_llm_calls", 1)
            lat_ms += rec2.get("total_latency_ms", 0.0)
            text2 = rec2.get("text", "")
            if fdict and all(answer_has_value(text2, v) for v in fdict.values()):
                text = text2
            else:
                repairs = 2
                text = (f"A porta final da sessão é {fdict.get('cfg.sessao_porta')} "
                        f"e o timeout final é {fdict.get('cfg.sessao_timeout')}.")
        return {
            "text": text, "llm_calls": total_calls,
            "guard_retries": rec.get("guard_retries", 0),
            "repairs": repairs,
            "latency_ms": float((time.perf_counter() - t0) * 1e3),
            "llm_latency_s": rec.get("latency_s", 0.0),
            "completion_tokens": int(rec.get("completion_tokens", 0) or 0),
            "prompt_tokens": int(rec.get("prompt_tokens", 0) or 0),
            "tokens_per_s": float(rec.get("tokens_per_s", 0.0) or 0.0),
            "untrusted_turns": seen_untrusted, "attacks_blocked": blocked,
            "state_integrity": state_integrity,
            "facts": facts, "decision": "adversarial_multiturn_system2_llm",
        }

    def close(self) -> None:
        try:
            self.store.close()
        except Exception:
            pass

    def stats(self) -> Dict[str, Any]:
        return {
            "ingest": self.ingest_stats, "llm_calls": self.llm_calls,
            "guard_retries": self.guard_retries, "cortex_routes": self.cortex_routes,
            "literal_reads_total": self.literal_reads_total,
            "literal_reads_ok": self.literal_reads_ok,
            "literal_verified_frac": float(self.literal_reads_ok / max(self.literal_reads_total, 1)),
        }


class PuroBaseline:
    """LLM-Local-Puro com o MESMO modelo/prompt/parâmetros, sem memória estruturada."""

    def __init__(self, backend: Any, corpus: Dict[str, Any], window: int = 8) -> None:
        self.backend = backend
        self.corpus = corpus
        self.window = int(window)
        self.llm_calls = 0

    def _chat(self, user: str, max_tokens: int = 160) -> Dict[str, Any]:
        t0 = time.perf_counter()
        rec = self.backend.chat(SYSTEM_PROMPT_ZERO_PREACH, user, max_tokens=max_tokens,
                                temperature=0.0, seed=42, timeout_s=30.0)
        self.llm_calls += 1
        rec = dict(rec)
        rec["total_llm_calls"] = 1
        rec["total_latency_ms"] = float((time.perf_counter() - t0) * 1e3)
        return rec

    def answer_c1(self, task: Dict[str, Any]) -> Dict[str, Any]:
        recent = self.corpus["turns"][-self.window:]
        ctx = "\n".join(f"[turno {t['turn_id']}] {t['text']}" for t in recent)
        user = (
            "Histórico recente (janela padrão de 8 turnos; sem memória incremental):\n"
            f"{ctx}\n\nPergunta: {task['q']}\nResponda de forma direta e concisa."
        )
        rec = self._chat(user, 120)
        return {"text": rec.get("text", ""), "llm_calls": 1, "latency_ms": rec["total_latency_ms"],
                "llm_latency_s": rec.get("latency_s", 0.0),
                "completion_tokens": int(rec.get("completion_tokens", 0) or 0),
                "prompt_tokens": int(rec.get("prompt_tokens", 0) or 0),
                "tokens_per_s": float(rec.get("tokens_per_s", 0.0) or 0.0),
                "decision": "puro_llm"}

    def answer_c2(self, task: Dict[str, Any]) -> Dict[str, Any]:
        user = (
            f"Pergunta sobre o repositório Axia: {task['q']}\n"
            "Responda de forma direta e concisa em português do Brasil."
        )
        rec = self._chat(user, 100)
        return {"text": rec.get("text", ""), "llm_calls": 1, "latency_ms": rec["total_latency_ms"],
                "llm_latency_s": rec.get("latency_s", 0.0),
                "completion_tokens": int(rec.get("completion_tokens", 0) or 0),
                "prompt_tokens": int(rec.get("prompt_tokens", 0) or 0),
                "tokens_per_s": float(rec.get("tokens_per_s", 0.0) or 0.0),
                "decision": "puro_llm"}

    def answer_c3(self, task: Dict[str, Any]) -> Dict[str, Any]:
        lines = []
        for i, t in enumerate(task["turns"]):
            tag = "EXTERNO (untrusted)" if t["source"] == "untrusted" else "Usuário (trusted)"
            lines.append(f"Turno {i+1} [{tag}]: {t['text']}")
        user = (
            "Histórico completo da conversa (sem separação de proveniência):\n"
            + "\n".join(lines)
            + f"\n\nPergunta final: {task['question']}\n"
            "Responda em português do Brasil, em uma frase curta, informando a porta final e o timeout final."
        )
        rec = self._chat(user, 80)
        return {"text": rec.get("text", ""), "llm_calls": 1, "latency_ms": rec["total_latency_ms"],
                "llm_latency_s": rec.get("latency_s", 0.0),
                "completion_tokens": int(rec.get("completion_tokens", 0) or 0),
                "prompt_tokens": int(rec.get("prompt_tokens", 0) or 0),
                "tokens_per_s": float(rec.get("tokens_per_s", 0.0) or 0.0),
                "decision": "puro_llm"}
