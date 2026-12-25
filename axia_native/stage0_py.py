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
from axia_lang.parser import parse_file_with_sources, parse_source  # noqa: E402

ALLOWED_ANNOTATIONS = {
    "cirurgico", "uma_gpu", "persistente", "reversivel", "excelencia",
    "mul_zero", "no_mul", "orcamento",
}
ALLOWED_TYPE_BASES = {
    "Inteiro", "i64", "Texto", "Booleano", "Real", "f64", "f32", "Unit",
    "Lista", "Registro", "Segredo", "NaoConfiavel", "Unico", "Lente",
    "Caixa", "Json", "Natural", "ProvaPortao", "Resultado",
}
# Builtins globais: nome -> (min_args, max_args, ret_type) (-1 = variadico)
BUILTIN_SIGS: Dict[str, Tuple[int, int, str]] = {
    "imprimir": (0, -1, "Unit"),
    "print": (0, -1, "Unit"),
    "tamanho_texto": (1, 1, "Inteiro"),
    "subtexto": (3, 3, "Texto"),
    "substituir": (3, 3, "Texto"),
    "dividir": (2, 2, "Lista"),
    "minusculo": (1, 1, "Texto"),
    "indice_de": (2, 2, "Inteiro"),
    "termina_com": (2, 2, "Booleano"),
    "comeca_com": (2, 2, "Booleano"),
    "contem_literal": (2, 2, "Booleano"),
    "contem": (2, 2, "Booleano"),
    "nao_contem": (2, 2, "Booleano"),
    "texto": (1, 1, "Texto"),
    "inteiro": (1, 1, "Inteiro"),
    "real": (1, 1, "f64"),
    "f64": (1, 1, "f64"),
    "f32": (1, 1, "f32"),
    "formatar_f64": (2, 2, "Texto"),
    "formatar_real": (2, 2, "Texto"),
    "lista_obter": (2, 2, "Any"),
    "lista_tamanho": (1, 1, "Inteiro"),
    "lista_adicionar": (2, 2, "Lista"),
    "intervalo": (2, 2, "Lista"),
    "codigo_caractere": (2, 2, "Inteiro"),
    "caractere_codigo": (1, 1, "Texto"),
    "blake3_texto": (1, 1, "Texto"),
    "falhar": (1, 1, "Unit"),
    "argumentos": (0, 0, "Lista"),
    "json_escapar": (1, 1, "Texto"),
    "json_obj": (2, 2, "Texto"),
}
SIMPLE_BUILTINS = {k for k in BUILTIN_SIGS if k not in ("imprimir", "print")}
SISTEMA_SIGS: Dict[str, Tuple[int, int, str]] = {
    "ler_texto": (1, 1, "Texto"),
    "salvar_dados": (2, 2, "Booleano"),
    "criar_diretorio": (1, 1, "Booleano"),
    "arquivo_existe": (1, 1, "Booleano"),
}
SISTEMA_BUILTINS = set(SISTEMA_SIGS.keys())
WIN32_SIGS: Dict[str, Tuple[int, int, str]] = {
    "ram_total_mb": (0, 0, "f64"),
    "ram_usada_mb": (0, 0, "f64"),
    "ram_livre_mb": (0, 0, "f64"),
    "ram_uso_pct": (0, 0, "f64"),
    "cpu_uso_pct": (0, 0, "f64"),
    "cpu_nucleos": (0, 0, "Inteiro"),
    "pid_atual": (0, 0, "Inteiro"),
    "processo_ram_kb": (1, 1, "f64"),
    "processo_privada_kb": (1, 1, "f64"),
    "listar_processos": (1, 1, "Lista"),
    "trim_working_set": (1, 1, "Booleano"),
    "temperatura_cpu_c": (0, 0, "Texto"),
    "temperatura_cpu_f64": (0, 0, "f64"),
    "sensor_ok": (1, 1, "Booleano"),
    "sensor_valor": (1, 1, "f64"),
    "dormir_ms": (1, 1, "Unit"),
    "timestamp_ms": (0, 0, "Inteiro"),
    "escrever_pipe_json": (2, 2, "Booleano"),
}
WIN32_BUILTINS = set(WIN32_SIGS.keys())
PRINT_FUNCS = {0: "ax_bi_imprimir", 1: "ax_bi_imprimir1", 2: "ax_bi_imprimir2", 3: "ax_bi_imprimir3"}


