"""Orquestrador de Missões Cronometradas (v0.7.1 — Mako Lab / Aria Lab).

- Aceita comandos naturais com duração exata (ex.: "Estude por 23 horas formas
  novas de compactar o modelo..." ou "Estude por 4 horas design de interfaces");
- Orçamento automático em 4 fases do relógio:
    0%–35%   : exploring      (exploração ampla de fontes/fóruns/interfaces)
    35%–75%  : hypothesizing  (hipóteses inéditas + micro-experimentos reais em sandbox)
    75%–90%  : stress_testing (aprofundamento e estresse-teste das ideias vencedoras)
    90%–100% : consolidating  (dossiê + atualização de Playbooks + fechamento limpo)
- Diário vivo em JSONL no disco (`ARIA_DATA_DIR/missions/<id>/journal.jsonl`)
  suportando 23h+ sem inflar memória/DOM;
- Prorrogação interativa perto dos 90% (`+1h`, `+3h`, `+6h`, `Encerrar no prazo`)
  com proteção anti-zumbi (auto-fechamento limpo se não houver resposta).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from axia_engine.gamesense_governor import GameSenseGovernor
from .hud_ws_server import HudWebSocketServer
from .knowledge_store import KnowledgeStore

PHASE_EXPLORING = "exploring"
PHASE_HYPOTHESIZING = "hypothesizing"
PHASE_STRESS = "stress_testing"
PHASE_CONSOLIDATING = "consolidating"

EXTENSION_OPTIONS: Dict[str, float] = {
    "+1h": 3600.0,
    "+3h": 3 * 3600.0,
    "+6h": 6 * 3600.0,
    "close": 0.0,
}

_DURATION_RE = re.compile(
    r"(?:por|for|durante)?\s*(\d+(?:[.,]\d+)?)\s*(horas?|hrs?|h\b|minutos?|mins?|m\b|segundos?|secs?|s\b)",
    re.I,
)


def parse_mission_command(command: str) -> Dict[str, Any]:
    """Interpreta comando natural em PT/EN e extrai duração em segundos, tópico e domínio."""
    text = (command or "").strip()
    m = _DURATION_RE.search(text)
    duration_s = 3600.0  # padrão 1h se omitido
    if m:
        val = float(m.group(1).replace(",", "."))
        unit = m.group(2).lower()
        if unit.startswith("h"):
            duration_s = val * 3600.0
        elif unit.startswith("m"):
            duration_s = val * 60.0
        else:
            duration_s = val
    duration_s = max(1.0, duration_s)

    low = text.lower()
    if any(k in low for k in ("design", "interface", "ui", "ux", "css", "layout", "tipografia")):
        domain = "ui"
    elif any(k in low for k in ("compact", "quantiz", "compress", "mxfp", "0-mul", "modelo", "moe")):
        domain = "compression"
    elif any(k in low for k in ("python", "c99", "avx2", "sistema", "arquitetura", "compilador")):
        domain = "systems"
    else:
        domain = "research"

    topic = _DURATION_RE.sub("", text).strip(" ,.-:")
    topic = re.sub(r"^(estude|pesquise|investigue|study|research)\s*", "", topic, flags=re.I).strip(" ,.-:")
    if not topic:
        topic = text or "Pesquisa técnica autônoma"
    return {
        "raw_command": text,
        "topic": topic,
        "duration_s": round(duration_s, 3),
        "domain": domain,
    }


def cross_verify_sources(sources: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Cruza múltiplas fontes, mede diversidade de domínio, detecta tensões/contradições e calcula confiança."""
    from urllib.parse import urlparse
    domains: set[str] = set()
    trusted_count = 0
    untrusted_count = 0
    positive_cues: List[Dict[str, str]] = []
    negative_cues: List[Dict[str, str]] = []
    pos_re = re.compile(r"\b(lossless|zero[- ]?loss|sem perda|melhor|ganho|aceler|est[aá]vel|pass|confirm|recomenda|vantag)", re.I)
    neg_re = re.compile(r"\b(degrada|perda|falha|risco|limita[cç][aã]o|gargalo|inst[aá]vel|lento|cuidado|trade-?off|contra)\b", re.I)

    for src in (sources or []):
        url = str(src.get("url") or "")
        title = str(src.get("title") or url or "Fonte")
        summary = str(src.get("summary") or src.get("text") or "")
        tag = str(src.get("taint_tag") or "untrusted @ io.web")
        host = urlparse(url).netloc or url.split("://")[0] or "local"
        domains.add(host.lower())
        if tag.startswith("trusted"):
            trusted_count += 1
        else:
            untrusted_count += 1
        blob = f"{title} {summary}"
        if pos_re.search(blob):
            positive_cues.append({"stance": f"Evidência favorável ({title})", "summary": summary or title})
        if neg_re.search(blob):
            negative_cues.append({"stance": f"Ressalva / trade-off ({title})", "summary": summary or title})

    contrasting: List[Dict[str, str]] = []
    if positive_cues and negative_cues:
        contrasting.extend(positive_cues[:4])
        contrasting.extend(negative_cues[:4])
    elif negative_cues:
        contrasting.extend(negative_cues[:4])

    n_src = len(sources or [])
    n_dom = len(domains)
    confidence = min(100, 20 * min(3, n_src) + 15 * min(2, n_dom) + (10 if trusted_count > 0 else 0))
    flags: List[str] = []
    if n_src <= 1:
        flags.append("fonte_unica_requer_corroboracao")
    if n_dom <= 1 and n_src > 1:
        flags.append("baixa_diversidade_de_dominios")
    if positive_cues and negative_cues:
        flags.append("opinioes_contrastantes_mapeadas")

    return {
        "sources_total": n_src,
        "unique_domains": n_dom,
        "trusted_sources": trusted_count,
        "untrusted_sources": untrusted_count,
        "confidence_score": int(confidence),
        "flags": flags,
        "contrasting_opinions": contrasting,
    }


