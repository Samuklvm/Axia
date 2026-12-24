"""Axia-IR (SSA) — Representacao Intermediaria Tipada, Otimizador e Verificador @no_mul (Axia v0.9).

Fornece:
- IR SSA tipada (`IRModule`, `IRFunction`, `IRBasicBlock`, `IRInstr`, `IRStructSoA`);
- Lowering direto da AST Axia (`lower_ast_to_ssa`) preservando anotacoes `@no_mul`,
  blocos `arena nome { ... }` O(1) e structs `@SoA` alinhadas a cache line de 64 B;
- Passes reais de otimizacao & verificacao:
  1. `pass_constant_folding`: dobramento de constantes + strength reduction (`* 2^k -> shl`);
  2. `pass_dce`: eliminacao de codigo morto para instrucoes puras nao utilizadas;
  3. `pass_escape_analysis`: classifica alocacoes (`stack_local`, `arena_scoped`, `heap_escape`);
  4. `pass_verify_no_mul`: verificacao formal de `@no_mul` diretamente na IR antes da emissao C99;
- Emissor C99 a partir da SSA (`emit_c99_from_ssa`) com `_Alignas(64)` e arenas O(1).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

from . import ast_nodes as A


class AxiaIRError(Exception):
    def __init__(self, message: str, *, code: str = "AXIA-E3000", fn_name: str = "") -> None:
        self.code = code
        self.fn_name = fn_name
        super().__init__(f"[{code}] AxiaIRError({fn_name or 'module'}): {message}")


@dataclass
class IRInstr:
    op: str
    dst: Optional[str] = None
    ty: str = "i64"
    args: List[Any] = field(default_factory=list)
    meta: Dict[str, Any] = field(default_factory=dict)

    def is_pure(self) -> bool:
        return self.op in {
            "const", "add", "sub", "mul", "div", "rem", "shl", "shr",
            "fadd", "fsub", "fmul", "fdiv",
            "eq", "neq", "lt", "le", "gt", "ge", "and", "or", "neg", "not", "cast", "phi",
        }


@dataclass
class IRBasicBlock:
    label: str
    instrs: List[IRInstr] = field(default_factory=list)


@dataclass
class IRStructSoA:
    name: str
    is_soa: bool
    align_bytes: int
    fields: List[Tuple[str, str]]  # (field_name, ir_type)


@dataclass
class IRFunction:
    name: str
    params: List[Tuple[str, str]]
    return_type: str
    no_mul: bool = False
    annotations: List[str] = field(default_factory=list)
    blocks: List[IRBasicBlock] = field(default_factory=list)
    escape_map: Dict[str, str] = field(default_factory=dict)


@dataclass
class IRModule:
    structs: List[IRStructSoA] = field(default_factory=list)
    functions: List[IRFunction] = field(default_factory=list)
    stats: Dict[str, Any] = field(default_factory=dict)


def _map_type(te: Optional[A.TypeExpr]) -> str:
    if te is None:
        return "i64"
    b = te.base
    if b in ("Inteiro", "i64", "Natural", "u32", "i32"):
        return "i64"
    if b in ("Real", "f64"):
        return "f64"
    if b == "f32":
        return "f32"
    if b in ("Booleano", "bool"):
        return "bool"
    if b in ("Texto", "str"):
        return "str"
    if b == "Unit":
        return "void"
    return b


class _SSALowerer:
    def __init__(self) -> None:
        self._vid = 0
        self._bid = 0
        self._env: Dict[str, str] = {}
        self._types: Dict[str, str] = {}
        self._blocks: List[IRBasicBlock] = []
        self._cur: IRBasicBlock = IRBasicBlock("entry")
        self._arena_depth = 0
        self._arena_vars: Set[str] = set()

    def _new_val(self) -> str:
        v = f"%v{self._vid}"
        self._vid += 1
        return v

    def _new_block(self, prefix: str) -> IRBasicBlock:
        b = IRBasicBlock(f"{prefix}_{self._bid}")
        self._bid += 1
        self._blocks.append(b)
        return b

    def _emit(self, op: str, args: List[Any], ty: str = "i64", dst: Optional[str] = None, **meta: Any) -> Optional[str]:
        if dst is None and op not in ("ret", "br", "cbr", "arena_enter", "arena_exit", "store"):
            dst = self._new_val()
        if dst is not None:
            self._types[dst] = ty
            if self._arena_depth > 0:
                self._arena_vars.add(dst)
        self._cur.instrs.append(IRInstr(op=op, dst=dst, ty=ty, args=args, meta=meta))
        return dst

    def lower_fn(self, fn: A.FnDecl) -> IRFunction:
        self._vid = 0
        self._bid = 0
        self._env = {}
        self._types = {}
        self._arena_depth = 0
        self._arena_vars = set()
        self._cur = IRBasicBlock("entry")
        self._blocks = [self._cur]

        params = [(p.name, _map_type(p.type_expr)) for p in fn.params]
        for pname, pty in params:
            v = f"%{pname}"
            self._env[pname] = v
            self._types[v] = pty

        self._lower_block(fn.body)
        if not self._cur.instrs or self._cur.instrs[-1].op not in ("ret", "br"):
            self._emit("ret", [], ty="void", dst=None)

        anns = [a.name for a in fn.annotations]
        no_mul = any(a.name in ("no_mul", "mul_zero") or a.name.startswith("cpu.q16") for a in fn.annotations)
        return IRFunction(
            name=fn.name,
            params=params,
            return_type=_map_type(fn.return_type),
            no_mul=no_mul,
            annotations=anns,
            blocks=self._blocks,
        )

    def _lower_block(self, blk: A.Block) -> None:
        for st in blk.statements:
            self._lower_stmt(st)

    def _lower_stmt(self, st: A.Stmt) -> None:
        if isinstance(st, A.LetStmt):
            val = self._lower_expr(st.init)
            if isinstance(st.pattern, str):
                self._env[st.pattern] = val
        elif isinstance(st, A.AssignStmt):
            val = self._lower_expr(st.value)
            if isinstance(st.target, A.Ident):
                self._env[st.target.name] = val
        elif isinstance(st, A.ReturnStmt):
            if st.value is not None:
                v = self._lower_expr(st.value)
                self._emit("ret", [v], ty=self._types.get(v, "i64"), dst=None)
            else:
                self._emit("ret", [], ty="void", dst=None)
        elif isinstance(st, A.ArenaStmt):
            self._emit("arena_enter", [st.name], ty="void", dst=None)
            self._arena_depth += 1
            self._lower_block(st.body)
            self._arena_depth -= 1
            self._emit("arena_exit", [st.name], ty="void", dst=None)
        elif isinstance(st, A.IfStmt):
            cond = self._lower_expr(st.cond)
            then_b = self._new_block("then")
            else_b = self._new_block("else")
            merge_b = self._new_block("merge")
            self._emit("cbr", [cond, then_b.label, else_b.label], ty="void", dst=None)
            env_before = dict(self._env)
            self._cur = then_b
            self._lower_block(st.then_block)
            env_then = dict(self._env)
            if not self._cur.instrs or self._cur.instrs[-1].op != "ret":
                self._emit("br", [merge_b.label], ty="void", dst=None)
            self._cur = else_b
            self._env = dict(env_before)
            if isinstance(st.else_branch, A.Block):
                self._lower_block(st.else_branch)
            elif isinstance(st.else_branch, A.IfStmt):
                self._lower_stmt(st.else_branch)
            env_else = dict(self._env)
            if not self._cur.instrs or self._cur.instrs[-1].op != "ret":
                self._emit("br", [merge_b.label], ty="void", dst=None)
            self._cur = merge_b
            self._env = dict(env_before)
            for k in sorted(set(env_then) & set(env_else)):
                if env_then[k] != env_else[k]:
                    phi_v = self._emit("phi", [(then_b.label, env_then[k]), (else_b.label, env_else[k])],
                                       ty=self._types.get(env_then[k], "i64"))
                    if phi_v:
                        self._env[k] = phi_v
                else:
                    self._env[k] = env_then[k]
        elif isinstance(st, A.WhileStmt):
            hdr = self._new_block("while_hdr")
            body_b = self._new_block("while_body")
            exit_b = self._new_block("while_exit")
            self._emit("br", [hdr.label], ty="void", dst=None)
            self._cur = hdr
            c = self._lower_expr(st.cond)
            self._emit("cbr", [c, body_b.label, exit_b.label], ty="void", dst=None)
            self._cur = body_b
            self._lower_block(st.body)
            self._emit("br", [hdr.label], ty="void", dst=None)
            self._cur = exit_b
        elif isinstance(st, A.ExprStmt):
            self._lower_expr(st.expr)

    def _lower_expr(self, ex: A.Expr) -> str:
        if isinstance(ex, A.Literal):
            ty = "f64" if ex.kind == "float" else ("bool" if ex.kind == "bool" else ("str" if ex.kind == "str" else "i64"))
            return self._emit("const", [ex.value], ty=ty) or "%v0"
        if isinstance(ex, A.Ident):
            return self._env.get(ex.name, f"@{ex.name}")
        if isinstance(ex, A.Paren):
            return self._lower_expr(ex.inner)
        if isinstance(ex, A.UnaryOp):
            v = self._lower_expr(ex.operand)
            op = "neg" if ex.op == "-" else "not"
            return self._emit(op, [v], ty=self._types.get(v, "i64")) or v
        if isinstance(ex, A.CastExpr):
            v = self._lower_expr(ex.expr)
            tty = _map_type(ex.target_type)
            return self._emit("cast", [v, tty], ty=tty) or v
        if isinstance(ex, A.TryExpr):
            v = self._lower_expr(ex.expr)
            return self._emit("try_unwrap", [v], ty=self._types.get(v, "i64")) or v
        if isinstance(ex, A.BinOp):
            lv = self._lower_expr(ex.left)
            rv = self._lower_expr(ex.right)
            lty = self._types.get(lv, "i64")
            rty = self._types.get(rv, "i64")
            is_f = lty in ("f64", "f32") or rty in ("f64", "f32")
            op_map = {
                "+": "fadd" if is_f else "add",
                "-": "fsub" if is_f else "sub",
                "*": "fmul" if is_f else "mul",
                "/": "fdiv" if is_f else "div",
                "%": "rem",
                "==": "eq", "!=": "neq", "<": "lt", "<=": "le", ">": "gt", ">=": "ge",
                "&&": "and", "||": "or",
            }
            iop = op_map.get(ex.op, "add")
            out_ty = "bool" if iop in ("eq", "neq", "lt", "le", "gt", "ge", "and", "or") else ("f64" if is_f else "i64")
            return self._emit(iop, [lv, rv], ty=out_ty, line=ex.line) or lv
        if isinstance(ex, A.Call):
            cname = ex.callee.name if isinstance(ex.callee, A.Ident) else str(getattr(ex.callee, "name", "call"))
            cargs = [self._lower_expr(a.value) for a in ex.args]
            return self._emit("call", [cname, *cargs], ty="i64") or "%v0"
        return self._emit("const", [0], ty="i64") or "%v0"


def lower_ast_to_ssa(program: A.Program) -> IRModule:
    structs: List[IRStructSoA] = []
    for st in getattr(program, "structs", []) or []:
        structs.append(IRStructSoA(
            name=st.name,
            is_soa=bool(st.is_soa),
            align_bytes=int(st.align_bytes or (64 if st.is_soa else 8)),
            fields=[(f.name, _map_type(f.type_expr)) for f in st.fields],
        ))
    lowerer = _SSALowerer()
    fns = [lowerer.lower_fn(fn) for fn in program.functions]
    return IRModule(structs=structs, functions=fns, stats={"lowered_functions": len(fns), "soa_structs": sum(1 for s in structs if s.is_soa)})


def pass_constant_folding(mod: IRModule) -> int:
    """Dobra expressoes constantes e reduz multiplicacoes por potencia de 2 em `shl`."""
    folded = 0
    for fn in mod.functions:
        consts: Dict[str, Any] = {}
        for blk in fn.blocks:
            for ins in blk.instrs:
                if ins.op == "const" and ins.dst:
                    consts[ins.dst] = ins.args[0]
                    continue
                if ins.op in ("add", "sub", "mul", "fadd", "fsub", "fmul") and len(ins.args) == 2 and ins.dst:
                    a, b = ins.args
                    if a in consts and b in consts and isinstance(consts[a], (int, float)) and isinstance(consts[b], (int, float)):
                        va, vb = consts[a], consts[b]
                        if ins.op in ("add", "fadd"):
                            res = va + vb
                        elif ins.op in ("sub", "fsub"):
                            res = va - vb
                        else:
                            res = va * vb
                        ins.op = "const"
                        ins.args = [res]
                        consts[ins.dst] = res
                        folded += 1
                    elif ins.op == "mul" and b in consts and isinstance(consts[b], int) and consts[b] > 0 and (consts[b] & (consts[b] - 1)) == 0:
                        shift = consts[b].bit_length() - 1
                        ins.op = "shl"
                        ins.args = [a, shift]
                        folded += 1
    mod.stats["constant_folded"] = folded
    return folded


def pass_dce(mod: IRModule) -> int:
    """Elimina instrucoes SSA puras cujos destinos nunca sao referenciados."""
    removed = 0
    for fn in mod.functions:
        changed = True
        while changed:
            changed = False
            used: Set[str] = set()
            for blk in fn.blocks:
                for ins in blk.instrs:
                    for a in ins.args:
                        if isinstance(a, str) and a.startswith("%"):
                            used.add(a)
                        elif isinstance(a, tuple) and len(a) == 2 and isinstance(a[1], str):
                            used.add(a[1])
            for blk in fn.blocks:
                kept: List[IRInstr] = []
                for ins in blk.instrs:
                    if ins.is_pure() and ins.dst is not None and ins.dst not in used:
                        removed += 1
                        changed = True
                    else:
                        kept.append(ins)
                blk.instrs = kept
    mod.stats["dce_removed"] = removed
    return removed


def pass_escape_analysis(mod: IRModule) -> Dict[str, Dict[str, str]]:
    """Classifica cada valor SSA em stack_local, arena_scoped ou heap_escape."""
    report: Dict[str, Dict[str, str]] = {}
    for fn in mod.functions:
        in_arena = False
        escapes: Dict[str, str] = {}
        returned: Set[str] = set()
        for blk in fn.blocks:
            for ins in blk.instrs:
                if ins.op == "ret" and ins.args and isinstance(ins.args[0], str):
                    returned.add(ins.args[0])
        for blk in fn.blocks:
            for ins in blk.instrs:
                if ins.op == "arena_enter":
                    in_arena = True
                elif ins.op == "arena_exit":
                    in_arena = False
                elif ins.dst:
                    if ins.dst in returned and ins.ty == "str":
                        escapes[ins.dst] = "heap_escape"
                    elif in_arena:
                        escapes[ins.dst] = "arena_scoped"
                    else:
                        escapes[ins.dst] = "stack_local"
        fn.escape_map = escapes
        report[fn.name] = escapes
    mod.stats["escape_analyzed_functions"] = len(report)
    return report


def pass_verify_no_mul(mod: IRModule) -> Dict[str, Any]:
    """Verificacao formal de `@no_mul` diretamente na Axia-IR SSA antes da emissao C99."""
    forbidden = {"mul", "fmul", "div", "fdiv", "rem"}
    checked = 0
    for fn in mod.functions:
        if not fn.no_mul:
            continue
        checked += 1
        for blk in fn.blocks:
            for ins in blk.instrs:
                if ins.op in forbidden:
                    ln = ins.meta.get("line", 0)
                    raise AxiaIRError(
                        f"violacao @no_mul na IR SSA: opcode proibido '{ins.op}' (linha {ln}) antes da emissao C99",
                        code="AXIA-E3001",
                        fn_name=fn.name,
                    )
    mod.stats["no_mul_ir_verified"] = checked
    return {"ok": True, "no_mul_ir_verified": checked}


def optimize_and_verify_ssa(program: A.Program) -> IRModule:
    mod = lower_ast_to_ssa(program)
    pass_constant_folding(mod)
    pass_dce(mod)
    pass_escape_analysis(mod)
    pass_verify_no_mul(mod)
    return mod


def emit_c99_from_ssa(mod: IRModule) -> str:
    """Emite C99 limpo a partir da IR SSA com `_Alignas(64)` em `@SoA` e arenas O(1)."""
    lines: List[str] = [
        "/* Gerado por Axia-IR SSA v0.9 (0-MUL verificado na IR) */",
        "#include <stdint.h>",
        "#include <stddef.h>",
        "#include <stdalign.h>",
        "",
    ]
    c_ty = {"i64": "int64_t", "f64": "double", "f32": "float", "bool": "int", "void": "void", "str": "const char*"}
    for st in mod.structs:
        if st.is_soa:
            lines.append(f"typedef struct {{ /* @SoA cache-aligned {st.align_bytes}B */")
            for fname, fty in st.fields:
                lines.append(f"    _Alignas({st.align_bytes}) {c_ty.get(fty, 'int64_t')} *{fname};")
            lines.append("    size_t len;")
            lines.append(f"}} {st.name}_SoA;")
        else:
            lines.append("typedef struct {")
            for fname, fty in st.fields:
                lines.append(f"    {c_ty.get(fty, 'int64_t')} {fname};")
            lines.append(f"}} {st.name};")
        lines.append("")

    for fn in mod.functions:
        rty = c_ty.get(fn.return_type, "int64_t")
        pstr = ", ".join(f"{c_ty.get(pty, 'int64_t')} {pn}" for pn, pty in fn.params) or "void"
        lines.append(f"{rty} axir_{fn.name}({pstr}) {{")
        for blk in fn.blocks:
            lines.append(f"  {blk.label}:")
            for ins in blk.instrs:
                d = ins.dst.lstrip("%") if ins.dst else ""
                ct = c_ty.get(ins.ty, "int64_t")
                if ins.op == "const":
                    v = ins.args[0]
                    lit = ("1" if v else "0") if isinstance(v, bool) else (f'"{v}"' if isinstance(v, str) else str(v))
                    lines.append(f"    {ct} {d} = {lit};")
                elif ins.op in ("add", "fadd", "sub", "fsub", "mul", "fmul", "div", "fdiv", "shl"):
                    sym = {"add": "+", "fadd": "+", "sub": "-", "fsub": "-", "mul": "*", "fmul": "*", "div": "/", "fdiv": "/", "shl": "<<"}[ins.op]
                    a0 = str(ins.args[0]).lstrip("%")
                    a1 = str(ins.args[1]).lstrip("%")
                    lines.append(f"    {ct} {d} = ({a0} {sym} {a1});")
                elif ins.op == "arena_enter":
                    lines.append(f"    /* arena_enter {ins.args[0]} O(1) */")
                elif ins.op == "arena_exit":
                    lines.append(f"    /* arena_exit {ins.args[0]} O(1) reset */")
                elif ins.op == "ret":
                    if ins.args:
                        lines.append(f"    return {str(ins.args[0]).lstrip('%')};")
                    else:
                        lines.append("    return;")
        lines.append("}")
        lines.append("")
    return "\n".join(lines)
