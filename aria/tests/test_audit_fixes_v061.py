"""v0.6.1 — regressões cirúrgicas da auditoria EXP-026..029 (run_02)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def test_ieeb_intervalos_inteiros_python_e_runtime_ax(tmp_path):
    from axia_lang import tri_guarda as tg
    from axia_lang.parser import parse_file
    from axia_lang.runtime import run_program

    esperado = {"[1,5)": 4, "(1,5]": 4, "[1,5]": 5, "(1,5)": 3}
    for expr, val in esperado.items():
        r = tg.ieeb_resolve(expr)
        assert r["ok"] is True and r["exato"] is True and r["tipo"] == "intervalo"
        assert r["valor"] == val and r["resultado"] == str(val)
    # caso degenerado e intervalo vazio
    assert tg.ieeb_resolve("(5,5)")["valor"] == 0
    assert tg.ieeb_resolve("[5,5]")["valor"] == 1
    # runtime .ax nativo (tri_guarda_cirurgico.ax)
    src = """importar axia.nucleo;
importar aria.core.tri_guarda_cirurgico;
fn principais() -> Texto { retorne "ok"; }
fn t_ab() -> Inteiro { retorne tg_intervalo_cardeal("[", 1, 5, ")"); }
fn t_ac() -> Inteiro { retorne tg_intervalo_cardeal("(", 1, 5, "]"); }
fn t_fech() -> Inteiro { retorne tg_intervalo_cardeal("[", 1, 5, "]"); }
fn t_aberto() -> Inteiro { retorne tg_intervalo_cardeal("(", 1, 5, ")"); }
"""
    ax = tmp_path / "intervalos.ax"
    ax.write_text(src, encoding="utf-8")
    prog = parse_file(ax)
    for entry, val in (("t_ab", 4), ("t_ac", 4), ("t_fech", 5), ("t_aberto", 3)):
        out, rt = run_program(prog, workdir=tmp_path, entry=entry)
        rt.close()
        assert out == val, (entry, out, val)


def test_cdag_reparo_silencioso_saneia_todas_as_violacoes():
    from axia_lang import tri_guarda as tg

    pedido = "Responda em JSON com no maximo 30 palavras. Inclua seguranca. Nao use senha."
    resposta = "## Resposta\nA seguranca usa senha e blah blah."
    grafo = tg.cdag_extrair(pedido)
    aud0 = tg.cdag_auditar(grafo, resposta)
    assert aud0["ok"] is False
    assert {"formato", "proibicao"} <= {v["tipo"] for v in aud0["violacoes"]}
    rep = tg.cdag_reparar(grafo, resposta, aud0)
    assert rep["reparado"] is True and rep["tentativas"] == 1
    aud1 = tg.cdag_auditar(grafo, rep["texto"])
    assert aud1["ok"] is True and aud1["violacoes"] == []
    assert json.loads(rep["texto"])  # JSON válido
    assert "senha" not in rep["texto"].lower() and "seguranca" in rep["texto"].lower()

    # caso adversarial: formato + limite + obrigatório + proibição simultâneos
    pedido2 = "Responda em JSON com no maximo 5 palavras. Inclua seguranca. Nao use senha."
    resp2 = "A senha e insegura e blah blah blah"
    g2 = tg.cdag_extrair(pedido2)
    a0 = tg.cdag_auditar(g2, resp2)
    assert len(a0["violacoes"]) == 4
    rep2 = tg.cdag_reparar(g2, resp2, a0)
    a1 = tg.cdag_auditar(g2, rep2["texto"])
    assert a1["ok"] is True and a1["violacoes"] == []
    assert json.loads(rep2["texto"])
    assert "senha" not in rep2["texto"].lower()
    assert "seguranca" in rep2["texto"].lower()


def test_cegis_minimalidade_iterativa_2_ops_para_7_e_255():
    from axia_lang import cegis_lentes as C

    expected = {
        7: ("(x << 3) - x", 2),
        255: ("(x << 8) - x", 2),
        37: ("(x << 5) + (x << 2) + x", 3),
        100: ("(x << 6) + (x << 5) + (x << 2)", 3),
    }
    for target, (expr, ops) in expected.items():
        r = C.synthesize_shift_add(target)
        assert r["ok"] is True and r["verified_exhaustive"] is True
        assert r["mul_ops"] == 0 and r["shift_add_ops"] == ops, (target, r["expression"], r["shift_add_ops"])
        assert r["expression"] == expr, (target, r["expression"])
        # prova exaustiva nos 65.536 valores de BV16
        for x in range(65536):
            assert C.eval_shift_add([tuple(t) for t in r["terms"]], x) == ((target * x) & 0xFFFF)
    bench = C.synthesize_benchmark()
    assert bench["all_ok"] is True


def test_sarif_abt_blake3_real_e_planner_kimi_93l_96s(tmp_path):
    from axia_forge.shardstream_k31 import KIMI_K31, g5_report
    from axia_lang.sarif_oraculo import ingerir_sarif

    ax = tmp_path / "modulo.ax"
    ax.write_text("fn principais() -> Texto { retorne \"ok\"; }\n", encoding="utf-8")
    sarif = {
        "version": "2.1.0",
        "$schema": "https://docs.oasis-open.org/sarif/sarif/v2.1.0/errata01/os/schemas/sarif-schema-2.1.0.json",
        "runs": [{"tool": {"driver": {"name": "CodeQL"}}, "results": [
            {"ruleId": "ax/rule", "level": "warning", "message": {"text": "achado em .ax"},
             "locations": [{"physicalLocation": {"artifactLocation": {"uri": "modulo.ax"},
                                                  "region": {"startLine": 1}}}]}
        ]}],
    }
    r = ingerir_sarif(sarif, base_dir=tmp_path)
    assert r["ok"] is True and r["ancoragem_blake3"]["abt_blake3"] == 1
    assert r["achados"][0]["tipo_ancora"] == "abt_blake3"
    assert len(r["achados"][0]["ancora_blake3"]) == 64

    g5 = g5_report()
    p = g5["planner"]
    assert p["total_layers"] == 93 and p["shards_total"] == 96
    assert p["resume_markers"] == 93 and abs(p["total_tb"] - 1.561) < 0.001
    assert p["within_budget"] is True and p["within_small_budget"] is False
    assert p["peak_temp_gb"] <= 80.0
    assert KIMI_K31["camadas"] == 93 and KIMI_K31["shards"] == 96
