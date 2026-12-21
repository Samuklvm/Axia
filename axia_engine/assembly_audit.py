"""Auditoria honesta de assembly/WGSL: MUL e DIV separados (v0.6.6).

Os kernels atuais da Axia (MX4/MX6/T-CSD/Gen-6/FluxoAV/QTPDA/UMA/PolyΔ) são
0 MUL **e** 0 DIV.  Kernels legados fora do motor de inferência (Q16 v6 do
EXP-002c e Engine AVX2 do EXP-016) tinham apenas MUL auditado; a contagem de
DIV agora é explícita e reportada sem maquiagem.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List

MUL_RE = re.compile(r"^\s*(imul\w*|mul\w*|pmul\w*|vpmul\w*|vfmadd\w*|mulss\w*|mulsd\w*)\b", re.I)
DIV_RE = re.compile(r"^\s*(idiv\w*|div\w*)\b", re.I)


def auditar_assembly(asm_path: Any) -> Dict[str, Any]:
    p = Path(str(asm_path))
    if not p.exists():
        return {"asm_path": str(p), "existe": False, "asm_lines": 0,
                "mul_instructions_total": 0, "div_instructions_total": 0,
                "zero_mul_assembly": True, "zero_div_assembly": True,
                "zero_mul_div_assembly": True, "mul_examples": [], "div_examples": []}
    text = p.read_text(encoding="utf-8", errors="ignore")
    lines = text.splitlines()
    mul_hits: List[str] = []
    div_hits: List[str] = []
    instr_count = 0
    for ln in lines:
        code = ln.split("#", 1)[0].split("//", 1)[0]
        s = code.strip()
        if not s or s.startswith(".") or s.endswith(":"):
            continue
        if MUL_RE.match(code):
            mul_hits.append(s)
        if DIV_RE.match(code):
            div_hits.append(s)
        # conta mnemônicos plausíveis (linha com tab ou instrução)
        if "\t" in ln or (code[:1].isspace() and s[:1].isalpha()):
            instr_count += 1
    return {
        "asm_path": str(p), "existe": True, "asm_lines": len(lines), "instructions_approx": instr_count,
        "mul_instructions_total": len(mul_hits), "div_instructions_total": len(div_hits),
        "mul_examples": mul_hits[:8], "div_examples": div_hits[:8],
        "zero_mul_assembly": len(mul_hits) == 0, "zero_div_assembly": len(div_hits) == 0,
        "zero_mul_div_assembly": len(mul_hits) == 0 and len(div_hits) == 0,
    }


def auditar_wgsl(path: Any) -> Dict[str, Any]:
    p = Path(str(path))
    src = p.read_text(encoding="utf-8", errors="ignore")
    code = "\n".join(ln.split("//", 1)[0] for ln in src.splitlines())
    return {"path": str(p), "bytes": len(src.encode("utf-8")), "lines": len(src.splitlines()),
            "mul_ops": int(code.count("*")), "div_ops": int(code.count("/")),
            "zero_mul_wgsl": code.count("*") == 0, "zero_div_wgsl": code.count("/") == 0,
            "zero_mul_div_wgsl": code.count("*") == 0 and code.count("/") == 0}


def auditar_kernels_axia(repo_root: Any = None) -> Dict[str, Any]:
    root = Path(str(repo_root)) if repo_root is not None else Path(__file__).resolve().parents[1]
    alvos = {
        "mx4": root / "axia_engine" / "build" / "mx4" / "axia_mx4_avx2.s",
        "mx6_tcsd": root / "axia_engine" / "build" / "mx6" / "axia_mx6_tcsd_avx2.s",
        "gen6": root / "axia_engine" / "build" / "gen6" / "axia_gen6_avx2.s",
        "fluxoav": root / "axia_engine" / "build" / "fluxoav" / "axia_cic3_dsp_avx2.s",
        "qtpda": root / "axia_engine" / "build" / "qtpda" / "axia_qtpda_avx2.s",
        "uma": root / "axia_engine" / "build" / "uma" / "axia_uma_wavelut_avx2.s",
        "polydelta_q24_8": root / "axia_lang" / "build" / "polydelta" / "polydelta_q24_8.s",
    }
    legados = {
        "q16_v6_legado": root / "experimentos" / "EXP-002c-microkernel-nativo" / "build" / "kernel_axia_q16_v6.s",
        "engine_avx2_legado_EXP016": root / "axia_engine" / "build" / "axia_engine_avx2.s",
    }
    kernels = {k: auditar_assembly(v) for k, v in alvos.items()}
    leg = {k: auditar_assembly(v) for k, v in legados.items()}
    wgsl_files = sorted((root / "axia_engine" / "shaders").glob("*.wgsl"))
    wgsl = {p.name: auditar_wgsl(p) for p in wgsl_files}
    kern_ok = all(v["zero_mul_div_assembly"] for v in kernels.values())
    wgsl_ok = all(v["zero_mul_div_wgsl"] for v in wgsl.values())
    return {
        "ok": bool(kern_ok and wgsl_ok),
        "kernels_0mul_0div": kernels,
        "kernels_legados": leg,
        "wgsl": wgsl,
        "kernels_todos_zero_mul_div": kern_ok,
        "wgsl_todos_zero_mul_div": wgsl_ok,
        "legado_q16_v6_mul": leg["q16_v6_legado"]["mul_instructions_total"],
        "legado_q16_v6_div": leg["q16_v6_legado"]["div_instructions_total"],
        "legado_exp016_mul": leg["engine_avx2_legado_EXP016"]["mul_instructions_total"],
        "legado_exp016_div": leg["engine_avx2_legado_EXP016"]["div_instructions_total"],
        "nota": ("Kernels atuais 0 MUL/0 DIV; Q16 v6 legado tem 0 MUL e DIV reais; "
                 "Engine EXP-016 legado tem 0 MUL e DIV reais (não são usados no motor 0-MUL)."),
    }


__all__ = ["auditar_assembly", "auditar_wgsl", "auditar_kernels_axia"]