class Stage0Error(Exception):
    def __init__(self, message: str, *, code: str = "AXIA-E1000",
                 source_name: str = "<input>", line: int = 0, col: int = 0) -> None:
        self.code = code
        self.source_name = source_name
        self.line = int(line or 0)
        self.col = int(col or 0)
        loc = f"{source_name}:{self.line}:{self.col}: " if self.line else ""
        super().__init__(f"[{code}] {loc}{message}")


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


def _suggest(name: str, pool: Sequence[str], max_dist: int = 2) -> List[str]:
    lo = name.lower()
    hits = []
    for c in sorted(set(pool)):
        d = _levenshtein(lo, c.lower())
        if 0 < d <= max_dist:
            hits.append((d, c))
    hits.sort(key=lambda x: (x[0], x[1]))
    return [c for _, c in hits[:3]]


def _norm_type(base: str | None) -> str:
    if not base:
        return "Any"
    if base in ("Inteiro", "i64", "Natural"):
        return "Inteiro"
    if base in ("Real", "f64", "f32"):
        return "Real"
    return base


def _types_compatible(expected: str, actual: str) -> bool:
    e, a = _norm_type(expected), _norm_type(actual)
    if e in ("Any", "?", "Registro", "Json", "Segredo", "NaoConfiavel", "Unico", "Lente", "Caixa", "Resultado"):
        return True
    if a in ("Any", "?", "Registro", "Json", "Segredo", "NaoConfiavel", "Unico", "Lente", "Caixa", "Resultado"):
        return True
    if e == a:
        return True
    if e == "Real" and a == "Inteiro":
        return True
    return False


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


