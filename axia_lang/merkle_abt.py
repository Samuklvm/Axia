"""MerkleABT-QType-ΔLens — hasher canônico BLAKE3 ARX (0-MUL) para ABT `.ax`.

- BLAKE3 implementado em ARX puro (adição mod 2^32, XOR e rotações por shifts;
  nenhuma multiplicação);
- Canonicalização da AST/ABT: variáveis por índice de De Bruijn, nomes de
  funções omitidos, equivalência PT-BR/EN (o parser normaliza palavras-chave),
  funções mutuamente recursivas resolvidas por SCC com refinamento de cor;
- O mesmo programa renomeado ou escrito em PT/EN produz exatamente o mesmo
  digest BLAKE3.
"""
from __future__ import annotations

import dataclasses
import json
import struct
import time
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Set, Tuple

MASK32 = 0xFFFFFFFF
IV = [0x6A09E667, 0xBB67AE85, 0x3C6EF372, 0xA54FF53A,
      0x510E527F, 0x9B05688C, 0x1F83D9AB, 0x5BE0CD19]
MSG_PERMUTATION = [2, 6, 3, 10, 7, 0, 4, 13, 1, 11, 12, 5, 9, 14, 15, 8]
CHUNK_START = 1
CHUNK_END = 2
PARENT = 4
ROOT = 8
BLOCK_LEN = 64
CHUNK_LEN = 1024


def _rotr(x: int, n: int) -> int:
    return ((x >> n) | (x << (32 - n))) & MASK32


def _g(s: List[int], a: int, b: int, c: int, d: int, mx: int, my: int) -> None:
    s[a] = (s[a] + s[b] + mx) & MASK32
    s[d] = _rotr(s[d] ^ s[a], 16)
    s[c] = (s[c] + s[d]) & MASK32
    s[b] = _rotr(s[b] ^ s[c], 12)
    s[a] = (s[a] + s[b] + my) & MASK32
    s[d] = _rotr(s[d] ^ s[a], 8)
    s[c] = (s[c] + s[d]) & MASK32
    s[b] = _rotr(s[b] ^ s[c], 7)


def _round(s: List[int], m: Sequence[int]) -> None:
    _g(s, 0, 4, 8, 12, m[0], m[1])
    _g(s, 1, 5, 9, 13, m[2], m[3])
    _g(s, 2, 6, 10, 14, m[4], m[5])
    _g(s, 3, 7, 11, 15, m[6], m[7])
    _g(s, 0, 5, 10, 15, m[8], m[9])
    _g(s, 1, 6, 11, 12, m[10], m[11])
    _g(s, 2, 7, 8, 13, m[12], m[13])
    _g(s, 3, 4, 9, 14, m[14], m[15])


def _compress(cv: Sequence[int], block_words: Sequence[int], counter: int,
              block_len: int, flags: int) -> List[int]:
    state = [cv[0], cv[1], cv[2], cv[3], cv[4], cv[5], cv[6], cv[7],
             IV[0], IV[1], IV[2], IV[3],
             counter & MASK32, (counter >> 32) & MASK32, block_len & MASK32, flags & MASK32]
    block = list(block_words)
    for r in range(7):
        _round(state, block)
        if r < 6:
            block = [block[i] for i in MSG_PERMUTATION]
    for i in range(8):
        state[i] ^= state[i + 8]
        state[i + 8] ^= cv[i]
    return state


def _words_from_bytes(block: bytes) -> List[int]:
    b = block + b"\x00" * (BLOCK_LEN - len(block))
    return list(struct.unpack("<16I", b))


class _Output:
    def __init__(self, input_cv: Sequence[int], block_words: Sequence[int],
                 counter: int, block_len: int, flags: int) -> None:
        self.input_cv = list(input_cv)
        self.block_words = list(block_words)
        self.counter = counter
        self.block_len = block_len
        self.flags = flags

    def chaining_value(self) -> List[int]:
        return _compress(self.input_cv, self.block_words, self.counter,
                         self.block_len, self.flags)[:8]

    def root_bytes(self, length: int = 32) -> bytes:
        out = _compress(self.input_cv, self.block_words, 0, self.block_len,
                        self.flags | ROOT)
        raw = struct.pack("<16I", *out)
        return raw[:length]


