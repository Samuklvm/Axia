"""AST canônica da linguagem Axia v0.1.

Os campos de diagnóstico (`line`, `col`, `source_line`) permitem mensagens de
erro com linha/coluna/trecho, mas são excluídos de `to_canonical()` — assim
programas PT e EN com a mesma semântica produzem AST canônica idêntica.
"""

from __future__ import annotations

from dataclasses import dataclass, field, fields, is_dataclass
from typing import Any, Dict, List, Optional


def _canon(obj: Any) -> Any:
    if is_dataclass(obj) and not isinstance(obj, type) and hasattr(obj, "to_canonical"):
        return obj.to_canonical()
    if isinstance(obj, list):
        return [_canon(x) for x in obj]
    if isinstance(obj, tuple):
        return [_canon(x) for x in obj]
    if isinstance(obj, dict):
        return {str(k): _canon(v) for k, v in obj.items()}
    return obj


@dataclass
class Node:
    line: int = 0
    col: int = 0
    source_line: str = ""

    def to_canonical(self) -> Any:
        out: Dict[str, Any] = {"node": type(self).__name__}
        for f in fields(self):
            if f.name in ("line", "col", "source_line"):
                continue
            out[f.name] = _canon(getattr(self, f.name))
        return out

    def span_str(self) -> str:
        return f"linha {self.line}, coluna {self.col}"


@dataclass
class TypeParam(Node):
    """Parâmetro de bracket de tipo.

    kind='kw' → name=..., value=... (ex.: d=32, n=2600, c=0.05)
    kind='type' → type=TypeExpr (ex.: Q16, Entrada, Natural, L1[d=32])
    """
    kind: str = "type"
    name: Optional[str] = None
    value: Any = None
    type: Optional["TypeExpr"] = None


@dataclass
class TypeExpr(Node):
    base: str = ""
    params: List[TypeParam] = None  # type: ignore[assignment]
    provenance: Optional[str] = None
    resources: List["ResourceSpec"] = None  # type: ignore[assignment]

    def __post_init__(self):
        if self.params is None:
            self.params = []
        if self.resources is None:
            self.resources = []


@dataclass
class ResourceSpec(Node):
    name: str = ""
    args: List["CallArg"] = None  # type: ignore[assignment]

    def __post_init__(self):
        if self.args is None:
            self.args = []


@dataclass
class Annotation(Node):
    name: str = ""
    args: List["CallArg"] = None  # type: ignore[assignment]

    def __post_init__(self):
        if self.args is None:
            self.args = []


@dataclass
class Program(Node):
    imports: List["ImportDecl"] = None  # type: ignore[assignment]
    types: List["TypeAlias"] = None  # type: ignore[assignment]
    consts: List["ConstDecl"] = None  # type: ignore[assignment]
    functions: List["FnDecl"] = None  # type: ignore[assignment]
    portals: List["PortalDecl"] = None  # type: ignore[assignment]
    externs: List["ExternFnDecl"] = None  # type: ignore[assignment]
    enums: List["EnumDecl"] = None  # type: ignore[assignment]
    structs: List["StructDecl"] = None  # type: ignore[assignment]
    contracts: List["ContractDecl"] = None  # type: ignore[assignment]

    def __post_init__(self):
        if self.imports is None:
            self.imports = []
        if self.types is None:
            self.types = []
        if self.consts is None:
            self.consts = []
        if self.functions is None:
            self.functions = []
        if self.portals is None:
            self.portals = []
        if self.externs is None:
            self.externs = []
        if self.enums is None:
            self.enums = []
        if self.structs is None:
            self.structs = []
        if self.contracts is None:
            self.contracts = []

    def to_canonical(self) -> Any:
        # Mantem compatibilidade retroativa exata com snapshots AST existentes quando
        # enums/structs/contracts estiverem vazios.
        out = super().to_canonical()
        for k in ("enums", "structs", "contracts"):
            if not out.get(k):
                out.pop(k, None)
        return out


@dataclass
class ExternFnDecl(Node):
    """Declaração FFI nativa `extern "C" ["lib"] fn nome(params) -> Ret;`."""
    name: str = ""
    abi: str = "C"
    link_lib: Optional[str] = None
    params: List["Param"] = None  # type: ignore[assignment]
    return_type: Optional[TypeExpr] = None

    def __post_init__(self):
        if self.params is None:
            self.params = []


@dataclass
class ImportDecl(Node):
    path: List[str] = None  # type: ignore[assignment]
    names: List[str] = None  # type: ignore[assignment]
    alias: Optional[str] = None

    def __post_init__(self):
        if self.path is None:
            self.path = []
        if self.names is None:
            self.names = []


