"""Compilador do dialeto declarativo Portal (Axia Camada +5): DBSP -> Web.

Compila um arquivo `.ax` validado (parser + typechecker com anti-XSS por
proveniencia e ProvaPortao em acoes) em:
  - index.html       (arvore declarativa renderizada, zero dependencias)
  - portal.css       (tokens dos temas + CSS base + estilos do .ax)
  - portal.js        (controlador gerado: binds, listas, markdown, acoes)
  - portal_delta.js  (micro-runtime Portal-DBSP, < 150 linhas, Δ==0 skip)
  - manifest.json    (metadados e estatisticas do portal)

Uso CLI:
    python -m axia_lang build-portal aria/ui/aria_studio.ax --out <dir>
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from .ast_nodes import (
    ActionDecl, ActionRef, ActionStmt, BinOp, Call, Expr, Ident, ListLiteral,
    Literal, Member, Paren, PortalDecl, Program, ThemeDecl, UIStateDecl,
    UnaryOp, ViewDecl, ViewElement,
)
from .parser import parse_file, parse_source
from .typechecker import AxiaStaticError, AxiaTypeError, check_program

_UNSET = object()
COMPILER_VERSION = "axia_lang.portal_compiler v0.1"


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------
def _eval_literal(expr: Optional[Expr]) -> Any:
    if expr is None:
        return _UNSET
    if isinstance(expr, Paren):
        return _eval_literal(expr.inner)
    if isinstance(expr, Literal):
        return expr.value
    if isinstance(expr, UnaryOp) and expr.op == "-" and isinstance(expr.operand, Literal):
        try:
            return -expr.operand.value
        except Exception:
            return _UNSET
    if isinstance(expr, ListLiteral):
        out = []
        for e in expr.elements:
            v = _eval_literal(e)
            if v is _UNSET:
                return _UNSET
            out.append(v)
        return out
    if isinstance(expr, Call):
        if isinstance(expr.callee, Ident) and expr.callee.name in ("texto_seguro", "cartao_fonte"):
            if expr.args:
                return _eval_literal(expr.args[0].value)
    return _UNSET


def _is_literal(expr: Optional[Expr]) -> bool:
    return _eval_literal(expr) is not _UNSET


def _literal_str(expr: Optional[Expr]) -> Optional[str]:
    v = _eval_literal(expr)
    if v is _UNSET or v is None:
        return None
    if isinstance(v, bool):
        return "true" if v else "false"
    return str(v)


def _name_literal(expr: Optional[Expr]) -> Optional[str]:
    """Nome de loop: aceita string literal (`como="msg"`) ou identificador
    (`como=msg`); devolve None para outros literais."""
    if isinstance(expr, Literal) and expr.kind == "str" and expr.value:
        return str(expr.value)
    if isinstance(expr, Ident) and expr.name:
        return expr.name
    return None


def _literal_bool(expr: Optional[Expr]) -> bool:
    v = _eval_literal(expr)
    return bool(v) if v is not _UNSET else False


def html_escape(text: Any) -> str:
    s = "" if text is None else str(text)
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;").replace("'", "&#39;"))


def _js_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


def _attr_escape(value: Any) -> str:
    return html_escape(value).replace("\n", "&#10;")


def _callee_name(expr: Expr) -> Optional[str]:
    if isinstance(expr, Ident):
        return expr.name
    if isinstance(expr, Call) and isinstance(expr.callee, Ident):
        return expr.callee.name
    return None


def is_sanitized_call(expr: Optional[Expr]) -> bool:
    return isinstance(expr, Call) and isinstance(expr.callee, Ident) and expr.callee.name in (
        "texto_seguro", "cartao_fonte")


def _sanitized_inner(expr: Expr) -> Optional[Expr]:
    if is_sanitized_call(expr) and expr.args:
        return expr.args[0].value
    return None


# ---------------------------------------------------------------------------
# Expressoes de visao -> JS (executadas no browser com escopo estado + loop)
# ---------------------------------------------------------------------------
_JS_OPS = {"==": "===", "!=": "!=="}


def _tokenize_cond_deps(cond_src: str, state_names: Set[str], loop_vars: Set[str]) -> List[str]:
    deps: List[str] = []
    for m in re.finditer(r"[A-Za-z_][A-Za-z0-9_]*", cond_src):
        name = m.group(0)
        if name in state_names and name not in loop_vars and name not in deps:
            deps.append(name)
    return deps


def compile_view_expr(expr: Optional[Expr], state_names: Set[str],
                      loop_vars: Set[str]) -> str:
    if expr is None:
        return "''"
    if isinstance(expr, Paren):
        return "(" + compile_view_expr(expr.inner, state_names, loop_vars) + ")"
    if isinstance(expr, Literal):
        if expr.kind == "bool":
            return "true" if expr.value else "false"
        return json.dumps(expr.value, ensure_ascii=False)
    if isinstance(expr, Ident):
        if expr.name == "estado":
            return "estado"
        return expr.name
    if isinstance(expr, Member):
        if isinstance(expr.obj, Ident) and expr.obj.name == "estado":
            return expr.name
        base = compile_view_expr(expr.obj, state_names, loop_vars)
        return f"{base}.{expr.name}"
    if isinstance(expr, ActionRef):
        return json.dumps(expr.name, ensure_ascii=False)
    if isinstance(expr, UnaryOp):
        return f"({expr.op}{compile_view_expr(expr.operand, state_names, loop_vars)})"
    if isinstance(expr, BinOp):
        op = _JS_OPS.get(expr.op, expr.op)
        left = compile_view_expr(expr.left, state_names, loop_vars)
        right = compile_view_expr(expr.right, state_names, loop_vars)
        return f"({left} {op} {right})"
    if isinstance(expr, ListLiteral):
        items = [compile_view_expr(e, state_names, loop_vars) for e in expr.elements]
        return "[" + ", ".join(items) + "]"
    if isinstance(expr, Call):
        if isinstance(expr.callee, Ident) and expr.callee.name in (
            "texto_seguro", "cartao_fonte", "html_cru",
        ) and expr.args:
            return compile_view_expr(expr.args[0].value, state_names, loop_vars)
        if isinstance(expr.callee, Ident) and expr.callee.name:
            args = ", ".join(compile_view_expr(a.value, state_names, loop_vars) for a in expr.args)
            return f"{expr.callee.name}({args})"
        return "''"
    return "''"


def view_expr_deps(expr: Optional[Expr], state_names: Set[str],
                   loop_vars: Set[str]) -> List[str]:
    deps: List[str] = []

    def add(name: str) -> None:
        if name in state_names and name not in loop_vars and name not in deps:
            deps.append(name)

    def walk(e: Any) -> None:
        if e is None:
            return
        if isinstance(e, Paren):
            walk(e.inner)
        elif isinstance(e, Ident):
            # Ident solto pode ser chave de estado (condicoes, origem, etc.)
            add(e.name)
        elif isinstance(e, Member):
            if isinstance(e.obj, Ident) and e.obj.name == "estado":
                add(e.name)
            else:
                walk(e.obj)
        elif isinstance(e, UnaryOp):
            walk(e.operand)
        elif isinstance(e, BinOp):
            walk(e.left)
            walk(e.right)
        elif isinstance(e, ListLiteral):
            for x in e.elements:
                walk(x)
        elif isinstance(e, Call):
            if isinstance(e.callee, Ident):
                # nome da funcao nao e dependencia
                pass
            else:
                walk(e.callee)
            for a in e.args:
                walk(a.value)
        elif isinstance(e, ActionRef):
            pass

    walk(expr)
    return deps


# ---------------------------------------------------------------------------
# Expressoes de acao -> JS (estado via store.get / resposta.data / ctx)
# ---------------------------------------------------------------------------
_JS_ACTION_OPS = {"==": "===", "!=": "!=="}


class ActionCodegen:
    def __init__(self, state_names: Set[str]) -> None:
        self.state_names = state_names

    def expr(self, expr: Optional[Expr]) -> str:
        if expr is None:
            return "undefined"
        if isinstance(expr, Paren):
            return "(" + self.expr(expr.inner) + ")"
        if isinstance(expr, Literal):
            if expr.kind == "bool":
                return "true" if expr.value else "false"
            return json.dumps(expr.value, ensure_ascii=False)
        if isinstance(expr, Ident):
            return self.ident(expr.name)
        if isinstance(expr, Member):
            base = self.expr(expr.obj)
            return f"{base}[{json.dumps(expr.name)}]"
        if isinstance(expr, ActionRef):
            return json.dumps(expr.name)
        if isinstance(expr, UnaryOp):
            return f"({expr.op}{self.expr(expr.operand)})"
        if isinstance(expr, BinOp):
            op = _JS_ACTION_OPS.get(expr.op, expr.op)
            return f"({self.expr(expr.left)} {op} {self.expr(expr.right)})"
        if isinstance(expr, ListLiteral):
            return "[" + ", ".join(self.expr(e) for e in expr.elements) + "]"
        if isinstance(expr, Call):
            if isinstance(expr.callee, Ident) and expr.callee.name in (
                "texto_seguro", "cartao_fonte", "html_cru",
            ) and expr.args:
                return self.expr(expr.args[0].value)
            return "undefined"
        return "undefined"

    def ident(self, name: str) -> str:
        if name == "resposta":
            return "resposta.data"
        if name in self.state_names:
            return f"store.get({json.dumps(name)})"
        if name == "estado":
            return "store.snapshot()"
        # variavel de contexto de loop (ex.: sessao, msg)
        return f"ctx[{json.dumps(name)}]"

    @staticmethod
    def _key(target: str) -> str:
        parts = target.split(".")
        if len(parts) >= 2 and parts[0] == "estado":
            return parts[1]
        if len(parts) == 1:
            return parts[0]
        return parts[-1]

    def stmts(self, stmts: List[Any]) -> List[str]:
        out: List[str] = []
        for st in stmts:
            if not isinstance(st, ActionStmt):
                continue  # statements normais sao apenas p/ typechecker
            if st.kind == "definir":
                key = self._key(st.target)
                out.append(f"store.apply({{{json.dumps(key)}: {self.expr(st.expr)}}});")
            elif st.kind == "anexar":
                key = self._key(st.target)
                out.append(
                    f"{{ const _arr = store.get({json.dumps(key)}); "
                    f"store.apply({{{json.dumps(key)}: (Array.isArray(_arr) ? _arr : []).concat([{self.expr(st.expr)}])}}); }}"
                )
            elif st.kind == "limpar":
                key = self._key(st.target)
                out.append(
                    f"store.apply({{{json.dumps(key)}: Array.isArray(store.get({json.dumps(key)})) ? [] : \"\"}});"
                )
            elif st.kind == "mesclar":
                out.append(
                    f"{{ const _m = {self.expr(st.expr)}; if (_m && typeof _m === \"object\") store.apply(_m); }}"
                )
            elif st.kind == "chamar":
                out.append(f'if (ACTIONS[{json.dumps(st.target)}]) await ACTIONS[{json.dumps(st.target)}](ctx);')
        return out


# ---------------------------------------------------------------------------
# Icones SVG inline (zero dependencias)
# ---------------------------------------------------------------------------
_ICON_PATHS: Dict[str, str] = {
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "globe": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18"/><path d="M12 3c2.5 2.7 4 5.8 4 9s-1.5 6.3-4 9c-2.5-2.7-4-5.8-4-9s1.5-6.3 4-9z"/>',
    "moon": '<path d="M21 12.8A8.5 8.5 0 1 1 11.2 3 6.5 6.5 0 0 0 21 12.8z"/>',
    "sun": '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
    "shield": '<path d="M12 3l7 3v5c0 4.5-2.9 7.8-7 10-4.1-2.2-7-5.5-7-10V6l7-3z"/>',
    "shield-check": '<path d="M12 3l7 3v5c0 4.5-2.9 7.8-7 10-4.1-2.2-7-5.5-7-10V6l7-3z"/><path d="M9 12l2.2 2.2L15.5 10"/>',
    "send": '<path d="M22 2L11 13"/><path d="M22 2l-7 20-4-9-9-4 20-7z"/>',
    "panel-right": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M15 4v16"/>',
    "panel-left": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M9 4v16"/>',
    "menu": '<path d="M4 6h16M4 12h16M4 18h16"/>',
    "sparkles": '<path d="M12 3l1.8 4.7L18.5 9.5l-4.7 1.8L12 16l-1.8-4.7L5.5 9.5l4.7-1.8L12 3z"/><path d="M19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8L19 15z"/>',
    "copy": '<rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h10"/>',
    "check": '<path d="M20 6L9 17l-5-5"/>',
    "code": '<path d="M8 6l-6 6 6 6M16 6l6 6-6 6"/>',
    "database": '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5"/><path d="M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
    "history": '<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/><path d="M12 7v5l3 2"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="M21 21l-4.35-4.35"/>',
    "alert": '<path d="M12 3l10 18H2L12 3z"/><path d="M12 9v5"/><circle cx="12" cy="17.5" r="0.8" fill="currentColor"/>',
    "chevron-down": '<path d="M6 9l6 6 6-6"/>',
    "chevron-right": '<path d="M9 6l6 6-6 6"/>',
    "user": '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 3.6-6 8-6s8 2 8 6"/>',
    "bolt": '<path d="M13 2L3 14h7l-1 8 10-12h-7l1-8z"/>',
    "terminal": '<path d="M4 17l6-5-6-5"/><path d="M12 19h8"/>',
    "book": '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/>',
    "x": '<path d="M18 6L6 18M6 6l12 12"/>',
    "trash": '<path d="M3 6h18"/><path d="M8 6V4h8v2"/><path d="M19 6l-1 14H6L5 6"/>',
    "edit": '<path d="M12 20h9"/><path d="M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4Z"/>',
    "pin": '<path d="M12 17v5"/><path d="M9 10.76V5a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v5.76l2 2.24v2H7v-2l2-2.24z"/>',
    "download": '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="M7 10l5 5 5-5"/><path d="M12 15V3"/>',
    "more": '<circle cx="5" cy="12" r="1.4" fill="currentColor"/><circle cx="12" cy="12" r="1.4" fill="currentColor"/><circle cx="19" cy="12" r="1.4" fill="currentColor"/>',
    "refresh": '<path d="M21 12a9 9 0 0 1-15.5 6.4L3 16"/><path d="M3 21v-5h5"/><path d="M3 12a9 9 0 0 1 15.5-6.4L21 8"/><path d="M21 3v5h-5"/>',
    "layers": '<path d="M12 2l10 5-10 5L2 7l10-5z"/><path d="M2 17l10 5 10-5"/><path d="M2 12l10 5 10-5"/>',
    "lock": '<rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>',
    "cpu": '<rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/><path d="M9 1v3M15 1v3M9 20v3M15 20v3M1 9h3M1 15h3M20 9h3M20 15h3"/>',
    "activity": '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
    "message": '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
    "sliders": '<path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3"/><path d="M1 14h6M9 8h6M17 16h6"/>',
    "eye": '<path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7S1 12 1 12z"/><circle cx="12" cy="12" r="3"/>',
    "eye-off": '<path d="M17.9 17.9A10.7 10.7 0 0 1 12 19C5 19 1 12 1 12a18.5 18.5 0 0 1 5.1-5.9"/><path d="M9.9 4.2A10.9 10.9 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.2 3.2"/><path d="M1 1l22 22"/>',
    "arrow-down": '<path d="M12 5v14M19 12l-7 7-7-7"/>',
    "arrow-right": '<path d="M5 12h14M12 5l7 7-7 7"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5"/><circle cx="12" cy="8" r="0.8" fill="currentColor"/>',
    "star": '<path d="M12 2l3.1 6.3 6.9 1-5 4.9 1.2 6.8L12 17.8 5.8 21l1.2-6.8-5-4.9 6.9-1L12 2z"/>',
    "sidebar": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M9 4v16"/><path d="M5.5 8h1.5M5.5 11h1.5"/>',
    "maximize": '<path d="M8 3H5a2 2 0 0 0-2 2v3M21 8V5a2 2 0 0 0-2-2h-3M3 16v3a2 2 0 0 0 2 2h3M16 21h3a2 2 0 0 0 2-2v-3"/>',
    "aria": (
        '<svg viewBox="0 0 32 32" width="100%" height="100%" fill="none" aria-hidden="true">'
        '<path d="M16 5.6l9.2 5.3v10.2L16 26.4l-9.2-5.3V10.9z" stroke="currentColor" stroke-width="1.7" opacity="0.85"/>'
        '<path d="M16 10.2l5.2 9.6h-2.5l-1-2.1h-3.4l-1 2.1h-2.5L16 10.2z" fill="currentColor"/>'
        '<circle cx="16" cy="18.4" r="1.2" fill="#0b1220"/>'
        '</svg>'
    ),
    # ---- ícones v0.5 (menu +, orquestrador de threads, Aria Duet e configurações) ----
    "file": '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/><path d="M8 13h8M8 17h6"/>',
    "image": '<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.5"/><path d="M21 15l-5-5L5 21"/>',
    "video": '<rect x="2" y="5" width="14" height="14" rx="2"/><path d="M16 10l6-3v10l-6-3z"/>',
    "music": '<path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/>',
    "github": '<path d="M9 19c-4.3 1.4-4.3-2.2-6-2.6M15 21v-3.4c0-1 .1-1.4-.5-2 2.8-.3 5.5-1.4 5.5-6a4.6 4.6 0 0 0-1.3-3.2 4.2 4.2 0 0 0-.1-3.2s-1.1-.3-3.5 1.3a12.3 12.3 0 0 0-6.2 0C6.5 3.9 5.4 4.2 5.4 4.2a4.2 4.2 0 0 0-.1 3.2A4.6 4.6 0 0 0 4 10.6c0 4.6 2.7 5.7 5.5 6-.6.6-.6 1.2-.5 2V21"/>',
    "folder": '<path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/>',
    "folder-open": '<path d="M2 19V5a2 2 0 0 1 2-2h5l2 3h8a2 2 0 0 1 2 2v2"/><path d="M2 19l3.5-8H22l-3.5 8z"/>',
    "settings": '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3h.1a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8v.1a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>',
    "git-branch": '<circle cx="6" cy="5" r="2.2"/><circle cx="6" cy="19" r="2.2"/><circle cx="18" cy="9" r="2.2"/><path d="M6 7.2v9.6M18 11.2c0 3-3 4-6.5 4H6"/>',
    "git-pr": '<circle cx="6" cy="5" r="2.2"/><circle cx="6" cy="19" r="2.2"/><circle cx="18" cy="19" r="2.2"/><path d="M6 7.2v9.6M18 16.8V9a3 3 0 0 0-3-3h-4"/><path d="M13 4l-2 2 2 2"/>',
    "git-merge": '<circle cx="6" cy="5" r="2.2"/><circle cx="6" cy="19" r="2.2"/><circle cx="18" cy="15" r="2.2"/><path d="M6 7.2v9.6M6 11c0 2.5 2 4 6 4h3.8"/>',
    "check-circle": '<circle cx="12" cy="12" r="9"/><path d="M8.5 12.2l2.4 2.4 4.6-4.8"/>',
    "circle": '<circle cx="12" cy="12" r="8.5"/>',
    "chevron-left": '<path d="M15 18l-6-6 6-6"/>',
    "external-link": '<path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/><path d="M15 3h6v6M10 14L21 3"/>',
    "command": '<path d="M9 6V5a3 3 0 1 0-3 3h12a3 3 0 1 0-3-3v14a3 3 0 1 0 3-3H6a3 3 0 1 0 3 3V6z"/>',
    "power": '<path d="M18.4 6.6a9 9 0 1 1-12.8 0"/><path d="M12 2v10"/>',
    "list-checks": '<path d="M10 6h11M10 12h11M10 18h11"/><path d="M3 6l1.5 1.5L7 5M3 12l1.5 1.5L7 11M3 18l1.5 1.5L7 17"/>',
    "flask": '<path d="M9 3h6M10 3v6L4.5 18a2 2 0 0 0 1.8 3h11.4a2 2 0 0 0 1.8-3L14 9V3"/><path d="M7.5 15h9"/>',
    "puzzle": '<path d="M19.4 13.5a2 2 0 1 1 0-3H21V6a1 1 0 0 0-1-1h-4.5v-.5a2 2 0 1 0-4 0V5H7a1 1 0 0 0-1 1v4.5h-.5a2 2 0 1 0 0 4H6V19a1 1 0 0 0 1 1h4.5v-.5a2 2 0 1 1 4 0V20H19a1 1 0 0 0 1-1v-5.5z"/>',
    "arrow-up": '<path d="M12 19V5M5 12l7-7 7 7"/>',
    "dot": '<circle cx="12" cy="12" r="3" fill="currentColor"/>',
    "palette": '<circle cx="12" cy="12" r="9"/><circle cx="8" cy="10" r="1" fill="currentColor"/><circle cx="12" cy="7.5" r="1" fill="currentColor"/><circle cx="16" cy="10" r="1" fill="currentColor"/><path d="M12 21a3 3 0 0 1 0-6h1.5a1.5 1.5 0 0 0 1-2.6 1.4 1.4 0 0 1 1-2.4H17"/>',
    "monitor": '<rect x="2" y="3" width="20" height="14" rx="2"/><path d="M8 21h8M12 17v4"/>',
    "keyboard": '<rect x="2" y="6" width="20" height="12" rx="2"/><path d="M6 10h.01M10 10h.01M14 10h.01M18 10h.01M7 14h10"/>',
}


def render_icon(name: str, extra_class: str = "", attrs: str = "") -> str:
    key = (name or "sparkles").strip().lower()
    if key == "aria":
        return (f'<span class="ax-icone ax-icone-aria {extra_class}"{attrs}>'
                f'{_ICON_PATHS["aria"]}</span>')
    body = _ICON_PATHS.get(key, _ICON_PATHS["sparkles"])
    return (f'<span class="ax-icone ax-icone-{html_escape(key)} {extra_class}"{attrs}>'
            f'<svg viewBox="0 0 24 24" width="100%" height="100%" fill="none" '
            f'stroke="currentColor" stroke-width="1.8" stroke-linecap="round" '
            f'stroke-linejoin="round" aria-hidden="true">{body}</svg></span>')


# ---------------------------------------------------------------------------
# Renderizador da arvore de visao -> HTML
# ---------------------------------------------------------------------------
class ViewRenderer:
    def __init__(self, portal: PortalDecl, state_names: Set[str]) -> None:
        self.portal = portal
        self.state_names = state_names

    def _deps_attr(self, deps: List[str]) -> str:
        return f' data-deps="{_attr_escape(",".join(deps))}"' if deps else ""

    def _class_list(self, el: ViewElement, default: str) -> str:
        classes = [default] if default else []
        for key in ("classe", "class"):
            lit = _literal_str(el.props.get(key))
            if lit:
                classes.append(lit)
        return " ".join(c for c in classes if c).strip()

    def _common_attrs(self, el: ViewElement, loop_vars: Set[str]) -> Tuple[List[str], bool]:
        """Atributos comuns; retorna (attrs, tem_conteudo_proprio)."""
        attrs: List[str] = []
        props = el.props
        id_lit = _literal_str(props.get("id"))
        if id_lit:
            attrs.append(f'id="{_attr_escape(id_lit)}"')
        if "visivel_se" in props:
            cond = props["visivel_se"]
            js = compile_view_expr(cond, self.state_names, loop_vars)
            deps = view_expr_deps(cond, self.state_names, loop_vars)
            attrs.append(f'data-show="{_attr_escape(js)}"')
            if deps:
                attrs.append(self._deps_attr(deps).strip())
        if "classe_se" in props:
            raw = _literal_str(props["classe_se"]) or ""
            if ":" in raw:
                cls_name, cond_src = raw.split(":", 1)
                deps = _tokenize_cond_deps(cond_src, self.state_names, loop_vars)
                attrs.append(f'data-class-when="{_attr_escape(cls_name.strip())}|{_attr_escape(cond_src.strip())}"')
                if deps:
                    attrs.append(self._deps_attr(deps).strip())
        for pname, expr in props.items():
            if pname.startswith("ao_"):
                name = None
                if isinstance(expr, ActionRef):
                    name = expr.name
                elif isinstance(expr, Ident):
                    name = expr.name
                if not name:
                    continue
                if pname == "ao_clicar":
                    attrs.append(f'data-action="{_attr_escape(name)}"')
                elif pname in ("ao_enviar", "ao_submeter"):
                    attrs.append(f'data-submit-action="{_attr_escape(name)}"')
                elif pname == "ao_focar":
                    attrs.append(f'data-focus-action="{_attr_escape(name)}"')
        if "modelo" in props:
            key = self._state_key(props["modelo"])
            if key:
                attrs.append(f'data-model="{_attr_escape(key)}"')
        if "estatistica" in props:
            lit = _literal_str(props["estatistica"])
            if lit:
                attrs.append(f'data-portal-stat="{_attr_escape(lit)}"')
        if "largura" in props:
            expr = props["largura"]
            js = compile_view_expr(expr, self.state_names, loop_vars)
            deps = view_expr_deps(expr, self.state_names, loop_vars)
            attrs.append(f'data-bind-width="{_attr_escape(js)}"')
            if deps:
                attrs.append(self._deps_attr(deps).strip())
        if "rolar_fim" in props and _literal_bool(props["rolar_fim"]):
            attrs.append('data-autoscroll="1"')
        if "placeholder" in props:
            lit = _literal_str(props["placeholder"])
            if lit is not None:
                attrs.append(f'placeholder="{_attr_escape(lit)}"')
        if "aria_rotulo" in props:
            lit = _literal_str(props["aria_rotulo"])
            if lit is not None:
                attrs.append(f'aria-label="{_attr_escape(lit)}"')
        if "dica" in props:
            lit = _literal_str(props["dica"])
            if lit is not None:
                attrs.append(f'title="{_attr_escape(lit)}"')
        elif "titulo" in props and el.tag not in ("cartao_fonte",):
            lit = _literal_str(props["titulo"])
            if lit is not None:
                attrs.append(f'title="{_attr_escape(lit)}"')
        if "autofoco" in props and _literal_bool(props["autofoco"]):
            attrs.append("autofocus")
        if "linhas" in props:
            lit = _eval_literal(props["linhas"])
            if lit is not _UNSET:
                attrs.append(f'rows="{_attr_escape(lit)}"')
        if "desabilitado" in props and _literal_bool(props["desabilitado"]):
            attrs.append("disabled")
        # v0.5: ganchos declarativos para o runtime JS do Studio (sem lógica de negócio)
        if "js" in props:
            lit = _literal_str(props["js"])
            if lit is not None:
                attrs.append(f'data-js="{_attr_escape(lit)}"')
        if "config" in props:
            lit = _literal_str(props["config"])
            if lit is not None:
                attrs.append(f'data-setting="{_attr_escape(lit)}"')
        return attrs, False

    @staticmethod
    def _state_key(expr: Optional[Expr]) -> Optional[str]:
        if isinstance(expr, Ident):
            return expr.name
        if isinstance(expr, Member) and isinstance(expr.obj, Ident) and expr.obj.name == "estado":
            return expr.name
        return None

    def _text_content(self, el: ViewElement, content: Optional[Expr],
                      loop_vars: Set[str]) -> Tuple[str, List[str], Optional[str], List[str]]:
        """Retorna (html_inicial, attrs_bind, js_expr_ou_None, deps)."""
        if content is None:
            return "", [], None, []
        inner = content
        if is_sanitized_call(content):
            s_inner = _sanitized_inner(content)
            if s_inner is not None:
                inner = s_inner
        lit = _eval_literal(inner)
        if lit is not _UNSET:
            return html_escape(lit), [], None, []
        js = compile_view_expr(inner, self.state_names, loop_vars)
        deps = view_expr_deps(inner, self.state_names, loop_vars)
        return "", [f'data-bind="{_attr_escape(js)}"'], js, deps

    def _children_html(self, el: ViewElement, loop_vars: Set[str]) -> str:
        return "".join(self.render(c, loop_vars) for c in el.children)

    def _content_expr(self, el: ViewElement) -> Optional[Expr]:
        if "conteudo" in el.props:
            return el.props["conteudo"]
        if el.pos_args:
            return el.pos_args[0]
        return None

    def render(self, el: ViewElement, loop_vars: Optional[Set[str]] = None) -> str:
        loop_vars = set(loop_vars or set())
        tag = el.tag
        if tag in ("coluna", "linha", "painel", "cartao"):
            html_tag = {"coluna": "div", "linha": "div", "painel": "section", "cartao": "div"}[tag]
            attrs, _ = self._common_attrs(el, loop_vars)
            attrs = [a for a in attrs if a]
            attrs.insert(0, f'class="{_attr_escape(self._class_list(el, "ax-" + tag))}"')
            inner = self._children_html(el, loop_vars)
            content = self._content_expr(el)
            if not inner and content is not None:
                init, battrs, _, deps = self._text_content(el, content, loop_vars)
                extra = " ".join(battrs + ([self._deps_attr(deps).strip()] if deps else []))
                inner = f'<span class="ax-texto" {extra}>{init}</span>' if extra else init
            return f"<{html_tag} {' '.join(attrs)}>{inner}</{html_tag}>"

        if tag in ("texto", "botao", "pilula"):
            html_tag = {"texto": "span", "botao": "button", "pilula": "span"}[tag]
            attrs, _ = self._common_attrs(el, loop_vars)
            attrs = [a for a in attrs if a]
            attrs.insert(0, f'class="{_attr_escape(self._class_list(el, "ax-" + tag))}"')
            if tag == "botao":
                attrs.append('type="button"')
            content = self._content_expr(el)
            inner = self._children_html(el, loop_vars)
            if content is not None and not inner:
                init, battrs, _, deps = self._text_content(el, content, loop_vars)
                attrs += battrs
                if deps:
                    attrs.append(self._deps_attr(deps).strip())
                inner = init
            return f"<{html_tag} {' '.join(attrs)}>{inner}</{html_tag}>"

        if tag == "texto_seguro":
            attrs, _ = self._common_attrs(el, loop_vars)
            attrs = [a for a in attrs if a]
            attrs.insert(0, f'class="{_attr_escape(self._class_list(el, "ax-texto-seguro"))}"')
            content = self._content_expr(el)
            init, battrs, _, deps = self._text_content(el, content, loop_vars)
            attrs += battrs
            if deps:
                attrs.append(self._deps_attr(deps).strip())
            inner = init if init else self._children_html(el, loop_vars)
            return f"<span {' '.join(attrs)}>{inner}</span>"

        if tag == "campo":
            attrs, _ = self._common_attrs(el, loop_vars)
            attrs = [a for a in attrs if a]
            attrs.insert(0, f'class="{_attr_escape(self._class_list(el, "ax-campo"))}"')
            is_textarea = bool(
                _literal_bool(el.props.get("multilinha"))
                or "linhas" in el.props
                or (_literal_str(el.props.get("tipo")) or "").lower() == "textarea"
            )
            if is_textarea:
                if not any(a.startswith("rows=") for a in attrs):
                    attrs.append('rows="1"')
                return f"<textarea {' '.join(attrs)}></textarea>"
            tipo = _literal_str(el.props.get("tipo")) or "text"
            if tipo not in ("text", "search", "password", "email", "number", "url", "range"):
                tipo = "text"
            attrs.append(f'type="{tipo}"')
            if tipo == "range":
                for prop_name, attr_name in (("minimo", "min"), ("maximo", "max"), ("passo", "step"),
                                             ("min", "min"), ("max", "max"), ("step", "step")):
                    if prop_name in el.props:
                        val = _eval_literal(el.props[prop_name])
                        if val is not _UNSET and not any(a.startswith(attr_name + "=") for a in attrs):
                            attrs.append(f'{attr_name}="{_attr_escape(val)}"')
            return f"<input {' '.join(attrs)}>"

        if tag == "lista":
            attrs, _ = self._common_attrs(el, loop_vars)
            attrs = [a for a in attrs if a]
            attrs.insert(0, f'class="{_attr_escape(self._class_list(el, "ax-lista"))}"')
            origem = el.props.get("origem")
            como = _name_literal(el.props.get("como")) or "item"
            js_origem = compile_view_expr(origem, self.state_names, loop_vars)
            deps = view_expr_deps(origem, self.state_names, loop_vars)
            child_vars = set(loop_vars)
            child_vars.add(como)
            children_html = "".join(self.render(c, child_vars) for c in el.children)
            tpl = (f'<template data-for="{_attr_escape(js_origem)}" data-como="{_attr_escape(como)}"'
                   f'{self._deps_attr(deps)}>{children_html}</template>')
            return f"<div {' '.join(attrs)}>{tpl}</div>"

        if tag == "codigo":
            attrs, _ = self._common_attrs(el, loop_vars)
            attrs = [a for a in attrs if a]
            wrapper_cls = self._class_list(el, "ax-codigo-wrap")
            copiar = _literal_bool(el.props.get("copiar"))
            content = self._content_expr(el)
            init, battrs, _, deps = self._text_content(el, content, loop_vars)
            code_attrs = " ".join(battrs + ([self._deps_attr(deps).strip()] if deps else []))
            copy_btn = ('<button type="button" class="ax-copy-btn" data-copy="1">Copiar</button>'
                        if copiar else "")
            if copiar:
                return (f'<div class="{_attr_escape(wrapper_cls)}" data-copyable="1" '
                        f'{" ".join(attrs)}>{copy_btn}<pre class="ax-codigo"><code {code_attrs}>{init}</code></pre></div>')
            return (f'<div class="{_attr_escape(wrapper_cls)}" {" ".join(attrs)}>'
                    f'<pre class="ax-codigo"><code {code_attrs}>{init}</code></pre></div>')

        if tag == "divisor":
            attrs, _ = self._common_attrs(el, loop_vars)
            attrs = [a for a in attrs if a]
            attrs.insert(0, f'class="{_attr_escape(self._class_list(el, "ax-divisor"))}"')
            return f"<hr {' '.join(attrs)}>"

        if tag == "icone":
            nome = _literal_str(el.props.get("nome")) or _literal_str(el.props.get("icone"))
            if nome is None and el.pos_args:
                nome = _literal_str(el.pos_args[0])
            extra = ""
            cls_lit = _literal_str(el.props.get("classe")) or _literal_str(el.props.get("class"))
            cls = self._class_list(el, "ax-icone-base")
            attrs, _ = self._common_attrs(el, loop_vars)
            attrs = [a for a in attrs if not a.startswith("class=")]
            # remove classe duplicada; render_icon monta class completa
            attr_str = (" " + " ".join(attrs)) if attrs else ""
            rendered = render_icon(nome or "sparkles", extra_class=cls.replace("ax-icone-base", "").strip(), attrs=attr_str)
            return rendered

        if tag == "markdown":
            attrs, _ = self._common_attrs(el, loop_vars)
            attrs = [a for a in attrs if a]
            attrs.insert(0, f'class="{_attr_escape(self._class_list(el, "ax-markdown"))}"')
            content = self._content_expr(el)
            js = compile_view_expr(content, self.state_names, loop_vars)
            deps = view_expr_deps(content, self.state_names, loop_vars)
            attrs.append(f'data-bind-markdown="{_attr_escape(js)}"')
            if deps:
                attrs.append(self._deps_attr(deps).strip())
            return f"<div {' '.join(attrs)}></div>"

        if tag == "detalhes":
            attrs, _ = self._common_attrs(el, loop_vars)
            attrs = [a for a in attrs if a]
            attrs.insert(0, f'class="{_attr_escape(self._class_list(el, "ax-detalhes"))}"')
            if _literal_bool(el.props.get("aberto")):
                attrs.append("open")
            resumo = el.props.get("resumo")
            if resumo is None:
                resumo_html = "Detalhes"
            else:
                init, battrs, _, deps = self._text_content(el, resumo, loop_vars)
                if battrs:
                    extra = " ".join(battrs + ([self._deps_attr(deps).strip()] if deps else []))
                    resumo_html = f"<span {extra}>{init}</span>"
                else:
                    resumo_html = init
            children = self._children_html(el, loop_vars)
            return (f"<details {' '.join(attrs)}><summary class=\"ax-detalhes-resumo\">"
                    f"{resumo_html}</summary><div class=\"ax-detalhes-corpo\">{children}</div></details>")

        if tag == "cartao_fonte":
            attrs, _ = self._common_attrs(el, loop_vars)
            attrs = [a for a in attrs if not a.startswith("class=")]
            attrs.insert(0, f'class="{_attr_escape(self._class_list(el, "ax-fonte"))}"')
            attrs.append('target="_blank"')
            attrs.append('rel="noopener noreferrer"')
            url_expr = el.props.get("url")
            if url_expr is None and len(el.pos_args) > 1:
                url_expr = el.pos_args[1]
            url_lit = _literal_str(url_expr)
            if url_expr is not None:
                js_url = compile_view_expr(url_expr, self.state_names, loop_vars)
                deps_url = view_expr_deps(url_expr, self.state_names, loop_vars)
                if url_lit is not None:
                    if url_lit.lower().startswith(("http://", "https://")):
                        attrs.append(f'href="{_attr_escape(url_lit)}"')
                else:
                    attrs.append(f'data-bind-href="{_attr_escape(js_url)}"')
                    if deps_url:
                        attrs.append(self._deps_attr(deps_url).strip())
            inner = self._children_html(el, loop_vars)
            if not inner:
                titulo = el.props.get("titulo")
                snippet = el.props.get("snippet")
                parts = []
                if titulo is not None:
                    init, battrs, _, deps = self._text_content(el, titulo, loop_vars)
                    extra = " ".join(battrs + ([self._deps_attr(deps).strip()] if deps else []))
                    parts.append(f'<span class="ax-fonte-titulo" {extra}>{init}</span>')
                if url_expr is not None:
                    if url_lit is not None:
                        parts.append(f'<span class="ax-fonte-dominio">{html_escape(url_lit)}</span>')
                    else:
                        js_url = compile_view_expr(url_expr, self.state_names, loop_vars)
                        deps_url = view_expr_deps(url_expr, self.state_names, loop_vars)
                        extra = f'data-bind-host="{_attr_escape(js_url)}"'
                        if deps_url:
                            extra += " " + self._deps_attr(deps_url).strip()
                        parts.append(f'<span class="ax-fonte-dominio" {extra}></span>')
                if snippet is not None:
                    init, battrs, _, deps = self._text_content(el, snippet, loop_vars)
                    extra = " ".join(battrs + ([self._deps_attr(deps).strip()] if deps else []))
                    parts.append(f'<span class="ax-fonte-snippet" {extra}>{init}</span>')
                parts.append('<span class="ax-fonte-badge">untrusted → sanitizado</span>')
                inner = "".join(parts)
            return f"<a {' '.join(attrs)}>{inner}</a>"

        if tag == "html_cru":
            attrs, _ = self._common_attrs(el, loop_vars)
            attrs = [a for a in attrs if a]
            attrs.insert(0, f'class="{_attr_escape(self._class_list(el, "ax-html-cru"))}"')
            content = self._content_expr(el)
            lit = _eval_literal(content)
            if lit is not _UNSET and not is_sanitized_call(content):
                return f"<div {' '.join(attrs)}>{'' if lit is None else str(lit)}</div>"
            js = compile_view_expr(content, self.state_names, loop_vars)
            deps = view_expr_deps(content, self.state_names, loop_vars)
            attrs.append(f'data-bind-html="{_attr_escape(js)}"')
            if deps:
                attrs.append(self._deps_attr(deps).strip())
            return f"<div {' '.join(attrs)}></div>"

        raise AxiaTypeError(f"elemento de visao nao suportado pelo compilador: {tag}", el)


# ---------------------------------------------------------------------------
# CSS / JS gerados
# ---------------------------------------------------------------------------
BASE_CSS = """
*, *::before, *::after { box-sizing: border-box; }
html, body { margin: 0; padding: 0; }
body { font-family: var(--fonte-sans, system-ui, sans-serif); background: var(--cor-fundo, #131417); color: var(--cor-texto, #ECEEF2); -webkit-font-smoothing: antialiased; }
button, input, textarea { font: inherit; color: inherit; }
[hidden] { display: none !important; }
.ax-icone { display: inline-flex; align-items: center; justify-content: center; width: 1.05em; height: 1.05em; flex: none; }
.ax-icone svg { width: 100%; height: 100%; display: block; }
.ax-divisor { border: 0; border-top: 1px solid var(--cor-borda, rgba(255,255,255,0.08)); margin: 0; }
.ax-lista { display: flex; flex-direction: column; }
.ax-fonte { display: flex; flex-direction: column; gap: 4px; text-decoration: none; color: inherit; }
.ax-markdown > :first-child { margin-top: 0; }
.ax-markdown > :last-child { margin-bottom: 0; }
"""

PORTAL_DELTA_JS = r'''/* portal_delta.js — micro-runtime Portal-DBSP (Δ==0 não re-renderiza). */
(function (global) {
  "use strict";
  function clone(v) {
    try { return v === undefined ? v : JSON.parse(JSON.stringify(v)); }
    catch (e) { return v; }
  }
  function same(a, b) {
    if (a === b) return true;
    try { return JSON.stringify(a) === JSON.stringify(b); } catch (e) { return false; }
  }
  class PortalDBSP {
    constructor(initial) {
      this.state = Object.assign({}, clone(initial || {}));
      this._subs = {};
      this.onApply = null;
      this.stats = {
        applied: 0, skipped: 0, renders: 0, skippedRenders: 0,
        domPatches: 0, domSkipped: 0
      };
      for (const k of Object.keys(this.state)) this._subs[k] = [];
    }
    get(key) { return this.state[key]; }
    snapshot() { return Object.assign({}, this.state); }
    subscribe(keys, fn) {
      const list = Array.isArray(keys) ? keys : [keys];
      for (const k of list) {
        if (!this._subs[k]) this._subs[k] = [];
        this._subs[k].push(fn);
      }
      let active = true;
      return () => {
        if (!active) return;
        active = false;
        for (const k of list) {
          const arr = this._subs[k] || [];
          const i = arr.indexOf(fn);
          if (i >= 0) arr.splice(i, 1);
        }
      };
    }
    apply(delta) {
      if (!delta || typeof delta !== "object") return { applied: 0, skipped: 0 };
      let applied = 0, skipped = 0;
      const calls = [];
      for (const key of Object.keys(delta)) {
        const next = delta[key];
        if (same(this.state[key], next)) {
          skipped += 1;
          this.stats.skipped += 1;
          this.stats.skippedRenders += 1;
          continue;
        }
        this.state[key] = clone(next);
        applied += 1;
        this.stats.applied += 1;
        this.stats.renders += 1;
        for (const fn of (this._subs[key] || []).slice()) {
          calls.push([fn, this.state[key], key]);
        }
      }
      for (const [fn, value, key] of calls) {
        try { fn(value, key); } catch (e) { /* isolamento por componente */ }
      }
      if ((applied || skipped) && typeof this.onApply === "function") {
        this.onApply({ applied, skipped });
      }
      return { applied, skipped };
    }
  }
  global.PortalDBSP = PortalDBSP;
})(typeof window !== "undefined" ? window : globalThis);
'''

PORTAL_JS_TEMPLATE = r'''/* portal.js — controlador gerado por __COMPILER__ (Portal-DBSP) */
(function () {
  "use strict";
  const INITIAL_STATE = __INITIAL_STATE__;
  const ACTIONS_META = __ACTIONS_META__;
  const store = new PortalDBSP(INITIAL_STATE);
  window.__portalStore = store;
  window.__portalRuntime = { domPatches: 0, domSkipped: 0 };
  const ATMOS_CONFIG = __ATMOS_CONFIG__;

  try {
    const busca = new URLSearchParams(window.location.search).get("tema");
    if (busca) store.apply({ tema: busca });
  } catch (e) {}

  function fullScope(scope) {
    return Object.assign({}, store.snapshot(), scope || {});
  }
  function evalIn(expr, scope) {
    if (!expr) return "";
    try {
      const keys = Object.keys(scope);
      const fn = new Function(...keys, "return (" + expr + ");");
      return fn(...keys.map((k) => scope[k]));
    } catch (e) { return ""; }
  }
  function depsOf(el) {
    const raw = el.getAttribute("data-deps") || "";
    return raw.split(",").map((s) => s.trim()).filter(Boolean);
  }
  function subscribeDeps(el, deps, fn) {
    if (!deps.length) return function () {};
    return store.subscribe(deps, fn);
  }
  function updateText(el, value) {
    const txt = value === null || value === undefined ? "" : String(value);
    if (el.textContent !== txt) {
      el.textContent = txt;
      window.__portalRuntime.domPatches += 1;
      store.stats.domPatches += 1;
    } else {
      window.__portalRuntime.domSkipped += 1;
      store.stats.domSkipped += 1;
    }
  }
  function safeUrl(u) {
    const s = String(u || "").trim();
    return /^https?:\/\//i.test(s) ? s : "";
  }
  function hostOf(u) {
    try { return new URL(String(u || "")).hostname.replace(/^www\./, ""); }
    catch (e) { return ""; }
  }
  function refreshStats() {
    document.querySelectorAll("[data-portal-stat]").forEach((el) => {
      const k = el.getAttribute("data-portal-stat");
      const v = k === "patches" ? store.stats.domPatches
        : k === "diffs" ? window.__portalRuntime.domPatches
        : store.stats[k];
      el.textContent = String(v === undefined ? 0 : v);
    });
  }
  store.onApply = function () { refreshStats(); };

  /* ------------------------------ Markdown seguro ------------------------------ */
  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }
  function inlineMd(s) {
    let t = esc(s);
    t = t.replace(/`([^`]+)`/g, (m, c) => '<code class="md-inline">' + c + "</code>");
    t = t.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    t = t.replace(/(^|[\s(])\*([^*\n]+)\*/g, "$1<em>$2</em>");
    t = t.replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g,
      (m, label, url) => '<a href="' + url + '" target="_blank" rel="noopener noreferrer">' + label + "</a>");
    return t;
  }
  function sanitizeLegacySources(src) {
    let s = String(src == null ? "" : src);
    // remove bloco legado "Fontes web consultadas" e listas de fontes duplicadas
    s = s.replace(/\n{0,2}\*\*Fontes web consultadas[\s\S]*$/i, "");
    s = s.replace(/\n{0,2}Fontes web consultadas[\s\S]*$/i, "");
    const seen = new Set();
    const out = [];
    for (const ln of s.split("\n")) {
      const trimmed = ln.trim();
      const isSrc = /^\[\d+\]\s+.*\]\(https?:\/\//i.test(trimmed) || /^\[\d+\]\s+https?:\/\//i.test(trimmed);
      if (isSrc) {
        const key = trimmed.replace(/^\[\d+\]\s*/, "").replace(/\s+/g, " ").toLowerCase();
        if (seen.has(key)) continue;
        seen.add(key);
      }
      out.push(ln);
    }
    return out.join("\n");
  }
  function highlightCode(raw, lang) {
    const l = String(lang || "").toLowerCase().trim();
    const kw = {
      ax: /\b(fn|let|mut|se|senao|para|em|retorne|importar|portal|tema|estado_ui|visao|acao|executar|ao_sucesso|ao_erro|verdadeiro|falso|afirmar|relatorio|enquanto)\b/g,
      py: /\b(def|class|return|if|elif|else|for|while|in|import|from|as|with|try|except|finally|lambda|True|False|None|and|or|not|async|await|yield|pass|raise)\b/g,
      c: /\b(int|void|char|float|double|long|short|unsigned|signed|const|static|if|else|for|while|return|struct|typedef|sizeof|uint8_t|uint16_t|uint32_t|uint64_t|int32_t|int64_t|__m256i|__m128i)\b/g,
      js: /\b(const|let|var|function|return|if|else|for|while|new|class|async|await|try|catch|finally|throw|typeof|instanceof|true|false|null|undefined|import|export|from)\b/g,
      json: /\b(true|false|null)\b/g,
      sh: /\b(if|then|else|fi|for|do|done|while|echo|export|cd|python|pip|git|aria|axia|powershell|pwsh)\b/g,
    };
    const pat = kw[l] || kw.ax;
    let h = esc(raw);
    const store = [];
    const stash = (cls, txt) => { const i = store.push('<span class="hl-' + cls + '">' + txt + "</span>") - 1; return "\u0000" + i + "\u0000"; };
    h = h.replace(/(&quot;|&#39;|`)([\s\S]*?)\1/g, (m) => stash("str", m));
    h = h.replace(/(#|\/\/)[^\n]*/g, (m) => stash("com", m));
    h = h.replace(/\b\d+(?:\.\d+)?\b/g, (m) => stash("num", m));
    h = h.replace(pat, (m) => stash("kw", m));
    h = h.replace(/\u0000(\d+)\u0000/g, (m, i) => store[Number(i)] || "");
    return h;
  }
  function renderMarkdown(src) {
    src = sanitizeLegacySources(src);
    const lines = String(src == null ? "" : src).replace(/\r/g, "").split("\n");
    const out = [];
    let i = 0;
    let m;
    while (i < lines.length) {
      const line = lines[i];
      if (/^```/.test(line)) {
        const langRaw = (line.slice(3).trim() || "texto").toLowerCase();
        const lang = esc(langRaw);
        const buf = [];
        i += 1;
        while (i < lines.length && !/^```/.test(lines[i])) { buf.push(lines[i]); i += 1; }
        i += 1;
        const codeText = buf.join("\n");
        const isArtifact = codeText.length >= 40 && /^(ax|axia|py|python|c|cpp|js|javascript|ts|typescript|html|svg|json|md|markdown|bash|sh|powershell|css)$/.test(langRaw);
        const artBtn = isArtifact ? '<button type="button" class="md-artifact" data-artifact-open="1">Abrir como Artifact</button>' : "";
        out.push('<div class="md-code' + (isArtifact ? " is-artifact" : "") + '" data-lang="' + lang + '"><div class="md-code-bar"><span class="md-code-lang">' + lang +
          '</span><span class="md-code-actions">' + artBtn + '<button type="button" class="md-copy" data-copy="1">Copiar</button></span></div><pre><code class="hl hl-' +
          lang + '">' + highlightCode(codeText, langRaw) + "</code></pre></div>");
        continue;
      }
      if ((m = line.match(/^(#{1,4})\s+(.*)$/))) {
        const lvl = m[1].length;
        out.push("<h" + lvl + ">" + inlineMd(m[2]) + "</h" + lvl + ">");
        i += 1; continue;
      }
      if (/^\s*(---|\*\*\*)\s*$/.test(line)) { out.push("<hr>"); i += 1; continue; }
      if (/^\s*[-*]\s+/.test(line)) {
        const items = [];
        while (i < lines.length && /^\s*[-*]\s+/.test(lines[i])) {
          items.push("<li>" + inlineMd(lines[i].replace(/^\s*[-*]\s+/, "")) + "</li>");
          i += 1;
        }
        out.push("<ul>" + items.join("") + "</ul>"); continue;
      }
      if (/^\s*\d+\.\s+/.test(line)) {
        const items = [];
        while (i < lines.length && /^\s*\d+\.\s+/.test(lines[i])) {
          items.push("<li>" + inlineMd(lines[i].replace(/^\s*\d+\.\s+/, "")) + "</li>");
          i += 1;
        }
        out.push("<ol>" + items.join("") + "</ol>"); continue;
      }
      if (/^\s*\|.+\|\s*$/.test(line) && i + 1 < lines.length && /^\s*\|?[\s:\-|]+\|?\s*$/.test(lines[i + 1])) {
        const parseRow = (r) => r.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map((c) => c.trim());
        const head = parseRow(line);
        i += 2;
        const rows = [];
        while (i < lines.length && /^\s*\|.+\|\s*$/.test(lines[i])) { rows.push(parseRow(lines[i])); i += 1; }
        out.push('<div class="md-table-wrap"><table><thead><tr>' +
          head.map((h) => "<th>" + inlineMd(h) + "</th>").join("") + "</tr></thead><tbody>" +
          rows.map((r) => "<tr>" + r.map((c) => "<td>" + inlineMd(c) + "</td>").join("") + "</tr>").join("") +
          "</tbody></table></div>");
        continue;
      }
      if (/^\s*>\s?/.test(line)) {
        const buf = [];
        while (i < lines.length && /^\s*>\s?/.test(lines[i])) {
          buf.push(inlineMd(lines[i].replace(/^\s*>\s?/, "")));
          i += 1;
        }
        out.push("<blockquote>" + buf.join("<br>") + "</blockquote>"); continue;
      }
      if (!line.trim()) { i += 1; continue; }
      const buf = [line];
      i += 1;
      while (i < lines.length && lines[i].trim() &&
             !/^(#{1,4}\s|```|\s*[-*]\s+|\s*\d+\.\s+|\s*>\s?|\s*\|)/.test(lines[i])) {
        buf.push(lines[i]); i += 1;
      }
      out.push("<p>" + buf.map(inlineMd).join("<br>") + "</p>");
    }
    return out.join("\n");
  }

  /* ------------------------------ hidratação ------------------------------ */
  function pinAutoScroll(sc, force) {
    if (!sc) return;
    if (force !== false) sc.__autoPinned = true;
    const pin = () => {
      if (sc.__autoPinned !== false) sc.scrollTop = sc.scrollHeight;
    };
    pin();
    if (typeof requestAnimationFrame === "function") {
      requestAnimationFrame(() => { pin(); requestAnimationFrame(pin); });
    }
    if (typeof setTimeout === "function") setTimeout(pin, 80);
  }
  function setupAutoScroll(root) {
    const nodes = [];
    if (root && root.matches && root.matches("[data-autoscroll]")) nodes.push(root);
    if (root && root.querySelectorAll) {
      root.querySelectorAll("[data-autoscroll]").forEach((n) => nodes.push(n));
    }
    nodes.forEach((sc) => {
      if (sc.__autoScrollReady) return;
      sc.__autoScrollReady = true;
      sc.__autoPinned = true;
      sc.addEventListener("scroll", () => {
        const nearBottom = (sc.scrollHeight - sc.scrollTop - sc.clientHeight) < 48;
        sc.__autoPinned = nearBottom;
      }, { passive: true });
      if (typeof ResizeObserver === "function") {
        const ro = new ResizeObserver(() => {
          if (sc.__autoPinned) sc.scrollTop = sc.scrollHeight;
        });
        Array.from(sc.children).forEach((ch) => ro.observe(ch));
        sc.__autoScrollRO = ro;
      }
    });
  }
  function autoResize(el) {
    if (!el || el.tagName !== "TEXTAREA") return;
    el.style.height = "auto";
    el.style.height = Math.min(el.scrollHeight, 220) + "px";
  }
  function hydrateNode(el, scope, unsubs) {
    if (!el || el.nodeType !== 1) return;
    if (el.tagName === "TEMPLATE") return;
    el.__scopeObj = scope;
    const q = (name) => el.getAttribute(name);
    const bind = q("data-bind");
    if (bind !== null) {
      const deps = depsOf(el);
      const update = () => updateText(el, evalIn(bind, fullScope(scope)));
      if (deps.length) unsubs.push(store.subscribe(deps, update));
      update();
    }
    const md = q("data-bind-markdown");
    if (md !== null) {
      const deps = depsOf(el);
      let last = null;
      const update = () => {
        const value = String(evalIn(md, fullScope(scope)) || "");
        if (value === last) { store.stats.domSkipped += 1; return; }
        last = value;
        el.innerHTML = renderMarkdown(value);
        store.stats.domPatches += 1;
      };
      if (deps.length) unsubs.push(store.subscribe(deps, update));
      update();
    }
    const href = q("data-bind-href");
    if (href !== null) {
      const deps = depsOf(el);
      const update = () => {
        const safe = safeUrl(evalIn(href, fullScope(scope)));
        if (safe) el.setAttribute("href", safe); else el.removeAttribute("href");
      };
      if (deps.length) unsubs.push(store.subscribe(deps, update));
      update();
    }
    const host = q("data-bind-host");
    if (host !== null) {
      const deps = depsOf(el);
      const update = () => updateText(el, hostOf(evalIn(host, fullScope(scope))));
      if (deps.length) unsubs.push(store.subscribe(deps, update));
      update();
    }
    const raw = q("data-bind-html");
    if (raw !== null) {
      const deps = depsOf(el);
      const update = () => { el.innerHTML = String(evalIn(raw, fullScope(scope)) || ""); };
      if (deps.length) unsubs.push(store.subscribe(deps, update));
      update();
    }
    const show = q("data-show");
    if (show !== null) {
      const deps = depsOf(el);
      const update = () => { el.style.display = evalIn(show, fullScope(scope)) ? "" : "none"; };
      if (deps.length) unsubs.push(store.subscribe(deps, update));
      update();
    }
    const cw = q("data-class-when");
    if (cw !== null) {
      const idx = cw.indexOf("|");
      const cls = idx >= 0 ? cw.slice(0, idx) : cw;
      const cond = idx >= 0 ? cw.slice(idx + 1) : "false";
      const deps = depsOf(el);
      const update = () => { el.classList.toggle(cls, !!evalIn(cond, fullScope(scope))); };
      if (deps.length) unsubs.push(store.subscribe(deps, update));
      update();
    }
    const model = q("data-model");
    if (model !== null) {
      const cur = store.get(model);
      if (el.value !== (cur == null ? "" : String(cur))) el.value = cur == null ? "" : String(cur);
      unsubs.push(store.subscribe([model], (v) => {
        const txt = v == null ? "" : String(v);
        if (el.value !== txt) { el.value = txt; autoResize(el); }
      }));
      autoResize(el);
    }
    const width = q("data-bind-width");
    if (width !== null) {
      const deps = depsOf(el);
      const update = () => {
        const v = Number(evalIn(width, fullScope(scope)));
        el.style.width = (isFinite(v) ? Math.max(0, Math.min(100, v)) : 0) + "%";
      };
      if (deps.length) unsubs.push(store.subscribe(deps, update));
      update();
    }
    const stat = q("data-portal-stat");
    if (stat !== null) refreshStats();
  }

  function hydrateTree(root, scope, unsubs) {
    unsubs = unsubs || [];
    function visit(el) {
      if (!el || el.nodeType !== 1) return;
      if (el.tagName === "TEMPLATE" && el.hasAttribute("data-for")) {
        initList(el, scope, unsubs);
        return;
      }
      hydrateNode(el, scope, unsubs);
      for (const child of Array.from(el.children)) visit(child);
    }
    if (root.nodeType === 1) {
      if (root.tagName === "TEMPLATE" && root.hasAttribute("data-for")) {
        initList(root, scope, unsubs); return;
      }
      hydrateNode(root, scope, unsubs);
    }
    for (const child of Array.from(root.children || [])) visit(child);
  }

  function initList(tpl, scope, parentUnsubs) {
    const container = tpl.parentElement;
    const expr = tpl.getAttribute("data-for");
    const como = tpl.getAttribute("data-como") || "item";
    const deps = depsOf(tpl);
    let itemUnsubs = [];
    const render = () => {
      itemUnsubs.forEach((fn) => { try { fn(); } catch (e) {} });
      itemUnsubs = [];
      Array.from(container.children).forEach((n) => {
        if (n !== tpl && n.hasAttribute("data-item-node")) n.remove();
      });
      const arr = evalIn(expr, fullScope(scope));
      const list = Array.isArray(arr) ? arr : [];
      const prevKeys = container.__axKeys || new Set();
      const nextKeys = new Set();
      list.forEach((item, idx) => {
        const key = (item && item.id !== undefined && item.id !== null) ? String(item.id) : ("idx:" + String(idx));
        nextKeys.add(key);
        const isNew = !prevKeys.has(key);
        const frag = tpl.content.cloneNode(true);
        const itemScope = Object.assign({}, scope, { [como]: item, __idx: idx });
        Array.from(frag.children).forEach((node) => {
          node.setAttribute("data-item-node", "1");
          node.setAttribute("data-item-key", key);
          if (isNew) node.classList.add("is-new");
          node.__loopScope = { [como]: item };
        });
        hydrateTree(frag, itemScope, itemUnsubs);
        container.appendChild(frag);
      });
      container.__axKeys = nextKeys;
      if (container.querySelector(".is-new")) {
        setTimeout(() => { container.querySelectorAll(".is-new").forEach((n) => n.classList.remove("is-new")); }, 320);
      }
      store.stats.renders += 1;
      const sc = container.closest("[data-autoscroll]");
      if (sc) pinAutoScroll(sc, true);
    };
    if (deps.length) parentUnsubs.push(store.subscribe(deps, render));
    render();
  }

  /* ------------------------------ ações geradas ------------------------------ */
  async function api(method, route, body) {
    const opts = { method: method || "GET", headers: {} };
    if (opts.method !== "GET" && body !== undefined) {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(body);
    }
    try {
      const r = await fetch(route, opts);
      let data = {};
      try { data = await r.json(); } catch (e) {}
      return { ok: r.ok, status: r.status, data: data || {} };
    } catch (e) {
      return { ok: false, status: 0, data: {}, error: String(e) };
    }
  }
  function startProgressPolling() {
    let stopped = false;
    const tick = async () => {
      if (stopped) return;
      try {
        const r = await api("GET", "/api/progress");
        if (r && r.ok && r.data && r.data.etapa) {
          store.apply({ progresso_etapa: String(r.data.etapa), progresso_detalhe: String(r.data.detalhe || "") });
        }
      } catch (e) {}
    };
    tick();
    const id = setInterval(tick, 160);
    return () => { stopped = true; clearInterval(id); };
  }
  __ACTIONS_JS__

  async function runAction(name, ctx) {
    const fn = ACTIONS[name];
    if (!fn) return;
    const meta = ACTIONS_META[name] || {};
    if (meta.ocupado) store.apply({ [meta.ocupado]: true });
    try { await fn(ctx || {}); }
    catch (e) { console.error("acao " + name + " falhou", e); }
    finally {
      if (meta.ocupado) store.apply({ [meta.ocupado]: false });
      refreshStats();
    }
  }

  /* ------------------------------ eventos globais ------------------------------ */
  function fallbackCopy(text) {
    try {
      const ta = document.createElement("textarea");
      ta.value = text; ta.style.position = "fixed"; ta.style.opacity = "0";
      document.body.appendChild(ta); ta.select();
      document.execCommand("copy"); document.body.removeChild(ta);
    } catch (e) {}
  }
  document.addEventListener("click", (ev) => {
    const cp = ev.target.closest ? ev.target.closest("[data-copy]") : null;
    if (cp) {
      const box = cp.closest("[data-copyable]") || cp.closest(".md-code") || cp.parentElement;
      const code = box ? box.querySelector("code") : null;
      const text = code ? code.textContent : "";
      const old = cp.textContent;
      const done = () => { cp.textContent = "Copiado!"; setTimeout(() => { cp.textContent = old || "Copiar"; }, 1100); };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(done).catch(() => { fallbackCopy(text); done(); });
      } else { fallbackCopy(text); done(); }
      ev.preventDefault();
      return;
    }
    const ca = ev.target.closest ? ev.target.closest(".copy-answer") : null;
    if (ca) {
      const bodyEl = ca.closest(".aria-body") || ca.closest(".msg-row") || document;
      const mdEl = bodyEl.querySelector(".aria-resposta");
      const text = mdEl ? (mdEl.innerText || mdEl.textContent || "") : "";
      const old = ca.textContent;
      const iconMode = !!ca.querySelector(".ax-icone");
      const done = () => {
        if (iconMode) { ca.classList.add("is-ok"); setTimeout(() => { ca.classList.remove("is-ok"); }, 1100); }
        else { ca.textContent = "Copiado!"; setTimeout(() => { ca.textContent = old || "Copiar"; }, 1100); }
      };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(done).catch(() => { fallbackCopy(text); done(); });
      } else { fallbackCopy(text); done(); }
      ev.preventDefault();
      return;
    }
    const el = ev.target.closest ? ev.target.closest("[data-action]") : null;
    if (el) {
      ev.preventDefault();
      runAction(el.getAttribute("data-action"), el.__scopeObj || {});
    }
  });
  document.addEventListener("input", (ev) => {
    const el = ev.target.closest ? ev.target.closest("[data-model]") : null;
    if (!el) return;
    const key = el.getAttribute("data-model");
    store.apply({ [key]: el.value });
    autoResize(el);
  });
  document.addEventListener("keydown", (ev) => {
    const el = ev.target.closest ? ev.target.closest("[data-submit-action]") : null;
    if (!el) return;
    if (ev.key === "Enter" && !ev.shiftKey) {
      ev.preventDefault();
      runAction(el.getAttribute("data-submit-action"), el.__scopeObj || {});
    }
  });
  document.addEventListener("focusin", (ev) => {
    const el = ev.target.closest ? ev.target.closest("[data-focus-action]") : null;
    if (el) runAction(el.getAttribute("data-focus-action"), el.__scopeObj || {});
  });


  /* ---------------------- Aria Studio plataforma: streaming stop, ações, artifacts, palette, anexos ---------------------- */
  window.__ariaAbort = null;
  window.__stopStreaming = function () {
    try { if (window.__ariaAbort) window.__ariaAbort.abort(); } catch (e) {}
  };
  function downloadText(filename, text, mime) {
    try {
      const blob = new Blob([text], { type: mime || "text/plain;charset=utf-8" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = filename || "download.txt";
      document.body.appendChild(a);
      a.click();
      setTimeout(() => { try { URL.revokeObjectURL(a.href); a.remove(); } catch (e) {} }, 400);
    } catch (e) {}
  }
  function cleanSourceChips(root) {
    (root || document).querySelectorAll(".sources").forEach((box) => {
      const seen = new Set();
      let kept = 0;
      Array.from(box.querySelectorAll(".ax-fonte")).forEach((a) => {
        const href = (a.getAttribute("href") || "").trim();
        const title = ((a.querySelector(".ax-fonte-titulo") || {}).textContent || "").trim().toLowerCase();
        const key = href || title;
        if (!key || seen.has(key) || kept >= 4) { a.style.display = "none"; return; }
        seen.add(key); kept += 1;
        a.classList.add("source-chip");
      });
    });
  }
  function setupStudioMechanics(store) {
    if (window.__studioMechanicsReady) return;
    window.__studioMechanicsReady = true;
    const ACCEPT_ANEXOS = ".ax,.py,.c,.md,.txt,.json,.csv,.pdf,image/*";
    window.__ariaAcceptAnexos = ACCEPT_ANEXOS;

    // fontes compactas: dedup + limite 4 também em mensagens antigas
    setTimeout(() => cleanSourceChips(document), 60);
    try { store.subscribe(["mensagens"], () => setTimeout(() => cleanSourceChips(document), 30)); } catch (e) {}

    // artifact panel: alterna layout dividido e renderiza preview seguro
    function renderArtifact() {
      const aberto = !!store.get("artifact_aberto");
      document.body.classList.toggle("artifact-open", aberto);
      const lang = String(store.get("artifact_linguagem") || "texto").toLowerCase();
      const code = String(store.get("artifact_codigo") || "");
      const codeEl = document.querySelector(".artifact-code code");
      const lines = document.getElementById("artifact-lines");
      if (codeEl) codeEl.innerHTML = highlightCode(code, lang);
      if (lines) lines.textContent = code.split("\n").map((_, i) => String(i + 1)).join("\n");
      const host = document.getElementById("artifact-preview");
      if (host) {
        const aba = String(store.get("artifact_aba") || "codigo");
        if (aba !== "preview") { host.innerHTML = ""; return; }
        host.innerHTML = "";
        if (lang === "html" || lang === "htm" || lang === "svg") {
          const ifr = document.createElement("iframe");
          ifr.setAttribute("sandbox", "");
          ifr.className = "artifact-iframe";
          ifr.srcdoc = lang === "svg" ? '<!doctype html><html><body style="margin:0;background:#0b111c;display:flex;align-items:center;justify-content:center;height:100vh">' + code + "</body></html>" : code;
          host.appendChild(ifr);
        } else if (lang === "md" || lang === "markdown") {
          const d = document.createElement("div"); d.className = "ax-markdown artifact-md"; d.innerHTML = renderMarkdown(code); host.appendChild(d);
        } else if (lang === "json") {
          const pre2 = document.createElement("pre"); pre2.className = "artifact-json"; pre2.innerHTML = highlightCode(code, "json"); host.appendChild(pre2);
        } else if (lang === "csv") {
          const rows = code.split(/\r?\n/).filter(Boolean).map((r) => r.split(","));
          const tbl = document.createElement("table"); tbl.className = "md-table";
          rows.forEach((cells, ri) => { const tr = document.createElement("tr"); cells.forEach((c) => { const td = document.createElement(ri === 0 ? "th" : "td"); td.textContent = c.trim(); tr.appendChild(td); }); tbl.appendChild(tr); });
          host.appendChild(tbl);
        } else {
          const pre2 = document.createElement("pre"); pre2.className = "artifact-json"; pre2.innerHTML = highlightCode(code, lang); host.appendChild(pre2);
        }
      }
    }
    ["artifact_aberto", "artifact_codigo", "artifact_linguagem", "artifact_aba"].forEach((k) => {
      try { store.subscribe([k], renderArtifact); } catch (e) {}
    });
    renderArtifact();

    function openArtifact(title, lang, code) {
      store.apply({ artifact_aberto: true, artifact_titulo: title || "Artifact", artifact_linguagem: lang || "texto", artifact_codigo: code || "", artifact_aba: "codigo", artifact_saida: "" });
    }
    window.__openArtifact = openArtifact;

    // input file escondido para anexos (+ e drag/drop)
    let fileInput = document.getElementById("aria-file-input");
    if (!fileInput) {
      fileInput = document.createElement("input");
      fileInput.type = "file"; fileInput.id = "aria-file-input"; fileInput.multiple = true;
      fileInput.accept = ACCEPT_ANEXOS; fileInput.style.display = "none";
      document.body.appendChild(fileInput);
    }
    fileInput.addEventListener("change", () => { handleFiles(fileInput.files); fileInput.value = ""; });
    function handleFiles(files) {
      Array.from(files || []).forEach((f) => {
        const isImg = String(f.type || "").indexOf("image/") === 0;
        const isPdf = f.name.toLowerCase().endsWith(".pdf") || f.type === "application/pdf";
        const reader = new FileReader();
        reader.onload = async () => {
          let conteudo = "";
          if (isImg || isPdf) conteudo = String(reader.result || "");
          else conteudo = String(reader.result || "").slice(0, 600000);
          const r = await api("POST", "/api/attach", { nome: f.name, tipo: f.type || "application/octet-stream", tamanho: f.size, conteudo: conteudo, binario: isImg || isPdf });
          if (r && r.ok && r.data && r.data.ui) store.apply(r.data.ui);
        };
        if (isImg || isPdf) reader.readAsDataURL(f); else reader.readAsText(f);
      });
    }
    window.addEventListener("dragover", (ev) => { ev.preventDefault(); document.body.classList.add("dragging-files"); });
    window.addEventListener("dragleave", (ev) => { if (!ev.relatedTarget) document.body.classList.remove("dragging-files"); });
    window.addEventListener("drop", (ev) => {
      ev.preventDefault(); document.body.classList.remove("dragging-files");
      if (ev.dataTransfer && ev.dataTransfer.files && ev.dataTransfer.files.length) handleFiles(ev.dataTransfer.files);
    });

    // paleta Ctrl+K: busca incremental
    let palTimer = null;
    try {
      store.subscribe(["paleta_busca"], (v) => {
        if (!store.get("paleta_aberta")) return;
        clearTimeout(palTimer);
        palTimer = setTimeout(() => {
          const fn = ACTIONS["carregar_paleta"];
          if (fn) Promise.resolve(fn({})).catch(() => {});
        }, 120);
      });
    } catch (e) {}
    function openPalette() {
      store.apply({ paleta_aberta: true });
      setTimeout(() => {
        const inp = document.querySelector(".palette-input");
        if (inp) { inp.focus(); if (inp.select) inp.select(); }
        const fn = ACTIONS["carregar_paleta"];
        if (fn) Promise.resolve(fn({})).catch(() => {});
      }, 30);
    }
    function closePalette() { store.apply({ paleta_aberta: false }); }
    window.__openPalette = openPalette;

    // atalhos globais + duplo clique na topbar + Esc
    document.addEventListener("keydown", (ev) => {
      const key = String(ev.key || "").toLowerCase();
      if ((ev.ctrlKey || ev.metaKey) && key === "k") { ev.preventDefault(); openPalette(); return; }
      if ((ev.ctrlKey || ev.metaKey) && key === "n") { ev.preventDefault(); runAction("nova_conversa", {}); return; }
      if ((ev.ctrlKey || ev.metaKey) && key === "b") { ev.preventDefault(); runAction("alternar_sidebar", {}); return; }
      if (key === "escape") {
        if (window.__ariaAbort) { try { window.__stopStreaming(); } catch (e) {} ev.preventDefault(); return; }
        if (store.get("paleta_aberta")) { closePalette(); return; }
        if (store.get("sessao_menu_aberta")) { store.apply({ sessao_menu_aberta: false }); ev.preventDefault(); return; }
        if (store.get("update_modal_aberto")) { store.apply({ update_modal_aberto: false }); ev.preventDefault(); return; }
        if (store.get("artifact_aberto")) { store.apply({ artifact_aberto: false }); return; }
        if (store.get("editando_ativo")) { store.apply({ editando_ativo: false }); return; }
        if (store.get("autocomplete_aberto")) { store.apply({ autocomplete_aberto: false }); return; }
      }
    });
    const bar = document.querySelector(".topbar.window-bar");
    if (bar) bar.addEventListener("dblclick", (ev) => {
      if (ev.target && ev.target.closest && ev.target.closest("button, .pill, .kbd-pill, .win-controls")) return;
      if (window.janela && window.janela.alternar_maximizar) window.janela.alternar_maximizar();
    });

    // clique global: ações ricas em mensagens, artifacts, sessões, paleta e autocomplete
    document.addEventListener("click", async (ev) => {
      const t = ev.target;
      if (!t || !t.closest) return;
      const stopBtn = t.closest("#btn-parar, .stop-btn");
      if (stopBtn) { ev.preventDefault(); window.__stopStreaming(); return; }
      const fileBtn = t.closest("#btn-anexar");
      if (fileBtn) { ev.preventDefault(); fileInput.click(); return; }
      const popOpenNow = !!store.get("sessao_menu_aberta");
      const menuBtn = t.closest(".session-menu-btn");
      if (menuBtn) {
        const wrap = menuBtn.closest(".session-wrap");
        const sid = wrap ? ((wrap.querySelector(".session-id") || {}).textContent || "").trim() : "";
        const tit = wrap ? ((wrap.querySelector(".session-title") || {}).textContent || "").trim() : "";
        store.apply({ sessao_menu_aberta: true, sessao_menu_id: sid, sessao_menu_titulo: tit || "Conversa" });
        const r = menuBtn.getBoundingClientRect();
        setTimeout(() => {
          const pop = document.querySelector(".session-popover");
          if (pop) {
            const w = pop.offsetWidth || 220, h = pop.offsetHeight || 220;
            const left = Math.max(8, Math.min(r.left, window.innerWidth - w - 8));
            const top = Math.max(48, Math.min(r.bottom + 6, window.innerHeight - h - 8));
            pop.style.left = left + "px"; pop.style.top = top + "px";
          }
        }, 20);
        ev.preventDefault(); return;
      }
      if (popOpenNow && !t.closest(".session-popover")) { store.apply({ sessao_menu_aberta: false }); }
      const copyUser = t.closest(".copy-user-msg");
      if (copyUser) {
        const row = copyUser.closest(".msg-row"); const md = row ? row.querySelector(".ax-markdown") : null;
        const txt = md ? (md.innerText || md.textContent || "") : "";
        if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(txt).catch(() => fallbackCopy(txt)); else fallbackCopy(txt);
        if (copyUser.querySelector(".ax-icone")) { copyUser.classList.add("is-ok"); setTimeout(() => copyUser.classList.remove("is-ok"), 1000); }
        else { copyUser.textContent = "Copiado!"; setTimeout(() => { copyUser.textContent = "Copiar"; }, 1000); }
        ev.preventDefault(); return;
      }
      const editBtn = t.closest(".edit-msg-btn");
      if (editBtn) {
        const row = editBtn.closest(".msg-row"); const rows = Array.from(document.querySelectorAll(".msg-row"));
        const idx = rows.indexOf(row); const md = row ? row.querySelector(".ax-markdown") : null;
        store.apply({ editando_ativo: true, editando_indice: idx, editando_texto: md ? (md.innerText || md.textContent || "") : "" });
        setTimeout(() => { const inp = document.querySelector(".edit-input"); if (inp) inp.focus(); }, 40);
        ev.preventDefault(); return;
      }
      const regenBtn = t.closest(".regenerate-btn");
      if (regenBtn) {
        const row = regenBtn.closest(".msg-row"); const rows = Array.from(document.querySelectorAll(".msg-row"));
        store.apply({ regen_indice: rows.indexOf(row) });
        runAction("regenerar_resposta", {});
        ev.preventDefault(); return;
      }
      const saveMem = t.closest(".save-memory-btn");
      if (saveMem) {
        const bodyEl = saveMem.closest(".aria-body"); const md = bodyEl ? bodyEl.querySelector(".aria-resposta") : null;
        store.apply({ memoria_texto: md ? (md.innerText || md.textContent || "") : "" });
        runAction("salvar_memoria", {});
        if (saveMem.querySelector(".ax-icone")) { saveMem.classList.add("is-ok"); setTimeout(() => saveMem.classList.remove("is-ok"), 1200); }
        else { saveMem.textContent = "Salvo!"; setTimeout(() => { saveMem.textContent = "Salvar na Memória"; }, 1200); }
        ev.preventDefault(); return;
      }
      const artOpen = t.closest("[data-artifact-open], .open-artifact-msg-btn");
      if (artOpen) {
        if (artOpen.classList.contains("open-artifact-msg-btn")) {
          const bodyEl = artOpen.closest(".aria-body"); const md = bodyEl ? bodyEl.querySelector(".aria-resposta") : null;
          let txt = md ? (md.textContent || "") : "";
          const m = txt.match(/```([A-Za-z0-9_+.-]*)\n([\s\S]*?)```/);
          if (m) openArtifact((m[1] || "texto").toUpperCase() + " · Artifact", (m[1] || "texto").toLowerCase(), m[2].trim());
          else openArtifact("Resposta · Markdown", "md", md ? (md.innerText || md.textContent || "") : txt);
        } else {
          const box = artOpen.closest(".md-code"); const code = box ? box.querySelector("code") : null;
          const lang = box ? (box.getAttribute("data-lang") || "texto") : "texto";
          openArtifact(String(lang).toUpperCase() + " · Artifact", lang, code ? (code.textContent || "") : "");
        }
        ev.preventDefault(); return;
      }
      const artDl = t.closest(".artifact-download-btn");
      if (artDl) {
        const lang = String(store.get("artifact_linguagem") || "txt");
        const ext = ({ python: "py", py: "py", ax: "ax", axia: "ax", javascript: "js", js: "js", html: "html", svg: "svg", markdown: "md", md: "md", json: "json", c: "c", csv: "csv", bash: "sh", sh: "sh" })[lang] || "txt";
        downloadText("artifact." + ext, String(store.get("artifact_codigo") || ""), "text/plain;charset=utf-8");
        ev.preventDefault(); return;
      }
      const artCopy = t.closest(".artifact-copy-btn");
      if (artCopy) {
        const txt = String(store.get("artifact_codigo") || "");
        if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(txt).catch(() => fallbackCopy(txt)); else fallbackCopy(txt);
        artCopy.textContent = "Copiado!"; setTimeout(() => { artCopy.textContent = "Copiar"; }, 1000);
        ev.preventDefault(); return;
      }
      const palItem = t.closest(".palette-item");
      if (palItem) {
        const idx = Array.from(document.querySelectorAll(".palette-item")).indexOf(palItem);
        const arr = Array.isArray(store.get("paleta_resultados")) ? store.get("paleta_resultados") : [];
        const item = arr[idx];
        closePalette();
        if (item) {
          if (item.acao === "sessao") {
            const r = await api("POST", "/api/session", { sessao_id: item.valor });
            if (r.ok && r.data && r.data.ui) store.apply(r.data.ui);
          } else if (item.acao === "depth") {
            const n = "definir_profundidade_" + item.valor;
            if (ACTIONS[n]) runAction(n, {});
          } else if (item.acao === "tema") {
            runAction(item.valor === "Pergaminho" ? "tema_claro" : "tema_escuro", {});
          } else if (item.acao === "inspetor") {
            if (!store.get("inspetor_aberto")) runAction("alternar_inspetor", {});
          } else if (item.acao === "modulos") {
            if (!store.get("inspetor_aberto")) runAction("alternar_inspetor", {});
            runAction("aba_modulos", {});
          } else if (item.acao === "nova_conversa") {
            runAction("nova_conversa", {});
          } else {
            store.apply({ entrada: String(item.valor || item.titulo || "") });
            setTimeout(() => { const inp = document.querySelector(".composer-input"); if (inp) inp.focus(); }, 30);
          }
        }
        ev.preventDefault(); return;
      }
      const acItem = t.closest(".autocomplete-item");
      if (acItem) {
        const txt = acItem.getAttribute("data-value") || acItem.textContent || "";
        store.apply({ entrada: txt, autocomplete_aberto: false });
        setTimeout(() => { const inp = document.querySelector(".composer-input"); if (inp) { inp.focus(); inp.setSelectionRange(txt.length, txt.length); } }, 20);
        ev.preventDefault(); return;
      }
      const renBtn = t.closest(".session-rename-btn");
      if (renBtn) {
        const inPop = !!renBtn.closest(".session-popover");
        const wrap = inPop ? null : renBtn.closest(".session-wrap");
        const sid = inPop ? String(store.get("sessao_menu_id") || "") : (wrap ? ((wrap.querySelector(".session-id") || {}).textContent || "").trim() : "");
        const tit = inPop ? String(store.get("sessao_menu_titulo") || "") : (wrap ? ((wrap.querySelector(".session-title") || {}).textContent || "").trim() : "");
        store.apply({ renomeando_sessao: sid, renomeando_titulo: tit, sessao_menu_aberta: false });
        setTimeout(() => {
          const target = wrap || Array.from(document.querySelectorAll(".session-wrap")).find((w) => (((w.querySelector(".session-id") || {}).textContent || "").trim() === sid));
          const inp = target ? target.querySelector("input") : null;
          if (inp) { inp.focus(); inp.select && inp.select(); }
        }, 60);
        ev.preventDefault(); return;
      }
      const expBtn = t.closest(".session-export-md, .session-export-json");
      if (expBtn) {
        const inPop = !!expBtn.closest(".session-popover");
        const wrap = inPop ? null : expBtn.closest(".session-wrap");
        const sid = inPop ? String(store.get("sessao_menu_id") || "") : (wrap ? ((wrap.querySelector(".session-id") || {}).textContent || "").trim() : "");
        const fmt = expBtn.classList.contains("session-export-json") ? "json" : "md";
        if (inPop) store.apply({ sessao_menu_aberta: false });
        const r = await api("POST", "/api/session/export", { sessao_id: sid, formato: fmt });
        if (r.ok && r.data && r.data.ok) downloadText(r.data.arquivo || ("aria_" + sid + "." + fmt), r.data.conteudo || "", r.data.mime);
        ev.preventDefault(); return;
      }
      const popItem = t.closest(".session-pop-item");
      if (popItem) {
        if (!popItem.classList.contains("session-rename-btn") && !popItem.classList.contains("session-export-md") && !popItem.classList.contains("session-export-json")) {
          setTimeout(() => store.apply({ sessao_menu_aberta: false }), 30);
        }
        return;
      }
      const soft = t.closest(".palette-overlay");
      if (soft && t === soft) { closePalette(); ev.preventDefault(); return; }
      const updSoft = t.closest(".update-overlay");
      if (updSoft && t === updSoft) { store.apply({ update_modal_aberto: false }); ev.preventDefault(); return; }
    });

    // tela de novidades/update: auto-abertura quando há nova versão + link GitHub
    try {
      const maybeOpenUpdate = () => {
        if (store.get("update_nova") === true && store.get("update_status") === "disponivel" && !store.get("update_modal_aberto")) {
          try {
            if (sessionStorage.getItem("aria_update_auto_visto") === "1") return;
            sessionStorage.setItem("aria_update_auto_visto", "1");
          } catch (e) {}
          store.apply({ update_modal_aberto: true });
        }
      };
      store.subscribe(["update_nova", "update_status"], maybeOpenUpdate);
      setTimeout(maybeOpenUpdate, 2200);
    } catch (e) {}
    document.addEventListener("click", (ev) => {
      const t = ev.target;
      if (t && t.closest && t.closest(".update-github-btn")) {
        const url = String(store.get("update_html_url") || "");
        if (url && /^https:\/\/github\.com\/Samuklvm\/Axia\/releases\//.test(url)) window.open(url, "_blank", "noopener");
        ev.preventDefault();
      }
    });

    // autocomplete opcional `/` e `@` no composer
    const composer = document.querySelector(".composer-input");
    if (composer) {
      let acTimer = null;
      composer.addEventListener("input", () => {
        const val = String(composer.value || "");
        clearTimeout(acTimer);
        acTimer = setTimeout(async () => {
          if (val.startsWith("/")) {
            const q = val.slice(1).toLowerCase();
            const slash = ["/profundidade padrao", "/profundidade baixo", "/profundidade medio", "/profundidade alto", "/profundidade extremo", "/profundidade maximo", "/web ", "/estado", "/modulos", "/dormir", "/ajuda"];
            store.apply({ autocomplete_aberto: true, autocomplete_opcoes: slash.filter((s) => !q || s.slice(1).startsWith(q)) });
          } else if (/(^|\s)@[^\s]*$/.test(val)) {
            const q = val.split("@").pop().toLowerCase();
            const r = await api("POST", "/api/palette", { q: q });
            const arr = (r.ok && r.data && Array.isArray(r.data.resultados)) ? r.data.resultados : [];
            const opts = arr.filter((x) => x.acao === "arquivo" || x.acao === "fato").slice(0, 8).map((x) => "@" + String(x.valor || x.titulo || ""));
            store.apply({ autocomplete_aberto: opts.length > 0, autocomplete_opcoes: opts });
          } else if (store.get("autocomplete_aberto")) {
            store.apply({ autocomplete_aberto: false, autocomplete_opcoes: [] });
          }
        }, 110);
      });
    }
    window.__handleFiles = handleFiles;
  }

  __V05_JS__
  __ATMOS_JS__
  /* -------------------- janela frameless (controles nativos) -------------------- */
  window.janela = window.janela || {
    minimizar: function () {
      if (window.pywebview && window.pywebview.api && window.pywebview.api.minimizar) {
        return window.pywebview.api.minimizar();
      }
      return null;
    },
    alternar_maximizar: function () {
      if (window.pywebview && window.pywebview.api && window.pywebview.api.alternar_maximizar) {
        return window.pywebview.api.alternar_maximizar();
      }
      return null;
    },
    fechar: function () {
      if (window.pywebview && window.pywebview.api && window.pywebview.api.fechar) {
        return window.pywebview.api.fechar();
      }
      try { window.close(); } catch (e) {}
      return null;
    }
  };
  function bindNativeShell() {
    function focusComposer() {
      const inp = document.querySelector(".composer-input");
      if (inp) { try { inp.focus(); if (inp.select) inp.select(); } catch (e) {} }
    }
    function bind(id, fn) {
      const el = document.getElementById(id);
      if (!el) return;
      el.addEventListener("click", function (ev) {
        ev.preventDefault();
        ev.stopPropagation();
        try { fn(); } catch (e) {}
      });
    }
    bind("win-min", function () { if (window.janela && window.janela.minimizar) window.janela.minimizar(); });
    bind("win-max", function () { if (window.janela && window.janela.alternar_maximizar) window.janela.alternar_maximizar(); });
    bind("win-close", function () { if (window.janela && window.janela.fechar) window.janela.fechar(); });
    bind("btn-atalho-busca", function () { if (window.__openPalette) window.__openPalette(); });
    document.addEventListener("keydown", function (ev) {
      if ((ev.ctrlKey || ev.metaKey) && String(ev.key || "").toLowerCase() === "k") {
        ev.preventDefault();
        if (window.__openPalette) window.__openPalette();
      }
    });
  }
  /* ------------------------------ boot ------------------------------ */
  function boot() {
    const html = document.documentElement;
    const applyTheme = (v) => { if (v) html.setAttribute("data-tema", String(v)); };
    store.subscribe(["tema"], applyTheme);
    applyTheme(store.get("tema"));
    const root = document.getElementById("portal-root") || document.body;
    hydrateTree(root, {}, []);
    bindNativeShell();
    setupStudioMechanics(store);
    setupStudioV05(store);
    setupAutoScroll(root);
    setupAtmos(store);
    refreshStats();
    const A = __ACTIONS_JSON__;
    Object.keys(A).forEach((name) => {
      const m = A[name] || {};
      if (m.inicial) setTimeout(() => runAction(name, {}), 0);
      if (m.periodo && m.periodo > 0) setInterval(() => runAction(name, {}), m.periodo);
    });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();

  window.__portalActions = { run: runAction, store: store };
})();
'''


PORTAL_V05_JS = r'''/* ==================== Aria Studio v0.5 — mecânicas do Studio ====================
   Design System Preto Obsidiana + Ciano Suave (#6CB8C6): wallpaper opcional com
   FileReader/drag-drop, acento/fonte em tempo real, flyout de raciocínio, menu +,
   filtro de threads, sliders persistentes e saudação dinâmica. */
function setupStudioV05(store) {
  if (window.__studioV05Ready) return;
  window.__studioV05Ready = true;
  const qsa = function (sel, root) { return Array.from((root || document).querySelectorAll(sel)); };

  function hexRgb(hex) {
    const h = String(hex || "").replace("#", "");
    if (!/^[0-9a-fA-F]{6}$/.test(h)) return "108,184,198";
    const n = parseInt(h, 16);
    return [((n >> 16) & 255), ((n >> 8) & 255), (n & 255)].join(",");
  }
  const SETTING_KEYS = [
    "wallpaper_origem", "wallpaper_nome", "wallpaper_veu", "wallpaper_blur", "wallpaper_saturacao",
    "wallpaper_ajuste", "cor_acento", "fonte_interface", "tamanho_texto", "tema_fundo", "conta_nome",
    "maquina_alvo_id", "maquina_alvo_nome", "modelo_ativo", "nivel_raciocinio", "ram_budget_mib",
    "threads", "igpu_uma", "anti_slop", "modo_cirurgico", "max_sub_arias", "auto_continuacao",
    "duet_scan_interval_min", "human_in_the_loop", "github_conectado", "github_repo",
    "sonarcloud_ativo", "sonarcloud_projeto", "fluxoav_ativo", "mimi_t3_ativo", "taintguard_ativo",
    "bloqueio_segredo", "modo_offline", "sidebar_visivel", "sidebar_procurar", "sidebar_projetos",
    "sidebar_biblioteca", "sidebar_explorar", "sidebar_ciencia", "sidebar_plugins",
    "sidebar_artefatos_recentes", "sidebar_secoes_recolhidas"
  ];

  function applySettingsPayload(data) {
    if (!data || typeof data !== "object") return;
    const s = (data.settings && typeof data.settings === "object") ? data.settings : data;
    const patch = {};
    SETTING_KEYS.forEach(function (k) { if (s[k] !== undefined) patch["set_" + k] = s[k]; });
    if (data.wallpaper_data_url !== undefined) patch.set_wallpaper_data_url = data.wallpaper_data_url;
    else if (s.wallpaper_data_url !== undefined) patch.set_wallpaper_data_url = s.wallpaper_data_url;
    if (data.wallpaper_nome !== undefined) patch.set_wallpaper_nome = data.wallpaper_nome;
    if (data.account && typeof data.account === "object") {
      patch.conta_nome = String(data.account.nome || "Samuel");
      patch.conta_email = String(data.account.email || "samuel@local.axia");
      patch.conta_plano = String(data.account.plano || "Local · Axia v0.5.0");
      patch.conta_tipo = String(data.account.tipo || "local");
      patch.conta_avatar = String(data.account.avatar || "S");
      patch.conta_google = !!data.account.google_conectada;
    }
    if (Array.isArray(data.machines)) patch.maquinas = data.machines;
    if (Object.keys(patch).length) store.apply(patch);
  }
  window.__ariaApplySettings = applySettingsPayload;

  function applyGreeting() {
    const el = document.getElementById("home-greeting-text");
    if (!el) return;
    const nome = String(store.get("set_conta_nome") || "Samuel").trim() || "Samuel";
    const h = new Date().getHours();
    const saud = h < 5 ? "Boa madrugada" : (h < 12 ? "Bom dia" : (h < 18 ? "Boa tarde" : "Boa noite"));
    el.textContent = saud + ", " + nome;
  }

  function applyAccent(hex) {
    const h = /^#[0-9a-fA-F]{6}$/.test(String(hex || "")) ? String(hex) : "#6CB8C6";
    const rgb = hexRgb(h);
    const st = document.documentElement.style;
    st.setProperty("--accent", h);
    st.setProperty("--accent-soft", "rgba(" + rgb + ",0.13)");
    st.setProperty("--accent-border", "rgba(" + rgb + ",0.30)");
    qsa(".accent-swatch").forEach(function (b) {
      b.classList.toggle("ativo", String(b.getAttribute("data-js") || "").toLowerCase() === ("acento:" + h.toLowerCase()));
    });
  }

  function applyTypography() {
    const size = Math.max(12, Math.min(22, Number(store.get("set_tamanho_texto")) || 15));
    document.documentElement.style.setProperty("--text-scale", String(size / 15));
    const f = String(store.get("set_fonte_interface") || "Inter");
    const map = {
      "Inter": "'Inter','Segoe UI',system-ui,-apple-system,sans-serif",
      "Segoe UI": "'Segoe UI','Inter',system-ui,-apple-system,sans-serif",
      "Georgia": "'Newsreader','Georgia',serif"
    };
    document.documentElement.style.setProperty("--font-sans", map[f] || map["Inter"]);
  }

  function applyWallpaper() {
    const layer = document.getElementById("wallpaper-layer");
    const veil = document.getElementById("wallpaper-veil");
    const origem = String(store.get("set_wallpaper_origem") || "none");
    const dataUrl = String(store.get("set_wallpaper_data_url") || "");
    const veu = Math.max(0, Math.min(95, Number(store.get("set_wallpaper_veu")) || 0));
    const blur = Math.max(0, Math.min(30, Number(store.get("set_wallpaper_blur")) || 0));
    const sat = Math.max(0, Math.min(200, Number(store.get("set_wallpaper_saturacao")) || 100));
    const ajuste = String(store.get("set_wallpaper_ajuste") || "cover") === "contain" ? "contain" : "cover";
    const ativo = origem !== "none" && dataUrl.indexOf("data:image/") === 0;
    if (layer) {
      layer.style.backgroundImage = ativo ? 'url("' + dataUrl.replace(/"/g, "\\\"") + '")' : "none";
      layer.style.backgroundSize = ajuste;
      layer.style.filter = "blur(" + (ativo ? blur : 0) + "px) saturate(" + sat + "%)";
      layer.style.opacity = ativo ? "1" : "0";
    }
    if (veil) {
      veil.style.display = ativo ? "block" : "none";
      veil.style.background = "rgba(9, 9, 8, " + (veu / 100).toFixed(2) + ")";
    }
    const preview = document.getElementById("wallpaper-preview");
    if (preview) {
      preview.style.backgroundImage = ativo ? 'url("' + dataUrl.replace(/"/g, "\\\"") + '")' : "none";
      preview.style.backgroundSize = ajuste;
      preview.style.filter = ativo ? ("saturate(" + sat + "%)") : "none";
      preview.classList.toggle("tem-imagem", ativo);
    }
  }

  // -------------------- sliders / inputs persistentes (data-setting) --------------------
  document.addEventListener("change", async function (ev) {
    const el = ev.target && ev.target.closest ? ev.target.closest("[data-setting]") : null;
    if (!el) return;
    const key = el.getAttribute("data-setting");
    let val = el.value;
    if (el.type === "range" || el.type === "number") val = Number(val);
    const body = {}; body[key] = val;
    const r = await api("PATCH", "/api/settings", body);
    if (r && r.ok && r.data) {
      applySettingsPayload(r.data);
      store.apply({ settings_msg: "Salvo · " + key });
    } else {
      store.apply({ settings_msg: "Falha ao salvar " + key });
    }
  });

  // -------------------- wallpaper: upload por FileReader + drag-drop --------------------
  let wpInput = document.getElementById("wallpaper-file-input");
  if (!wpInput) {
    wpInput = document.createElement("input");
    wpInput.type = "file"; wpInput.id = "wallpaper-file-input";
    wpInput.accept = ".png,.jpg,.jpeg,.webp,image/png,image/jpeg,image/webp";
    wpInput.style.display = "none";
    document.body.appendChild(wpInput);
  }
  function uploadWallpaper(file) {
    if (!file) return false;
    const okType = /^image\/(png|jpe?g|webp)$/i.test(String(file.type || "")) || /\.(png|jpe?g|webp)$/i.test(String(file.name || ""));
    if (!okType) { store.apply({ settings_msg: "Formato inválido: use .png, .jpg ou .webp" }); return false; }
    if (file.size > 6 * 1024 * 1024) { store.apply({ settings_msg: "Imagem muito grande (máx. 6 MiB)" }); return false; }
    const reader = new FileReader();
    reader.onload = async function () {
      const dataUrl = String(reader.result || "");
      store.apply({ settings_msg: "Enviando wallpaper…" });
      const r = await api("POST", "/api/settings/wallpaper", { data_url: dataUrl, nome: file.name });
      if (r && r.ok && r.data && r.data.ok !== false) {
        applySettingsPayload(r.data);
        const nm = String((r.data && r.data.wallpaper_nome) || file.name);
        store.apply({ set_wallpaper_data_url: dataUrl, set_wallpaper_origem: "usuario", set_wallpaper_nome: nm, settings_msg: "Wallpaper salvo · " + nm });
        applyWallpaper();
      } else {
        store.apply({ settings_msg: String((r && r.data && r.data.erro) || "Falha ao salvar wallpaper") });
      }
    };
    reader.readAsDataURL(file);
    return true;
  }
  window.__ariaUploadWallpaper = uploadWallpaper;
  wpInput.addEventListener("change", function () {
    const f = wpInput.files && wpInput.files[0];
    if (f) uploadWallpaper(f);
    wpInput.value = "";
  });
  const drop = document.getElementById("wallpaper-drop");
  if (drop) {
    ["dragenter", "dragover"].forEach(function (evt) {
      drop.addEventListener(evt, function (e) { e.preventDefault(); e.stopPropagation(); drop.classList.add("dragging"); });
    });
    ["dragleave"].forEach(function (evt) {
      drop.addEventListener(evt, function (e) { e.preventDefault(); drop.classList.remove("dragging"); });
    });
    drop.addEventListener("drop", function (e) {
      e.preventDefault(); e.stopPropagation();
      drop.classList.remove("dragging");
      const f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
      if (f) uploadWallpaper(f);
    });
  }

  // -------------------- modelos: flyout de níveis de raciocínio --------------------
  async function applyModelLevel(mname, level) {
    const name = String(mname || "Axia 20T");
    const lv = String(level || "automatico");
    store.apply({ modelo_ativo: name, nivel_raciocinio: lv, modelo_menu_aberto: false });
    const r = await api("PATCH", "/api/settings", { modelo_ativo: name, nivel_raciocinio: lv });
    if (r && r.ok && r.data) {
      applySettingsPayload(r.data);
      store.apply({ settings_msg: "Modelo: " + name + " · nível " + lv });
    }
  }
  window.__ariaApplyModelLevel = applyModelLevel;

  function markModelActive() {
    const m = String(store.get("modelo_ativo") || "Axia 20T");
    const lv = String(store.get("nivel_raciocinio") || "automatico");
    qsa(".model-item").forEach(function (it) {
      it.classList.toggle("ativo", String(it.getAttribute("data-js") || "") === "modelo:" + m);
    });
    qsa(".nivel-item").forEach(function (it) {
      it.classList.toggle("ativo", String(it.getAttribute("data-js") || "") === "nivel:" + lv);
    });
  }

  // -------------------- clique delegado: data-js --------------------
  document.addEventListener("click", function (ev) {
    const t = ev.target;
    const el = t && t.closest ? t.closest("[data-js]") : null;
    if (!el) return;
    const spec = String(el.getAttribute("data-js") || "");
    if (spec === "abrir-anexo") {
      ev.preventDefault();
      const fi = document.getElementById("aria-file-input");
      if (fi) fi.click();
      return;
    }
    if (spec === "abrir-wallpaper") {
      ev.preventDefault();
      if (wpInput) wpInput.click();
      return;
    }
    if (spec === "nova-sub-aria") {
      ev.preventDefault();
      store.apply({ inspetor_aberto: true, inspetor_aba: "threads", thread_ativa_id: "", mais_anexo_aberto: false });
      setTimeout(function () { const inp = document.querySelector(".thread-new-input"); if (inp) inp.focus(); }, 60);
      return;
    }
    if (spec.indexOf("nivel:") === 0) {
      ev.preventDefault();
      const item = el.closest(".model-item");
      const mname = item ? String(item.getAttribute("data-js") || "").replace(/^modelo:/, "") : String(store.get("modelo_ativo") || "Axia 20T");
      applyModelLevel(mname, spec.slice(6));
      return;
    }
    if (spec.indexOf("modelo:") === 0) {
      ev.preventDefault();
      applyModelLevel(spec.slice(7), String(store.get("nivel_raciocinio") || "automatico"));
      return;
    }
  });

  // -------------------- clique fora fecha popovers + Esc --------------------
  document.addEventListener("click", function (ev) {
    const t = ev.target;
    if (!t || !t.closest) return;
    const closeIfOutside = function (flag, sel) {
      if (store.get(flag) && !t.closest(sel)) store.apply({ [flag]: false });
    };
    closeIfOutside("maquina_menu_aberto", ".machine-wrap");
    closeIfOutside("mais_anexo_aberto", ".plus-wrap");
    closeIfOutside("modelo_menu_aberto", ".model-wrap");
    closeIfOutside("mais_popover_aberto", ".more-wrap");
    closeIfOutside("projeto_menu_aberto", ".projeto-wrap");
    closeIfOutside("thread_menu_aberto", ".thread-menu-wrap");
    closeIfOutside("inspetor_mais_aberto", ".rp-mais-wrap");
  });
  document.addEventListener("keydown", function (ev) {
    if (String(ev.key || "") !== "Escape") return;
    const flags = ["maquina_menu_aberto", "mais_anexo_aberto", "modelo_menu_aberto", "mais_popover_aberto",
                   "projeto_menu_aberto", "thread_menu_aberto", "inspetor_mais_aberto", "menu_profundidade_aberto"];
    const patch = {};
    flags.forEach(function (f) { if (store.get(f)) patch[f] = false; });
    if (Object.keys(patch).length) { ev.preventDefault(); store.apply(patch); }
  });

  // -------------------- filtro/pesquisa de threads + scroll do chat da thread --------------------
  function applyThreadFilter() {
    const q = String(store.get("thread_pesquisa") || "").trim().toLowerCase();
    const filtro = String(store.get("thread_filtro") || "todos");
    qsa(".thread-card").forEach(function (card) {
      const st = ((card.querySelector(".thread-status") || {}).textContent || "").trim();
      const txt = String(card.textContent || "").toLowerCase();
      let show = !q || txt.indexOf(q) >= 0;
      if (show && filtro === "fixados") show = st === "pinned";
      if (show && filtro === "resolvido") show = st === "resolved";
      card.style.display = show ? "" : "none";
    });
  }
  ["thread_pesquisa", "thread_filtro", "v05_threads"].forEach(function (k) {
    try { store.subscribe([k], function () { setTimeout(applyThreadFilter, 10); }); } catch (e) {}
  });
  function scrollThreadChat() {
    const sc = document.querySelector(".thread-chat-scroll");
    if (sc) sc.scrollTop = sc.scrollHeight;
  }
  ["thread_ativa_id", "thread_ativa_msgs"].forEach(function (k) {
    try { store.subscribe([k], function () { setTimeout(scrollThreadChat, 30); }); } catch (e) {}
  });

  // -------------------- assinaturas reativas --------------------
  ["set_wallpaper_origem", "set_wallpaper_data_url", "set_wallpaper_veu", "set_wallpaper_blur",
   "set_wallpaper_saturacao", "set_wallpaper_ajuste"].forEach(function (k) {
    try { store.subscribe([k], applyWallpaper); } catch (e) {}
  });
  try { store.subscribe(["set_cor_acento"], function () { applyAccent(store.get("set_cor_acento")); }); } catch (e) {}
  ["set_tamanho_texto", "set_fonte_interface"].forEach(function (k) {
    try { store.subscribe([k], applyTypography); } catch (e) {}
  });
  try { store.subscribe(["set_conta_nome"], applyGreeting); } catch (e) {}
  ["modelo_ativo", "nivel_raciocinio"].forEach(function (k) {
    try { store.subscribe([k], markModelActive); } catch (e) {}
  });

  // -------------------- estado inicial --------------------
  applyGreeting();
  applyAccent(store.get("set_cor_acento"));
  applyWallpaper();
  applyTypography();
  markModelActive();
  setTimeout(applyThreadFilter, 60);
  setTimeout(scrollThreadChat, 120);
}
'''


# ---------------------------------------------------------------------------
# Compilacao do portal
# ---------------------------------------------------------------------------
def _state_initial(portal: PortalDecl) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for st in portal.states:
        val = _eval_literal(st.value)
        if val is _UNSET:
            raise AxiaTypeError(f"estado_ui '{st.name}': valor inicial nao literal", st)
        out[st.name] = val
    return out


def _theme_css(portal: PortalDecl) -> str:
    lines = ["/* Tokens de design gerados a partir dos blocos tema do .ax */"]
    for th in portal.themes:
        mode = str(th.mode).lower()
        if mode == "escuro":
            mode = "dark"
        elif mode == "claro":
            mode = "light"
        lines.append(f':root[data-tema="{th.name}"], [data-tema="{th.name}"] {{ color-scheme: {mode};')
        for key, val in th.tokens.items():
            if key in ("modo", "mode"):
                continue
            var = "--" + key.replace(".", "-").replace("_", "-")
            if isinstance(val, (int, float)) and not isinstance(val, bool):
                sval = str(val)
                if key.split(".")[0] in ("espaco", "spacing", "raio", "radius") and "." not in str(val):
                    sval = f"{val}px"
            else:
                sval = str(val)
            lines.append(f"  {var}: {sval};")
        lines.append("}")
    return "\n".join(lines) + "\n"


PORTAL_ATMOS_JS = r'''/* Portal-Atmos DeltaPhi v2 - Canvas2D + CSS GPU (zero WebGL; fisica MUL=0 em LUT Q8.8) */
function setupAtmos(store) {
  const root = document.getElementById("atmos-root");
  const cfg = (typeof ATMOS_CONFIG !== "undefined") ? ATMOS_CONFIG : null;
  const stub = {
    mul0: true, mode: "off", paused: true, frames: 0, particles: 0, stars: 0,
    avgFrameMs: 0, hibernating: true, hiddenPauses: 0, dpr: 1, width: 0, height: 0,
    depthLevel: 1, thinking: false, webPulse: 0, shieldPulse: 0
  };
  if (!root || !cfg || cfg.ativo === false) {
    window.__atmos = {
      stats: function () { return Object.assign({}, stub); },
      setMode: function () {}, setThinking: function () {}, setDepth: function () {},
      pulseWeb: function () {}, shieldRipple: function () {}, config: cfg || null
    };
    return;
  }
  const canvas = document.getElementById("atmos-canvas");
  const art = root.querySelector(".atmos-art");
  const ctx = canvas ? canvas.getContext("2d", { alpha: true }) : null;
  const docEl = document.documentElement;
  const clamp = function (v, lo, hi) { return v < lo ? lo : (v > hi ? hi : v); };
  const N_PART = clamp(Number(cfg.particulas == null ? 18 : cfg.particulas) | 0, 0, 64);
  const N_STARS = clamp(Number(cfg.estrelas == null ? 28 : cfg.estrelas) | 0, 0, 140);
  const PARALLAX = clamp(Number(cfg.parallax_px == null ? 3 : cfg.parallax_px), 0, 3);
  const COR_OURO = cfg.cor_ouro || "#FDE68A";
  const COR_CIANO = cfg.cor_ciano || "#67E8F9";
  const COR_ESTRELA = cfg.cor_estrela || "#E0F2FE";
  const FIREFLY_TOP_PCT = 0.42;

  /* LUT de seno Q8.8: 256 inteiros em -256..+256; fase inteira & 255 e >> 8. */
  const SIN_LUT = new Int16Array(256);
  for (let i = 0; i < 256; i++) {
    SIN_LUT[i] = Math.round(Math.sin((i / 256) * Math.PI * 2) * 256);
  }

  function hexToRgb(hex) {
    const h = String(hex || "").replace("#", "");
    if (h.length !== 6) return "253,230,138";
    const r = parseInt(h.slice(0, 2), 16) || 0;
    const g = parseInt(h.slice(2, 4), 16) || 0;
    const b = parseInt(h.slice(4, 6), 16) || 0;
    return r + "," + g + "," + b;
  }
  function makeSprite(hex) {
    const c = document.createElement("canvas");
    c.width = 32; c.height = 32;
    const g = c.getContext("2d");
    if (!g) return c;
    const rgb = hexToRgb(hex);
    const grd = g.createRadialGradient(16, 16, 0, 16, 16, 16);
    grd.addColorStop(0, "rgba(" + rgb + ",0.95)");
    grd.addColorStop(0.28, "rgba(" + rgb + ",0.55)");
    grd.addColorStop(0.62, "rgba(" + rgb + ",0.16)");
    grd.addColorStop(1, "rgba(" + rgb + ",0)");
    g.fillStyle = grd;
    g.fillRect(0, 0, 32, 32);
    return c;
  }
  const glowGold = makeSprite(COR_OURO);
  const glowCyan = makeSprite(COR_CIANO);

  /* FISICA MUL=0: somente somas, subtracoes, bit-shifts e LUT Q8.8 (sem '*'). */
  function mul0PhysicsStep(p, w256, top256, bottom256, boost) {
    p.phase = (p.phase + p.speed + boost) & 255;
    const swayX = SIN_LUT[(p.phase + p.off) & 255] >> 3;
    const swayY = SIN_LUT[(p.phase + p.off + 64) & 255] >> 3;
    p.x = p.x + p.vx + swayX;
    p.y = p.y + p.vy + swayY;
    if (p.x < 0) {
      p.x = 0;
      p.vx = -p.vx;
    } else if (p.x > w256) {
      p.x = w256;
      p.vx = -p.vx;
    }
    if (p.y < top256) {
      p.y = top256;
      p.vy = -p.vy;
    } else if (p.y > bottom256) {
      p.y = bottom256;
      p.vy = -p.vy;
    }
    return ((p.x >> 8) << 16) | ((p.y >> 8) & 65535);
  }

  let W = 0, H = 0, DPR = 1, rafId = 0;
  let mode = "viva", paused = true, thinking = false, depthLevel = 1;
  let frames = 0, avgFrameMs = 0, hiddenPauses = 0, last = 0, lastDraw = 0;
  let webPulse = 0, shieldPulse = 0;
  let pausedByVisibility = false, pausedByBlur = false, pausedByScroll = false, pausedByOverlay = false;
  const FRAME_INTERVAL_MS = 33;
  let scrollPauseTimer = null;
  let mouseX = 0, mouseY = 0, targetMX = 0, targetMY = 0;
  let top256 = 0, bottom256 = 0, w256 = 0;
  const particles = [];
  const stars = [];

  function depthOf(name) {
    if (name === "medio") return 2;
    if (name === "alto") return 3;
    if (name === "extremo") return 4;
    if (name === "maximo") return 5;
    return 1;
  }
  function setDepth(d) { depthLevel = depthOf(d); }
  function setThinking(v, d) { thinking = !!v; if (d) setDepth(d); }

  function rebuildWorld() {
    if (W <= 0 || H <= 0) return;
    w256 = W << 8;
    top256 = Math.floor(H * FIREFLY_TOP_PCT) << 8;
    const spanY = Math.max(80, Math.floor(H * 0.70));
    bottom256 = Math.min(H - 8, Math.floor(H * FIREFLY_TOP_PCT) + spanY) << 8;
    if (bottom256 <= top256) bottom256 = (H - 4) << 8;
    particles.length = 0;
    for (let i = 0; i < N_PART; i++) {
      const gold = (i & 1) === 0;
      const x0 = ((Math.floor(Math.random() * Math.max(1, W - 16)) + 8) << 8) + Math.floor(Math.random() * 256);
      const y0 = top256 + Math.floor(Math.random() * Math.max(1, bottom256 - top256));
      particles.push({
        x: x0, y: y0,
        vx: (Math.floor(Math.random() * 71) - 35) | 0,
        vy: (Math.floor(Math.random() * 41) - 20) | 0,
        phase: (Math.floor(Math.random() * 256)) | 0,
        speed: 1 + (i & 1),
        off: (Math.floor(Math.random() * 256)) | 0,
        gold: gold,
        sprite: gold ? glowGold : glowCyan,
        size: 10 + (i % 5)
      });
    }
    stars.length = 0;
    const skyH = Math.max(24, Math.floor(H * 0.42));
    for (let i = 0; i < N_STARS; i++) {
      stars.push({
        x: Math.floor(Math.random() * Math.max(1, W)),
        y: Math.floor(Math.random() * skyH),
        phase: (Math.floor(Math.random() * 256)) | 0,
        size: (i % 7 === 0) ? 2 : 1,
        big: (i % 9) === 0
      });
    }
  }

  function resizeCanvas() {
    const rect = root.getBoundingClientRect();
    const w = Math.max(1, Math.floor(rect.width || window.innerWidth || 1280));
    const h = Math.max(1, Math.floor(rect.height || window.innerHeight || 820));
    const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
    if (w === W && h === H && dpr === DPR) return;
    W = w; H = h; DPR = dpr;
    if (canvas) {
      canvas.width = Math.floor(w * dpr);
      canvas.height = Math.floor(h * dpr);
      canvas.style.width = w + "px";
      canvas.style.height = h + "px";
    }
    if (ctx) ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    rebuildWorld();
  }

  function drawStars() {
    if (!ctx) return;
    const advance = (frames & 1) === 0;
    for (let i = 0; i < stars.length; i++) {
      const s = stars[i];
      const tw = (SIN_LUT[(s.phase + 32) & 255] + 256) >> 1;
      ctx.globalAlpha = 0.20 + (tw / 256) * 0.42 + (thinking ? 0.08 : 0);
      ctx.fillStyle = COR_ESTRELA;
      if (s.big) {
        ctx.fillRect(s.x, s.y, 2, 2);
        ctx.globalAlpha *= 0.36;
        ctx.fillRect(s.x - 2, s.y, 6, 1);
        ctx.fillRect(s.x, s.y - 2, 1, 6);
      } else {
        ctx.fillRect(s.x, s.y, s.size, s.size);
      }
      if (advance) s.phase = (s.phase + 1) & 255;
    }
    ctx.globalAlpha = 1;
  }

  function drawFireflies() {
    if (!ctx) return;
    const boost = thinking ? 2 : 0;
    for (let i = 0; i < particles.length; i++) {
      const p = particles[i];
      mul0PhysicsStep(p, w256, top256, bottom256, boost);
      const px = p.x >> 8;
      const py = p.y >> 8;
      const tw = (SIN_LUT[(p.phase + 96) & 255] + 256) >> 9;
      const alpha = clamp(0.24 + tw * 0.40 + (thinking ? 0.14 : 0) + (depthLevel - 1) * 0.025, 0.10, 0.92);
      const size = p.size + (thinking ? 2 : 0) + (depthLevel > 3 ? 1 : 0);
      ctx.globalAlpha = alpha;
      ctx.drawImage(p.sprite, px - (size >> 1), py - (size >> 1), size, size);
    }
    ctx.globalAlpha = 1;
  }

  function drawPulses() {
    if (!ctx) return;
    if (webPulse > 0) {
      const prog = 1 - (webPulse / 72);
      ctx.globalAlpha = Math.min(0.55, webPulse / 90);
      ctx.strokeStyle = COR_CIANO;
      ctx.lineWidth = 1.2;
      ctx.beginPath();
      ctx.arc(W * 0.5, H * 0.32, 18 + prog * 120, 0, Math.PI * 2);
      ctx.stroke();
      webPulse = webPulse - 1;
    }
    if (shieldPulse > 0) {
      const prog = 1 - (shieldPulse / 64);
      ctx.globalAlpha = Math.min(0.60, shieldPulse / 80);
      ctx.strokeStyle = "#5EEAD4";
      ctx.lineWidth = 1.4;
      ctx.beginPath();
      ctx.arc(W * 0.5, H * 0.38, 20 + prog * 130, Math.PI * 0.10, Math.PI * 0.90);
      ctx.stroke();
      shieldPulse = shieldPulse - 1;
    }
    ctx.globalAlpha = 1;
  }

  function drawFrame(dt) {
    if (!ctx) return;
    const t0 = performance.now();
    ctx.clearRect(0, 0, W, H);
    drawStars();
    drawFireflies();
    drawPulses();
    const k = Math.min(1, dt / 140);
    mouseX = mouseX + (targetMX - mouseX) * k;
    mouseY = mouseY + (targetMY - mouseY) * k;
    if (art) {
      const tx = clamp(mouseX, -1, 1) * PARALLAX;
      const ty = clamp(mouseY, -1, 1) * PARALLAX;
      art.style.transform = "translate3d(" + tx.toFixed(2) + "px," + ty.toFixed(2) + "px,0) scale(1.02)";
    }
    const used = performance.now() - t0;
    avgFrameMs = avgFrameMs === 0 ? used : avgFrameMs * 0.92 + used * 0.08;
    frames++;
  }

  function loop(now) {
    rafId = 0;
    if (paused || mode !== "viva" || document.hidden || pausedByVisibility || pausedByBlur || pausedByScroll || pausedByOverlay) return;
    if (lastDraw && (now - lastDraw) < FRAME_INTERVAL_MS) {
      rafId = requestAnimationFrame(loop);
      return;
    }
    const dt = last ? Math.min(now - last, 33) : 16;
    last = now;
    lastDraw = now;
    drawFrame(dt);
    rafId = requestAnimationFrame(loop);
  }

  function stopLoop() {
    if (rafId) {
      try { cancelAnimationFrame(rafId); } catch (e) {}
      rafId = 0;
    }
  }
  function startLoop() {
    if (paused || mode !== "viva" || document.hidden || pausedByVisibility || pausedByBlur || pausedByScroll || pausedByOverlay) return;
    if (!rafId) {
      last = 0;
      lastDraw = 0;
      rafId = requestAnimationFrame(loop);
    }
  }
  function syncInteractionPause() {
    if (pausedByScroll || pausedByOverlay) {
      if (rafId) stopLoop();
    } else if (paused) {
      resumeFromHibernation();
    } else {
      startLoop();
    }
  }
  function noteOverlayState() {
    let open = false;
    try {
      if (store && store.get) {
        open = !!(store.get("inspetor_aberto") || store.get("artifact_aberto") || store.get("paleta_aberta") || store.get("update_modal_aberto"));
      }
    } catch (e) {}
    if (!open) open = !!document.querySelector(".inspector.aberto, .artifact-panel.aberto, .palette-overlay, .update-overlay");
    pausedByOverlay = open;
    syncInteractionPause();
  }
  function noteChatScroll() {
    pausedByScroll = true;
    if (rafId) stopLoop();
    if (scrollPauseTimer) clearTimeout(scrollPauseTimer);
    scrollPauseTimer = setTimeout(function () {
      pausedByScroll = false;
      syncInteractionPause();
    }, 150);
  }
  try {
    const chatScroller = document.querySelector(".chat-scroll");
    if (chatScroller) chatScroller.addEventListener("scroll", noteChatScroll, { passive: true });
    if (store && store.subscribe) {
      const off = store.subscribe(["inspetor_aberto", "artifact_aberto", "paleta_aberta", "update_modal_aberto"], noteOverlayState);
      (window.__atmosUnsubs = window.__atmosUnsubs || []).push(off);
    }
  } catch (e) {}
  function clearCanvas() {
    if (ctx && W > 0 && H > 0) ctx.clearRect(0, 0, W, H);
  }

  function applyMode(next) {
    mode = next || "viva";
    docEl.setAttribute("data-atmos-modo", mode);
    root.setAttribute("data-modo", mode);
    if (mode !== "viva") {
      paused = true;
      stopLoop();
      clearCanvas();
    } else {
      paused = false;
      root.setAttribute("data-hibernando", "0");
      docEl.setAttribute("data-atmos-hibernando", "0");
      startLoop();
    }
  }

  function pauseByHibernation(reason) {
    if (reason === "hidden") pausedByVisibility = true;
    if (reason === "blur") pausedByBlur = true;
    if (paused) return;
    paused = true;
    stopLoop();
    root.setAttribute("data-hibernando", "1");
    docEl.setAttribute("data-atmos-hibernando", "1");
    clearCanvas();
    hiddenPauses++;
  }
  function resumeFromHibernation() {
    if (document.hidden || pausedByVisibility || pausedByBlur || pausedByScroll || pausedByOverlay) return;
    if (mode !== "viva") return;
    if (paused) {
      paused = false;
      root.setAttribute("data-hibernando", "0");
      docEl.setAttribute("data-atmos-hibernando", "0");
      startLoop();
    }
  }

  document.addEventListener("visibilitychange", function () {
    if (document.hidden) pauseByHibernation("hidden");
    else { pausedByVisibility = false; resumeFromHibernation(); }
  });
  window.addEventListener("blur", function () { pauseByHibernation("blur"); });
  window.addEventListener("focus", function () { pausedByBlur = false; resumeFromHibernation(); });
  window.addEventListener("pointermove", function (ev) {
    if (!W || !H) return;
    targetMX = clamp(((ev.clientX << 1) - W) / W, -1, 1);
    targetMY = clamp(((ev.clientY << 1) - H) / H, -1, 1);
  }, { passive: true });

  if (typeof ResizeObserver !== "undefined") {
    const ro = new ResizeObserver(function () { resizeCanvas(); });
    ro.observe(root);
  } else {
    window.addEventListener("resize", resizeCanvas);
  }
  resizeCanvas();

  function syncAtmosMode() {
    const ativa = (store && store.get) ? (store.get("atmosfera_ativa") !== false) : true;
    const modo = ((store && store.get && store.get("atmosfera_modo")) || cfg.modo_padrao || "viva");
    if (!ativa) {
      applyMode(modo === "pergaminho" ? "pergaminho" : "estatico");
    } else {
      applyMode(modo === "pergaminho" ? "viva" : modo);
    }
  }
  syncAtmosMode();
  if (store && store.get) {
    setDepth(store.get("profundidade") || "padrao");
    let lastFontesSig = JSON.stringify(store.get("fontes_ultima") || []);
    let lastTaint = Number(store.get("taint_total") || 0);
    store.subscribe(["atmosfera_modo"], syncAtmosMode);
    store.subscribe(["atmosfera_ativa"], syncAtmosMode);
    store.subscribe(["pensando"], function () {
      thinking = !!store.get("pensando");
      setDepth(store.get("profundidade") || "padrao");
    });
    store.subscribe(["profundidade"], function () { setDepth(store.get("profundidade") || "padrao"); });
    store.subscribe(["fontes_ultima"], function () {
      const arr = store.get("fontes_ultima") || [];
      const sig = JSON.stringify(arr);
      if (Array.isArray(arr) && arr.length > 0 && sig !== lastFontesSig) pulseWeb();
      lastFontesSig = sig;
    });
    store.subscribe(["taint_total"], function () {
      const v = Number(store.get("taint_total") || 0);
      if (v > lastTaint) shieldRipple();
      lastTaint = v;
    });
  }

  window.__atmos = {
    config: cfg,
    stats: function () {
      return {
        mul0: true, mode: mode, paused: paused || mode !== "viva",
        hibernating: paused || mode !== "viva", frames: frames,
        particles: particles.length, stars: stars.length,
        avgFrameMs: avgFrameMs, hiddenPauses: hiddenPauses,
        dpr: DPR, width: W, height: H,
        depthLevel: depthLevel, thinking: thinking, webPulse: webPulse, shieldPulse: shieldPulse,
        pausedByScroll: pausedByScroll, pausedByOverlay: pausedByOverlay,
        targetFps: 30, frameIntervalMs: FRAME_INTERVAL_MS
      };
    },
    setMode: applyMode,
    setThinking: setThinking,
    setDepth: setDepth,
    pulseWeb: function () { webPulse = 72; },
    shieldRipple: function () { shieldPulse = 64; }
  };
}
'''

PORTAL_ATMOS_CSS = r'''/* Portal-Atmos DeltaPhi v2 - Canvas2D + CSS GPU (zero WebGL, fisica MUL=0, hibernacao) */
.atmos-root { position: fixed; inset: 0; z-index: 0; overflow: hidden; pointer-events: none; user-select: none; -webkit-user-select: none;
  background: radial-gradient(1200px 600px at 50% 8%, rgba(30,41,59,0.9), #070b14 70%), linear-gradient(180deg, #060912 0%, #0a1220 55%, #071018 100%); }
.atmos-fundo { position: absolute; inset: 0;
  background: radial-gradient(900px 440px at 50% 28%, rgba(56,189,248,0.12), transparent 68%), radial-gradient(700px 360px at 78% 70%, rgba(129,140,248,0.10), transparent 70%), linear-gradient(180deg, #060a13 0%, #0a1524 58%, #061019 100%); }
.atmos-art { position: absolute; inset: 0; background-image: var(--atmos-img, none); background-position: center center; background-size: cover; background-repeat: no-repeat;
  opacity: .86; filter: brightness(.78) saturate(1.08) contrast(1.02); transform: translate3d(0,0,0) scale(1.02); transform-origin: 50% 50%; }
.atmos-root.sem-imagem .atmos-art { opacity: 0; }
.atmos-nevoa { position: absolute; left: 50%; top: 4%; width: 72vw; height: 52vh; margin-left: -36vw; border-radius: 50%;
  background: radial-gradient(ellipse at center, rgba(125,211,252,0.16) 0%, rgba(129,140,248,0.08) 42%, rgba(15,23,42,0) 72%);
  filter: blur(10px); opacity: .72; pointer-events: none; }
.atmos-brilho { position: absolute; left: -10%; right: -10%; bottom: -8%; height: 58%;
  background: radial-gradient(ellipse at 50% 74%, rgba(94,234,212,0.16) 0%, rgba(56,189,248,0.08) 38%, rgba(15,23,42,0) 72%);
  mix-blend-mode: screen; opacity: .60; pointer-events: none; }
.atmos-canvas { position: absolute; inset: 0; width: 100%; height: 100%; display: block; }
.atmos-vinheta { position: absolute; inset: 0; background: radial-gradient(120% 92% at 50% 42%, transparent 44%, rgba(4,8,16,0.44) 78%, rgba(2,5,10,0.78) 100%); pointer-events: none; }
html[data-atmos-modo="estatico"] .atmos-canvas { display: none; }
html[data-atmos-modo="estatico"] .atmos-art { transform: none; }
html[data-atmos-modo="pergaminho"] .atmos-root { display: none; }
html[data-atmos-hibernando="1"] .atmos-canvas { visibility: hidden; }
@media (prefers-reduced-motion: reduce) { .atmos-art { transition: none; } }
'''


def _route_expr(route: str, state_names: Set[str]) -> str:
    """Rota estática (JSON string) ou com placeholders `{estado}` / `{loop.campo}` (template JS)."""
    if "{" not in route:
        return json.dumps(route, ensure_ascii=False)
    pieces: List[str] = []
    pos = 0
    for m in re.finditer(r"\{([A-Za-z_][A-Za-z0-9_.]*)\}", route):
        if m.start() > pos:
            pieces.append(route[pos:m.start()].replace("\\", "\\\\").replace("`", "\\`").replace("${", "\\${"))
        tok = m.group(1)
        segs = tok.split(".")
        root = segs[0]
        if root in state_names:
            expr = f'store.get({json.dumps(root)})'
        else:
            expr = f'((typeof ctx !== "undefined" && ctx) ? ctx[{json.dumps(root)}] : undefined)'
        for seg in segs[1:]:
            expr = f'(({expr} || {{}})[{json.dumps(seg)}])'
        pieces.append("${encodeURIComponent(String(((" + expr + ") == null ? \"\" : (" + expr + "))))}")
        pos = m.end()
    if pos < len(route):
        pieces.append(route[pos:].replace("\\", "\\\\").replace("`", "\\`").replace("${", "\\${"))
    return "`" + "".join(pieces) + "`"


def _generate_actions_js(portal: PortalDecl, state_names: Set[str]) -> Tuple[str, Dict[str, Any]]:
    cg = ActionCodegen(state_names)
    funcs: List[str] = []
    meta: Dict[str, Any] = {}
    for act in portal.actions:
        attrs = {}
        for k, v in act.attrs.items():
            lit = _eval_literal(v)
            if lit is not _UNSET:
                attrs[k] = lit
        rota = attrs.get("rota", attrs.get("route"))
        metodo = str(attrs.get("metodo", attrs.get("method")) or ("POST" if act.corpo else "GET")).upper()
        periodo = attrs.get("periodo", attrs.get("intervalo_ms", attrs.get("period_ms", 0)))
        inicial = bool(attrs.get("inicial", False))
        ocupado = attrs.get("ocupado")
        otimista = bool(attrs.get("otimista", False))
        ao_vivo = bool(attrs.get("ao_vivo", False))
        campo = str(attrs.get("campo") or "entrada")
        lista = str(attrs.get("lista") or "mensagens")
        stream = bool(attrs.get("stream", False))
        rota_stream = str(attrs.get("rota_stream") or attrs.get("stream_route") or "")
        meta[act.name] = {
            "rota": rota, "metodo": metodo,
            "periodo": int(periodo) if isinstance(periodo, (int, float)) and not isinstance(periodo, bool) else 0,
            "inicial": inicial,
            "ocupado": ocupado if isinstance(ocupado, str) else None,
            "otimista": otimista, "ao_vivo": ao_vivo,
            "campo": campo, "lista": lista,
            "stream": stream, "rota_stream": rota_stream,
        }
        lines: List[str] = [f"  {json.dumps(act.name)}: async function(ctx) {{"]
        for js_line in cg.stmts(act.executar):
            lines.append("    " + js_line)
        if rota:
            if act.corpo:
                entries = ", ".join(
                    f"{json.dumps(e.key)}: {cg.expr(e.value)}" for e in act.corpo
                )
                body_js = f"{{ {entries} }}"
            else:
                body_js = "undefined"
            if otimista and stream and rota_stream:
                lines.append(f"    const _bodyOpt = {body_js};")
                lines.append(f"    const _msgOpt = String(store.get({json.dumps(campo)}) || \"\").trim();")
                lines.append("    if (!_msgOpt) return;")
                lines.append(f"    const _arr = Array.isArray(store.get({json.dumps(lista)})) ? store.get({json.dumps(lista)}).slice() : [];")
                lines.append(
                    "    store.apply({ " + json.dumps(campo) + ": \"\", pensando: true, parando: false, resposta_stream: \"\", fontes_stream: [], "
                    "progresso_etapa: \"Entendendo contexto...\", progresso_detalhe: \"preparando contexto e memória\", "
                    + json.dumps(lista) + ": _arr.concat([{ id: \"u_opt\", papel: \"usuario\", conteudo: _msgOpt, quando: new Date().toLocaleTimeString(\"pt-BR\", { hour12: false }) }]) });"
                )
                lines.append("    const _ctrl = new AbortController();")
                lines.append("    window.__ariaAbort = _ctrl;")
                lines.append("    let _acc = \"\";")
                lines.append("    let _final = null;")
                lines.append("    try {")
                lines.append(f"      const _r = await fetch({_route_expr(rota_stream, state_names)}, {{ method: {json.dumps(metodo)}, headers: {{ \"Content-Type\": \"application/json\" }}, body: JSON.stringify(_bodyOpt), signal: _ctrl.signal }});")
                lines.append("      if (!_r.ok || !_r.body) throw new Error(\"stream_http_\" + _r.status);")
                lines.append("      const _reader = _r.body.getReader(); const _dec = new TextDecoder(); let _buf = \"\";")
                lines.append("      while (true) {")
                lines.append("        const _rd = await _reader.read();")
                lines.append("        if (_rd.done) break;")
                lines.append("        _buf += _dec.decode(_rd.value, { stream: true });")
                lines.append("        const _parts = _buf.split(\"\\n\\n\"); _buf = _parts.pop() || \"\";")
                lines.append("        for (const _part of _parts) {")
                lines.append("          let _ev = \"message\"; const _dl = [];")
                lines.append("          for (const _ln of _part.split(\"\\n\")) {")
                lines.append("            if (_ln.indexOf(\"event:\") === 0) _ev = _ln.slice(6).trim();")
                lines.append("            else if (_ln.indexOf(\"data:\") === 0) _dl.push(_ln.slice(5).trim());")
                lines.append("          }")
                lines.append("          if (!_dl.length) continue;")
                lines.append("          let _d = {}; try { _d = JSON.parse(_dl.join(\"\\n\")); } catch (e) {}")
                lines.append("          if (_ev === \"stage\") store.apply({ progresso_etapa: String(_d.etapa || \"\"), progresso_detalhe: String(_d.detalhe || \"\") });")
                lines.append("          else if (_ev === \"delta\") { _acc += String(_d.delta || \"\"); store.apply({ resposta_stream: _acc }); }")
                lines.append("          else if (_ev === \"sources\") store.apply({ fontes_stream: Array.isArray(_d.fontes) ? _d.fontes : [] });")
                lines.append("          else if (_ev === \"artifact\") store.apply({ artifact_titulo: String(_d.titulo || \"Artifact\"), artifact_linguagem: String(_d.linguagem || \"texto\"), artifact_codigo: String(_d.codigo || \"\"), artifact_aberto: false });")
                lines.append("          else if (_ev === \"done\") _final = _d;")
                lines.append("        }")
                lines.append("      }")
                lines.append("      if (_final && _final.ok && _final.resposta) {")
                lines.append("        const resposta = { ok: true, status: 200, data: _final.resposta };")
                for js_line in cg.stmts(act.ao_sucesso):
                    lines.append("        " + js_line)
                lines.append("        store.apply({ resposta_stream: \"\", fontes_stream: [], parando: false });")
                lines.append("      } else {")
                lines.append("        const resposta = { ok: false, status: 500, data: (_final && _final.erro) ? { ok: false, erro: _final.erro } : {} };")
                for js_line in cg.stmts(act.ao_erro):
                    lines.append("        " + js_line)
                lines.append("        store.apply({ resposta_stream: \"\", pensando: false, parando: false });")
                lines.append("      }")
                lines.append("    } catch (_e) {")
                lines.append("      const _aborted = _e && (_e.name === \"AbortError\" || String(_e).toLowerCase().indexOf(\"abort\") >= 0);")
                lines.append("      if (_aborted) {")
                lines.append("        let _msgs = Array.isArray(store.get(" + json.dumps(lista) + ")) ? store.get(" + json.dumps(lista) + ").slice() : [];")
                lines.append("        const _parcial = _acc && _acc.trim();")
                lines.append("        if (_parcial) _msgs = _msgs.concat([{ id: \"a_parcial\", papel: \"aria\", conteudo: _acc, sistema: \"Interrompido\", resumo_passos: \"Interrompido pelo usuário\", passos: [], fontes: store.get(\"fontes_stream\") || [], quando: new Date().toLocaleTimeString(\"pt-BR\", { hour12: false }) }]);")
                lines.append("        store.apply({ " + json.dumps(lista) + ": _msgs, resposta_stream: \"\", pensando: false, parando: false, progresso_etapa: \"Interrompido\", progresso_detalhe: \"geração cancelada pelo usuário — texto parcial mantido\" });")
                lines.append("      } else {")
                for js_line in cg.stmts(act.ao_erro):
                    lines.append("        " + js_line)
                lines.append("        store.apply({ resposta_stream: \"\", pensando: false, parando: false, progresso_etapa: \"Erro\", progresso_detalhe: String(_e && _e.message || _e) });")
                lines.append("      }")
                lines.append("    } finally {")
                lines.append("      if (window.__ariaAbort === _ctrl) window.__ariaAbort = null;")
                lines.append("    }")
            elif otimista:
                lines.append(f"    const _bodyOpt = {body_js};")
                lines.append(f"    const _msgOpt = String(store.get({json.dumps(campo)}) || \"\").trim();")
                lines.append("    let _pararPoll = null;")
                lines.append("    if (_msgOpt) {")
                lines.append(f"      const _arr = Array.isArray(store.get({json.dumps(lista)})) ? store.get({json.dumps(lista)}).slice() : [];")
                lines.append(
                    "      store.apply({ " + json.dumps(campo) + ": \"\", "
                    "progresso_etapa: \"Entendendo contexto...\", "
                    "progresso_detalhe: \"preparando contexto e memória\", "
                    + json.dumps(lista) + ": _arr.concat([{ id: \"u_opt\", papel: \"usuario\", conteudo: _msgOpt, quando: new Date().toLocaleTimeString(\"pt-BR\", { hour12: false }) }]) });"
                )
                if ao_vivo:
                    lines.append("      _pararPoll = startProgressPolling();")
                lines.append("    }")
                lines.append("    try {")
                lines.append(f"      const resposta = await api({json.dumps(metodo)}, {_route_expr(rota, state_names)}, _bodyOpt);")
                lines.append("      if (resposta.ok) {")
                for js_line in cg.stmts(act.ao_sucesso):
                    lines.append("        " + js_line)
                lines.append("      } else {")
                for js_line in cg.stmts(act.ao_erro):
                    lines.append("        " + js_line)
                lines.append(f'        console.warn("rota falhou", {json.dumps(rota)}, resposta.status);')
                lines.append("      }")
                lines.append("    } finally {")
                lines.append("      if (_pararPoll) _pararPoll();")
                lines.append("    }")
            else:
                lines.append(
                    f'    const resposta = await api({json.dumps(metodo)}, {_route_expr(rota, state_names)}, {body_js});'
                )
                lines.append("    if (resposta.ok) {")
                for js_line in cg.stmts(act.ao_sucesso):
                    lines.append("      " + js_line)
                lines.append("    } else {")
                for js_line in cg.stmts(act.ao_erro):
                    lines.append("      " + js_line)
                lines.append(
                    f'      console.warn("rota falhou", {json.dumps(rota)}, resposta.status);'
                )
                lines.append("    }")
        lines.append("  },")
        funcs.append("\n".join(lines))
    actions_js = "const ACTIONS = {\n" + "\n".join(funcs) + "\n};"
    return actions_js, meta


def compile_portal_program(program: Program, source: str = "", source_name: str = "") -> Dict[str, Any]:
    """Compila um Program ja verificado (check_program) em arquivos do portal."""
    check = check_program(program)
    portals = getattr(program, "portals", []) or []
    if not portals:
        raise AxiaTypeError("nenhum bloco portal encontrado no arquivo .ax")
    portal = portals[0]
    state_names = {st.name for st in portal.states}
    initial_state = _state_initial(portal)
    # visao raiz: prefere App/Aplicacao/AriaStudio
    view = None
    for vd in portal.views:
        if vd.name in ("App", "Aplicacao", "AriaStudio", "Application"):
            view = vd
            break
    if view is None:
        view = portal.views[0]
    if view.params:
        raise AxiaTypeError(f"visao raiz '{view.name}' nao pode exigir parametros", view)
    renderer = ViewRenderer(portal, state_names)
    raw_document = getattr(portal, "raw_document", None)
    raw_script = getattr(portal, "raw_script", None)
    raw_mode = raw_document is not None or raw_script is not None
    body_html = raw_document if raw_document is not None else renderer.render(view.root, set())
    title = portal.name or "Axia Portal"
    theme_names = [th.name for th in portal.themes]
    default_theme = portal.default_theme or theme_names[0]
    atmos_cfg = None
    if getattr(portal, "atmosferas", None):
        at0 = portal.atmosferas[0]
        c0 = dict(at0.config or {})
        par = c0.get("parallax_px", 3)
        atmos_cfg = {
            "ativo": True,
            "nome": at0.name,
            "imagem": str(c0.get("imagem", "biome-flowers.jpg")),
            "fisica": str(c0.get("fisica", "mul0_ponto_fixo")),
            "hibernar_zero_delta": bool(c0.get("hibernar_zero_delta", True)),
            "particulas": int(c0.get("particulas", 26)),
            "estrelas": int(c0.get("estrelas", 48)),
            "parallax_px": par if isinstance(par, int) and not isinstance(par, bool) else float(par),
            "modo_padrao": str(c0.get("modo_padrao", "viva")),
            "cor_ouro": str(c0.get("cor_ouro", "#FDE68A")),
            "cor_ciano": str(c0.get("cor_ciano", "#67E8F9")),
            "cor_estrela": str(c0.get("cor_estrela", "#E0F2FE")),
            "mul0": True,
            "css_gpu": True,
            "webgl": False,
        }
    atmos_html = ""
    if atmos_cfg:
        atmos_html = (
            f'<div id="atmos-root" class="atmos-root" data-atmos="{_attr_escape(atmos_cfg["nome"])}" data-modo="viva" aria-hidden="true">'
            '<div class="atmos-fundo"></div><div class="atmos-art"></div><div class="atmos-nevoa"></div>'
            '<div class="atmos-brilho"></div><canvas id="atmos-canvas" class="atmos-canvas"></canvas>'
            '<div class="atmos-vinheta"></div></div>\n'
        )
    if raw_document is not None:
        # v0.5: layout de referência aprovado (aria_studio_reference.html) compilado ipsis litteris;
        # o portal só injeta o documento no #portal-root e serve CSS/JS declarados no .ax.
        font_links = (
            '<link rel="preconnect" href="https://fonts.googleapis.com">\n'
            '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
            '<link href="https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible+Next:wght@400;500&family=JetBrains+Mono:wght@400;500&family=Source+Sans+3:wght@300;400;500&family=Source+Serif+4:ital,opsz,wght@0,8..60,300..500;1,8..60,400&display=swap" rel="stylesheet">\n'
        )
        page_title = "Mako Studio — Axia Gen-6" if title == "AriaStudio" else title
        html = (
            "<!doctype html>\n"
            f'<html lang="pt-BR" data-tema="{_attr_escape(default_theme)}">\n'
            "<head>\n"
            '<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f"<title>{html_escape(page_title)}</title>\n"
            + font_links +
            '<link rel="stylesheet" href="/portal.css">\n'
            "</head>\n<body>\n"
            f'<div id="portal-root" data-app="{_attr_escape(title)}">\n{body_html}\n</div>\n'
            '<script src="/portal_delta.js"></script>\n'
            '<script src="/portal.js"></script>\n'
            "</body>\n</html>\n"
        )
    else:
        html = (
            "<!doctype html>\n"
            f'<html lang="pt-BR" data-tema="{_attr_escape(default_theme)}" data-atmos-modo="{_attr_escape(atmos_cfg["modo_padrao"]) if atmos_cfg else "off"}">\n'
            "<head>\n"
            '<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f"<title>{html_escape(title)}</title>\n"
            '<link rel="stylesheet" href="/portal.css">\n'
            "</head>\n<body>\n"
            f'{atmos_html}'
            f'<div id="portal-root" data-app="{_attr_escape(title)}">\n{body_html}\n</div>\n'
            '<script src="/portal_delta.js"></script>\n'
            '<script src="/portal.js"></script>\n'
            "</body>\n</html>\n"
        )
    if raw_mode:
        # CSS de referência + extensões não-visuais declaradas em estilo """...""" (sem BASE_CSS/_theme_css)
        css = "\n\n".join(portal.styles) + "\n"
    else:
        css = _theme_css(portal) + BASE_CSS + "\n/* Estilos declarados no .ax */\n" + "\n\n".join(portal.styles) + "\n"
        if atmos_cfg:
            css += "\n/* Portal-Atmos deltaPhi */\n:root { --atmos-img: url('/assets/" + atmos_cfg["imagem"] + "'); }\n" + PORTAL_ATMOS_CSS + "\n"
    actions_js, actions_meta = _generate_actions_js(portal, state_names)
    if raw_script is not None:
        portal_js = (
            raw_script
            + "\n/* Ações declaradas no .ax (metadados Portal v0.5; o layout de referência fala com o backend real via /api/*) */\n"
            + "window.__ARIA_ACTIONS_META__ = " + _js_json(actions_meta) + ";\n"
        )
    else:
        portal_js = (
            PORTAL_JS_TEMPLATE
            .replace("__COMPILER__", COMPILER_VERSION)
            .replace("__INITIAL_STATE__", _js_json(initial_state))
            .replace("__ACTIONS_META__", _js_json(actions_meta))
            .replace("__ACTIONS_JS__", actions_js)
            .replace("__ACTIONS_JSON__", _js_json(actions_meta))
            .replace("__ATMOS_CONFIG__", _js_json(atmos_cfg))
            .replace("__V05_JS__", PORTAL_V05_JS)
            .replace("__ATMOS_JS__", PORTAL_ATMOS_JS)
        )
    # templates das demais visoes (opcional, uso futuro) — não se aplica ao modo documento de referência
    extra_templates = []
    if not raw_mode:
        for vd in portal.views:
            if vd is view:
                continue
            try:
                inner = renderer.render(vd.root, {p.name for p in vd.params})
                extra_templates.append(f'<template id="view-{html_escape(vd.name)}">{inner}</template>')
            except Exception:
                continue
    if extra_templates:
        html = html.replace("</div>\n<script", "".join(extra_templates) + "\n</div>\n<script", 1)
    portal_stats = dict(check.get("portal") or {}) if isinstance(check.get("portal"), dict) else {}
    manifest = {
        "app": title,
        "compiler": COMPILER_VERSION,
        "source": source_name,
        "source_sha256": hashlib.sha256(source.encode("utf-8")).hexdigest() if source else "",
        "themes": theme_names,
        "default_theme": default_theme,
        "atmosfera": atmos_cfg,
        "states": initial_state,
        "views": [v.name for v in portal.views],
        "root_view": view.name,
        "actions": [a.name for a in portal.actions],
        "action_meta": actions_meta,
        "portal_stats": portal_stats,
        "files": {},
    }
    files = {
        "index.html": html,
        "portal.css": css,
        "portal.js": portal_js,
        "portal_delta.js": PORTAL_DELTA_JS,
    }
    for fname, content in files.items():
        manifest["files"][fname] = {
            "bytes": len(content.encode("utf-8")),
            "sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
        }
    files["manifest.json"] = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    return {
        "ok": True, "portal": title, "default_theme": default_theme,
        "files": files, "manifest": manifest, "stats": portal_stats, "report": check,
    }


def compile_portal_source(source: str, source_name: str = "") -> Dict[str, Any]:
    program = parse_source(source)
    return compile_portal_program(program, source=source, source_name=source_name)


def build_portal(ax_path: str | Path, out_dir: Optional[str | Path] = None) -> Dict[str, Any]:
    """Parse + check + compila `ax_path` gravando HTML/CSS/JS em `out_dir`."""
    p = Path(ax_path)
    source = p.read_text(encoding="utf-8")
    out = Path(out_dir) if out_dir else (p.parent / "build")
    out.mkdir(parents=True, exist_ok=True)
    program = parse_source(source)
    compiled = compile_portal_program(program, source=source, source_name=str(p))
    paths = {}
    for fname, content in compiled["files"].items():
        fp = out / fname
        fp.write_text(content, encoding="utf-8")
        paths[fname] = str(fp)
    compiled["out_dir"] = str(out)
    compiled["paths"] = paths
    compiled["source_lines"] = len(source.splitlines())
    return compiled


__all__ = [
    "ActionCodegen", "COMPILER_VERSION", "PORTAL_DELTA_JS", "ViewRenderer",
    "build_portal", "compile_portal_program", "compile_portal_source",
    "html_escape", "is_sanitized_call", "render_icon",
]
