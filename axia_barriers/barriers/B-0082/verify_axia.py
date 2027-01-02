#!/usr/bin/env python3
"""B-0082 L5 - real Axia implementation check (test + mecanismo)."""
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
TEST_REL = "axia/testes/b0082_io_double_copy.ax"
EXPECTED_TEST = "BITS 4590709049761238078 4581701850506497086 4593701492114090286 4592220207035756366 4608083138725491506 4599676419421066582 4746734656527095120 4747659116741132284 4737786807993761792"
EXPECTED_MEC = "MECANISMO 4608083138725491506 4599676419421066582 4593701492114090286 4592220207035756366"
MEC_MARKER = "B0082-MECANISMO-OK"
NEEDLES = ['t_buf', 't_dir', 'copias_buf', 'BITS']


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
    log = mv.EvidenceLog("B-0082:L5_axia")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l5"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_0082"))
    try:
        def build_run(src: Path, name: str, final="AXIA-OK"):
            exe = tmp / f"{name}.exe"
            if exe.exists():
                exe.unlink()
            b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.build.out.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
                meta_path=str(outdir / f"{name}.build.meta.json"), label="B-0082:build:" + name)
            if b.exit_code != 0 or not exe.exists():
                raise mv.VerificationError(f"build failed for {src}: {b.stderr_tail}")
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.out.txt"), stderr_path=str(outdir / f"{name}.run.err.txt"),
                meta_path=str(outdir / f"{name}.run.meta.json"), label="B-0082:run:" + name)
            text = (outdir / f"{name}.run.out.txt").read_text("utf-8", "replace")
            lines = text.strip().splitlines()
            if r.exit_code != 0 or not lines or lines[-1] != final:
                raise mv.VerificationError(f"run failed for {src}: rc={r.exit_code} out={text!r}")
            return exe, lines

        test_src = REPO / "axia" / "testes" / "b0082_io_double_copy.ax"
        test_text = test_src.read_text(encoding="utf-8")
        for needle in NEEDLES:
            if needle not in test_text:
                raise mv.VerificationError(f"b0082_io_double_copy.ax lost expected computation {needle!r}")
        exe, lines = build_run(test_src, "b0082_io_double_copy")
        if EXPECTED_TEST not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"unexpected test output: {lines!r}")
        log.add({"kind": "axia_positive", "label": "b0082_io_double_copy.ax compilou e retornou AXIA-OK com BITS fixos",
                 "source": TEST_REL, "source_sha256": sha256_file(test_src),
                 "binary_sha256": sha256_file(exe), "stdout_lines": lines, "passed": True})

        mec_src = BARRIER_DIR / "src" / "mecanismo.ax"
        exe2, lines2 = build_run(mec_src, "mecanismo", final=MEC_MARKER)
        if EXPECTED_MEC not in lines2 or lines2[-1] != MEC_MARKER:
            raise mv.VerificationError(f"unexpected mecanismo output: {lines2!r}")
        log.add({"kind": "axia_mechanism", "label": "src/mecanismo.ax compilou e fixou o mecanismo B-0082",
                 "source": f"axia_barriers/barriers/B-0082/src/mecanismo.ax", "source_sha256": sha256_file(mec_src),
                 "binary_sha256": sha256_file(exe2), "stdout_lines": lines2, "passed": True})

        neg = tmp / "negativo.ax"
        neg.write_text('fn principais() -> Unit {\n    afirmar(1 == 2, "barreira de copia dupla impossivel");\n    imprimir("AXIA-OK");\n}\n', encoding="utf-8")
        neg_exe = tmp / "negativo.exe"
        if neg_exe.exists():
            neg_exe.unlink()
        b = safe_runner.run_command([str(axia), "build", str(neg), "-o", str(neg_exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / "negativo.build.out.txt"), stderr_path=str(outdir / "negativo.build.err.txt"),
            meta_path=str(outdir / "negativo.build.meta.json"), label="B-0082:neg")
        neg_ok = b.exit_code == 0
        if neg_ok:
            rr = safe_runner.run_command([str(neg_exe)], cwd=str(REPO), timeout=60,
                stdout_path=str(outdir / "negativo.run.out.txt"), stderr_path=str(outdir / "negativo.run.err.txt"),
                meta_path=str(outdir / "negativo.run.meta.json"), label="B-0082:neg-run")
            neg_ok = rr.exit_code == 0
        if neg_ok:
            raise mv.VerificationError("negative control assertion 1==2 was not rejected")
        log.add({"kind": "negative_control", "label": "assercoes verificaveis e controle negativo 1==2 rejeitado", "passed": True})
        log.add({"kind": "axia_compiler", "label": "compilador nativo Axia usado",
                 "path": str(axia.relative_to(REPO)).replace("\\", "/"), "sha256": sha256_file(axia), "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L5_PASS")


if __name__ == "__main__":
    main()