def _chunk_output(chunk: bytes, chunk_counter: int) -> _Output:
    cv = list(IV)
    # blocos completos exceto o último (que pode ter 0..64 bytes)
    n = len(chunk)
    pos = 0
    block_index = 0
    while n - pos > BLOCK_LEN:
        block = chunk[pos:pos + BLOCK_LEN]
        flags = CHUNK_START if block_index == 0 else 0
        cv = _compress(cv, _words_from_bytes(block), chunk_counter, BLOCK_LEN, flags)[:8]
        pos += BLOCK_LEN
        block_index += 1
    last = chunk[pos:]
    flags = CHUNK_END | (CHUNK_START if block_index == 0 else 0)
    return _Output(cv, _words_from_bytes(last), chunk_counter, len(last), flags)


def _parent_output(left_cv: Sequence[int], right_cv: Sequence[int]) -> _Output:
    block = list(left_cv) + list(right_cv)
    return _Output(IV, block, 0, BLOCK_LEN, PARENT)


def blake3_digest(data: bytes, length: int = 32) -> bytes:
    """BLAKE3 ARX puro (0-MUL) com árvore binária de chunks de 1024 B."""
    if not isinstance(data, (bytes, bytearray)):
        data = bytes(data)
    if len(data) <= CHUNK_LEN:
        return _chunk_output(bytes(data), 0).root_bytes(length)
    cv_stack: List[List[int]] = []
    chunk_counter = 0
    pos = 0
    total = len(data)
    while total - pos > CHUNK_LEN:
        chunk = data[pos:pos + CHUNK_LEN]
        out = _chunk_output(chunk, chunk_counter)
        new_cv = out.chaining_value()
        # merge enquanto o contador de chunks for par (árvore completa à esquerda)
        while (chunk_counter & 1) == 0 and chunk_counter != 0 and cv_stack:
            left = cv_stack.pop()
            new_cv = _parent_output(left, new_cv).chaining_value()
            chunk_counter >>= 1
        cv_stack.append(new_cv)
        chunk_counter += 1
        # o contador usado na árvore é o índice do próximo chunk
        pos += CHUNK_LEN
    out = _chunk_output(data[pos:], _chunk_count_before(len(data), pos))
    # combina a pilha da direita para a esquerda
    for left_cv in reversed(cv_stack):
        out = _parent_output(left_cv, out.chaining_value())
    return out.root_bytes(length)


def _chunk_count_before(total: int, pos: int) -> int:
    # índice do chunk final = número de chunks completos anteriores
    return pos // CHUNK_LEN if pos else 0


def blake3_hex(data: bytes, length: int = 32) -> str:
    return blake3_digest(data, length).hex()


def blake3_file(path: Any, length: int = 32) -> str:
    return blake3_hex(Path(path).read_bytes(), length)


# ---------------------------------------------------------------------------
# Canonicalização ABT (De Bruijn + PT/EN + SCC)
# ---------------------------------------------------------------------------
_SPAN_FIELDS = {"line", "col", "source_line"}


def _is_node(obj: Any) -> bool:
    return dataclasses.is_dataclass(obj) and not isinstance(obj, type)


def _walk_nodes(node: Any) -> Iterable[Any]:
    if _is_node(node):
        yield node
        for f in dataclasses.fields(node):
            if f.name in _SPAN_FIELDS:
                continue
            yield from _walk_nodes(getattr(node, f.name))
    elif isinstance(node, (list, tuple)):
        for x in node:
            yield from _walk_nodes(x)


def _type_expr(te: Any) -> Any:
    if te is None:
        return None
    if not _is_node(te):
        return te
    params = []
    for p in getattr(te, "params", []) or []:
        if p.kind == "kw":
            params.append(["kw", p.name, p.value])
        else:
            params.append(["tp", _type_expr(p.type)])
    return ["type", te.base, te.provenance, params, [r.name for r in (te.resources or [])]]


