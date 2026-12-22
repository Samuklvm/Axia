"""Compatibilidade retroativa: re-exporta `mako.core.self_upgrade`."""
from __future__ import annotations

from mako.core.self_upgrade import (
    PatchSpec,
    SelfUpgradeOrchestrator,
    SelfUpgradeReport,
)

__all__ = ["PatchSpec", "SelfUpgradeOrchestrator", "SelfUpgradeReport"]
