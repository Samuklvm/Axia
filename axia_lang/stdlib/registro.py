"""Slots plugáveis tipados da Axia/Aria (host mínimo)."""

from __future__ import annotations

from typing import Dict, Tuple

SLOTS: Tuple[str, ...] = ("cortex", "reasoner", "memoria", "codec", "ferramentas")
SLOT_DESCRICAO: Dict[str, str] = {
    "cortex": "Córtex de codificação/busca (Q16, 0 MUL)",
    "reasoner": "Motor de raciocínio (LLM local Lazy System 2 / nativo)",
    "memoria": "Memória literal Verbatim-Δ + DBSP bitemporal",
    "codec": "Compressão/patch diferencial (ΔW, EXP-007+)",
    "ferramentas": "Ferramentas tipadas sob TaintGuard",
}


def slot_valido(nome: str) -> bool:
    return str(nome or "").strip().lower() in SLOTS


__all__ = ["SLOTS", "SLOT_DESCRICAO", "slot_valido"]
