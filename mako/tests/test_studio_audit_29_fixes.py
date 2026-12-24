"""Suite de regressao para os 29 achados da auditoria UI v0.7.4 -> v0.7.5 (Bloco 1).

Valida em ambiente isolado (tmp_path):
- C01/C05/M08: DLLs nativas pre-compiladas carregam com Zero-Zig em runtime (simula zig ausente) +
  normalizacao CRLF/LF de hashes + manifesto SHA-256 + FluxoAV/audio sem HTTP 500;
- C02: seed automatico de proj_axia quando mako_core_db.json tem projects: [] + Orchestrator multi-projeto;
- C03/A02: escopo de modulo de cachedUpdateInfo/openUpdateModal/checkUpdatesInBackground no portal.js compilado;
- C04: Modo anonimo real (zero gravacao em conversas/artefatos/disco);
- A01: texto livre como 'teste incognito limpo' NUNCA executa shell;
- A03/A04/A05/A06/A07/A08: lblRam id + max=1536, feedback trusted, openTabbedModal onTabRender,
  sidebar fixed dinamico, confirmacao em lote/limpar, breakpoints responsivos <960px/<820px;
- M01..M09 & B01..B07: /api/session/move_project, sessao_id real no 1o turno, /api/palette indexando projetos,
  HTTP 404 para rota desconhecida, zero threads mock no HTML inicial.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest import mock

import pytest
import requests

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))


def test_c01_c05_native_dlls_load_without_zig_and_crlf_safe(tmp_path):
    """C01/C05/M08: todas as DLLs oficiais carregam sem ziglang no runtime e sem criar pastas extras."""
    from axia_native import dll_loader as DL
    from axia_forge import hyper_forge
    from axia_engine import fluxoav, mx4_bitexact

    manifest = DL.load_manifest()
    assert manifest["version"] == 1
    entries = manifest["entries"]
    for key in (
        "axia_hyper_forge",
        "axia_cic3_dsp_avx2",
        "axia_mx4_avx2",
        "axia_gen6_avx2",
        "mako_overdrive_step",
        "polydelta_q24_8",
    ):
        assert key in entries, f"DLL {key} ausente no manifesto"
        dll_p = REPO / entries[key]["dll_rel"]
        assert dll_p.exists() and DL.file_sha256(dll_p) == entries[key]["dll_sha256"]

    # Normalizacao CRLF vs LF produz exatamente o mesmo hash (causa raiz do C01 em axia_blake3.h)
    f_lf = tmp_path / "hdr_lf.h"
    f_crlf = tmp_path / "hdr_crlf.h"
    f_lf.write_bytes(b"int a = 1;\nint b = 2;\n")
    f_crlf.write_bytes(b"int a = 1;\r\nint b = 2;\r\n")
    assert DL.normalized_source_hash([f_lf]) == DL.normalized_source_hash([f_crlf])

    # Simular runtime empacotado SEM ziglang
    with mock.patch.object(DL, "has_zig_compiler", return_value=None):
        p_hf = hyper_forge.build_hyper_forge_dll(force=False)
        assert p_hf.exists()
        aud_av = fluxoav.build_dsp_kernel(force=False)
        assert aud_av["zero_mul_assembly"] is True
        aud_mx4 = mx4_bitexact.build_mx4_kernel(force=False)
        assert aud_mx4["zero_mul_assembly"] is True

        # Se pedir diretorio sem DLL e sem zig, NAO cria a pasta no disco!
        missing_dir = tmp_path / "nao_deve_ser_criado"
        with pytest.raises(RuntimeError):
            fluxoav.build_dsp_kernel(build_dir=missing_dir, force=False)
        assert not missing_dir.exists()


def test_compiled_portal_js_html_css_has_all_ui_audit_fixes():
    """Compila mako/ui/mako_studio.ax e audita JS/HTML/CSS emitidos para C03/A02/A03/A05/A06/A07/A08/B01/M01..M09."""
    from axia_lang.stdlib.portal_server import _compile_portal_memory

    out = _compile_portal_memory(REPO / "mako" / "ui" / "mako_studio.ax")
    js = out["files"]["portal.js"]
    html = out["files"]["index.html"]
    css = out["files"]["portal.css"]

    # B01: zero threads mock estaticas no HTML inicial
    assert "Executar roteiro Gen-6" not in html
    assert "Sessão de drivers & UMA" not in html

    # C03 + A02: cachedUpdateInfo, openUpdateModal, runOneClickUpdate, checkUpdatesInBackground no escopo de modulo
    # (aparecem ANTES de function wireEvents())
    wire_pos = js.index("function wireEvents()")
    assert js.index("let cachedUpdateInfo = null;") < wire_pos
    assert js.index("async function openUpdateModal(") < wire_pos
    assert js.index("async function checkUpdatesInBackground()") < wire_pos
    assert js.index("async function runOneClickUpdate(") < wire_pos

    # A03: slider RAM com id="lblRam" e teto 1536 MiB
    assert 'id="lblRam"' in js
    assert 'id="sRam" min="32" max="1536"' in js

    # A04: feedback usando namespace trusted nota.feedback_
    assert "nota.feedback_" in js

    # A05: openTabbedModal recebe onTabRender e liga psSaveInstr/psPauseThreads por aba
    assert "function openTabbedModal(title, tabs, onTabRender)" in js
    assert "if (tabId === 'm' && $('psSaveInstr'))" in js
    assert "if (tabId === 'a' && $('psPauseThreads'))" in js

    # A07: confirmacao em lote e limpeza de memoria
    assert "Excluir conversas selecionadas" in js
    assert "Limpar memória Verbatim-Δ" in js

    # A08: breakpoints responsivos reais
    assert "@media (max-width: 960px)" in css
    assert "@media (max-width: 820px)" in css
    assert "mobile-menu-btn" in html and "sb-backdrop" in html

    # M01/M05/M07/M08
    assert "/api/session/move_project" in js
    assert "1840 usos" not in js
    assert "Exportar transcrição" in js
    assert "!mx4.erro" in js

    # Sintaxe JS valida via node --check (se node estiver disponivel)
    node = subprocess.run(["node", "-v"], capture_output=True, text=True)
    if node.returncode == 0:
        with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as tf:
            tf.write(js)
            tf_path = tf.name
        try:
            chk = subprocess.run(["node", "--check", tf_path], capture_output=True, text=True)
            assert chk.returncode == 0, f"Erro de sintaxe em portal.js:\n{chk.stderr}"
        finally:
            os.unlink(tf_path)


def test_c02_c04_a01_a04_m01_m02_b03_b05_live_isolated_server(tmp_path):
    """Sobe o backend real em tmp_path com mako_core_db.json vazio e valida todas as rotas criticas."""
    # Criar banco com projects: [] para reproduzir exatamente o C02
    db_file = tmp_path / ".mako" / "desktop" / "mako_core_db.json"
    db_file.parent.mkdir(parents=True, exist_ok=True)
    db_file.write_text(json.dumps({"schema": "mako_core_db_v05", "projects": [], "threads": []}), encoding="utf-8")

    from mako.tests.test_agentic_tools import _start, _stop

    proc, base, sf = _start(tmp_path, disable_llm=True)
    try:
        # C02: proj_axia foi semeado automaticamente mesmo com projects: [] inicial
        r_proj = requests.get(base + "/api/projects", timeout=10)
        assert r_proj.status_code == 200
        projs = r_proj.json().get("projects", [])
        assert any(p.get("id") == "proj_axia" for p in projs), f"proj_axia nao semeado: {projs}"

        r_th = requests.get(base + "/api/projects/proj_axia/threads", timeout=10)
        assert r_th.status_code == 200 and r_th.json()["ok"] is True

        # C02: criar projeto novo + criar thread nele + salvar contexto nele
        r_np = requests.post(base + "/api/projects", json={"nome": "Projeto Multi"}, timeout=10)
        assert r_np.status_code == 200 and r_np.json()["ok"] is True
        new_pid = r_np.json()["project"]["id"]
        r_nt = requests.post(f"{base}/api/projects/{new_pid}/threads", json={"titulo": "Sub-Mako Multi"}, timeout=10)
        assert r_nt.status_code == 200 and r_nt.json()["ok"] is True
        r_nc = requests.patch(f"{base}/api/projects/{new_pid}/context", json={"instrucoes": "Regra multi-projeto"}, timeout=10)
        assert r_nc.status_code == 200 and r_nc.json()["ok"] is True

        # B03: rota desconhecida retorna HTTP 404
        r_404 = requests.get(base + "/api/rota-que-nao-existe-xyz", timeout=10)
        assert r_404.status_code == 404 and r_404.json()["ok"] is False

        # A01: texto livre "teste incognito limpo" NAO dispara ferramenta de shell
        conv_before = len(requests.get(base + "/api/conversations", timeout=10).json().get("conversations", []))
        r_inc = requests.post(
            base + "/api/chat",
            json={"mensagem": "teste incognito limpo", "web": False, "incognito": True},
            timeout=30,
        )
        assert r_inc.status_code == 200
        d_inc = r_inc.json()
        assert d_inc["ok"] is True
        assert all(p.get("nome") != "Ferramenta: comando local" for p in d_inc.get("passos", []))
        assert "Rodei `incognito" not in d_inc.get("resposta", "")
        # C04: incognito deixa delta == 0 em conversations e artifacts
        conv_after = len(requests.get(base + "/api/conversations", timeout=10).json().get("conversations", []))
        assert conv_after == conv_before, f"Incognito gravou conversa! antes={conv_before} depois={conv_after}"
        art_before = len(requests.get(base + "/api/artifacts", timeout=10).json().get("artifacts", []))
        r_as = requests.post(
            base + "/api/artifacts/save",
            json={"titulo": "Ephem", "tipo": "txt", "codigo": "conteudo efemero de teste " * 4, "incognito": True},
            timeout=10,
        )
        assert r_as.status_code == 200 and r_as.json().get("incognito") is True
        art_after = len(requests.get(base + "/api/artifacts", timeout=10).json().get("artifacts", []))
        assert art_after == art_before

        # M02: conversa normal retorna sessao_id real (nao 's1') no 1o turno
        r_norm = requests.post(base + "/api/chat", json={"mensagem": "ola teste normal", "web": False}, timeout=30)
        assert r_norm.status_code == 200
        d_norm = r_norm.json()
        sid = d_norm.get("sessao_id", "")
        assert sid.startswith("s") and sid != "s1", f"sessao_id invalido no 1o turno: {sid}"

        # M01: mover conversa para projeto real
        r_mv = requests.post(base + "/api/session/move_project", json={"sessao_id": sid, "projeto_id": new_pid}, timeout=10)
        assert r_mv.status_code == 200 and r_mv.json()["ok"] is True and r_mv.json()["projeto_id"] == new_pid

        # A04: feedback com chave feedback.<ts> e aceito e salvo
        r_fb = requests.post(base + "/api/save_memory", json={"texto": "otima resposta", "chave": "feedback.123456"}, timeout=10)
        assert r_fb.status_code == 200 and r_fb.json()["ok"] is True

        # B05: /api/palette encontra projetos e rotinas reais
        r_pal = requests.post(base + "/api/palette", json={"query": "projeto"}, timeout=10)
        assert r_pal.status_code == 200 and r_pal.json()["total"] > 0

        # C05: /api/media/fluxoav nunca retorna HTTP 500
        r_av = requests.post(base + "/api/media/fluxoav", json={"fonte": ""}, timeout=10)
        assert r_av.status_code != 500
    finally:
        _stop(proc, sf)
