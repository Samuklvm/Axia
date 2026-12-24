"""Suite de validacao da Evolucao da Linguagem Axia v0.8 -> v0.9.5 (Bloco 2).

Testa:
- v0.8: Bilinguismo PT-BR <-> EN 1-para-1 (funcao/fn, deixe/let, retorne/return -> mesma AST canonica),
  enum + match/escolha exaustivo (erro se faltar variante), tipos refinados de faixa [0..895],
  operador pos-fixo `?` em Resultado[T, E], contratos e estruturas `@SoA`;
- v0.9: Axia-IR SSA (`ir_ssa.py` + `axia_native.ir`), constant folding + strength reduction `* 8 -> shl`,
  DCE, escape analysis (`arena_scoped`/`stack_local`), verificacao formal `@no_mul` na IR antes do C99,
  emissao C99 `_Alignas(64)` para `@SoA` e `axia build --release` gerando estampa `.sha256`;
- v0.9.5: lowering de `tema`/`estilo`/`visao` para `PolyDelta Q24.8` (0-MUL/0-DIV, delta_zero_recalc == 0)
  e auditor `@excelencia` bloqueando `transition: all` em tempo de compilacao.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from axia_lang.ast_nodes import canonical_ast
from axia_lang.ir_ssa import AxiaIRError, emit_c99_from_ssa, optimize_and_verify_ssa
from axia_lang.parser import parse_source
from axia_lang.polydelta_layout import PolyDeltaError, audit_excelencia_css, lower_portal_to_polydelta
from axia_lang.typechecker import AxiaTypeError, check_program


def test_v08_bilingual_pt_en_canonical_ast_identical():
    src_pt = """
    funcao somar(a: Inteiro, b: Inteiro) -> Inteiro {
        deixe c: Inteiro = a + b;
        retorne c;
    }
    """
    src_en = """
    fn somar(a: Inteiro, b: Inteiro) -> Inteiro {
        let c: Inteiro = a + b;
        return c;
    }
    """
    p_pt = parse_source(src_pt)
    p_en = parse_source(src_en)
    assert canonical_ast(p_pt) == canonical_ast(p_en)
    assert check_program(p_pt)["ok"] is True


def test_v08_enum_exhaustive_match_refined_range_and_try_operator():
    good = """
    enum Estado { Ativo, Pausado, Erro }
    contrato Medivel[T] {
        fn medir(x: T) -> Inteiro;
    }
    fn checar(e: Estado, r: Resultado[Inteiro, Texto]) -> Inteiro {
        let slot: Inteiro[0..895] = 128;
        let v: Inteiro = r?;
        escolha e {
            Estado.Ativo => { retorne slot + v; },
            Estado.Pausado => { retorne 1; },
            Estado.Erro => { retorne 0; }
        }
        retorne 0;
    }
    """
    prog = parse_source(good)
    assert len(prog.enums) == 1 and len(prog.contracts) == 1
    rep = check_program(prog)
    assert rep["ok"] is True

    # Match nao-exaustivo DEVE falhar estaticamente
    non_exhaustive = """
    enum Estado { Ativo, Pausado, Erro }
    fn checar(e: Estado) -> Inteiro {
        match e {
            Estado.Ativo => { retorne 1; }
        }
        retorne 0;
    }
    """
    with pytest.raises(AxiaTypeError, match="nao exaustivo"):
        check_program(parse_source(non_exhaustive))

    # Faixa refinada fora do intervalo [0..895] DEVE falhar estaticamente
    out_of_range = """
    fn bad() -> Inteiro {
        let slot: Inteiro[0..895] = 900;
        retorne slot;
    }
    """
    with pytest.raises(AxiaTypeError, match="faixa refinada"):
        check_program(parse_source(out_of_range))


def test_v09_axia_ir_ssa_passes_no_mul_soa_and_arena():
    src = """
    @SoA
    estrutura Particulas {
        x: f64,
        y: f64,
        energia: Inteiro
    }

    @no_mul
    fn kernel_limpo(a: Inteiro) -> Inteiro {
        let morto: Inteiro = 10 + 20;
        arena ciclo {
            let dobrado: Inteiro = a + a;
            let shiftado: Inteiro = a * 8;
            retorne dobrado + shiftado;
        }
        retorne a;
    }
    """
    prog = parse_source(src)
    mod = optimize_and_verify_ssa(prog)
    assert mod.stats["constant_folded"] >= 2  # 10+20 folded AND a*8 -> shl a, 3
    assert mod.stats["dce_removed"] >= 1      # morto eliminado
    assert mod.stats["no_mul_ir_verified"] == 1
    assert mod.stats["soa_structs"] == 1
    assert any(v == "arena_scoped" for v in mod.functions[0].escape_map.values())

    c99 = emit_c99_from_ssa(mod)
    assert "_Alignas(64)" in c99
    assert "Particulas_SoA" in c99
    assert "arena_enter ciclo O(1)" in c99

    # @no_mul com multiplicacao nao-constante DEVE falhar na IR SSA antes do C99!
    bad_mul = """
    @no_mul
    fn proibido(a: Inteiro, b: Inteiro) -> Inteiro {
        retorne a * b;
    }
    """
    with pytest.raises(AxiaIRError, match="AXIA-E3001"):
        optimize_and_verify_ssa(parse_source(bad_mul))


def test_v09_cli_build_stamped_exe(tmp_path):
    ax_file = tmp_path / "mini_build.ax"
    ax_file.write_text(
        'fn main() -> Inteiro {\n    imprimir("axia-v09-ok");\n    retorne 0;\n}\n',
        encoding="utf-8",
    )
    out_exe = tmp_path / "mini_build.exe"
    r = subprocess.run(
        [sys.executable, "-m", "axia_lang", "build", str(ax_file), "-o", str(out_exe)],
        cwd=str(REPO),
        capture_output=True,
        text=True,
        timeout=90,
    )
    assert r.returncode == 0, r.stderr + "\n" + r.stdout
    data = json.loads(r.stdout)
    assert data["ok"] is True
    assert out_exe.exists()
    stamp = Path(data["stamp"])
    assert stamp.exists() and stamp.read_text(encoding="utf-8").strip() == data["sha256"]


def test_v095_polydelta_ui_lowering_and_excelencia_blocks_transition_all():
    good_portal = """
    portal MakoNativeUI {
        tema Obsidiana {
            modo: "dark";
            cor.fundo: "#141413";
            cor.acento: "#6CB8C6";
        }
        estilo \"\"\"
            .pd-box { transition: opacity 120ms ease-out; }
        \"\"\"
        visao Principal() {
            linha() {
                coluna() { texto(conteudo="Mako"); }
                coluna() { texto(conteudo="Axia Q24.8"); }
            }
        }
    }
    """
    prog = parse_source(good_portal)
    res = lower_portal_to_polydelta(prog.portals[0])
    assert res["ok"] is True
    assert res["q24_8_zero_mul_div"] is True
    assert res["delta_zero_recalc"] == 0
    assert res["excelencia_audit"]["zero_transition_all"] is True

    bad_portal = """
    portal BadUI {
        tema Obsidiana {
            modo: "dark";
            cor.fundo: "#141413";
        }
        estilo \"\"\"
            .card { transition: all 200ms ease; }
        \"\"\"
        visao Principal() {
            coluna() { texto(conteudo="X"); }
        }
    }
    """
    with pytest.raises(PolyDeltaError, match="transition: all"):
        lower_portal_to_polydelta(parse_source(bad_portal).portals[0])
    assert audit_excelencia_css(".x { transition: width 150ms; }")["ok"] is False
