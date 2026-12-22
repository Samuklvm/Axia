"""API HTTP unificada para Mako Browser Study, HUD, GameSense e KnowledgeStore (v0.7.0)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

from axia_engine.gamesense_governor import get_default_governor
from .knowledge_store import KnowledgeStore


def _parse_body(corpo: str) -> Dict[str, Any]:
    try:
        d = json.loads(corpo or "{}")
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def research_api(metodo: str, rota: str, corpo: str = "", *, workdir: Optional[str] = None) -> str:
    """Roteia `/api/gamesense/*`, `/api/knowledge/*` e `/api/research/*`."""
    r = (rota or "").split("?", 1)[0].rstrip("/")
    m = (metodo or "GET").upper()
    body = _parse_body(corpo)
    gov = get_default_governor()
    ks = KnowledgeStore(Path(workdir) / ".aria" if workdir else None)

    if r == "/api/gamesense/status":
        return json.dumps(gov.status(), ensure_ascii=False)
    if r == "/api/gamesense/evaluate" and m == "POST":
        return json.dumps(gov.evaluate_once(), ensure_ascii=False)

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

    if r == "/api/knowledge/rules":
        if m == "GET":
            return json.dumps({"ok": True, "rules": ks.load_excelencia_rules()}, ensure_ascii=False)
        if m == "POST":
            try:
                return json.dumps(ks.add_excelencia_rule(body), ensure_ascii=False)
            except Exception as exc:
                return json.dumps({"ok": False, "erro": str(exc)}, ensure_ascii=False)

    if r == "/api/research/status":
        return json.dumps({
            "ok": True,
            "brand": "Mako Studio",
            "gamesense": gov.status(),
            "dossiers_count": len(ks.list_dossiers()),
            "playbooks_count": len(ks.list_playbooks()),
            "excelencia_rules_count": len(ks.load_excelencia_rules()),
            "dbsp_chain": ks.verify_dbsp_chain(),
        }, ensure_ascii=False)

    return ""
