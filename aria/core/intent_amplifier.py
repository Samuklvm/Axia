"""Compatibilidade retroativa: re-exporta `mako.core.intent_amplifier`."""
from __future__ import annotations

from mako.core.intent_amplifier import (
    IdeaGateEvaluation,
    IntentAmplifier,
    evaluate_creative_idea,
)

__all__ = ["IdeaGateEvaluation", "IntentAmplifier", "evaluate_creative_idea"]
