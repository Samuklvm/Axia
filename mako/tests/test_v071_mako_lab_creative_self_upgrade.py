"""Testes unitários e de integração da Fase 3 (v0.7.1):
- Mako Lab Cronometrado (4 fases 0-35/35-75/75-90/90-100%, micro-experimento sandbox real,
  diário JSONL, prorrogação interativa +1h/+3h/+6h e proteção anti-zumbi);
- Amplificador de Intenção (4 etapas) + Portão de Criatividade Pragmática (rejeita gimmicks/slop);
- Mako Self-Upgrade em git worktree isolado + Portão Duplo (Código + Olhos visual real com
  auto-correção) + Preview/PR vs Direct Release sob mandato + Rollback ChronoBoot BLAKE3;
- Rotas API /api/lab/*, /api/amplifier/*, /api/self_upgrade/*.
"""
from __future__ import annotations

import json
import subprocess
import threading
import time
from pathlib import Path

import pytest


def _init_temp_git_repo(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / "index.html").write_text(
        "<!DOCTYPE html><html lang='pt-BR'><head><title>Mako UI</title>"
        "<style>body{margin:0;background-color:#141413;color:#F5F2EB;font-family:Georgia,serif;padding:24px;}"
        "button{background-color:#262522;color:#F5F2EB;transition:background-color 140ms ease;}</style></head>"
        "<body><main><h1>Mako Studio</h1><p>Base editorial limpa.</p><button>Ação</button></main></body></html>",
        encoding="utf-8",
    )
    (root / "app.py").write_text("def soma(a: int, b: int) -> int:\n    return a + b\n", encoding="utf-8")
    subprocess.run(["git", "init"], cwd=str(root), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "mako@local.test"], cwd=str(root), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Mako Test"], cwd=str(root), check=True, capture_output=True)
    subprocess.run(["git", "add", "-A"], cwd=str(root), check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=str(root), check=True, capture_output=True)
    return root


def test_mission_runner_4_fases_sandbox_e_anti_zumbi(tmp_path):
    from axia_research.mission_runner import (
        PHASE_CONSOLIDATING,
        PHASE_EXPLORING,
        PHASE_HYPOTHESIZING,
        PHASE_STRESS,
        TimedMissionRunner,
        compute_clock_phase,
        parse_mission_command,
    )

    parsed = parse_mission_command("Estude por 23 horas formas novas de compactar o modelo sem perder 0% de capacidade")
    assert parsed["duration_s"] == 23 * 3600.0 and parsed["domain"] == "compression"
    assert compute_clock_phase(10, 100)[0] == PHASE_EXPLORING
    assert compute_clock_phase(50, 100)[0] == PHASE_HYPOTHESIZING
    assert compute_clock_phase(82, 100)[0] == PHASE_STRESS
    assert compute_clock_phase(95, 100)[0] == PHASE_CONSOLIDATING

    runner = TimedMissionRunner(mako_data_dir=tmp_path / ".mako")
    out = runner.run_mission(
        "Estude por 23 horas formas novas de compactar o modelo sem perder 0% de capacidade",
        override_duration_s=120.0,
        extension_wait_s=0.15,
        simulate_hot_lead=True,
    )
    assert out["ok"] is True
    m = out["mission"]
    assert m["phases_visited"] == [PHASE_EXPLORING, PHASE_HYPOTHESIZING, PHASE_STRESS, PHASE_CONSOLIDATING]
    assert m["experiments_passed"] >= 1 and m["experiments_failed"] >= 1
    assert m["extension_prompt_shown"] is True and m["auto_closed_anti_zombie"] is True
    assert m["status"] == "completed_auto_closed"
    assert Path(m["journal_path"]).exists() and out["journal_entries"] >= 6
    assert Path(m["checkpoint_path"]).exists()
    assert out["dossier"]["ok"] is True and out["playbook"]["ok"] is True
    assert runner.knowledge.verify_dbsp_chain()["ok"] is True


