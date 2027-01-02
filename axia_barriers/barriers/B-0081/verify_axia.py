#!/usr/bin/env python3
"""B-0081 L5 - real Axia implementation check (test + mecanismo)."""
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
TEST_REL = "axia/testes/b0081_mmap_page_waste.ax"
EXPECTED_TEST = "BITS 4681333482977230848 4688247212092686336 4684948677209358336 4603883883916689408 4681491812651630592 4657284964654514176 4582412620849479680 4613187218303178069 4634774785267014770"
EXPECTED_MEC = "MECANISMO 4603883883916689408 4582412620849479680 4634774785267014770 4613187218303178069"
MEC_MARKER = "B0081-MECANISMO-OK"
NEEDLES = ['paginas_para', 'mapeados', 'mapeado_arena', 'BITS']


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
    log = mv.EvidenceLog("B-0081:L5_axia")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l5"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_0081"))
    try:
        def build_run(src: Path, name: str, final="AXIA-OK"):
            exe = tmp / f"{name}.exe"
            if exe.exists():
                exe.unlink()
            b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.build.out.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
                meta_path=str(outdir / f"{name}.build.meta.json"), label="B-0081:build:" + name)
            if b.exit_code != 0 or not exe.exists():
                raise mv.VerificationError(f"build failed for {src}: {b.stderr_tail}")
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.out.txt"), stderr_path=str(outdir / f"{name}.run.err.txt"),
                meta_path=str(outdir / f"{name}.run.meta.json"), label="B-0081:run:" + name)
            text = (outdir / f"{name}.run.out.txt").read_text("utf-8", "replace")
            lines = text.strip().splitlines()
            if r.exit_code != 0 or not lines or lines[-1] != final:
                raise mv.VerificationError(f"run failed for {src}: rc={r.exit_code} out={text!r}")
            return exe, lines

        test_src = REPO / "axia" / "testes" / "b0081_mmap_page_waste.ax"
        test_text = test_src.read_text(encoding="utf-8")
        for needle in NEEDLES:
            if needle not in test_text:
                raise mv.VerificationError(f"b0081_mmap_page_waste.ax lost expected computation {needle!r}")
        exe, lines = build_run(test_src, "b0081_mmap_page_waste")
        if EXPECTED_TEST not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"unexpected test output: {lines!r}")
        log.add({"kind": "axia_positive", "label": "b0081_mmap_page_waste.ax compilou e retornou AXIA-OK com BITS fixos",
                 "source": TEST_REL, "source_sha256": sha256_file(test_src),
                 "binary_sha256": sha256_file(exe), "stdout_lines": lines, "passed": True})

        mec_src = BARRIER_DIR / "src" / "mecanismo.ax"
        exe2, lines2 = build_run(mec_src, "mecanismo", final=MEC_MARKER)
        if EXPECTED_MEC not in lines2 or lines2[-1] != MEC_MARKER:
            raise mv.VerificationError(f"unexpected mecanismo output: {lines2!r}")
        log.add({"kind": "axia_mechanism", "label": "src/mecanismo.ax compilou e fixou o mecanismo B-0081",
                 "source": f"axia_barriers/barriers/B-0081/src/mecanismo.ax", "source_sha256": sha256_file(mec_src),
                 "binary_sha256": sha256_file(exe2), "stdout_lines": lines2, "passed": True})

        neg = tmp / "negativo.ax"
        neg.write_text('fn principais() -> Unit {\n    afirmar(1 == 2, "barreira de paginas impossivel");\n    imprimir("AXIA-OK");\n}\n', encoding="utf-8")
        neg_exe = tmp / "negativo.exe"
        if neg_exe.exists():
            neg_exe.unlink()
        b = safe_runner.run_command([str(axia), "build", str(neg), "-o", str(neg_exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / "negativo.build.out.txt"), stderr_path=str(outdir / "negativo.build.err.txt"),
            meta_path=str(outdir / "negativo.build.meta.json"), label="B-0081:neg")
        neg_ok = b.exit_code == 0
        if neg_ok:
            rr = safe_runner.run_command([str(neg_exe)], cwd=str(REPO), timeout=60,
                stdout_path=str(outdir / "negativo.run.out.txt"), stderr_path=str(outdir / "negativo.run.err.txt"),
                meta_path=str(outdir / "negativo.run.meta.json"), label="B-0081:neg-run")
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
