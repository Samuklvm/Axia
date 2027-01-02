#!/usr/bin/env python3
"""B-0073 L5 — real Axia implementation check (test + mecanismo)."""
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
TEST_REL = 'axia/testes/b0073_thermal_soak.ax'
MEC_REL = 'axia_barriers/barriers/B-0073/src/mecanismo.ax'
EXPECTED_TEST = ['BITS 4648088805481610563 4652765945850719008 4603833722207475063 4605509936109966830 4664320101771916243 4666150045615792129 4651633372238577680 4644937888879240806 4645360101344306790 4665518107723300864', 'SOAK 10000 8 6 70', 'AXIA-OK']
EXPECTED_MEC = ['MECANISMO 4603833722207475063 4605509936109966830 4651633372238577680 4644937888879240806', 'B0073-MECANISMO-OK']
MEC_MARKER = 'B0073-MECANISMO-OK'


def axia_binary() -> Path:
    machine = platform.machine().lower()
    arm = machine in ("arm64", "aarch64")
    if sys.platform.startswith("win"):
        target, exe = ("windows-arm64" if arm else "windows-x64"), "axia.exe"
    else:
        target, exe = ("linux-arm64" if arm else "linux-x64"), "axia"
    path = REPO / "axia" / "bin" / target / exe
    if not path.exists():
        raise mv.VerificationError(f"Axia native binary not found: {path}")
    return path


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    log = mv.EvidenceLog("B-0073:L5_axia")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l5"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0073_"))
    try:
        def build_run(src: Path, name: str, final: str = "AXIA-OK"):
            exe = tmp / f"{name}.exe"
            b = safe_runner.run_command(
                [str(axia), "build", str(src), "-o", str(exe)],
                cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.build.out.txt"),
                stderr_path=str(outdir / f"{name}.build.err.txt"),
                meta_path=str(outdir / f"{name}.build.meta.json"),
                label=f"B-0073:build:{name}",
            )
            if b.exit_code != 0 or not exe.exists():
                raise mv.VerificationError(f"build failed for {src}: {b.stderr_tail}")
            r = safe_runner.run_command(
                [str(exe)],
                cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.out.txt"),
                stderr_path=str(outdir / f"{name}.run.err.txt"),
                meta_path=str(outdir / f"{name}.run.meta.json"),
                label=f"B-0073:run:{name}",
            )
            text = (outdir / f"{name}.run.out.txt").read_text("utf-8", "replace")
            lines = text.strip().splitlines()
            if r.exit_code != 0 or not lines or lines[-1] != final:
                raise mv.VerificationError(f"run failed for {src}: rc={r.exit_code} out={text!r}")
            return exe, lines

        test_src = REPO / TEST_REL
        exe, lines = build_run(test_src, 'b0073_thermal_soak')
        for expected in EXPECTED_TEST:
            if expected not in lines:
                raise mv.VerificationError(f"test output missing {expected!r}: {lines!r}")
        log.add({
            "kind": "axia_positive",
            "label": "teste Axia real compilado e executado com saida pinada",
            "source": TEST_REL,
            "source_sha256": sha256_file(test_src),
            "binary_sha256": sha256_file(exe),
            "stdout_lines": lines,
            "passed": True,
        })

        mec_src = REPO / MEC_REL
        exe2, lines2 = build_run(mec_src, "mecanismo", final=MEC_MARKER)
        for expected in EXPECTED_MEC:
            if expected not in lines2:
                raise mv.VerificationError(f"mecanismo output missing {expected!r}: {lines2!r}")
        log.add({
            "kind": "axia_mechanism",
            "label": "src/mecanismo.ax compilado e executado com contadores pinados",
            "source": MEC_REL,
            "source_sha256": sha256_file(mec_src),
            "binary_sha256": sha256_file(exe2),
            "stdout_lines": lines2,
            "passed": True,
        })

        neg = tmp / "negativo.ax"
        neg.write_text(
            "fn principais() -> Unit {\n"
            "    let valor = 1.0;\n"
            "    afirmar(valor > 2.0, \"controle negativo: invariante violada\");\n"
            "    imprimir(\"AXIA-OK\");\n"
            "}\n",
            encoding="utf-8",
        )
        b = safe_runner.run_command(
            [str(axia), "build", str(neg), "-o", str(tmp / "negativo.exe")],
            cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / "negativo.build.out.txt"),
            stderr_path=str(outdir / "negativo.build.err.txt"),
            meta_path=str(outdir / "negativo.build.meta.json"),
            label=f"B-0073:neg",
        )
        neg_ok = b.exit_code == 0
        if neg_ok:
            rr = safe_runner.run_command(
                [str(tmp / "negativo.exe")],
                cwd=str(REPO), timeout=60,
                stdout_path=str(outdir / "negativo.run.out.txt"),
                stderr_path=str(outdir / "negativo.run.err.txt"),
                meta_path=str(outdir / "negativo.run.meta.json"),
                label=f"B-0073:neg-run",
            )
            neg_ok = rr.exit_code == 0
        if neg_ok:
            raise mv.VerificationError("negative control over-claim was not rejected")
        log.add({"kind": "negative_control", "label": "asserção impossível é rejeitada pelo programa Axia", "passed": True})
        log.add({
            "kind": "axia_compiler",
            "label": "compilador nativo Axia usado",
            "path": str(axia.relative_to(REPO)).replace("\\", "/"),
            "sha256": sha256_file(axia),
            "passed": True,
        })
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L5_PASS")


if __name__ == "__main__":
    main()