def _infer_native_expr_type(
    expr: A.Expr,
    env: Dict[str, str],
    fn_sigs: Dict[str, Tuple[List[str], str]],
    source_name: str,
) -> str:
    if isinstance(expr, A.Paren):
        return _infer_native_expr_type(expr.inner, env, fn_sigs, source_name)
    if isinstance(expr, A.Literal):
        if expr.kind == "int":
            return "Inteiro"
        if expr.kind == "float":
            return "Real"
        if expr.kind == "str":
            return "Texto"
        if expr.kind == "bool":
            return "Booleano"
        return "Unit"
    if isinstance(expr, A.Hole):
        return "Any"
    if isinstance(expr, A.Ident):
        return env.get(expr.name, "Any")
    if isinstance(expr, A.ListLiteral):
        for el in expr.elements:
            _infer_native_expr_type(el, env, fn_sigs, source_name)
        return "Lista"
    if isinstance(expr, A.UnaryOp):
        t = _infer_native_expr_type(expr.operand, env, fn_sigs, source_name)
        return "Booleano" if expr.op == "!" else t
    if isinstance(expr, A.BinOp):
        lt = _infer_native_expr_type(expr.left, env, fn_sigs, source_name)
        rt = _infer_native_expr_type(expr.right, env, fn_sigs, source_name)
        if expr.op in ("==", "!=", "<", ">", "<=", ">=", "&&", "||"):
            return "Booleano"
        if expr.op == "+" and ("Texto" in (lt, rt)):
            return "Texto"
        if expr.op == "+" and lt == "Lista" and rt == "Lista":
            return "Lista"
        if "Real" in (_norm_type(lt), _norm_type(rt)):
            return "Real"
        return lt if lt != "Any" else rt
    if hasattr(A, "CastExpr") and isinstance(expr, getattr(A, "CastExpr")):
        _infer_native_expr_type(expr.expr, env, fn_sigs, source_name)
        return _norm_type(expr.target_type.base if hasattr(expr.target_type, "base") else str(expr.target_type))
    if isinstance(expr, A.Call):
        arg_types = [_infer_native_expr_type(a.value, env, fn_sigs, source_name) for a in expr.args]
        argc = len(arg_types)
        callee = expr.callee
        if isinstance(callee, A.Ident):
            name = callee.name
            if name in fn_sigs:
                ptypes, rtype = fn_sigs[name]
                if argc != len(ptypes):
                    raise Stage0Error(
                        f"aridade incorreta na chamada '{name}': esperado {len(ptypes)} argumento(s), recebido {argc}",
                        code="AXIA-E1002", source_name=source_name, line=expr.line, col=expr.col,
                    )
                for idx, (pt, at) in enumerate(zip(ptypes, arg_types)):
                    if not _types_compatible(pt, at):
                        raise Stage0Error(
                            f"tipo incompativel no argumento {idx + 1} de '{name}': esperado {pt}, recebido {at}",
                            code="AXIA-E1003", source_name=source_name, line=expr.line, col=expr.col,
                        )
                return rtype
            if name in BUILTIN_SIGS:
                mn, mx, rtype = BUILTIN_SIGS[name]
                if argc < mn or (mx >= 0 and argc > mx):
                    raise Stage0Error(
                        f"aridade incorreta no builtin '{name}': esperado {mn}..{mx if mx >= 0 else '*'}, recebido {argc}",
                        code="AXIA-E1002", source_name=source_name, line=expr.line, col=expr.col,
                    )
                return rtype
            pool = list(fn_sigs.keys()) + list(BUILTIN_SIGS.keys())
            sugs = _suggest(name, pool, max_dist=2)
            hint = f" — voce quis dizer: {', '.join(sugs)}?" if sugs else ""
            raise Stage0Error(
                f"simbolo indefinido: funcao '{name}' nao declarada{hint}",
                code="AXIA-E1001", source_name=source_name, line=expr.line, col=expr.col,
            )
        if isinstance(callee, A.Member) and isinstance(callee.obj, A.Ident):
            ns, method = callee.obj.name, callee.name
            ns_map = {"sistema": SISTEMA_SIGS, "win32": WIN32_SIGS}
            if ns not in ns_map:
                raise Stage0Error(
                    f"namespace desconhecido '{ns}' na chamada '{ns}.{method}'",
                    code="AXIA-E1001", source_name=source_name, line=expr.line, col=expr.col,
                )
            sigs = ns_map[ns]
            if method not in sigs:
                sugs = _suggest(method, list(sigs.keys()), max_dist=2)
                hint = f" — voce quis dizer: {ns}.{', '.join(sugs)}?" if sugs else ""
                raise Stage0Error(
                    f"simbolo indefinido: '{ns}.{method}' nao existe{hint}",
                    code="AXIA-E1001", source_name=source_name, line=expr.line, col=expr.col,
                )
            mn, mx, rtype = sigs[method]
            if argc < mn or (mx >= 0 and argc > mx):
                raise Stage0Error(
                    f"aridade incorreta em '{ns}.{method}': esperado {mn}, recebido {argc}",
                    code="AXIA-E1002", source_name=source_name, line=expr.line, col=expr.col,
                )
            return rtype
        raise Stage0Error(
            f"chamada nao suportada no nucleo nativo: {type(callee).__name__}",
            code="AXIA-E1001", source_name=source_name, line=expr.line, col=expr.col,
        )
    return "Any"


