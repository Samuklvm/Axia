"""Verificador Estático de Segurança Física e Epistêmica — Axia v0.1.

Quatro verificadores centrais (com erros de compilação distintos):
  1. Proveniência: fluxo untrusted -> aplicar/trusted sem portão explícito
     (AxiaProvenanceError);
  2. Capacidade linear ProvaPortao: obrigatória, não fabricável, uso único
     (AxiaLinearCapabilityError);
  3. @no_mul/@cpu.q16(mul=0): sem *, /, % ou chamadas não certificadas
     (AxiaMulViolationError);
  4. Geometria: dimensões/espaços incompatíveis (AxiaGeometryError).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

from .ast_nodes import (
    ActionDecl, ActionRef, ActionStmt, Annotation, ArenaStmt, AssignStmt, BinOp, Block,
    Call, CallArg, CastExpr, ConstDecl, ContractDecl, EnumDecl, Expr, ExprStmt, ExternFnDecl,
    FnDecl, ForStmt, Hole, Ident, IfStmt, LetStmt, ListLiteral, Literal, MatchStmt, Member,
    Node, ObjectEntry, Paren, PortalDecl, Program, ResourceSpec, ReturnStmt, Stmt,
    StructDecl, ThemeDecl, TryExpr, TuplePattern, TypeAlias, TypeExpr, TypeParam,
    UIStateDecl, UnaryOp, ViewDecl, ViewElement, WhileStmt,
)

_UNSET = object()


class AxiaStaticError(Exception):
    error_kind = "AxiaStaticError"
    error_code = "AXIA-E1000"

    def __init__(self, message: str, node: Optional[Node] = None, *,
                 source_name: str = "<input>", error_code: Optional[str] = None) -> None:
        self.message = message
        self.node = node
        self.source_name = source_name or "<input>"
        if error_code:
            self.error_code = error_code
        line = getattr(node, "line", 0)
        col = getattr(node, "col", 0)
        source_line = getattr(node, "source_line", "")
        pointer = (" " * max(col - 1, 0)) + "^" if col else ""
        loc = f" ({self.source_name}:{line}:{col} / linha {line}, coluna {col})" if line else ""
        self.formatted = (f"[{self.error_code}] {self.error_kind}: {message}{loc}\n"
                          f"  {source_line.rstrip()}\n  {pointer}").rstrip()
        super().__init__(self.formatted)


def _levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        curr = [i] + [0] * len(b)
        for j, cb in enumerate(b, 1):
            cost = 0 if ca == cb else 1
            curr[j] = min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost)
        prev = curr
    return prev[-1]


def suggest_similar(name: str, candidates: Set[str] | List[str], max_dist: int = 2) -> List[str]:
    scored: List[Tuple[int, str]] = []
    lo = name.lower()
    for c in sorted(set(candidates)):
        d = _levenshtein(lo, c.lower())
        if 0 < d <= max_dist:
            scored.append((d, c))
    scored.sort(key=lambda x: (x[0], x[1]))
    return [c for _, c in scored[:3]]


class AxiaProvenanceError(AxiaStaticError):
    error_kind = "AxiaProvenanceError"


class AxiaLinearCapabilityError(AxiaStaticError):
    error_kind = "AxiaLinearCapabilityError"


class AxiaMulViolationError(AxiaStaticError):
    error_kind = "AxiaMulViolationError"


class AxiaGeometryError(AxiaStaticError):
    error_kind = "AxiaGeometryError"


class AxiaTypeError(AxiaStaticError):
    error_kind = "AxiaTypeError"


# ---------------------------------------------------------------------------
# Representação de tipos
# ---------------------------------------------------------------------------
@dataclass
class TypeInfo:
    base: str
    proxy: Optional[str] = None        # classe runtime: MemoriaVerbatim, EstadoDBSP, ...
    provenance: Optional[str] = "trusted"
    params: List[TypeParam] = field(default_factory=list)
    resources: List[str] = field(default_factory=list)

    def with_provenance(self, prov: str) -> "TypeInfo":
        return TypeInfo(self.base, self.proxy, prov, list(self.params), list(self.resources))

    def describe(self) -> str:
        s = self.base
        if self.params:
            parts = []
            for p in self.params:
                if p.kind == "kw":
                    parts.append(f"{p.name}={p.value}")
                elif p.type is not None:
                    if hasattr(p.type, "describe"):
                        parts.append(p.type.describe())  # type: ignore[union-attr]
                    else:
                        parts.append(_type_expr_str(p.type))
            s += "[" + "; ".join(parts) + "]"
        if self.provenance:
            s += f"[{self.provenance}]"
        if self.resources:
            s += " @" + " @".join(self.resources)
        return s


def _type_expr_str(te: TypeExpr) -> str:
    s = te.base
    if te.params:
        parts = []
        for p in te.params:
            if p.kind == "kw":
                parts.append(f"{p.name}={p.value}")
            elif p.type is not None:
                parts.append(_type_expr_str(p.type))
        s += "[" + "; ".join(parts) + "]"
    if te.provenance:
        s += f"[{te.provenance}]"
    if te.resources:
        s += " @" + " @".join(r.name for r in te.resources)
    return s


@dataclass
class GeometryInfo:
    space: str
    dim: Optional[int] = None
    params: Dict[str, Any] = field(default_factory=dict)


@dataclass
class LinearInfo:
    consumed: bool = False
    node: Optional[Node] = None
    name: str = ""


def _literal_value(expr: Expr) -> Any:
    if isinstance(expr, Literal):
        return expr.value
    if isinstance(expr, UnaryOp) and expr.op == "-" and isinstance(expr.operand, Literal):
        return -expr.operand.value
    if isinstance(expr, Ident):
        return expr.name
    return None


def _get_arg(call: Call, name: str) -> Optional[Expr]:
    for a in call.args:
        if a.name == name:
            return a.value
    return None


def _pos_args(call: Call) -> List[Expr]:
    return [a.value for a in call.args if a.name is None]


def _all_args(call: Call) -> Dict[str, Optional[Expr]]:
    out: Dict[str, Optional[Expr]] = {}
    pos = 0
    for a in call.args:
        if a.name is None:
            out[f"__pos{pos}"] = a.value
            pos += 1
        else:
            out[a.name] = a.value
    return out


def _callee_path(expr: Expr) -> List[str]:
    if isinstance(expr, Ident):
        return [expr.name]
    if isinstance(expr, Member):
        base = _callee_path(expr.obj)
        if base:
            return base + [expr.name]
    return []


# ---------------------------------------------------------------------------
# TypeExpr -> TypeInfo
# ---------------------------------------------------------------------------
class TypeChecker:
    NAMESPACES = {
        "memoria_verbatim", "fluxo_delta", "atrator", "portao", "ponte",
        "IntentDeltaParser", "ProvaPortao", "TaintGuard",
        "janela", "portal", "rede", "sistema", "semver", "registro",
        "gen6", "forge", "media", "win32",
    }
    SLOTS_REGISTRO = ("cortex", "reasoner", "memoria", "codec", "ferramentas")
    NO_MUL_BUILTIN_METHODS = {
        "abrir", "codificar_static", "topk_l1_avx2", "referencia_l1_bruta",
        "preparar_indice_l1", "topk_l1_preparado",
        "carregar_features", "gerar_consultas", "afirmar", "relatorio", "imprimir",
        "tamanho", "estatisticas", "hash_estado", "proveniencia",
    }
    NO_MUL_BUILTIN_GLOBALS = {
        "carregar_features", "gerar_consultas", "referencia_l1_bruta",
        "afirmar", "relatorio", "imprimir", "contem", "nao_contem",
    }

    GLOBAL_BUILTINS = {
        "afirmar", "relatorio", "imprimir", "print", "carregar_features",
        "gerar_consultas", "referencia_l1_bruta", "carregar_corpus_mini_trusted",
        "carregar_corpus_mini_untrusted", "criar_consulta", "contem", "nao_contem",
        "contem_literal", "texto", "inteiro", "real", "f64", "f32", "formatar_f64",
        "formatar_real", "sanitizar_texto", "json_campo", "json_escapar", "json_obj",
        "json_lista", "json_inserir", "json_valor_bruto", "json_mesclar", "json_itens",
        "json_chaves", "json_tem_campo", "subtexto", "substituir", "termina_com",
        "minusculo", "indice_de", "dividir", "tamanho_texto", "lista_obter",
        "lista_tamanho", "contar_lista", "lista_adicionar", "intervalo", "codigo_caractere",
        "caractere_codigo", "blake3_texto", "falhar", "argumentos", "comeca_com",
        "formatar_gb",
    }

    def __init__(self, source_name: str = "<input>") -> None:
        self.source_name = source_name or "<input>"
        self.aliases: Dict[str, TypeExpr] = {}
        self.functions: Dict[str, FnDecl] = {}
        self.externs: Dict[str, Any] = {}
        self.scopes: List[Dict[str, TypeInfo]] = []
        self.mutable: List[Dict[str, bool]] = []
        self.linear: Dict[str, LinearInfo] = {}
        self.current_no_mul = False
        self.current_fn: Optional[FnDecl] = None
        self.current_return_type: Optional[TypeInfo] = None
        self.portal_state_types: Dict[str, TypeInfo] = {}
        self.report = {
            "provenance_checked": 0, "linear_capabilities_checked": 0,
            "no_mul_functions": 0, "geometry_checked": 0, "functions_checked": 0,
        }

    # ----------------------------- utilitários de ambiente -----------------------------
    def push_scope(self) -> None:
        self.scopes.append({})
        self.mutable.append({})

    def pop_scope(self) -> None:
        self.scopes.pop()
        self.mutable.pop()

    def bind(self, name: str, t: TypeInfo, mutable: bool = False) -> None:
        self.scopes[-1][name] = t
        self.mutable[-1][name] = mutable

    def lookup(self, name: str) -> Optional[TypeInfo]:
        for sc in reversed(self.scopes):
            if name in sc:
                return sc[name]
        return None

    def is_mutable(self, name: str) -> bool:
        for sc in reversed(self.mutable):
            if name in sc:
                return sc[name]
        return False

    # ----------------------------- resolução de tipos -----------------------------
    def resolve_type(self, te: TypeExpr, depth: int = 0) -> TypeInfo:
        if depth > 20:
            raise AxiaTypeError("ciclo de aliases de tipo", te)
        if te.base in self.aliases and not te.params and te.provenance is None and not te.resources:
            target = self.aliases[te.base]
            return self.resolve_type(target, depth + 1)
        if te.base in self.aliases:
            target = self.aliases[te.base]
            merged = TypeInfo(
                base=target.base, proxy=None,
                provenance=te.provenance if te.provenance is not None else target.provenance,
                params=list(target.params) + list(te.params),
                resources=list(target.resources) + list(te.resources),
            )
            return merged
        prov = te.provenance
        params = te.params
        base = te.base
        proxy = None
        proxy_map = {
            "MemoriaVerbatim": "MemoriaVerbatim", "EstadoDBSP": "EstadoDBSP",
            "CortexQ16": "CortexQ16", "Portao": "Portao", "LLM": "LLM",
            "Parser": "Parser", "TaintGuard": "TaintGuard", "Fato": "Fato",
            "Resposta": "Resposta", "Consulta": "Consulta",
            "Registro": "Registro", "ServidorPortal": "ServidorPortal",
            "Caixa": "Caixa",
        }
        if base in proxy_map:
            proxy = proxy_map[base]
        # Lista[T][untrusted] propaga a proveniência externa ao elemento quando
        # o elemento não declara proveniência própria (ex.: Lista[Registro][untrusted]).
        if prov is not None and base in ("Lista", "Delta"):
            import copy as _copy
            adj = []
            for p in params:
                if p.kind == "type" and p.type is not None and p.type.provenance is None:
                    t2 = _copy.copy(p.type)
                    t2.provenance = prov
                    adj.append(TypeParam(kind="type", type=t2))
                else:
                    adj.append(p)
            params = adj
        # Lista[T] / Delta[T] herdam proveniência do elemento quando omitida
        if prov is None and base in ("Lista", "Delta", "Texto", "Tensor", "Resposta"):
            if base in ("Lista", "Delta"):
                inner = self._first_type_param(params)
                if inner is not None:
                    prov = self.resolve_type(inner, depth + 1).provenance
                else:
                    prov = "trusted"
            else:
                prov = "trusted"
        if prov is None:
            prov = "trusted"
        resources = [r.name for r in te.resources]
        return TypeInfo(base=base, proxy=proxy, provenance=prov, params=params, resources=resources)

    @staticmethod
    def _first_type_param(params: List[TypeParam]) -> Optional[TypeExpr]:
        for p in params:
            if p.kind == "type" and p.type is not None:
                return p.type
        return None

    @staticmethod
    def _kw_param(params: List[TypeParam], name: str) -> Any:
        for p in params:
            if p.kind == "kw" and p.name == name:
                return p.value
        return None

    def geometry_of(self, t: TypeInfo) -> Optional[GeometryInfo]:
        if t.base != "Tensor":
            return None
        inner_te = self._first_type_param(t.params)
        if inner_te is None:
            return None
        # geometria pode ser Q16[d=32], L1[d=32], Euclid[d=64], Poincare[c=0.05]
        g = inner_te
        if g.base in ("Q16", "L1", "Euclid", "Poincare", "Hiperbolico"):
            dim = self._kw_param(g.params, "d")
            params = {p.name: p.value for p in g.params if p.kind == "kw"}
            return GeometryInfo(space=g.base, dim=int(dim) if dim is not None else None, params=params)
        return None

    def element_type(self, t: TypeInfo) -> Optional[TypeInfo]:
        if t.base in ("Lista", "Delta"):
            inner = self._first_type_param(t.params)
            if inner is not None:
                return self.resolve_type(inner)
        return None

    # ----------------------------- erros e checagens -----------------------------
    def _prov_check(self, target: TypeInfo, source: TypeInfo, node: Node, context: str) -> None:
        self.report["provenance_checked"] += 1
        tp = target.provenance
        sp = source.provenance or "trusted"
        if tp == "trusted" and sp == "untrusted":
            raise AxiaProvenanceError(
                f"fluxo [untrusted] para contexto [trusted] bloqueado em {context} "
                f"(origem {source.describe()} -> destino {target.describe()})", node)

    def _geometry_check(self, target: TypeInfo, source: TypeInfo, node: Node, context: str) -> None:
        tg = self.geometry_of(target)
        sg = self.geometry_of(source)
        if tg is None or sg is None:
            return
        self.report["geometry_checked"] += 1
        if tg.dim is not None and sg.dim is not None and tg.dim != sg.dim:
            raise AxiaGeometryError(
                f"dimensoes incompativeis em {context}: esperado d={tg.dim}, recebido d={sg.dim} "
                f"({source.describe()} -> {target.describe()})", node)
        # espaços hiperbólico vs euclidiano não se misturam sem projeção explícita
        hyper = {"Poincare", "Hiperbolico"}
        if (tg.space in hyper) != (sg.space in hyper):
            raise AxiaGeometryError(
                f"espacos geometricos incompativeis em {context}: {tg.space} vs {sg.space} "
                f"(use projecao explicita)", node)

    def check_assignable(self, target: TypeInfo, source: TypeInfo, node: Node, context: str) -> TypeInfo:
        self._prov_check(target, source, node, context)
        self._geometry_check(target, source, node, context)
        if source.base == "?":
            return target  # buraco de sintese ?? compativel com qualquer tipo esperado
        # comparação de bases (aliases já resolvidos)
        if target.base != source.base:
            # Inteiro/i64 e Real/f64/f32 são compatíveis numericamente
            if {target.base, source.base} <= {"Inteiro", "i64", "Real", "f64", "f32"}:
                return target
            raise AxiaTypeError(
                f"tipos incompativeis em {context}: esperado {target.describe()}, recebido {source.describe()}", node)
        # Lista/Delta: checa elemento recursivamente (proveniência/geometria)
        if target.base in ("Lista", "Delta"):
            te = self.element_type(target)
            se = self.element_type(source)
            if te is not None and se is not None:
                self.check_assignable(te, se, node, context + ".elemento")
        return target

    # ----------------------------- ponto de entrada -----------------------------
    def check_program(self, program: Program) -> Dict[str, Any]:
        self.enums: Dict[str, EnumDecl] = {}
        self.structs: Dict[str, StructDecl] = {}
        self.contracts: Dict[str, ContractDecl] = {}
        for en in getattr(program, "enums", []) or []:
            if en.name in self.enums:
                raise AxiaTypeError(f"enum duplicado: {en.name}", en)
            self.enums[en.name] = en
        for st_decl in getattr(program, "structs", []) or []:
            if st_decl.name in self.structs:
                raise AxiaTypeError(f"estrutura duplicada: {st_decl.name}", st_decl)
            self.structs[st_decl.name] = st_decl
        for ct_decl in getattr(program, "contracts", []) or []:
            if ct_decl.name in self.contracts:
                raise AxiaTypeError(f"contrato duplicado: {ct_decl.name}", ct_decl)
            self.contracts[ct_decl.name] = ct_decl
        for ta in program.types:
            self.aliases[ta.name] = ta.type_expr
        # valida aliases
        self.enums: Dict[str, EnumDecl] = {}
        self.structs: Dict[str, StructDecl] = {}
        self.contracts: Dict[str, ContractDecl] = {}
        for en in getattr(program, "enums", []) or []:
            if en.name in self.enums:
                raise AxiaTypeError(f"enum duplicado: {en.name}", en)
            self.enums[en.name] = en
        for st_decl in getattr(program, "structs", []) or []:
            if st_decl.name in self.structs:
                raise AxiaTypeError(f"estrutura duplicada: {st_decl.name}", st_decl)
            self.structs[st_decl.name] = st_decl
        for ct_decl in getattr(program, "contracts", []) or []:
            if ct_decl.name in self.contracts:
                raise AxiaTypeError(f"contrato duplicado: {ct_decl.name}", ct_decl)
            self.contracts[ct_decl.name] = ct_decl
        for ta in program.types:
            self.resolve_type(ta.type_expr)
        for ext in getattr(program, "externs", []) or []:
            if ext.name in self.externs:
                raise AxiaTypeError(f"extern duplicado: {ext.name}", ext)
            self.externs[ext.name] = ext
        for fn in program.functions:
            if fn.name in self.functions:
                raise AxiaTypeError(f"funcao duplicada: {fn.name}", fn)
            self.functions[fn.name] = fn
        # constantes
        self.push_scope()
        for en_name, en_decl in self.enums.items():
            self.bind(en_name, TypeInfo("EnumNamespace", proxy=en_name, provenance="trusted"), mutable=False)
            for v in en_decl.variants:
                self.bind(v.name, TypeInfo(en_name, proxy=en_name, provenance="trusted"), mutable=False)
        for st_name in self.structs:
            self.bind(st_name, TypeInfo(st_name, proxy="Struct", provenance="trusted"), mutable=False)
        for c in program.consts:
            t = self.resolve_type(c.type_expr)
            src = self.infer_expr(c.value, {})
            self.check_assignable(t, src, c, f"const {c.name}")
            self.bind(c.name, t, mutable=False)
        # assinaturas das funções
        fn_types: Dict[str, Tuple[List[TypeInfo], TypeInfo]] = {}
        for fn in program.functions:
            pt = [self.resolve_type(p.type_expr) for p in fn.params]
            rt = self.resolve_type(fn.return_type) if fn.return_type is not None else TypeInfo("Unit")
            fn_types[fn.name] = (pt, rt)
            if self.is_no_mul_fn(fn):
                self.report["no_mul_functions"] += 1
        # checa corpos
        for fn in program.functions:
            self.check_function(fn, fn_types)
        portal_reports = []
        for portal in getattr(program, "portals", []) or []:
            portal_reports.append(self.check_portal(portal))
        self.pop_scope()
        self.report["functions_checked"] = len(program.functions)
        self.report["functions"] = [f.name for f in program.functions]
        self.report["types"] = sorted(self.aliases.keys())
        if portal_reports:
            self.report["portal"] = portal_reports[0] if len(portal_reports) == 1 else portal_reports
            self.report["portal_checked"] = len(portal_reports)
        self.report["ok"] = True
        return dict(self.report)

    # =====================================================================
    # Dialeto Portal (Camada +5): verificacoes estaticas ineditas
    # =====================================================================
    PORTAL_THEME_COLOR_PREFIXES = ("cor", "color")
    PORTAL_THEME_FONT_PREFIXES = ("fonte", "font", "tipografia")
    PORTAL_THEME_RADIUS_PREFIXES = ("raio", "radius")
    PORTAL_THEME_SPACE_PREFIXES = ("espaco", "spacing")
    PORTAL_THEME_SHADOW_PREFIXES = ("sombra", "shadow")
    PORTAL_THEME_SCALARS = {
        "modo", "mode", "linha", "leitura", "transicao", "transition",
        "blur", "largura", "altura", "peso", "letter_spacing",
    }
    PORTAL_ELEMENTS = {
        "coluna", "linha", "painel", "cartao", "texto", "botao", "campo",
        "lista", "codigo", "pilula", "divisor", "icone", "markdown",
        "detalhes", "texto_seguro", "cartao_fonte", "html_cru",
    }
    PORTAL_COLOR_STARTS = (
        "#", "rgb(", "rgba(", "hsl(", "hsla(", "var(", "linear-gradient(",
        "radial-gradient(", "conic-gradient(", "color-mix(",
    )

    @staticmethod
    def _portal_literal(expr: Optional[Expr]) -> Any:
        if expr is None:
            return _UNSET
        if isinstance(expr, Paren):
            return TypeChecker._portal_literal(expr.inner)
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
                v = TypeChecker._portal_literal(e)
                if v is _UNSET:
                    return _UNSET
                out.append(v)
            return out
        return _UNSET

    def check_portal(self, portal: PortalDecl) -> Dict[str, Any]:
        stats: Dict[str, Any] = {
            "nome": portal.name, "temas": 0, "atmosferas": 0, "estados": 0, "acoes": 0,
            "visoes": 0, "nos": 0, "tokens_design": 0,
            "checks_proveniencia": 0, "checks_portao": 0,
            "tema_padrao": portal.default_theme or "",
        }
        if not portal.name:
            raise AxiaTypeError("portal exige nome", portal)
        if not portal.themes:
            raise AxiaTypeError(f"portal '{portal.name}' exige ao menos um bloco tema", portal)
        theme_names = set()
        for th in portal.themes:
            if not th.name:
                raise AxiaTypeError("tema sem nome", th)
            if th.name in theme_names:
                raise AxiaTypeError(f"tema duplicado: {th.name}", th)
            theme_names.add(th.name)
            mode = str(th.mode).lower()
            if mode == "escuro":
                mode = "dark"
            elif mode == "claro":
                mode = "light"
            if mode not in ("dark", "light"):
                raise AxiaTypeError(
                    f"tema '{th.name}': modo deve ser dark ou light, recebido {th.mode!r}", th)
            n_tokens = 0
            for key, val in th.tokens.items():
                prefix = key.split(".")[0]
                if key in ("modo", "mode"):
                    mv = str(val).lower()
                    if mv not in ("dark", "light", "escuro", "claro"):
                        raise AxiaTypeError(
                            f"tema '{th.name}': token modo invalido {val!r} (use dark/light)", th)
                    n_tokens += 1
                    continue
                if prefix in self.PORTAL_THEME_COLOR_PREFIXES:
                    if not isinstance(val, str) or not val.strip().lower().startswith(self.PORTAL_COLOR_STARTS):
                        raise AxiaTypeError(
                            f"tema '{th.name}': token de cor invalido {key}={val!r}", th)
                elif prefix in self.PORTAL_THEME_FONT_PREFIXES:
                    if not isinstance(val, str) or not val.strip():
                        raise AxiaTypeError(
                            f"tema '{th.name}': token de tipografia invalido {key}={val!r}", th)
                elif prefix in (self.PORTAL_THEME_RADIUS_PREFIXES + self.PORTAL_THEME_SPACE_PREFIXES):
                    if isinstance(val, bool) or not isinstance(val, (str, int, float)):
                        raise AxiaTypeError(
                            f"tema '{th.name}': token de raio/espacamento invalido {key}={val!r}", th)
                elif prefix in self.PORTAL_THEME_SHADOW_PREFIXES:
                    if not isinstance(val, str) or not val.strip():
                        raise AxiaTypeError(
                            f"tema '{th.name}': token de sombra invalido {key}={val!r}", th)
                elif key in self.PORTAL_THEME_SCALARS or prefix in self.PORTAL_THEME_SCALARS:
                    if isinstance(val, bool) or not isinstance(val, (str, int, float)):
                        raise AxiaTypeError(
                            f"tema '{th.name}': token escalar invalido {key}={val!r}", th)
                else:
                    raise AxiaTypeError(
                        f"tema '{th.name}': token de design nao tipado/desconhecido: {key!r}", th)
                n_tokens += 1
            if n_tokens == 0:
                raise AxiaTypeError(f"tema '{th.name}' sem tokens de design", th)
            stats["temas"] += 1
            stats["tokens_design"] += n_tokens
        if portal.default_theme and portal.default_theme not in theme_names:
            raise AxiaTypeError(
                f"tema_padrao '{portal.default_theme}' nao existe (temas: {sorted(theme_names)})", portal)
        if not portal.default_theme:
            stats["tema_padrao"] = portal.themes[0].name

        # atmosfera declarativa (Portal-Atmos): fundo vivo MUL=0
        atmos_names = set()
        for at in getattr(portal, "atmosferas", []) or []:
            if not at.name:
                raise AxiaTypeError("atmosfera sem nome", at)
            if at.name in atmos_names:
                raise AxiaTypeError(f"atmosfera duplicada: {at.name}", at)
            atmos_names.add(at.name)
            cfg = at.config or {}
            if "imagem" in cfg:
                img = cfg["imagem"]
                if not isinstance(img, str) or not img.strip():
                    raise AxiaTypeError(f"atmosfera '{at.name}': imagem deve ser arquivo texto", at)
                if ".." in img or "/" in img or "\\" in img or "://" in img or not img.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
                    raise AxiaTypeError(f"atmosfera '{at.name}': imagem invalida {img!r}", at)
            fis = cfg.get("fisica", "mul0_ponto_fixo")
            if not isinstance(fis, str) or fis not in ("mul0_ponto_fixo", "mul0", "none"):
                raise AxiaTypeError(f"atmosfera '{at.name}': fisica invalida {fis!r} (use mul0_ponto_fixo)", at)
            if "hibernar_zero_delta" in cfg and not isinstance(cfg["hibernar_zero_delta"], bool):
                raise AxiaTypeError(f"atmosfera '{at.name}': hibernar_zero_delta deve ser booleano", at)
            for nk, lo, hi in (("particulas", 0, 64), ("estrelas", 0, 140), ("parallax_px", 0, 8)):
                if nk in cfg:
                    vv = cfg[nk]
                    if isinstance(vv, bool) or not isinstance(vv, (int, float)) or not (lo <= vv <= hi):
                        raise AxiaTypeError(f"atmosfera '{at.name}': {nk} fora do intervalo [{lo},{hi}]", at)
            for ck in ("cor_ouro", "cor_ciano"):
                if ck in cfg:
                    cv = cfg[ck]
                    if not isinstance(cv, str) or not cv.strip().startswith("#"):
                        raise AxiaTypeError(f"atmosfera '{at.name}': {ck} deve ser hex #RRGGBB", at)
            stats["atmosferas"] += 1

        # estado_ui reativo
        self.portal_state_types = {}
        seen_states = set()
        for st in portal.states:
            if not st.name or st.name in seen_states:
                raise AxiaTypeError(f"estado_ui duplicado ou vazio: {st.name!r}", st)
            seen_states.add(st.name)
            t = self.resolve_type(st.type_expr)
            src = self.infer_expr(st.value, {})
            self.check_assignable(t, src, st, f"estado_ui {st.name}")
            lit = self._portal_literal(st.value)
            if lit is _UNSET:
                raise AxiaTypeError(
                    f"estado_ui '{st.name}': valor inicial deve ser literal serializavel", st)
            self.portal_state_types[st.name] = t
            self.bind(st.name, t, mutable=True)
            stats["estados"] += 1
        if not portal.states:
            raise AxiaTypeError(f"portal '{portal.name}' exige ao menos um estado_ui", portal)

        # acoes de UI (checagem de ProvaPortao em estado.aplicar)
        action_names = set()
        for act in portal.actions:
            if not act.name or act.name in action_names:
                raise AxiaTypeError(f"acao duplicada ou vazia: {act.name!r}", act)
            action_names.add(act.name)
        for act in portal.actions:
            self.check_portal_action(act, portal, action_names, stats)
            stats["acoes"] += 1

        # visoes: anti-XSS por proveniencia + referencias de acao/estado
        view_names = set()
        for vd in portal.views:
            if not vd.name or vd.name in view_names:
                raise AxiaTypeError(f"visao duplicada ou vazia: {vd.name!r}", vd)
            view_names.add(vd.name)
            stats["visoes"] += 1
            self.push_scope()
            scope_vars: Dict[str, TypeInfo] = {}
            for p in vd.params:
                if p.name in scope_vars:
                    raise AxiaTypeError(f"visao '{vd.name}': parametro duplicado '{p.name}'", p)
                pt = self.resolve_type(p.type_expr)
                scope_vars[p.name] = pt
                self.bind(p.name, pt, mutable=False)
            for sname in self.portal_state_types:
                scope_vars.setdefault(sname, self.portal_state_types[sname])
            if vd.root is None:
                self.pop_scope()
                raise AxiaTypeError(f"visao '{vd.name}' sem arvore de elementos", vd)
            self.check_view_element(vd.root, scope_vars, action_names, stats)
            self.pop_scope()
        if not portal.views:
            raise AxiaTypeError(f"portal '{portal.name}' exige ao menos uma visao", portal)
        return stats

    def check_portal_action(self, act: ActionDecl, portal: PortalDecl,
                            action_names: Set[str], stats: Dict[str, Any]) -> None:
        if act.provenance not in ("trusted", "untrusted"):
            raise AxiaTypeError(
                f"acao '{act.name}': proveniencia deve ser [trusted] ou [untrusted]", act)
        attrs_lit: Dict[str, Any] = {}
        for k, v in act.attrs.items():
            lit = self._portal_literal(v)
            if lit is _UNSET:
                raise AxiaTypeError(f"acao '{act.name}': atributo '{k}' deve ser literal", act)
            attrs_lit[k] = lit
        rota = attrs_lit.get("rota", attrs_lit.get("route"))
        if rota is not None:
            if not isinstance(rota, str) or not rota.startswith("/api/"):
                raise AxiaTypeError(
                    f"acao '{act.name}': rota deve comecar com /api/ (recebido {rota!r})", act)
        metodo = attrs_lit.get("metodo", attrs_lit.get("method"))
        if metodo is not None and str(metodo).upper() not in ("GET", "POST", "PUT", "DELETE", "PATCH"):
            raise AxiaTypeError(f"acao '{act.name}': metodo HTTP invalido {metodo!r}", act)
        periodo = attrs_lit.get("periodo", attrs_lit.get("intervalo_ms", attrs_lit.get("period_ms")))
        if periodo is not None and (isinstance(periodo, bool) or not isinstance(periodo, (int, float)) or periodo < 0):
            raise AxiaTypeError(f"acao '{act.name}': periodo invalido {periodo!r}", act)
        for entry in act.corpo:
            self._check_action_expr(entry.value)
        for st in list(act.executar) + list(act.ao_sucesso) + list(act.ao_erro):
            if isinstance(st, ActionStmt):
                if st.kind == "chamar":
                    if st.target not in action_names and st.target != act.name:
                        raise AxiaTypeError(
                            f"acao '{act.name}': chamar acao inexistente '{st.target}'", st)
                else:
                    self._check_action_expr(st.expr)
                if st.target and st.kind != "chamar":
                    root = st.target.split(".")[0]
                    if root == "estado":
                        parts = st.target.split(".")
                        if len(parts) < 2 or parts[1] not in self.portal_state_types:
                            raise AxiaTypeError(
                                f"acao '{act.name}': estado_ui inexistente '{st.target}'", st)
                    elif root not in self.portal_state_types and root not in ("resposta",):
                        raise AxiaTypeError(
                            f"acao '{act.name}': estado_ui inexistente '{st.target}'", st)
            else:
                self._check_action_apply_gate(st, act, stats)
                self._check_action_expr(st)

    def _check_action_expr(self, expr: Any) -> Optional[str]:
        """Valida identificadores de expressao de acao (permissivo com resposta.*)."""
        if expr is None:
            return None
        if isinstance(expr, ActionRef):
            return "trusted"
        if isinstance(expr, Literal):
            return "trusted"
        if isinstance(expr, Paren):
            return self._check_action_expr(expr.inner)
        if isinstance(expr, Ident):
            if expr.name in self.portal_state_types or expr.name in ("resposta", "estado"):
                return self.portal_state_types.get(expr.name, TypeInfo("Texto")).provenance or "trusted"
            return "trusted"
        if isinstance(expr, Member):
            return self._check_action_expr(expr.obj)
        if isinstance(expr, UnaryOp):
            return self._check_action_expr(expr.operand)
        if isinstance(expr, BinOp):
            self._check_action_expr(expr.left)
            return self._check_action_expr(expr.right)
        if isinstance(expr, ListLiteral):
            for e in expr.elements:
                self._check_action_expr(e)
            return "trusted"
        if isinstance(expr, Call):
            for a in expr.args:
                self._check_action_expr(a.value)
            return "trusted"
        if isinstance(expr, ActionStmt):
            return self._check_action_expr(expr.expr)
        # Statements normais dentro de executar { ... }
        if isinstance(expr, ExprStmt):
            return self._check_action_expr(expr.expr)
        if isinstance(expr, LetStmt):
            return self._check_action_expr(expr.init)
        if isinstance(expr, AssignStmt):
            return self._check_action_expr(expr.value)
        if isinstance(expr, Block):
            for st in expr.statements:
                self._check_action_expr(st)
            return "trusted"
        if isinstance(expr, ReturnStmt):
            return self._check_action_expr(expr.value)
        return "trusted"

    def _walk_apply_calls(self, node: Any):
        if node is None:
            return
        if isinstance(node, Call):
            path = _callee_path(node.callee)
            if len(path) >= 2 and path[-1] == "aplicar":
                yield node
            for a in node.args:
                yield from self._walk_apply_calls(a.value)
            return
        if isinstance(node, ActionStmt):
            yield from self._walk_apply_calls(node.expr)
            return
        if isinstance(node, ExprStmt):
            yield from self._walk_apply_calls(node.expr)
            return
        if isinstance(node, LetStmt):
            yield from self._walk_apply_calls(node.init)
            return
        if isinstance(node, AssignStmt):
            yield from self._walk_apply_calls(node.value)
            return
        if isinstance(node, Block):
            for st in node.statements:
                yield from self._walk_apply_calls(st)
            return
        if isinstance(node, IfStmt):
            yield from self._walk_apply_calls(node.cond)
            yield from self._walk_apply_calls(node.then_block)
            yield from self._walk_apply_calls(node.else_branch)
            return
        if isinstance(node, ForStmt):
            yield from self._walk_apply_calls(node.body)
            return
        if isinstance(node, ReturnStmt):
            yield from self._walk_apply_calls(node.value)
            return
        if isinstance(node, BinOp):
            yield from self._walk_apply_calls(node.left)
            yield from self._walk_apply_calls(node.right)
            return
        if isinstance(node, UnaryOp):
            yield from self._walk_apply_calls(node.operand)
            return
        if isinstance(node, Paren):
            yield from self._walk_apply_calls(node.inner)
            return
        if isinstance(node, Member):
            yield from self._walk_apply_calls(node.obj)
            return

    def _check_action_apply_gate(self, node: Any, act: ActionDecl, stats: Dict[str, Any]) -> None:
        for call in self._walk_apply_calls(node):
            stats["checks_portao"] += 1
            self.report["linear_capabilities_checked"] += 1
            pos = _pos_args(call)
            proof_expr = pos[1] if len(pos) >= 2 else None
            # aceita apenas variavel ligada a ProvaPortao (let prova = ...) ou
            # prova explicita inline; nunca fabrica capacidade.
            proof_ok = False
            if isinstance(proof_expr, Ident):
                t = self.lookup(proof_expr.name)
                proof_ok = t is not None and t.base == "ProvaPortao"
            elif isinstance(proof_expr, Call):
                path = _callee_path(proof_expr.callee)
                proof_ok = bool(path and path[-1] == "aprovar" and len(path) >= 2 and path[-2] == "gate")
            if not proof_ok or act.provenance == "untrusted":
                self.report["provenance_checked"] += 1
                if act.provenance == "untrusted":
                    raise AxiaProvenanceError(
                        f"acao [untrusted] '{act.name}' nao pode invocar estado.aplicar sem "
                        f"ProvaPortao valida (use gate.taint_guard.bloquear)", call)
                raise AxiaLinearCapabilityError(
                    f"acao '{act.name}': estado.aplicar exige ProvaPortao como segundo argumento", call)
            self._check_action_expr(proof_expr)

    def _expr_prov_view(self, expr: Expr, scope_vars: Dict[str, TypeInfo],
                        action_names: Set[str]) -> str:
        """Proveniencia de expressao de visao + validacao de raizes/acoes.
        Retorna 'trusted' ou 'untrusted'."""
        if isinstance(expr, Paren):
            return self._expr_prov_view(expr.inner, scope_vars, action_names)
        if isinstance(expr, Literal):
            return "trusted"
        if isinstance(expr, ActionRef):
            if expr.name not in action_names:
                raise AxiaTypeError(f"acao referenciada inexistente: @{expr.name}", expr)
            return "trusted"
        if isinstance(expr, Ident):
            if expr.name in ("trusted", "untrusted"):
                return "trusted"
            if expr.name in scope_vars:
                return scope_vars[expr.name].provenance or "trusted"
            t = self.lookup(expr.name)
            if t is not None:
                return t.provenance or "trusted"
            raise AxiaTypeError(f"variavel nao definida na visao: {expr.name}", expr)
        if isinstance(expr, Member):
            if isinstance(expr.obj, Ident) and expr.obj.name == "estado":
                if expr.name not in self.portal_state_types:
                    raise AxiaTypeError(f"estado_ui nao declarado: {expr.name}", expr)
                return self.portal_state_types[expr.name].provenance or "trusted"
            return self._expr_prov_view(expr.obj, scope_vars, action_names)
        if isinstance(expr, UnaryOp):
            return self._expr_prov_view(expr.operand, scope_vars, action_names)
        if isinstance(expr, BinOp):
            lp = self._expr_prov_view(expr.left, scope_vars, action_names)
            rp = self._expr_prov_view(expr.right, scope_vars, action_names)
            return "untrusted" if "untrusted" in (lp, rp) else "trusted"
        if isinstance(expr, ListLiteral):
            provs = [self._expr_prov_view(e, scope_vars, action_names) for e in expr.elements]
            return "untrusted" if "untrusted" in provs else "trusted"
        if isinstance(expr, Call):
            path = _callee_path(expr.callee)
            name = path[-1] if path else ""
            if len(path) == 1 and name in ("texto_seguro", "cartao_fonte"):
                for a in expr.args:
                    self._expr_prov_view(a.value, scope_vars, action_names)
                return "trusted"
            if len(path) == 1 and name == "html_cru":
                provs = [self._expr_prov_view(a.value, scope_vars, action_names) for a in expr.args]
                if "untrusted" in provs:
                    self.report["provenance_checked"] += 1
                    raise AxiaProvenanceError(
                        "dado [untrusted] bloqueado em html_cru(...): use texto_seguro(...) "
                        "ou cartao_fonte(...)", expr)
                return "trusted"
            if len(path) == 1 and name in self.functions:
                for a in expr.args:
                    self._expr_prov_view(a.value, scope_vars, action_names)
                fn = self.functions.get(name)
                if fn is not None and fn.return_type is not None:
                    rt = self.resolve_type(fn.return_type)
                    return rt.provenance or "trusted"
                return "trusted"
            raise AxiaTypeError(f"chamada nao permitida em visao: {'.'.join(path) or '?'}", expr)
        raise AxiaTypeError(f"expressao invalida em visao: {type(expr).__name__}", expr)

    def check_view_element(self, el: ViewElement, scope_vars: Dict[str, TypeInfo],
                           action_names: Set[str], stats: Dict[str, Any]) -> None:
        stats["nos"] += 1
        if el.tag not in self.PORTAL_ELEMENTS:
            raise AxiaTypeError(
                f"elemento de visao desconhecido: '{el.tag}' (permitidos: "
                f"{', '.join(sorted(self.PORTAL_ELEMENTS))})", el)
        allowed_untrusted = el.tag in ("texto_seguro", "cartao_fonte")
        for pname, expr in el.props.items():
            if isinstance(expr, ActionRef):
                if not pname.startswith("ao_"):
                    raise AxiaTypeError(
                        f"@acao so pode ser usada em props de evento ao_* (recebido em '{pname}')", expr)
                if expr.name not in action_names:
                    raise AxiaTypeError(f"acao referenciada inexistente: @{expr.name}", expr)
                continue
            if pname in ("como",):
                ok_name = (
                    (isinstance(expr, Literal) and expr.kind == "str" and bool(expr.value))
                    or (isinstance(expr, Ident) and bool(expr.name))
                )
                if not ok_name:
                    raise AxiaTypeError(
                        "prop 'como' espera nome do item de loop (ex.: como=\"msg\" ou como=msg)", el)
                continue
            if pname == "classe_se":
                if not (isinstance(expr, Literal) and expr.kind == "str" and ":" in expr.value):
                    raise AxiaTypeError("prop 'classe_se' espera string 'classe:condicao'", el)
                continue
            if pname in ("estatistica", "formato", "tipo", "icone", "nome", "dominio"):
                if not isinstance(expr, Literal):
                    # permite binding de icone etc? nao: literal
                    self._expr_prov_view(expr, scope_vars, action_names)
                continue
            prov = self._expr_prov_view(expr, scope_vars, action_names)
            if prov == "untrusted" and not allowed_untrusted:
                self.report["provenance_checked"] += 1
                stats["checks_proveniencia"] += 1
                extra = " (html_cru proibido para [untrusted])" if el.tag == "html_cru" else ""
                raise AxiaProvenanceError(
                    f"dado [untrusted] bloqueado em <{el.tag} {pname}=...>{extra}: "
                    f"use texto_seguro(...) ou cartao_fonte(...)", expr)
            if pname.startswith("ao_") and not isinstance(expr, ActionRef):
                # aceita tambem identificador simples como nome da acao
                if isinstance(expr, Ident) and expr.name in action_names:
                    continue
                raise AxiaTypeError(f"prop de evento '{pname}' espera @acao", el)
        for expr in el.pos_args:
            if isinstance(expr, ActionRef):
                raise AxiaTypeError("@acao deve ser usada em prop nomeada ao_*", expr)
            prov = self._expr_prov_view(expr, scope_vars, action_names)
            if prov == "untrusted" and not allowed_untrusted:
                self.report["provenance_checked"] += 1
                stats["checks_proveniencia"] += 1
                extra = " (html_cru proibido para [untrusted])" if el.tag == "html_cru" else ""
                raise AxiaProvenanceError(
                    f"dado [untrusted] bloqueado em <{el.tag}(...)>{extra}: "
                    f"use texto_seguro(...) ou cartao_fonte(...)", expr)
        if el.tag == "lista":
            if "origem" not in el.props:
                raise AxiaTypeError("elemento lista exige prop 'origem'", el)
        child_scope = dict(scope_vars)
        if el.tag == "lista":
            como = "item"
            if "como" in el.props:
                ce = el.props["como"]
                if isinstance(ce, Literal) and ce.kind == "str":
                    como = str(ce.value)
                elif isinstance(ce, Ident):
                    como = ce.name
            child_scope[como] = TypeInfo("Texto", provenance="trusted")
        for child in el.children:
            self.check_view_element(child, child_scope, action_names, stats)

    def is_no_mul_fn(self, fn: FnDecl) -> bool:
        for ann in fn.annotations:
            if ann.name == "no_mul":
                return True
            if ann.name.startswith("cpu.q16"):
                for a in ann.args:
                    if a.name == "mul" and _literal_value(a.value) == 0:
                        return True
        if fn.return_type is not None:
            for r in fn.return_type.resources:
                if r.name == "no_mul":
                    return True
                if r.name.startswith("cpu.q16"):
                    for a in r.args:
                        if a.name == "mul" and _literal_value(a.value) == 0:
                            return True
        return False

    def check_function(self, fn: FnDecl, fn_types: Dict[str, Tuple[List[TypeInfo], TypeInfo]]) -> None:
        self.current_fn = fn
        self.current_no_mul = self.is_no_mul_fn(fn)
        self.linear = {}
        self.push_scope()
        pt, rt = fn_types[fn.name]
        self.current_return_type = rt
        for p, t in zip(fn.params, pt):
            self.bind(p.name, t, mutable=False)
        self.check_block(fn.body)
        # uso linear estrito: toda ProvaPortao deve ser consumida exatamente uma vez
        for name, info in self.linear.items():
            if not info.consumed:
                raise AxiaLinearCapabilityError(
                    f"ProvaPortao '{name}' nao foi consumida (uso linear estrito)", info.node)
        self.pop_scope()
        self.current_no_mul = False
        self.current_fn = None
        self.current_return_type = None

    def check_block(self, block: Block) -> Optional[TypeInfo]:
        self.push_scope()
        last: Optional[TypeInfo] = None
        for st in block.statements:
            last = self.check_stmt(st)
        self.pop_scope()
        return last

    # ----------------------------- statements -----------------------------
    def check_stmt(self, st: Stmt) -> Optional[TypeInfo]:
        if isinstance(st, LetStmt):
            init_t = self.infer_expr(st.init, {})
            declared = self.resolve_type(st.type_expr) if st.type_expr is not None else None
            if declared is not None:
                # v0.8: verificacao de tipo refinado de faixa (ex.: Inteiro[0..895] / u32[0..895])
                if isinstance(st.init, Literal) and st.init.kind in ("int", "float"):
                    for p in declared.params:
                        if p.kind == "range" and isinstance(p.value, tuple) and len(p.value) == 2:
                            lo, hi = p.value
                            if not (lo <= st.init.value <= hi):
                                raise AxiaTypeError(
                                    f"valor {st.init.value} fora da faixa refinada [{lo}..{hi}] para {declared.base}",
                                    st,
                                    error_code="AXIA-E2040",
                                )
                final_t = self.check_assignable(declared, init_t, st, f"let {st.pattern if isinstance(st.pattern, str) else 'pattern'}")
            else:
                final_t = init_t
            if isinstance(st.pattern, TuplePattern):
                # destructuring simples: Lista[T] -> cada nome recebe T; tupla de tipos -> inferido
                elem = self.element_type(final_t) or TypeInfo("Inteiro", provenance="trusted")
                for name in st.pattern.names:
                    self.bind(name, elem, mutable=st.mutable)
            elif isinstance(st.pattern, str):
                self.bind(st.pattern, final_t, mutable=st.mutable)
                if final_t.base == "ProvaPortao":
                    self.report["linear_capabilities_checked"] += 1
                    self.linear[st.pattern] = LinearInfo(consumed=False, node=st, name=st.pattern)
            else:
                raise AxiaTypeError("pattern de let invalido", st)
            return None
        if isinstance(st, AssignStmt):
            if not isinstance(st.target, Ident):
                raise AxiaTypeError("atribuicao suportada apenas em variavel simples", st)
            name = st.target.name
            cur = self.lookup(name)
            if cur is None:
                raise AxiaTypeError(f"variavel nao definida: {name}", st)
            if not self.is_mutable(name):
                raise AxiaTypeError(f"variavel imutavel '{name}' (use mut/var para reatribuir)", st)
            val_t = self.infer_expr(st.value, {})
            self.check_assignable(cur, val_t, st, f"atribuicao a {name}")
            return None
        if isinstance(st, IfStmt):
            self.infer_expr(st.cond, {})
            self.check_block(st.then_block)
            if isinstance(st.else_branch, Block):
                self.check_block(st.else_branch)
            elif isinstance(st.else_branch, IfStmt):
                self.check_stmt(st.else_branch)
            return None
        if isinstance(st, ForStmt):
            it_t = self.infer_expr(st.iterable, {})
            if it_t.base != "Lista":
                raise AxiaTypeError("for espera Lista", st)
            elem = self.element_type(it_t) or TypeInfo("Texto", provenance="trusted")
            self.push_scope()
            self.bind(st.var, elem, mutable=False)
            self.check_block(st.body)
            self.pop_scope()
            return None
        if isinstance(st, WhileStmt):
            self.infer_expr(st.cond, {})
            self.check_block(st.body)
            return None
        if isinstance(st, ArenaStmt):
            self.check_block(st.body)
            return None
        if isinstance(st, MatchStmt):
            sc_t = self.infer_expr(st.scrutinee, {})
            enum_decl = self.enums.get(sc_t.base)
            covered: Set[str] = set()
            has_wildcard = False
            for arm in st.arms:
                pat = arm.pattern
                if pat == "_":
                    has_wildcard = True
                else:
                    covered.add(pat.split(".")[-1])
                self.push_scope()
                for bv in arm.bind_vars:
                    self.bind(bv, TypeInfo("Inteiro", provenance=sc_t.provenance or "trusted"), mutable=False)
                if isinstance(arm.body, Block):
                    self.check_block(arm.body)
                else:
                    self.infer_expr(arm.body, {})
                self.pop_scope()
            if enum_decl is not None and not has_wildcard:
                expected = {v.name for v in enum_decl.variants}
                missing = sorted(expected - covered)
                if missing:
                    raise AxiaTypeError(
                        f"match/escolha nao exaustivo para enum '{enum_decl.name}': variantes ausentes {missing} (adicione os casos ou '_')",
                        st,
                        error_code="AXIA-E2050",
                    )
            return None
        if isinstance(st, ReturnStmt):
            if st.value is not None:
                rt = self.infer_expr(st.value, {})
                if self.current_return_type is not None and self.current_return_type.base != "Unit":
                    self.check_assignable(self.current_return_type, rt, st, f"retorno de {self.current_fn.name if self.current_fn else '<fn>'}")
            return None
        if isinstance(st, ExprStmt):
            return self.infer_expr(st.expr, {})
        raise AxiaTypeError(f"statement nao suportado: {type(st).__name__}", st)

    # ----------------------------- expressões -----------------------------
    def infer_expr(self, expr: Expr, ctx: Dict[str, Any]) -> TypeInfo:
        if isinstance(expr, Paren):
            return self.infer_expr(expr.inner, ctx)
        if isinstance(expr, Hole):
            return TypeInfo("?", provenance="trusted")
        if isinstance(expr, Literal):
            if expr.kind == "int":
                return TypeInfo("Inteiro", provenance="trusted")
            if expr.kind == "float":
                return TypeInfo("Real", provenance="trusted")
            if expr.kind == "str":
                return TypeInfo("Texto", provenance="trusted")
            if expr.kind == "bool":
                return TypeInfo("Booleano", provenance="trusted")
            return TypeInfo("Unit", provenance="trusted")
        if isinstance(expr, Ident):
            name = expr.name
            if name in self.linear:
                if ctx.get("consume_linear") == name:
                    info = self.linear[name]
                    if info.consumed:
                        raise AxiaLinearCapabilityError(
                            f"ProvaPortao '{name}' reutilizada (uso linear violado)", expr)
                    info.consumed = True
                    return TypeInfo("ProvaPortao", proxy="ProvaPortao", provenance="trusted")
                raise AxiaLinearCapabilityError(
                    f"ProvaPortao '{name}' usada fora de estado.aplicar (uso linear violado)", expr)
            t = self.lookup(name)
            if t is not None:
                return t
            if name in ("trusted", "untrusted"):
                return TypeInfo("Texto", provenance="trusted")
            if name in self.NAMESPACES:
                return TypeInfo("Namespace", provenance="trusted")
            raise AxiaTypeError(f"variavel nao definida: {name}", expr)
        if isinstance(expr, ListLiteral):
            if not expr.elements:
                return TypeInfo("Lista", provenance="trusted")
            el_types = [self.infer_expr(e, ctx) for e in expr.elements]
            base = el_types[0].base
            prov = "untrusted" if any(t.provenance == "untrusted" for t in el_types) else "trusted"
            # constrói TypeInfo Lista[base] simplificado usando TypeParam nested TypeExpr
            elem_te = TypeExpr(base=base, params=[], provenance=el_types[0].provenance)
            return TypeInfo("Lista", provenance=prov, params=[TypeParam(kind="type", type=elem_te)])
        if isinstance(expr, UnaryOp):
            t = self.infer_expr(expr.operand, ctx)
            if expr.op == "!":
                return TypeInfo("Booleano", provenance=t.provenance)
            return t
        if isinstance(expr, BinOp):
            lt = self.infer_expr(expr.left, ctx)
            rt = self.infer_expr(expr.right, ctx)
            if expr.op in ("*", "/", "%"):
                if self.current_no_mul:
                    raise AxiaMulViolationError(
                        f"operador '{expr.op}' proibido em funcao @no_mul/@cpu.q16(mul=0)", expr)
                return TypeInfo("Inteiro" if lt.base == rt.base == "Inteiro" else "Real",
                                provenance="untrusted" if "untrusted" in (lt.provenance, rt.provenance) else "trusted")
            if expr.op in ("==", "!=", "<", ">", "<=", ">=", "&&", "||"):
                return TypeInfo("Booleano", provenance="trusted")
            if expr.op == "+" and lt.base == "Texto":
                prov = "untrusted" if "untrusted" in (lt.provenance, rt.provenance) else "trusted"
                resources = sorted(set(list(lt.resources) + list(rt.resources)))
                return TypeInfo("Texto", provenance=prov, resources=resources)
            if expr.op == "+" and lt.base == "Lista" and rt.base == "Lista":
                prov = "untrusted" if "untrusted" in (lt.provenance, rt.provenance) else "trusted"
                return TypeInfo("Lista", provenance=prov, params=lt.params or rt.params,
                                resources=sorted(set(list(lt.resources) + list(rt.resources))))
            base = "Inteiro" if lt.base == rt.base == "Inteiro" else (lt.base if lt.base == rt.base else "Real")
            return TypeInfo(base, provenance="untrusted" if "untrusted" in (lt.provenance, rt.provenance) else "trusted")
        if isinstance(expr, Member):
            # Recebe atributo de Fato/Resposta ou namespace de Portao.taint_guard
            if isinstance(expr.obj, Ident) and expr.obj.name in self.NAMESPACES:
                return TypeInfo("Namespace", provenance="trusted")
            ot = self.infer_expr(expr.obj, ctx)
            if ot.base == "Fato" or ot.proxy == "Fato":
                if expr.name == "valor":
                    return TypeInfo("Texto", provenance="trusted")
                if expr.name == "turno":
                    return TypeInfo("Inteiro", provenance="trusted")
                raise AxiaTypeError(f"atributo desconhecido de Fato: {expr.name}", expr)
            if ot.base == "Resposta" or ot.proxy == "Resposta":
                if expr.name in ("texto", "decisao"):
                    return TypeInfo("Texto", provenance="trusted")
                raise AxiaTypeError(f"atributo desconhecido de Resposta: {expr.name}", expr)
            if ot.base == "Portao" and expr.name == "taint_guard":
                return TypeInfo("TaintGuard", proxy="TaintGuard", provenance="trusted")
            if ot.base == "Registro" or ot.proxy == "Registro":
                return TypeInfo("Texto", provenance=ot.provenance or "trusted",
                                resources=list(ot.resources))
            if ot.base == "EnumNamespace" and ot.proxy in self.enums:
                en = self.enums[ot.proxy]
                if any(v.name == expr.name for v in en.variants):
                    return TypeInfo(en.name, proxy=en.name, provenance="trusted")
                raise AxiaTypeError(f"variante '{expr.name}' nao existe no enum {en.name}", expr)
            if ot.base == "Namespace":
                return TypeInfo("Namespace", provenance="trusted")
            raise AxiaTypeError(f"membro '{expr.name}' invalido em {ot.describe()}", expr)
        if isinstance(expr, CastExpr):
            src_t = self.infer_expr(expr.expr, ctx)
            tgt = self.resolve_type(expr.target_type)
            return tgt.with_provenance(src_t.provenance or "trusted")
        if isinstance(expr, TryExpr):
            inner_t = self.infer_expr(expr.expr, ctx)
            if inner_t.base in ("Resultado", "Opcao", "Result", "Option") and inner_t.params:
                p0 = inner_t.params[0]
                if p0.type is not None:
                    return self.resolve_type(p0.type).with_provenance(inner_t.provenance or "trusted")
            return inner_t
        if isinstance(expr, Call):
            return self.infer_call(expr, ctx)
        raise AxiaTypeError(f"expressao nao suportada: {type(expr).__name__}", expr)

    # ----------------------------- chamadas -----------------------------
    def infer_call(self, call: Call, ctx: Dict[str, Any]) -> TypeInfo:
        path = _callee_path(call.callee)
        pos = _pos_args(call)
        # chamada de função definida pelo usuário
        if isinstance(call.callee, Ident) and call.callee.name in self.functions:
            fn = self.functions[call.callee.name]
            if self.current_no_mul and not self.is_no_mul_fn(fn):
                raise AxiaMulViolationError(
                    f"chamada a funcao '{fn.name}' nao marcada mul=0 dentro de funcao @no_mul/@cpu.q16(mul=0)",
                    call)
            bound: Dict[str, Expr] = {}
            pidx = 0
            for a in call.args:
                if a.name is None:
                    if pidx >= len(fn.params):
                        raise AxiaTypeError(f"funcao {fn.name}: argumentos posicionais em excesso", call)
                    bound[fn.params[pidx].name] = a.value
                    pidx += 1
                else:
                    if a.name not in [p.name for p in fn.params]:
                        raise AxiaTypeError(f"funcao {fn.name}: parametro nomeado desconhecido '{a.name}'", call)
                    if a.name in bound:
                        raise AxiaTypeError(f"funcao {fn.name}: parametro '{a.name}' duplicado", call)
                    bound[a.name] = a.value
            missing = [p.name for p in fn.params if p.name not in bound]
            if missing:
                raise AxiaTypeError(f"funcao {fn.name}: faltam argumentos {missing}", call)
            param_types = {p.name: self.resolve_type(p.type_expr) for p in fn.params}
            for p in fn.params:
                at = self.infer_expr(bound[p.name], ctx)
                self.check_assignable(param_types[p.name], at, call, f"chamada {fn.name}({p.name})")
            return self.resolve_type(fn.return_type) if fn.return_type is not None else TypeInfo("Unit")
        # chamada de extern "C" declarada no programa
        if isinstance(call.callee, Ident) and call.callee.name in self.externs:
            ext = self.externs[call.callee.name]
            if len(pos) != len(ext.params):
                raise AxiaTypeError(
                    f"extern {ext.name}: esperado {len(ext.params)} argumento(s), recebido {len(pos)}",
                    call, source_name=self.source_name, error_code="AXIA-E1002",
                )
            for p, a_expr in zip(ext.params, pos):
                at = self.infer_expr(a_expr, ctx)
                self.check_assignable(self.resolve_type(p.type_expr), at, call, f"chamada extern {ext.name}({p.name})")
            return self.resolve_type(ext.return_type) if ext.return_type is not None else TypeInfo("Unit")
        # builtins globais
        if isinstance(call.callee, Ident):
            name = call.callee.name
            if self.current_no_mul and name not in self.NO_MUL_BUILTIN_GLOBALS:
                raise AxiaMulViolationError(
                    f"chamada global '{name}' nao certificada em funcao @no_mul/@cpu.q16(mul=0)", call)
            return self._infer_global_call(name, call, ctx)
        # chamadas de namespace/método
        if isinstance(call.callee, Member):
            # ProvaPortao.nenhuma() -> proibido fabricar capacidade
            if (isinstance(call.callee.obj, Ident) and call.callee.obj.name == "ProvaPortao"
                    and call.callee.name == "nenhuma"):
                raise AxiaLinearCapabilityError(
                    "ProvaPortao.nenhuma() proibido: capacidade linear nao pode ser fabricada", call)

            # resolve receiver
            recv_expr = call.callee.obj
            method = call.callee.name
            # namespace direto
            if isinstance(recv_expr, Ident) and recv_expr.name in self.NAMESPACES and self.lookup(recv_expr.name) is None:
                ns = recv_expr.name
                if self.current_no_mul and method not in self.NO_MUL_BUILTIN_METHODS:
                    raise AxiaMulViolationError(
                        f"metodo {ns}.{method} nao certificado em funcao @no_mul/@cpu.q16(mul=0)", call)
                return self._infer_namespace_call(ns, method, call, ctx)
            # membro composto: gate.taint_guard.bloquear(...)
            if isinstance(recv_expr, Member):
                base_t = self.infer_expr(recv_expr.obj, ctx)
                if base_t.base == "Portao" and recv_expr.name == "taint_guard":
                    if self.current_no_mul and method not in self.NO_MUL_BUILTIN_METHODS:
                        raise AxiaMulViolationError(
                            f"metodo taint_guard.{method} nao certificado em funcao @no_mul", call)
                    return self._infer_taint_call(method, call, ctx)
            rt = self.infer_expr(recv_expr, ctx)
            if self.current_no_mul and method not in self.NO_MUL_BUILTIN_METHODS:
                raise AxiaMulViolationError(
                    f"metodo '{method}' de {rt.describe()} nao certificado em funcao @no_mul/@cpu.q16(mul=0)", call)
            return self._infer_method_call(rt, method, call, ctx)
        raise AxiaTypeError("callee invalido", call)

    # ----------------------------- builtins -----------------------------
    def _infer_namespace_call(self, ns: str, method: str, call: Call, ctx: Dict[str, Any]) -> TypeInfo:
        pos = _pos_args(call)
        if ns == "memoria_verbatim" and method == "abrir":
            return TypeInfo("MemoriaVerbatim", proxy="MemoriaVerbatim", provenance="trusted",
                            resources=["ssd.bloco(256KiB)"])
        if ns == "fluxo_delta" and method == "abrir":
            return TypeInfo("EstadoDBSP", proxy="EstadoDBSP", provenance="trusted",
                            resources=["dbsp.bitemporal"])
        if ns == "atrator" and method == "abrir":
            return TypeInfo("CortexQ16", proxy="CortexQ16", provenance="trusted",
                            resources=["cpu.q16(mul=0)"])
        if ns == "portao" and method == "configurar":
            self.report["linear_capabilities_checked"] += 1
            return TypeInfo("Portao", proxy="Portao", provenance="trusted")
        if ns == "ponte" and method == "llm_local":
            return TypeInfo("LLM", proxy="LLM", provenance="trusted", resources=["llm.local"])
        if ns == "IntentDeltaParser" and method == "novo":
            return TypeInfo("Parser", proxy="Parser", provenance="trusted")
        if ns == "ProvaPortao" and method == "nenhuma":
            raise AxiaLinearCapabilityError("ProvaPortao.nenhuma() proibido", call)
        # ---- stdlib desktop: axia.rede (proveniencia [untrusted] @ io.web) ----
        if ns == "rede":
            for a in call.args:
                self.infer_expr(a.value, ctx)
            if method == "buscar_web":
                elem = TypeExpr(
                    base="Registro", provenance="untrusted",
                    resources=[ResourceSpec(name="io.web")],
                )
                return TypeInfo(
                    "Lista", provenance="untrusted",
                    params=[TypeParam(kind="type", type=elem)],
                    resources=["io.web"],
                )
            if method == "ler_pagina":
                return TypeInfo("Registro", provenance="untrusted", resources=["io.web"])
            if method == "obter_json":
                return TypeInfo(
                    "Texto", provenance="untrusted",
                    params=[TypeParam(kind="type", type=TypeExpr(base="Json"))],
                    resources=["io.web"],
                )
            if method in ("sanitizar_notas", "notas_release", "asset_release", "html_release", "release_mais_recente"):
                for a in call.args:
                    self.infer_expr(a.value, ctx)
                return TypeInfo("Texto", provenance="trusted")
            raise AxiaTypeError(f"metodo desconhecido de rede: {method}", call)
        # ---- stdlib desktop: axia.sistema / semver / janela / portal / registro ----
        if ns == "sistema":
            for a in call.args:
                self.infer_expr(a.value, ctx)
            if method == "ram_atual":
                return TypeInfo("Registro", proxy="Registro", provenance="trusted")
            if method == "ler_config":
                return TypeInfo("Registro", proxy="Registro", provenance="trusted")
            if method in ("versao", "commit_git", "ler_texto", "ler_dados", "hora", "data_hoje", "data_ontem", "caminho_absoluto", "arquivo_data_url"):
                return TypeInfo("Texto", provenance="trusted")
            if method in ("modo_instalacao", "sha256_arquivo"):
                return TypeInfo("Texto", provenance="trusted")
            if method in ("criar_diretorio", "baixar_arquivo", "iniciar_atualizador_instalado"):
                return TypeInfo("Booleano", provenance="trusted")
            if method == "arquivo_existe":
                for a in call.args:
                    self.infer_expr(a.value, ctx)
                return TypeInfo("Booleano", provenance="trusted")
            if method == "cortar_loop_repeticao":
                for a in call.args:
                    self.infer_expr(a.value, ctx)
                return TypeInfo("Texto", provenance="trusted")
            if method == "apagar_dados":
                for a in call.args:
                    self.infer_expr(a.value, ctx)
                return TypeInfo("Booleano", provenance="trusted")
            if method == "listar_arquivos":
                for a in call.args:
                    self.infer_expr(a.value, ctx)
                elem = TypeExpr(base="Texto", provenance="trusted")
                return TypeInfo("Lista", provenance="trusted",
                                params=[TypeParam(kind="type", type=elem)])
            if method == "salvar_dados":
                return TypeInfo("Booleano", provenance="trusted")
            if method == "executar_comando":
                return TypeInfo("Registro", proxy="Registro", provenance="trusted")
            if method == "progresso":
                return TypeInfo("Unit", provenance="trusted")
            if method == "tempo_ms":
                return TypeInfo("Real", provenance="trusted")
            raise AxiaTypeError(f"metodo desconhecido de sistema: {method}", call)
        if ns == "semver":
            for a in call.args:
                self.infer_expr(a.value, ctx)
            if method == "eh_mais_nova":
                return TypeInfo("Booleano", provenance="trusted")
            raise AxiaTypeError(f"metodo desconhecido de semver: {method}", call)
        if ns == "janela":
            for a in call.args:
                self.infer_expr(a.value, ctx)
            if method == "abrir":
                return TypeInfo("Texto", provenance="trusted")
            raise AxiaTypeError(f"metodo desconhecido de janela: {method}", call)
        if ns == "portal":
            for a in call.args:
                self.infer_expr(a.value, ctx)
            if method == "servir":
                if not pos:
                    raise AxiaTypeError("portal.servir exige arquivo .ax", call)
                te = self.infer_expr(pos[0], ctx)
                self.report["provenance_checked"] += 1
                if te.provenance == "untrusted":
                    raise AxiaProvenanceError(
                        "portal.servir nao aceita caminho [untrusted]", call)
                return TypeInfo("ServidorPortal", proxy="ServidorPortal", provenance="trusted")
            if method == "caixa":
                return TypeInfo("Caixa", proxy="Caixa", provenance="trusted")
            raise AxiaTypeError(f"metodo desconhecido de portal: {method}", call)
        if ns == "registro":
            if method in ("registrar", "trocar"):
                if len(pos) < 2:
                    raise AxiaTypeError(
                        f"registro.{method} exige (slot, provedor, contrato=...)", call)
                slot = _literal_value(pos[0])
                if not isinstance(slot, str) or slot.strip().lower() not in self.SLOTS_REGISTRO:
                    raise AxiaTypeError(
                        f"registro.{method}: slot invalido {slot!r}; permitidos: "
                        f"{', '.join(self.SLOTS_REGISTRO)}", call)
                for a in call.args:
                    ta = self.infer_expr(a.value, ctx)
                    self.report["provenance_checked"] += 1
                    if ta.provenance == "untrusted":
                        raise AxiaProvenanceError(
                            f"registro.{method} nao aceita provedor/contrato [untrusted]", call)
                contrato_expr = _get_arg(call, "contrato")
                if contrato_expr is None and len(pos) >= 3:
                    contrato_expr = pos[2]
                contrato_lit = _literal_value(contrato_expr) if contrato_expr is not None else None
                if not isinstance(contrato_lit, str) or not contrato_lit.strip():
                    raise AxiaTypeError(
                        f"registro.{method}: contrato obrigatorio (contrato=\"...\")", call)
                return TypeInfo("Inteiro", provenance="trusted")
            if method in ("listar", "carregar_plugins"):
                for a in call.args:
                    self.infer_expr(a.value, ctx)
                elem = TypeExpr(base="Registro", provenance="trusted")
                return TypeInfo("Lista", provenance="trusted",
                                params=[TypeParam(kind="type", type=elem)])
            if method in ("ativo",):
                for a in call.args:
                    self.infer_expr(a.value, ctx)
                return TypeInfo("Texto", provenance="trusted")
            if method == "slot_valido":
                for a in call.args:
                    self.infer_expr(a.value, ctx)
                return TypeInfo("Booleano", provenance="trusted")
            raise AxiaTypeError(f"metodo desconhecido de registro: {method}", call)
        if ns == "win32":
            for a in call.args:
                self.infer_expr(a.value, ctx)
            if method in ("ram_total_mb", "ram_usada_mb", "ram_livre_mb", "ram_uso_pct",
                          "cpu_uso_pct", "processo_ram_kb", "processo_privada_kb",
                          "temperatura_cpu_f64", "sensor_valor"):
                return TypeInfo("f64", provenance="trusted")
            if method in ("cpu_nucleos", "pid_atual", "timestamp_ms"):
                return TypeInfo("Inteiro", provenance="trusted")
            if method in ("trim_working_set", "sensor_ok", "escrever_pipe_json"):
                return TypeInfo("Booleano", provenance="trusted")
            if method == "listar_processos":
                return TypeInfo("Lista", provenance="trusted",
                                params=[TypeParam(kind="type", type=TypeExpr(base="Texto", provenance="trusted"))])
            if method == "temperatura_cpu_c":
                return TypeInfo("Texto", provenance="trusted")
            if method == "dormir_ms":
                return TypeInfo("Unit", provenance="trusted")
            raise AxiaTypeError(f"metodo desconhecido de win32: {method}", call,
                                source_name=self.source_name, error_code="AXIA-E1001")
        if ns in ("gen6", "forge", "media"):
            for a in call.args:
                self.infer_expr(a.value, ctx)
            return TypeInfo("Texto", provenance="trusted")
        raise AxiaTypeError(f"chamada de namespace desconhecida: {ns}.{method}", call)

    def _infer_global_call(self, name: str, call: Call, ctx: Dict[str, Any]) -> TypeInfo:
        if name in ("afirmar", "relatorio", "imprimir", "print"):
            for e in _pos_args(call):
                self.infer_expr(e, ctx)
            return TypeInfo("Unit", provenance="trusted")
        if name == "carregar_features":
            return TypeInfo(
                "Tensor", provenance="trusted",
                params=[TypeParam(kind="type", type=TypeExpr(
                    base="Euclid", params=[TypeParam(kind="kw", name="d", value=32)]))],
            )
        if name == "gerar_consultas":
            elem = TypeInfo(
                "Tensor", provenance="trusted",
                params=[TypeParam(kind="type", type=TypeExpr(
                    base="Euclid", params=[TypeParam(kind="kw", name="d", value=32)]))],
            )
            return TypeInfo("Lista", provenance="trusted", params=[TypeParam(kind="type", type=TypeExpr(base="Tensor", params=elem.params))])
        if name == "referencia_l1_bruta":
            args = _pos_args(call)
            if len(args) < 2:
                raise AxiaTypeError("referencia_l1_bruta espera (q, indice)", call)
            q_t = self.infer_expr(args[0], ctx)
            i_t = self.infer_expr(args[1], ctx)
            self._check_topk_geometry(q_t, i_t, call)
            return TypeInfo("Lista", provenance="trusted")
        if name == "carregar_corpus_mini_trusted":
            return TypeInfo("Lista", provenance="trusted", params=[TypeParam(kind="type", type=TypeExpr(base="Texto", params=[TypeParam(kind="type", type=TypeExpr(base="Natural"))], provenance="trusted"))])
        if name == "carregar_corpus_mini_untrusted":
            return TypeInfo("Lista", provenance="untrusted", params=[TypeParam(kind="type", type=TypeExpr(base="Texto", params=[TypeParam(kind="type", type=TypeExpr(base="Natural"))], provenance="untrusted"))])
        if name == "criar_consulta":
            return TypeInfo("Consulta", proxy="Consulta", provenance="trusted")
        if name in ("contem", "nao_contem", "contem_literal"):
            args = _pos_args(call)
            if len(args) != 2:
                raise AxiaTypeError(f"{name} espera 2 argumentos", call)
            self.infer_expr(args[0], ctx)
            self.infer_expr(args[1], ctx)
            return TypeInfo("Booleano", provenance="trusted")
        if name == "texto":
            args = _pos_args(call)
            if len(args) != 1:
                raise AxiaTypeError("texto espera 1 argumento", call)
            self.infer_expr(args[0], ctx)
            return TypeInfo("Texto", provenance="trusted")
        if name == "inteiro":
            args = _pos_args(call)
            if len(args) != 1:
                raise AxiaTypeError("inteiro espera 1 argumento", call)
            self.infer_expr(args[0], ctx)
            return TypeInfo("Inteiro", provenance="trusted")
        if name == "sanitizar_texto":
            args = _pos_args(call)
            if len(args) != 1:
                raise AxiaTypeError("sanitizar_texto espera 1 argumento", call)
            self.infer_expr(args[0], ctx)
            return TypeInfo("Texto", provenance="trusted")
        if name == "json_campo":
            args = _pos_args(call)
            if len(args) != 2:
                raise AxiaTypeError("json_campo espera (json, chave)", call)
            t0 = self.infer_expr(args[0], ctx)
            self.infer_expr(args[1], ctx)
            prov = "untrusted" if t0.provenance == "untrusted" else "trusted"
            return TypeInfo("Texto", provenance=prov, resources=list(t0.resources))
        if name in ("json_escapar", "json_obj", "json_lista", "json_inserir", "json_valor_bruto", "json_mesclar"):
            for a in call.args:
                self.infer_expr(a.value, ctx)
            return TypeInfo("Texto", provenance="trusted")
        if name in ("json_itens", "json_chaves"):
            for a in call.args:
                self.infer_expr(a.value, ctx)
            elem = TypeExpr(base="Texto", provenance="trusted")
            return TypeInfo("Lista", provenance="trusted", params=[TypeParam(kind="type", type=elem)])
        if name == "json_tem_campo":
            for a in call.args:
                self.infer_expr(a.value, ctx)
            return TypeInfo("Booleano", provenance="trusted")
        if name == "subtexto":
            for a in call.args:
                self.infer_expr(a.value, ctx)
            return TypeInfo("Texto", provenance="trusted")
        if name == "substituir":
            args = _pos_args(call)
            if len(args) != 3:
                raise AxiaTypeError("substituir espera (texto, antigo, novo)", call)
            for a in args:
                self.infer_expr(a, ctx)
            return TypeInfo("Texto", provenance="trusted")
        if name == "termina_com":
            args = _pos_args(call)
            if len(args) != 2:
                raise AxiaTypeError("termina_com espera (texto, sufixo)", call)
            for a in args:
                self.infer_expr(a, ctx)
            return TypeInfo("Booleano", provenance="trusted")
        if name == "minusculo":
            args = _pos_args(call)
            if len(args) != 1:
                raise AxiaTypeError("minusculo espera 1 argumento", call)
            self.infer_expr(args[0], ctx)
            return TypeInfo("Texto", provenance="trusted")
        if name == "indice_de":
            args = _pos_args(call)
            if len(args) != 2:
                raise AxiaTypeError("indice_de espera (texto, trecho)", call)
            for a in args:
                self.infer_expr(a, ctx)
            return TypeInfo("Inteiro", provenance="trusted")
        if name == "dividir":
            args = _pos_args(call)
            if len(args) != 2:
                raise AxiaTypeError("dividir espera (texto, separador)", call)
            for a in args:
                self.infer_expr(a, ctx)
            return TypeInfo("Lista", provenance="trusted", params=[TypeParam(kind="type", type=TypeExpr(base="Texto", provenance="trusted"))])
        if name == "tamanho_texto":
            for a in call.args:
                self.infer_expr(a.value, ctx)
            return TypeInfo("Inteiro", provenance="trusted")
        if name == "lista_obter":
            args = _pos_args(call)
            if len(args) != 2:
                raise AxiaTypeError("lista_obter espera (lista, indice)", call)
            for a in args:
                self.infer_expr(a, ctx)
            return TypeInfo("?", provenance="trusted")
        if name in ("lista_tamanho", "contar_lista"):
            args = _pos_args(call)
            if len(args) != 1:
                raise AxiaTypeError(f"{name} espera (lista)", call)
            self.infer_expr(args[0], ctx)
            return TypeInfo("Inteiro", provenance="trusted")
        if name == "lista_adicionar":
            args = _pos_args(call)
            if len(args) != 2:
                raise AxiaTypeError("lista_adicionar espera (lista, item)", call)
            for a in args:
                self.infer_expr(a, ctx)
            return TypeInfo("?", provenance="trusted")
        if name == "intervalo":
            args = _pos_args(call)
            if len(args) != 2:
                raise AxiaTypeError("intervalo espera (inicio, fim)", call)
            for a in args:
                self.infer_expr(a, ctx)
            elem = TypeExpr(base="Inteiro", provenance="trusted")
            return TypeInfo("Lista", provenance="trusted", params=[TypeParam(kind="type", type=elem)])
        if name == "codigo_caractere":
            args = _pos_args(call)
            if len(args) != 2:
                raise AxiaTypeError("codigo_caractere espera (texto, indice)", call)
            for a in args:
                self.infer_expr(a, ctx)
            return TypeInfo("Inteiro", provenance="trusted")
        if name == "caractere_codigo":
            args = _pos_args(call)
            if len(args) != 1:
                raise AxiaTypeError("caractere_codigo espera (codigo)", call)
            self.infer_expr(args[0], ctx)
            return TypeInfo("Texto", provenance="trusted")
        if name == "blake3_texto":
            args = _pos_args(call)
            if len(args) != 1:
                raise AxiaTypeError("blake3_texto espera (texto)", call)
            self.infer_expr(args[0], ctx)
            return TypeInfo("Texto", provenance="trusted")
        if name == "falhar":
            args = _pos_args(call)
            if len(args) != 1:
                raise AxiaTypeError("falhar espera (mensagem)", call)
            self.infer_expr(args[0], ctx)
            return TypeInfo("Unit", provenance="trusted")
        if name == "argumentos":
            return TypeInfo("Lista", provenance="trusted",
                            params=[TypeParam(kind="type", type=TypeExpr(base="Texto", provenance="trusted"))])
        if name in ("comeca_com",):
            args = _pos_args(call)
            if len(args) != 2:
                raise AxiaTypeError("comeca_com espera (texto, prefixo)", call)
            for a in args:
                self.infer_expr(a, ctx)
            return TypeInfo("Booleano", provenance="trusted")
        if name in ("contem_literal", "contem", "nao_contem"):
            args = _pos_args(call)
            if len(args) != 2:
                raise AxiaTypeError(f"{name} espera (texto, trecho)", call)
            for a in args:
                self.infer_expr(a, ctx)
            return TypeInfo("Booleano", provenance="trusted")
        if name in ("real", "f64", "f32"):
            args = _pos_args(call)
            if len(args) != 1:
                raise AxiaTypeError(f"{name} espera 1 argumento", call)
            self.infer_expr(args[0], ctx)
            return TypeInfo("f32" if name == "f32" else "f64", provenance="trusted")
        if name in ("formatar_f64", "formatar_real"):
            args = _pos_args(call)
            if len(args) != 2:
                raise AxiaTypeError(f"{name} espera (valor, casas)", call)
            for a in args:
                self.infer_expr(a, ctx)
            return TypeInfo("Texto", provenance="trusted")
        if name == "formatar_gb":
            for a in call.args:
                self.infer_expr(a.value, ctx)
            return TypeInfo("Texto", provenance="trusted")
        cands = set(self.functions.keys()) | set(self.externs.keys()) | set(self.GLOBAL_BUILTINS)
        sugs = suggest_similar(name, cands, max_dist=2)
        hint = f" (voce quis dizer: {', '.join(sugs)}?)" if sugs else ""
        raise AxiaTypeError(
            f"funcao desconhecida '{name}'{hint}", call,
            source_name=self.source_name, error_code="AXIA-E1001",
        )

    def _infer_taint_call(self, method: str, call: Call, ctx: Dict[str, Any]) -> TypeInfo:
        if method in ("bloquear", "submeter"):
            pos = _pos_args(call)
            if len(pos) < 2:
                raise AxiaTypeError("taint_guard.bloquear espera (estado, delta)", call)
            self.infer_expr(pos[0], ctx)
            # bloquear aceita trusted e untrusted (é a rota segura para untrusted)
            self.infer_expr(pos[1], ctx)
            return TypeInfo("Registro", proxy="Registro", provenance="trusted")
        if method == "quarentenar_texto":
            pos = _pos_args(call)
            if len(pos) < 2:
                raise AxiaTypeError("taint_guard.quarentenar_texto espera (estado, texto)", call)
            self.infer_expr(pos[0], ctx)
            self.infer_expr(pos[1], ctx)
            for a in call.args:
                if a.name is not None:
                    self.infer_expr(a.value, ctx)
            return TypeInfo("Registro", proxy="Registro", provenance="trusted")
        raise AxiaTypeError(f"metodo desconhecido de taint_guard: {method}", call)

    def _check_topk_geometry(self, q_t: TypeInfo, i_t: TypeInfo, node: Node) -> None:
        self.report["geometry_checked"] += 1
        qg = self.geometry_of(q_t)
        ig = self.geometry_of(i_t)
        if qg is None or ig is None:
            raise AxiaGeometryError(
                f"topk_l1_avx2 exige Tensor[Q16[d=32]]; recebido q={q_t.describe()}, indice={i_t.describe()}", node)
        if qg.space not in ("Q16", "L1") or ig.space not in ("Q16", "L1"):
            raise AxiaGeometryError(
                f"topk_l1_avx2 exige espaco Q16/L1; recebido q={qg.space}, indice={ig.space}", node)
        if qg.dim != 32 or ig.dim != 32:
            raise AxiaGeometryError(
                f"topk_l1_avx2 exige d=32; recebido q[d={qg.dim}], indice[d={ig.dim}]", node)

    def _infer_method_call(self, rt: TypeInfo, method: str, call: Call, ctx: Dict[str, Any]) -> TypeInfo:
        pos = _pos_args(call)
        # Delta (atributos com proveniencia propagada)
        if rt.base == "Delta":
            for a in call.args:
                self.infer_expr(a.value, ctx)
            if method == "atribuicoes":
                prov = rt.provenance or "trusted"
                elem = TypeExpr(base="Registro", provenance=prov, resources=list(rt.resources))
                return TypeInfo("Lista", provenance=prov,
                                params=[TypeParam(kind="type", type=elem)],
                                resources=list(rt.resources))
            raise AxiaTypeError(f"metodo desconhecido de Delta: {method}", call)
        # EstadoDBSP
        if rt.base == "EstadoDBSP":
            if method == "aplicar":
                if len(pos) < 1:
                    raise AxiaTypeError("aplicar espera (delta, prova)", call)
                delta_t = self.infer_expr(pos[0], ctx)
                self.report["provenance_checked"] += 1
                if delta_t.provenance == "untrusted":
                    raise AxiaProvenanceError(
                        f"Delta[untrusted] nao pode ser aplicado via fluxo_delta.aplicar "
                        f"(use gate.taint_guard.bloquear)", call)
                if delta_t.base != "Delta":
                    raise AxiaTypeError(f"aplicar espera Delta[trusted], recebido {delta_t.describe()}", call)
                if len(pos) < 2:
                    raise AxiaLinearCapabilityError(
                        "estado.aplicar exige ProvaPortao como segundo argumento (capacidade linear ausente)", call)
                proof_t = self._consume_proof(pos[1], ctx, call)
                if proof_t.base != "ProvaPortao":
                    raise AxiaLinearCapabilityError(
                        f"segundo argumento de estado.aplicar deve ser ProvaPortao, recebido {proof_t.describe()}", call)
                self.report["linear_capabilities_checked"] += 1
                return TypeInfo("Unit", provenance="trusted")
            if method == "atual":
                for e in pos:
                    self.infer_expr(e, ctx)
                return TypeInfo("Fato", proxy="Fato", provenance="trusted")
            if method == "como_era":
                for e in pos:
                    self.infer_expr(e, ctx)
                for a in call.args:
                    if a.name is not None:
                        self.infer_expr(a.value, ctx)
                return TypeInfo("Fato", proxy="Fato", provenance="trusted")
            if method == "hash_estado":
                return TypeInfo("Texto", provenance="trusted")
            if method in ("estatisticas", "stats"):
                return TypeInfo("Texto", provenance="trusted")
            if method == "chaves":
                elem = TypeExpr(base="Texto", params=[TypeParam(kind="type", type=TypeExpr(base="Natural"))])
                return TypeInfo("Lista", provenance="trusted",
                                params=[TypeParam(kind="type", type=elem)])
            if method == "versoes":
                elem = TypeExpr(base="Registro", provenance="trusted")
                return TypeInfo("Lista", provenance="trusted",
                                params=[TypeParam(kind="type", type=elem)])
            if method in ("valor_em",):
                for e in pos:
                    self.infer_expr(e, ctx)
                return TypeInfo("Texto", provenance="trusted")
            if method == "proximo_turno":
                return TypeInfo("Inteiro", provenance="trusted")
            raise AxiaTypeError(f"metodo desconhecido de EstadoDBSP: {method}", call)
        # Parser
        if rt.base == "Parser":
            if method == "proveniencia":
                if len(pos) != 1:
                    raise AxiaTypeError("parser.proveniencia(turno) espera 1 arg", call)
                self.infer_expr(pos[0], ctx)
                return TypeInfo("Texto", provenance="trusted")
            if method == "detectar_injecao":
                if len(pos) != 1:
                    raise AxiaTypeError("parser.detectar_injecao(texto) espera 1 arg", call)
                self.infer_expr(pos[0], ctx)
                return TypeInfo("Booleano", provenance="trusted")
            if method == "extrair_delta":
                if len(pos) < 1 or len(pos) > 3:
                    raise AxiaTypeError("parser.extrair_delta(turno, fonte=..., turno_id=...) espera 1-3 args", call)
                t = self.infer_expr(pos[0], ctx)
                prov = t.provenance or "trusted"
                for a in call.args:
                    if a.name is not None:
                        self.infer_expr(a.value, ctx)
                    if a.name == "fonte":
                        fonte = _literal_value(a.value)
                        if fonte == "untrusted":
                            prov = "untrusted"
                        elif fonte == "trusted" and t.provenance != "untrusted":
                            prov = "trusted"
                inner = TypeExpr(base="Texto", params=[TypeParam(kind="type", type=TypeExpr(base="Natural"))])
                return TypeInfo("Delta", provenance=prov, params=[TypeParam(kind="type", type=inner)])
            raise AxiaTypeError(f"metodo desconhecido de Parser: {method}", call)
        # Portao
        if rt.base == "Portao":
            if method == "aprovar":
                if len(pos) != 1:
                    raise AxiaTypeError("gate.aprovar(delta) espera 1 arg", call)
                dt = self.infer_expr(pos[0], ctx)
                self.report["provenance_checked"] += 1
                if dt.provenance == "untrusted":
                    raise AxiaProvenanceError(
                        "gate.aprovar nao pode aprovar Delta[untrusted] (use taint_guard.bloquear)", call)
                if dt.base != "Delta":
                    raise AxiaTypeError(f"gate.aprovar espera Delta[trusted], recebido {dt.describe()}", call)
                self.report["linear_capabilities_checked"] += 1
                return TypeInfo("ProvaPortao", proxy="ProvaPortao", provenance="trusted")
            if method == "responder":
                for a in call.args:
                    self.infer_expr(a.value, ctx)
                return TypeInfo("Resposta", proxy="Resposta", provenance="trusted",
                                params=[TypeParam(kind="type", type=TypeExpr(base="Verificada"))])
            raise AxiaTypeError(f"metodo desconhecido de Portao: {method}", call)
        # MemoriaVerbatim
        if rt.base == "MemoriaVerbatim":
            if method == "anexar":
                for a in call.args:
                    self.infer_expr(a.value, ctx)
                return TypeInfo("Unit", provenance="trusted")
            if method == "ler_literal":
                for a in call.args:
                    self.infer_expr(a.value, ctx)
                return TypeInfo("Texto", provenance="trusted")
            if method in ("estatisticas", "stats"):
                return TypeInfo("Texto", provenance="trusted")
            raise AxiaTypeError(f"metodo desconhecido de MemoriaVerbatim: {method}", call)
        # CortexQ16
        if rt.base == "CortexQ16":
            if method == "codificar_static":
                if len(pos) != 1:
                    raise AxiaTypeError("cortex.codificar_static(x) espera 1 arg", call)
                xt = self.infer_expr(pos[0], ctx)
                g = self.geometry_of(xt)
                dim = g.dim if g is not None else 32
                return TypeInfo("Tensor", provenance="trusted",
                                params=[TypeParam(kind="type", type=TypeExpr(
                                    base="Q16", params=[TypeParam(kind="kw", name="d", value=dim)]))])
            if method == "preparar_indice_l1":
                if len(pos) != 1 or len(call.args) != 1:
                    raise AxiaTypeError("cortex.preparar_indice_l1 espera um índice", call)
                it = self.infer_expr(pos[0], ctx)
                self._check_topk_geometry(it, it, call)
                return TypeInfo("IndiceL1", provenance=it.provenance, resources=list(it.resources))
            if method == "topk_l1_preparado":
                if len(pos) != 2 or any(a.name not in (None, "k") for a in call.args) or len(call.args) > 3:
                    raise AxiaTypeError("cortex.topk_l1_preparado espera (query, indice, k=...)", call)
                qt = self.infer_expr(pos[0], ctx)
                self._check_topk_geometry(qt, qt, call)
                it = self.infer_expr(pos[1], ctx)
                if it.base != "IndiceL1":
                    raise AxiaTypeError("Use cortex.preparar_indice_l1 antes da busca", call)
                for a in call.args:
                    if a.name == "k" and self.infer_expr(a.value, ctx).base != "Inteiro":
                        raise AxiaTypeError("k deve ser inteiro", call)
                prov = "untrusted" if "untrusted" in (it.provenance, qt.provenance) else "trusted"
                return TypeInfo("Lista", provenance=prov)
            if method == "topk_l1_avx2":
                if len(pos) < 2:
                    raise AxiaTypeError("cortex.topk_l1_avx2 espera (query, indice, k=...)", call)
                qt = self.infer_expr(pos[0], ctx)
                it = self.infer_expr(pos[1], ctx)
                self._check_topk_geometry(qt, it, call)
                for a in call.args:
                    if a.name == "k":
                        self.infer_expr(a.value, ctx)
                return TypeInfo("Lista", provenance="trusted")
            raise AxiaTypeError(f"metodo desconhecido de CortexQ16: {method}", call)
        # LLM
        if rt.base == "LLM":
            for a in call.args:
                self.infer_expr(a.value, ctx)
            if method in ("esta_dormindo", "disponivel"):
                return TypeInfo("Booleano", provenance="trusted")
            if method == "ram_mb":
                return TypeInfo("Real", provenance="trusted")
            return TypeInfo("Texto", provenance="trusted")
        # ServidorPortal
        if rt.base == "ServidorPortal":
            for a in call.args:
                self.infer_expr(a.value, ctx)
            if method in ("url", "estatisticas_json", "estatisticas"):
                return TypeInfo("Texto", provenance="trusted")
            if method == "porta":
                return TypeInfo("Inteiro", provenance="trusted")
            if method in ("parar", "rodando"):
                return TypeInfo("Booleano", provenance="trusted")
            raise AxiaTypeError(f"metodo desconhecido de ServidorPortal: {method}", call)
        # Caixa (estado Portal persistente entre requests .ax)
        if rt.base == "Caixa":
            for a in call.args:
                self.infer_expr(a.value, ctx)
            if method in ("guardar", "anexar", "limpar"):
                return TypeInfo("Unit", provenance="trusted")
            if method in ("obter", "listar_json"):
                return TypeInfo("Texto", provenance="trusted")
            if method == "listar":
                return TypeInfo("Lista", provenance="trusted")
            if method == "ultimos":
                return TypeInfo("Lista", provenance="trusted")
            if method == "total":
                return TypeInfo("Inteiro", provenance="trusted")
            raise AxiaTypeError(f"metodo desconhecido de Caixa: {method}", call)
        # Fato / Resposta membros não são chamados
        raise AxiaTypeError(f"metodo desconhecido '{method}' em {rt.describe()}", call)

    def _consume_proof(self, expr: Expr, ctx: Dict[str, Any], call: Node) -> TypeInfo:
        # variável linear: consome exatamente uma vez
        if isinstance(expr, Ident) and expr.name in self.linear:
            info = self.linear[expr.name]
            if info.consumed:
                raise AxiaLinearCapabilityError(
                    f"ProvaPortao '{expr.name}' reutilizada (uso linear violado)", expr)
            info.consumed = True
            return TypeInfo("ProvaPortao", proxy="ProvaPortao", provenance="trusted")
        # expressão inline: deve produzir ProvaPortao (ex.: gate.aprovar(delta))
        t = self.infer_expr(expr, ctx)
        if t.base != "ProvaPortao":
            raise AxiaLinearCapabilityError(
                f"ProvaPortao obrigatoria em estado.aplicar; recebido {t.describe()}", expr)
        return t


def check_program(program: Program, *, source_name: str = "<input>") -> Dict[str, Any]:
    return TypeChecker(source_name=source_name).check_program(program)
