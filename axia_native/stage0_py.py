"""Stage0_Py — frontend, verificador e emissor C99 do núcleo Axia em Python.

Este é o estágio semente em Python da cadeia DDC (Diverse Double-Compiling):
  Stage0_Py(compiler/*.ax) == Stage0_C99(compiler/*.ax) == Stage1(compiler/*.ax).

O formato C99 emitido é determinístico e idêntico ao de `stage0_c99/axia_c0.c`
e ao do compilador auto-hospedado em `compiler/*.ax`.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from axia_lang import ast_nodes as A  # noqa: E402
from axia_lang.merkle_abt import blake3_hex  # noqa: E402
from axia_lang.parser import parse_source  # noqa: E402

ALLOWED_ANNOTATIONS = {
    "cirurgico", "uma_gpu", "persistente", "reversivel", "excelencia",
    "mul_zero", "orcamento",
}
ALLOWED_TYPE_BASES = {
    "Inteiro", "Texto", "Booleano", "Real", "Unit", "Lista", "Registro",
    "Segredo", "NaoConfiavel", "Unico", "Lente", "Caixa",
    "Json", "Natural", "ProvaPortao",
}
SIMPLE_BUILTINS = {
    "tamanho_texto", "subtexto", "substituir", "dividir", "minusculo",
    "indice_de", "termina_com", "comeca_com", "contem_literal", "contem",
    "nao_contem", "texto", "inteiro", "lista_obter", "lista_tamanho", "lista_adicionar",
    "intervalo", "codigo_caractere", "caractere_codigo", "blake3_texto",
    "falhar", "argumentos", "json_escapar", "json_obj",
}
SISTEMA_BUILTINS = {"ler_texto", "salvar_dados", "criar_diretorio", "arquivo_existe"}
PRINT_FUNCS = {0: "ax_bi_imprimir", 1: "ax_bi_imprimir1", 2: "ax_bi_imprimir2", 3: "ax_bi_imprimir3"}


class Stage0Error(Exception):
    pass


def _c_escape(s: str) -> str:
    out: List[str] = []
    for ch in s:
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        else:
            out.append(ch)
    return "".join(out)


def _is_no_mul(fn: A.FnDecl) -> bool:
    return any(a.name in ("mul_zero", "no_mul") for a in fn.annotations)


def _type_base_names(te: A.TypeExpr | None) -> Tuple[List[str], List[str]]:
    """Retorna (bases, proveniencias) de um TypeExpr recursivamente."""
    if te is None:
        return [], []
    bases = [te.base]
    provs = [te.provenance] if te.provenance else []
    for p in te.params or []:
        if getattr(p, "kind", "") == "type" and p.type is not None:
            b, pv = _type_base_names(p.type)
            bases.extend(b)
            provs.extend(pv)
    return bases, provs


def _walk_exprs(node: Any):
    if isinstance(node, A.Node):
        yield node
        for f in getattr(node, "__dataclass_fields__", {}):
            if f in ("line", "col", "source_line"):
                continue
            yield from _walk_exprs(getattr(node, f))
    elif isinstance(node, (list, tuple)):
        for x in node:
            yield from _walk_exprs(x)


def _expr_has_tainted_ref(expr: A.Expr, risky: Dict[str, str]) -> str | None:
    for n in _walk_exprs(expr):
        if isinstance(n, A.Ident) and n.name in risky:
            return risky[n.name]
    return None


def static_checks(program: A.Program) -> Dict[str, Any]:
    """Checagem estática do núcleo (anotações, @mul_zero, proveniência, linearidade)."""
    for fn in program.functions:
        anns = []
        for a in fn.annotations:
            if a.name not in ALLOWED_ANNOTATIONS:
                raise Stage0Error(f"anotacao desconhecida: @{a.name} em {fn.name}")
            anns.append(a.name)
        if _is_no_mul(fn):
            for n in _walk_exprs(fn.body):
                if isinstance(n, A.BinOp) and n.op == "*":
                    raise Stage0Error(f"@mul_zero violado em {fn.name}: operador '*' presente")
        # tipos declarados
        for p in fn.params:
            for base in _type_base_names(p.type_expr)[0]:
                if base not in ALLOWED_TYPE_BASES:
                    raise Stage0Error(f"tipo desconhecido: {base} em {fn.name}")
        ret_bases, _ = _type_base_names(fn.return_type)
        for base in ret_bases:
            if base not in ALLOWED_TYPE_BASES:
                raise Stage0Error(f"tipo de retorno desconhecido: {base} em {fn.name}")
        risky: Dict[str, str] = {}
        used: Dict[str, int] = {}
        for n in _walk_exprs(fn.body):
            if isinstance(n, A.LetStmt) and isinstance(n.pattern, str):
                bases, provs = _type_base_names(n.type_expr)
                if "Segredo" in bases:
                    risky[n.pattern] = "Segredo"
                elif "NaoConfiavel" in bases or "untrusted" in provs:
                    risky[n.pattern] = "NaoConfiavel"
                elif "Unico" in bases:
                    risky[n.pattern] = "Unico"
                for base in bases:
                    if base not in ALLOWED_TYPE_BASES:
                        raise Stage0Error(f"tipo desconhecido: {base} em {fn.name}")
        for n in _walk_exprs(fn.body):
            if isinstance(n, A.Ident) and n.name in risky:
                used[n.name] = used.get(n.name, 0) + 1
            if isinstance(n, A.Call):
                callee = n.callee.name if isinstance(n.callee, A.Ident) else (
                    n.callee.name if isinstance(n.callee, A.Member) else "")
                args = [a.value for a in n.args]
                if callee in ("imprimir", "print", "falhar"):
                    for arg in args:
                        rk = _expr_has_tainted_ref(arg, risky)
                        if rk in ("Segredo", "NaoConfiavel", "Unico"):
                            raise Stage0Error(f"vazamento de {rk} em chamada {callee} ({fn.name})")
            if isinstance(n, A.LetStmt) and isinstance(n.pattern, str):
                bases, provs = _type_base_names(n.type_expr)
                trusted_target = ("Segredo" not in bases and "NaoConfiavel" not in bases and "Unico" not in bases)
                rk = _expr_has_tainted_ref(n.init, risky)
                if rk in ("Segredo", "NaoConfiavel", "Unico") and trusted_target:
                    raise Stage0Error(f"atribuicao insegura de {rk} para {n.pattern} ({fn.name})")
            if isinstance(n, A.ReturnStmt) and n.value is not None:
                rk = _expr_has_tainted_ref(n.value, risky)
                if rk in ("Segredo", "NaoConfiavel", "Unico") and not any(
                        b in ("Segredo", "NaoConfiavel", "Unico") for b in ret_bases):
                    raise Stage0Error(f"retorno inseguro de {rk} em {fn.name}")
        for var, kind in risky.items():
            if kind == "Unico" and used.get(var, 0) > 1:
                raise Stage0Error(f"variavel Unico '{var}' usada {used[var]} vezes em {fn.name}")
    return {"ok": True, "functions": [f.name for f in program.functions]}


def _call_cname(node: A.Call) -> Tuple[str, List[str]]:
    args = [a.value for a in node.args]
    if any(a.name for a in node.args):
        raise Stage0Error("argumentos nomeados nao suportados no nucleo nativo")
    coded = [emit_expr(a) for a in args]
    callee = node.callee
    if isinstance(callee, A.Ident):
        name = callee.name
        if name in ("imprimir", "print"):
            if len(coded) == 0:
                return "ax_bi_imprimir", coded
            if len(coded) <= 3:
                return PRINT_FUNCS[len(coded)], coded
            return "ax_bi_imprimirN", [str(len(coded))] + coded
        if name in SIMPLE_BUILTINS:
            return "ax_bi_" + name, coded
        return "ax_fn_" + name, coded
    if isinstance(callee, A.Member) and isinstance(callee.obj, A.Ident) and callee.obj.name == "sistema":
        if callee.name not in SISTEMA_BUILTINS:
            raise Stage0Error(f"builtin de sistema desconhecido: {callee.name}")
        return "ax_bi_sistema_" + callee.name, coded
    raise Stage0Error(f"chamada nao suportada no nucleo nativo: {type(callee).__name__}")


def emit_expr(node: A.Expr) -> str:
    if isinstance(node, A.Paren):
        return emit_expr(node.inner)
    if isinstance(node, A.Literal):
        if node.kind == "int":
            return f"ax_int({int(node.value)})"
        if node.kind == "bool":
            return "ax_bool(1)" if node.value else "ax_bool(0)"
        if node.kind == "str":
            return f'ax_str("{_c_escape(str(node.value))}")'
        if node.kind == "unit":
            return "ax_unit()"
        if node.kind == "float":
            raise Stage0Error("literal Real nao suportado no nucleo nativo")
        raise Stage0Error(f"literal desconhecido: {node.kind}")
    if isinstance(node, A.Hole):
        return "ax_int(0)"
    if isinstance(node, A.Ident):
        return "v_" + node.name
    if isinstance(node, A.ListLiteral):
        els = [emit_expr(e) for e in node.elements]
        if not els:
            return "ax_list_new()"
        return f"ax_list_from({len(els)}, " + ", ".join(els) + ")"
    if isinstance(node, A.UnaryOp):
        inner = emit_expr(node.operand)
        if node.op == "-":
            return f"ax_neg({inner})"
        if node.op == "!":
            return f"ax_not({inner})"
        raise Stage0Error(f"operador unario nao suportado: {node.op}")
    if isinstance(node, A.BinOp):
        l, r = emit_expr(node.left), emit_expr(node.right)
        m = {
            "+": "ax_add", "-": "ax_sub", "*": "ax_mul", "/": "ax_div", "%": "ax_mod",
            "==": "ax_eq", "!=": "ax_neq", "<": "ax_lt", ">": "ax_gt", "<=": "ax_le", ">=": "ax_ge",
            "&&": "ax_and", "||": "ax_or",
        }
        if node.op not in m:
            raise Stage0Error(f"operador binario nao suportado: {node.op}")
        return f"{m[node.op]}({l}, {r})"
    if isinstance(node, A.Call):
        cname, coded = _call_cname(node)
        return f"{cname}(" + ", ".join(coded) + ")"
    raise Stage0Error(f"expressao nao suportada no nucleo nativo: {type(node).__name__}")


def emit_stmt(st: A.Stmt) -> str:
    if isinstance(st, A.LetStmt):
        if not isinstance(st.pattern, str):
            raise Stage0Error("pattern de tupla nao suportado no nucleo nativo")
        return f"  AxVal v_{st.pattern} = {emit_expr(st.init)};\n"
    if isinstance(st, A.AssignStmt):
        if not isinstance(st.target, A.Ident):
            raise Stage0Error("atribuicao so a variavel simples no nucleo nativo")
        return f"  v_{st.target.name} = {emit_expr(st.value)};\n"
    if isinstance(st, A.ReturnStmt):
        if st.value is None:
            return "  return ax_unit();\n"
        return f"  return {emit_expr(st.value)};\n"
    if isinstance(st, A.ExprStmt):
        return f"  (void)({emit_expr(st.expr)});\n"
    if isinstance(st, A.IfStmt):
        cond = emit_expr(st.cond)
        body = emit_block(st.then_block)
        out = f"  if (ax_truthy({cond})) {{\n{body}  }}"
        if st.else_branch is None:
            return out + "\n"
        if isinstance(st.else_branch, A.IfStmt):
            return out + " else {\n" + emit_stmt(st.else_branch) + "  }\n"
        return out + " else {\n" + emit_block(st.else_branch) + "  }\n"
    if isinstance(st, A.ForStmt):
        it = emit_expr(st.iterable)
        body = emit_block(st.body)
        return (
            f"  {{ AxVal __it = {it}; for (long long __ix = 0; "
            "ax_truthy(ax_lt(ax_int(__ix), ax_int(ax_list_len(__it)))); __ix = __ix + 1) { "
            f"AxVal v_{st.var} = ax_list_get(__it, ax_int(__ix));\n{body}  }} }}\n"
        )
    raise Stage0Error(f"statement nao suportado no nucleo nativo: {type(st).__name__}")


def emit_block(block: A.Block) -> str:
    return "".join(emit_stmt(s) for s in block.statements)


def _proto(fn: A.FnDecl) -> str:
    params = ", ".join(f"AxVal v_{p.name}" for p in fn.params) or "void"
    return f"static AxVal ax_fn_{fn.name}({params});"


def _definition(fn: A.FnDecl) -> str:
    params = ", ".join(f"AxVal v_{p.name}" for p in fn.params) or "void"
    body = emit_block(fn.body)
    return f"static AxVal ax_fn_{fn.name}({params}) {{\n{body}  return ax_unit();\n}}"


def compile_source(source: str, *, check: bool = True) -> str:
    """Compila um bundle Axia Core para C99 determinístico (Stage0_Py)."""
    if source.startswith("\ufeff"):
        source = source[1:]
    program = parse_source(source)
    if check:
        static_checks(program)
    names = [f.name for f in program.functions]
    if "principais" in names:
        entry = "principais"
    elif "main" in names:
        entry = "main"
    else:
        raise Stage0Error("programa sem funcao principais/main")
    digest = blake3_hex(source.encode("utf-8"))
    parts: List[str] = []
    parts.append("/* AXIA NATIVE C99 - gerado por axia_c0/Axia Core (deterministico) */\n")
    parts.append(f"/* AXIA-BLAKE3: {digest} */\n")
    parts.append('#include "axia_native.h"\n\n')
    for fn in program.functions:
        parts.append(_proto(fn) + "\n")
    parts.append("\n")
    for fn in program.functions:
        parts.append(_definition(fn) + "\n\n")
    parts.append(
        "int main(int argc, char **argv) {\n"
        "  ax_set_args(argc, argv);\n"
        f"  AxVal __ret = ax_fn_{entry}();\n"
        "  ax_emit_result(__ret);\n"
        "  return 0;\n"
        "}\n"
    )
    return "".join(parts)


def compile_file(path: str | Path, out: str | Path | None = None) -> str:
    src = Path(path).read_text(encoding="utf-8")
    c = compile_source(src)
    if out is not None:
        Path(out).write_text(c, encoding="utf-8", newline="\n")
    return c


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("-h", "--help"):
        print("uso: python -m axia_native.stage0_py compile <fonte.ax> [-o saida.c|saida.exe]")
        return 0
    if args[0] == "version":
        print("axia_stage0_py 0.6.6")
        return 0
    if args[0] == "compile" and len(args) >= 2:
        src = Path(args[1])
        out = Path(args[3]) if len(args) >= 4 and args[2] == "-o" else None
        if out is not None and out.suffix.lower() == ".exe":
            from .selfhost import compile_source_to_exe
            res = compile_source_to_exe(src.read_text(encoding="utf-8"), out)
            print(f"stage0_py: {out} ({res['exe_sha256'][:16]}…)")
            return 0
        c = compile_file(src, out)
        print(f"stage0_py: {len(c.encode('utf-8'))} bytes C99" + (f" -> {out}" if out else ""))
        return 0
    print("argumentos invalidos", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