def _check_block_symbols(
    block: A.Block,
    env: Dict[str, str],
    fn_sigs: Dict[str, Tuple[List[str], str]],
    ret_expected: str,
    fn_name: str,
    source_name: str,
) -> None:
    local_env = dict(env)
    for st in block.statements:
        if isinstance(st, A.LetStmt):
            inferred = _infer_native_expr_type(st.init, local_env, fn_sigs, source_name)
            decl_t = _norm_type(st.type_expr.base) if st.type_expr is not None else inferred
            if st.type_expr is not None and not _types_compatible(decl_t, inferred):
                raise Stage0Error(
                    f"tipo incompativel em '{st.pattern}' ({fn_name}): esperado {decl_t}, recebido {inferred}",
                    code="AXIA-E1003", source_name=source_name, line=st.line, col=st.col,
                )
            if isinstance(st.pattern, str):
                local_env[st.pattern] = decl_t
        elif isinstance(st, A.AssignStmt):
            vt = _infer_native_expr_type(st.value, local_env, fn_sigs, source_name)
            if isinstance(st.target, A.Ident) and st.target.name in local_env:
                if not _types_compatible(local_env[st.target.name], vt):
                    raise Stage0Error(
                        f"tipo incompativel ao atribuir '{st.target.name}' ({fn_name}): "
                        f"esperado {local_env[st.target.name]}, recebido {vt}",
                        code="AXIA-E1003", source_name=source_name, line=st.line, col=st.col,
                    )
        elif isinstance(st, A.ReturnStmt):
            if st.value is not None:
                rt = _infer_native_expr_type(st.value, local_env, fn_sigs, source_name)
                if ret_expected != "Unit" and not _types_compatible(ret_expected, rt):
                    raise Stage0Error(
                        f"tipo de retorno incompativel em '{fn_name}': esperado {ret_expected}, recebido {rt}",
                        code="AXIA-E1003", source_name=source_name, line=st.line, col=st.col,
                    )
        elif isinstance(st, A.ExprStmt):
            _infer_native_expr_type(st.expr, local_env, fn_sigs, source_name)
        elif isinstance(st, A.IfStmt):
            _infer_native_expr_type(st.cond, local_env, fn_sigs, source_name)
            _check_block_symbols(st.then_block, local_env, fn_sigs, ret_expected, fn_name, source_name)
            if isinstance(st.else_branch, A.Block):
                _check_block_symbols(st.else_branch, local_env, fn_sigs, ret_expected, fn_name, source_name)
            elif isinstance(st.else_branch, A.IfStmt):
                _check_block_symbols(A.Block(statements=[st.else_branch]), local_env, fn_sigs, ret_expected, fn_name, source_name)
        elif isinstance(st, A.ForStmt):
            _infer_native_expr_type(st.iterable, local_env, fn_sigs, source_name)
            loop_env = dict(local_env)
            loop_env[st.var] = "Any"
            _check_block_symbols(st.body, loop_env, fn_sigs, ret_expected, fn_name, source_name)
        elif hasattr(A, "WhileStmt") and isinstance(st, getattr(A, "WhileStmt")):
            _infer_native_expr_type(st.cond, local_env, fn_sigs, source_name)
            _check_block_symbols(st.body, local_env, fn_sigs, ret_expected, fn_name, source_name)
        elif hasattr(A, "ArenaStmt") and isinstance(st, getattr(A, "ArenaStmt")):
            _check_block_symbols(st.body, local_env, fn_sigs, ret_expected, fn_name, source_name)


