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
    Annotation, AssignStmt, BinOp, Block, Call, CallArg, ConstDecl, Expr,
    ExprStmt, FnDecl, ForStmt, Ident, IfStmt, LetStmt, ListLiteral, Literal,
    Member, Node, Paren, Program, ReturnStmt, Stmt, TuplePattern, TypeAlias,
    TypeExpr, TypeParam, UnaryOp,
)


class AxiaStaticError(Exception):
    error_kind = "AxiaStaticError"

    def __init__(self, message: str, node: Optional[Node] = None) -> None:
        self.message = message
        self.node = node
        line = getattr(node, "line", 0)
        col = getattr(node, "col", 0)
        source_line = getattr(node, "source_line", "")
        pointer = (" " * max(col - 1, 0)) + "^" if col else ""
        loc = f" (linha {line}, coluna {col})" if line else ""
        self.formatted = (f"{self.error_kind}: {message}{loc}\n"
                          f"  {source_line.rstrip()}\n  {pointer}").rstrip()
        super().__init__(self.formatted)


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
    }
    NO_MUL_BUILTIN_METHODS = {
        "abrir", "codificar_static", "topk_l1_avx2", "referencia_l1_bruta",
        "carregar_features", "gerar_consultas", "afirmar", "relatorio", "imprimir",
        "tamanho", "estatisticas", "hash_estado", "proveniencia",
    }
    NO_MUL_BUILTIN_GLOBALS = {
        "carregar_features", "gerar_consultas", "referencia_l1_bruta",
        "afirmar", "relatorio", "imprimir", "contem", "nao_contem",
    }

    def __init__(self) -> None:
        self.aliases: Dict[str, TypeExpr] = {}
        self.functions: Dict[str, FnDecl] = {}
        self.scopes: List[Dict[str, TypeInfo]] = []
        self.mutable: List[Dict[str, bool]] = []
        self.linear: Dict[str, LinearInfo] = {}
        self.current_no_mul = False
        self.current_fn: Optional[FnDecl] = None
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
        }
        if base in proxy_map:
            proxy = proxy_map[base]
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
        # comparação de bases (aliases já resolvidos)
        if target.base != source.base:
            # Inteiro aceita literal int; Real aceita int; Numero fallback
            if {target.base, source.base} <= {"Inteiro", "Real"}:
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
        for ta in program.types:
            self.aliases[ta.name] = ta.type_expr
        # valida aliases
        for ta in program.types:
            self.resolve_type(ta.type_expr)
        for fn in program.functions:
            if fn.name in self.functions:
                raise AxiaTypeError(f"funcao duplicada: {fn.name}", fn)
            self.functions[fn.name] = fn
        # constantes
        self.push_scope()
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
        self.pop_scope()
        self.report["functions_checked"] = len(program.functions)
        self.report["functions"] = [f.name for f in program.functions]
        self.report["types"] = sorted(self.aliases.keys())
        self.report["ok"] = True
        return dict(self.report)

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
        pt, _rt = fn_types[fn.name]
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
        if isinstance(st, ReturnStmt):
            if st.value is not None:
                self.infer_expr(st.value, {})
            return None
        if isinstance(st, ExprStmt):
            return self.infer_expr(st.expr, {})
        raise AxiaTypeError(f"statement nao suportado: {type(st).__name__}", st)

    # ----------------------------- expressões -----------------------------
    def infer_expr(self, expr: Expr, ctx: Dict[str, Any]) -> TypeInfo:
        if isinstance(expr, Paren):
            return self.infer_expr(expr.inner, ctx)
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
            if expr.op in ("==", "!=", "<", ">", "<=", ">="):
                return TypeInfo("Booleano", provenance="trusted")
            if expr.op == "+" and lt.base == "Texto":
                return TypeInfo("Texto", provenance=lt.provenance)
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
            if ot.base == "Namespace":
                return TypeInfo("Namespace", provenance="trusted")
            raise AxiaTypeError(f"membro '{expr.name}' invalido em {ot.describe()}", expr)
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
        if name in ("contem", "nao_contem"):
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
        raise AxiaTypeError(f"funcao global desconhecida: {name}", call)

    def _infer_taint_call(self, method: str, call: Call, ctx: Dict[str, Any]) -> TypeInfo:
        if method in ("bloquear", "submeter"):
            pos = _pos_args(call)
            if len(pos) < 2:
                raise AxiaTypeError("taint_guard.bloquear espera (estado, delta)", call)
            self.infer_expr(pos[0], ctx)
            # bloquear aceita trusted e untrusted (é a rota segura para untrusted)
            self.infer_expr(pos[1], ctx)
            return TypeInfo("Unit", provenance="trusted")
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
            raise AxiaTypeError(f"metodo desconhecido de EstadoDBSP: {method}", call)
        # Parser
        if rt.base == "Parser":
            if method == "proveniencia":
                if len(pos) != 1:
                    raise AxiaTypeError("parser.proveniencia(turno) espera 1 arg", call)
                self.infer_expr(pos[0], ctx)
                return TypeInfo("Texto", provenance="trusted")
            if method == "extrair_delta":
                if len(pos) != 1:
                    raise AxiaTypeError("parser.extrair_delta(turno) espera 1 arg", call)
                t = self.infer_expr(pos[0], ctx)
                prov = t.provenance or "trusted"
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
            return TypeInfo("Texto", provenance="trusted")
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


def check_program(program: Program) -> Dict[str, Any]:
    return TypeChecker().check_program(program)
