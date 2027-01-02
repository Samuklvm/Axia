#!/usr/bin/env python3
"""Quebrador Axia — triagem automática das 5.663 barreiras.

Para cada item do ledger real atribui:
- frente de ataque (como atacar de frente):
    1. contraexemplo_literal  — a frase como está pode ser falsa/imprecisa
                                (número velho, "absoluto", generalização sem hipótese)
    2. cota_mais_fraca        — outra lei/teorema conhecido permite mais que o número citado
    3. engenharia_empirica    — teto empírico/tecnológico atacável com arquitetura/processo
    4. axioma_omega           — teorema fechado: cai por reescrita de axioma no sandbox Ω
- axioma Ω candidato (Ω1..Ω9) quando a frente é axiomática;
- status real atual (nunca altera o ledger).

Isto é um plano de ataque, não veredicto. `VERIFIED` só sai via audit_barrier.py.
Saída: axia_barriers/ledger/attack_plan.json
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MASTER = ROOT / "axia_barriers" / "ledger" / "barriers_master.json"
OUT = ROOT / "axia_barriers" / "ledger" / "attack_plan.json"

# Palavras que denunciam enunciado fechado por teorema/lei física ou matemática.
HARD_KEYS = [
    (r"landauer|entropia|segunda lei|termodin|k_B|kT|calor", "Ω1", "custo térmico/entropia"),
    (r"shannon|hartley|compress|entropia de|taxa de bits|canal|capacidade de canal|nyquist", "Ω5", "taxa de informação/codificação"),
    (r"holevo|qubit|qubits|quântic|quantum|heisenberg|incerteza|bekenstein|hologr|margolus|bremermann|planck|no-cloning|clonagem|teletransporte", "Ω8", "limite quântico/informação"),
    (r"von neumann|purifica", "Ω7", "purificação/erro"),
    (r"koomey|dark silicon|tdp|dissipa|energia|eficiência|joule|watt", "Ω3", "energia/eficiência"),
    (r"turing|halting|parada|computab|gödel|incomplet|np|complexidade|p vs np|np-hard|np-completo", "Ω9", "computabilidade/complexidade"),
    (r"luz|velocidade|c\b|latência|fibra|cobre|distância|relatividad", "Ω9", "limite relativístico/comunicação"),
    (r"memória|ram|armazenamento|disco|banda|largura", "Ω6", "escala de memória/banda"),
    (r"ia|llm|modelo|token|contexto|atenção|parâmetro|treinamento|inferência", "Ω6", "escala de IA"),
    (r"silício|transistor|nanômetro|nm|litografia|fabricação|chip|processo", "Ω4", "fabricação/densidade"),
]

EMPIRICAL_RE = re.compile(
    r"atual|hoje|prátic|mercado|comercial|indústria|roi|custo|preço|benchmark|empíric|observad|medid|média|típic",
    re.IGNORECASE,
)
HARD_ABS_RE = re.compile(
    r"absolut|máxim|mínim|impossív|nunca|jamais|fundamental|intransponív|universal|teorema|proib",
    re.IGNORECASE,
)


def classify(text: str, category: str) -> tuple[str, str, str]:
    blob = f"{category} {text}".lower()
    axiom = ""
    hint = ""
    for pat, ax, why in HARD_KEYS:
        if re.search(pat, blob):
            axiom = ax
            hint = why
            break
    is_empirical = bool(EMPIRICAL_RE.search(blob))
    is_absolute = bool(HARD_ABS_RE.search(blob))
    if is_empirical and not is_absolute:
        return "engenharia_empirica", axiom, hint or "teto empírico"
    if is_absolute and not is_empirical:
        return "cota_mais_fraca", axiom, hint or "teorema fechado"
    if is_empirical and is_absolute:
        return "contraexemplo_literal", axiom, hint or "enunciado misto"
    if axiom:
        return "cota_mais_fraca", axiom, hint or "lei/teorema"
    return "contraexemplo_literal", "", "enunciado aberto"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    master = json.loads(MASTER.read_text(encoding="utf-8"))
    front_counts: dict[str, int] = {}
    axiom_counts: dict[str, int] = {}
    rows = []
    for it in master["items"]:
        front, axiom, hint = classify(it["text"], it.get("category", ""))
        front_counts[front] = front_counts.get(front, 0) + 1
        if axiom:
            axiom_counts[axiom] = axiom_counts.get(axiom, 0) + 1
        rows.append(
            {
                "id": it["id"],
                "order": it["order"],
                "block_id": it.get("block_id"),
                "category": it.get("category"),
                "real_status": it["status"],
                "front": front,
                "omega_axiom": axiom or None,
                "hint": hint,
            }
        )
    payload = {
        "schema": "axia.barriers.attack_plan.v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source": "axia_barriers/ledger/barriers_master.json",
        "source_sha256": sha256_file(MASTER),
        "scope": "Plano de triagem automática; não é veredicto nem prova. VERIFIED exige audit_barrier.py 7/7.",
        "total": len(rows),
        "front_counts": front_counts,
        "omega_axiom_counts": axiom_counts,
        "items": rows,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print("QUEBRADOR", len(rows), "itens")
    for k in sorted(front_counts, key=lambda x: -front_counts[x]):
        print(f"  {k}: {front_counts[k]}")
    print("omega_axiom_counts", axiom_counts)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