@dataclass
class TypeAlias(Node):
    name: str = ""
    type_expr: TypeExpr = None  # type: ignore[assignment]


@dataclass
class ConstDecl(Node):
    name: str = ""
    type_expr: TypeExpr = None  # type: ignore[assignment]
    value: "Expr" = None  # type: ignore[assignment]


@dataclass
class Param(Node):
    name: str = ""
    type_expr: TypeExpr = None  # type: ignore[assignment]


@dataclass
class FnDecl(Node):
    name: str = ""
    params: List[Param] = None  # type: ignore[assignment]
    return_type: Optional[TypeExpr] = None
    body: "Block" = None  # type: ignore[assignment]
    annotations: List[Annotation] = None  # type: ignore[assignment]

    def __post_init__(self):
        if self.params is None:
            self.params = []
        if self.annotations is None:
            self.annotations = []


@dataclass
class Block(Node):
    statements: List["Stmt"] = None  # type: ignore[assignment]

    def __post_init__(self):
        if self.statements is None:
            self.statements = []


# ----------------------------- Statements -----------------------------
@dataclass
class Stmt(Node):
    pass


@dataclass
class LetStmt(Stmt):
    pattern: Any = None             # str (IDENT) ou TuplePattern
    type_expr: Optional[TypeExpr] = None
    init: "Expr" = None  # type: ignore[assignment]
    mutable: bool = False


@dataclass
class TuplePattern(Node):
    names: List[str] = None  # type: ignore[assignment]

    def __post_init__(self):
        if self.names is None:
            self.names = []


@dataclass
class AssignStmt(Stmt):
    target: "Expr" = None  # type: ignore[assignment]
    value: "Expr" = None  # type: ignore[assignment]


@dataclass
class IfStmt(Stmt):
    cond: "Expr" = None  # type: ignore[assignment]
    then_block: Block = None  # type: ignore[assignment]
    else_branch: Optional[Any] = None  # Block ou IfStmt


@dataclass
class ForStmt(Stmt):
    var: str = ""
    iterable: "Expr" = None  # type: ignore[assignment]
    body: Block = None  # type: ignore[assignment]


@dataclass
class WhileStmt(Stmt):
    cond: "Expr" = None  # type: ignore[assignment]
    body: Block = None  # type: ignore[assignment]


@dataclass
class ArenaStmt(Stmt):
    name: str = ""
    body: Block = None  # type: ignore[assignment]


@dataclass
class ReturnStmt(Stmt):
    value: Optional["Expr"] = None


@dataclass
class ExprStmt(Stmt):
    expr: "Expr" = None  # type: ignore[assignment]


@dataclass
class CastExpr(Node):
    """Conversão explícita `expr as f64` / `expr como i64`."""
    expr: "Expr" = None  # type: ignore[assignment]
    target_type: TypeExpr = None  # type: ignore[assignment]


# ----------------------------- Expressions -----------------------------
@dataclass
class Expr(Node):
    pass


@dataclass
class Hole(Expr):
    """Buraco de síntese `??` (preenchido por CEGIS / shift-add 0-MUL)."""
    expected: Optional[str] = None


@dataclass
class Literal(Expr):
    kind: str = ""       # "int", "float", "str", "bool", "unit"
    value: Any = None


@dataclass
class Ident(Expr):
    name: str = ""


@dataclass
class ListLiteral(Expr):
    elements: List[Expr] = None  # type: ignore[assignment]

    def __post_init__(self):
        if self.elements is None:
            self.elements = []


@dataclass
class CallArg(Node):
    name: Optional[str] = None
    value: Expr = None  # type: ignore[assignment]


@dataclass
class Call(Expr):
    callee: Expr = None  # type: ignore[assignment]
    args: List[CallArg] = None  # type: ignore[assignment]

    def __post_init__(self):
        if self.args is None:
            self.args = []


@dataclass
class Member(Expr):
    obj: Expr = None  # type: ignore[assignment]
    name: str = ""


@dataclass
class BinOp(Expr):
    op: str = ""
    left: Expr = None  # type: ignore[assignment]
    right: Expr = None  # type: ignore[assignment]


@dataclass
class UnaryOp(Expr):
    op: str = ""
    operand: Expr = None  # type: ignore[assignment]


@dataclass
class Paren(Expr):
    inner: Expr = None  # type: ignore[assignment]


