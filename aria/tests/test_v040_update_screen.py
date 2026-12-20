"""v0.4.0 — Notas de release em 4 idiomas, tela de novidades e autoatualização segura."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
ARIA_DIR = REPO_ROOT / "aria"

BODY_4_LANGS = """<!-- lang:pt -->
## Português (Brasil)
Novidades em português.
<!-- /lang:pt -->
<!-- lang:en -->
## English
News in English.
<!-- /lang:en -->
<!-- lang:zh-CN -->
## 中文（简体）
中文更新内容。
<!-- /lang:zh-CN -->
<!-- lang:ja -->
## 日本語
日本語の新機能。
<!-- /lang:ja -->"""


def _payload(tag="v0.9.0"):
    return json.dumps({
        "tag_name": tag,
        "name": f"Axia {tag}",
        "body": BODY_4_LANGS,
        "html_url": f"https://github.com/Samuklvm/Axia/releases/tag/{tag}",
        "assets": [
            {"name": f"Axia-Aria-Setup-{tag}.exe",
             "browser_download_url": f"https://github.com/Samuklvm/Axia/releases/download/{tag}/Axia-Aria-Setup-{tag}.exe"},
            {"name": "evil.exe", "browser_download_url": "https://evil.example/evil.exe"},
            {"name": "SHA256SUMS.txt",
             "browser_download_url": f"https://github.com/Samuklvm/Axia/releases/download/{tag}/SHA256SUMS.txt"},
        ],
    })


def test_atualizador_4_idiomas_assets_allowlist_e_compatibilidade(monkeypatch):
    from axia_lang.parser import parse_file
    from axia_lang.runtime import run_program
    from axia_lang.stdlib import rede as rede_stdlib

    prog = parse_file(ARIA_DIR / "core" / "atualizador.ax")
    monkeypatch.setattr(rede_stdlib, "_TRANSPORT", lambda url, timeout: _payload("v0.9.0"))
    val, rt = run_program(prog, workdir=REPO_ROOT, entry="verificar_update_json")
    rt.close()
    data = json.loads(str(val))
    assert data["ok"] is True and data["status"] == "disponivel" and data["nova"] is True
    assert data["ultima"] == "v0.9.0" and data["fonte"] == "github"
    assert data["notas_pt"].strip() == "## Português (Brasil)\nNovidades em português."
    assert data["notas_en"].strip() == "## English\nNews in English."
    assert data["notas_zh"].strip() == "## 中文（简体）\n中文更新内容。"
    assert data["notas_ja"].strip() == "## 日本語\n日本語の新機能。"
    assert data["asset_nome"] == "Axia-Aria-Setup-v0.9.0.exe"
    assert data["asset_url"].startswith("https://github.com/Samuklvm/Axia/releases/download/v0.9.0/")
    assert data["sums_url"].endswith("/SHA256SUMS.txt")
    assert "evil.example" not in data["asset_url"]
    # compatibilidade com o verificador legado (texto)
    val2, rt2 = run_program(prog, workdir=REPO_ROOT, entry="verificar_atualizacao")
    rt2.close()
    out = str(val2)
    assert out.startswith("ATUALIZACAO_DISPONIVEL|") and "ultima=v0.9.0" in out and "nova=sim" in out

    # offline -> fallback local (não quebra, não inventa update)
    monkeypatch.setattr(rede_stdlib, "_TRANSPORT", lambda url, timeout: "")
    val3, rt3 = run_program(prog, workdir=REPO_ROOT, entry="verificar_update_json")
    rt3.close()
    d3 = json.loads(str(val3))
    assert d3["ok"] is True and d3["status"] == "offline" and d3["nova"] is False
    assert "notas_pt" in d3 and "notas_en" in d3 and "notas_zh" in d3 and "notas_ja" in d3


def test_ui_referencia_v05_e_backend_de_updates_4_idiomas():
    """v0.5: UI oficial é aria_studio_reference.html (ipsis litteris); backend de updates 4 idiomas segue íntegro."""
    from axia_lang.parser import parse_file
    from axia_lang.portal_compiler import compile_portal_program
    from axia_lang.typechecker import check_program

    ax = ARIA_DIR / "ui" / "aria_studio.ax"
    src = ax.read_text(encoding="utf-8")
    prog = parse_file(ax)
    assert check_program(prog)["ok"] is True
    man = compile_portal_program(prog, source=src, source_name=str(ax))
    html, css, js = (man["files"][k] for k in ("index.html", "portal.css", "portal.js"))
    # layout de referência aprovado (sem modal de novidades improvisado)
    for token in ('id="portal-root"', 'id="duetOverlay"', 'id="settingsBackdrop"', 'id="depthFlyout"',
                  'id="maisPopover"', "Boa noite, Samuel", "Aria Studio v0.5 — Axia Gen-6"):
        assert token in html, token
    for token in ("--bg-main: #141413;", "--bg-sidebar: #0F0F0E;", "--accent: #6CB8C6;", ".popover {", ".duet-overlay {"):
        assert token in css, token
    assert "update-overlay" not in html and "update-modal" not in html
    for path in ("/api/chat/stream", "/api/duet/feed", "/api/settings", "/api/mesh/machines/"):
        assert path in js, path
    # metadados das ações declaradas no .ax continuam compilados no portal.js
    meta = man["manifest"]["action_meta"]
    assert "verificar_update_auto" in js and meta["verificar_update_auto"]["rota"] == "/api/update/check"
    assert meta["verificar_update_auto"]["inicial"] is True
    assert meta["verificar_update_agora"]["rota"] == "/api/update/check" and meta["aplicar_update_agora"]["rota"] == "/api/update/apply"
    # backend implementa rotas dedicadas antes da rota legada
    ag = (ARIA_DIR / "core" / "agente_aria.ax").read_text(encoding="utf-8")
    assert '"/api/update/check"' in ag and '"/api/update/apply"' in ag and '"/api/update"' in ag
    assert ag.index('"/api/update/check"') < ag.index("se contem(rota, \"/api/update\")")
    assert "verificar_update_json" in ag and "iniciar_atualizador_instalado" in ag and "sha256_arquivo" in ag


def test_self_update_connectors_allowlist_sha256_e_relaunch(tmp_path):
    from axia_lang.stdlib import sistema as sis

    # allowlist: só assets oficiais da Release
    assert sis.baixar_arquivo("https://evil.example/installer.exe", ".aria/updates/x.exe", workdir=tmp_path) is False
    assert sis.baixar_arquivo("http://github.com/Samuklvm/Axia/releases/download/v0.4.1-alpha/x.exe", ".aria/updates/x.exe", workdir=tmp_path) is False
    # criar diretório confinado ao workdir
    assert sis.criar_diretorio(".aria/updates", workdir=tmp_path) is True
    assert (tmp_path / ".aria" / "updates").is_dir()
    assert sis.criar_diretorio("../../fora", workdir=tmp_path) is False
    # sha256 de arquivo dentro do workdir
    f = tmp_path / ".aria" / "updates" / "payload.bin"
    f.write_bytes(b"axia-v0.4.1-alpha")
    assert sis.sha256_arquivo(".aria/updates/payload.bin", workdir=tmp_path) == hashlib.sha256(b"axia-v0.4.1-alpha").hexdigest()
    assert sis.sha256_arquivo("../fora.bin", workdir=tmp_path) == ""
    assert sis.modo_instalacao(workdir=tmp_path) == "codigo-fonte"
    # instalador de atualização instalado inclui relançamento automático
    inst = (REPO_ROOT / "scripts" / "installer_install.ps1").read_text(encoding="utf-8")
    assert 'AXIA_INSTALL_RELAUNCH' in inst and 'bin\\aria.exe' in inst


def test_endpoints_update_offline_e_ui_no_app(monkeypatch):
    # O endpoint /api/update/check é coberto ponta a ponta no app offline em outro teste;
    # aqui garantimos o contrato do conector rede.notas_release/asset_release/html_release.
    from axia_lang.stdlib import rede as rede_stdlib

    raw = _payload("v1.2.3")
    assert "Português" in rede_stdlib.notas_release(raw, "pt")
    assert "English" in rede_stdlib.notas_release(raw, "en")
    assert "中文" in rede_stdlib.notas_release(raw, "zh-CN")
    assert "日本語" in rede_stdlib.notas_release(raw, "ja")
    assert rede_stdlib.notas_release(raw, "xx") == rede_stdlib.notas_release(raw, "pt") or rede_stdlib.notas_release(raw, "xx") == ""
    info = json.loads(rede_stdlib.asset_release(raw, "Axia-Aria-Setup-"))
    assert info["nome"] == "Axia-Aria-Setup-v1.2.3.exe"
    assert rede_stdlib.asset_release(raw, "evil") == json.dumps({"nome": "", "url": ""}, ensure_ascii=False)
    assert rede_stdlib.html_release(raw).startswith("https://github.com/Samuklvm/Axia/releases/")
    # HTML malicioso é sanitizado nas notas (sem tags/comentários)
    mal = json.dumps({"body": "<!-- lang:pt --><script>alert(1)</script>**ok**<!-- /lang:pt -->", "assets": []})
    assert "<script>" not in rede_stdlib.notas_release(mal, "pt") and "**ok**" in rede_stdlib.notas_release(mal, "pt")

def test_release_notes_v040_quatro_idiomas_e_fallback_local(monkeypatch):
    from axia_lang.parser import parse_file
    from axia_lang.runtime import run_program
    from axia_lang.stdlib import rede as rede_stdlib

    # notas históricas da v0.4.0 continuam preservadas em 4 idiomas
    old_notes = (REPO_ROOT / "docs" / "RELEASE_NOTES_v0.4.0-alpha.md").read_text(encoding="utf-8")
    for lang in ("pt", "en", "zh-CN", "ja"):
        assert f"<!-- lang:{lang} -->" in old_notes and f"<!-- /lang:{lang} -->" in old_notes
    assert "Axia Geração 4" in old_notes and "Generation 4" in old_notes and "第四代" in old_notes and "第 4 世代" in old_notes
    # notas atuais v0.4.1 em 4 idiomas (fallback local offline)
    notes = (REPO_ROOT / "docs" / "RELEASE_NOTES_v0.4.1-alpha.md").read_text(encoding="utf-8")
    for lang in ("pt", "en", "zh-CN", "ja"):
        assert f"<!-- lang:{lang} -->" in notes and f"<!-- /lang:{lang} -->" in notes
    for token in ("Padrão de Excelência", "Excellence Standard", "卓越标准", "優秀基準", "Cérebros Locais", "60–120 FPS"):
        assert token in notes, token
    # notas atuais v0.5.0-alpha em 4 idiomas
    notes_v05 = (REPO_ROOT / "docs" / "RELEASE_NOTES_v0.5.0-alpha.md").read_text(encoding="utf-8")
    for lang in ("pt", "en", "zh-CN", "ja"):
        assert f"<!-- lang:{lang} -->" in notes_v05 and f"<!-- /lang:{lang} -->" in notes_v05
    for token in ("Orquestrador de Threads", "Thread Orchestrator", "线程编排器", "スレッドオーケストレーター",
                  "Aria Duet", "Axia-Mesh", "#6CB8C6", "aria_studio_reference.html"):
        assert token in notes_v05, token
    # fallback local offline: o app lê as notas embutidas nos 4 idiomas da versão atual
    monkeypatch.setattr(rede_stdlib, "_TRANSPORT", lambda url, timeout: "")
    prog = parse_file(ARIA_DIR / "core" / "atualizador.ax")
    val, rt = run_program(prog, workdir=REPO_ROOT, entry="verificar_update_json")
    rt.close()
    d = json.loads(str(val))
    assert d["ok"] is True and d["status"] == "offline" and d["atual"] == "0.5.0-alpha" and d["nova"] is False
    for k in ("pt", "en", "zh", "ja"):
        assert len(d["notas_" + k]) > 100, k
    assert "Orquestrador de Threads" in d["notas_pt"] and "Thread Orchestrator" in d["notas_en"]
    assert "线程编排器" in d["notas_zh"] and "スレッドオーケストレーター" in d["notas_ja"]
