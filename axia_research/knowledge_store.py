"""Memória Procedimental Persistente (v0.7.0 — MAKO_DATA_DIR/knowledge/).

- `dossiers/`: cadernos completos de cada missão com fontes quarentenadas
  (`untrusted @ io.web`), opiniões contrastantes de fóruns, análises técnicas e
  achados verificados.
- `playbooks/`: guias operacionais destilados automaticamente (ex.:
  `ui_design_system.md`, `compression_research.md`, `python_systems_playbook.md`)
  consultados em tarefas futuras.
- Indexação real em `Verbatim-Δ` (blocos BLAKE3) + `DBSP` (log append-only
  persistido com integridade BLAKE3 em `knowledge/dbsp_knowledge.jsonl`).
- Propostas verificáveis de novas regras para `@excelencia` persistidas em
  `knowledge/excelencia_rules.json`.
"""
from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import blake3

from axia_engine.excelencia_audit import PlaybookRule, validate_playbook_rule


def _slugify(text: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9_-]+", "_", (text or "").strip().lower()).strip("_")
    return s[:64] or "untitled"


def _resolve_mako_data_dir(mako_data_dir: Optional[Path] = None) -> Path:
    if mako_data_dir is not None:
        return Path(mako_data_dir)
    env = os.environ.get("MAKO_DATA_DIR", "").strip()
    if env:
        return Path(env)
    return Path.cwd() / ".mako"


