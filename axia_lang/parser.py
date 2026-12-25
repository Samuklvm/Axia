"""Parser recursivo descendente da linguagem Axia v0.1 (PT/EN -> mesma AST)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, List, Optional

from .ast_nodes import (
    ActionDecl, ActionRef, ActionStmt, Annotation, ArenaStmt, AssignStmt, AtmosferaDecl, BinOp, Block,
    Call, CallArg, CastExpr, ConstDecl, ContractDecl, EnumDecl, EnumVariant, Expr, ExprStmt, ExternFnDecl,
    FnDecl, ForStmt, Hole, Ident, IfStmt, ImportDecl, LetStmt, ListLiteral, Literal, MatchArm, MatchStmt,
    Member, ObjectEntry, Param, Paren, PortalDecl, Program, ResourceSpec, ReturnStmt, Stmt,
    StructDecl, StructField, ThemeDecl, TryExpr, TuplePattern, TypeAlias, TypeExpr, TypeParam,
    UIStateDecl, UnaryOp, ViewDecl, ViewElement, ViewParam, WhileStmt,
)
from .lexer import (
    KEYWORDS, PORTAL_ELEMENT_ALIASES, PORTAL_KEYWORDS, Token, parse_number, tokenize,
)

# Palavras-chave também podem ser nomes de membro após '.' (ex.: obj.tipo, conta.para)
_MEMBER_KEYWORD_KINDS = frozenset(KEYWORDS.values()) | frozenset(PORTAL_KEYWORDS.values())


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
            elif self.at("EXTERN"):
                for ext in self.parse_extern():
                    prog.externs.append(ext)
            elif self.at("AT", "FN") or (self.at("IDENT") and self.cur.value == "funcao" and self.peek().kind == "IDENT"):
                anns: List[Annotation] = []
                while self.at("AT"):
                    anns.append(self.parse_annotation())
                if self.at("IDENT") and self.cur.value in ("estrutura", "struct") and self.peek().kind == "IDENT":
                    prog.structs.append(self.parse_struct(anns))
                else:
                    prog.functions.append(self.parse_fn(anns))
            elif self.at("IDENT") and self.cur.value == "enum" and self.peek().kind == "IDENT":
                prog.enums.append(self.parse_enum())
            elif self.at("IDENT") and self.cur.value in ("estrutura", "struct") and self.peek().kind == "IDENT":
                prog.structs.append(self.parse_struct([]))
            elif self.at("IDENT") and self.cur.value in ("contrato", "contract") and self.peek().kind == "IDENT":
                prog.contracts.append(self.parse_contract())
            elif self.at("IDENT") and self.cur.value == "portal":
                prog.portals.append(self.parse_portal())
            elif self.at("IDENT") and self.cur.value in (
                "tema", "theme", "estado_ui", "ui_state", "visao", "view",
                "acao", "action", "estilo", "style",
            ):
                # Dialeto Portal: declarações também aceitas no nível de topo.
                if not prog.portals:
                    prog.portals.append(PortalDecl(**self._span(self.cur), name="AxiaApp"))
                self._parse_portal_item(prog.portals[-1])
            else:
                raise AxiaParseError(
                    "esperado declaracao (importar/tipo/const/fn/portal) no nivel de topo", self.cur)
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
                if self.at("NUMBER") and self.peek().kind == "DOTDOT":
                    lo = parse_number(self.advance().value)
                    self.advance()  # ..
                    hi = parse_number(self.expect("NUMBER", "limite superior de faixa").value)
                    params.append(TypeParam(**self._span(ptok), kind="range", name=f"{lo}..{hi}", value=(lo, hi)))
                elif self.at("IDENT") and self.peek().kind == "EQ":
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

    # ----------------------------- extern "C" FFI -----------------------------
    def _parse_extern_sig(self, abi: str, link_lib: Optional[str]) -> ExternFnDecl:
        start = self.cur
        self.expect("FN")
        name = self.expect("IDENT", "nome da funcao extern").value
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
        self.expect("SEMI")
        return ExternFnDecl(**self._span(start), name=name, abi=abi, link_lib=link_lib,
                            params=params, return_type=ret)

    def parse_extern(self) -> List[ExternFnDecl]:
        self.expect("EXTERN")
        abi = "C"
        if self.at("STRING"):
            abi = self.advance().value
        link_lib: Optional[str] = None
        if self.match("LPAREN"):
            link_lib = self.expect("STRING", "nome da biblioteca nativa").value
            self.expect("RPAREN")
        out: List[ExternFnDecl] = []
        if self.match("LBRACE"):
            while not self.at("RBRACE"):
                if self.at("EOF"):
                    raise AxiaParseError("bloco extern sem '}'", self.cur)
                out.append(self._parse_extern_sig(abi, link_lib))
            self.expect("RBRACE")
        else:
            out.append(self._parse_extern_sig(abi, link_lib))
        return out

    # ----------------------------- enum / struct / contract (v0.8) -----------------------------
    def _parse_generic_params(self) -> List[str]:
        tparams: List[str] = []
        if self.match("LBRACKET"):
            if not self.at("RBRACKET"):
                while True:
                    tparams.append(self.expect("IDENT", "parametro de tipo").value)
                    if not self.match("COMMA"):
                        break
            self.expect("RBRACKET")
        return tparams

    def parse_enum(self) -> EnumDecl:
        tok = self.advance()  # enum
        name = self.expect("IDENT", "nome do enum").value
        tparams = self._parse_generic_params()
        self.expect("LBRACE")
        variants: List[EnumVariant] = []
        while not self.at("RBRACE"):
            if self.at("EOF"):
                raise AxiaParseError("enum sem '}'", tok)
            vtok = self.expect("IDENT", "variante do enum")
            ptypes: List[TypeExpr] = []
            if self.match("LPAREN"):
                if not self.at("RPAREN"):
                    while True:
                        ptypes.append(self.parse_type_expr())
                        if not self.match("COMMA"):
                            break
                self.expect("RPAREN")
            variants.append(EnumVariant(**self._span(vtok), name=vtok.value, payload_types=ptypes))
            if not self.match("COMMA"):
                break
        self.expect("RBRACE")
        return EnumDecl(**self._span(tok), name=name, type_params=tparams, variants=variants)

    def parse_struct(self, annotations: List[Annotation]) -> StructDecl:
        tok = self.advance()  # estrutura / struct
        name = self.expect("IDENT", "nome da estrutura").value
        tparams = self._parse_generic_params()
        self.expect("LBRACE")
        sfields: List[StructField] = []
        while not self.at("RBRACE"):
            if self.at("EOF"):
                raise AxiaParseError("estrutura sem '}'", tok)
            ftok = self.expect("IDENT", "nome do campo")
            self.expect("COLON")
            ftype = self.parse_type_expr()
            sfields.append(StructField(**self._span(ftok), name=ftok.value, type_expr=ftype))
            if not (self.match("COMMA") or self.match("SEMI")):
                break
        self.expect("RBRACE")
        is_soa = any(a.name.lower() == "soa" for a in annotations)
        align_b = 64 if is_soa else 8
        return StructDecl(**self._span(tok), name=name, type_params=tparams,
                          annotations=annotations, fields=sfields, is_soa=is_soa, align_bytes=align_b)

    def parse_contract(self) -> ContractDecl:
        tok = self.advance()  # contrato / contract
        name = self.expect("IDENT", "nome do contrato").value
        tparams = self._parse_generic_params()
        self.expect("LBRACE")
        methods: List[FnDecl] = []
        while not self.at("RBRACE"):
            if self.at("EOF"):
                raise AxiaParseError("contrato sem '}'", tok)
            mtok = self.cur
            if self.at("FN") or (self.at("IDENT") and self.cur.value == "funcao"):
                self.advance()
            else:
                raise AxiaParseError("esperado fn/funcao no contrato", self.cur)
            mname = self.expect("IDENT", "nome do metodo").value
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
            ret = self.parse_type_expr() if self.match("ARROW") else None
            self.expect("SEMI")
            methods.append(FnDecl(**self._span(mtok), name=mname, params=params, return_type=ret, body=Block(**self._span(mtok), statements=[])))
        self.expect("RBRACE")
        return ContractDecl(**self._span(tok), name=name, type_params=tparams, methods=methods)

    def parse_match(self) -> MatchStmt:
        tok = self.advance()  # escolha / match
        scrut = self.parse_expr()
        self.expect("LBRACE")
        arms: List[MatchArm] = []
        while not self.at("RBRACE"):
            if self.at("EOF"):
                raise AxiaParseError("bloco match/escolha sem '}'", tok)
            ptok = self.cur
            if self.at("IDENT"):
                pat = self.parse_dotted_name()
            elif self.at("NUMBER", "STRING", "TRUE", "FALSE"):
                pat = str(self.advance().value)
            else:
                raise AxiaParseError("padrao de match/escolha esperado", self.cur)
            binds: List[str] = []
            if self.match("LPAREN"):
                if not self.at("RPAREN"):
                    while True:
                        binds.append(self.expect("IDENT", "variavel ligada").value)
                        if not self.match("COMMA"):
                            break
                self.expect("RPAREN")
            self.expect("FAT_ARROW", "'=>'")
            if self.at("LBRACE"):
                body: Any = self.parse_block()
            else:
                body = self.parse_expr()
            self.match("COMMA")
            self.match("SEMI")
            arms.append(MatchArm(**self._span(ptok), pattern=pat, bind_vars=binds, body=body))
        self.expect("RBRACE")
        return MatchStmt(**self._span(tok), scrutinee=scrut, arms=arms)

    # ----------------------------- funções -----------------------------
    def parse_fn(self, pre_annotations: Optional[List[Annotation]] = None) -> FnDecl:
        start = self.cur
        annotations: List[Annotation] = list(pre_annotations or [])
        while self.at("AT"):
            annotations.append(self.parse_annotation())
        if self.at("FN"):
            self.advance()
        elif self.at("IDENT") and self.cur.value == "funcao":
            self.advance()
        else:
            self.expect("FN")
        name = self.expect("IDENT", "nome da funcao").value
        self._parse_generic_params()  # generics opcionais em fn nome[T](...)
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
        if self.at("WHILE"):
            tok = self.advance()
            cond = self.parse_expr()
            body = self.parse_block()
            return WhileStmt(**self._span(tok), cond=cond, body=body)
        if self.at("IDENT") and self.cur.value in ("escolha", "match") and self.peek().kind not in ("EQ", "SEMI", "DOT", "LPAREN"):
            return self.parse_match()
        if self.at("ARENA"):
            tok = self.advance()
            aname = self.expect("IDENT", "nome da arena").value
            body = self.parse_block()
            return ArenaStmt(**self._span(tok), name=aname, body=body)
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
        return self.parse_or()

    def parse_or(self) -> Expr:
        left = self.parse_and()
        while self.at("OR"):
            op = self.advance()
            right = self.parse_and()
            left = BinOp(**self._span(op), op="||", left=left, right=right)
        return left

    def parse_and(self) -> Expr:
        left = self.parse_equality()
        while self.at("AND"):
            op = self.advance()
            right = self.parse_equality()
            left = BinOp(**self._span(op), op="&&", left=left, right=right)
        return left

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
                if self.cur.kind == "IDENT" or self.cur.kind in _MEMBER_KEYWORD_KINDS:
                    name = self.advance().value
                else:
                    name = self.expect("IDENT", "nome de membro").value
                expr = Member(**self._span(dot), obj=expr, name=name)
                continue
            if self.at("LPAREN"):
                lp = self.advance()
                args = self.parse_call_args()
                self.expect("RPAREN")
                expr = Call(**self._span(lp), callee=expr, args=args)
                continue
            if self.at("AS"):
                as_tok = self.advance()
                target_t = self.parse_type_expr()
                expr = CastExpr(**self._span(as_tok), expr=expr, target_type=target_t)
                continue
            if self.at("QUESTION"):
                q_tok = self.advance()
                expr = TryExpr(**self._span(q_tok), expr=expr)
                continue
            break
        return expr

    def parse_primary(self) -> Expr:
        tok = self.cur
        if tok.kind == "HOLE":
            self.advance()
            return Hole(**self._span(tok))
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


# ===========================================================================
# Dialeto declarativo Portal (Camada +5): DBSP -> Web Incremental
# ===========================================================================
class PortalParserMixin:
    """Métodos de parsing do dialeto Portal (misturados em Parser abaixo)."""

    def _path_to_expr(self, path: str, tok: Token) -> Expr:
        parts = path.split(".")
        expr: Expr = Ident(**self._span(tok), name=parts[0])
        for part in parts[1:]:
            expr = Member(**self._span(tok), obj=expr, name=part)
        return expr

    def _parse_portal_item(self, portal: PortalDecl) -> None:
        if self.cur.kind != "IDENT":
            raise AxiaParseError("item de portal esperado (tema/estado_ui/visao/acao/estilo)", self.cur)
        word = self.cur.value
        kw = PORTAL_KEYWORDS.get(word)
        if kw == "THEME":
            portal.themes.append(self.parse_theme())
        elif kw == "ATMOSPHERE":
            portal.atmosferas.append(self.parse_atmosphere())
        elif kw == "UI_STATE":
            portal.states.append(self.parse_ui_state())
        elif kw == "VIEW":
            portal.views.append(self.parse_view())
        elif kw == "ACTION":
            portal.actions.append(self.parse_action())
        elif kw == "STYLE":
            self.advance()
            value = self.expect("STRING", "texto CSS entre aspas triplas").value
            self.match("SEMI")
            portal.styles.append(value)
        elif word in ("documento", "document", "html_documento"):
            self.advance()
            value = self.expect("STRING", "texto HTML entre aspas triplas").value
            self.match("SEMI")
            portal.raw_document = value
        elif word in ("logica", "script", "logica_ui"):
            self.advance()
            value = self.expect("STRING", "texto JS entre aspas triplas").value
            self.match("SEMI")
            portal.raw_script = value
        elif word in ("tema_padrao", "default_theme"):
            self.advance()
            self.expect("EQ")
            portal.default_theme = self.expect("STRING", "nome do tema padrao").value
            self.expect("SEMI")
        else:
            raise AxiaParseError(
                "item de portal desconhecido (use tema/atmosfera/estado_ui/visao/acao/estilo)", self.cur)

    def parse_portal(self) -> PortalDecl:
        tok = self.expect("IDENT", "portal")
        if tok.value != "portal":
            raise AxiaParseError("esperado 'portal'", tok)
        name = self.expect("IDENT", "nome do portal").value
        self.expect("LBRACE")
        portal = PortalDecl(**self._span(tok), name=name)
        while not self.at("RBRACE"):
            if self.at("EOF"):
                raise AxiaParseError("bloco portal sem '}' de fechamento", tok)
            self._parse_portal_item(portal)
        self.expect("RBRACE")
        return portal

    def parse_theme(self) -> ThemeDecl:
        tok = self.advance()  # tema/theme
        name = self.expect("IDENT", "nome do tema").value
        self.expect("LBRACE")
        tokens: dict = {}
        while not self.at("RBRACE"):
            if self.at("EOF"):
                raise AxiaParseError("bloco tema sem '}' de fechamento", tok)
            key_tok = self.cur
            key = self.parse_dotted_name()
            if key == "mode":
                key = "modo"
            if not (self.match("COLON") or self.match("EQ")):
                raise AxiaParseError("esperado ':' apos token de design", self.cur)
            value = self.parse_literal_value()
            self.expect("SEMI")
            tokens[key] = value
        self.expect("RBRACE")
        mode = str(tokens.get("modo", tokens.get("mode", "dark"))).lower()
        return ThemeDecl(**self._span(tok), name=name, mode=mode, tokens=tokens)

    def parse_atmosphere(self) -> AtmosferaDecl:
        tok = self.advance()  # atmosfera/atmosphere
        name = self.expect("IDENT", "nome da atmosfera").value
        self.expect("LBRACE")
        config: dict = {}
        while not self.at("RBRACE"):
            if self.at("EOF"):
                raise AxiaParseError("bloco atmosfera sem '}' de fechamento", tok)
            key = self.parse_dotted_name()
            if not (self.match("COLON") or self.match("EQ")):
                raise AxiaParseError("esperado ':' apos chave da atmosfera", self.cur)
            value = self.parse_literal_value()
            self.expect("SEMI")
            config[key] = value
        self.expect("RBRACE")
        return AtmosferaDecl(**self._span(tok), name=name, config=config)

    def parse_ui_state(self) -> UIStateDecl:
        tok = self.advance()  # estado_ui/ui_state
        name = self.expect("IDENT", "nome do estado_ui").value
        self.expect("COLON")
        te = self.parse_type_expr()
        self.expect("EQ")
        value = self.parse_expr()
        self.expect("SEMI")
        return UIStateDecl(**self._span(tok), name=name, type_expr=te, value=value)

    def parse_view(self) -> ViewDecl:
        tok = self.advance()  # visao/view
        name = self.expect("IDENT", "nome da visao").value
        self.expect("LPAREN")
        params: List[ViewParam] = []
        if not self.at("RPAREN"):
            while True:
                ptok = self.cur
                pname = self.expect("IDENT", "nome do parametro da visao").value
                self.expect("COLON")
                pte = self.parse_type_expr()
                params.append(ViewParam(**self._span(ptok), name=pname, type_expr=pte))
                if not self.match("COMMA"):
                    break
                if self.at("RPAREN"):
                    break
        self.expect("RPAREN")
        if self.match("LBRACE"):
            # Sintaxe com chaves: visao App() { coluna { ... } }
            while self.match("SEMI", "COMMA"):
                pass
            root = self.parse_view_element()
            while self.match("SEMI", "COMMA"):
                pass
            self.expect("RBRACE")
        else:
            root = self.parse_view_element()
        return ViewDecl(**self._span(tok), name=name, params=params, root=root)

    def parse_view_element(self) -> ViewElement:
        tok = self.cur
        if tok.kind != "IDENT":
            raise AxiaParseError("elemento de visao esperado (ex.: coluna, texto, botao)", tok)
        raw = self.advance().value
        tag = PORTAL_ELEMENT_ALIASES.get(raw.lower(), raw.lower())
        props: dict = {}
        pos_args: List[Expr] = []
        if self.match("LPAREN"):
            if not self.at("RPAREN"):
                while True:
                    # Nome de prop pode ser palavra contextual (ex.: `como`, `tipo`)
                    # desde que seguido de '=' ou ':'; assim a gramática v0.1
                    # permanece intacta fora do dialeto Portal.
                    if (self.peek().kind in ("EQ", "COLON")
                            and self.cur.kind not in ("EOF", "LPAREN", "LBRACE", "STRING", "NUMBER")
                            and str(self.cur.value).isidentifier()):
                        pname = self.advance().value
                        self.advance()  # = ou :
                        props[pname] = self.parse_view_value()
                    else:
                        pos_args.append(self.parse_view_value())
                    if not self.match("COMMA"):
                        break
                    if self.at("RPAREN"):
                        break
            self.expect("RPAREN")
        children: List[ViewElement] = []
        if self.at("LBRACE"):
            self.advance()
            while not self.at("RBRACE"):
                if self.at("EOF"):
                    raise AxiaParseError("elemento de visao sem '}' de fechamento", tok)
                children.append(self.parse_view_element())
                while self.match("SEMI", "COMMA"):
                    pass
            self.expect("RBRACE")
        return ViewElement(**self._span(tok), tag=tag, props=props, pos_args=pos_args, children=children)

    def parse_view_value(self) -> Expr:
        if self.at("AT"):
            at_tok = self.advance()
            name = self.expect("IDENT", "nome da acao apos @").value
            return ActionRef(**self._span(at_tok), name=name)
        return self.parse_expr()

    def parse_object_block(self) -> List[ObjectEntry]:
        tok = self.expect("LBRACE")
        entries: List[ObjectEntry] = []
        while not self.at("RBRACE"):
            if self.at("EOF"):
                raise AxiaParseError("bloco corpo sem '}' de fechamento", tok)
            ktok = self.expect("IDENT", "chave do corpo")
            if not (self.match("COLON") or self.match("EQ")):
                raise AxiaParseError("esperado ':' no corpo da acao", self.cur)
            val = self.parse_expr()
            entries.append(ObjectEntry(**self._span(ktok), key=ktok.value, value=val))
            self.match("COMMA", "SEMI")
        self.expect("RBRACE")
        return entries

    def parse_action_stmt_block(self, normal_allowed: bool = False) -> List[Any]:
        tok = self.expect("LBRACE")
        out: List[Any] = []
        kind_map = {"SET": "definir", "APPEND": "anexar", "CLEAR": "limpar",
                    "MERGE": "mesclar", "CALL": "chamar"}
        while not self.at("RBRACE"):
            if self.at("EOF"):
                raise AxiaParseError("bloco de acao sem '}' de fechamento", tok)
            if self.at("IDENT") and self.cur.value in (
                "definir", "set", "anexar", "append", "limpar", "clear",
                "mesclar", "merge", "chamar", "call",
            ):
                ktok = self.advance()
                kind = kind_map[PORTAL_KEYWORDS[ktok.value]]
                if kind == "limpar":
                    target = self.parse_dotted_name()
                    self.expect("SEMI")
                    out.append(ActionStmt(**self._span(ktok), kind=kind, target=target, expr=None))
                elif kind == "chamar":
                    target = self.expect("IDENT", "nome da acao chamada").value
                    self.expect("SEMI")
                    out.append(ActionStmt(**self._span(ktok), kind=kind, target=target, expr=None))
                elif kind == "mesclar":
                    if self.at("IDENT"):
                        target = self.parse_dotted_name()
                        if self.match("EQ"):
                            expr = self.parse_expr()
                        else:
                            expr = self._path_to_expr(target, ktok)
                    else:
                        self.expect("EQ")
                        target = ""
                        expr = self.parse_expr()
                    self.expect("SEMI")
                    out.append(ActionStmt(**self._span(ktok), kind=kind, target=target, expr=expr))
                else:  # definir / anexar
                    target = self.parse_dotted_name()
                    self.expect("EQ")
                    expr = self.parse_expr()
                    self.expect("SEMI")
                    out.append(ActionStmt(**self._span(ktok), kind=kind, target=target, expr=expr))
            elif normal_allowed:
                out.append(self.parse_stmt())
            else:
                raise AxiaParseError(
                    "esperado definir/anexar/limpar/mesclar/chamar no bloco da acao", self.cur)
        self.expect("RBRACE")
        return out

    def parse_action(self) -> ActionDecl:
        tok = self.advance()  # acao/action
        name = self.expect("IDENT", "nome da acao").value
        provenance = "trusted"
        if self.match("LBRACKET"):
            ptok = self.cur
            prov = self.expect("IDENT", "proveniencia [trusted] ou [untrusted]").value.lower()
            if prov not in ("trusted", "untrusted"):
                raise AxiaParseError("proveniencia de acao deve ser trusted ou untrusted", ptok)
            provenance = prov
            self.expect("RBRACKET")
        attrs: dict = {}
        corpo: List[ObjectEntry] = []
        executar: List[Any] = []
        ao_sucesso: List[ActionStmt] = []
        ao_erro: List[Any] = []
        # atributos no cabeçalho: acao x [trusted] metodo="POST" rota="/api/..." { ... }
        while not self.at("LBRACE"):
            if self.at("EOF"):
                raise AxiaParseError("acao sem bloco '{'", tok)
            key = self.expect("IDENT", "atributo da acao (rota/metodo/periodo...)").value
            if not (self.match("EQ") or self.match("COLON")):
                raise AxiaParseError("esperado '=' apos atributo da acao", self.cur)
            attrs[key] = self.parse_expr()
        self.expect("LBRACE")
        while not self.at("RBRACE"):
            if self.at("EOF"):
                raise AxiaParseError("bloco acao sem '}' de fechamento", tok)
            ktok = self.expect("IDENT", "bloco/atributo da acao")
            word = ktok.value
            if word in ("corpo", "body"):
                self.match("COLON", "EQ")
                corpo.extend(self.parse_object_block())
            elif word in ("executar", "run"):
                executar.extend(self.parse_action_stmt_block(normal_allowed=True))
            elif word in ("ao_sucesso", "on_success"):
                ao_sucesso.extend(self.parse_action_stmt_block())
            elif word in ("ao_erro", "on_error"):
                ao_erro.extend(self.parse_action_stmt_block())
            else:
                if not (self.match("EQ") or self.match("COLON")):
                    raise AxiaParseError("esperado ':' ou '=' apos atributo da acao", self.cur)
                attrs[word] = self.parse_expr()
                self.expect("SEMI")
        self.expect("RBRACE")
        return ActionDecl(**self._span(tok), name=name, provenance=provenance, attrs=attrs,
                          corpo=corpo, executar=executar, ao_sucesso=ao_sucesso, ao_erro=ao_erro)


# Mistura os métodos do dialeto Portal no Parser (mesma instância/estado).
for _name in (
    "_path_to_expr", "_parse_portal_item", "parse_portal", "parse_theme",
    "parse_atmosphere",
    "parse_ui_state", "parse_view", "parse_view_element", "parse_view_value",
    "parse_object_block", "parse_action_stmt_block", "parse_action",
):
    setattr(Parser, _name, getattr(PortalParserMixin, _name))


def _find_import_file(path_parts: List[str], importer: "Path") -> Optional["Path"]:
    if not path_parts or path_parts[0] == "axia":
        return None
    repo_root = Path(__file__).resolve().parents[1]
    rel = Path(*path_parts).with_suffix(".ax")
    cands = [
        importer.parent / rel,
        importer.parent.parent / rel,
        repo_root / rel,
        Path.cwd() / rel,
    ]
    for c in cands:
        try:
            if c.exists() and c.is_file():
                return c.resolve()
        except Exception:
            continue
    return None


def _merge_imported(prog: Program, imp: Program, is_root: bool) -> None:
    have_types = {t.name for t in prog.types}
    for t in imp.types:
        if t.name not in have_types:
            prog.types.append(t)
            have_types.add(t.name)
    have_consts = {c.name for c in prog.consts}
    for c in imp.consts:
        if c.name not in have_consts:
            prog.consts.append(c)
            have_consts.add(c.name)
    have_fns = {f.name for f in prog.functions}
    for f in imp.functions:
        if f.name in ("principais", "main") and not is_root:
            continue
        if f.name not in have_fns:
            prog.functions.append(f)
            have_fns.add(f.name)
    prog.portals.extend(imp.portals)


def _resolve_imports(prog: Program, base_path: Path, seen: set[Path], sources: List[str]) -> None:
    for imp in list(prog.imports):
        target = _find_import_file(list(imp.path), base_path)
        if target is None or target in seen:
            continue
        seen.add(target)
        text = target.read_text(encoding="utf-8-sig")
        sources.append(text)
        sub = parse_source(text)
        _resolve_imports(sub, target, seen, sources)
        _merge_imported(prog, sub, is_root=False)


def parse_file_with_sources(path: str | Path) -> tuple[Program, tuple[str, ...]]:
    """Devolve a árvore resolvida e os textos lidos uma só vez, em ordem de visita."""
    p = Path(path).resolve()
    sources = [p.read_text(encoding="utf-8-sig")]
    program = parse_source(sources[0])
    _resolve_imports(program, p, {p}, sources)
    return program, tuple(sources)


def parse_file(path: str | Path) -> Program:
    return parse_file_with_sources(path)[0]