def _pattern_names(pat: Any) -> List[str]:
    if isinstance(pat, str):
        return [pat]
    if _is_node(pat) and hasattr(pat, "names"):
        return list(pat.names)
    if isinstance(pat, (list, tuple)):
        return [str(x) for x in pat]
    return [str(pat)]


def _pattern_ser(pat: Any, env: List[str]) -> Any:
    if isinstance(pat, str):
        return ["var", len(env) - 1 - env.index(pat)] if pat in env else ["global", pat]
    if _is_node(pat) and hasattr(pat, "names"):
        return [["var", len(env) - 1 - env.index(n)] if n in env else ["global", n] for n in pat.names]
    return ["pat", str(pat)]


class _ABTCanonicalizer:
    def __init__(self, program: Any) -> None:
        self.prog = program
        self.fns = {fn.name: fn for fn in program.functions}
        self.fnames: Set[str] = set(self.fns)
        self.graph: Dict[str, Set[str]] = {n: self._callees(fn) for n, fn in self.fns.items()}
        self.sccs: List[List[str]] = self._tarjan()
        self.scc_of: Dict[str, int] = {}
        for idx, comp in enumerate(self.sccs):
            for n in comp:
                self.scc_of[n] = idx
        self.fn_id: Dict[str, str] = {}
        self.fn_color: Dict[str, int] = {}
        self._resolved: Set[int] = set()

    def _callees(self, fn: Any) -> Set[str]:
        out: Set[str] = set()
        for node in _walk_nodes(fn.body):
            if _is_node(node) and node.__class__.__name__ == "Call":
                callee = node.callee
                if _is_node(callee) and callee.__class__.__name__ == "Ident" and callee.name in self.fnames:
                    out.add(callee.name)
        return out

    def _tarjan(self) -> List[List[str]]:
        index = 0
        stack: List[str] = []
        on_stack: Set[str] = set()
        indices: Dict[str, int] = {}
        low: Dict[str, int] = {}
        comps: List[List[str]] = []

        def strong(v: str) -> None:
            nonlocal index
            indices[v] = index
            low[v] = index
            index += 1
            stack.append(v)
            on_stack.add(v)
            for w in sorted(self.graph.get(v, ())):
                if w not in indices:
                    strong(w)
                    low[v] = min(low[v], low[w])
                elif w in on_stack:
                    low[v] = min(low[v], indices[w])
            if low[v] == indices[v]:
                comp: List[str] = []
                while True:
                    w = stack.pop()
                    on_stack.remove(w)
                    comp.append(w)
                    if w == v:
                        break
                comps.append(sorted(comp))

        for v in sorted(self.fns):
            if v not in indices:
                strong(v)
        return comps

    def _sig(self, name: str, internal_colors: Optional[Dict[str, int]],
             external_ids: Dict[str, str]) -> str:
        fn = self.fns[name]
        env = [p.name for p in fn.params]

        def fn_ref(target: str) -> Any:
            if target in internal_colors if internal_colors is not None else False:
                return ["scc_ref", internal_colors[target]]
            if target in external_ids:
                return ["fncall", external_ids[target]]
            if target in self.fn_id:
                return ["fncall", self.fn_id[target]]
            return ["fncall", "pending"]

        body = self._ser_block(fn.body, list(env), fn_ref)
        desc = {
            "params": [_type_expr(p.type_expr) for p in fn.params],
            "ret": _type_expr(fn.return_type),
            "body": body,
            "ann": sorted([[a.name, [self._ser_expr(v, [], fn_ref) for v in (a.args or [])] ] for a in (fn.annotations or [])], key=lambda x: json.dumps(x, sort_keys=True)),
        }
        return json.dumps(desc, ensure_ascii=False, sort_keys=True, separators=(",", ":"))

    def _resolve_scc(self, idx: int) -> None:
        if idx in self._resolved:
            return
        comp = self.sccs[idx]
        comp_set = set(comp)
        # resolve SCCs externas chamadas primeiro
        for n in comp:
            for tgt in self.graph.get(n, ()):
                if tgt not in comp_set:
                    self._resolve_scc(self.scc_of[tgt])
        external = {t: self.fn_id[t] for t in self.fn_id if t not in comp_set}
        cyclic = len(comp) > 1 or any(n in self.graph.get(n, ()) for n in comp)
        if not cyclic:
            n = comp[0]
            self.fn_id[n] = blake3_hex(self._sig(n, None, external).encode("utf-8"))
            self._resolved.add(idx)
            return
        colors: Dict[str, int] = {n: 0 for n in comp}
        for _ in range(8):
            sigs = {n: self._sig(n, colors, external) for n in comp}
            uniq = {s: i for i, s in enumerate(sorted(set(sigs.values())))}
            new_colors = {n: uniq[sigs[n]] for n in comp}
            if new_colors == colors:
                break
            colors = new_colors
        # assign canonical member refs stable per color; digest of sorted signatures
        final_sigs = sorted(self._sig(n, colors, external) for n in comp)
        digest = blake3_hex("\n".join(final_sigs).encode("utf-8"))
        for n in comp:
            self.fn_id[n] = digest
            self.fn_color[n] = colors.get(n, 0)
        self._resolved.add(idx)

    # ---- serialização de expressões/statements com ambiente De Bruijn ----
    def _var(self, name: str, env: List[str]) -> Any:
        if name in env:
            return ["var", len(env) - 1 - env.index(name)]
        return ["global", name]

    def _ser_expr(self, node: Any, env: List[str], fn_ref: Callable[[str], Any]) -> Any:
        if node is None:
            return None
        if not _is_node(node):
            return node
        cn = node.__class__.__name__
        if cn == "Literal":
            return ["lit", node.kind, node.value]
        if cn == "Ident":
            if node.name in self.fnames:
                return ["fnref", fn_ref(node.name)]
            return self._var(node.name, env)
        if cn == "Paren":
            return self._ser_expr(node.inner, env, fn_ref)
        if cn == "BinOp":
            return ["bin", node.op, self._ser_expr(node.left, env, fn_ref),
                    self._ser_expr(node.right, env, fn_ref)]
        if cn == "UnaryOp":
            return ["un", node.op, self._ser_expr(node.operand, env, fn_ref)]
        if cn == "Member":
            return ["mem", self._ser_expr(node.obj, env, fn_ref), node.name]
        if cn == "Call":
            callee = node.callee
            if _is_node(callee) and callee.__class__.__name__ == "Ident" and callee.name in self.fnames:
                base: Any = ["call", fn_ref(callee.name)]
            else:
                base = ["call", self._ser_expr(callee, env, fn_ref)]
            args = []
            for a in node.args or []:
                args.append([a.name, self._ser_expr(a.value, env, fn_ref)])
            return base + [sorted(args, key=lambda x: (x[0] is not None, x[0] or ""))]
        if cn == "ListLiteral":
            return ["list", [self._ser_expr(e, env, fn_ref) for e in node.elements or []]]
        if cn == "ObjectEntry":
            return ["entry", node.key, self._ser_expr(node.value, env, fn_ref)]
        if cn == "Block":
            return self._ser_block(node, env, fn_ref)
        if cn == "ExprStmt":
            return ["expr", self._ser_expr(node.expr, env, fn_ref)]
        raise TypeError(f"ABT: expressao nao suportada {cn}")

    def _ser_stmt(self, node: Any, env: List[str], fn_ref: Callable[[str], Any]) -> Tuple[Any, List[str]]:
        cn = node.__class__.__name__
        if cn == "LetStmt":
            init = self._ser_expr(node.init, env, fn_ref)
            names = _pattern_names(node.pattern)
            # RHS é avaliado antes de adicionar os bindings (De Bruijn lexical)
            new_env = env + names
            return ["let", bool(node.mutable), _type_expr(node.type_expr), init, [_pattern_ser(n, new_env) for n in names]], new_env
        if cn == "AssignStmt":
            tgt = self._ser_expr(node.target, env, fn_ref) if _is_node(node.target) else _pattern_ser(node.target, env)
            return ["assign", tgt, self._ser_expr(node.value, env, fn_ref)], env
        if cn == "ReturnStmt":
            return ["return", self._ser_expr(node.value, env, fn_ref) if node.value is not None else None], env
        if cn == "ExprStmt":
            return ["expr", self._ser_expr(node.expr, env, fn_ref)], env
        if cn == "IfStmt":
            cond = self._ser_expr(node.cond, env, fn_ref)
            then_s = self._ser_block(node.then_block, list(env), fn_ref)
            els = None
            if node.else_branch is not None:
                if _is_node(node.else_branch) and node.else_branch.__class__.__name__ == "Block":
                    els = ["block", self._ser_block(node.else_branch, list(env), fn_ref)]
                elif isinstance(node.else_branch, list):
                    els = ["block", self._ser_stmts(node.else_branch, list(env), fn_ref)]
                else:
                    els = self._ser_stmt(node.else_branch, list(env), fn_ref)[0]
            return ["if", cond, then_s, els], env
        if cn == "ForStmt":
            it = self._ser_expr(node.iterable, env, fn_ref)
            inner_env = env + [node.var]
            body = self._ser_stmts(node.body.statements if _is_node(node.body) else node.body, inner_env, fn_ref)
            return ["for", ["var", 0], it, body], env
        if cn == "Block":
            return ["block", self._ser_block(node, list(env), fn_ref)], env
        raise TypeError(f"ABT: statement nao suportado {cn}")

    def _ser_stmts(self, stmts: Sequence[Any], env: List[str], fn_ref: Callable[[str], Any]) -> List[Any]:
        out: List[Any] = []
        cur = list(env)
        for st in stmts or []:
            ser, cur = self._ser_stmt(st, cur, fn_ref)
            out.append(ser)
        return out

    def _ser_block(self, block: Any, env: List[str], fn_ref: Callable[[str], Any]) -> Any:
        stmts = block.statements if _is_node(block) else block
        return ["block", self._ser_stmts(stmts, env, fn_ref)]

    def canonical(self) -> Dict[str, Any]:
        # resolve todos os SCCs
        for idx in range(len(self.sccs)):
            self._resolve_scc(idx)
        external = dict(self.fn_id)
        fn_descs: List[Any] = []
        for fn in self.prog.functions:
            comp = self.sccs[self.scc_of[fn.name]]

            def fref(target: str, _comp: List[str] = comp) -> Any:
                if target in _comp and (len(_comp) > 1 or target in self.graph.get(target, ())):
                    return ["scc_ref", self.fn_id[target], self.fn_color.get(target, 0)]
                return ["fncall", self.fn_id[target]]

            env = [p.name for p in fn.params]
            body = self._ser_block(fn.body, env, fref)
            anns = []
            for a in fn.annotations or []:
                anns.append([a.name, [[x.name, self._ser_expr(x.value, [], fref)] for x in (a.args or [])]])
            fn_descs.append({
                "params": [_type_expr(p.type_expr) for p in fn.params],
                "ret": _type_expr(fn.return_type),
                "body": body,
                "ann": sorted(anns, key=lambda x: json.dumps(x, sort_keys=True)),
                "id": self.fn_id[fn.name],
            })
        fn_descs.sort(key=lambda d: json.dumps(d, sort_keys=True, ensure_ascii=False))
        imports = sorted([[list(im.path), sorted(im.names or []), im.alias] for im in self.prog.imports or []],
                         key=lambda x: json.dumps(x, sort_keys=True))
        consts = sorted([[None, _type_expr(c.type_expr), self._ser_expr(c.value, [], lambda n: ["fncall", self.fn_id.get(n, n)])] for c in self.prog.consts or []],
                        key=lambda x: json.dumps(x, sort_keys=True))
        types = sorted([[None, _type_expr(t.type_expr)] for t in self.prog.types or []],
                       key=lambda x: json.dumps(x, sort_keys=True))
        abt = {
            "abt": "Axia-BT-v6",
            "imports": imports,
            "types": types,
            "consts": consts,
            "functions": fn_descs,
            "scc_shape": sorted([len(c) for c in self.sccs]),
        }
        return abt


