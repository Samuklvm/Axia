#!/usr/bin/env python3
"""B-0059 L5 — real Axia implementation check (b0059_overdraw_cliff, src/mecanismo.ax)."""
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
TEST_REL = "axia/testes/b0059_overdraw_cliff.ax"
SRC_REL = "axia_barriers/barriers/B-0059/src/mecanismo.ax"
EXPECTED_TEST = [
    'BITS 4579122615220895966 4577130366860935335 4580794639632952046 4580296577542961888 4633092771548465281 4611650834055299072 4571153621781053440 4575230640451719402 4616207279229767696',
    'CLIFF 7 8 7',
    'AXIA-OK',
]
EXPECTED_SRC = [
    'MECANISMO 4580794639632952046 4575230640451719402 4616207279229767696 4611650834055299072 8',
    'B0059-MECANISMO-OK',
]
SRC_MARKER = "B0059-MECANISMO-OK"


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
    log = mv.EvidenceLog("B-0059:L5_axia")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l5"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0059_"))
    try:
        def build_run(src: Path, name: str, final: str):
            exe = tmp / f"{name}.exe"
            b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.build.out.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
                meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0059:build:{name}")
            if b.exit_code != 0 or not exe.exists():
                raise mv.VerificationError(f"build failed for {src}: {b.stderr_tail}")
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.out.txt"), stderr_path=str(outdir / f"{name}.run.err.txt"),
                meta_path=str(outdir / f"{name}.run.meta.json"), label=f"B-0059:run:{name}")
            text = (outdir / f"{name}.run.out.txt").read_text("utf-8", "replace")
            lines = text.strip().splitlines()
            if r.exit_code != 0 or not lines or lines[-1] != final:
                raise mv.VerificationError(f"run failed for {src}: rc={r.exit_code} out={text!r}")
            return exe, lines

        test_src = REPO / TEST_REL
        exe, lines = build_run(test_src, "b0059_overdraw_cliff", "AXIA-OK")
        for expected in EXPECTED_TEST:
            if expected not in lines:
                raise mv.VerificationError(f"unexpected test output: {lines!r}")
        log.add({"kind": "axia_positive", "label": "b0059_overdraw_cliff.ax: 1080p, L=7 cabe (16.096 ms), L=8 estoura (17.824 ms), early-Z 7.4425 ms", "source": TEST_REL,
                  "source_sha256": sha256_file(test_src), "binary_sha256": sha256_file(exe),
                  "stdout_lines": lines, "passed": True})

        mec_src = REPO / SRC_REL
        exe2, lines2 = build_run(mec_src, "mecanismo", SRC_MARKER)
        for expected in EXPECTED_SRC:
            if expected not in lines2:
                raise mv.VerificationError(f"unexpected mecanismo output: {lines2!r}")
        log.add({"kind": "axia_mechanism", "label": "src/mecanismo.ax: ordenacao frente-para-tras soma 255/128 camadas efetivas", "source": SRC_REL,
                  "source_sha256": sha256_file(mec_src), "binary_sha256": sha256_file(exe2),
                  "stdout_lines": lines2, "passed": True})

        neg = tmp / "negativo.ax"
        neg.write_text("""fn principais() -> Unit {
    let valor = 1.0;
    afirmar(valor > 1.0, "controle negativo deve falhar");
    imprimir("AXIA-OK");
}
""", encoding="utf-8")
        b = safe_runner.run_command([str(axia), "build", str(neg), "-o", str(tmp / "negativo.exe")], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / "negativo.build.out.txt"), stderr_path=str(outdir / "negativo.build.err.txt"),
            meta_path=str(outdir / "negativo.build.meta.json"), label="B-0059:neg")
        neg_ok = b.exit_code == 0
        if neg_ok:
            rr = safe_runner.run_command([str(tmp / "negativo.exe")], cwd=str(REPO), timeout=60,
                stdout_path=str(outdir / "negativo.run.out.txt"), stderr_path=str(outdir / "negativo.run.err.txt"),
                meta_path=str(outdir / "negativo.run.meta.json"), label="B-0059:neg-run")
            neg_ok = rr.exit_code == 0
        if neg_ok:
            raise mv.VerificationError("negative control was not rejected")
        log.add({"kind": "negative_control", "label": "asserção impossível é rejeitada em runtime pelo binário Axia", "passed": True})
        log.add({"kind": "axia_compiler", "label": "compilador nativo Axia usado",
                  "path": str(axia.relative_to(REPO)).replace("\\", "/"), "sha256": sha256_file(axia), "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L5_PASS")


if __name__ == "__main__":
    main()
