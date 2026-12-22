"""Testes do dialeto declarativo Portal (Axia Camada +5: DBSP -> Web Incremental).

Cobre:
  - aria/ui/aria_studio.ax passa no `axia check` e compila em HTML/CSS/JS
    limpos com runtime Portal-DBSP (portal_delta.js < 150 linhas, zero deps);
  - CLI `axia build-portal <arquivo.ax> --out <dir>`;
  - seguranca anti-XSS por proveniencia: [untrusted] em html_cru(...) ou em
    elemento nao sanitizado -> AxiaProvenanceError em tempo de compilacao;
  - [untrusted] em texto_seguro(...) / cartao_fonte(...) compila normalmente;
  - acao de UI [untrusted] nao pode chamar estado.aplicar(...) sem ProvaPortao;
  - validacao de tokens de design tipados e equivalencia PT/EN da AST canonica;
  - semantica do micro-runtime Portal-DBSP (Delta == 0 nao re-renderiza),
    verificada com Node quando disponivel.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from axia_lang.ast_nodes import canonical_ast
from axia_lang.parser import parse_file, parse_source
from axia_lang.portal_compiler import (
    build_portal, compile_portal_source, PORTAL_DELTA_JS,
)
from axia_lang.typechecker import (
    AxiaLinearCapabilityError, AxiaProvenanceError, AxiaTypeError,
    check_program,
)

ARIA_STUDIO_AX = REPO_ROOT / "aria" / "ui" / "aria_studio.ax"


def _run_cli(args, timeout=120):
    return subprocess.run(
        [sys.executable, "-m", "axia_lang", *args],
        cwd=str(REPO_ROOT), capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=timeout,
    )


def _mini_portal(body: str, themes: str = "") -> str:
    themes = themes or 'tema T { modo: dark; cor.fundo: "#000000"; cor.texto: "#ffffff"; }'
    return textwrap.dedent(f"""
        importar axia.nucleo;
        portal Mini {{
            {themes}
            {body}
        }}
    """)


# ---------------------------------------------------------------------------
# Aria Studio .ax (interface real da Aria) — check + build-portal
# ---------------------------------------------------------------------------
def test_aria_studio_ax_passes_axia_check():
    program = parse_file(ARIA_STUDIO_AX)
    report = check_program(program)
    assert report["ok"] is True
    pr = report["portal"]
    assert pr["nome"] == "AriaStudio"
    assert pr["temas"] == 2
    assert pr["estados"] >= 25
    assert pr["acoes"] >= 15
    assert pr["visoes"] >= 1
    assert pr["tokens_design"] >= 40
    assert pr["tema_padrao"] == "Obsidiana"
    r = _run_cli(["check", str(ARIA_STUDIO_AX)])
    assert r.returncode == 0, r.stderr
    assert "status: OK" in r.stdout
    assert "portal: app=AriaStudio" in r.stdout
    assert "temas=2" in r.stdout


def test_aria_studio_ax_compiles_clean_html_css_js_with_reference_layout(tmp_path):
    res = build_portal(ARIA_STUDIO_AX, tmp_path)
    assert res["ok"] is True
    for fname in ("index.html", "portal.css", "portal.js", "portal_delta.js", "manifest.json"):
        fp = tmp_path / fname
        assert fp.exists() and fp.stat().st_size > 0, fname
    html = (tmp_path / "index.html").read_text(encoding="utf-8")
    css = (tmp_path / "portal.css").read_text(encoding="utf-8")
    js = (tmp_path / "portal.js").read_text(encoding="utf-8")
    delta = (tmp_path / "portal_delta.js").read_text(encoding="utf-8")
    manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))

    # HTML limpo, sem Node/npm/Electron; layout oficial de referência compilado pelo Portal
    assert html.startswith("<!doctype html>")
    assert "portal_delta.js" in html and "portal.js" in html and "portal.css" in html
    for forbidden in ("node_modules", "electron", "cdn."):
        assert forbidden not in html.lower()
    assert 'id="portal-root"' in html
    assert 'data-tema="Obsidiana"' in html
    assert "Boa noite, Samuel" in html
    assert 'id="sidebar"' in html and 'id="topbar"' in html and 'id="view-settings"' in html
    assert 'id="duetOverlay"' in html and 'id="settingsSubNav"' in html and 'id="settingsMainCol"' in html
    assert 'href="/portal.css"' in html and 'src="/portal.js"' in html

    # CSS com os tokens exatos da referência Claude Dec/2026 (Obsidiana #141413 + Ciano Suave #6CB8C6)
    assert "--bg-app: #191919;" in css and "--bg-sidebar: #1F1F1F;" in css
    assert "--accent: #6CB8C6;" in css and "--accent-soft: rgba(108, 184, 198, 0.14);" in css
    assert "--text-primary: rgba(255, 255, 255, 0.93);" in css and "--text-secondary: rgba(255, 255, 255, 0.57);" in css
    assert "--amber: #D4A14A;" in css and "--green: #639922;" in css and "--red: #F17778;" in css
    assert '--sidebar-w: 288px;' in css and "Anthropic Serif" in css and "JetBrains Mono" in css
    assert "backdrop-filter" not in css and "transition: all" not in css
    assert ".portal-pop, .portal-fly {" in css and ".duet-overlay {" in css and ".modal-bg {" in css

    # JS adaptado: camada de dados conectada ao backend real v0.6 (Gen-6 / Forge-K3.1)
    assert "const DEFAULT_CFG" in js and "function applyCfg" in js and "function initStudio" in js
    assert "/api/chat/stream" in js and "/api/chat" in js and "/api/conversations" in js
    assert "/api/projects/proj_axia/threads" in js and "/api/threads/" in js and "/run" in js
    assert "/api/duet/feed" in js and "/api/duet/delegate" in js and "/api/duet/approvals/" in js
    assert "/api/settings" in js and "/api/settings/wallpaper" in js and "/api/mesh/machines/" in js
    assert "/api/media/fluxoav" in js and "/api/media/audio" in js and "/api/sarif/ingest" in js
    assert "/api/github/inspect" in js and "/api/chronoboot/" in js and "/api/excelencia/audit" in js
    assert "enviar_mensagem" in js  # metadados das ações declaradas no .ax
    assert "window.__ARIA_ACTIONS_META__" in js

    # micro-runtime Portal-DBSP permanece gerado (portal_delta.js < 150 linhas)
    assert len(delta.splitlines()) < 150
    assert "class PortalDBSP" in delta
    assert "skipped" in delta and "skippedRenders" in delta
    assert "require(" not in delta and "import " not in delta
    assert "same(this.state[key], next)" in delta
    assert "if (same(this.state[key], next))" in delta

    # manifesto
    assert manifest["app"] == "AriaStudio"
    assert manifest["themes"] == ["Obsidiana", "CianoSuave"]
    assert manifest["default_theme"] == "Obsidiana"
    assert len(manifest["source_sha256"]) == 64
    assert manifest["portal_stats"]["visoes"] >= 1
    assert manifest["root_view"] == "AriaStudio"
    assert "enviar_mensagem" in manifest["actions"]
    assert len(manifest["files"]) == 4  # index.html, portal.css, portal.js, portal_delta.js


def test_cli_build_portal_gera_artefatos(tmp_path):
    out = tmp_path / "portal_out"
    r = _run_cli(["build-portal", str(ARIA_STUDIO_AX), "--out", str(out)])
    assert r.returncode == 0, r.stderr
    assert "Axia Portal" in r.stdout and "status: OK" in r.stdout
    for fname in ("index.html", "portal.css", "portal.js", "portal_delta.js", "manifest.json"):
        assert (out / fname).exists()


# ---------------------------------------------------------------------------
# Anti-XSS por proveniencia (verificacao estatica inedita do Portal)
# ---------------------------------------------------------------------------
def test_negative_untrusted_em_html_cru_falha_com_provenance_error():
    src = textwrap.dedent("""
        importar axia.nucleo;
        portal AppPerigo {
            tema T { modo: dark; cor.fundo: "#000000"; cor.texto: "#ffffff"; }
            estado_ui x: Texto = "a";
            visao App(snippet: Texto[Natural][untrusted] @ io.web) {
                coluna {
                    html_cru(snippet);
                }
            }
        }
    """)
    with pytest.raises(AxiaProvenanceError) as ei:
        check_program(parse_source(src))
    msg = str(ei.value)
    assert "AxiaProvenanceError" in msg
    assert "untrusted" in msg and "html_cru" in msg
    with pytest.raises(AxiaProvenanceError):
        compile_portal_source(src)


def test_negative_untrusted_em_texto_comum_tambem_rejeitado():
    src = textwrap.dedent("""
        importar axia.nucleo;
        tipo TextoWeb = Texto[Natural][untrusted] @ io.web;
        const snippet_web: TextoWeb = "<script>alert(1)</script>";
        portal AppOutro {
            tema T { modo: dark; cor.fundo: "#000000"; cor.texto: "#ffffff"; }
            estado_ui x: Texto = "a";
            visao App() {
                coluna {
                    texto(conteudo=snippet_web);
                }
            }
        }
    """)
    with pytest.raises(AxiaProvenanceError) as ei:
        check_program(parse_source(src))
    assert "texto_seguro" in str(ei.value) and "cartao_fonte" in str(ei.value)
    # tambem rejeita html_cru(snippet_web) com const untrusted
    src2 = src.replace("texto(conteudo=snippet_web);", "html_cru(snippet_web);")
    with pytest.raises(AxiaProvenanceError):
        check_program(parse_source(src2))


def test_positive_untrusted_em_texto_seguro_e_cartao_fonte_compila():
    src = textwrap.dedent("""
        importar axia.nucleo;
        portal AppSeguro {
            tema T { modo: dark; cor.fundo: "#0b0c0e"; cor.texto: "#f5f5f5"; }
            estado_ui x: Texto = "ok";
            visao FonteWeb(snippet: Texto[Natural][untrusted] @ io.web) {
                coluna {
                    texto_seguro(snippet);
                    cartao_fonte(titulo="Fonte", url="https://example.org", snippet=snippet);
                }
            }
            visao App() {
                coluna { texto(conteudo="seguro"); }
            }
        }
    """)
    prog = parse_source(src)
    report = check_program(prog)
    assert report["portal"]["visoes"] == 2
    res = compile_portal_source(src, "pos_safe.ax")
    html = res["files"]["index.html"]
    assert "ax-texto-seguro" in html or "view-FonteWeb" in html
    assert "ax-fonte" in html or "view-FonteWeb" in html
    assert res["files"]["portal_delta.js"] == PORTAL_DELTA_JS


# ---------------------------------------------------------------------------
# ProvaPortao em acao de UI [untrusted]
# ---------------------------------------------------------------------------
def test_negative_acao_untrusted_aplicar_sem_prova_portao():
    src = textwrap.dedent("""
        importar axia.nucleo;
        portal AppPortao {
            tema T { modo: dark; cor.fundo: "#000000"; cor.texto: "#ffffff"; }
            estado_ui x: Texto = "a";
            acao aplicar_externo [untrusted] {
                executar {
                    estado.aplicar(delta);
                }
            }
            visao App() {
                coluna { texto(conteudo="x"); }
            }
        }
    """)
    with pytest.raises(AxiaProvenanceError) as ei:
        check_program(parse_source(src))
    msg = str(ei.value)
    assert "untrusted" in msg and "ProvaPortao" in msg and "estado.aplicar" in msg


def test_negative_acao_trusted_aplicar_sem_prova_portao_linear_error():
    src = textwrap.dedent("""
        importar axia.nucleo;
        portal AppPortao2 {
            tema T { modo: dark; cor.fundo: "#000000"; cor.texto: "#ffffff"; }
            estado_ui x: Texto = "a";
            acao aplicar_sem_prova [trusted] {
                executar {
                    estado.aplicar(delta);
                }
            }
            visao App() {
                coluna { texto(conteudo="x"); }
            }
        }
    """)
    with pytest.raises(AxiaLinearCapabilityError):
        check_program(parse_source(src))


# ---------------------------------------------------------------------------
# Tokens de design tipados + validacoes + bilíngue PT/EN
# ---------------------------------------------------------------------------
def test_theme_tokens_tipados_rejeita_cor_invalida_e_modo_invalido():
    bad_color = _mini_portal(
        'estado_ui x: Texto = "a"; visao App() { coluna { texto(conteudo="x"); } }',
        themes='tema T { modo: dark; cor.fundo: "vermelho"; }',
    )
    with pytest.raises(AxiaTypeError) as ei:
        check_program(parse_source(bad_color))
    assert "cor invalido" in str(ei.value) or "token de cor" in str(ei.value)

    bad_mode = _mini_portal(
        'estado_ui x: Texto = "a"; visao App() { coluna { texto(conteudo="x"); } }',
        themes='tema T { modo: roxo; cor.fundo: "#000000"; }',
    )
    with pytest.raises(AxiaTypeError) as ei2:
        check_program(parse_source(bad_mode))
    assert "dark ou light" in str(ei2.value) or "modo" in str(ei2.value)

    bad_token = _mini_portal(
        'estado_ui x: Texto = "a"; visao App() { coluna { texto(conteudo="x"); } }',
        themes='tema T { modo: dark; cor.fundo: "#000000"; magic.unknown: "1"; }',
    )
    with pytest.raises(AxiaTypeError):
        check_program(parse_source(bad_token))


def test_portal_bilingue_pt_en_mesma_ast_canonica():
    pt = textwrap.dedent("""
        importar axia.nucleo;
        portal P {
            tema T { modo: dark; cor.fundo: "#000000"; cor.texto: "#ffffff"; }
            estado_ui contador: Inteiro = 0;
            acao somar [trusted] { executar { definir contador = contador + 1; } }
            visao App() {
                coluna(classe="app") {
                    texto(conteudo="ola");
                    botao(conteudo="+1", ao_clicar=@somar);
                }
            }
        }
    """)
    en = textwrap.dedent("""
        import axia.nucleo;
        portal P {
            theme T { mode: dark; cor.fundo: "#000000"; cor.texto: "#ffffff"; }
            ui_state contador: Inteiro = 0;
            action somar [trusted] { executar { set contador = contador + 1; } }
            view App() {
                column(classe="app") {
                    text(conteudo="ola");
                    button(conteudo="+1", ao_clicar=@somar);
                }
            }
        }
    """)
    a, b = parse_source(pt), parse_source(en)
    assert canonical_ast(a) == canonical_ast(b)
    assert check_program(a)["portal"]["acoes"] == 1
    assert check_program(b)["portal"]["acoes"] == 1


def test_compilacao_minima_estado_e_acao_local(tmp_path):
    src = _mini_portal(textwrap.dedent("""
        estado_ui contador: Inteiro = 0;
        estado_ui tema_ativo: Texto = "T";
        acao incrementar [trusted] { executar { definir contador = contador + 1; } }
        acao trocar [trusted] { executar { definir tema_ativo = "Outro"; } }
        visao App() {
            coluna(classe="app") {
                texto(conteudo=contador, classe="n");
                botao(conteudo="+1", ao_clicar=@incrementar);
                campo(modelo=tema_ativo, placeholder="tema");
                lista(origem=itens, como=item) {
                    texto(conteudo=item, visivel_se=true);
                }
            }
        }
    """ ).replace('estado_ui tema_ativo', 'estado_ui itens: Lista[Texto] = [];\n            estado_ui tema_ativo'))
    res = compile_portal_source(src, "mini.ax")
    js = res["files"]["portal.js"]
    html = res["files"]["index.html"]
    assert res["ok"] is True
    assert "store.apply({\"contador\": (store.get(\"contador\") + 1)});" in js
    assert '"incrementar": async function(ctx)' in js
    assert 'data-action="incrementar"' in html
    assert 'data-model="tema_ativo"' in html
    assert 'data-for="itens"' in html and 'data-como="item"' in html


@pytest.mark.skipif(shutil.which("node") is None, reason="Node ausente para validar o runtime JS")
def test_portal_dbsp_runtime_js_poupa_delta_zero_sem_rerender(tmp_path):
    res = compile_portal_source(_mini_portal(textwrap.dedent("""
        estado_ui a: Inteiro = 1;
        estado_ui b: Texto = "x";
        visao App() { coluna { texto(conteudo=a); } }
    """)), "runtime.ax")
    delta = tmp_path / "portal_delta.js"
    delta.write_text(res["files"]["portal_delta.js"], encoding="utf-8")
    script = (
        "const p = require(process.argv[1]);"
        "const s = new globalThis.PortalDBSP({a:1, b:'x'});"
        "let calls = 0; s.subscribe(['a'], () => { calls += 1; });"
        "const r1 = s.apply({a:2, b:'x'});"
        "const r2 = s.apply({a:2, b:'x'});"
        "const r3 = s.apply({a:2, b:'y'});"
        "console.log(JSON.stringify({r1, r2, r3, calls, stats: s.stats, state: s.snapshot()}));"
    )
    proc = subprocess.run(
        ["node", "-e", script, str(delta)], capture_output=True, text=True,
        encoding="utf-8", timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
    out = json.loads(proc.stdout.strip().splitlines()[-1])
    assert out["r1"] == {"applied": 1, "skipped": 1}   # a mudou; b Δ==0 (poupado)
    assert out["r2"] == {"applied": 0, "skipped": 2}   # tudo Δ==0: zero re-render
    assert out["r3"] == {"applied": 1, "skipped": 1}
    assert out["calls"] == 1                           # subscriber de 'a' só disparou quando a mudou
    assert out["stats"]["skipped"] == 4
    assert out["stats"]["applied"] == 2
    assert out["state"] == {"a": 2, "b": "y"}
