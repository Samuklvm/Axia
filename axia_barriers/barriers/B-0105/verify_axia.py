#!/usr/bin/env python3
"""B-0105 L5 — real Axia implementation check (volumetric particle overdraw)."""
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
EXPECTED_BITS = (
    "BITS 4727110763762679807 4588040318943841851 4625841365404317392 "
    "4632618520796987391 4719561303251746816 4580379587891293581 "
    "4633786751901499392 4614696893581099007 4606332207022573368 "
    "4606402270757462235 4623704092835839999 4610479282544200874"
)
EXPECTED_FILL = "FILL 2000 2073600 4 0 181 0"
EXPECTED_MEC = (
    "MECANISMO 4719561303251746816 4580379587891293581 4633786751901499392 "
    "4614696893581099007 364 361"
)
NEG_SOURCE = """fn principais() -> Unit {
    let frag = 109350000.0;
    let orcamento = 2000000000.0 / 60.0;
    afirmar(frag <= orcamento, "baseline deveria caber no orcamento de 60 fps");
    imprimir("AXIA-OK");
}
"""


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
    log = mv.EvidenceLog("B-0105:L5_axia")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l5"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0105_"))
    try:
        def build_run(src: Path, name: str, final="AXIA-OK"):
            exe = tmp / f"{name}.exe"
            b = safe_runner.run_command(
                [str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.build.out.txt"),
                stderr_path=str(outdir / f"{name}.build.err.txt"),
                meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0105:build:{name}")
            if b.exit_code != 0 or not exe.exists():
                raise mv.VerificationError(f"build failed for {src}: {b.stderr_tail}")
            r = safe_runner.run_command(
                [str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.out.txt"),
                stderr_path=str(outdir / f"{name}.run.err.txt"),
                meta_path=str(outdir / f"{name}.run.meta.json"), label=f"B-0105:run:{name}")
            text = (outdir / f"{name}.run.out.txt").read_text("utf-8", "replace")
            lines = text.strip().splitlines()
            if r.exit_code != 0 or not lines or lines[-1] != final:
                raise mv.VerificationError(f"run failed for {src}: rc={r.exit_code} out={text!r}")
            return exe, lines

        test_src = REPO / "axia" / "testes" / "b0105_particle_overdraw.ax"
        exe, lines = build_run(test_src, "b0105_particle_overdraw")
        if EXPECTED_BITS not in lines or EXPECTED_FILL not in lines:
            raise mv.VerificationError(f"unexpected test output: {lines!r}")
        log.add({"kind": "axia_positive",
                 "label": "axia/testes/b0105_particle_overdraw.ax compilou e retornou AXIA-OK com bits e varreduras fixos",
                 "source": "axia/testes/b0105_particle_overdraw.ax", "source_sha256": sha256_file(test_src),
                 "binary_sha256": sha256_file(exe), "stdout_lines": lines, "passed": True})

        mec_src = BARRIER_DIR / "src" / "mecanismo.ax"
        exe2, lines2 = build_run(mec_src, "mecanismo", final="B0105-MECANISMO-OK")
        if EXPECTED_MEC not in lines2 or lines2[-1] != "B0105-MECANISMO-OK":
            raise mv.VerificationError(f"unexpected mecanismo output: {lines2!r}")
        log.add({"kind": "axia_mechanism",
                 "label": "src/mecanismo.ax: clamp de 128 px limita 32.768.000 fragmentos em 400 distancias",
                 "source": "axia_barriers/barriers/B-0105/src/mecanismo.ax", "source_sha256": sha256_file(mec_src),
                 "binary_sha256": sha256_file(exe2), "stdout_lines": lines2, "passed": True})

        neg = tmp / "negativo.ax"
        neg.write_text(NEG_SOURCE, encoding="utf-8")
        b = safe_runner.run_command(
            [str(axia), "build", str(neg), "-o", str(tmp / "negativo.exe")], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / "negativo.build.out.txt"), stderr_path=str(outdir / "negativo.build.err.txt"),
            meta_path=str(outdir / "negativo.build.meta.json"), label="B-0105:neg")
        neg_ok = b.exit_code == 0
        if neg_ok:
            rr = safe_runner.run_command(
                [str(tmp / "negativo.exe")], cwd=str(REPO), timeout=60,
                stdout_path=str(outdir / "negativo.run.out.txt"), stderr_path=str(outdir / "negativo.run.err.txt"),
                meta_path=str(outdir / "negativo.run.meta.json"), label="B-0105:neg-run")
            neg_ok = rr.exit_code == 0
        if neg_ok:
            raise mv.VerificationError("negative control over-claim was not rejected")
        log.add({"kind": "negative_control",
                 "label": "afirmar que o baseline de 109.35M fragmentos cabe no orcamento e rejeitada", "passed": True})
        log.add({"kind": "axia_compiler", "label": "compilador nativo Axia usado",
                 "path": str(axia.relative_to(REPO)).replace("\\", "/"),
                 "sha256": sha256_file(axia), "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L5_PASS")


if __name__ == "__main__":
    main()
