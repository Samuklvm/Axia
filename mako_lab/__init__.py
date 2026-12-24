"""Mako Lab — Motor de Auto-Evolucao Local Omni-Curriculum G3.5 (10 dominios .axed75)."""
from .omni_orchestrator_g35 import (
    OMNI_DOMAINS,
    OMNI_SCHEDULE_WEEKLY_HRS,
    EpisodeOutcome,
    OmniVerifierEnv,
    OutcomeCalibratedMetaRouter0Mul,
    compositional_route_top4_0mul,
    get_omni_lab_status,
    score_batch_by_domain,
    weekly_meta_distill_and_eevee_gate,
)

__all__ = [
    "OMNI_DOMAINS",
    "OMNI_SCHEDULE_WEEKLY_HRS",
    "EpisodeOutcome",
    "OmniVerifierEnv",
    "OutcomeCalibratedMetaRouter0Mul",
    "compositional_route_top4_0mul",
    "get_omni_lab_status",
    "score_batch_by_domain",
    "weekly_meta_distill_and_eevee_gate",
]
