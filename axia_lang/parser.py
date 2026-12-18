"""Parser recursivo descendente da linguagem Axia v0.1 (PT/EN -> mesma AST)."""

from __future__ import annotations

from typing import Any, List, Optional

from .ast_nodes import (
    Annotation, AssignStmt, BinOp, Block, Call, CallArg, ConstDecl, Expr,
    ExprStmt, FnDecl, ForStmt, Ident, IfStmt, ImportDecl, LetStmt, ListLiteral,
    Literal, Member, Param, Paren, Program, ResourceSpec, ReturnStmt, Stmt,
    TuplePattern, TypeAlias, TypeExpr, TypeParam, UnaryOp,
)
from .lexer import Token, parse_number, tokenize


class AxiaParseError(Exception):
    def __init__(self, message: str, token: Token) -> None:
        self.message = message
        self.token = token
        self.line = token.line
        self.col = token.col
        self.source_line = token.source_line
        super().__init__(self._format())

    def _format(self) -> str:
        trecho = self.source_line.rstrip("\n")
        pointer = (" " * max(self.col - 1, 0)) + "^"
        return (f"AxiaParseError: {self.message} (linha {self.line}, coluna {self.col})\n"
                f"  {trecho}\n  {pointer}")


class Parser:
    def __init__(self, tokens: List[Token]) -> None:
        self.tokens = tokens
        self.pos = 0

    # ----------------------------- utilitários -----------------------------
    @property
    def cur(self) -> Token:
        return self.tokens[self.pos]

    def peek(self, off: int = 1) -> Token:
        j = min(self.pos + off, len(self.tokens) - 1)
        return self.tokens[j]

    def at(self, *kinds: str) -> bool:
        return self.cur.kind in kinds

    def advance(self) -> Token:
        tok = self.cur
        if tok.kind != "EOF":
            self.pos += 1
        return tok

    def match(self, *kinds: str) -> Optional[Token]:
        if self.cur.kind in kinds:
            return self.advance()
        return None

    def expect(self, kind: str, what: Optional[str] = None) -> Token:
        if self.cur.kind != kind:
            got = self.cur.value if self.cur.kind != "EOF" else "fim de arquivo"
            raise AxiaParseError(f"esperado {what or kind}, encontrado {got!r}", self.cur)
        return self.advance()

    def _span(self, tok: Token) -> dict:
        return {"line": tok.line, "col": tok.col, "source_line": tok.source_line}

    # ----------------------------- programa -----------------------------
    def parse_program(self) -> Program:
        start = self.cur
        prog = Program(**self._span(start))
        while not self.at("EOF"):
            if self.at("IMPORT"):
                prog.imports.append(self.parse_import())
            elif self.at("TYPE"):
                prog.types.append(self.parse_type_alias())
            elif self.at("CONST"):
                prog.consts.append(self.parse_const())
            elif self.at("AT", "FN"):
                prog.functions.append(self.parse_fn())
            else:
                raise AxiaParseError(
                    "esperado declaracao (importar/tipo/const/fn) no nivel de topo", self.cur)
        return prog

    def parse_import(self) -> ImportDecl:
        tok = self.expect("IMPORT")
        path: List[str] = []
        names: List[str] = []
        if not self.at("IDENT"):
            raise AxiaParseError("esperado caminho de importacao", self.cur)
        path.append(self.advance().value)
        while self.match("DOT"):
            if self.match("LBRACE"):
                if not self.at("RBRACE"):
                    while True:
                        names.append(self.expect("IDENT", "nome importado").value)
                        if not self.match("COMMA"):
                            break
                self.expect("RBRACE")
                break
            if not self.at("IDENT"):
                raise AxiaParseError("esperado identificador apos '.'", self.cur)
            path.append(self.advance().value)
        alias = None
        if self.match("AS"):
            alias = self.expect("IDENT", "alias").value
        self.expect("SEMI")
        return ImportDecl(**self._span(tok), path=path, names=names, alias=alias)

    def parse_type_alias(self) -> TypeAlias:
        tok = self.expect("TYPE")
        name = self.expect("IDENT", "nome do tipo").value
        self.expect("EQ")
        te = self.parse_type_expr()
        self.expect("SEMI")
        return TypeAlias(**self._span(tok), name=name, type_expr=te)

    def parse_const(self) -> ConstDecl:
        tok = self.expect("CONST")
        name = self.expect("IDENT", "nome da constante").value
        self.expect("COLON")
        te = self.parse_type_expr()
        self.expect("EQ")
        value = self.parse_expr()
        self.expect("SEMI")
        return ConstDecl(**self._span(tok), name=name, type_expr=te, value=value)

    # ----------------------------- anotações / tipos -----------------------------
    def parse_dotted_name(self) -> str:
        parts = [self.expect("IDENT", "nome").value]
        while self.at("DOT"):
            # não consome DOT se for seguido de RBRACE/etc; nome pontuado simples
            if self.peek().kind != "IDENT":
                break
            self.advance()
            parts.append(self.advance().value)
        return ".".join(parts)

    def parse_call_args(self) -> List[CallArg]:
        args: List[CallArg] = []
        if self.at("RPAREN"):
            return args
        while True:
            t0 = self.cur
            if self.at("IDENT") and self.peek().kind == "EQ":
                name = self.advance().value
                self.advance()  # =
                val = self.parse_expr()
                args.append(CallArg(**self._span(t0), name=name, value=val))
            else:
                val = self.parse_expr()
                args.append(CallArg(**self._span(t0), name=None, value=val))
            if not self.match("COMMA"):
                break
            if self.at("RPAREN"):
                break
        return args

    def parse_annotation(self) -> Annotation:
        tok = self.expect("AT")
        name = self.parse_dotted_name()
        args: List[CallArg] = []
        if self.match("LPAREN"):
            args = self.parse_call_args()
            self.expect("RPAREN")
        return Annotation(**self._span(tok), name=name, args=args)

    def parse_literal_value(self) -> Any:
        tok = self.cur
        if tok.kind == "NUMBER":
            self.advance()
            return parse_number(tok.value)
        if tok.kind == "STRING":
            self.advance()
            return tok.value
        if tok.kind == "TRUE":
            self.advance()
            return True
        if tok.kind == "FALSE":
            self.advance()
            return False
        if tok.kind == "IDENT":
            self.advance()
            return tok.value
        if tok.kind == "MINUS" and self.peek().kind == "NUMBER":
            self.advance()
            num = self.advance()
            return -parse_number(num.value)
        raise AxiaParseError("esperado valor literal", self.cur)

    def parse_type_expr(self) -> TypeExpr:
        start = self.cur
        base_tok = self.expect("IDENT", "tipo base")
        base = base_tok.value
        params: List[TypeParam] = []
        provenance: Optional[str] = None
        while self.at("LBRACKET"):
            lb = self.advance()
            # proveniência [trusted] / [untrusted] (bracket isolado)
            if self.at("IDENT") and self.cur.value in ("trusted", "untrusted") and self.peek().kind == "RBRACKET":
                if provenance is not None:
                    raise AxiaParseError("proveniencia duplicada no tipo", self.cur)
                provenance = self.advance().value
                self.expect("RBRACKET")
                continue
            # lista de parâmetros separados por ';' ou ','
            while True:
                ptok = self.cur
                if self.at("IDENT") and self.peek().kind == "EQ":
                    name = self.advance().value
                    self.advance()
                    val = self.parse_literal_value()
                    params.append(TypeParam(**self._span(ptok), kind="kw", name=name, value=val))
                else:
                    nested = self.parse_type_expr()
                    params.append(TypeParam(**self._span(ptok), kind="type", type=nested))
                if self.at("SEMI", "COMMA"):
                    self.advance()
                    if self.at("RBRACKET"):
                        break
                    continue
                break
            self.expect("RBRACKET")
        resources: List[ResourceSpec] = []
        while self.at("AT"):
            at_tok = self.advance()
            rname = self.parse_dotted_name()
            rargs: List[CallArg] = []
            if self.match("LPAREN"):
                rargs = self.parse_call_args()
                self.expect("RPAREN")
            resources.append(ResourceSpec(**self._span(at_tok), name=rname, args=rargs))
        return TypeExpr(**self._span(start), base=base, params=params,
                        provenance=provenance, resources=resources)

    # ----------------------------- funções -----------------------------
    def parse_fn(self) -> FnDecl:
        start = self.cur
        annotations: List[Annotation] = []
        while self.at("AT"):
            annotations.append(self.parse_annotation())
        self.expect("FN")
        name = self.expect("IDENT", "nome da funcao").value
        self.expect("LPAREN")
        params: List[Param] = []
        if not self.at("RPAREN"):
            while True:
                ptok = self.cur
                pname = self.expect("IDENT", "nome do parametro").value
                self.expect("COLON")
                ptype = self.parse_type_expr()
                params.append(Param(**self._span(ptok), name=pname, type_expr=ptype))
                if not self.match("COMMA"):
                    break
                if self.at("RPAREN"):
                    break
        self.expect("RPAREN")
        ret: Optional[TypeExpr] = None
        if self.match("ARROW"):
            ret = self.parse_type_expr()
        body = self.parse_block()
        return FnDecl(**self._span(start), name=name, params=params, return_type=ret,
                       body=body, annotations=annotations)

    def parse_block(self) -> Block:
        tok = self.expect("LBRACE")
        stmts: List[Stmt] = []
        while not self.at("RBRACE"):
            if self.at("EOF"):
                raise AxiaParseError("bloco sem '}' de fechamento", tok)
            stmts.append(self.parse_stmt())
        self.expect("RBRACE")
        return Block(**self._span(tok), statements=stmts)

    def parse_stmt(self) -> Stmt:
        if self.at("LET", "MUT"):
            tok = self.advance()
            mutable = tok.kind == "MUT"
            if self.at("LPAREN"):
                self.advance()
                names: List[str] = []
                if not self.at("RPAREN"):
                    while True:
                        names.append(self.expect("IDENT", "nome no pattern").value)
                        if not self.match("COMMA"):
                            break
                self.expect("RPAREN")
                pattern: Any = TuplePattern(**self._span(tok), names=names)
            else:
                pattern = self.expect("IDENT", "nome da variavel").value
            te: Optional[TypeExpr] = None
            if self.match("COLON"):
                te = self.parse_type_expr()
            self.expect("EQ")
            init = self.parse_expr()
            self.expect("SEMI")
            return LetStmt(**self._span(tok), pattern=pattern, type_expr=te, init=init, mutable=mutable)
        if self.at("IF"):
            return self.parse_if()
        if self.at("FOR"):
            tok = self.advance()
            var = self.expect("IDENT", "variavel do loop").value
            self.expect("IN")
            it = self.parse_expr()
            body = self.parse_block()
            return ForStmt(**self._span(tok), var=var, iterable=it, body=body)
        if self.at("RETURN"):
            tok = self.advance()
            val = None
            if not self.at("SEMI"):
                val = self.parse_expr()
            self.expect("SEMI")
            return ReturnStmt(**self._span(tok), value=val)
        # atribuição ou expressão
        start_tok = self.cur
        expr = self.parse_expr()
        if self.match("EQ"):
            if not isinstance(expr, (Ident, Member)):
                raise AxiaParseError("alvo de atribuicao invalido", start_tok)
            value = self.parse_expr()
            self.expect("SEMI")
            return AssignStmt(**self._span(start_tok), target=expr, value=value)
        self.expect("SEMI")
        return ExprStmt(**self._span(start_tok), expr=expr)

    def parse_if(self) -> IfStmt:
        tok = self.expect("IF")
        cond = self.parse_expr()
        then_b = self.parse_block()
        else_b = None
        if self.match("ELSE"):
            if self.at("IF"):
                else_b = self.parse_if()
            else:
                else_b = self.parse_block()
        return IfStmt(**self._span(tok), cond=cond, then_block=then_b, else_branch=else_b)

    # ----------------------------- expressões -----------------------------
    def parse_expr(self) -> Expr:
        return self.parse_equality()

    def parse_equality(self) -> Expr:
        left = self.parse_comparison()
        while self.at("EQEQ", "NEQ"):
            op = self.advance()
            right = self.parse_comparison()
            left = BinOp(**self._span(op), op=op.value, left=left, right=right)
        return left

    def parse_comparison(self) -> Expr:
        left = self.parse_additive()
        while self.at("LT", "GT", "LE", "GE"):
            op = self.advance()
            right = self.parse_additive()
            left = BinOp(**self._span(op), op=op.value, left=left, right=right)
        return left

    def parse_additive(self) -> Expr:
        left = self.parse_multiplicative()
        while self.at("PLUS", "MINUS"):
            op = self.advance()
            right = self.parse_multiplicative()
            left = BinOp(**self._span(op), op=op.value, left=left, right=right)
        return left

    def parse_multiplicative(self) -> Expr:
        left = self.parse_unary()
        while self.at("STAR", "SLASH", "PERCENT"):
            op = self.advance()
            right = self.parse_unary()
            left = BinOp(**self._span(op), op=op.value, left=left, right=right)
        return left

    def parse_unary(self) -> Expr:
        if self.at("MINUS", "BANG"):
            op = self.advance()
            operand = self.parse_unary()
            return UnaryOp(**self._span(op), op=op.value, operand=operand)
        return self.parse_postfix()

    def parse_postfix(self) -> Expr:
        expr = self.parse_primary()
        while True:
            if self.at("DOT"):
                dot = self.advance()
                name = self.expect("IDENT", "nome de membro").value
                expr = Member(**self._span(dot), obj=expr, name=name)
                continue
            if self.at("LPAREN"):
                lp = self.advance()
                args = self.parse_call_args()
                self.expect("RPAREN")
                expr = Call(**self._span(lp), callee=expr, args=args)
                continue
            break
        return expr

    def parse_primary(self) -> Expr:
        tok = self.cur
        if tok.kind == "NUMBER":
            self.advance()
            val = parse_number(tok.value)
            kind = "int" if isinstance(val, int) and not isinstance(val, bool) else "float"
            return Literal(**self._span(tok), kind=kind, value=val)
        if tok.kind == "STRING":
            self.advance()
            return Literal(**self._span(tok), kind="str", value=tok.value)
        if tok.kind == "TRUE":
            self.advance()
            return Literal(**self._span(tok), kind="bool", value=True)
        if tok.kind == "FALSE":
            self.advance()
            return Literal(**self._span(tok), kind="bool", value=False)
        if tok.kind == "IDENT":
            self.advance()
            return Ident(**self._span(tok), name=tok.value)
        if tok.kind == "LPAREN":
            self.advance()
            inner = self.parse_expr()
            self.expect("RPAREN")
            return Paren(**self._span(tok), inner=inner)
        if tok.kind == "LBRACKET":
            self.advance()
            elems: List[Expr] = []
            if not self.at("RBRACKET"):
                while True:
                    elems.append(self.parse_expr())
                    if not self.match("COMMA"):
                        break
                    if self.at("RBRACKET"):
                        break
            self.expect("RBRACKET")
            return ListLiteral(**self._span(tok), elements=elems)
        raise AxiaParseError("expressao esperada", self.cur)


def parse_source(source: str) -> Program:
    tokens = tokenize(source)
    return Parser(tokens).parse_program()


def parse_file(path: str | Path) -> Program:
    from pathlib import Path
    p = Path(path)
    return parse_source(p.read_text(encoding="utf-8"))