def static_checks(program: A.Program, *, source_name: str = "<input>") -> Dict[str, Any]:
    """Checagem estática estrita em 2 passagens (símbolos, aridade, tipos, @no_mul, proveniência, linearidade)."""
    # PASSAGEM 1: coleta todas as assinaturas (fn + extern "C")
    fn_sigs: Dict[str, Tuple[List[str], str]] = {}
    for ext in getattr(program, "externs", []) or []:
        pt = [_norm_type(p.type_expr.base) for p in ext.params]
        rt = _norm_type(ext.return_type.base) if ext.return_type is not None else "Unit"
        fn_sigs[ext.name] = (pt, rt)
    for fn in program.functions:
        if fn.name in fn_sigs:
            raise Stage0Error(
                f"funcao duplicada '{fn.name}'",
                code="AXIA-E1004", source_name=source_name, line=fn.line, col=fn.col,
            )
        for p in fn.params:
            for base in _type_base_names(p.type_expr)[0]:
                if base not in ALLOWED_TYPE_BASES:
                    raise Stage0Error(
                        f"tipo desconhecido: {base} em {fn.name}",
                        code="AXIA-E1003", source_name=source_name, line=p.line, col=p.col,
                    )
        ret_bases, _ = _type_base_names(fn.return_type)
        for base in ret_bases:
            if base not in ALLOWED_TYPE_BASES:
                raise Stage0Error(
                    f"tipo de retorno desconhecido: {base} em {fn.name}",
                    code="AXIA-E1003", source_name=source_name, line=fn.line, col=fn.col,
                )
        pt = [_norm_type(p.type_expr.base) for p in fn.params]
        rt = _norm_type(fn.return_type.base) if fn.return_type is not None else "Unit"
        fn_sigs[fn.name] = (pt, rt)

    # PASSAGEM 2: valida chamadas, aridade, tipos, @mul_zero/@no_mul, proveniencia e linearidade
    for fn in program.functions:
        anns = []
        for a in fn.annotations:
            if a.name not in ALLOWED_ANNOTATIONS:
                raise Stage0Error(
                    f"anotacao desconhecida: @{a.name} em {fn.name}",
                    code="AXIA-E1005", source_name=source_name, line=a.line, col=a.col,
                )
            anns.append(a.name)
        if _is_no_mul(fn):
            for n in _walk_exprs(fn.body):
                if isinstance(n, A.BinOp) and n.op == "*":
                    raise Stage0Error(
                        f"@mul_zero/@no_mul violado em {fn.name}: operador '*' presente",
                        code="AXIA-E1006", source_name=source_name, line=n.line, col=n.col,
                    )
        ret_bases, _ = _type_base_names(fn.return_type)
        env = {p.name: _norm_type(p.type_expr.base) for p in fn.params}
        ret_exp = _norm_type(fn.return_type.base) if fn.return_type is not None else "Unit"
        _check_block_symbols(fn.body, env, fn_sigs, ret_exp, fn.name, source_name)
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
                        raise Stage0Error(
                            f"tipo desconhecido: {base} em {fn.name}",
                            code="AXIA-E1003", source_name=source_name, line=n.line, col=n.col,
                        )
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
                            raise Stage0Error(
                                f"vazamento de {rk} em chamada {callee} ({fn.name})",
                                code="AXIA-E1007", source_name=source_name, line=n.line, col=n.col,
                            )
            if isinstance(n, A.LetStmt) and isinstance(n.pattern, str):
                bases, provs = _type_base_names(n.type_expr)
                trusted_target = ("Segredo" not in bases and "NaoConfiavel" not in bases and "Unico" not in bases)
                rk = _expr_has_tainted_ref(n.init, risky)
                if rk in ("Segredo", "NaoConfiavel", "Unico") and trusted_target:
                    raise Stage0Error(
                        f"atribuicao insegura de {rk} para {n.pattern} ({fn.name})",
                        code="AXIA-E1007", source_name=source_name, line=n.line, col=n.col,
                    )
            if isinstance(n, A.ReturnStmt) and n.value is not None:
                rk = _expr_has_tainted_ref(n.value, risky)
                if rk in ("Segredo", "NaoConfiavel", "Unico") and not any(
                        b in ("Segredo", "NaoConfiavel", "Unico") for b in ret_bases):
                    raise Stage0Error(
                        f"retorno inseguro de {rk} em {fn.name}",
                        code="AXIA-E1007", source_name=source_name, line=n.line, col=n.col,
                    )
        for var, kind in risky.items():
            if kind == "Unico" and used.get(var, 0) > 1:
                raise Stage0Error(
                    f"variavel Unico '{var}' usada {used[var]} vezes em {fn.name}",
                    code="AXIA-E1008", source_name=source_name, line=fn.line, col=fn.col,
                )
    return {"ok": True, "functions": [f.name for f in program.functions]}


def _c_type_for_extern(base: str) -> str:
    b = str(base or "Unit")
    if b in ("Inteiro", "i64", "Natural"):
        return "long long"
    if b in ("Real", "f64"):
        return "double"
    if b == "f32":
        return "float"
    if b == "Booleano":
        return "int"
    if b == "Texto":
        return "const char *"
    return "void"


