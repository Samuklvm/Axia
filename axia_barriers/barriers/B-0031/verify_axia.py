#!/usr/bin/env python3
"""B-0031 L5 — real Axia implementation check (test + mecanismo)."""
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
EXPECTED_BITS = "BITS 4760304806130614272 4774941504919568384 4780852479430492160 4653858815446351872 4600662126584572587 4627246817682128896 4659898415073722368 4855015363357704192 4675332969384703569 4580317559186201714 4675332969384703569 4682463922000725176 4746794007248502784 4753549406689558528 4834043553447411712 4698935564626296832 4694431964998926336 4688543612465315840 4694431964998926336"
EXPECTED_TBW = "TBW 13970 16"
EXPECTED_MEC = "MECANISMO 4746794007248502784 4834043553447411712 4694431964998926336 0"
TEST_SOURCE = "axia/testes/b0031_tbw_wear.ax"
MEC_SOURCE = "axia_barriers/barriers/B-0031/src/mecanismo.ax"
REQUIRED_TOKENS = ["afirmar(", "bits_f64(", "escrita_token", "taxa_host", "taxa_nand",
                   "vida_s", "dwpd", "modelo_q", "instalacao", "razao_hora"]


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
    log = mv.EvidenceLog("B-0031:L5_axia")
    axia = axia_binary()
    test_src = REPO / TEST_SOURCE
    mec_src = REPO / MEC_SOURCE
    for src in (test_src, mec_src):
        if not src.exists():
            raise mv.VerificationError(f"missing Axia source {src}")
    text = test_src.read_text(encoding="utf-8", errors="replace")
    if "afirmar(" not in text:
        raise mv.VerificationError("Axia test source has no afirmar invariants")
    for tok in REQUIRED_TOKENS:
        if tok not in text:
            raise mv.VerificationError(f"Axia test source lost required token {tok}")

    outdir = BARRIER_DIR / "raw_outputs" / "axia_l5"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0031_"))
    try:
        def build_run(src: Path, name: str, final: str):
            exe = tmp / f"{name}.exe"
            b = safe_runner.run_command(
                [str(axia), "build", str(src), "-o", str(exe)],
                cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.build.out.txt"),
                stderr_path=str(outdir / f"{name}.build.err.txt"),
                meta_path=str(outdir / f"{name}.build.meta.json"),
                label=f"B-0031:build:{name}",
            )
            if b.exit_code != 0 or not exe.exists():
                raise mv.VerificationError(f"Axia build failed for {src}: {b.stdout_tail} {b.stderr_tail}")
            r = safe_runner.run_command(
                [str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.out.txt"),
                stderr_path=str(outdir / f"{name}.run.err.txt"),
                meta_path=str(outdir / f"{name}.run.meta.json"),
                label=f"B-0031:run:{name}",
            )
            out_text = (outdir / f"{name}.run.out.txt").read_text("utf-8", "replace")
            lines = [l.rstrip("\r") for l in out_text.strip().splitlines()]
            if r.exit_code != 0 or not lines or lines[-1] != final:
                raise mv.VerificationError(
                    f"Axia run failed for {src}: rc={r.exit_code} out={out_text!r} err={r.stderr_tail}"
                )
            return exe, lines

        exe, lines = build_run(test_src, "teste", "AXIA-OK")
        for exp in (EXPECTED_BITS, EXPECTED_TBW):
            if exp not in lines:
                raise mv.VerificationError(f"expected line missing: {exp!r} in {lines!r}")
        log.add({
            "kind": "axia_positive",
            "label": "b0031_tbw_wear.ax compilado e executado com invariantes e bits f64 fixos",
            "source": TEST_SOURCE,
            "source_sha256": sha256_file(test_src),
            "binary_sha256": sha256_file(exe),
            "stdout_lines": lines,
            "passed": True,
        })

        exe2, lines2 = build_run(mec_src, "mecanismo", "B0031-MECANISMO-OK")
        if EXPECTED_MEC not in lines2:
            raise mv.VerificationError(f"unexpected mecanismo output: {lines2!r}")
        log.add({
            "kind": "axia_mechanism",
            "label": "src/mecanismo.ax: pesos int4 (2 GiB) residentes em RAM, zero swap",
            "source": MEC_SOURCE,
            "source_sha256": sha256_file(mec_src),
            "binary_sha256": sha256_file(exe2),
            "stdout_lines": lines2,
            "passed": True,
        })

        # Negative control: impossible assertion must be rejected.
        neg = tmp / "negativo.ax"
        neg.write_text(
            'fn principais() -> Unit {\n'
            '    let P = 100.0;\n'
            '    afirmar(P > 100.0, "teto violado");\n'
            '    imprimir("AXIA-OK");\n'
            '}\n',
            encoding="utf-8",
        )
        b = safe_runner.run_command(
            [str(axia), "build", str(neg), "-o", str(tmp / "negativo.exe")],
            cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / "negativo.build.out.txt"),
            stderr_path=str(outdir / "negativo.build.err.txt"),
            meta_path=str(outdir / "negativo.build.meta.json"),
            label="B-0031:neg",
        )
        neg_ok = b.exit_code == 0
        if neg_ok:
            rr = safe_runner.run_command(
                [str(tmp / "negativo.exe")], cwd=str(REPO), timeout=60,
                stdout_path=str(outdir / "negativo.run.out.txt"),
                stderr_path=str(outdir / "negativo.run.err.txt"),
                meta_path=str(outdir / "negativo.run.meta.json"),
                label="B-0031:neg-run",
            )
            neg_ok = rr.exit_code == 0
        if neg_ok:
            raise mv.VerificationError("negative control over-claim was not rejected")
        log.add({
            "kind": "negative_control",
            "label": "asserção impossível P>teto é rejeitada pelo programa Axia",
            "passed": True,
        })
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
