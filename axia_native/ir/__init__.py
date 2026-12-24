"""Ponte da representacao intermediaria Axia-IR SSA para `axia_native` (v0.9)."""
from axia_lang.ir_ssa import (
    AxiaIRError,
    IRBasicBlock,
    IRFunction,
    IRInstr,
    IRModule,
    IRStructSoA,
    emit_c99_from_ssa,
    lower_ast_to_ssa,
    optimize_and_verify_ssa,
    pass_constant_folding,
    pass_dce,
    pass_escape_analysis,
    pass_verify_no_mul,
)

__all__ = [
    "AxiaIRError",
    "IRBasicBlock",
    "IRFunction",
    "IRInstr",
    "IRModule",
    "IRStructSoA",
    "emit_c99_from_ssa",
    "lower_ast_to_ssa",
    "optimize_and_verify_ssa",
    "pass_constant_folding",
    "pass_dce",
    "pass_escape_analysis",
    "pass_verify_no_mul",
]
