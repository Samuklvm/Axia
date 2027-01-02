#!/usr/bin/env python3
"""Generate the canonical L7 regression script for a barrier dossier.

Reads the barrier manifest to find the barrier's own Axia test under
axia/testes/, then writes verify_regression.py (ledger check, self-compile
determinism, full CI test suite, bilingual parity, prior barrier recheks).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TEMPLATE = r'''#!/usr/bin/env python3
"""{bid} L7 — global regression before sealing the barrier.

Checks:
1. Ledger integrity: parse_barriers.py --check (811 filtered items vs source hash).
2. Axia Core self-compilation determinism: rebuilding axia/axia.ax reproduces
   the committed seed binary bit for bit.
3. Every language test in the CI list compiles and returns AXIA-OK.
4. PT/EN bilingual pairs produce byte-identical binaries.
5. Prior VERIFIED_* barriers remain intact: every proof report SHA-256 and
   verdict matches the ledger, and a deterministic spread sample re-executes
   symbolic/numeric scripts within the bounded L7 time budget.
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
BARRIER_ID = "{bid}"
REQUIRED_TESTS = {required!r}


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
    return safe_runner.run_command(
        cmd, cwd=str(cwd), timeout=timeout, label=f"{{BARRIER_ID}}:L7"
    )


def main():
    log = mv.EvidenceLog(f"{{BARRIER_ID}}:L7_regression")
    axia = axia_binary()
    tmp = Path(tempfile.mkdtemp(prefix="axia_l7_"))
    try:
        r = run_quick(
            [sys.executable, "-X", "utf8", str(TOOLS / "parse_barriers.py"), "--check"],
            REPO,
        )
        if r.exit_code != 0 or "CHECK OK: 811 items" not in r.stdout_tail:
            raise mv.VerificationError(f"ledger check failed: {{r.stdout_tail}} {{r.stderr_tail}}")
        log.add({{"kind": "ledger_check", "label": "parse_barriers.py --check OK (811 items)", "passed": True}})

        seed_hash = sha256_file(axia)
        rebuilt = tmp / ("axia_rebuild.exe" if sys.platform.startswith("win") else "axia_rebuild")
        r = run_quick(
            [str(axia), "build", str(REPO / "axia" / "axia.ax"), "-o", str(rebuilt)],
            REPO,
            timeout=180,
        )
        if r.exit_code != 0 or not rebuilt.exists():
            raise mv.VerificationError(f"self-compilation failed: {{r.stdout_tail}} {{r.stderr_tail}}")
        rebuilt_hash = sha256_file(rebuilt)
        if rebuilt_hash != seed_hash:
            raise mv.VerificationError(
                f"self-compilation not deterministic: seed={{seed_hash}} rebuilt={{rebuilt_hash}}"
            )
        log.add({{
            "kind": "self_compile_determinism",
            "label": "rebuilding axia/axia.ax reproduces the committed seed binary bit for bit",
            "seed_sha256": seed_hash,
            "rebuilt_sha256": rebuilt_hash,
            "passed": True,
        }})

        workflow = (REPO / ".github" / "workflows" / "axia-core.yml").read_text(encoding="utf-8")
        m = re.search(r"foreach \(\$name in ([^)]*)\)", workflow)
        if not m:
            raise mv.VerificationError("could not find the CI test list in axia-core.yml")
        names = re.findall(r"'([a-z0-9_]+)'", m.group(1))
        for required in REQUIRED_TESTS:
            if required not in names:
                raise mv.VerificationError(f"{{required}} is not registered in the CI test list")
        for removed in (
            "landauer",
            "segunda_lei",
            "koomey",
            "dark_silicon",
            "shannon",
            "shannon_hartley",
            "von_neumann",
            "holevo",
        ):
            if removed in names:
                raise mv.VerificationError(f"removed legacy test still registered: {{removed}}")
        passed = []
        exe_paths = {{}}
        for name in names:
            src = REPO / "axia" / "testes" / f"{{name}}.ax"
            if not src.exists():
                raise mv.VerificationError(f"missing CI test source: {{src}}")
            exe = tmp / (f"teste-{{name}}.exe" if sys.platform.startswith("win") else f"teste-{{name}}")
            b = run_quick([str(axia), "build", str(src), "-o", str(exe)], REPO, timeout=120)
            if b.exit_code != 0 or not exe.exists():
                raise mv.VerificationError(f"build failed for {{name}}: {{b.stdout_tail}} {{b.stderr_tail}}")
            direct = run_quick([str(exe), "olá mundo", str(tmp / "dados ç")], tmp, timeout=120)
            last_line = (
                direct.stdout_tail.strip().splitlines()[-1]
                if direct.stdout_tail.strip()
                else ""
            )
            if direct.exit_code != 0 or last_line != "AXIA-OK":
                raise mv.VerificationError(
                    f"test {{name}} failed: rc={{direct.exit_code}} out={{direct.stdout_tail!r}}"
                )
            passed.append(name)
            exe_paths[name] = exe
        log.add({{
            "kind": "core_language_tests",
            "label": f"{{len(passed)}}/{{len(names)}} language tests compiled and returned AXIA-OK",
            "tests": passed,
            "passed": True,
        }})

        extra = REPO / "axia" / "testes" / "assinaturas_pt.ax"
        extra_exe = tmp / (
            "teste-assinaturas_pt.exe" if sys.platform.startswith("win") else "teste-assinaturas_pt"
        )
        b = run_quick([str(axia), "build", str(extra), "-o", str(extra_exe)], REPO, timeout=120)
        if b.exit_code != 0 or not extra_exe.exists():
            raise mv.VerificationError(
                f"build failed for assinaturas_pt: {{b.stdout_tail}} {{b.stderr_tail}}"
            )
        pairs = [
            ("selector", "seletor"),
            ("signatures", "assinaturas_pt"),
            ("sums", "somas"),
            ("probabilities", "probabilidades"),
        ]
        parity = {{}}
        for a, bname in pairs:
            ha = sha256_file(exe_paths[a])
            hb = sha256_file(exe_paths[bname] if bname in exe_paths else extra_exe)
            if ha != hb:
                raise mv.VerificationError(f"bilingual pair differs: {{a}} vs {{bname}}")
            parity[f"{{a}}/{{bname}}"] = ha
        log.add({{
            "kind": "bilingual_parity",
            "label": "PT/EN pairs produce byte-identical binaries",
            "pairs": sorted(parity.keys()),
            "passed": True,
        }})

        ledger = json.loads(
            (REPO / "axia_barriers" / "ledger" / "barriers_master.json").read_text(encoding="utf-8")
        )
        prior = [
            it
            for it in ledger["items"]
            if str(it["status"]).startswith("VERIFIED_") and it["id"] != BARRIER_ID
        ]
        for item in prior:
            report_path = REPO / item["barrier_dir"] / "proof_report.json"
            if not report_path.exists():
                raise mv.VerificationError(f"missing proof report for {{item['id']}}")
            actual_sha = sha256_file(report_path)
            if actual_sha != item.get("proof_report_sha256"):
                raise mv.VerificationError(
                    f"proof report hash mismatch for {{item['id']}}: {{actual_sha}} != {{item.get('proof_report_sha256')}}"
                )
            report = json.loads(report_path.read_text(encoding="utf-8"))
            verdict = str(report.get("verdict", ""))
            if not verdict.startswith("VERIFIED_") or not verdict.endswith("(7/7 PASS)"):
                raise mv.VerificationError(f"prior barrier {{item['id']}} verdict changed")
        if len(prior) <= 6:
            selected = list(prior)
        else:
            idxs = sorted({{
                0,
                len(prior) // 5,
                (2 * len(prior)) // 5,
                (3 * len(prior)) // 5,
                (4 * len(prior)) // 5,
                len(prior) - 1,
            }})
            selected = [prior[i] for i in idxs]
        rechecked = []
        for item in selected:
            for script_name, marker in (
                ("verify_symbolic.py", "L2_PASS"),
                ("verify_numeric.py", "L3_PASS"),
            ):
                script = REPO / item["barrier_dir"] / script_name
                if not script.exists():
                    raise mv.VerificationError(f"missing prior script {{script}}")
                res = safe_runner.run_command(
                    [sys.executable, "-X", "utf8", str(script)],
                    cwd=str(script.parent),
                    timeout=180,
                    label=f"{{BARRIER_ID}}:L7:recheck:{{item['id']}}:{{script_name}}",
                )
                if res.exit_code != 0 or marker not in res.stdout_tail:
                    raise mv.VerificationError(
                        f"prior barrier {{item['id']}} {{script_name}} regression: rc={{res.exit_code}}"
                    )
            rechecked.append(item["id"])
        log.add({{
            "kind": "prior_barriers_integrity",
            "label": f"{{len(prior)}} prior VERIFIED_* proof reports match ledger SHA-256 and verdict",
            "checked": len(prior),
            "last_id": prior[-1]["id"] if prior else None,
            "passed": True,
        }})
        log.add({{
            "kind": "prior_barriers_reexecuted",
            "label": "deterministic spread sample of prior barriers re-ran symbolic/numeric scripts",
            "rechecked": rechecked,
            "sample_size": len(rechecked),
            "total_prior": len(prior),
            "passed": True,
        }})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L7_PASS")


if __name__ == "__main__":
    main()
'''


def own_test(manifest: dict) -> str | None:
    for rel in manifest.get("layers", {}).get("L5_axia", {}).get("axia_sources", []):
        rel = rel.replace("\\", "/")
        if rel.startswith("axia/testes/") and rel.endswith(".ax"):
            return Path(rel).stem
    return None


def main(argv=None):
    ids = list(sys.argv[1:] if argv is None else argv)
    if not ids:
        print("usage: gen_regression.py B-XXXX [B-YYYY ...]")
        return 2
    for bid in ids:
        bid = bid.strip().upper()
        bdir = REPO / "axia_barriers" / "barriers" / bid
        manifest = json.loads((bdir / "manifest.json").read_text(encoding="utf-8"))
        test = own_test(manifest)
        if not test:
            raise SystemExit(f"{bid}: no axia/testes/*.ax in L5 axia_sources")
        required = ("nucleo", "seletor", "probabilidades", "bremermann", test)
        script = TEMPLATE.format(bid=bid, required=required)
        (bdir / "verify_regression.py").write_text(script, encoding="utf-8", newline="\n")
        print(f"{bid}: verify_regression.py written (own test {test})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
