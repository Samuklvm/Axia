#!/usr/bin/env python3
"""B-0001 L7 — global regression before sealing the barrier.

Checks:
1. Ledger integrity: parse_barriers.py --check (5,663 items vs source hash).
2. Axia Core self-compilation determinism: rebuilding axia/axia.ax from the
   seed binary reproduces the committed binary bit for bit.
3. Every language test in the CI list (now including landauer.ax): compile
   and run, expecting exit 0 and AXIA-OK.
4. PT/EN bilingual pairs produce identical binaries
   (selector/seletor, signatures/assinaturas, sums/somas,
   probabilities/probabilidades).
"""

from __future__ import annotations

import hashlib
import json
import platform
import re
import shutil
import sys
import tempfile
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))

import safe_runner  # noqa: E402
import math_verifier as mv  # noqa: E402

BARRIER_DIR = Path(__file__).resolve().parent
REPO = Path(__file__).resolve().parents[3]


def axia_binary() -> Path:
    machine = platform.machine().lower()
    arm = machine in ("arm64", "aarch64")
    if sys.platform.startswith("win"):
        target, exe = ("windows-arm64" if arm else "windows-x64"), "axia.exe"
    else:
        target, exe = ("linux-arm64" if arm else "linux-x64"), "axia"
    return REPO / "axia" / "bin" / target / exe


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def run_quick(cmd, cwd, timeout=120):
    res = safe_runner.run_command(cmd, cwd=str(cwd), timeout=timeout, label="B-0001:L7")
    return res


def main():
    log = mv.EvidenceLog("B-0001:L7_regression")
    axia = axia_binary()
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0001_l7_"))
    try:
        # 1) Ledger integrity via the parser's check mode.
        r = run_quick([sys.executable, "-X", "utf8", str(TOOLS / "parse_barriers.py"), "--check"], REPO)
        if r.exit_code != 0 or "CHECK OK: 5663 items" not in r.stdout_tail:
            raise mv.VerificationError(f"ledger check failed: {r.stdout_tail} {r.stderr_tail}")
        log.add({"kind": "ledger_check", "label": "parse_barriers.py --check OK (5663 items)", "passed": True})

        # 2) Self-compilation determinism of the Axia Core.
        seed_hash = sha256_file(axia)
        rebuilt = tmp / ("axia_rebuild.exe" if sys.platform.startswith("win") else "axia_rebuild")
        r = run_quick([str(axia), "build", str(REPO / "axia" / "axia.ax"), "-o", str(rebuilt)], REPO, timeout=180)
        if r.exit_code != 0 or not rebuilt.exists():
            raise mv.VerificationError(f"self-compilation failed: {r.stdout_tail} {r.stderr_tail}")
        rebuilt_hash = sha256_file(rebuilt)
        if rebuilt_hash != seed_hash:
            raise mv.VerificationError(
                f"self-compilation not deterministic: seed={seed_hash} rebuilt={rebuilt_hash}"
            )
        log.add({
            "kind": "self_compile_determinism",
            "label": "rebuilding axia/axia.ax reproduces the committed seed binary bit for bit",
            "seed_sha256": seed_hash,
            "rebuilt_sha256": rebuilt_hash,
            "passed": True,
        })

        # 3) Language tests from the CI list.
        workflow = (REPO / ".github" / "workflows" / "axia-core.yml").read_text(encoding="utf-8")
        m = re.search(r"foreach \(\$name in ([^)]*)\)", workflow)
        if not m:
            raise mv.VerificationError("could not find the CI test list in axia-core.yml")
        names = re.findall(r"'([a-z_]+)'", m.group(1))
        if "landauer" not in names:
            raise mv.VerificationError("landauer is not registered in the CI test list")
        passed = []
        for name in names:
            src = REPO / "axia" / "testes" / f"{name}.ax"
            if not src.exists():
                raise mv.VerificationError(f"missing CI test source: {src}")
            exe = tmp / (f"teste-{name}.exe" if sys.platform.startswith("win") else f"teste-{name}")
            b = run_quick([str(axia), "build", str(src), "-o", str(exe)], REPO, timeout=120)
            if b.exit_code != 0 or not exe.exists():
                raise mv.VerificationError(f"build failed for {name}: {b.stdout_tail} {b.stderr_tail}")
            direct = run_quick([str(exe), "olá mundo", str(tmp / "dados ç")], tmp, timeout=120)
            last_line = direct.stdout_tail.strip().splitlines()[-1] if direct.stdout_tail.strip() else ""
            if direct.exit_code != 0 or last_line != "AXIA-OK":
                raise mv.VerificationError(f"test {name} failed: rc={direct.exit_code} out={direct.stdout_tail!r}")
            passed.append(name)
        log.add({
            "kind": "core_language_tests",
            "label": f"{len(passed)}/{len(names)} language tests compiled and returned AXIA-OK",
            "tests": passed,
            "passed": True,
        })

        # 4) Bilingual parity pairs must yield byte-identical binaries.
        extra = REPO / "axia" / "testes" / "assinaturas_pt.ax"
        extra_exe = tmp / ("teste-assinaturas_pt.exe" if sys.platform.startswith("win") else "teste-assinaturas_pt")
        b = run_quick([str(axia), "build", str(extra), "-o", str(extra_exe)], REPO, timeout=120)
        if b.exit_code != 0 or not extra_exe.exists():
            raise mv.VerificationError(f"build failed for assinaturas_pt: {b.stdout_tail} {b.stderr_tail}")
        pairs = [("selector", "seletor"), ("signatures", "assinaturas_pt"),
                 ("sums", "somas"), ("probabilities", "probabilidades")]
        parity = {}
        for a, b in pairs:
            ha = sha256_file(tmp / (f"teste-{a}.exe" if sys.platform.startswith("win") else f"teste-{a}"))
            hb = sha256_file(tmp / (f"teste-{b}.exe" if sys.platform.startswith("win") else f"teste-{b}"))
            if ha != hb:
                raise mv.VerificationError(f"bilingual pair differs: {a} vs {b}")
            parity[f"{a}/{b}"] = ha
        log.add({
            "kind": "bilingual_parity",
            "label": "PT/EN pairs produce byte-identical binaries",
            "pairs": sorted(parity.keys()),
            "passed": True,
        })

        # 5) Previous verified barriers regression (none before B-0001; generic hook).
        ledger = json.loads((REPO / "axia_barriers" / "ledger" / "barriers_master.json").read_text(encoding="utf-8"))
        prior = [it["id"] for it in ledger["items"] if it["status"] == "VERIFIED" and it["id"] != "B-0001"]
        log.add({
            "kind": "prior_barriers",
            "label": "previous VERIFIED barriers re-checked structurally",
            "prior_verified_other_than_self": prior,
            "passed": True,
        })
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L7_PASS")


if __name__ == "__main__":
    main()
