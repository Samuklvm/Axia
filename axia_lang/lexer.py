"""Lexer da linguagem Axia v0.1 (gramática bilíngue PT/EN unificada)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List


class AxiaLexError(Exception):
    def __init__(self, message: str, line: int, col: int, source_line: str = "") -> None:
        self.message = message
        self.line = line
        self.col = col
        self.source_line = source_line
        super().__init__(self._format())

    def _format(self) -> str:
        trecho = self.source_line.rstrip("\n")
        pointer = (" " * max(self.col - 1, 0)) + "^"
        return (f"AxiaLexError: {self.message} ({self.line}:{self.col})\n"
                f"  {trecho}\n  {pointer}")


@dataclass
class Token:
    kind: str
    value: str
    line: int
    col: int
    source_line: str

    def __repr__(self) -> str:  # pragma: no cover
        return f"Token({self.kind!r}, {self.value!r}, {self.line}:{self.col})"


# Palavras-chave bilíngues -> espécie canônica (mesma AST para PT e EN).
KEYWORDS: Dict[str, str] = {
    # funções
    "fn": "FN", "operador": "FN", "operator": "FN",
    # declarações
    "let": "LET", "deixe": "LET",
    "mut": "MUT", "var": "MUT",
    "const": "CONST",
    "tipo": "TYPE", "type": "TYPE",
    "importar": "IMPORT", "import": "IMPORT",
    "como": "AS", "as": "AS",
    # controle
    "se": "IF", "if": "IF",
    "senao": "ELSE", "else": "ELSE",
    "para": "FOR", "for": "FOR",
    "em": "IN", "in": "IN",
    "enquanto": "WHILE", "while": "WHILE",
    "retorne": "RETURN", "return": "RETURN",
    # memoria e FFI
    "arena": "ARENA",
    "extern": "EXTERN",
    # booleanos
    "verdadeiro": "TRUE", "true": "TRUE",
    "falso": "FALSE", "false": "FALSE",
}

TWO_CHAR = {
    "==": "EQEQ", "!=": "NEQ", "<=": "LE", ">=": "GE", "->": "ARROW",
    "=>": "FAT_ARROW", "..": "DOTDOT",
    "&&": "AND", "||": "OR", "??": "HOLE",
}
ONE_CHAR = {
    "+": "PLUS", "-": "MINUS", "*": "STAR", "/": "SLASH", "%": "PERCENT",
    "<": "LT", ">": "GT", "=": "EQ", ":": "COLON", ";": "SEMI", ",": "COMMA",
    ".": "DOT", "(": "LPAREN", ")": "RPAREN", "{": "LBRACE", "}": "RBRACE",
    "[": "LBRACKET", "]": "RBRACKET", "@": "AT", "!": "BANG", "?": "QUESTION",
}
UNIT_SUFFIXES = ("KiB", "MiB", "GiB", "GB", "MB", "Bytes", "ms", "us", "px", "s")

# Dialeto declarativo Portal (Camada +5): palavras contextuais bilíngues PT/EN.
# Ficam FORA de KEYWORDS para preservar 100% da gramática Axia v0.1 (nomes de
# estado como `tema`/`modo` continuam identificadores válidos).
PORTAL_KEYWORDS: Dict[str, str] = {
    "portal": "PORTAL",
    "tema": "THEME", "theme": "THEME",
    "estado_ui": "UI_STATE", "ui_state": "UI_STATE",
    "visao": "VIEW", "view": "VIEW",
    "acao": "ACTION", "action": "ACTION",
    "estilo": "STYLE", "style": "STYLE",
    "atmosfera": "ATMOSPHERE", "atmosphere": "ATMOSPHERE",
    "definir": "SET", "set": "SET",
    "anexar": "APPEND", "append": "APPEND",
    "limpar": "CLEAR", "clear": "CLEAR",
    "mesclar": "MERGE", "merge": "MERGE",
    "chamar": "CALL", "call": "CALL",
}

PORTAL_ELEMENT_ALIASES: Dict[str, str] = {
    "coluna": "coluna", "column": "coluna",
    "linha": "linha", "row": "linha",
    "painel": "painel", "panel": "painel",
    "cartao": "cartao", "card": "cartao",
    "texto": "texto", "text": "texto",
    "botao": "botao", "button": "botao",
    "campo": "campo", "field": "campo", "input": "campo",
    "lista": "lista", "list": "lista",
    "codigo": "codigo", "code": "codigo",
    "pilula": "pilula", "pill": "pilula",
    "divisor": "divisor", "divider": "divisor",
    "icone": "icone", "icon": "icone",
    "markdown": "markdown",
    "detalhes": "detalhes", "details": "detalhes",
    "texto_seguro": "texto_seguro", "safe_text": "texto_seguro",
    "cartao_fonte": "cartao_fonte", "source_card": "cartao_fonte",
    "html_cru": "html_cru", "raw_html": "html_cru",
}


def tokenize(source: str) -> List[Token]:
    tokens: List[Token] = []
    if source.startswith("\ufeff"):
        source = source[1:]
    i = 0
    n = len(source)
    line = 1
    line_start = 0

    def col_of(pos: int) -> int:
        return pos - line_start + 1

    def src_line(ln: int) -> str:
        lines = source.splitlines()
        return lines[ln - 1] if 1 <= ln <= len(lines) else ""

    while i < n:
        c = source[i]
        if c == "\n":
            line += 1
            line_start = i + 1
            i += 1
            continue
        if c in " \t\r":
            i += 1
            continue
        # comentário //
        if c == "/" and i + 1 < n and source[i + 1] == "/":
            while i < n and source[i] != "\n":
                i += 1
            continue
        # string tripla (Portal: CSS/estilos crus multi-linha; sem escapes)
        if c == '"' and source.startswith('"""', i):
            start = i
            start_line = line
            start_col = col_of(i)
            i += 3
            out = []
            closed = False
            while i < n:
                if source.startswith('"""', i):
                    i += 3
                    closed = True
                    break
                ch = source[i]
                out.append(ch)
                if ch == "\n":
                    line += 1
                    line_start = i + 1
                i += 1
            if not closed:
                raise AxiaLexError("string tripla literal nao fechada", start_line, start_col, src_line(start_line))
            tokens.append(Token("STRING", "".join(out), start_line, start_col, src_line(start_line)))
            continue
        # string
        if c == '"':
            start = i
            start_line = line
            start_col = col_of(i)
            i += 1
            out = []
            closed = False
            while i < n:
                ch = source[i]
                if ch == "\\":
                    if i + 1 >= n:
                        break
                    nxt = source[i + 1]
                    esc = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\"}.get(nxt, nxt)
                    out.append(esc)
                    i += 2
                    continue
                if ch == '"':
                    i += 1
                    closed = True
                    break
                if ch == "\n":
                    break
                out.append(ch)
                i += 1
            if not closed:
                raise AxiaLexError("string literal nao fechada", start_line, start_col, src_line(start_line))
            tokens.append(Token("STRING", "".join(out), start_line, start_col, src_line(start_line)))
            continue
        # número (com notação científica 1e-3 e sufixo de unidade opcional)
        if c.isdigit():
            start = i
            start_col = col_of(i)
            while i < n and (source[i].isdigit() or source[i] == "."):
                # evita consumir ponto de membro após inteiro sem dígito seguinte
                if source[i] == "." and (i + 1 >= n or not source[i + 1].isdigit()):
                    break
                i += 1
            if i < n and source[i] in ("e", "E"):
                j = i + 1
                if j < n and source[j] in ("+", "-"):
                    j += 1
                if j < n and source[j].isdigit():
                    i = j
                    while i < n and source[i].isdigit():
                        i += 1
            # sufixo de unidade (s/ms/KiB/MiB/GB/MB)
            for suf in ("KiB", "MiB", "GiB", "GB", "MB", "ms", "s"):
                if source.startswith(suf, i):
                    i += len(suf)
                    break
            lex = source[start:i]
            tokens.append(Token("NUMBER", lex, line, start_col, src_line(line)))
            continue
        # identificador/palavra-chave
        if c.isalpha() or c == "_":
            start = i
            start_col = col_of(i)
            while i < n and (source[i].isalnum() or source[i] == "_"):
                i += 1
            word = source[start:i]
            kind = KEYWORDS.get(word, "IDENT")
            tokens.append(Token(kind, word, line, start_col, src_line(line)))
            continue
        # operadores de 2 caracteres
        if i + 1 < n and source[i:i + 2] in TWO_CHAR:
            op = source[i:i + 2]
            tokens.append(Token(TWO_CHAR[op], op, line, col_of(i), src_line(line)))
            i += 2
            continue
        # operadores de 1 caractere
        if c in ONE_CHAR:
            tokens.append(Token(ONE_CHAR[c], c, line, col_of(i), src_line(line)))
            i += 1
            continue
        raise AxiaLexError(f"caractere inesperado {c!r}", line, col_of(i), src_line(line))
    tokens.append(Token("EOF", "", line, col_of(n), src_line(line)))
    return tokens


def parse_number(lexeme: str):
    """Converte literal numérico com sufixo opcional em int/float."""
    unit = ""
    for suf in ("KiB", "MiB", "GiB", "GB", "MB", "ms", "s"):
        if lexeme.endswith(suf) and len(lexeme) > len(suf):
            unit = suf
            lexeme = lexeme[: -len(suf)]
            break
    val = float(lexeme) if ("." in lexeme or "e" in lexeme or "E" in lexeme) else int(lexeme)
    if unit == "KiB":
        return int(val * 1024)
    if unit == "MiB":
        return int(val * 1024 * 1024)
    if unit == "GiB":
        return int(val * 1024 * 1024 * 1024)
    if unit == "GB":
        return int(val * 1000 * 1000 * 1000)
    if unit == "MB":
        return int(val * 1000 * 1000)
    if unit == "ms":
        return float(val) / 1000.0
    if unit == "s":
        return val
    return val
