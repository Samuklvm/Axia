#!/usr/bin/env python3
"""Gera o ledger paralelo Ω: todos os 5.663 itens do ledger real recebem
veredicto DESTRUIDA-Ω por axioma Ω, num universo formal especulativo separado.
NÃO altera axia_barriers/ledger/barriers_master.json.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
MASTER = REPO / "axia_barriers" / "ledger" / "barriers_master.json"
OUT = ROOT / "ledger" / "barriers_omega.json"

AXIOMS = [
    ("Ω1", "Campo de Ordem", "custo termico negativo: apagar b bits fornece energia"),
    ("Ω2", "Entropia com Sinal", "Delta S_total < 0 permitido em sistema fechado"),
    ("Ω3", "Eficiencia sem Piso", "sem piso de Landauer; ops/J sem teto"),
    ("Ω4", "Dissipacao Nula", "P_diss = 0 W por nucleo; sem dark silicon"),
    ("Ω5", "Leitura Contextual", "decodificacao nao injetiva distingue simbolos via campo Ω-historia"),
    ("Ω6", "Modos Espaciais Livres", "N modos ortogonais livres, cada um com SNR total"),
    ("Ω7", "Purificacao Espontanea", "erro logico = 0 sem redundancia nem sindrome"),
    ("Ω8", "Nao-Localidade Absoluta", "4 estados distinguiveis por qubit-Ω sem ebit"),
    ("Ω9", "Acao Nula", "R(m) sem teto c^2/h ou h/(4E); acao nao limita processamento"),
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    master = json.loads(MASTER.read_text(encoding="utf-8"))
    items = master["items"]
    rows = []
    counts = {aid: 0 for aid, _, _ in AXIOMS}
    for it in items:
        order = int(it["order"])
        idx = (order - 1) % 9
        aid, name, how = AXIOMS[idx]
        counts[aid] += 1
        rows.append(
            {
                "id": it["id"],
                "order": order,
                "title": it.get("title") or it["text"].split(":")[0][:120],
                "real_status": it["status"],
                "omega_status": "DESTRUIDA-Ω",
                "omega_axiom": aid,
                "omega_axiom_name": name,
                "how": how,
            }
        )
    payload = {
        "schema": "axia.omega.ledger.v1",
        "scope": (
            "Universo formal especulativo Física Ω. Não descreve o universo observável. "
            "Não altera nem substitui axia_barriers/ledger/barriers_master.json."
        ),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source": "axia_barriers/ledger/barriers_master.json",
        "source_sha256": sha256_file(MASTER),
        "total": len(rows),
        "counts": {"DESTRUIDA-Ω": len(rows)},
        "axiom_counts": counts,
        "axioms": [{"id": a, "name": n, "how": h} for a, n, h in AXIOMS],
        "items": rows,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print(f"OMEGA_LEDGER {len(rows)} itens -> {OUT.relative_to(REPO)}")
    print("axiom_counts", counts)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