def test_mission_runner_prorrogacao_interativa_1h(tmp_path):
    from axia_research.mission_runner import TimedMissionRunner

    runner = TimedMissionRunner(mako_data_dir=tmp_path / ".mako")

    def _approve_ext():
        time.sleep(0.2)
        runner.submit_extension_choice("+1h")

    t = threading.Thread(target=_approve_ext, daemon=True)
    t.start()
    out = runner.run_mission(
        "Estude por 2 horas o auge do design de interfaces modernas",
        override_duration_s=60.0,
        extension_wait_s=2.0,
        simulate_hot_lead=True,
    )
    t.join(timeout=2.0)
    m = out["mission"]
    assert m["extension_choice"] == "+1h" and m["auto_closed_anti_zombie"] is False
    assert m["total_s"] == pytest.approx(3660.0, abs=1.0)
    assert m["status"] == "completed"


def test_intent_amplifier_4_etapas_e_filtro_rejeita_gimmick_slop(tmp_path):
    from axia_research.knowledge_store import KnowledgeStore
    from mako.core.intent_amplifier import IntentAmplifier, evaluate_creative_idea

    ks = KnowledgeStore(mako_data_dir=tmp_path / ".mako")
    ks.save_playbook(
        name="ui_design_system",
        title="Mako Editorial UI",
        domain="ui",
        principles=["Contraste WCAG AA", "Zero neon glow"],
        do_rules=["Tipografia clara"],
        dont_rules=["Sem popup bloqueante"],
    )
    amp = IntentAmplifier(knowledge_store=ks)
    ideas = [
        {"title": "Filtro por teclado", "description": "Busca instantânea com atalho de teclado e contraste WCAG AA."},
        {"title": "Efeito neon 3D", "description": "Adicionar neon glow 3D com WebGL particles e rainbow gradient."},
        {"title": "Wizard bloqueante", "description": "Popup obrigatorio com wizard de 8 passos e Lorem ipsum."},
        {"title": "Backend Electron", "description": "Rodar Electron com 16 threads e mmap 12gb na RAM."},
    ]
    res = amp.amplify("crie um painel de telemetria para a Mako", candidate_ideas=ideas)
    assert res["ok"] is True
    assert len(res["steps"]) == 4
    assert len(res["accepted_ideas"]) == 1 and res["accepted_ideas"][0]["title"] == "Filtro por teclado"
    assert len(res["rejected_ideas"]) == 3
    for rej in res["rejected_ideas"]:
        assert rej["accepted"] is False and len(rej["failed_gates"]) >= 1
    assert evaluate_creative_idea("Card vazio piscando com marquee").accepted is False


def test_self_upgrade_worktree_portao_duplo_autocorrecao_e_chronoboot_rollback(tmp_path):
    from axia_research.browser_agent import find_chromium_binary
    from mako.core.self_upgrade import PatchSpec, SelfUpgradeOrchestrator

    if find_chromium_binary() is None:
        pytest.skip("Nenhum binário Edge/Chrome disponível neste host")

    repo = _init_temp_git_repo(tmp_path / "mini_repo")
    orch = SelfUpgradeOrchestrator(repo, mako_data_dir=tmp_path / ".mako")

    # Patch propositalmente inclui `transition: all` para provar que o Portão de Olhos detecta e corrige no loop interno
    patch = PatchSpec(
        relative_path="index.html",
        target="<p>Base editorial limpa.</p>",
        replacement="<p style='transition: all 200ms;'>Base editorial evoluída pela Mako.</p>",
        description="Evoluir copy com defeito proposital transition: all",
    )
    rep = orch.run_upgrade(
        goal="Melhorar copy editorial da interface Mako",
        patches=[patch],
        ui_preview_relpath="index.html",
        mode="preview_pr",
        max_fix_attempts=2,
    )
    assert rep.ok is True
    assert rep.code_gate_ok is True and rep.eyes_gate_ok is True
    assert rep.fix_iterations >= 1
    assert len(rep.js_errors) == 0 and len(rep.http_errors) == 0
    assert rep.excelencia_ok is True
    assert rep.release_status == "awaiting_user_approval_pr"
    assert rep.screenshots and Path(rep.screenshots[-1]).exists()

    # Modo direct_release sem mandato -> bloqueado
    rep_no_mandate = orch.run_upgrade(
        goal="Release sem mandato",
        patches=[PatchSpec("index.html", "Base editorial limpa.", "Nova copy limpa.")],
        ui_preview_relpath="index.html",
        mode="direct_release",
        mandate_token="",
    )
    assert rep_no_mandate.ok is False and rep_no_mandate.release_status == "blocked_missing_mandate"

    # Modo direct_release com mandato explícito -> chama publish_fn governado
    called = []
    rep_direct = orch.run_upgrade(
        goal="Release governada com mandato",
        patches=[PatchSpec("index.html", "Base editorial limpa.", "Nova copy limpa.")],
        ui_preview_relpath="index.html",
        mode="direct_release",
        mandate_token="mandato_unico_samuel_v071",
        publish_fn=lambda payload: (called.append(payload), {"ok": True, "tag": "v0.7.1"})[1],
    )
    assert rep_direct.ok is True and rep_direct.release_status == "released_direct" and len(called) == 1

    # Modifica o repo principal e valida rollback ChronoBoot com digest BLAKE3 exato
    (repo / "index.html").write_text("<html>CORROMPIDO</html>", encoding="utf-8")
    rb = orch.rollback_to_snapshot(rep.chronoboot_turn)
    assert rb["ok"] is True and rb["digest_confere"] is True and rb["chronoboot_chain_ok"] is True
    assert "Base editorial limpa." in (repo / "index.html").read_text(encoding="utf-8")