class KnowledgeStore:
    """Armazena Dossiês, Playbooks, índice Verbatim-Δ/DBSP e regras @excelencia."""

    def __init__(self, mako_data_dir: Optional[Path] = None) -> None:
        self.mako_data_dir = _resolve_mako_data_dir(mako_data_dir)
        self.root = self.mako_data_dir / "knowledge"
        self.dossiers_dir = self.root / "dossiers"
        self.playbooks_dir = self.root / "playbooks"
        self.artifacts_dir = self.root / "artifacts"
        self.dbsp_log_path = self.root / "dbsp_knowledge.jsonl"
        self.verbatim_path = self.root / "verbatim_knowledge.jsonl"
        self.rules_path = self.root / "excelencia_rules.json"
        self.dossiers_dir.mkdir(parents=True, exist_ok=True)
        self.playbooks_dir.mkdir(parents=True, exist_ok=True)
        self.artifacts_dir.mkdir(parents=True, exist_ok=True)

    def _append_dbsp_and_verbatim(
        self,
        *,
        key: str,
        kind: str,
        title: str,
        summary: str,
        content_md: str,
        trust: str = "trusted",
        source_refs: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        content_hash = blake3.blake3(content_md.encode("utf-8")).hexdigest()
        # Bloco Verbatim-Δ literal (preserva texto exato com âncora BLAKE3)
        vb_rec = {
            "schema": "verbatim_delta_v1",
            "key": key,
            "kind": kind,
            "title": title,
            "trust": trust,
            "blake3": content_hash,
            "bytes": len(content_md.encode("utf-8")),
            "sources": list(source_refs or []),
            "ts": ts,
            "content": content_md,
        }
        with self.verbatim_path.open("a", encoding="utf-8") as vf:
            vf.write(json.dumps(vb_rec, ensure_ascii=False) + "\n")

        # Delta DBSP encadeado por prev_hash BLAKE3
        prev_hash = "0" * 64
        if self.dbsp_log_path.exists():
            lines = [ln for ln in self.dbsp_log_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
            if lines:
                try:
                    prev_hash = str(json.loads(lines[-1]).get("state_hash", prev_hash))
                except Exception:
                    pass
        payload_for_hash = f"{prev_hash}|{key}|{kind}|{content_hash}|{ts}"
        state_hash = blake3.blake3(payload_for_hash.encode("utf-8")).hexdigest()
        dbsp_op = {
            "schema": "dbsp_knowledge_op_v1",
            "op": "upsert",
            "key": key,
            "kind": kind,
            "title": title,
            "summary": summary,
            "trust": trust,
            "content_blake3": content_hash,
            "prev_hash": prev_hash,
            "state_hash": state_hash,
            "ts": ts,
        }
        with self.dbsp_log_path.open("a", encoding="utf-8") as df:
            df.write(json.dumps(dbsp_op, ensure_ascii=False) + "\n")
        return {"verbatim_blake3": content_hash, "dbsp_state_hash": state_hash}

    def verify_dbsp_chain(self) -> Dict[str, Any]:
        """Verifica integridade criptográfica BLAKE3 da cadeia DBSP de conhecimento."""
        if not self.dbsp_log_path.exists():
            return {"ok": True, "ops": 0, "head_hash": "0" * 64}
        prev = "0" * 64
        ops = 0
        for line in self.dbsp_log_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            expected = blake3.blake3(
                f"{prev}|{rec['key']}|{rec['kind']}|{rec['content_blake3']}|{rec['ts']}".encode("utf-8")
            ).hexdigest()
            if rec.get("prev_hash") != prev or rec.get("state_hash") != expected:
                return {"ok": False, "ops": ops, "corrupted_at": ops}
            prev = expected
            ops += 1
        return {"ok": True, "ops": ops, "head_hash": prev}

    def save_dossier(
        self,
        *,
        title: str,
        topic: str,
        sources: List[Dict[str, Any]],
        findings: List[str],
        contrasting_opinions: Optional[List[Dict[str, str]]] = None,
        experiments: Optional[List[Dict[str, Any]]] = None,
        summary: str = "",
    ) -> Dict[str, Any]:
        """Salva um Dossiê estruturado em `knowledge/dossiers/` e indexa em Verbatim-Δ + DBSP."""
        slug = _slugify(topic or title)
        stamp = time.strftime("%Y%m%d_%H%M%S", time.gmtime())
        base = f"{slug}_{stamp}"
        md_path = self.dossiers_dir / f"{base}.md"
        meta_path = self.dossiers_dir / f"{base}.json"

        lines = [
            f"# Dossiê — {title}",
            "",
            f"- **Tópico:** {topic}",
            f"- **Gerado em:** {time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime())}",
            f"- **Fontes coletadas:** {len(sources)} (quarentena `untrusted @ io.web`)",
            "",
        ]
        if summary:
            lines.extend(["## Síntese Executiva", "", summary.strip(), ""])
        lines.extend(["## Achados Verificados", ""])
        for f in findings:
            lines.append(f"- {f}")
        lines.append("")
        if contrasting_opinions:
            lines.extend(["## Opiniões Contrastantes (Fóruns & Discussões)", ""])
            for op in contrasting_opinions:
                side = op.get("stance") or op.get("source") or "Perspectiva"
                text = op.get("summary") or op.get("text") or ""
                lines.append(f"- **{side}:** {text}")
            lines.append("")
        if experiments:
            lines.extend(["## Micro-Experimentos em Sandbox", ""])
            for ex in experiments:
                status = "PASS" if ex.get("ok") else "FAIL (registrado honestamente)"
                lines.append(f"- **{ex.get('name', 'exp')}** [{status}]: {ex.get('summary', '')}")
            lines.append("")
        lines.extend(["## Fontes", ""])
        src_urls: List[str] = []
        for s in sources:
            u = str(s.get("url") or "")
            t = str(s.get("title") or u)
            tag = str(s.get("taint_tag") or "untrusted @ io.web")
            src_urls.append(u)
            lines.append(f"- [{t}]({u}) — `{tag}`")
        content_md = "\n".join(lines).strip() + "\n"
        md_path.write_text(content_md, encoding="utf-8")

        idx = self._append_dbsp_and_verbatim(
            key=f"dossier:{base}",
            kind="dossier",
            title=title,
            summary=summary or (findings[0] if findings else title),
            content_md=content_md,
            trust="trusted",
            source_refs=src_urls,
        )
        meta = {
            "id": base,
            "title": title,
            "topic": topic,
            "md_path": str(md_path),
            "sources_count": len(sources),
            "findings_count": len(findings),
            "experiments_count": len(experiments or []),
            "verbatim_blake3": idx["verbatim_blake3"],
            "dbsp_state_hash": idx["dbsp_state_hash"],
        }
        meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
        return {"ok": True, **meta}

    def save_playbook(
        self,
        *,
        name: str,
        title: str,
        domain: str,
        principles: List[str],
        do_rules: List[str],
        dont_rules: List[str],
        source_dossier_id: str = "",
        proposed_excelencia_rules: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Destila ou atualiza um Playbook em `knowledge/playbooks/<name>.md` + DBSP + regras `@excelencia`."""
        fname = _slugify(name)
        if not fname.endswith(".md"):
            md_path = self.playbooks_dir / f"{fname}.md"
        else:
            md_path = self.playbooks_dir / fname

        lines = [
            f"# Playbook — {title}",
            "",
            f"- **Domínio:** `{domain}`",
            f"- **Atualizado em:** {time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime())}",
        ]
        if source_dossier_id:
            lines.append(f"- **Dossiê de origem:** `{source_dossier_id}`")
        lines.extend(["", "## Princípios Operacionais", ""])
        for p in principles:
            lines.append(f"- {p}")
        lines.extend(["", "## Fazer (Padrão Ouro)", ""])
        for d in do_rules:
            lines.append(f"- {d}")
        lines.extend(["", "## Evitar (Anti-Padrões)", ""])
        for a in dont_rules:
            lines.append(f"- {a}")
        content_md = "\n".join(lines).strip() + "\n"
        md_path.write_text(content_md, encoding="utf-8")

        idx = self._append_dbsp_and_verbatim(
            key=f"playbook:{fname}",
            kind="playbook",
            title=title,
            summary="; ".join(principles[:3])[:380],
            content_md=content_md,
            trust="trusted",
            source_refs=[source_dossier_id] if source_dossier_id else [],
        )

        added_rules: List[str] = []
        for raw_rule in (proposed_excelencia_rules or []):
            r_dict = dict(raw_rule)
            r_dict.setdefault("playbook", fname)
            res = self.add_excelencia_rule(r_dict)
            if res.get("ok"):
                added_rules.append(str(res["rule"]["rule_id"]))

        return {
            "ok": True,
            "name": fname,
            "title": title,
            "domain": domain,
            "md_path": str(md_path),
            "verbatim_blake3": idx["verbatim_blake3"],
            "dbsp_state_hash": idx["dbsp_state_hash"],
            "excelencia_rules_added": added_rules,
        }

    def add_excelencia_rule(self, rule: Dict[str, Any]) -> Dict[str, Any]:
        """Valida e persiste uma regra verificável proposta por um Playbook para `@excelencia`."""
        validated: PlaybookRule = validate_playbook_rule(rule)
        current = self.load_excelencia_rules()
        by_id = {r["rule_id"]: r for r in current}
        by_id[validated.rule_id] = validated.to_dict()
        ordered = list(by_id.values())
        self.rules_path.write_text(json.dumps(ordered, indent=2, ensure_ascii=False), encoding="utf-8")
        return {"ok": True, "rule": validated.to_dict(), "total_rules": len(ordered)}

    def load_excelencia_rules(self) -> List[Dict[str, Any]]:
        if not self.rules_path.exists():
            return []
        try:
            data = json.loads(self.rules_path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except Exception:
            return []

    def list_dossiers(self) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for p in sorted(self.dossiers_dir.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
            try:
                out.append(json.loads(p.read_text(encoding="utf-8")))
            except Exception:
                continue
        return out

    def list_playbooks(self) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for p in sorted(self.playbooks_dir.glob("*.md"), key=lambda x: x.stat().st_mtime, reverse=True):
            txt = p.read_text(encoding="utf-8")
            first_line = txt.splitlines()[0].lstrip("# ").strip() if txt else p.stem
            out.append({
                "name": p.stem,
                "title": first_line,
                "md_path": str(p),
                "bytes": len(txt.encode("utf-8")),
                "preview": txt[:320],
            })
        return out

    def get_document(self, key: str) -> Optional[Dict[str, Any]]:
        """Recupera um documento completo (sem truncamento) indexado no Verbatim-Δ."""
        if not key or not self.verbatim_path.exists():
            return None
        latest: Optional[Dict[str, Any]] = None
        for line in self.verbatim_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
                if str(rec.get("key", "")) == str(key):
                    latest = rec
            except Exception:
                continue
        return latest

    def write_research_artifact(
        self,
        mission_id: str,
        filename: str,
        content: str,
        *,
        summary: str = "",
        source_refs: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Cria arquivo de pesquisa de tamanho ilimitado (sem corte artificial) ancorado em BLAKE3."""
        safe_mid = _slugify(mission_id or "general")
        safe_name = Path(str(filename or "artifact.md")).name
        safe_name = re.sub(r"[^a-zA-Z0-9._-]+", "_", safe_name).strip("._") or "artifact.md"
        mdir = self.artifacts_dir / safe_mid
        mdir.mkdir(parents=True, exist_ok=True)
        out_path = mdir / safe_name
        full_text = str(content or "")
        out_path.write_text(full_text, encoding="utf-8")
        idx = self._append_dbsp_and_verbatim(
            key=f"artifact:{safe_mid}/{safe_name}",
            kind="artifact",
            title=safe_name,
            summary=summary or f"Artefato de pesquisa ({len(full_text)} chars)",
            content_md=full_text,
            trust="trusted",
            source_refs=source_refs,
        )
        return {
            "ok": True,
            "mission_id": safe_mid,
            "filename": safe_name,
            "path": str(out_path),
            "bytes": len(full_text.encode("utf-8")),
            "chars": len(full_text),
            "verbatim_blake3": idx["verbatim_blake3"],
            "dbsp_state_hash": idx["dbsp_state_hash"],
        }

    def query(self, query_text: str, *, limit: int = 5) -> List[Dict[str, Any]]:
        """Consulta playbooks, dossiês e artefatos no Verbatim-Δ com ranqueamento ponderado por campo."""
        raw_q = (query_text or "").strip().lower()
        tokens = [t for t in re.findall(r"[a-zA-Z0-9_À-ÿ]{2,}", raw_q)]
        if not self.verbatim_path.exists():
            return []
        latest_by_key: Dict[str, Dict[str, Any]] = {}
        for line in self.verbatim_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
                latest_by_key[str(rec.get("key", ""))] = rec
            except Exception:
                continue
        scored: List[tuple[int, Dict[str, Any]]] = []
        for rec in latest_by_key.values():
            title_l = str(rec.get("title", "")).lower()
            key_l = str(rec.get("key", "")).lower()
            content_s = str(rec.get("content", ""))
            content_l = content_s.lower()
            if not tokens:
                score = 1
            else:
                score = 0
                if raw_q and (raw_q in title_l or raw_q in content_l):
                    score += 5
                for tok in tokens:
                    score += 4 * title_l.count(tok) + 3 * key_l.count(tok) + min(20, content_l.count(tok))
            if score > 0:
                scored.append((score, {
                    "key": rec["key"],
                    "kind": rec["kind"],
                    "title": rec["title"],
                    "blake3": rec["blake3"],
                    "score": score,
                    "full_chars": len(content_s),
                    "snippet": content_s[:1200],
                }))
        scored.sort(key=lambda x: (-x[0], x[1]["key"]))
        return [item for _, item in scored[: max(1, int(limit))]]