# ===========================================================================
# Dialeto declarativo Portal (Camada +5): DBSP -> Web Incremental
# ===========================================================================
@dataclass
class ThemeDecl(Node):
    """Tema tipado: tokens de design (cor.*, fonte.*, raio.*, sombra.*, espaco.*)
    + `modo` (dark/light)."""
    name: str = ""
    mode: str = "dark"
    tokens: Dict[str, Any] = field(default_factory=dict)


@dataclass
class UIStateDecl(Node):
    """Estado reativo de UI gerenciado por deltas (Δ == 0 não re-renderiza)."""
    name: str = ""
    type_expr: TypeExpr = None  # type: ignore[assignment]
    value: "Expr" = None  # type: ignore[assignment]


@dataclass
class ObjectEntry(Node):
    key: str = ""
    value: "Expr" = None  # type: ignore[assignment]


@dataclass
class ActionStmt(Node):
    """Instrução declarativa de ação de UI.

    kind: definir | anexar | limpar | mesclar | chamar
    """
    kind: str = ""
    target: str = ""
    expr: Optional["Expr"] = None


@dataclass
class ActionDecl(Node):
    """Ação de UI: local (`executar`) ou rota HTTP (`rota`, `metodo`, `corpo`,
    `ao_sucesso`, `ao_erro`). Pode ser marcada [trusted] ou [untrusted]."""
    name: str = ""
    provenance: str = "trusted"
    attrs: Dict[str, "Expr"] = field(default_factory=dict)
    corpo: List[ObjectEntry] = field(default_factory=list)
    executar: List[Any] = field(default_factory=list)
    ao_sucesso: List[ActionStmt] = field(default_factory=list)
    ao_erro: List[Any] = field(default_factory=list)


@dataclass
class ViewParam(Node):
    name: str = ""
    type_expr: TypeExpr = None  # type: ignore[assignment]


@dataclass
class ViewElement(Node):
    tag: str = ""
    props: Dict[str, "Expr"] = field(default_factory=dict)
    pos_args: List["Expr"] = field(default_factory=list)
    children: List["ViewElement"] = field(default_factory=list)


@dataclass
class ViewDecl(Node):
    name: str = ""
    params: List[ViewParam] = field(default_factory=list)
    root: Optional[ViewElement] = None


@dataclass
class AtmosferaDecl(Node):
    """Motor de fundo vivo declarativo (Portal-Atmos ?): imagem/fisica MUL=0."""
    name: str = ""
    config: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PortalDecl(Node):
    name: str = ""
    default_theme: Optional[str] = None
    themes: List[ThemeDecl] = field(default_factory=list)
    atmosferas: List[AtmosferaDecl] = field(default_factory=list)
    styles: List[str] = field(default_factory=list)
    states: List[UIStateDecl] = field(default_factory=list)
    actions: List[ActionDecl] = field(default_factory=list)
    views: List[ViewDecl] = field(default_factory=list)
    # v0.5: documento HTML/JS literal (layout de referência aprovado) compilado pelo Portal
    raw_document: Optional[str] = None
    raw_script: Optional[str] = None


@dataclass
class ActionRef(Expr):
    """Referência `@acao` usada em props de evento (`ao_clicar=@enviar`)."""
    name: str = ""


@dataclass
class EnumVariant(Node):
    name: str = ""
    payload_types: List[TypeExpr] = field(default_factory=list)


@dataclass
class EnumDecl(Node):
    name: str = ""
    type_params: List[str] = field(default_factory=list)
    variants: List[EnumVariant] = field(default_factory=list)


@dataclass
class StructField(Node):
    name: str = ""
    type_expr: TypeExpr = None  # type: ignore[assignment]


@dataclass
class StructDecl(Node):
    name: str = ""
    type_params: List[str] = field(default_factory=list)
    annotations: List[Annotation] = field(default_factory=list)
    fields: List[StructField] = field(default_factory=list)
    is_soa: bool = False
    align_bytes: int = 8


@dataclass
class ContractDecl(Node):
    name: str = ""
    type_params: List[str] = field(default_factory=list)
    methods: List["FnDecl"] = field(default_factory=list)


@dataclass
class MatchArm(Node):
    pattern: str = ""
    bind_vars: List[str] = field(default_factory=list)
    body: Any = None  # Block ou Expr


@dataclass
class MatchStmt(Stmt):
    scrutinee: Expr = None  # type: ignore[assignment]
    arms: List[MatchArm] = field(default_factory=list)


@dataclass
class TryExpr(Expr):
    """Operador pos-fixo `?` de propagacao deterministica para Resultado<T,E>/Opcao<T>."""
    expr: Expr = None  # type: ignore[assignment]


def canonical_ast(program: Program) -> Dict[str, Any]:
    return program.to_canonical()