def test_phase3_api_lab_amplifier_e_self_upgrade(tmp_path, monkeypatch):
    from axia_lang.studio_bridge import studio_api

    monkeypatch.setenv("MAKO_DATA_DIR", str(tmp_path / ".mako"))
    p = json.loads(studio_api("POST", "/api/lab/parse", json.dumps({"command": "Estude por 4 horas UX editorial"}), workdir=tmp_path))
    assert p["ok"] is True and p["duration_s"] == 14400.0 and p["domain"] == "ui"

    a = json.loads(studio_api("POST", "/api/amplifier/expand", json.dumps({"prompt": "Criar barra de status"}), workdir=tmp_path))
    assert a["ok"] is True and len(a["accepted_ideas"]) >= 1

    su = json.loads(studio_api("GET", "/api/self_upgrade/status", "{}", workdir=tmp_path))
    assert su["ok"] is True and su["chronoboot_rollback"] is True

    # Conexão 1-clique com o Chrome: status, dry-run connect, pausa e criação real de atalho .lnk em tmp_path
    cs = json.loads(studio_api("GET", "/api/chrome/status", "{}", workdir=tmp_path))
    assert cs["ok"] is True and "profile_dir" in cs

    cc = json.loads(studio_api("POST", "/api/chrome/connect", json.dumps({"launch": False}), workdir=tmp_path))
    assert cc["ok"] is True and cc["action"] in ("prepared_dry_run", "reused_existing_chrome")
    if cc["action"] == "prepared_dry_run":
        assert any("--load-extension=" in a for a in cc["command"])
        assert "--disable-gpu" in cc["command"]
        assert Path(cc["extension_dir"], "hud_config.json").exists()

    cp = json.loads(studio_api("POST", "/api/chrome/pause", json.dumps({"paused": True}), workdir=tmp_path))
    assert cp["ok"] is True and cp["paused"] is True
    cp2 = json.loads(studio_api("POST", "/api/chrome/pause", json.dumps({"paused": False}), workdir=tmp_path))
    assert cp2["ok"] is True and cp2["paused"] is False

    sc = json.loads(studio_api("POST", "/api/chrome/shortcut", json.dumps({"desktop_dir": str(tmp_path / "desk")}), workdir=tmp_path))
    if cs["chrome_found"]:
        assert sc["ok"] is True and Path(sc["shortcut_path"]).exists()

    # Garante que o botão 1-clique está presente na UI oficial .ax
    ui_txt = (Path(__file__).resolve().parents[1] / "ui" / "mako_studio.ax").read_text(encoding="utf-8")
    assert "btnMakoChromeConnect" in ui_txt and "/api/chrome/connect" in ui_txt
