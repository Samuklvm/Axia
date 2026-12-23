"""API HTTP unificada para Mako Browser Study, HUD, GameSense, KnowledgeStore,
Mako Lab Cronometrado, Amplificador Criativo e Self-Upgrade (v0.7.0–v0.7.1)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

from axia_engine.gamesense_governor import get_default_governor
from mako.core.intent_amplifier import IntentAmplifier, evaluate_creative_idea
from .knowledge_store import KnowledgeStore
from .mission_runner import TimedMissionRunner, cross_verify_sources, parse_mission_command

_RUNNERS: Dict[str, TimedMissionRunner] = {}


def _get_runner(aria_dir: Optional[Path]) -> TimedMissionRunner:
    key = str(aria_dir.resolve()) if aria_dir else "default"
    if key not in _RUNNERS:
        _RUNNERS[key] = TimedMissionRunner(aria_data_dir=aria_dir, governor=get_default_governor())
    return _RUNNERS[key]


def _parse_body(corpo: str) -> Dict[str, Any]:
    try:
        d = json.loads(corpo or "{}")
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def research_api(metodo: str, rota: str, corpo: str = "", *, workdir: Optional[str] = None) -> str:
    """Roteia `/api/gamesense/*`, `/api/knowledge/*`, `/api/research/*`, `/api/lab/*`, `/api/amplifier/*`, `/api/self_upgrade/*`."""
    r = (rota or "").split("?", 1)[0].rstrip("/")
    m = (metodo or "GET").upper()
    body = _parse_body(corpo)
    gov = get_default_governor()
    aria_dir = Path(workdir) / ".aria" if workdir else None
    ks = KnowledgeStore(aria_dir)

    if r == "/api/gamesense/status":
        return json.dumps(gov.status(), ensure_ascii=False)
    if r == "/api/gamesense/evaluate" and m == "POST":
        return json.dumps(gov.evaluate_once(), ensure_ascii=False)

    # Conexão 1-clique com o Google Chrome + Extensão Mako Companion & HUD
    if r == "/api/chrome/status":
        from .chrome_launcher import chrome_status
        return json.dumps(chrome_status(workdir=workdir), ensure_ascii=False)
    if r == "/api/chrome/connect" and m == "POST":
        from .chrome_launcher import chrome_connect_one_click
        return json.dumps(
            chrome_connect_one_click(
                workdir=workdir,
                launch_if_needed=bool(body.get("launch", True)),
                start_url=str(body.get("url") or "https://www.google.com"),
            ),
            ensure_ascii=False,
        )
    if r == "/api/chrome/pause" and m == "POST":
        from .chrome_launcher import chrome_toggle_pause
        p = body.get("paused")
        return json.dumps(chrome_toggle_pause(workdir=workdir, paused=None if p is None else bool(p)), ensure_ascii=False)
    if r == "/api/chrome/shortcut" and m == "POST":
        from .chrome_launcher import chrome_create_desktop_shortcut
        desk = Path(body["desktop_dir"]) if body.get("desktop_dir") else None
        return json.dumps(chrome_create_desktop_shortcut(workdir=workdir, desktop_dir=desk), ensure_ascii=False)

    if r == "/api/knowledge/dossiers":
        if m == "GET":
            return json.dumps({"ok": True, "dossiers": ks.list_dossiers(), "dbsp": ks.verify_dbsp_chain()}, ensure_ascii=False)
        if m == "POST":
            res = ks.save_dossier(
                title=str(body.get("title") or "Dossiê Mako"),
                topic=str(body.get("topic") or "pesquisa"),
                sources=list(body.get("sources") or []),
                findings=list(body.get("findings") or []),
                contrasting_opinions=body.get("contrasting_opinions"),
                experiments=body.get("experiments"),
                summary=str(body.get("summary") or ""),
            )
            return json.dumps(res, ensure_ascii=False)

    if r == "/api/knowledge/playbooks":
        if m == "GET":
            return json.dumps({"ok": True, "playbooks": ks.list_playbooks(), "rules": ks.load_excelencia_rules()}, ensure_ascii=False)
        if m == "POST":
            res = ks.save_playbook(
                name=str(body.get("name") or "general_playbook"),
                title=str(body.get("title") or "Playbook Operacional Mako"),
                domain=str(body.get("domain") or "geral"),
                principles=list(body.get("principles") or []),
                do_rules=list(body.get("do_rules") or []),
                dont_rules=list(body.get("dont_rules") or []),
                source_dossier_id=str(body.get("source_dossier_id") or ""),
                proposed_excelencia_rules=body.get("proposed_excelencia_rules"),
            )
            return json.dumps(res, ensure_ascii=False)

    if r == "/api/knowledge/query":
        q = str(body.get("query") or body.get("q") or "")
        lim = int(body.get("limit") or 5)
        return json.dumps({"ok": True, "query": q, "results": ks.query(q, limit=lim)}, ensure_ascii=False)

    if r == "/api/knowledge/document":
        key = str(body.get("key") or "")
        doc = ks.get_document(key)
        if doc is None:
            return json.dumps({"ok": False, "erro": f"documento não encontrado: {key}"}, ensure_ascii=False)
        return json.dumps({"ok": True, "document": doc}, ensure_ascii=False)

    if r == "/api/knowledge/artifact" and m == "POST":
        res = ks.write_research_artifact(
            mission_id=str(body.get("mission_id") or "general"),
            filename=str(body.get("filename") or "artifact.md"),
            content=str(body.get("content") or ""),
            summary=str(body.get("summary") or ""),
            source_refs=list(body.get("source_refs") or []),
        )
        return json.dumps(res, ensure_ascii=False)

    if r == "/api/knowledge/rules":
        if m == "GET":
            return json.dumps({"ok": True, "rules": ks.load_excelencia_rules()}, ensure_ascii=False)
        if m == "POST":
            try:
                return json.dumps(ks.add_excelencia_rule(body), ensure_ascii=False)
            except Exception as exc:
                return json.dumps({"ok": False, "erro": str(exc)}, ensure_ascii=False)

    # v0.7.1 — Mako Lab Cronometrado
    runner = _get_runner(aria_dir)
    if r == "/api/lab/parse" and m == "POST":
        return json.dumps({"ok": True, **parse_mission_command(str(body.get("command") or ""))}, ensure_ascii=False)
    if r == "/api/lab/status":
        return json.dumps(runner.status(), ensure_ascii=False)
    if r == "/api/lab/start" and m == "POST":
        cmd = str(body.get("command") or "Estude por 1 hora melhorias editoriais")
        override = body.get("override_duration_s")
        res = runner.run_mission(
            cmd,
            override_duration_s=float(override) if override is not None else None,
            extension_wait_s=float(body.get("extension_wait_s", 0.2)),
            simulate_hot_lead=bool(body.get("simulate_hot_lead", True)),
        )
        return json.dumps(res, ensure_ascii=False)
    if r == "/api/lab/extend" and m == "POST":
        return json.dumps(runner.submit_extension_choice(str(body.get("choice") or "close")), ensure_ascii=False)
    if r == "/api/lab/journal":
        mid = str(body.get("mission_id") or "")
        q = str(body.get("query") or "")
        return json.dumps({"ok": True, "entries": runner.search_journal(mid, q)}, ensure_ascii=False)
    if r == "/api/lab/verify_sources" and m == "POST":
        return json.dumps({"ok": True, **cross_verify_sources(list(body.get("sources") or []))}, ensure_ascii=False)

    # v0.7.1 — Amplificador de Intenção & Filtro Pragmático
    if r == "/api/amplifier/expand" and m == "POST":
        amp = IntentAmplifier(knowledge_store=ks)
        res = amp.amplify(
            str(body.get("prompt") or ""),
            domain=body.get("domain"),
            candidate_ideas=body.get("candidate_ideas"),
        )
        return json.dumps(res, ensure_ascii=False)
    if r == "/api/amplifier/evaluate" and m == "POST":
        ev = evaluate_creative_idea(body.get("idea") or body)
        return json.dumps({"ok": True, **ev.to_dict()}, ensure_ascii=False)

    # v0.7.1 — Self-Upgrade status
    if r == "/api/self_upgrade/status":
        return json.dumps({
            "ok": True,
            "brand": "Mako Studio",
            "modes": ["preview_pr", "direct_release"],
            "dual_gate": ["code_gate", "eyes_gate_visual"],
            "chronoboot_rollback": True,
        }, ensure_ascii=False)

    if r == "/api/research/status":
        return json.dumps({
            "ok": True,
            "brand": "Mako Studio",
            "gamesense": gov.status(),
            "lab": runner.status(),
            "dossiers_count": len(ks.list_dossiers()),
            "playbooks_count": len(ks.list_playbooks()),
            "excelencia_rules_count": len(ks.load_excelencia_rules()),
            "dbsp_chain": ks.verify_dbsp_chain(),
        }, ensure_ascii=False)

    return ""
