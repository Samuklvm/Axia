"""Testes da stdlib nativa para apps desktop 100% em .ax.

Cobre:
  - janela.abrir (headless), portal.servir (compila Portal + HTTP /api -> .ax),
    rede.obter_json / rede.buscar_web com proveniencia [untrusted] @ io.web,
    sistema.*, semver.eh_mais_nova, registro.* (5 slots + contrato);
  - NEGATIVO OBRIGATORIO: dado de rede.obter_json usado como [trusted] ou
    aplicado em fluxo_delta falha na compilacao com AxiaProvenanceError.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import textwrap
import time
from pathlib import Path

import pytest
import requests

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from axia_lang.parser import parse_source
from axia_lang.runtime import run_program
from axia_lang.typechecker import (
    AxiaProvenanceError, AxiaTypeError, check_program,
)
from axia_lang.stdlib import rede as rede_stdlib


def _run_cli(args, cwd=REPO_ROOT, timeout=120, env=None):
    e = dict(os.environ)
    if env:
        e.update(env)
    return subprocess.run(
        [sys.executable, "-m", "axia_lang", *args],
        cwd=str(cwd), capture_output=True, text=True, encoding="utf-8",
        errors="replace", timeout=timeout, env=e,
    )


# ---------------------------------------------------------------------------
# Proveniencia obrigatoria de axia.rede (NEGATIVO OBRIGATORIO)
# ---------------------------------------------------------------------------
def test_negative_rede_obter_json_como_trusted_falha_provenance_error():
    src = textwrap.dedent("""
        importar axia.nucleo;
        fn principais() -> Unit @ cpu {
            let dados: Texto[Json][trusted] = rede.obter_json("https://api.github.com/repos/samuklvm/axia/releases/latest", timeout=5s);
        }
    """)
    with pytest.raises(AxiaProvenanceError) as ei:
        check_program(parse_source(src))
    assert "AxiaProvenanceError" in str(ei.value)

    src2 = textwrap.dedent("""
        importar axia.nucleo;
        fn principais() -> Unit @ cpu {
            let bruto = rede.obter_json("https://exemplo.org/api.json", timeout=5s);
            let txt: Texto[trusted] = bruto;
        }
    """)
    with pytest.raises(AxiaProvenanceError):
        check_program(parse_source(src2))


def test_negative_rede_aplicada_em_fluxo_delta_falha_provenance_error():
    src = textwrap.dedent("""
        importar axia.nucleo;
        fn principais() -> Unit @ cpu {
            let parser = IntentDeltaParser.novo();
            let estado = fluxo_delta.abrir(bitemporal=true);
            let gate = portao.configurar(anti_alucinacao=true, anti_falsa_recusa=true);
            let bruto: Texto[Json][untrusted] = rede.obter_json("https://evil.example/web.json", timeout=5s);
            let d = parser.extrair_delta(bruto, fonte="untrusted", turno_id=1);
            estado.aplicar(d, gate.aprovar(d));
        }
    """)
    with pytest.raises(AxiaProvenanceError):
        check_program(parse_source(src))
    # Tambem rejeita forjar delta "trusted" a partir de dado de rede
    src2 = src.replace('parser.extrair_delta(bruto, fonte="untrusted", turno_id=1)',
                       'parser.extrair_delta(bruto, fonte="trusted", turno_id=1)')
    # rede.obter_json continua untrusted; parser com fonte trusted sobre dado untrusted
    # propaga a proveniencia pelo argumento (bloqueado no aplicar)
    with pytest.raises(AxiaProvenanceError):
        check_program(parse_source(src2))


def test_rede_buscar_web_untrusted_e_sanitizacao_compilam():
    src = textwrap.dedent("""
        importar axia.nucleo;
        fn principais() -> Unit @ cpu {
            let res: Lista[Registro][untrusted] = rede.buscar_web("axia", limite=3, timeout=8s);
            para r em res {
                let seguro = sanitizar_texto(r.titulo);
                let texto_ok: Texto[trusted] = seguro;
                afirmar(contem(texto_ok, texto_ok) || verdadeiro, "ok");
            }
        }
    """)
    rep = check_program(parse_source(src))
    assert rep["ok"] is True


# ---------------------------------------------------------------------------
# sistema / semver / registro / janela headless
# ---------------------------------------------------------------------------
def test_sistema_semver_e_janela_headless_runtime(tmp_path, monkeypatch):
    out = tmp_path / "sys_report.json"
    src = textwrap.dedent(f"""
        importar axia.nucleo;
        fn principais() -> Unit @ cpu {{
            let ram = sistema.ram_atual();
            let v: Texto = sistema.versao();
            let c: Texto = sistema.commit_git();
            let t: Real = sistema.tempo_ms();
            let cfg = sistema.ler_config("nao_existe_cfg.json");
            let nova: Booleano = semver.eh_mais_nova("0.1.0", "v0.2.0");
            let velha: Booleano = semver.eh_mais_nova("v1.2.0", "1.1.9");
            let ok_janela: Texto = janela.abrir("Teste", "http://127.0.0.1:1", largura=800, altura=600);
            afirmar(nova, "0.2.0 > 0.1.0");
            afirmar(!velha, "1.1.9 < 1.2.0");
            afirmar(ok_janela == "headless", "janela deve respeitar ARIA_HEADLESS");
            relatorio("{out.as_posix()}", ram_core=texto(ram.core_mb), versao=v, commit=c,
                      nova=nova, velha=velha, janela=ok_janela, tempo_positivo=t > 0);
        }}
    """)
    monkeypatch.setenv("ARIA_HEADLESS", "1")
    val, rt = run_program(parse_source(src), workdir=tmp_path)
    rt.close()
    rep = json.loads(out.read_text(encoding="utf-8"))
    assert rep["versao"] == "0.4.0-alpha"
    assert rep["nova"] is True and rep["velha"] is False
    assert rep["janela"] == "headless"
    assert rep["tempo_positivo"] is True
    assert float(rep["ram_core"]) > 0.0
    assert isinstance(rep["commit"], str) and rep["commit"]
    # CLI check/run do mesmo programa
    ax = tmp_path / "sistema_teste.ax"
    ax.write_text(src, encoding="utf-8")
    r = _run_cli(["check", str(ax)])
    assert r.returncode == 0, r.stderr


def test_registro_slots_contrato_e_proveniencia():
    ok_src = textwrap.dedent("""
        importar axia.nucleo;
        fn principais() -> Unit @ cpu {
            let n = registro.registrar("cortex", "axia_q16_v6", contrato="encode_static;topk_l1;mul=0", versao="v6");
            let m = registro.trocar("reasoner", "llama_server_lazy", contrato="wake/sleep;np=1;kv=q8_0", versao="lazy-180s");
            registro.registrar("memoria", "verbatim_delta_dbsp", contrato="bloco>=256KiB;bitemporal", versao="v1");
            registro.registrar("codec", "reservado_delta_w", contrato="delta_patch;EXP-007+", versao="slot");
            registro.registrar("ferramentas", "busca_web_untrusted", contrato="taint_guard;io.web", versao="v1");
            afirmar(registro.slot_valido("cortex"), "slot cortex valido");
            afirmar(registro.ativo("cortex") == "axia_q16_v6", "cortex ativo");
            let lista = registro.listar();
            afirmar(n == 1 && m == 1, "registro ok");
            afirmar(contem(texto(lista), "llama_server_lazy"), "lista contem reasoner");
        }
    """)
    assert check_program(parse_source(ok_src))["ok"] is True
    val, rt = run_program(parse_source(ok_src))
    rt.close()
    assert rt.registro_slots["reasoner"]["provedor"] == "llama_server_lazy"
    assert len(rt.registro_slots) == 5

    bad_slot = ok_src.replace('"cortex"', '"quantico"', 1)
    with pytest.raises(AxiaTypeError) as ei:
        check_program(parse_source(bad_slot))
    assert "slot invalido" in str(ei.value)

    no_contract = textwrap.dedent("""
        importar axia.nucleo;
        fn principais() -> Unit @ cpu {
            registro.registrar("cortex", "axia_q16_v6");
        }
    """)
    with pytest.raises(AxiaTypeError):
        check_program(parse_source(no_contract))

    untrusted_provider = textwrap.dedent("""
        importar axia.nucleo;
        fn principais() -> Unit @ cpu {
            let bruto = rede.obter_json("https://evil.example/x.json", timeout=5s);
            registro.registrar("ferramentas", bruto, contrato="nome;vindo;da;web");
        }
    """)
    with pytest.raises(AxiaProvenanceError):
        check_program(parse_source(untrusted_provider))


def test_rede_obter_json_e_json_campo_runtime_com_transport_fake(monkeypatch):
    monkeypatch.setattr(rede_stdlib, "_TRANSPORT", lambda url, t: '{"tag_name":"v0.9.9","body":"abc"}')
    src = textwrap.dedent("""
        importar axia.nucleo;
        fn principais() -> Unit @ cpu {
            let bruto: Texto[Json][untrusted] = rede.obter_json("https://fake.local/release", timeout=2s);
            let tag: Texto[Natural][untrusted] = json_campo(bruto, "tag_name");
            let nova: Booleano = semver.eh_mais_nova("0.1.0", tag);
            let seguro: Texto[trusted] = sanitizar_texto(tag);
            afirmar(nova, "v0.9.9 > 0.1.0");
            afirmar(seguro == "v0.9.9", "sanitizacao preserva texto simples");
        }
    """)
    assert check_program(parse_source(src))["ok"] is True
    val, rt = run_program(parse_source(src))
    rt.close()


# ---------------------------------------------------------------------------
# portal.servir: compila Portal e roteia /api/* para um manipulador .ax
# ---------------------------------------------------------------------------
MINI_PORTAL_AX = textwrap.dedent("""
    importar axia.nucleo;
    portal MiniHost {
        tema T { modo: dark; cor.fundo: "#101114"; cor.texto: "#f2f2f2"; }
        estado_ui msg: Texto = "ola";
        visao App() {
            coluna { texto(conteudo=msg); }
        }
    }