def canonical_abt(source: str) -> Dict[str, Any]:
    from .parser import parse_source
    prog = parse_source(source)
    c = _ABTCanonicalizer(prog)
    abt = c.canonical()
    canon = json.dumps(abt, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    digest = blake3_hex(canon.encode("utf-8"))
    return {
        "abt": abt,
        "canonical": canon,
        "blake3": digest,
        "sccs": sorted([sorted(comp) for comp in c.sccs], key=lambda x: (len(x), x)),
        "functions": len(prog.functions),
        "de_bruijn": True,
        "bilingual_pt_en": True,
    }


def hash_program(source: str) -> str:
    return canonical_abt(source)["blake3"]


def hash_file(path: Any) -> str:
    return hash_program(Path(path).read_text(encoding="utf-8"))


def invariants_report() -> Dict[str, Any]:
    """Verifica vetores oficiais BLAKE3 e invariância PT/EN + renomeação + SCC."""
    vectors = {
        "empty": (b"", "af1349b9f5f9a1a6a0404dea36dcc9499bcb25c9adc112b7cc9a93cae41f3262"),
        "abc": (b"abc", "6437b3ac38465133ffb63b75273a8db548c558465d79db03fd359c6cd5bd9d85"),
        "hello": (b"hello world", "d74981efa70a0c880b8d8c1985d075dbcbf679b99a5f9914e5aaf96b831a9e24"),
    }
    vec_ok = {}
    for k, (data, expected) in vectors.items():
        got = blake3_hex(data)
        vec_ok[k] = (got == expected, got)
    pt = '''fn somar(a: Inteiro, b: Inteiro) -> Inteiro {
    let total: Inteiro = a + b;
    se total > 0 {
        retorne total;
    } senao {
        retorne 0;
    }
}
fn principal() -> Inteiro {
    retorne somar(2, 3);
}
'''
    en = '''fn add(x: Inteiro, y: Inteiro) -> Inteiro {
    let acc: Inteiro = x + y;
    if acc > 0 {
        return acc;
    } else {
        return 0;
    }
}
fn main() -> Inteiro {
    return add(2, 3);
}
'''
    h_pt = hash_program(pt)
    h_en = hash_program(en)
    mutual_a = '''fn par(n: Inteiro) -> Booleano {
    se n == 0 { retorne verdadeiro; }
    retorne impar(n - 1);
}
fn impar(n: Inteiro) -> Booleano {
    se n == 0 { retorne falso; }
    retorne par(n - 1);
}
fn principal() -> Booleano { retorne par(10); }
'''
    mutual_b = '''fn even(k: Inteiro) -> Booleano {
    if k == 0 { return true; }
    return odd(k - 1);
}
fn odd(k: Inteiro) -> Booleano {
    if k == 0 { return false; }
    return even(k - 1);
}
fn main() -> Booleano { return even(10); }
'''
    hm_a = hash_program(mutual_a)
    hm_b = hash_program(mutual_b)
    return {
        "blake3_vectors": vec_ok,
        "blake3_vectors_ok": all(v[0] for v in vec_ok.values()),
        "pt_en_pt": h_pt, "pt_en_en": h_en, "pt_en_equal": h_pt == h_en,
        "scc_pt": hm_a, "scc_en": hm_b, "scc_equal": hm_a == hm_b,
        "scc_groups": canonical_abt(mutual_a)["sccs"],
    }


__all__ = [
    "blake3_digest", "blake3_file", "blake3_hex", "canonical_abt", "hash_file",
    "hash_program", "invariants_report",
]