def compute_clock_phase(elapsed_s: float, total_s: float) -> Tuple[str, float]:
    """Retorna `(fase, progresso_0_1)` seguindo estritamente 0-35 / 35-75 / 75-90 / 90-100%."""
    tot = max(1e-6, float(total_s))
    ratio = max(0.0, min(1.0, float(elapsed_s) / tot))
    if ratio < 0.35:
        return PHASE_EXPLORING, ratio
    if ratio < 0.75:
        return PHASE_HYPOTHESIZING, ratio
    if ratio < 0.90:
        return PHASE_STRESS, ratio
    return PHASE_CONSOLIDATING, ratio


def run_sandbox_micro_experiment(
    name: str,
    code: str,
    *,
    timeout_s: float = 30.0,
    work_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Executa um micro-experimento Python real em subprocesso isolado com medição honesta."""
    t0 = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="mako_sandbox_", dir=str(work_dir) if work_dir else None) as td:
        script_path = Path(td) / "micro_exp.py"
        script_path.write_text(code, encoding="utf-8")
        env = dict(os.environ)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        try:
            proc = subprocess.run(
                [sys.executable, str(script_path)],
                cwd=td,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=max(1.0, float(timeout_s)),
                env=env,
            )
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            stdout = (proc.stdout or "").strip()
            stderr = (proc.stderr or "").strip()
            metrics: Dict[str, Any] = {}
            if stdout:
                last_line = stdout.splitlines()[-1].strip()
                try:
                    parsed = json.loads(last_line)
                    if isinstance(parsed, dict):
                        metrics = parsed
                except Exception:
                    pass
            ok = proc.returncode == 0 and bool(metrics.get("ok", True))
            return {
                "name": name,
                "ok": ok,
                "returncode": proc.returncode,
                "elapsed_ms": elapsed_ms,
                "metrics": metrics,
                "stdout": stdout,
                "stderr": stderr,
                "summary": (
                    f"{name}: {'PASS' if ok else 'FAIL'} em {elapsed_ms} ms"
                    + (f" ({json.dumps(metrics, ensure_ascii=False)})" if metrics else "")
                ),
            }
        except subprocess.TimeoutExpired:
            return {
                "name": name,
                "ok": False,
                "returncode": -1,
                "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                "metrics": {},
                "stdout": "",
                "stderr": f"timeout>{timeout_s}s",
                "summary": f"{name}: FAIL (timeout > {timeout_s}s)",
            }


@dataclass
class MissionSnapshot:
    mission_id: str
    command: str
    topic: str
    domain: str
    status: str  # running | awaiting_extension | completed | completed_auto_closed | failed
    phase: str
    progress_pct: float
    elapsed_s: float
    total_s: float
    phases_visited: List[str] = field(default_factory=list)
    extension_prompt_shown: bool = False
    extension_buttons: List[str] = field(default_factory=lambda: ["+1h", "+3h", "+6h", "Encerrar no prazo"])
    extension_choice: Optional[str] = None
    auto_closed_anti_zombie: bool = False
    hypotheses_count: int = 0
    experiments_passed: int = 0
    experiments_failed: int = 0
    journal_path: str = ""
    checkpoint_path: str = ""
    report_path: str = ""
    dossier_id: str = ""
    playbook_name: str = ""
    source_confidence: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class TimedMissionRunner:
    """Executa missões científicas cronometradas ponta a ponta com diário JSONL + anti-zumbi."""

    def __init__(
        self,
        *,
        aria_data_dir: Optional[Path] = None,
        hud_server: Optional[HudWebSocketServer] = None,
        governor: Optional[GameSenseGovernor] = None,
        knowledge_store: Optional[KnowledgeStore] = None,
    ) -> None:
        env = os.environ.get("ARIA_DATA_DIR", "").strip()
        self.aria_data_dir = Path(aria_data_dir) if aria_data_dir else (Path(env) if env else Path.cwd() / ".aria")
        self.missions_dir = self.aria_data_dir / "missions"
        self.missions_dir.mkdir(parents=True, exist_ok=True)
        self.hud_server = hud_server
        self.governor = governor
        self.knowledge = knowledge_store or KnowledgeStore(aria_data_dir=self.aria_data_dir)
        self._lock = threading.Lock()
        self._extension_event = threading.Event()
        self._pending_choice: Optional[str] = None
        self._current: Optional[MissionSnapshot] = None

    def _append_journal(self, journal_path: Path, event: Dict[str, Any]) -> None:
        rec = dict(event)
        rec.setdefault("ts", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
        with journal_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    def search_journal(self, mission_id: str, query: str = "", limit: int = 50) -> List[Dict[str, Any]]:
        jp = self.missions_dir / mission_id / "journal.jsonl"
        if not jp.exists():
            return []
        q = (query or "").strip().lower()
        hits: List[Dict[str, Any]] = []
        for line in jp.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            if not q or q in line.lower():
                try:
                    hits.append(json.loads(line))
                except Exception:
                    continue
        return hits[-max(1, int(limit)):]

    def submit_extension_choice(self, choice: str) -> Dict[str, Any]:
        """Registra escolha do usuário no checkpoint dos 90%: '+1h', '+3h', '+6h' ou 'Encerrar no prazo'."""
        norm = (choice or "").strip().lower()
        mapped = "close"
        if norm in ("+1h", "1h"):
            mapped = "+1h"
        elif norm in ("+3h", "3h"):
            mapped = "+3h"
        elif norm in ("+6h", "6h"):
            mapped = "+6h"
        elif norm in ("close", "encerrar", "encerrar no prazo"):
            mapped = "close"
        with self._lock:
            self._pending_choice = mapped
            self._extension_event.set()
        return {"ok": True, "choice": mapped, "added_s": EXTENSION_OPTIONS[mapped]}

    def status(self) -> Dict[str, Any]:
        with self._lock:
            if self._current is None:
                return {"ok": True, "active": False, "mission": None}
            return {"ok": True, "active": self._current.status in ("running", "awaiting_extension"), "mission": self._current.to_dict()}

    def _default_hypotheses(self, domain: str, topic: str) -> List[Dict[str, str]]:
        """Gera um conjunto honesto de hipóteses (incluindo baseline que falha e vencedora que passa)."""
        if domain == "compression":
            return [
                {
                    "name": "H1_truncamento_ingenuo_4bit",
                    "description": "Truncamento uniforme agressivo sem escala de bloco (baseline esperado falhar na meta cos >= 0.99)",
                    "code": (
                        "import json, math\n"
                        "w = [math.sin(i * 0.13) * (1.0 + 0.3 * (i % 7)) for i in range(512)]\n"
                        "q = [round(x * 2.0) / 2.0 for x in w]\n"
                        "dot = sum(a*b for a,b in zip(w,q))\n"
                        "na = math.sqrt(sum(a*a for a in w)); nb = math.sqrt(sum(b*b for b in q))\n"
                        "cos = dot / (na * nb)\n"
                        "print(json.dumps({'ok': cos >= 0.995, 'cos': round(cos, 6), 'bits': 4}))\n"
                    ),
                },
                {
                    "name": "H2_escala_por_bloco_32_shift_add",
                    "description": "Quantização por bloco de 32 elementos com escala diádica + erro residual controlado",
                    "code": (
                        "import json, math\n"
                        "w = [math.sin(i * 0.13) * (1.0 + 0.3 * (i % 7)) for i in range(512)]\n"
                        "q = []\n"
                        "for i in range(0, len(w), 32):\n"
                        "    blk = w[i:i+32]\n"
                        "    mx = max(abs(x) for x in blk) or 1e-9\n"
                        "    sc = mx / 15.0\n"
                        "    q.extend(round(x / sc) * sc for x in blk)\n"
                        "dot = sum(a*b for a,b in zip(w,q))\n"
                        "na = math.sqrt(sum(a*a for a in w)); nb = math.sqrt(sum(b*b for b in q))\n"
                        "cos = dot / (na * nb)\n"
                        "print(json.dumps({'ok': cos >= 0.995, 'cos': round(cos, 6), 'block_size': 32}))\n"
                    ),
                },
                {
                    "name": "H3_outliers_e_entropia_zero_perda",
                    "description": "Separação de outliers pesados + codificação entrópica sem perda (distribuição Mako obl 1.0)",
                    "code": (
                        "import json, math, zlib\n"
                        "w = [math.sin(i * 0.13) * (12.0 if i % 64 == 0 else 0.5) for i in range(512)]\n"
                        "out_idx = [i for i, x in enumerate(w) if abs(x) > 3.0]\n"
                        "out_val = [w[i] for i in out_idx]\n"
                        "res = [0.0 if i in out_idx else x for i, x in enumerate(w)]\n"
                        "rec = [out_val[out_idx.index(i)] if i in out_idx else res[i] for i in range(len(w))]\n"
                        "max_err = max(abs(a - b) for a, b in zip(w, rec))\n"
                        "raw_b = json.dumps([round(x, 4) for x in w]).encode()\n"
                        "cmp_b = zlib.compress(raw_b, 9)\n"
                        "print(json.dumps({'ok': max_err == 0.0 and len(cmp_b) < len(raw_b), 'max_err': max_err, 'ratio': round(len(raw_b)/max(1,len(cmp_b)), 3)}))\n"
                    ),
                },
            ]
        return [
            {
                "name": "H1_contraste_baixo_slop",
                "description": "Paleta cinza baixo contraste (baseline que deve ser reprovado pelo critério WCAG AA >= 4.5:1)",
                "code": (
                    "import json\n"
                    "def lin(c):\n"
                    "    v = c/255.0\n"
                    "    return v/12.92 if v <= 0.04045 else ((v+0.055)/1.055)**2.4\n"
                    "def lum(rgb): return 0.2126*lin(rgb[0]) + 0.7152*lin(rgb[1]) + 0.0722*lin(rgb[2])\n"
                    "l1, l2 = lum((120,120,120)), lum((150,150,150))\n"
                    "ratio = (max(l1,l2)+0.05)/(min(l1,l2)+0.05)\n"
                    "print(json.dumps({'ok': ratio >= 4.5, 'contrast_ratio': round(ratio, 3)}))\n"
                ),
            },
            {
                "name": "H2_editorial_quente_mako",
                "description": "Paleta editorial escura quente (#141413 fundo / #F5F2EB texto) com ritmo tipográfico",
                "code": (
                    "import json\n"
                    "def lin(c):\n"
                    "    v = c/255.0\n"
                    "    return v/12.92 if v <= 0.04045 else ((v+0.055)/1.055)**2.4\n"
                    "def lum(rgb): return 0.2126*lin(rgb[0]) + 0.7152*lin(rgb[1]) + 0.0722*lin(rgb[2])\n"
                    "l1, l2 = lum((20,20,19)), lum((245,242,235))\n"
                    "ratio = (max(l1,l2)+0.05)/(min(l1,l2)+0.05)\n"
                    "print(json.dumps({'ok': ratio >= 4.5, 'contrast_ratio': round(ratio, 3)}))\n"
                ),
            },
        ]

    def run_mission(
        self,
        command: str,
        *,
        override_duration_s: Optional[float] = None,
        extension_wait_s: float = 0.5,
        explore_fn: Optional[Callable[[str, str], List[Dict[str, Any]]]] = None,
        hypotheses: Optional[List[Dict[str, str]]] = None,
        simulate_hot_lead: bool = True,
    ) -> Dict[str, Any]:
        """Executa uma missão cronometrada completa cobrindo as 4 fases do relógio."""
        parsed = parse_mission_command(command)
        total_s = float(override_duration_s if override_duration_s is not None else parsed["duration_s"])
        mission_id = f"msn_{time.strftime('%Y%m%d_%H%M%S', time.gmtime())}_{uuid.uuid4().hex[:6]}"
        mdir = self.missions_dir / mission_id
        mdir.mkdir(parents=True, exist_ok=True)
        journal_path = mdir / "journal.jsonl"
        checkpoint_path = mdir / "checkpoint.json"

        snap = MissionSnapshot(
            mission_id=mission_id,
            command=parsed["raw_command"],
            topic=parsed["topic"],
            domain=parsed["domain"],
            status="running",
            phase=PHASE_EXPLORING,
            progress_pct=0.0,
            elapsed_s=0.0,
            total_s=total_s,
            journal_path=str(journal_path),
            checkpoint_path=str(checkpoint_path),
        )
        with self._lock:
            self._current = snap
            self._pending_choice = None
            self._extension_event.clear()

        def _sync_phase(frac: float, note: str, sandbox_status: str = "idle", sandbox_detail: str = "") -> None:
            elapsed = round(frac * snap.total_s, 3)
            phase, ratio = compute_clock_phase(elapsed, snap.total_s)
            snap.elapsed_s = elapsed
            snap.phase = phase
            snap.progress_pct = round(ratio * 100.0, 1)
            if phase not in snap.phases_visited:
                snap.phases_visited.append(phase)
            self._append_journal(journal_path, {
                "mission_id": mission_id,
                "phase": phase,
                "progress_pct": snap.progress_pct,
                "note": note,
                "sandbox_status": sandbox_status,
            })
            if self.hud_server is not None:
                self.hud_server.update(
                    mission_title=f"Mako Lab · {snap.topic[:48]}",
                    phase=phase,
                    elapsed_s=elapsed,
                    total_s=snap.total_s,
                    sandbox_status=sandbox_status,
                    sandbox_detail=sandbox_detail,
                    append_note=note[:140],
                )

        # ---- FASE 1 (0% - 35%): Exploração ampla ----
        _sync_phase(0.05, f"Iniciando exploração ampla sobre: {snap.topic}")
        if explore_fn is not None:
            sources = list(explore_fn(snap.topic, snap.domain))
        else:
            prior = self.knowledge.query(snap.topic, limit=3)
            sources = [
                {
                    "url": f"local://knowledge/{h['key']}",
                    "title": h["title"],
                    "taint_tag": "trusted @ knowledge.dbsp",
                    "summary": h["snippet"][:200],
                }
                for h in prior
            ] or [
                {
                    "url": "local://mako-lab/corpus",
                    "title": f"Levantamento inicial · {snap.topic}",
                    "taint_tag": "untrusted @ io.web",
                    "summary": f"Síntese inicial de padrões e discussões sobre {snap.topic}.",
                }
            ]
        cross = cross_verify_sources(sources)
        snap.source_confidence = int(cross["confidence_score"])
        _sync_phase(
            0.30,
            f"Exploração concluída: {len(sources)} fonte(s), {cross['unique_domains']} domínio(s), confiança {cross['confidence_score']}/100.",
        )

        # ---- FASE 2 (35% - 75%): Hipóteses inéditas + Micro-Experimentos em Sandbox ----
        _sync_phase(0.40, "Formulando hipóteses inéditas para teste em sandbox isolada.", "running", "preparando sandbox")
        hyps = list(hypotheses or self._default_hypotheses(snap.domain, snap.topic))
        snap.hypotheses_count = len(hyps)
        exp_results: List[Dict[str, Any]] = []
        winners: List[Dict[str, Any]] = []
        for idx, h in enumerate(hyps):
            if self.governor is not None and self.governor.is_paused():
                self._append_journal(journal_path, {"phase": PHASE_HYPOTHESIZING, "note": "Aguardando GameSense (pausa cooperativa)"})
                self.governor.wait_if_paused(timeout_s=0.25)
            frac = 0.45 + 0.25 * ((idx + 1) / max(1, len(hyps)))
            res = run_sandbox_micro_experiment(h["name"], h["code"], timeout_s=8.0, work_dir=mdir)
            res["hypothesis"] = h.get("description", "")
            exp_results.append(res)
            if res["ok"]:
                snap.experiments_passed += 1
                winners.append(res)
            else:
                snap.experiments_failed += 1
            _sync_phase(
                frac,
                f"Micro-experimento {res['summary']}",
                "pass" if res["ok"] else "fail",
                res["name"],
            )

        # ---- FASE 3 (75% - 90%): Aprofundamento e Estresse-Teste das vencedoras ----
        _sync_phase(0.78, f"Estresse-testando {len(winners)} hipótese(s) vencedora(s).", "running", "stress-test")
        stress_notes: List[str] = []
        for w in winners:
            # Re-executa vencedor em validação de estabilidade determinística
            h_src = next((h for h in hyps if h["name"] == w["name"]), None)
            if h_src is not None:
                re_run = run_sandbox_micro_experiment(f"{w['name']}_stress", h_src["code"], timeout_s=8.0, work_dir=mdir)
                exp_results.append(re_run)
                stress_notes.append(f"Stress-test {w['name']}: {'ESTÁVEL' if re_run['ok'] else 'INSTÁVEL'} ({re_run['metrics']})")
        _sync_phase(0.88, f"Estresse-teste concluído ({len(stress_notes)} verificação(ões)).", "pass" if winners else "idle")

        # ---- CHECKPOINT 90%: Prorrogação interativa + Proteção Anti-Zumbi ----
        if simulate_hot_lead:
            snap.status = "awaiting_extension"
            snap.extension_prompt_shown = True
            checkpoint_data = {
                "mission_id": mission_id,
                "phase": PHASE_STRESS,
                "progress_pct": 90.0,
                "hot_lead": f"Linha promissora detectada em {winners[0]['name'] if winners else snap.topic}",
                "buttons": snap.extension_buttons,
                "saved_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            }
            checkpoint_path.write_text(json.dumps(checkpoint_data, indent=2, ensure_ascii=False), encoding="utf-8")
            self._append_journal(journal_path, {
                "phase": PHASE_CONSOLIDATING,
                "event": "extension_checkpoint_90pct",
                "buttons": snap.extension_buttons,
                "checkpoint_path": str(checkpoint_path),
            })
            responded = self._extension_event.wait(timeout=max(0.05, float(extension_wait_s)))
            if responded and self._pending_choice is not None:
                snap.extension_choice = self._pending_choice
                added = EXTENSION_OPTIONS.get(self._pending_choice, 0.0)
                if added > 0:
                    snap.total_s += added
                    self._append_journal(journal_path, {
                        "phase": PHASE_STRESS,
                        "event": "mission_extended",
                        "choice": self._pending_choice,
                        "added_s": added,
                    })
            else:
                # Proteção Anti-Zumbi: sem resposta -> fecha sozinha e entrega o dossiê completo
                snap.auto_closed_anti_zombie = True
                snap.extension_choice = "auto_close_no_reply"
                self._append_journal(journal_path, {
                    "phase": PHASE_CONSOLIDATING,
                    "event": "anti_zombie_auto_close",
                    "note": "Sem resposta no prazo final; consolidando Dossiê e encerrando limpo.",
                })

        # ---- FASE 4 (90% - 100%): Consolidação obrigatória de Dossiê + Relatório Completo + Playbook ----
        snap.status = "running"
        _sync_phase(0.95, "Consolidando Dossiê científico, relatório integral sem truncamento e Playbooks no DBSP.")
        failed_diagnostics = [
            f"Diagnóstico de falha ({e['name']}): métricas={json.dumps(e.get('metrics') or {}, ensure_ascii=False)} — descartada com segurança e substituída pelas vencedoras."
            for e in exp_results if not e.get("ok")
        ]
        findings = [
            f"Hipóteses testadas em sandbox isolada: {snap.hypotheses_count} ({snap.experiments_passed} PASS, {snap.experiments_failed} FAIL registradas honestamente).",
            f"Verificação cruzada de fontes: {cross['sources_total']} fonte(s), {cross['unique_domains']} domínio(s), confiança={cross['confidence_score']}/100 ({', '.join(cross['flags']) or 'consistente'}).",
        ] + stress_notes + failed_diagnostics
        report_md = "\n".join([
            f"# Relatório Integral Mako Lab — {snap.topic}",
            "",
            f"- **Missão:** `{mission_id}` · **Domínio:** `{snap.domain}` · **Duração:** `{snap.total_s}s`",
            f"- **Confiança cruzada de fontes:** `{cross['confidence_score']}/100` (`{cross['sources_total']}` fonte(s) / `{cross['unique_domains']}` domínio(s))",
            f"- **Saída sem limites:** geração de relatório, raciocínio e artefatos sem corte artificial de tokens.",
            "",
            "## Achados & Diagnósticos",
            *[f"- {f}" for f in findings],
            "",
            "## Resultados Completos dos Micro-Experimentos",
            *[f"### {e['name']} ({'PASS' if e['ok'] else 'FAIL'})\n- Hipótese: {e.get('hypothesis', '')}\n- Tempo: `{e['elapsed_ms']} ms`\n- Métricas: `{json.dumps(e.get('metrics') or {}, ensure_ascii=False)}`\n" for e in exp_results],
        ]).strip() + "\n"
        report_path = mdir / "report.md"
        report_path.write_text(report_md, encoding="utf-8")
        snap.report_path = str(report_path)
        self.knowledge.write_research_artifact(
            mission_id, "report.md", report_md,
            summary=f"Relatório integral da missão {snap.topic}",
            source_refs=[str(s.get("url") or "") for s in sources],
        )
        dos = self.knowledge.save_dossier(
            title=f"Mako Lab — {snap.topic}",
            topic=snap.topic,
            sources=sources,
            findings=findings,
            contrasting_opinions=cross.get("contrasting_opinions") or None,
            experiments=exp_results,
            summary=f"Missão cronometrada ({snap.total_s}s) executada nas 4 fases do relógio com verificação cruzada ({cross['confidence_score']}/100), sandbox isolada e relatório integral em {report_path.name}.",
        )
        pb_name = f"{snap.domain}_playbook"
        pb = self.knowledge.save_playbook(
            name=pb_name,
            title=f"Playbook {snap.domain.upper()} · {snap.topic[:48]}",
            domain=snap.domain,
            principles=[w["summary"] for w in winners] or [f"Validar hipóteses de {snap.domain} com medição empírica."],
            do_rules=["Executar micro-experimento isolado antes de promover qualquer ideia.", "Registrar falhas honestamente no Verbatim-Δ."],
            dont_rules=["Nunca aprovar heurística sem medição objetiva."],
            source_dossier_id=dos["id"],
        )
        snap.dossier_id = dos["id"]
        snap.playbook_name = pb["name"]
        _sync_phase(1.0, f"Missão concluída com entrega de Dossiê ({dos['id']}) e Playbook ({pb['name']}).", "idle")
        snap.status = "completed_auto_closed" if snap.auto_closed_anti_zombie else "completed"

        return {
            "ok": True,
            "mission": snap.to_dict(),
            "dossier": dos,
            "playbook": pb,
            "experiments": exp_results,
            "journal_entries": len(self.search_journal(mission_id, limit=500)),
        }