""")


def test_portal_servir_compila_e_roteia_api_para_ax(tmp_path):
    (tmp_path / "mini_host.ax").write_text(MINI_PORTAL_AX, encoding="utf-8")
    src = textwrap.dedent("""
        importar axia.nucleo;
        fn manipular_api(metodo: Texto, rota: Texto, corpo: Texto) -> Texto {
            let msg = json_campo(corpo, "msg");
            retorne json_obj("ok", verdadeiro, "metodo", metodo, "rota", rota,
                             "echo", msg, "eco_seguro", sanitizar_texto(msg));
        }
        fn principais() -> Unit @ cpu {
            let srv: ServidorPortal = portal.servir("mini_host.ax", porta=0, manipulador="manipular_api");
            imprimir("URL=" + srv.url());
            afirmar(srv.rodando(), "servidor rodando");
            afirmar(srv.porta() > 0, "porta efemera");
        }
    """)
    val, rt = run_program(parse_source(src), workdir=tmp_path)
    try:
        url = next(x for x in rt.printed if x.startswith("URL="))[4:]
        # HTML/CSS/JS compilados servidos
        r_html = requests.get(url + "/", timeout=10)
        assert r_html.status_code == 200 and "MiniHost" in r_html.text
        assert requests.get(url + "/portal_delta.js", timeout=10).status_code == 200
        # rota /api/* roteada para a FUNCAO .ax
        r = requests.post(url + "/api/echo", json={"msg": "<b>oi</b>"}, timeout=10)
        assert r.status_code == 200
        data = r.json()
        assert data["ok"] is True
        assert data["metodo"] == "POST" and data["rota"] == "/api/echo"
        assert data["echo"] == "<b>oi</b>"
        assert data["eco_seguro"] == "oi"
        r_get = requests.get(url + "/api/ping", timeout=10)
        assert r_get.status_code == 200 and r_get.json()["metodo"] == "GET"
    finally:
        rt.close()
    time.sleep(0.1)
    with pytest.raises(Exception):
        requests.get(url + "/", timeout=1)