def _unmarshal_extern_arg(base: str, vname: str) -> str:
    b = str(base or "Inteiro")
    if b in ("Inteiro", "i64", "Natural"):
        return f"ax_as_i64({vname})"
    if b in ("Real", "f64"):
        return f"ax_as_double({vname})"
    if b == "f32":
        return f"(float)ax_as_double({vname})"
    if b == "Booleano":
        return f"ax_truthy({vname})"
    if b == "Texto":
        return f"ax_cstr_ptr(&{vname})"
    return f"ax_as_i64({vname})"


def _emit_extern_decl(ext: A.ExternFnDecl) -> str:
    ret_b = ext.return_type.base if ext.return_type is not None else "Unit"
    c_ret = _c_type_for_extern(ret_b)
    c_params = ", ".join(f"{_c_type_for_extern(p.type_expr.base)} p_{p.name}" for p in ext.params) or "void"
    ax_params = ", ".join(f"AxVal v_{p.name}" for p in ext.params) or "void"
    call_args = ", ".join(_unmarshal_extern_arg(p.type_expr.base, f"v_{p.name}") for p in ext.params)
    lines = [f"extern {c_ret} {ext.name}({c_params});"]
    if ret_b == "Unit":
        lines.append(f"static AxVal ax_fn_{ext.name}({ax_params}) {{ {ext.name}({call_args}); return ax_unit(); }}")
    elif ret_b in ("Inteiro", "i64", "Natural"):
        lines.append(f"static AxVal ax_fn_{ext.name}({ax_params}) {{ return ax_int((long long){ext.name}({call_args})); }}")
    elif ret_b in ("Real", "f64"):
        lines.append(f"static AxVal ax_fn_{ext.name}({ax_params}) {{ return ax_f64((double){ext.name}({call_args})); }}")
    elif ret_b == "f32":
        lines.append(f"static AxVal ax_fn_{ext.name}({ax_params}) {{ return ax_f32((float){ext.name}({call_args})); }}")
    elif ret_b == "Booleano":
        lines.append(f"static AxVal ax_fn_{ext.name}({ax_params}) {{ return ax_bool({ext.name}({call_args}) != 0); }}")
    elif ret_b == "Texto":
        lines.append(f"static AxVal ax_fn_{ext.name}({ax_params}) {{ return ax_str({ext.name}({call_args})); }}")
    else:
        lines.append(f"static AxVal ax_fn_{ext.name}({ax_params}) {{ {ext.name}({call_args}); return ax_unit(); }}")
    return "\n".join(lines)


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
    if isinstance(callee, A.Member) and isinstance(callee.obj, A.Ident):
        ns = callee.obj.name
        if ns == "sistema":
            if callee.name not in SISTEMA_BUILTINS:
                raise Stage0Error(f"builtin de sistema desconhecido: {callee.name}")
            return "ax_bi_sistema_" + callee.name, coded
        if ns == "win32":
            if callee.name not in WIN32_BUILTINS:
                raise Stage0Error(f"builtin win32 desconhecido: {callee.name}")
            return "ax_bi_win32_" + callee.name, coded
    raise Stage0Error(f"chamada nao suportada no nucleo nativo: {type(callee).__name__}")


def emit_expr(node: A.Expr) -> str:
    if isinstance(node, A.Paren):
        return emit_expr(node.inner)
    if isinstance(node, A.Literal):
        if node.kind == "int":
            return f"ax_int({int(node.value)})"
        if node.kind == "float":
            return f"ax_f64({repr(float(node.value))})"
        if node.kind == "bool":
            return "ax_bool(1)" if node.value else "ax_bool(0)"
        if node.kind == "str":
            return f'ax_str("{_c_escape(str(node.value))}")'
        if node.kind == "unit":
            return "ax_unit()"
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
    if hasattr(A, "CastExpr") and isinstance(node, A.CastExpr):
        inner = emit_expr(node.expr)
        tb = node.target_type.base
        if tb in ("f64", "Real"):
            return f"ax_cast_f64({inner})"
        if tb == "f32":
            return f"ax_cast_f32({inner})"
        if tb in ("i64", "Inteiro", "Natural"):
            return f"ax_cast_i64({inner})"
        if tb == "Texto":
            return f"ax_bi_texto({inner})"
        return inner
    if isinstance(node, A.Call):
        cname, coded = _call_cname(node)
        return f"{cname}(" + ", ".join(coded) + ")"
    raise Stage0Error(f"expressao nao suportada no nucleo nativo: {type(node).__name__}")


