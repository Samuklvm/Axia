#!/usr/bin/env python3
"""Parse the official filtered Axia barriers file into the ledger.

Single source of truth: Barreiras_Axia_Filtradas.txt at the repository root.
Format:
  ### <n>. <Section title>
  <barrier title>            (one barrier per non-empty line)

Rules:
- IDs are sequential B-0001 .. B-NNNN in exact source order.
- The barrier text is preserved exactly (line stripped of outer whitespace).
- Category is the exact section title; priority follows DIRECTIVES.md:
    P1 <- sections 1 and 2
    P2 <- section 5
    P3 <- section 6
    P4 <- section 3
    P5 <- section 4
    P6 <- section 8
    P7 <- section 7
- No barrier may be dropped, merged or rewritten; the parser verifies that
  every non-heading line of the source produced exactly one ledger item.
- Outputs: axia_barriers/ledger/barriers_master.json and global_metrics.json.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SOURCE_PATH = REPO_ROOT / "Barreiras_Axia_Filtradas.txt"
LEDGER_DIR = Path(__file__).resolve().parents[1] / "ledger"
MASTER_PATH = LEDGER_DIR / "barriers_master.json"
METRICS_PATH = LEDGER_DIR / "global_metrics.json"
EXPECTED_SOURCE_SHA256 = (
    "40c04fc497a2f3adc7a32b1a12879985394f9224cb3404d284bd99fa95815254"
)
HEADING_RE = re.compile(r"^###\s+(\d+)\.\s+(.+?)\s*$")

PRIORITY = {
    1: (1, "P1", "Execução Local, Hardware Fraco, Edge, Out-of-Core e Fundações Numéricas"),
    2: (1, "P1", "Execução Local, Hardware Fraco, Edge, Out-of-Core e Fundações Numéricas"),
    3: (4, "P4", "Microarquitetura, SO, Memória, Armazenamento, Redes, Bancos de Dados e Compiladores"),
    4: (5, "P5", "Jogos, Gráficos em Tempo Real, Áudio e Física"),
    5: (2, "P2", "IA Local, Memória, KV Cache, Quantização Extrema e Otimização"),
    6: (3, "P3", "Compressão Prática, Indexação Comprimida e Sinais"),
    7: (7, "P7", "Conjecturas Abertas de Complexidade, Criptografia e Algoritmos"),
    8: (6, "P6", "Análise Numérica, Solvers e Simulação Científica"),
}

STATUS_VALUES = (
    "PENDING",
    "IN_PROGRESS",
    "AWAITING_IDLE_BENCHMARK",
    "VERIFIED_BROKEN",
    "VERIFIED_PARADIGM_SHIFT",
    "VERIFIED_FRONTIER_LIMIT",
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def parse_source(raw: bytes):
    text = raw.decode("utf-8")
    lines = text.splitlines()
    sections = []
    parsed = []
    current = None
    orphan = []
    for lineno, line in enumerate(lines, 1):
        stripped = line.strip()
        if not stripped:
            continue
        m = HEADING_RE.match(stripped)
        if m:
            num = int(m.group(1))
            title = m.group(2).strip()
            if num in PRIORITY and any(s["number"] == num for s in sections):
                raise ValueError(f"duplicate section heading {num} at line {lineno}")
            current = {"number": num, "title": title, "source_line": lineno}
            sections.append(current)
            continue
        if stripped.startswith("###"):
            raise ValueError(f"unrecognized heading at line {lineno}: {stripped!r}")
        if current is None:
            orphan.append((lineno, stripped))
            continue
        parsed.append({"source_line": lineno, "text": stripped, "section": current})

    if orphan:
        raise ValueError(f"{len(orphan)} barrier lines before the first heading: {orphan[:3]}")
    for sec in sections:
        num = sec["number"]
        if num not in PRIORITY:
            raise ValueError(f"section {num} has no priority mapping in DIRECTIVES.md")
    return sections, parsed


def build_ledger():
    if not SOURCE_PATH.exists():
        raise FileNotFoundError(f"official barrier source missing: {SOURCE_PATH}")
    raw = SOURCE_PATH.read_bytes()
    source_sha = sha256_bytes(raw)
    sections, parsed = parse_source(raw)
    items = []
    per_section = {}
    per_priority = {}
    seen_text = {}
    duplicate_texts = []
    for order, entry in enumerate(parsed, 1):
        barrier_id = f"B-{order:04d}"
        sec = entry["section"]
        num = sec["number"]
        rank, code, pname = PRIORITY[num]
        text = entry["text"]
        if text in seen_text:
            duplicate_texts.append({"text": text, "first_id": seen_text[text], "repeat_id": barrier_id})
        else:
            seen_text[text] = barrier_id
        block_id = f"S{num:02d}"
        item = {
            "id": barrier_id,
            "order": order,
            "source_line": entry["source_line"],
            "block_id": block_id,
            "section": num,
            "category": sec["title"],
            "priority": code,
            "priority_rank": rank,
            "priority_name": pname,
            "text": text,
            "status": "PENDING",
            "verified": False,
            "attempts": 0,
            "barrier_dir": f"axia_barriers/barriers/{barrier_id}",
        }
        items.append(item)
        per_section[block_id] = per_section.get(block_id, 0) + 1
        per_priority[code] = per_priority.get(code, 0) + 1

    if len(items) != len(parsed):
        raise ValueError(f"indexed {len(items)} items but source has {len(parsed)} non-heading lines")
    if source_sha != EXPECTED_SOURCE_SHA256:
        raise ValueError(
            "Barreiras_Axia_Filtradas.txt SHA-256 changed: "
            f"{source_sha} != {EXPECTED_SOURCE_SHA256}; re-audit the source change explicitly"
        )
    ledger = {
        "schema": "axia.barriers.filtered_ledger.v1",
        "generated_at": now_iso(),
        "source": "Barreiras_Axia_Filtradas.txt",
        "source_sha256": source_sha,
        "total_items": len(items),
        "status_values": list(STATUS_VALUES),
        "counts": {
            "total": len(items),
            "PENDING": len(items),
            "IN_PROGRESS": 0,
            "AWAITING_IDLE_BENCHMARK": 0,
            "VERIFIED_BROKEN": 0,
            "VERIFIED_PARADIGM_SHIFT": 0,
            "VERIFIED_FRONTIER_LIMIT": 0,
        },
        "priority_counts": dict(sorted(per_priority.items())),
        "section_counts": dict(sorted(per_section.items())),
        "sections": [
            {
                "block_id": f"S{s['number']:02d}",
                "number": s["number"],
                "title": s["title"],
                "source_line": s["source_line"],
                "priority": PRIORITY[s["number"]][1],
                "priority_rank": PRIORITY[s["number"]][0],
                "priority_name": PRIORITY[s["number"]][2],
            }
            for s in sections
        ],
        "duplicate_texts": duplicate_texts,
        "items": items,
    }
    return ledger


def compute_metrics(ledger) -> dict:
    items = ledger["items"]
    counts = {s: 0 for s in STATUS_VALUES}
    for it in items:
        counts[it["status"]] = counts.get(it["status"], 0) + 1
    verified_total = (
        counts.get("VERIFIED_BROKEN", 0)
        + counts.get("VERIFIED_PARADIGM_SHIFT", 0)
        + counts.get("VERIFIED_FRONTIER_LIMIT", 0)
    )
    total = len(items)
    by_section = {}
    by_priority = {}
    for it in items:
        sec = it["block_id"]
        by_section.setdefault(sec, {"title": it["category"], "priority": it["priority"], "total": 0})
        by_section[sec]["total"] += 1
        by_section[sec][it["status"]] = by_section[sec].get(it["status"], 0) + 1
        pr = it["priority"]
        by_priority.setdefault(pr, {"title": it["priority_name"], "total": 0})
        by_priority[pr]["total"] += 1
        by_priority[pr][it["status"]] = by_priority[pr].get(it["status"], 0) + 1
    return {
        "schema": "axia.barriers.filtered_metrics.v1",
        "updated_at": now_iso(),
        "source": ledger.get("source"),
        "source_sha256": ledger.get("source_sha256"),
        "total": total,
        "counts": {
            "total": total,
            "PENDING": counts.get("PENDING", 0),
            "IN_PROGRESS": counts.get("IN_PROGRESS", 0),
            "AWAITING_IDLE_BENCHMARK": counts.get("AWAITING_IDLE_BENCHMARK", 0),
            "VERIFIED_BROKEN": counts.get("VERIFIED_BROKEN", 0),
            "VERIFIED_PARADIGM_SHIFT": counts.get("VERIFIED_PARADIGM_SHIFT", 0),
            "VERIFIED_FRONTIER_LIMIT": counts.get("VERIFIED_FRONTIER_LIMIT", 0),
        },
        "verified_total": verified_total,
        "percent_verified": round(100.0 * verified_total / total, 6) if total else 0.0,
        "by_section": by_section,
        "by_priority": dict(sorted(by_priority.items())),
    }


def cmd_build() -> int:
    ledger = build_ledger()
    write_json(MASTER_PATH, ledger)
    metrics = compute_metrics(ledger)
    write_json(METRICS_PATH, metrics)
    print(f"PARSED {ledger['total_items']} items from {ledger['source']}")
    print(f"SHA256 {ledger['source_sha256']}")
    print("PRIORITIES", json.dumps(metrics["by_priority"], ensure_ascii=False))
    print("SECTIONS", json.dumps(ledger["section_counts"], ensure_ascii=False))
    if ledger["duplicate_texts"]:
        print(f"DUPLICATE_TEXTS {len(ledger['duplicate_texts'])}")
    return 0


def cmd_check() -> int:
    if not MASTER_PATH.exists():
        print("CHECK FAIL: barriers_master.json missing")
        return 1
    ledger = build_ledger()
    stored = json.loads(MASTER_PATH.read_text(encoding="utf-8"))
    if stored.get("source_sha256") != ledger["source_sha256"]:
        print("CHECK FAIL: source sha mismatch")
        return 1
    stored_items = stored.get("items", [])
    if len(stored_items) != len(ledger["items"]):
        print(f"CHECK FAIL: stored {len(stored_items)} items != source {len(ledger['items'])}")
        return 1
    key_fields = ("id", "order", "source_line", "section", "category", "priority", "block_id", "text")
    for a, b in zip(stored_items, ledger["items"]):
        for field in key_fields:
            if a.get(field) != b.get(field):
                print(f"CHECK FAIL: {a.get('id')} field {field} differs: {a.get(field)!r} != {b.get(field)!r}")
                return 1
    if not all(it["status"] in STATUS_VALUES for it in stored_items):
        print("CHECK FAIL: invalid status value in ledger")
        return 1
    print(f"CHECK OK: {len(stored_items)} items match {ledger['source']}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Parse Barreiras_Axia_Filtradas.txt into the barrier ledger")
    ap.add_argument("--check", action="store_true", help="verify stored ledger matches the source file")
    args = ap.parse_args(argv)
    try:
        return cmd_check() if args.check else cmd_build()
    except Exception as exc:
        print(f"PARSE FAIL: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
