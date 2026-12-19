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
            if tipo not in ("text", "search", "password", "email", "number", "url"):
                tipo = "text"
            attrs.append(f'type="{tipo}"')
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
  function renderMarkdown(src) {
    const lines = String(src == null ? "" : src).replace(/\r/g, "").split("\n");
    const out = [];
    let i = 0;
    let m;
    while (i < lines.length) {
      const line = lines[i];
      if (/^```/.test(line)) {
        const lang = esc((line.slice(3).trim() || "texto"));
        const buf = [];
        i += 1;
        while (i < lines.length && !/^```/.test(lines[i])) { buf.push(lines[i]); i += 1; }
        i += 1;
        out.push('<div class="md-code"><div class="md-code-bar"><span class="md-code-lang">' + lang +
          '</span><button type="button" class="md-copy" data-copy="1">Copiar</button></div><pre><code>' +
          esc(buf.join("\n")) + "</code></pre></div>");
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
      list.forEach((item, idx) => {
        const frag = tpl.content.cloneNode(true);
        const itemScope = Object.assign({}, scope, { [como]: item, __idx: idx });
        Array.from(frag.children).forEach((node) => {
          node.setAttribute("data-item-node", "1");
          node.__loopScope = { [como]: item };
        });
        hydrateTree(frag, itemScope, itemUnsubs);
        container.appendChild(frag);
      });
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
      const done = () => { ca.textContent = "Copiado!"; setTimeout(() => { ca.textContent = old || "Copiar"; }, 1100); };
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
    bind("btn-atalho-busca", focusComposer);
    document.addEventListener("keydown", function (ev) {
      if ((ev.ctrlKey || ev.metaKey) && String(ev.key || "").toLowerCase() === "k") {
        ev.preventDefault();
        focusComposer();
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


PORTAL_ATMOS_JS = r'''/* Portal-Atmos ΔΦ — micro-motor Canvas2D + CSS GPU (zero WebGL; física MUL=0 em ponto fixo Q8) */
function setupAtmos(store) {
  const root = document.getElementById("atmos-root");
  const cfg = (typeof ATMOS_CONFIG !== "undefined") ? ATMOS_CONFIG : null;
  const stub = {
    mul0: true, mode: "off", paused: true, frames: 0, particles: 0, stars: 0,
    avgFrameMs: 0, hibernating: true, hiddenPauses: 0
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
  const ctx = canvas ? canvas.getContext("2d", { alpha: true, desynchronized: true }) : null;
  const docEl = document.documentElement;
  const N_PART = Math.max(0, Math.min(64, Number(cfg.particulas == null ? 26 : cfg.particulas) | 0));
  const N_STARS = Math.max(0, Math.min(140, Number(cfg.estrelas == null ? 48 : cfg.estrelas) | 0));
  const PARALLAX = Math.max(0, Math.min(8, Number(cfg.parallax_px == null ? 3 : cfg.parallax_px)));
  const COR_OURO = cfg.cor_ouro || "#FDE68A";
  const COR_CIANO = cfg.cor_ciano || "#67E8F9";
  const COR_ESTRELA = cfg.cor_estrela || "#E0F2FE";
  const MASK = 1023;
  const SIN = new Int16Array(1024);
  for (let i = 0; i < 1024; i++) SIN[i] = Math.round(Math.sin((i / 1024) * Math.PI * 2) * 256);

  /* FISICA MUL0: apenas somas, subtracoes e bit-shifts (>>) em ponto fixo Q8.
     Sem operador de multiplicacao dentro desta funcao (auditavel por teste). */
  function mul0PhysicsStep(p, w256, top256, span256, mouseX, mouseY, boost) {
    p.phase = (p.phase + p.dphase + boost) & 1023;
    const oscX = SIN[(p.phase + p.off) & 1023] >> 1;
    const oscY = SIN[(p.phase + p.off + 256) & 1023] >> 2;
    p.x = p.x + p.vx + oscX;
    p.y = p.y + p.vy + oscY;
    if (p.x < 0) p.x = p.x + w256;
    else if (p.x >= w256) p.x = p.x - w256;
    if (p.y < top256) p.y = p.y + span256;
    else if (p.y >= top256 + span256) p.y = p.y - span256;
    const px = p.x >> 8;
    const py = p.y >> 8;
    const dx = px - mouseX;
    const dy = py - mouseY;
    const adx = dx < 0 ? -dx : dx;
    const ady = dy < 0 ? -dy : dy;
    if (adx < 92 && ady < 92) {
      if (dx > 0) p.vx = p.vx + 8;
      else if (dx < 0) p.vx = p.vx - 8;
      if (dy > 0) p.vy = p.vy + 8;
      else if (dy < 0) p.vy = p.vy - 8;
    }
    p.vx = p.vx - (p.vx >> 6);
    p.vy = p.vy - (p.vy >> 6);
    if (p.vx > 96) p.vx = 96;
    if (p.vx < -96) p.vx = -96;
    if (p.vy > 96) p.vy = 96;
    if (p.vy < -96) p.vy = -96;
    return (px << 16) | (py & 65535);
  }

  let W = 0, H = 0, DPR = 1, rafId = 0;
  let mode = "viva", paused = true, thinking = false, depthLevel = 1;
  let frames = 0, avgFrameMs = 0, hiddenPauses = 0, lastT = 0, lastDraw = 0;
  let wavePhase = 0, skyPhase = 0, webPulse = 0, shieldPulse = 0;
  let pausedByVisibility = false, pausedByBlur = false;
  let mouseX = 0, mouseY = 0, targetMX = 0, targetMY = 0;
  let lastPointerX = 0, lastPointerY = 0;
  const particles = [];
  const stars = [];
  const constellations = [
    [0, 1, 2, 3, 4], [5, 6, 7, 8], [9, 10, 11, 12, 13]
  ];
  let glowGold = null, glowCyan = null, waveGradA = null, waveGradB = null, pulseGrad = null;

  function makeGlowSprite(hex) {
    const c = document.createElement("canvas");
    c.width = 64; c.height = 64;
    const g = c.getContext("2d");
    if (!g) return c;
    const grd = g.createRadialGradient(32, 32, 0, 32, 32, 32);
    grd.addColorStop(0, hex);
    grd.addColorStop(0.28, hex + "B8");
    grd.addColorStop(0.62, hex + "36");
    grd.addColorStop(1, hex + "00");
    g.fillStyle = grd;
    g.fillRect(0, 0, 64, 64);
    return c;
  }

  function depthOf(name) {
    if (name === "medio") return 2;
    if (name === "alto") return 3;
    if (name === "extremo") return 4;
    if (name === "maximo") return 5;
    return 1;
  }
  function setDepth(d) { depthLevel = depthOf(d); }
  function setThinking(v, d) { thinking = !!v; if (d) setDepth(d); }

  function buildGradients() {
    if (!ctx) return;
    waveGradA = ctx.createLinearGradient(0, H * 42 / 100, 0, H);
    waveGradA.addColorStop(0, "rgba(103,232,249,0)");
    waveGradA.addColorStop(0.45, "rgba(103,232,249,0.085)");
    waveGradA.addColorStop(1, "rgba(62,196,222,0.02)");
    waveGradB = ctx.createLinearGradient(0, H * 52 / 100, 0, H);
    waveGradB.addColorStop(0, "rgba(125,211,252,0)");
    waveGradB.addColorStop(0.5, "rgba(94,234,212,0.055)");
    waveGradB.addColorStop(1, "rgba(129,140,248,0.015)");
    pulseGrad = ctx.createLinearGradient(0, 0, W, 0);
    pulseGrad.addColorStop(0, "rgba(103,232,249,0)");
    pulseGrad.addColorStop(0.5, "rgba(103,232,249,0.75)");
    pulseGrad.addColorStop(1, "rgba(253,230,138,0)");
  }

  function initWorld() {
    W = Math.max(320, window.innerWidth || 1280);
    H = Math.max(240, window.innerHeight || 820);
    DPR = Math.min(window.devicePixelRatio || 1, 1.5);
    if (canvas) {
      canvas.width = Math.floor(W * DPR);
      canvas.height = Math.floor(H * DPR);
      canvas.style.width = W + "px";
      canvas.style.height = H + "px";
    }
    if (ctx) ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
    buildGradients();
    glowGold = makeGlowSprite(COR_OURO);
    glowCyan = makeGlowSprite(COR_CIANO);
    particles.length = 0;
    const top = Math.floor(H * 0.30);
    const span = Math.max(120, H - top - Math.floor(H * 0.05));
    for (let i = 0; i < N_PART; i++) {
      const gold = (i % 5) < 3;
      const x = Math.floor(Math.random() * (W - 40)) + 20;
      const y = top + Math.floor(Math.random() * span);
      particles.push({
        x: x << 8, y: y << 8,
        vx: (Math.floor(Math.random() * 120) - 60) | 0,
        vy: (Math.floor(Math.random() * 76) - 38) | 0,
        phase: (Math.floor(Math.random() * 1024)) | 0,
        dphase: 2 + (i & 3),
        off: (Math.floor(Math.random() * 1024)) | 0,
        gold: gold, sprite: gold ? glowGold : glowCyan,
        size: 10 + (i % 7),
        trailX: [x, x, x, x, x, x, x, x],
        trailY: [y, y, y, y, y, y, y, y]
      });
    }
    stars.length = 0;
    for (let i = 0; i < N_STARS; i++) {
      const sx = Math.floor(Math.random() * W);
      const sy = Math.floor(Math.random() * Math.max(80, Math.floor(H * 0.44)));
      stars.push({
        x: sx, y: sy,
        phase: (Math.floor(Math.random() * 1024)) | 0,
        dphase: 1 + (i % 3),
        size: 1 + (i % 3 === 0 ? 1 : 0),
        big: (i % 11) === 0
      });
    }
  }

  function drawWaves() {
    if (!ctx) return;
    for (let band = 0; band < 2; band++) {
      ctx.beginPath();
      const base = Math.floor(H * (band === 0 ? 0.56 : 0.68));
      const amp = band === 0 ? 16 : 22;
      ctx.moveTo(0, H);
      for (let x = 0; x <= W + 48; x += 48) {
        const idx = (wavePhase + (x >> 2) + (band << 8)) & MASK;
        const y = base + (SIN[idx] >> 4) + ((SIN[(idx + 300) & MASK] * amp) >> 12);
        ctx.lineTo(x, y);
      }
      ctx.lineTo(W, H);
      ctx.closePath();
      ctx.fillStyle = band === 0 ? waveGradA : waveGradB;
      ctx.globalAlpha = 0.85 + (thinking ? 0.2 : 0) + (depthLevel * 0.02);
      ctx.fill();
    }
    ctx.globalAlpha = 1;
  }

  function drawStars() {
    if (!ctx) return;
    for (let i = 0; i < stars.length; i++) {
      const s = stars[i];
      const tw = (SIN[(s.phase + skyPhase) & MASK] >> 8) + 128;
      const alpha = 38 + (tw >> 2) + (thinking ? 34 : 0);
      ctx.globalAlpha = Math.min(235, alpha) / 255;
      ctx.fillStyle = COR_ESTRELA;
      if (s.big) {
        ctx.fillRect(s.x - 1, s.y - 1, 3, 3);
        ctx.globalAlpha *= 0.35;
        ctx.fillRect(s.x - 3, s.y, 7, 1);
        ctx.fillRect(s.x, s.y - 3, 1, 7);
      } else {
        ctx.fillRect(s.x, s.y, s.size, s.size);
      }
      s.phase = (s.phase + s.dphase) & MASK;
    }
    const beat = (frames >> 4) + (depthLevel << 1) + (thinking ? 5 : 0);
    for (let c = 0; c < constellations.length; c++) {
      const set = constellations[c];
      const pulse = ((beat + c * 7) & 31) < 9;
      ctx.strokeStyle = pulse ? "rgba(125,211,252,0.42)" : "rgba(125,211,252,0.12)";
      ctx.lineWidth = pulse ? 1.2 : 0.8;
      ctx.beginPath();
      for (let k = 0; k < set.length; k++) {
        const st = stars[set[k] % Math.max(1, stars.length)];
        if (!st) continue;
        if (k === 0) ctx.moveTo(st.x, st.y); else ctx.lineTo(st.x, st.y);
      }
      ctx.stroke();
    }
    ctx.globalAlpha = 1;
  }

  function drawParticles(mousePixelX, mousePixelY) {
    if (!ctx) return;
    const top256 = Math.floor(H * 24 / 100) << 8;
    const span256 = Math.max(120, Math.floor(H * 70 / 100)) << 8;
    const w256 = W << 8;
    const boost = (depthLevel << 1) + (thinking ? 6 : 0);
    for (let i = 0; i < particles.length; i++) {
      const p = particles[i];
      mul0PhysicsStep(p, w256, top256, span256, mousePixelX, mousePixelY, boost);
      for (let t = 7; t > 0; t--) {
        p.trailX[t] = p.trailX[t - 1];
        p.trailY[t] = p.trailY[t - 1];
      }
      const px = p.x >> 8, py = p.y >> 8;
      p.trailX[0] = px; p.trailY[0] = py;
      const tw = ((SIN[(p.phase + 512) & MASK] >> 8) + 128);
      const alpha = (110 + (tw >> 1) + (thinking ? 34 : 0) + (depthLevel << 3)) / 320;
      ctx.strokeStyle = p.gold ? "rgba(253,230,138,0.26)" : "rgba(103,232,249,0.26)";
      ctx.lineWidth = 1.1;
      ctx.globalAlpha = Math.min(1, alpha * 0.78);
      ctx.beginPath();
      ctx.moveTo(p.trailX[7], p.trailY[7]);
      for (let t = 6; t >= 0; t--) ctx.lineTo(p.trailX[t], p.trailY[t]);
      ctx.stroke();
      ctx.globalAlpha = Math.min(1, alpha);
      ctx.drawImage(p.sprite, px - (p.size >> 1), py - (p.size >> 1), p.size, p.size);
    }
    ctx.globalAlpha = 1;
  }

  function drawPulses() {
    if (!ctx) return;
    if (webPulse > 0) {
      const prog = 1 - (webPulse / 96);
      const hx = Math.floor(W * prog);
      const hy = Math.floor(H * 0.47);
      ctx.strokeStyle = pulseGrad || "rgba(103,232,249,0.7)";
      ctx.lineWidth = 2.2;
      ctx.globalAlpha = Math.min(1, webPulse / 48);
      ctx.beginPath();
      ctx.moveTo(0, hy);
      ctx.lineTo(hx, hy);
      ctx.stroke();
      ctx.globalAlpha = Math.min(0.8, webPulse / 70);
      ctx.beginPath();
      ctx.arc(hx, hy, 46 + (96 - webPulse), 0, Math.PI * 2);
      ctx.strokeStyle = "rgba(103,232,249,0.32)";
      ctx.lineWidth = 1.4;
      ctx.stroke();
      webPulse = webPulse - 1;
    }
    if (shieldPulse > 0) {
      const prog = 1 - (shieldPulse / 84);
      const cx = Math.floor(W * 0.5), cy = Math.floor(H * 0.40);
      const r = 40 + Math.floor(prog * 240);
      ctx.globalAlpha = Math.min(0.85, shieldPulse / 60);
      ctx.lineWidth = 2.0;
      ctx.strokeStyle = "rgba(94,234,212,0.75)";
      ctx.beginPath(); ctx.arc(cx, cy, r, Math.PI * 0.08, Math.PI * 0.92); ctx.stroke();
      ctx.strokeStyle = "rgba(244,63,94,0.55)";
      ctx.beginPath(); ctx.arc(cx, cy, r + 18, Math.PI * 0.12, Math.PI * 0.88); ctx.stroke();
      shieldPulse = shieldPulse - 1;
    }
    ctx.globalAlpha = 1;
  }

  function drawFrame(mousePixelX, mousePixelY) {
    if (!ctx) return;
    const t0 = performance.now();
    ctx.clearRect(0, 0, W, H);
    drawWaves();
    drawStars();
    drawParticles(mousePixelX, mousePixelY);
    drawPulses();
    wavePhase = (wavePhase + (thinking ? 4 : 2) + depthLevel) & MASK;
    skyPhase = (skyPhase + (thinking ? 4 : 2) + depthLevel) & MASK;
    const used = performance.now() - t0;
    avgFrameMs = avgFrameMs === 0 ? used : (avgFrameMs * 0.92 + used * 0.08);
    frames++;
    if (art) {
      const lim = PARALLAX;
      const tx = (mouseX < -1 ? -1 : mouseX > 1 ? 1 : mouseX) * lim;
      const ty = (mouseY < -1 ? -1 : mouseY > 1 ? 1 : mouseY) * lim;
      art.style.transform = "translate3d(" + tx.toFixed(2) + "px," + ty.toFixed(2) + "px,0) scale(1.045)";
    }
  }

  function loop(now) {
    rafId = 0;
    if (paused || mode !== "viva") return;
    const interval = thinking ? 16 : 32;
    if (lastDraw && (now - lastDraw) < interval) {
      rafId = requestAnimationFrame(loop);
      return;
    }
    const dt = lastDraw ? Math.min(64, now - lastDraw) : 16;
    lastDraw = now;
    if (pausedByVisibility || pausedByBlur) return;
    const bx = Math.max(1, W), by = Math.max(1, H);
    const mx = Math.floor(W * 0.5 + mouseX * W * 0.45);
    const my = Math.floor(H * 0.5 + mouseY * H * 0.45);
    drawFrame(mx, my);
    if (dt > 0) {
      const k = Math.min(1, dt / 48);
      mouseX = mouseX + (targetMX - mouseX) * k * 0.12;
      mouseY = mouseY + (targetMY - mouseY) * k * 0.12;
    }
    rafId = requestAnimationFrame(loop);
  }

  function stopLoop() {
    if (rafId) {
      try { cancelAnimationFrame(rafId); } catch (e) {}
      rafId = 0;
    }
  }

  function startLoop() {
    if (paused || mode !== "viva" || document.hidden || pausedByVisibility || pausedByBlur) return;
    if (!rafId) {
      lastDraw = 0;
      rafId = requestAnimationFrame(loop);
    }
  }

  function applyMode(next) {
    mode = next || "viva";
    docEl.setAttribute("data-atmos-modo", mode);
    root.setAttribute("data-modo", mode);
    if (mode !== "viva") {
      paused = true;
      stopLoop();
      if (ctx) ctx.clearRect(0, 0, W, H);
    } else {
      paused = false;
      startLoop();
    }
  }

  function pauseByHibernation(reason) {
    if (paused) return;
    paused = true;
    stopLoop();
    root.setAttribute("data-hibernando", "1");
    if (reason === "hidden") pausedByVisibility = true;
    if (reason === "blur") pausedByBlur = true;
    hiddenPauses++;
  }

  function resumeFromHibernation() {
    if (document.hidden || pausedByVisibility || pausedByBlur) return;
    if (mode !== "viva") return;
    if (paused) {
      paused = false;
      root.setAttribute("data-hibernando", "0");
      lastDraw = 0;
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
    targetMX = ((ev.clientX << 1) - W) / W;
    targetMY = ((ev.clientY << 1) - H) / H;
  }, { passive: true });
  window.addEventListener("resize", function () {
    initWorld();
    if (!paused) { paused = false; startLoop(); }
  });

  function syncAtmosMode() {
    const ativa = (store && store.get) ? (store.get("atmosfera_ativa") !== false) : true;
    const modo = ((store && store.get && store.get("atmosfera_modo")) || cfg.modo_padrao || "viva");
    if (!ativa) {
      applyMode(modo === "pergaminho" ? "pergaminho" : "estatico");
    } else {
      applyMode(modo === "pergaminho" ? "viva" : modo);
    }
  }
  initWorld();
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
        depthLevel: depthLevel, thinking: thinking, webPulse: webPulse, shieldPulse: shieldPulse
      };
    },
    setMode: applyMode,
    setThinking: setThinking,
    setDepth: setDepth,
    pulseWeb: function () { webPulse = 96; },
    shieldRipple: function () { shieldPulse = 84; }
  };
}
'''

PORTAL_ATMOS_CSS = r'''/* Portal-Atmos DeltaPhi — fundo vivo (Canvas2D + CSS GPU, zero WebGL, MUL=0 na fisica) */
.atmos-root { position: fixed; inset: 0; z-index: 0; overflow: hidden; pointer-events: none; user-select: none; -webkit-user-select: none;
  background: radial-gradient(1200px 600px at 50% 8%, rgba(30,41,59,0.9), #070b14 70%), linear-gradient(180deg, #060912 0%, #0a1220 55%, #071018 100%); }
.atmos-fundo { position: absolute; inset: 0;
  background: radial-gradient(900px 440px at 50% 28%, rgba(56,189,248,0.12), transparent 68%), radial-gradient(700px 360px at 78% 70%, rgba(129,140,248,0.10), transparent 70%), linear-gradient(180deg, #060a13 0%, #0a1524 58%, #061019 100%); }
.atmos-art { position: absolute; inset: -2%; background-image: var(--atmos-img, none); background-position: center center; background-size: cover; background-repeat: no-repeat;
  opacity: .86; filter: brightness(.78) saturate(1.08) contrast(1.02); transform: translate3d(0,0,0) scale(1.045); will-change: transform; transition: opacity .5s ease, filter .5s ease; }
.atmos-root.sem-imagem .atmos-art { opacity: 0; }
.atmos-nevoa { position: absolute; left: 50%; top: 4%; width: 72vw; height: 52vh; margin-left: -36vw; border-radius: 50%;
  background: radial-gradient(ellipse at center, rgba(125,211,252,0.16) 0%, rgba(129,140,248,0.08) 42%, rgba(15,23,42,0) 72%);
  filter: blur(10px); opacity: .75; transform-origin: 50% 50%; animation: atmosNebula 26s ease-in-out infinite; pointer-events: none; }
.atmos-brilho { position: absolute; left: -10%; right: -10%; bottom: -8%; height: 58%;
  background: radial-gradient(ellipse at 50% 74%, rgba(94,234,212,0.16) 0%, rgba(56,189,248,0.08) 38%, rgba(15,23,42,0) 72%);
  mix-blend-mode: screen; opacity: .65; animation: atmosBloom 18s ease-in-out infinite; pointer-events: none; }
.atmos-canvas { position: absolute; inset: 0; width: 100%; height: 100%; display: block; }
.atmos-vinheta { position: absolute; inset: 0; background: radial-gradient(120% 92% at 50% 42%, transparent 44%, rgba(4,8,16,0.44) 78%, rgba(2,5,10,0.78) 100%); pointer-events: none; }
@keyframes atmosNebula { 0%, 100% { opacity: .55; transform: translate3d(0,0,0) scale(1); } 50% { opacity: .86; transform: translate3d(1.4%, -0.8%, 0) scale(1.055); } }
@keyframes atmosBloom { 0%, 100% { opacity: .48; transform: translate3d(-1.2%, 0, 0) scale(1); } 50% { opacity: .76; transform: translate3d(1.2%, -1.4%, 0) scale(1.035); } }
html[data-atmos-modo="estatico"] .atmos-canvas { display: none; }
html[data-atmos-modo="estatico"] .atmos-nevoa, html[data-atmos-modo="estatico"] .atmos-brilho { animation: none; }
html[data-atmos-modo="estatico"] .atmos-art { transform: none; }
html[data-atmos-modo="pergaminho"] .atmos-root { display: none; }
@media (prefers-reduced-motion: reduce) { .atmos-nevoa, .atmos-brilho { animation: none; } }
'''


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
        meta[act.name] = {
            "rota": rota, "metodo": metodo,
            "periodo": int(periodo) if isinstance(periodo, (int, float)) and not isinstance(periodo, bool) else 0,
            "inicial": inicial,
            "ocupado": ocupado if isinstance(ocupado, str) else None,
            "otimista": otimista, "ao_vivo": ao_vivo,
            "campo": campo, "lista": lista,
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
            if otimista:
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
                lines.append(f"      const resposta = await api({json.dumps(metodo)}, {json.dumps(rota)}, _bodyOpt);")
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
                    f'    const resposta = await api({json.dumps(metodo)}, {json.dumps(rota)}, {body_js});'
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
    body_html = renderer.render(view.root, set())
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
    html = (
        "<!doctype html>\n"
        f'<html lang="pt-BR" data-tema="{_attr_escape(default_theme)}" data-atmos-modo="{_attr_escape(atmos_cfg["modo_padrao"]) if atmos_cfg else "off"}">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{html_escape(title)}</title>\n"
        '<link rel="stylesheet" href="portal.css">\n'
        "</head>\n<body>\n"
        f'{atmos_html}'
        f'<div id="portal-root" data-app="{_attr_escape(title)}">\n{body_html}\n</div>\n'
        '<script src="portal_delta.js"></script>\n'
        '<script src="portal.js"></script>\n'
        "</body>\n</html>\n"
    )
    css = _theme_css(portal) + BASE_CSS + "\n/* Estilos declarados no .ax */\n" + "\n\n".join(portal.styles) + "\n"
    if atmos_cfg:
        css += "\n/* Portal-Atmos deltaPhi */\n:root { --atmos-img: url('/assets/" + atmos_cfg["imagem"] + "'); }\n" + PORTAL_ATMOS_CSS + "\n"
    actions_js, actions_meta = _generate_actions_js(portal, state_names)
    portal_js = (
        PORTAL_JS_TEMPLATE
        .replace("__COMPILER__", COMPILER_VERSION)
        .replace("__INITIAL_STATE__", _js_json(initial_state))
        .replace("__ACTIONS_META__", _js_json(actions_meta))
        .replace("__ACTIONS_JS__", actions_js)
        .replace("__ACTIONS_JSON__", _js_json(actions_meta))
        .replace("__ATMOS_CONFIG__", _js_json(atmos_cfg))
        .replace("__ATMOS_JS__", PORTAL_ATMOS_JS)
    )
    # templates das demais visoes (opcional, uso futuro)
    extra_templates = []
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