def emit_stmt(st: A.Stmt) -> str:
    if isinstance(st, A.LetStmt):
        if not isinstance(st.pattern, str):
            raise Stage0Error("pattern de tupla nao suportado no nucleo nativo")
        return f"  AX_LET(v_{st.pattern}, {emit_expr(st.init)});\n"
    if isinstance(st, A.AssignStmt):
        if not isinstance(st.target, A.Ident):
            raise Stage0Error("atribuicao so a variavel simples no nucleo nativo")
        return f"  AX_SET(v_{st.target.name}, {emit_expr(st.value)});\n"
    if isinstance(st, A.ReturnStmt):
        if st.value is None:
            return "  AX_RET_UNIT;\n"
        return f"  AX_RET({emit_expr(st.value)});\n"
    if isinstance(st, A.ExprStmt):
        return f"  AX_EXPR({emit_expr(st.expr)});\n"
    if isinstance(st, A.IfStmt):
        cond = emit_expr(st.cond)
        body = emit_block(st.then_block)
        out = f"  {{ size_t __ax_cm = ax_tmp_mark(); int __ax_ok = ax_truthy({cond}); ax_tmp_drain(__ax_cm); if (__ax_ok) {{ AX_SCOPE_BEGIN\n{body}  AX_SCOPE_END }}"
        if st.else_branch is None:
            return out + " }\n"
        if isinstance(st.else_branch, A.IfStmt):
            return out + " else { AX_SCOPE_BEGIN\n" + emit_stmt(st.else_branch) + "  AX_SCOPE_END } }\n"
        return out + " else { AX_SCOPE_BEGIN\n" + emit_block(st.else_branch) + "  AX_SCOPE_END } }\n"
    if isinstance(st, A.ForStmt):
        it = emit_expr(st.iterable)
        body = emit_block(st.body)
        return (
            f"  {{ AX_SCOPE_BEGIN AX_LET(__it, {it}); for (long long __ix = 0; "
            "__ix < ax_list_len(__it); __ix = __ix + 1) { AX_SCOPE_BEGIN "
            f"AX_LET(v_{st.var}, ax_list_get(__it, ax_int(__ix)));\n{body}  AX_SCOPE_END }} AX_SCOPE_END }}\n"
        )
    if hasattr(A, "WhileStmt") and isinstance(st, A.WhileStmt):
        cond = emit_expr(st.cond)
        body = emit_block(st.body)
        return (
            f"  for (;;) {{ size_t __ax_cm = ax_tmp_mark(); int __ax_ok = ax_truthy({cond}); "
            f"ax_tmp_drain(__ax_cm); if (!__ax_ok) break; {{ AX_SCOPE_BEGIN\n{body}  AX_SCOPE_END }} }}\n"
        )
    if hasattr(A, "ArenaStmt") and isinstance(st, A.ArenaStmt):
        body = emit_block(st.body)
        return f"  {{ AX_ARENA_BEGIN({st.name}) AX_SCOPE_BEGIN\n{body}  AX_SCOPE_END AX_ARENA_END({st.name}) }}\n"
    raise Stage0Error(f"statement nao suportado no nucleo nativo: {type(st).__name__}")


def emit_block(block: A.Block) -> str:
    return "".join(emit_stmt(s) for s in block.statements)


def _proto(fn: A.FnDecl) -> str:
    params = ", ".join(f"AxVal v_{p.name}" for p in fn.params) or "void"
    return f"static AxVal ax_fn_{fn.name}({params});"


def _definition(fn: A.FnDecl) -> str:
    params = ", ".join(f"AxVal v_{p.name}" for p in fn.params) or "void"
    body = emit_block(fn.body)
    return f"static AxVal ax_fn_{fn.name}({params}) {{\n  AX_FN_BEGIN\n{body}  AX_RET_UNIT;\n}}"


