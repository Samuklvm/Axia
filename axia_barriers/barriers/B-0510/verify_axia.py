#!/usr/bin/env python3
"""B-0510 L5 — real Axia implementation check."""
from __future__ import annotations
import hashlib
import platform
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
EXPECTED_LINES = ['BITS 4616189618054758400 4617315517961601024 -4604930618986332160 4608308318706860032 4615626668101337088 4608308318706860032 4619848792751996928']
SOURCE_RELPATH = 'axia/testes/b0510_info_bottleneck.ax'
REQUIRED_TOKENS = ['afirmar(', 'bits_f64(', 'relevancia_base', 'complexidade_base', 'objetivo_base', 'complexidade_axia', 'relevancia_axia', 'objetivo_axia', 'ganho']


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


def main():
    log = mv.EvidenceLog("B-0510:L5_axia")
    axia = axia_binary()
    src = REPO / SOURCE_RELPATH
    if not src.exists():
        raise mv.VerificationError(f"missing Axia source {src}")
    text = src.read_text(encoding="utf-8", errors="replace")
    if "afirmar(" not in text:
        raise mv.VerificationError("Axia source has no afirmar invariants")
    for tok in REQUIRED_TOKENS:
        if tok not in text:
            raise mv.VerificationError(f"Axia source lost required token {tok}")
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l5"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_l5_"))
    try:
        exe = tmp / "programa.exe"
        b = safe_runner.run_command(
            [str(axia), "build", str(src), "-o", str(exe)],
            cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / "build.out.txt"),
            stderr_path=str(outdir / "build.err.txt"),
            meta_path=str(outdir / "build.meta.json"),
            label="B-0510:build",
        )
        if b.exit_code != 0 or not exe.exists():
            raise mv.VerificationError(f"Axia build failed: {b.stdout_tail} {b.stderr_tail}")
        r = safe_runner.run_command(
            [str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / "run.out.txt"),
            stderr_path=str(outdir / "run.err.txt"),
            meta_path=str(outdir / "run.meta.json"),
            label="B-0510:run",
        )
        out_text = (outdir / "run.out.txt").read_text("utf-8", "replace")
        lines = [l.rstrip("\r") for l in out_text.strip().splitlines()]
        if r.exit_code != 0 or not lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"Axia test failed: rc={r.exit_code} out={out_text!r} err={r.stderr_tail}")
        for exp in EXPECTED_LINES:
            if exp not in lines:
                raise mv.VerificationError(f"expected line missing: {exp!r} in {lines!r}")
        log.add({
            "kind": "axia_positive",
            "label": "programa Axia compilado e executado com invariantes e bits f64 fixos",
            "source": SOURCE_RELPATH,
            "source_sha256": sha256_file(src),
            "binary_sha256": sha256_file(exe),
            "stdout_lines": lines,
            "passed": True,
        })
        log.add({
            "kind": "axia_compiler",
            "label": "compilador nativo Axia usado",
            "path": str(axia.relative_to(REPO)).replace("\\\\", "/"),
            "sha256": sha256_file(axia),
            "passed": True,
        })
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L5_PASS")


if __name__ == "__main__":
    main()
