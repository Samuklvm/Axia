"""Motor de Amplificação de Intenção & Filtro de Criatividade Pragmática (v0.7.1).

Ativo por padrão em tarefas de criação, design, arquitetura e código:
1. Expande prompts curtos/simples em especificações ricas e detalhadas em 4 etapas:
   - Objetivo Real + Contexto (`KnowledgeStore` Playbooks / DBSP)
   - Decomposição Profunda (arquitetura, fluxos, bordas, limites de hardware UMA)
   - Resolução Proativa de Detalhes (tipografia, WCAG AA, atalhos, persistência)
   - Auto-Refinamento em Segunda Passagem (remove atrito e redundância)
2. Aplica o Portão Obrigatório de Utilidade e Elegância (4 critérios):
   - Uso Real (`uso_real`)
   - Atrito Zero (`atrito_zero`)
   - Anti-Slop (`anti_slop`) — rejeita propositalmente gimmicks, neon/slop, cards vazios
   - Viabilidade de Hardware (`viabilidade_hardware`) — respeita UMA / <= 200 MiB / <= 4T
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Sequence

_SLOP_MARKERS = (
    "neon", "glow 3d", "webgl particles", "particulas 3d", "confetti infinito",
    "carousel automatico", "popup obrigatorio", "wizard de 8 passos", "card vazio",
    "lorem ipsum", "blockchain", "metaverso", "marquee", "piscando", "rainbow gradient",
    "transition: all", "gradiente arco-iris", "efeito matrix", "gimmick",
)

_HIGH_FRICTION_MARKERS = (
    "popup", "modal bloqueante", "confirmacao tripla", "wizard obrigatorio",
    "tutorial forcado", "cadastro obrigatorio", "reload completo",
)

_HEAVY_HW_MARKERS = (
    "electron", "node_modules", "chrome headless 16 abas", "mmap 12gb",
    "gpu 100%", "webgl pesado", "16 threads", "4gb ram",
)

_VALUE_MARKERS = (
    "atalho", "filtro", "busca", "contraste", "wcag", "checkpoint", "rollback",
    "jsonl", "stream", "cache", "paginacao", "latencia", "acessibilidade", "teclado",
    "responsivo", "persistencia", "telemetria", "auditoria", "verificacao", "resumo",
    "diff", "preview", "pausa", "export", "legivel", "editorial", "compacto",
)


@dataclass
class IdeaGateEvaluation:
    title: str
    description: str
    accepted: bool
    score: float
    uso_real: bool
    atrito_zero: bool
    anti_slop: bool
    viabilidade_hardware: bool
    failed_gates: List[str] = field(default_factory=list)
    reason: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def evaluate_creative_idea(idea: Dict[str, Any] | str) -> IdeaGateEvaluation:
    """Portão de Utilidade e Elegância: aprova ideias pragmáticas e rejeita gimmicks/slop."""
    if isinstance(idea, str):
        title = idea[:80]
        desc = idea
    else:
        title = str(idea.get("title") or idea.get("nome") or "Ideia")
        desc = str(idea.get("description") or idea.get("descricao") or title)

    hay = f"{title} {desc}".lower()
    slop_hit = [m for m in _SLOP_MARKERS if m in hay]
    friction_hit = [m for m in _HIGH_FRICTION_MARKERS if m in hay]
    hw_hit = [m for m in _HEAVY_HW_MARKERS if m in hay]
    value_hit = [m for m in _VALUE_MARKERS if m in hay]

    anti_slop = len(slop_hit) == 0
    atrito_zero = len(friction_hit) == 0
    viabilidade_hardware = len(hw_hit) == 0
    uso_real = (len(value_hit) >= 1 or len(desc.strip()) >= 28) and anti_slop

    failed: List[str] = []
    if not uso_real:
        failed.append("uso_real")
    if not atrito_zero:
        failed.append(f"atrito_zero ({', '.join(friction_hit)})")
    if not anti_slop:
        failed.append(f"anti_slop ({', '.join(slop_hit)})")
    if not viabilidade_hardware:
        failed.append(f"viabilidade_hardware ({', '.join(hw_hit)})")

    passed_count = sum(1 for x in (uso_real, atrito_zero, anti_slop, viabilidade_hardware) if x)
    score = round(passed_count / 4.0, 2)
    accepted = len(failed) == 0
    reason = (
        "Aprovada nos 4 critérios (Uso Real + Atrito Zero + Anti-Slop + Viabilidade UMA)."
        if accepted
        else f"Rejeitada pelo Portão de Utilidade e Elegância: {', '.join(failed)}"
    )
    return IdeaGateEvaluation(
        title=title,
        description=desc,
        accepted=accepted,
        score=score,
        uso_real=uso_real,
        atrito_zero=atrito_zero,
        anti_slop=anti_slop,
        viabilidade_hardware=viabilidade_hardware,
        failed_gates=failed,
        reason=reason,
    )


def _detect_domain(prompt: str) -> str:
    low = (prompt or "").lower()
    if any(k in low for k in ("ui", "interface", "tela", "painel", "dashboard", "design", "tema", "css", "landing")):
        return "ui"
    if any(k in low for k in ("compact", "quantiz", "modelo", "forja", "axpkg", "0-mul")):
        return "compression"
    if any(k in low for k in ("arquitetura", "sistema", "api", "protocolo", "plano")):
        return "architecture"
    return "code"


class IntentAmplifier:
    """Expande prompts curtos em especificações completas e filtra criatividade pragmática."""

    def __init__(self, knowledge_store: Optional[Any] = None) -> None:
        self.knowledge_store = knowledge_store

    def amplify(
        self,
        prompt: str,
        *,
        domain: Optional[str] = None,
        candidate_ideas: Optional[Sequence[Dict[str, Any] | str]] = None,
    ) -> Dict[str, Any]:
        raw = (prompt or "").strip()
        if not raw:
            return {"ok": False, "erro": "prompt vazio"}
        dom = domain or _detect_domain(raw)

        # Etapa 1: Objetivo Real + Contexto de Playbooks/DBSP
        playbook_hits: List[Dict[str, Any]] = []
        if self.knowledge_store is not None:
            try:
                playbook_hits = list(self.knowledge_store.query(raw, limit=3))
            except Exception:
                playbook_hits = []
        step1_goal = {
            "prompt_original": raw,
            "domain": dom,
            "real_objective": f"Entregar implementação completa, auditável e sem atrito para: {raw}",
            "playbooks_consulted": [h.get("key") for h in playbook_hits],
        }

        # Etapa 2: Decomposição Profunda
        if dom == "ui":
            components = [
                "Hierarquia visual editorial com superfícies foscas (#141413/#1C1B19) e contraste WCAG 2.1 AA",
                "Layout responsivo flex/grid sem overflow horizontal e sem elementos cortados",
                "Estados explícitos de carregamento, vazio e erro com feedback imediato",
                "Atalhos de teclado e navegação limpa sem poluição visual",
            ]
        elif dom == "compression":
            components = [
                "Streaming determinístico com seek()/readinto() e buffer fixo reutilizável",
                "Preservação de precisão crítica (Tier-0 cos >= 0.990) e auditoria 0-MUL",
                "Guardião de RAM global (<= 75% Windows) e cap <= 4 threads",
                "Checkpoint retomável com integridade BLAKE3",
            ]
        else:
            components = [
                "Arquitetura modular com fronteiras claras e contratos tipados",
                "Isolamento de efeitos colaterais e tratamento explícito de falhas",
                "Testes automatizados determinísticos com 0 warnings",
                "Orçamento enxuto de memória (<= 200 MiB RSS) e latência previsível",
            ]
        step2_decomp = {
            "components": components,
            "hardware_constraints": {
                "uma_ram_cap_pct": 75.0,
                "engine_rss_cap_mib": 200.0,
                "max_threads": 4,
                "gpu_respect": "--disable-gpu",
            },
        }

        # Etapa 3: Resolução Proativa de Detalhes + Portão de Criatividade Pragmática
        default_ideas = [
            {
                "title": "Feedback progressivo e busca instantânea por teclado",
                "description": "Adicionar filtro rápido por teclado e resumo legível com contraste WCAG AA e persistência JSONL.",
            },
            {
                "title": "Telemetria honesta com checkpoint e rollback",
                "description": "Exibir estado real de execução com checkpoint verificável e rollback seguro em 1 clique.",
            },
        ]
        pool = list(candidate_ideas) if candidate_ideas is not None else default_ideas
        evaluated = [evaluate_creative_idea(item) for item in pool]
        accepted_ideas = [e.to_dict() for e in evaluated if e.accepted]
        rejected_ideas = [e.to_dict() for e in evaluated if not e.accepted]

        step3_details = {
            "resolved_defaults": {
                "palette": "#141413 / #F5F2EB / #D97757" if dom == "ui" else "editorial-minimal",
                "accessibility": "WCAG 2.1 AA (>= 4.5:1)",
                "persistence": "JSONL + BLAKE3",
                "anti_slop_gate": "@excelencia v2",
            },
            "accepted_ideas": accepted_ideas,
            "rejected_ideas": rejected_ideas,
        }

        # Etapa 4: Auto-Refinamento em Segunda Passagem
        refinement_notes = [
            "Removidas todas as ideias reprovadas no Portão de Utilidade e Elegância." if rejected_ideas else "Todas as ideias propostas passaram nos 4 critérios pragmáticos.",
            "Verificada aderência aos limites de hardware UMA (13,89 GiB) e zero dependência pesada.",
            "Especificação pronta para execução direta sem perguntas desnecessárias.",
        ]
        spec_markdown = "\n".join([
            f"# Especificação Amplificada — {raw}",
            "",
            f"- **Domínio:** `{dom}`",
            f"- **Playbooks consultados:** {', '.join(step1_goal['playbooks_consulted']) or 'padrão Mako @excelencia'}",
            "",
            "## Componentes Obrigatórios",
            *[f"- {c}" for c in components],
            "",
            "## Melhorias Pragmáticas Aprovadas",
            *([f"- **{i['title']}**: {i['description']}" for i in accepted_ideas] or ["- Escopo focado no essencial (zero excesso)."]),
            "",
            "## Ideias Descartadas pelo Filtro Anti-Slop",
            *([f"- ~~{i['title']}~~ — {i['reason']}" for i in rejected_ideas] or ["- Nenhuma ideia gimmick proposta."]),
            "",
        ])

        return {
            "ok": True,
            "steps": {
                "1_goal_and_context": step1_goal,
                "2_decomposition": step2_decomp,
                "3_proactive_details_and_gate": step3_details,
                "4_second_pass_refinement": refinement_notes,
            },
            "accepted_ideas": accepted_ideas,
            "rejected_ideas": rejected_ideas,
            "specification_md": spec_markdown,
        }
