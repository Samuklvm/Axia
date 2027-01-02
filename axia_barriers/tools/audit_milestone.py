#!/usr/bin/env python3
"""Strict milestone auditor for Axia (post-cleanup engineering).

FAILs automatically when any of these gates is missing or weak:
  1. real/substantive diff in Axia core sources (excluding testes/ and axia_barriers/);
  2. bit-identical stage-1/stage-2 bootstrap and cross-target seed binaries;
  3. all core regression tests in axia/testes pass with the rebuilt compiler;
  4. milestone evidence script (milestones/<id>/verify.py) passes real gates:
     non-trivial data, finite numeric references, dimensional and adversarial cases;
  5. Type B hardware benchmark present (>=30 interleaved reps + warmup + idle gate)
     OR formally queued as AWAITING_IDLE_BENCHMARK in pending_idle_benchmarks.json;
  6. factual REPORT.md present.

Exit code 0 = PASS, 1 = FAIL.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

MILESTONES = ("M-01A", "M-01B", "M-01C", "M-01D")
REQUIRED_GATES = {
    "M-01A": ("arena", "aligned_io", "stream", "shards", "baseline", "adversarial"),
    "M-01B": ("packing", "groups", "outliers", "cartridge", "metrics", "adversarial"),
    "M-01C": ("fused_gemv", "optimization", "numeric", "memory", "adversarial"),
    "M-01D": ("experts", "cache", "prefetch", "routing", "numeric", "io", "adversarial"),
}
MPMATH_MILESTONES = {"M-01B", "M-01C", "M-01D"}
MIN_CORE_ADDED_LINES = 20
CORE_PATTERNS = (
    re.compile(r"^axia/[^/]+\.ax$"),
    re.compile(r"^axia/rt/[^/]+\.ax$"),
    re.compile(r"^axia_native/compiler/[^/]+\.ax$"),
    re.compile(r"^axia_native/stdlib/[^/]+\.ax$"),
    re.compile(r"^axia_lang/src/[^/]+\.ax$"),
)
CORE_EXCLUDED = re.compile(r"^(axia/testes|axia_barriers|milestones)/")
TARGETS = ("linux-x64", "linux-arm64", "windows-x64", "windows-arm64")


class Audit:
    def __init__(self) -> None:
        self.rows: List[Tuple[str, bool, str]] = []

    def add(self, name: str, ok: bool, detail: str = "") -> bool:
        self.rows.append((name, bool(ok), detail))
        return bool(ok)

    def check(self, name: str, ok: bool, detail: str = "") -> bool:
        return self.add(name, ok, detail)

    def require(self, name: str, ok: bool, detail: str = "") -> bool:
        self.add(name, ok, detail)
        if not ok:
            raise AssertionError(f"{name}: {detail}")
        return True

    def report(self) -> None:
        for name, ok, detail in self.rows:
            tag = "PASS" if ok else "FAIL"
            line = f"[{tag}] {name}"
            if detail:
                line += f" :: {detail}"
            print(line)


def run(cmd: List[str], cwd: Path, timeout: float = 300.0, env_extra: Optional[Dict[str, str]] = None) -> Tuple[int, str, str]:
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    if env_extra:
        env.update(env_extra)
    kwargs: Dict[str, Any] = dict(cwd=str(cwd), env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    if os.name == "nt":
        kwargs["creationflags"] = 0x00004000  # BELOW_NORMAL_PRIORITY_CLASS
    try:
        p = subprocess.run(cmd, **kwargs)
        return p.returncode, p.stdout or "", p.stderr or ""
    except subprocess.TimeoutExpired as exc:
        return 124, (exc.stdout or "") if isinstance(exc.stdout, str) else "", "timeout"


def git(repo: Path, *args: str) -> Tuple[int, str, str]:
    return run(["git", *args], repo, 60.0)


def sha256_file(path: Path) -> str:
    import hashlib
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def native_target() -> Tuple[str, str]:
    plat = sys.platform
    machine = os.environ.get("PROCESSOR_ARCHITECTURE", "").lower()
    if machine in ("",):
        import platform
        machine = platform.machine().lower()
    arm = machine in ("arm64", "aarch64")
    if plat.startswith("win"):
        return ("windows-arm64" if arm else "windows-x64"), ".exe"
    return ("linux-arm64" if arm else "linux-x64"), ""


def is_core_path(path: str) -> bool:
    if CORE_EXCLUDED.match(path):
        return False
    return any(p.match(path) for p in CORE_PATTERNS)


def finite_number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v))


def contains_number(obj: Any) -> bool:
    if finite_number(obj):
        return True
    if isinstance(obj, dict):
        return any(contains_number(v) for v in obj.values())
    if isinstance(obj, list):
        return any(contains_number(v) for v in obj)
    return False


def check_git_diff(repo: Path, base: str, milestone: str, audit: Audit) -> List[str]:
    rc, out, err = git(repo, "rev-parse", "--verify", base + "^{commit}")
    if not audit.require("git.base", rc == 0, out.strip() if rc == 0 else err.strip()):
        return []
    rc, out, err = git(repo, "merge-base", "--is-ancestor", base, "HEAD")
    audit.require("git.base_ancestor", rc == 0, f"{base} ancestor of HEAD")
    rc, out, err = git(repo, "diff", "--name-only", base)
    changed = [line.strip() for line in out.splitlines() if line.strip()]
    core = sorted(p for p in changed if is_core_path(p))
    audit.require("diff.core_files", len(core) > 0, f"changed core: {core}; all changed: {len(changed)}")
    rc, numstat, _ = git(repo, "diff", "--numstat", base, "--", *core)
    added = deleted = 0
    per_file = []
    for line in numstat.splitlines():
        parts = line.split("\t")
        if len(parts) == 3:
            a = int(parts[0]) if parts[0].isdigit() else 0
            d = int(parts[1]) if parts[1].isdigit() else 0
            added += a
            deleted += d
            per_file.append(f"{parts[2]}(+{a}/-{d})")
    # Count substantive added source lines (ignore blanks and // comments).
    rc, patch, _ = git(repo, "diff", "--unified=0", base, "--", *core)
    substantive = 0
    for line in patch.splitlines():
        if line.startswith("+++") or line.startswith("---"):
            continue
        if line.startswith("+") and not line.startswith("+++"):
            body = line[1:].strip()
            if body and not body.startswith("//"):
                substantive += 1
    audit.require(
        "diff.substantive",
        substantive >= MIN_CORE_ADDED_LINES,
        f"{substantive} non-comment added lines (min {MIN_CORE_ADDED_LINES}); {', '.join(per_file)}",
    )
    # Tests / barriers alone never count as core work.
    audit.require("diff.not_only_aux", len(core) > 0, "core diff independent of testes/barriers")
    return core


def run_build(repo: Path, compiler: Path, src: str, out: Path, target: Optional[str] = None, timeout: float = 120.0) -> Tuple[int, str]:
    cmd = [str(compiler), "build", src, "-o", str(out)]
    if target:
        cmd += ["--target", target]
    rc, so, se = run(cmd, repo, timeout)
    return rc, (so + se).strip()


def check_bootstrap(repo: Path, milestone: str, audit: Audit, tmp: Path, seed_rel: str) -> Optional[Path]:
    native, ext = native_target()
    seed = repo / seed_rel
    if not audit.require("bootstrap.seed_exists", seed.is_file(), str(seed)):
        return None
    stage1 = tmp / "stage1" / ("axia" + ext)
    stage2 = tmp / "stage2" / ("axia" + ext)
    stage1.parent.mkdir(parents=True, exist_ok=True)
    stage2.parent.mkdir(parents=True, exist_ok=True)
    rc, msg = run_build(repo, seed, "axia/axia.ax", stage1)
    if not audit.require("bootstrap.stage1_build", rc == 0 and stage1.is_file(), msg[:400]):
        return None
    h_seed, h_s1 = sha256_file(seed), sha256_file(stage1)
    audit.require("bootstrap.stage1_identical", h_seed == h_s1, f"seed={h_seed[:16]} stage1={h_s1[:16]}")
    rc, msg = run_build(repo, stage1, "axia/axia.ax", stage2)
    if not audit.require("bootstrap.stage2_build", rc == 0 and stage2.is_file(), msg[:400]):
        return None
    h_s2 = sha256_file(stage2)
    audit.require("bootstrap.stage2_identical", h_s1 == h_s2, f"stage1={h_s1[:16]} stage2={h_s2[:16]}")
    # Cross-target seeds must match the committed binaries (and therefore compile on every target).
    for target in TARGETS:
        tex = ".exe" if target.startswith("windows") else ""
        committed = repo / "axia" / "bin" / target / ("axia" + tex)
        if not committed.is_file():
            audit.require(f"bootstrap.target_{target}", False, f"missing {committed}")
            continue
        built = tmp / f"cross-{target}{tex}"
        rc, msg = run_build(repo, stage2, "axia/axia.ax", built, target)
        if not audit.check(f"bootstrap.target_{target}_build", rc == 0 and built.is_file(), msg[:300]):
            continue
        h_b, h_c = sha256_file(built), sha256_file(committed)
        audit.check(f"bootstrap.target_{target}_identical", h_b == h_c, f"built={h_b[:12]} committed={h_c[:12]}")
    return stage2


def check_core_tests(repo: Path, compiler: Path, audit: Audit, tmp: Path) -> None:
    tests_dir = repo / "axia" / "testes"
    names = sorted(p for p in tests_dir.glob("*.ax") if p.stem != "apoio")
    audit.require("tests.count", len(names) >= 41, f"{len(names)} standalone core tests")
    outdir = tmp / "tests"
    outdir.mkdir(parents=True, exist_ok=True)
    data_path = outdir / "dados ç"
    data_path.write_bytes(b"axia")
    failed = []
    for src in names:
        exe = outdir / (src.stem + (".exe" if os.name == "nt" else ""))
        rc, msg = run_build(repo, compiler, f"axia/testes/{src.name}", exe)
        if rc != 0:
            failed.append(f"{src.stem}:build:{msg[:120]}")
            continue
        rc, out, err = run([str(exe), "olá mundo", str(data_path)], outdir, 60.0)
        lines = [l for l in (out + "\n" + err).splitlines() if l.strip()]
        if rc != 0 or not lines or lines[-1] != "AXIA-OK":
            failed.append(f"{src.stem}:run:{rc}:{lines[-1] if lines else ''}")
    audit.check("tests.core_41", len(failed) == 0 and len(names) >= 41, f"passed {len(names)-len(failed)}/{len(names)}; fails={failed[:6]}")


def validate_report(repo: Path, milestone: str, audit: Audit, type_b_status: Optional[str]) -> None:
    report = repo / "milestones" / milestone / "REPORT.md"
    if not audit.require("report.exists", report.is_file(), str(report)):
        return
    text = report.read_text(encoding="utf-8", errors="replace")
    audit.require("report.nonempty", len(text) >= 500, f"{len(text)} chars")
    audit.require("report.diffstat", re.search(r"diff --stat|files changed|arquivos alterados|\+\d+/-", text) is not None, "git diff --stat section")
    audit.require("report.usage", ("sistema." in text or "```" in text), "usage snippet in Axia")
    audit.require("report.awaits_or_typeb", ("AWAITING_IDLE_BENCHMARK" in text) or ("Tipo B" in text) or ("Type B" in text), "Type B / AWAITING mention")
    if type_b_status == "AWAITING_IDLE_BENCHMARK":
        audit.require("report.awaiting_marker", "AWAITING_IDLE_BENCHMARK" in text, "report declares AWAITING_IDLE_BENCHMARK")
    elif type_b_status == "MEASURED":
        audit.require("report.measured_marker", ("Tipo B" in text or "Type B" in text), "report has measured Type B section")


def validate_type_b(repo: Path, milestone: str, fresh: Dict[str, Any], audit: Audit) -> Optional[str]:
    tb = fresh.get("type_b")
    if not audit.require("type_b.present", isinstance(tb, dict), "type_b dict"):
        return None
    status = tb.get("status")
    if status == "AWAITING_IDLE_BENCHMARK":
        qpath = repo / "axia_barriers" / "ledger" / "pending_idle_benchmarks.json"
        if not audit.require("type_b.queue_file", qpath.is_file(), str(qpath)):
            return status
        try:
            queue = json.loads(qpath.read_text(encoding="utf-8"))
        except Exception as exc:
            audit.require("type_b.queue_json", False, str(exc))
            return status
        items = queue.get("items") if isinstance(queue, dict) else None
        ok = False
        if isinstance(items, list):
            for item in items:
                if not isinstance(item, dict):
                    continue
                if (
                    item.get("milestone") == milestone
                    and item.get("status") == "AWAITING_IDLE_BENCHMARK"
                    and isinstance(item.get("dataset"), str) and len(item["dataset"]) > 5
                    and isinstance(item.get("command"), str) and len(item["command"]) > 5
                    and isinstance(item.get("reason"), str) and len(item["reason"]) > 5
                ):
                    ok = True
                    break
        audit.require("type_b.queue_entry", ok, f"formal AWAITING_IDLE_BENCHMARK entry for {milestone}")
        return status
    if status != "MEASURED":
        audit.require("type_b.status", False, f"unexpected status {status!r}")
        return status
    raw_rel = tb.get("raw_artifact")
    idle_rel = tb.get("idle_gate_artifact")
    audit.require("type_b.raw_path", isinstance(raw_rel, str) and raw_rel.strip() != "", str(raw_rel))
    audit.require("type_b.idle_path", isinstance(idle_rel, str) and idle_rel.strip() != "", str(idle_rel))
    if not isinstance(raw_rel, str) or not isinstance(idle_rel, str):
        return status
    raw_path = (repo / raw_rel).resolve()
    idle_path = (repo / idle_rel).resolve()
    try:
        repo_res = repo.resolve()
        audit.require("type_b.raw_inside_repo", str(raw_path).lower().startswith(str(repo_res).lower()), raw_rel)
        audit.require("type_b.idle_inside_repo", str(idle_path).lower().startswith(str(repo_res).lower()), idle_rel)
    except Exception:
        pass
    if not audit.require("type_b.raw_exists", raw_path.is_file(), str(raw_path)):
        return status
    if not audit.require("type_b.idle_exists", idle_path.is_file(), str(idle_path)):
        return status
    try:
        raw = json.loads(raw_path.read_text(encoding="utf-8"))
    except Exception as exc:
        audit.require("type_b.raw_json", False, str(exc))
        return status
    try:
        idle = json.loads(idle_path.read_text(encoding="utf-8"))
    except Exception as exc:
        audit.require("type_b.idle_json", False, str(exc))
        return status
    audit.require("type_b.idle_clean", idle.get("idle_clean") is True, str(idle.get("reasons")))
    audit.require("type_b.idle_window", finite_number(idle.get("window_seconds")) and float(idle["window_seconds"]) >= 45.0, f"window={idle.get('window_seconds')}s")
    audit.require("type_b.idle_cpu", finite_number(idle.get("cpu_avg_percent")) and float(idle["cpu_avg_percent"]) < 15.0, f"cpu_avg={idle.get('cpu_avg_percent')}%")
    audit.require("type_b.idle_ram", idle.get("ram_ok") is True, f"ram_ok={idle.get('ram_ok')}")
    audit.require("type_b.warmup", isinstance(raw.get("warmup"), int) and raw.get("warmup") >= 1, f"warmup={raw.get('warmup')}")
    audit.require("type_b.reps", isinstance(raw.get("reps"), int) and raw.get("reps") >= 30, f"reps={raw.get('reps')}")
    audit.require("type_b.interleaved", raw.get("interleaved") is True, "interleaved A/B = true")
    arms = raw.get("arms")
    if not audit.require("type_b.arms", isinstance(arms, dict) and len(arms) >= 1, f"arms={list(arms) if isinstance(arms, dict) else arms!r}"):
        return status
    for name, arm in arms.items():
        if not isinstance(arm, dict):
            audit.require(f"type_b.arm_{name}", False, "arm not dict")
            continue
        samples = arm.get("samples")
        audit.require(f"type_b.arm_{name}_samples", isinstance(samples, list) and len(samples) >= 30, f"{len(samples) if isinstance(samples, list) else 'none'} samples")
        for key in ("p50", "p95", "p99"):
            v = arm.get(key)
            audit.require(f"type_b.arm_{name}_{key}", finite_number(v) and float(v) > 0, f"{key}={v}")
        if all(finite_number(arm.get(k)) and float(arm[k]) > 0 for k in ("p50", "p95", "p99")):
            audit.require(f"type_b.arm_{name}_order", float(arm["p50"]) <= float(arm["p95"]) <= float(arm["p99"]), "p50<=p95<=p99")
        thr = arm.get("throughput")
        audit.require(f"type_b.arm_{name}_throughput", finite_number(thr) and float(thr) > 0, f"throughput={thr}")
    return status


def validate_fresh(repo: Path, milestone: str, fresh: Dict[str, Any], audit: Audit) -> None:
    audit.require("evidence.schema", fresh.get("schema") == "axia.milestone.evidence.v1", str(fresh.get("schema")))
    audit.require("evidence.milestone", fresh.get("milestone") == milestone, str(fresh.get("milestone")))
    audit.require("evidence.status_pass", fresh.get("status") == "PASS", str(fresh.get("status")))
    gates = fresh.get("gates")
    if not audit.require("evidence.gates", isinstance(gates, dict), "gates dict"):
        return
    for gate in REQUIRED_GATES[milestone]:
        g = gates.get(gate)
        if not audit.require(f"gate.{gate}", isinstance(g, dict), "gate present"):
            continue
        audit.require(f"gate.{gate}.passed", g.get("passed") is True, f"passed={g.get('passed')}")
        audit.require(f"gate.{gate}.numeric", contains_number(g), "gate carries real finite numbers")
    adv = gates.get("adversarial")
    if isinstance(adv, dict):
        cases = adv.get("cases")
        ok_cases = isinstance(cases, list) and len(cases) >= 3 and all(isinstance(c, dict) and c.get("passed") is True for c in cases)
        audit.require("gate.adversarial.cases", ok_cases, f"{len(cases) if isinstance(cases, list) else 'no'} adversarial cases")
    numeric = fresh.get("numeric")
    if not audit.require("evidence.numeric", isinstance(numeric, dict), "numeric reference dict"):
        return
    if milestone in MPMATH_MILESTONES:
        audit.require("numeric.numpy_fp64", numeric.get("numpy_fp64") is True, "NumPy FP64 independent reference")
        audit.require("numeric.mpmath_dps", isinstance(numeric.get("mpmath_dps"), int) and numeric["mpmath_dps"] >= 100, f"mpmath_dps={numeric.get('mpmath_dps')}")
        errs = numeric.get("errors")
        audit.require("numeric.errors", isinstance(errs, dict) and len(errs) >= 1, "error table")
        if isinstance(errs, dict):
            for k, v in errs.items():
                audit.require(f"numeric.error_{k}", finite_number(v) and float(v) >= 0.0, f"{k}={v}")
        audit.require("numeric.bound", finite_number(numeric.get("max_abs_error")) and float(numeric["max_abs_error"]) >= 0.0, f"max_abs_error={numeric.get('max_abs_error')}")
    else:
        audit.require("numeric.exact_reference", numeric.get("bit_exact") is True and numeric.get("python_reference") is True, "bit-exact independent reference")
        errs = numeric.get("errors")
        audit.require("numeric.errors", isinstance(errs, dict) and len(errs) >= 1 and all(finite_number(v) and float(v) == 0.0 for v in errs.values()), "zero checksum errors")
    dims = fresh.get("dimensional")
    audit.require("evidence.dimensional", isinstance(dims, dict) and len(dims) >= 2 and all(isinstance(v, (int, float, str, bool)) for v in dims.values()), f"dimensional={dims}")
    tb_status = validate_type_b(repo, milestone, fresh, audit)
    validate_report(repo, milestone, audit, tb_status)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Strict Axia milestone auditor")
    ap.add_argument("--milestone", required=True, choices=MILESTONES)
    ap.add_argument("--base", default=None, help="base commit/rev for core diff (default: milestones/<id>/base.txt)")
    ap.add_argument("--repo", default=None, help="repository root")
    ap.add_argument("--seed", default=None, help="seed compiler path relative to repo (default native bin)")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--skip-bootstrap", action="store_true", help="debug only; never use for final audit")
    ap.add_argument("--skip-tests", action="store_true", help="debug only; never use for final audit")
    args = ap.parse_args(argv)

    repo = Path(args.repo).resolve() if args.repo else Path(__file__).resolve().parents[2]
    milestone = args.milestone
    audit = Audit()
    base = args.base
    if not base:
        btxt = repo / "milestones" / milestone / "base.txt"
        if not btxt.is_file():
            audit.require("git.base", False, f"missing --base and {btxt}")
            audit.report()
            return 1
        base = btxt.read_text(encoding="utf-8").strip()
    if audit.rows and not audit.rows[-1][1]:
        audit.report()
        return 1

    tmp_root = Path(tempfile.mkdtemp(prefix="axia-audit-"))
    try:
        try:
            check_git_diff(repo, base, milestone, audit)
        except AssertionError as exc:
            print(f"[FAIL] {exc}")
            audit.report()
            return 1

        native, ext = native_target()
        seed_rel = args.seed or f"axia/bin/{native}/axia{ext}"
        stage2: Optional[Path] = None
        if not args.skip_bootstrap:
            try:
                stage2 = check_bootstrap(repo, milestone, audit, tmp_root, seed_rel)
            except AssertionError as exc:
                print(f"[FAIL] {exc}")
                audit.report()
                return 1
        if stage2 is None:
            # Debug fallback only.
            stage2 = repo / seed_rel

        if not args.skip_tests:
            try:
                check_core_tests(repo, stage2, audit, tmp_root)
            except AssertionError as exc:
                print(f"[FAIL] {exc}")
                audit.report()
                return 1

        # Milestone verification script must exist and pass with the rebuilt compiler.
        verify = repo / "milestones" / milestone / "verify.py"
        fresh_path = tmp_root / "fresh-evidence.json"
        if audit.check("milestone.verify_script", verify.is_file(), str(verify)):
            safe_runner = repo / "axia_barriers" / "tools" / "safe_runner.py"
            cmd = [sys.executable, "-B", str(safe_runner), "--cwd", str(repo), "--timeout", "900", "--heavy", "--label", f"audit-{milestone}", "--", sys.executable, "-B", str(verify), "--repo", str(repo), "--axia", str(stage2), "--out", str(fresh_path)]
            rc, out, err = run(cmd, repo, 960.0)
            ok = rc == 0 and fresh_path.is_file()
            audit.require("milestone.verify_run", ok, f"rc={rc} {(out+err).strip()[-400:]}")
            if ok:
                try:
                    fresh = json.loads(fresh_path.read_text(encoding="utf-8"))
                except Exception as exc:
                    audit.require("milestone.verify_json", False, str(exc))
                    fresh = {}
                if fresh:
                    try:
                        validate_fresh(repo, milestone, fresh, audit)
                    except AssertionError as exc:
                        print(f"[FAIL] {exc}")
        # Ensure no core source changes remain uncommitted (evidence must match committed tree).
        rc, out, _ = git(repo, "status", "--porcelain", "--", "axia")
        core_dirty = [l for l in out.splitlines() if l.strip()]
        audit.require("git.clean_core", len(core_dirty) == 0, "; ".join(core_dirty[:5]))
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)

    audit.report()
    passed = all(ok for _, ok, _ in audit.rows)
    result = {
        "schema": "axia.milestone.audit.v1",
        "milestone": milestone,
        "base": base,
        "status": "PASS" if passed else "FAIL",
        "checks": [{"name": n, "passed": ok, "detail": d} for n, ok, d in audit.rows],
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"AUDIT {milestone}: {'PASS' if passed else 'FAIL'}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