def _program_uses_win32(program: A.Program) -> bool:
    for imp in getattr(program, "imports", []) or []:
        if "win32" in (imp.path or []):
            return True
    for fn in program.functions:
        for n in _walk_exprs(fn.body):
            if isinstance(n, A.Call) and isinstance(n.callee, A.Member) and isinstance(n.callee.obj, A.Ident):
                if n.callee.obj.name == "win32":
                    return True
    return False


def compile_source(source: str, *, check: bool = True, source_name: str = "<input>") -> str:
    """Compila um bundle Axia Core para C99 determinístico (Stage0_Py)."""
    if source.startswith("\ufeff"):
        source = source[1:]
    return compile_program(parse_source(source), (source,), check=check, source_name=source_name)


def compile_program(program: A.Program, sources: Sequence[str], *, check: bool = True,
                    source_name: str = "<input>") -> str:
    """Emite da árvore recebida. As fontes só identificam o conteúdo de entrada."""
    if not sources:
        raise ValueError("programa sem fontes")
    if check:
        static_checks(program, source_name=source_name)
    names = [f.name for f in program.functions]
    if "principais" in names:
        entry = "principais"
    elif "main" in names:
        entry = "main"
    else:
        raise Stage0Error("programa sem funcao principais/main", code="AXIA-E1009", source_name=source_name)
    if len(sources) == 1:
        # Compatibilidade bit a bit com os demais estágios no bootstrap.
        payload = sources[0].encode("utf-8")
    else:
        # Fronteiras inequívocas e ordem determinística, sem caminhos locais.
        chunks = (s.encode("utf-8") for s in sources)
        payload = b"AXIA-MODULES-v1\0" + b"".join(len(b).to_bytes(8, "little") + b for b in chunks)
    digest = blake3_hex(payload)
    uses_win32 = _program_uses_win32(program)
    link_libs: List[str] = []
    if uses_win32:
        link_libs.extend(["kernel32", "psapi"])
    for ext in getattr(program, "externs", []) or []:
        if ext.link_lib and ext.link_lib not in link_libs:
            link_libs.append(ext.link_lib)
    parts: List[str] = []
    parts.append("/* AXIA NATIVE C99 - gerado por axia_c0/Axia Core (deterministico) */\n")
    parts.append(f"/* AXIA-BLAKE3: {digest} */\n")
    if link_libs:
        parts.append("/* AXIA-LINK: " + " ".join(f"-l{lib}" for lib in link_libs) + " */\n")
    if uses_win32:
        parts.append("#define AXIA_USE_WIN32 1\n")
    parts.append('#include "axia_native.h"\n\n')
    for ext in getattr(program, "externs", []) or []:
        parts.append(_emit_extern_decl(ext) + "\n")
    if getattr(program, "externs", None):
        parts.append("\n")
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
    program, sources = parse_file_with_sources(path)
    c = compile_program(program, sources, source_name=str(path))
    if out is not None:
        Path(out).write_text(c, encoding="utf-8", newline="\n")
    return c


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("-h", "--help"):
        print("uso: python -m axia_native.stage0_py compile <fonte.ax> [-o saida.c|saida.exe]")
        return 0
    if args[0] == "version":
        print("axia_stage0_py 0.7.1")
        return 0
    if args[0] == "compile" and len(args) >= 2:
        src = Path(args[1])
        out = Path(args[3]) if len(args) >= 4 and args[2] == "-o" else None
        if out is not None and out.suffix.lower() == ".exe":
            from .selfhost import compile_c_to_exe
            res = compile_c_to_exe(compile_file(src), out)
            print(f"stage0_py: {out} ({res['exe_sha256'][:16]}…)")
            return 0
        c = compile_file(src, out)
        print(f"stage0_py: {len(c.encode('utf-8'))} bytes C99" + (f" -> {out}" if out else ""))
        return 0
    print("argumentos invalidos", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
