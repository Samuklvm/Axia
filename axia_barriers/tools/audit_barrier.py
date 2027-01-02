#!/usr/bin/env python3
"""Automatic 7-layer auditor for Axia barriers (DIRETRIZ sec. 4 and 7).

A barrier is only marked VERIFIED_* after this script executes the evidence in
its directory and every layer passes. The manifest must declare one honest
classification: VERIFIED_BROKEN, VERIFIED_PARADIGM_SHIFT or
VERIFIED_FRONTIER_LIMIT (see DIRECTIVES.md):

  L1  spec.md formalization (exact barrier text, ## L1, ## Mecanismo)
  L2  verify_symbolic.py     -> exit 0 + marker (default L2_PASS)
  L3  verify_numeric.py      -> exit 0 + marker (default L3_PASS)
  L4  verify_adversarial.py  -> exit 0 + marker (default L4_PASS)
  L5  verify_axia.py         -> exit 0 + marker (default L5_PASS) and real
                                .ax sources listed in manifest.json
  L6  benchmark_axia.py      -> exit 0 + marker (default L6_PASS);
                                classification A or B (B requires idle gate)
  L7  verify_regression.py   -> exit 0 + marker (default L7_PASS)

Outputs of every execution are stored in raw_outputs/. proof_report.json and
REPORT.md (pt/en/zh-CN/ja) are written only by this auditor.

Usage:
  python audit_barrier.py B-0001 [--no-exec] [--verbose]
Exit codes: 0 VERIFIED_* 7/7 PASS, 1 FAIL, 2 AWAITING_IDLE_BENCHMARK.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parents[1]
BARRIERS_ROOT = TOOLS_DIR.parent
LEDGER_DIR = BARRIERS_ROOT / "ledger"
sys.path.insert(0, str(TOOLS_DIR))

import safe_runner  # noqa: E402
import system_telemetry  # noqa: E402
from parse_barriers import compute_metrics, write_json  # noqa: E402

MASTER_PATH = LEDGER_DIR / "barriers_master.json"
PENDING_PATH = LEDGER_DIR / "pending_idle_benchmarks.json"
METRICS_PATH = LEDGER_DIR / "global_metrics.json"
AUDITOR_VERSION = "audit_barrier.py/2.0"
VERDICT_CLASSES = (
    "VERIFIED_BROKEN",
    "VERIFIED_PARADIGM_SHIFT",
    "VERIFIED_FRONTIER_LIMIT",
)
STATUS_VALUES = (
    "PENDING",
    "IN_PROGRESS",
    "AWAITING_IDLE_BENCHMARK",
) + VERDICT_CLASSES

LAYER_SCRIPTS = {
    "L2_symbolic": ("verify_symbolic.py", "L2_PASS"),
    "L3_numeric": ("verify_numeric.py", "L3_PASS"),
    "L4_adversarial": ("verify_adversarial.py", "L4_PASS"),
    "L5_axia": ("verify_axia.py", "L5_PASS"),
    "L6_benchmark": ("benchmark_axia.py", "L6_PASS"),
    "L7_regression": ("verify_regression.py", "L7_PASS"),
}

FORBIDDEN_IN_AXIA = re.compile(r"\bTODO\b|\bFIXME\b|\bunimplemented!\s*\(")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read_json_retry(path, timeout_s: float = 15.0):
    deadline = time.time() + timeout_s
    while True:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except PermissionError:
            if time.time() > deadline:
                raise
            time.sleep(0.05)


def load_ledger():
    return _read_json_retry(MASTER_PATH)


def _replace_retry(src, dst, timeout_s: float = 15.0):
    deadline = time.time() + timeout_s
    while True:
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if time.time() > deadline:
                raise
            time.sleep(0.05)


def _acquire_ledger_lock(timeout_s: float = 30.0):
    lock_path = LEDGER_DIR / ".ledger.lock"
    deadline = time.time() + timeout_s
    while True:
        try:
            fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode("ascii"))
            os.close(fd)
            return lock_path
        except FileExistsError:
            try:
                if time.time() - lock_path.stat().st_mtime > 120.0:
                    lock_path.unlink(missing_ok=True)
                    continue
            except OSError:
                pass
            if time.time() > deadline:
                raise RuntimeError(f"ledger lock timeout: {lock_path}")
            time.sleep(0.05)


def save_ledger(ledger, updated_id=None):
    lock_path = _acquire_ledger_lock()
    try:
        if updated_id:
            fresh = load_ledger()
            current = next((it for it in ledger["items"] if it["id"] == updated_id), None)
            target = next((it for it in fresh["items"] if it["id"] == updated_id), None)
            if current is not None and target is not None:
                target.clear()
                target.update(current)
            ledger = fresh
        counts = {"total": len(ledger["items"])}
        for status in STATUS_VALUES:
            counts[status] = 0
        for item in ledger["items"]:
            counts[item["status"]] = counts.get(item["status"], 0) + 1
        ledger["counts"] = counts
        ledger["generated_at"] = ledger.get("generated_at") or now_iso()
        tmp = MASTER_PATH.with_suffix(".json.tmp")
        write_json(tmp, ledger)
        _replace_retry(tmp, MASTER_PATH)
        write_json(METRICS_PATH, compute_metrics(ledger))
    finally:
        try:
            lock_path.unlink(missing_ok=True)
        except OSError:
            pass


def load_pending():
    if PENDING_PATH.exists():
        data = json.loads(PENDING_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("items"), list):
            return data
    data = {"schema": "axia.barriers.pending_idle.v1", "items": []}
    write_json(PENDING_PATH, data)
    return data


def add_pending(entry: dict):
    data = load_pending()
    data["items"] = [x for x in data["items"] if x.get("id") != entry["id"]]
    data["items"].append(entry)
    write_json(PENDING_PATH, data)


def remove_pending(barrier_id: str):
    data = load_pending()
    before = len(data["items"])
    data["items"] = [x for x in data["items"] if x.get("id") != barrier_id]
    if len(data["items"]) != before:
        write_json(PENDING_PATH, data)


def append_attempt(barrier_dir: Path, line: str):
    path = barrier_dir / "attempts.log"
    with path.open("a", encoding="utf-8") as fh:
        fh.write(line.rstrip() + "\n")


def marker_on_line(stdout: str, marker: str) -> bool:
    return any(line.strip() == marker for line in stdout.splitlines())


def check_l1(spec_path: Path, item: dict):
    reasons = []
    if not spec_path.exists():
        return False, {"passed": False, "reasons": ["spec.md missing"]}
    text = spec_path.read_text(encoding="utf-8")
    if item["text"] not in text:
        reasons.append("exact barrier text not found in spec.md")
    for required in ("## L1", "## Mecanismo"):
        if required not in text:
            reasons.append(f"missing required section {required!r}")
    if len(text.strip()) < 400:
        reasons.append("spec.md too short (<400 chars)")
    info = {
        "passed": not reasons,
        "artifact": "spec.md",
        "sha256": sha256_file(spec_path),
        "bytes": spec_path.stat().st_size,
        "reasons": reasons,
    }
    return info["passed"], info


def run_layer(layer: str, barrier_dir: Path, manifest: dict, item: dict, no_exec: bool):
    default_script, default_marker = LAYER_SCRIPTS[layer]
    cfg = manifest.get("layers", {}).get(layer, {})
    script_name = cfg.get("script", default_script)
    marker = cfg.get("marker", default_marker)
    timeout = float(cfg.get("timeout", 180.0))
    heavy = bool(cfg.get("heavy", False))
    script_path = barrier_dir / script_name
    raw_dir = barrier_dir / "raw_outputs"
    raw_dir.mkdir(parents=True, exist_ok=True)
    out_path = raw_dir / f"{layer}.out.txt"
    err_path = raw_dir / f"{layer}.err.txt"
    meta_path = raw_dir / f"{layer}.meta.json"
    record = {
        "layer": layer,
        "script": script_name,
        "script_sha256": None,
        "marker": marker,
        "marker_found": False,
        "exit_code": None,
        "status": None,
        "elapsed_s": None,
        "output_path": str(out_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "output_sha256": None,
        "meta_path": str(meta_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "reasons": [],
    }
    if not script_path.exists():
        record["status"] = "MISSING_SCRIPT"
        record["reasons"].append(f"{script_name} missing")
        return False, record

    record["script_sha256"] = sha256_file(script_path)

    if no_exec:
        if not (meta_path.exists() and out_path.exists()):
            record["status"] = "NO_EVIDENCE"
            record["reasons"].append("--no-exec but raw output/meta missing")
            return False, record
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        stdout = out_path.read_text(encoding="utf-8", errors="replace")
        record["exit_code"] = meta.get("exit_code")
        record["status"] = meta.get("status")
        record["elapsed_s"] = meta.get("elapsed_s")
        record["marker_found"] = marker_on_line(stdout, marker)
        record["output_sha256"] = sha256_file(out_path)
        if record["exit_code"] != 0 or not record["marker_found"]:
            record["reasons"].append("stored evidence does not prove pass")
            return False, record
        return True, record

    cmd = [sys.executable, "-X", "utf8", str(script_path)]
    res = safe_runner.run_command(
        cmd,
        cwd=str(barrier_dir),
        timeout=timeout,
        stdout_path=str(out_path),
        stderr_path=str(err_path),
        meta_path=str(meta_path),
        heavy=heavy,
        label=f"{item['id']}:{layer}",
    )
    stdout = out_path.read_text(encoding="utf-8", errors="replace") if out_path.exists() else ""
    record["exit_code"] = res.exit_code
    record["status"] = res.status
    record["elapsed_s"] = res.elapsed_s
    record["marker_found"] = marker_on_line(stdout, marker)
    record["output_sha256"] = sha256_file(out_path) if out_path.exists() else None
    if res.exit_code != 0:
        record["reasons"].append(f"exit_code={res.exit_code} status={res.status}")
    if not record["marker_found"]:
        record["reasons"].append(f"marker {marker!r} not found on its own line")
    if res.status == "REFUSED_LOW_MEMORY":
        record["resources"] = {"refused": True}
    else:
        record["max_child_rss_bytes"] = res.max_child_rss_bytes
    return not record["reasons"], record


def check_axia_sources(barrier_dir: Path, manifest: dict, item: dict):
    cfg = manifest.get("layers", {}).get("L5_axia", {})
    sources = cfg.get("axia_sources", [])
    reasons = []
    files = []
    if not sources:
        reasons.append("L5_axia.axia_sources is empty (Layer 5 requires real Axia code)")
    for rel in sources:
        path = (REPO_ROOT / rel).resolve()
        try:
            path.relative_to(REPO_ROOT.resolve())
        except ValueError:
            reasons.append(f"axia source outside repo: {rel}")
            continue
        if not path.exists():
            reasons.append(f"axia source missing: {rel}")
            continue
        if path.suffix != ".ax":
            reasons.append(f"axia source is not .ax: {rel}")
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        if not text.strip():
            reasons.append(f"axia source empty: {rel}")
            continue
        bad = FORBIDDEN_IN_AXIA.search(text)
        if bad:
            reasons.append(f"forbidden token {bad.group(0)!r} in {rel}")
        files.append({
            "path": rel.replace("\\", "/"),
            "sha256": sha256_file(path),
            "bytes": path.stat().st_size,
        })
    info = {
        "passed": not reasons,
        "source_count": len(files),
        "files": files,
        "reasons": reasons,
    }
    return info["passed"], info


def write_report_md(barrier_dir: Path, item: dict, report: dict):
    l = item["text"]
    ts = report["finished_at"]
    verdict = report["verdict"]
    pts = [
        '<p align="center">',
        '  <a href="#axia-pt"><img alt="Português (BR)" src="https://img.shields.io/badge/Portugu%C3%AAs%20(BR)-D97757?style=for-the-badge&labelColor=141413"></a>',
        '  <a href="#axia-en"><img alt="English" src="https://img.shields.io/badge/English-262624?style=for-the-badge&labelColor=141413"></a>',
        '  <a href="#axia-zh"><img alt="简体中文" src="https://img.shields.io/badge/%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-262624?style=for-the-badge&labelColor=141413"></a>',
        '  <a href="#axia-ja"><img alt="日本語" src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-262624?style=for-the-badge&labelColor=141413"></a>',
        "</p>",
        "",
        '<a id="axia-pt"></a>',
        "",
        f"# {item['id']} — Relatório de auditoria",
        "",
        f"**Veredito:** `{verdict}` · **Gerado por:** `{AUDITOR_VERSION}` · **Data:** {ts}",
        "",
        f"**Barreira:** {l}",
        "",
        "| Camada | Prova | Exit | Marcador |",
        "|---|---|---:|---|",
    ]
    for key in ("L1_formalization", "L2_symbolic", "L3_numeric", "L4_adversarial",
                "L5_axia", "L6_benchmark", "L7_regression"):
        layer = report["layers"][key]
        script = layer.get("script", "spec.md") if key != "L1_formalization" else "spec.md"
        exit_code = layer.get("exit_code", "-") if key != "L1_formalization" else "-"
        mark = layer.get("marker", "manual check") if key != "L1_formalization" else "seções obrigatórias"
        ptxt = "PASS" if layer.get("passed") else "FAIL"
        pts.append(f"| {key} | `{script}` ({ptxt}) | {exit_code} | {mark} |")
    pts += [
        "",
        "O relatório completo, com hashes SHA-256 de todos os scripts, fontes Axia e "
        "saídas brutas, está em [`proof_report.json`](proof_report.json).",
        "",
        '<a id="axia-en"></a>',
        "",
        "# Audit report (English)",
        "",
        f"**Verdict:** `{verdict}` · **Generated by:** `{AUDITOR_VERSION}` · **Date:** {ts}",
        "",
        f"**Barrier:** {l}",
        "",
        "All seven layers are listed in the table above; every script hash, Axia source "
        "hash and raw exit code is stored in `proof_report.json`.",
        "",
        '<a id="axia-zh"></a>',
        "",
        "# 审计报告（简体中文）",
        "",
        f"**结论：** `{verdict}` · **生成者：** `{AUDITOR_VERSION}` · **日期：** {ts}",
        "",
        f"**障碍：** {l}",
        "",
        "七层验证的结果见上表；所有脚本、Axia 源码与原始输出的 SHA-256 哈希均保存在 `proof_report.json` 中。",
        "",
        '<a id="axia-ja"></a>',
        "",
        "# 監査レポート（日本語）",
        "",
        f"**判定：** `{verdict}` · **生成元：** `{AUDITOR_VERSION}` · **日時：** {ts}",
        "",
        f"**障壁：** {l}",
        "",
        "7 層の検証結果は上の表のとおりです。スクリプト、Axia ソース、生出力の SHA-256 は `proof_report.json` に保存されています。",
        "",
    ]
    (barrier_dir / "REPORT.md").write_text("\n".join(pts), encoding="utf-8")


def audit(barrier_id: str, no_exec: bool = False, verbose: bool = False):
    ledger = load_ledger()
    item = next((it for it in ledger["items"] if it["id"] == barrier_id), None)
    if item is None:
        print(f"STATUS: FAIL unknown barrier {barrier_id}")
        return 1
    barrier_dir = REPO_ROOT / item["barrier_dir"]
    barrier_dir.mkdir(parents=True, exist_ok=True)
    (barrier_dir / "raw_outputs").mkdir(parents=True, exist_ok=True)
    manifest_path = barrier_dir / "manifest.json"
    started_at = now_iso()
    report = {
        "schema": "axia.barriers.proof_report.v1",
        "barrier_id": item["id"],
        "order": item["order"],
        "source_line": item["source_line"],
        "barrier_text": item["text"],
        "ledger_sha256": sha256_file(MASTER_PATH),
        "auditor": AUDITOR_VERSION,
        "started_at": started_at,
        "layers": {},
        "verdict": "FAIL",
    }
    reasons = []

    # L1
    l1_ok, l1_info = check_l1(barrier_dir / "spec.md", item)
    report["layers"]["L1_formalization"] = l1_info
    if not l1_ok:
        reasons.append("L1: " + "; ".join(l1_info["reasons"]))

    manifest = {}
    verdict_class = None
    if not manifest_path.exists():
        reasons.append("manifest.json missing")
        l1_info["passed"] = False
    else:
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception as exc:
            reasons.append(f"manifest.json invalid: {exc}")
        if manifest.get("id") != item["id"]:
            reasons.append("manifest id mismatch")
        verdict_class = manifest.get("classification")
        if verdict_class not in VERDICT_CLASSES:
            reasons.append(
                "manifest classification must be one of " + ", ".join(VERDICT_CLASSES)
            )
    report["classification"] = verdict_class

    all_layers_ok = l1_ok and manifest_path.exists() and not reasons
    awaiting = False

    # L2..L7
    for layer in ("L2_symbolic", "L3_numeric", "L4_adversarial", "L5_axia",
                  "L6_benchmark", "L7_regression"):
        if layer == "L6_benchmark":
            classification = str(manifest.get("layers", {}).get(layer, {}).get("classification", "A")).upper()
            report["layers"]["L6_benchmark"] = {"classification": classification}
            if classification not in ("A", "B"):
                report["layers"][layer].update({"passed": False, "reasons": ["classification must be A or B"]})
                reasons.append("L6: invalid classification")
                all_layers_ok = False
                continue
            if classification == "B":
                gate = system_telemetry.idle_gate(min_seconds=45.0)
                report["layers"][layer]["idle_gate"] = {
                    "idle_clean": gate.get("idle_clean", False),
                    "reasons": gate.get("reasons", []),
                    "cpu_avg_percent": gate.get("cpu_avg_percent"),
                    "ram_available_gb": gate.get("ram_available_gb"),
                    "timestamp": gate.get("timestamp"),
                }
                if not gate.get("idle_clean", False):
                    awaiting = True
                    report["layers"][layer].update({
                        "passed": False,
                        "reasons": ["Type B benchmark deferred: PC not in clean idle window"],
                    })
                    add_pending({
                        "id": item["id"],
                        "barrier_dir": item["barrier_dir"],
                        "added_at": now_iso(),
                        "reason": "; ".join(gate.get("reasons", [])),
                        "classification": "B",
                    })
                    continue
        ok, rec = run_layer(layer, barrier_dir, manifest, item, no_exec)
        if layer == "L5_axia":
            ax_ok, ax_info = check_axia_sources(barrier_dir, manifest, item)
            rec["axia_sources"] = ax_info
            ok = ok and ax_ok
            if not ax_ok:
                rec["reasons"].extend(ax_info["reasons"])
        rec["passed"] = ok
        report["layers"][layer] = rec
        if not ok:
            reasons.append(f"{layer}: " + "; ".join(rec.get("reasons", ["failed"])))
            all_layers_ok = False
        if verbose:
            print(f"[audit] {layer}: passed={ok} exit={rec.get('exit_code')} reasons={rec.get('reasons')}")

    if awaiting and not reasons:
        # All non-deferred layers passed; only Type B is waiting for a clean window.
        item["status"] = "AWAITING_IDLE_BENCHMARK"
        report["verdict"] = "AWAITING_IDLE_BENCHMARK"
        report["finished_at"] = now_iso()
        report["reasons"] = ["Type B benchmark deferred (idle window gate failed)"]
        item["pending_reason"] = "Type B benchmark deferred (idle window gate failed)"
        save_ledger(ledger, item["id"])
        append_attempt(barrier_dir, f"{now_iso()} {item['id']} AWAITING_IDLE_BENCHMARK")
        print("STATUS: AWAITING_IDLE_BENCHMARK")
        return 2

    if not all_layers_ok or reasons:
        report["verdict"] = "FAIL"
        report["finished_at"] = now_iso()
        report["reasons"] = reasons
        report["files"] = {
            "manifest.json": sha256_file(manifest_path) if manifest_path.exists() else None,
            "spec.md": sha256_file(barrier_dir / "spec.md") if (barrier_dir / "spec.md").exists() else None,
        }
        write_json(barrier_dir / "proof_report.json", report)
        item["attempts"] = int(item.get("attempts", 0)) + 1
        item["last_failure_at"] = report["finished_at"]
        item["last_failure_reasons"] = reasons[:8]
        save_ledger(ledger, item["id"])
        append_attempt(barrier_dir, f"{now_iso()} {item['id']} FAIL " + " | ".join(reasons[:8]))
        for reason in reasons[:12]:
            print("FAIL:", reason)
        print("STATUS: FAIL")
        return 1

    # All 7 layers passed: collect file hashes and emit final artifacts.
    files = {"manifest.json": sha256_file(manifest_path), "spec.md": sha256_file(barrier_dir / "spec.md")}
    for layer, rec in report["layers"].items():
        if isinstance(rec, dict) and rec.get("script_sha256"):
            files[rec["script"]] = rec["script_sha256"]
        if isinstance(rec, dict) and rec.get("axia_sources"):
            for f in rec["axia_sources"].get("files", []):
                files[f["path"]] = f["sha256"]
        if isinstance(rec, dict) and rec.get("output_sha256"):
            files[rec["output_path"]] = rec["output_sha256"]
    raw_dir = barrier_dir / "raw_outputs"
    for raw in sorted(raw_dir.glob("*.txt")):
        files[str(raw.relative_to(REPO_ROOT)).replace("\\", "/")] = sha256_file(raw)
        err = raw_dir / raw.name.replace(".out.txt", ".err.txt")
        if err.exists():
            files[str(err.relative_to(REPO_ROOT)).replace("\\", "/")] = sha256_file(err)
    report["files"] = files
    report["finished_at"] = now_iso()
    report["verdict"] = f"{verdict_class} (7/7 PASS)"
    report["reasons"] = []
    write_json(barrier_dir / "proof_report.json", report)
    write_report_md(barrier_dir, item, report)
    report_sha = sha256_file(barrier_dir / "proof_report.json")

    item["status"] = verdict_class
    item["verification_class"] = verdict_class
    item["verified"] = True
    item["verified_at"] = report["finished_at"]
    item["attempts"] = int(item.get("attempts", 0)) + 1
    item["proof_report"] = f"{item['barrier_dir']}/proof_report.json"
    item["proof_report_sha256"] = report_sha
    item["report_md_sha256"] = sha256_file(barrier_dir / "REPORT.md")
    item.pop("last_failure_at", None)
    item.pop("last_failure_reasons", None)
    item.pop("pending_reason", None)
    remove_pending(item["id"])
    save_ledger(ledger, item["id"])
    append_attempt(
        barrier_dir,
        f"{now_iso()} {item['id']} {verdict_class} proof_report_sha256={report_sha}",
    )
    print(f"STATUS: {verdict_class} (7/7 PASS) proof_report_sha256={report_sha}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Audit an Axia barrier (7 layers)")
    ap.add_argument("barrier_id", help="e.g. B-0001")
    ap.add_argument("--no-exec", action="store_true", help="reuse stored raw outputs")
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args(argv)
    return audit(args.barrier_id.strip().upper(), no_exec=args.no_exec, verbose=args.verbose)


if __name__ == "__main__":
    sys.exit(main())
