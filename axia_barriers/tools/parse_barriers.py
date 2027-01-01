#!/usr/bin/env python3
"""Parse the integral Axia barriers file into axia_barriers/ledger/barriers_master.json.

Rules (DIRETRIZ MESTRA, Fase 0):
- Each individual barrier is one bullet line starting with "• " or "* ".
- The exact original text is preserved (only the bullet marker and outer
  whitespace are removed).
- IDs are sequential: B-0001 .. B-NNNN, following source order.
- Categories come from the nearest preceding heading: numbered headings
  ("1. ...") in the opening prose block or "### ..." headings afterwards.
- No barrier may be dropped, merged or rewritten. Exact textual duplicates
  are flagged with cross references instead of being discarded.
- When acompanhamento-local/catalogo.csv is present it is used as an
  independent second source to cross-check order, source line and text.
  Its legacy evidence columns are imported as *prior evidence* only and
  never count as VERIFIED.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import sys
from collections import Counter, OrderedDict
from datetime import datetime, timezone
from pathlib import Path

EXPECTED_SHA256 = (
    "b3684dfb9ae3bf2f402f56aa5059d4c081511b4355849765b0433b5c2dadb2a1"
)
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SOURCE = Path(__file__).resolve().parents[1] / "ledger" / "barreiras_fonte.txt"
DEFAULT_CATALOG = REPO_ROOT / "acompanhamento-local" / "catalogo.csv"
DEFAULT_OUT = Path(__file__).resolve().parents[1] / "ledger"
NUMBERED_HEADING = re.compile(r"^(\d+)\.\s+(.+)$")
H3_HEADING = re.compile(r"^###\s+(.+)$")
ITEM_PREFIXES = ("* ", "\u2022 ")  # "* " and "• "


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_source(raw: bytes):
    text = raw.decode("utf-8")
    lines = text.splitlines()
    parsed = []
    blocks = []  # heading blocks: {id, line, title, kind}
    current_block = None
    non_item = []
    duplicates = {}

    for idx, line in enumerate(lines, 1):
        s = line.strip()
        if not s:
            continue
        m = NUMBERED_HEADING.match(s)
        if m:
            title = m.group(2).strip()
            current_block = {
                "block_id": f"S{len(blocks) + 1:02d}",
                "line": idx,
                "title": title,
                "kind": "numbered",
                "number": int(m.group(1)),
            }
            blocks.append(current_block)
            continue
        m = H3_HEADING.match(s)
        if m:
            title = m.group(1).strip()
            current_block = {
                "block_id": f"S{len(blocks) + 1:02d}",
                "line": idx,
                "title": title,
                "kind": "h3",
                "number": None,
            }
            blocks.append(current_block)
            continue
        prefix = next((p for p in ITEM_PREFIXES if s.startswith(p)), None)
        if prefix is not None:
            body = s[len(prefix):].strip()
            if not body:
                raise SystemExit(f"FATAL: empty barrier text on line {idx}")
            if current_block is None:
                raise SystemExit(
                    f"FATAL: barrier on line {idx} has no preceding heading"
                )
            parsed.append(
                {
                    "order": len(parsed) + 1,
                    "source_line": idx,
                    "block_id": current_block["block_id"],
                    "category": current_block["title"],
                    "text": body,
                }
            )
            continue
        non_item.append({"line": idx, "text": s})

    for entry in parsed:
        prev = duplicates.get(entry["text"])
        if prev is not None:
            entry["duplicate_of"] = prev
        else:
            duplicates[entry["text"]] = entry["order"]

    return lines, parsed, blocks, non_item


def read_catalog(path: Path):
    raw = path.read_bytes()
    text = raw.decode("utf-8-sig")
    rows = list(csv.DictReader(io.StringIO(text), delimiter=";"))
    expected_cols = ["Ordem", "Linha original", "Item", "Revisão local", "Experimento", "Alcance"]
    if not rows or list(rows[0].keys()) != expected_cols:
        raise SystemExit(f"FATAL: unexpected catalog columns in {path}: {list(rows[0].keys()) if rows else None}")
    return rows, sha256_bytes(raw)


def normalize_experiment(raw: str) -> str:
    value = (raw or "").strip()
    if not value:
        return ""
    value = value.replace("\\", "/")
    while value.startswith("../"):
        value = value[3:]
    if value.startswith("./"):
        value = value[2:]
    return value


def build_ledger(source_path: Path, catalog_path: Path | None):
    raw = source_path.read_bytes()
    digest = sha256_bytes(raw)
    if digest != EXPECTED_SHA256:
        raise SystemExit(
            f"FATAL: source hash mismatch: {digest} != {EXPECTED_SHA256}"
        )
    lines, parsed, blocks, non_item = parse_source(raw)

    catalog_rows = None
    catalog_digest = None
    catalog_mismatches = []
    if catalog_path is not None and catalog_path.exists():
        catalog_rows, catalog_digest = read_catalog(catalog_path)
        if len(catalog_rows) != len(parsed):
            raise SystemExit(
                f"FATAL: catalog has {len(catalog_rows)} rows but source parsed {len(parsed)} items"
            )
        for row, entry in zip(catalog_rows, parsed):
            if (
                int(row["Ordem"]) != entry["order"]
                or int(row["Linha original"]) != entry["source_line"]
                or row["Item"].strip() != entry["text"]
            ):
                catalog_mismatches.append(entry["order"])
        if catalog_mismatches:
            raise SystemExit(
                f"FATAL: catalog mismatch on orders {catalog_mismatches[:10]}"
            )

    items = []
    for i, entry in enumerate(parsed):
        item = OrderedDict()
        item["id"] = f"B-{entry['order']:04d}"
        item["order"] = entry["order"]
        item["source_line"] = entry["source_line"]
        item["block_id"] = entry["block_id"]
        item["category"] = entry["category"]
        item["text"] = entry["text"]
        item["status"] = "PENDING"
        item["verified"] = False
        item["barrier_dir"] = f"axia_barriers/barriers/{item['id']}"
        if "duplicate_of" in entry:
            item["duplicate_of"] = f"B-{entry['duplicate_of']:04d}"
        evidence = None
        if catalog_rows is not None:
            row = catalog_rows[i]
            kind = (row["Revisão local"] or "").strip()
            experiment = normalize_experiment(row["Experimento"])
            scope = (row["Alcance"] or "").strip()
            if kind and kind != "sem revisão local":
                evidence = {
                    "kind": kind,
                    "experiment": experiment or None,
                    "scope": scope or None,
                }
        item["prior_evidence"] = evidence
        item["attempts"] = 0
        items.append(item)

    status_counts = Counter(it["status"] for it in items)
    evidence_counts = Counter(
        it["prior_evidence"]["kind"] for it in items if it["prior_evidence"]
    )
    reason_counts = Counter(it["prior_evidence"]["kind"] for it in items if it["prior_evidence"])
    block_stats = OrderedDict()
    for block in blocks:
        block_items = [it for it in items if it["block_id"] == block["block_id"]]
        if not block_items:
            continue
        block_stats[block["block_id"]] = {
            "title": block["title"],
            "line": block["line"],
            "kind": block["kind"],
            "first_order": block_items[0]["order"],
            "last_order": block_items[-1]["order"],
            "count": len(block_items),
        }

    ledger = OrderedDict()
    ledger["schema"] = "axia.barriers.master.v1"
    ledger["generated_at"] = datetime.now(timezone.utc).isoformat()
    ledger["source"] = {
        "file": "axia_barriers/ledger/barreiras_fonte.txt",
        "original_file": "Barreiras pra quebrar.txt",
        "sha256": digest,
        "bytes": len(raw),
        "line_count": len(lines),
        "item_count": len(items),
        "heading_blocks": len(blocks),
        "non_item_lines": len(non_item),
        "exact_duplicate_items": len(items) - len({it["text"] for it in items}),
    }
    if catalog_rows is not None:
        ledger["source"]["catalog_file"] = "acompanhamento-local/catalogo.csv"
        ledger["source"]["catalog_sha256"] = catalog_digest
        ledger["source"]["catalog_rows"] = len(catalog_rows)
        ledger["source"]["catalog_mismatches"] = 0
    ledger["status_values"] = [
        "PENDING",
        "IN_PROGRESS",
        "AWAITING_IDLE_BENCHMARK",
        "VERIFIED",
    ]
    ledger["counts"] = {
        "total": len(items),
        "PENDING": status_counts.get("PENDING", 0),
        "IN_PROGRESS": status_counts.get("IN_PROGRESS", 0),
        "AWAITING_IDLE_BENCHMARK": status_counts.get("AWAITING_IDLE_BENCHMARK", 0),
        "VERIFIED": status_counts.get("VERIFIED", 0),
    }
    ledger["legacy_evidence_counts"] = {
        "total": sum(evidence_counts.values()),
        **dict(sorted(evidence_counts.items())),
    }
    ledger["blocks"] = block_stats
    ledger["items"] = items
    return ledger, parsed, blocks, non_item


def write_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
        fh.write("\n")


def compute_metrics(ledger):
    items = ledger["items"]
    counts = ledger["counts"]
    total = counts["total"]
    evidence = Counter(
        it["prior_evidence"]["kind"] for it in items if it.get("prior_evidence")
    )
    by_block = OrderedDict()
    for item in items:
        block = item["block_id"]
        slot = by_block.setdefault(
            block,
            {
                "title": item["category"],
                "total": 0,
                "VERIFIED": 0,
                "PENDING": 0,
                "IN_PROGRESS": 0,
                "AWAITING_IDLE_BENCHMARK": 0,
            },
        )
        slot["total"] += 1
        slot[item["status"]] = slot.get(item["status"], 0) + 1
    metrics = OrderedDict()
    metrics["schema"] = "axia.barriers.metrics.v1"
    metrics["updated_at"] = datetime.now(timezone.utc).isoformat()
    metrics["source_sha256"] = ledger["source"]["sha256"]
    metrics["total"] = total
    metrics["counts"] = counts
    metrics["percent_verified"] = round(100.0 * counts["VERIFIED"] / total, 6) if total else 0.0
    metrics["percent_awaiting_idle_benchmark"] = round(
        100.0 * counts["AWAITING_IDLE_BENCHMARK"] / total, 6
    ) if total else 0.0
    metrics["legacy_evidence_counts"] = dict(sorted(evidence.items()))
    metrics["legacy_evidence_total"] = sum(evidence.values())
    metrics["categories"] = len(by_block)
    metrics["by_block"] = by_block
    return metrics


def main(argv=None):
    ap = argparse.ArgumentParser(description="Parse Axia barriers into the master ledger")
    ap.add_argument("--source", default=str(DEFAULT_SOURCE))
    ap.add_argument("--catalog", default=str(DEFAULT_CATALOG))
    ap.add_argument("--out-dir", default=str(DEFAULT_OUT))
    ap.add_argument("--check", action="store_true", help="validate only; do not write files")
    args = ap.parse_args(argv)

    source = Path(args.source)
    catalog = Path(args.catalog) if args.catalog else None
    out_dir = Path(args.out_dir)
    ledger, parsed, blocks, non_item = build_ledger(source, catalog)
    metrics = compute_metrics(ledger)

    if args.check:
        master_path = out_dir / "barriers_master.json"
        if not master_path.exists():
            raise SystemExit("CHECK FAILED: barriers_master.json missing")
        old = json.loads(master_path.read_text(encoding="utf-8"))
        if len(old.get("items", [])) != len(ledger["items"]):
            raise SystemExit("CHECK FAILED: item count differs from master")
        for old_item, new_item in zip(old["items"], ledger["items"]):
            if (
                old_item.get("id") != new_item["id"]
                or old_item.get("text") != new_item["text"]
                or old_item.get("source_line") != new_item["source_line"]
            ):
                raise SystemExit(f"CHECK FAILED: divergence at {new_item['id']}")
        print(f"CHECK OK: {len(ledger['items'])} items match barriers_master.json")
        return 0

    master_path = out_dir / "barriers_master.json"
    # Preserve operational state (status/attempts/verified) across re-parses
    if master_path.exists():
        old = json.loads(master_path.read_text(encoding="utf-8"))
        old_by_id = {it["id"]: it for it in old.get("items", [])}
        for item in ledger["items"]:
            prev = old_by_id.get(item["id"])
            if prev and prev.get("text") == item["text"]:
                if prev.get("status") in ledger["status_values"]:
                    item["status"] = prev["status"]
                item["verified"] = bool(prev.get("verified", False))
                item["attempts"] = int(prev.get("attempts", 0))
                if "verified_at" in prev:
                    item["verified_at"] = prev["verified_at"]
                if "proof_report" in prev:
                    item["proof_report"] = prev["proof_report"]
        counts = Counter(it["status"] for it in ledger["items"])
        ledger["counts"].update(
            {
                "PENDING": counts.get("PENDING", 0),
                "IN_PROGRESS": counts.get("IN_PROGRESS", 0),
                "AWAITING_IDLE_BENCHMARK": counts.get("AWAITING_IDLE_BENCHMARK", 0),
                "VERIFIED": counts.get("VERIFIED", 0),
            }
        )
        metrics = compute_metrics(ledger)

    write_json(master_path, ledger)
    write_json(out_dir / "global_metrics.json", metrics)
    pending_path = out_dir / "pending_idle_benchmarks.json"
    if not pending_path.exists():
        write_json(pending_path, {"schema": "axia.barriers.pending_idle.v1", "items": []})

    counts = ledger["counts"]
    print(
        "PARSED %d items | %d blocks | VERIFIED=%d PENDING=%d AWAITING_IDLE=%d"
        % (
            counts["total"],
            len(blocks),
            counts["VERIFIED"],
            counts["PENDING"],
            counts["AWAITING_IDLE_BENCHMARK"],
        )
    )
    print("LEGACY_EVIDENCE " + json.dumps(ledger["legacy_evidence_counts"], ensure_ascii=False))
    print(f"SHA256 {ledger['source']['sha256']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
