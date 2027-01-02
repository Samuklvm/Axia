#!/usr/bin/env python3
"""B-0030 L5 — real Axia implementation check (test + mecanismo)."""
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
EXPECTED_LINES = ['BITS 4602678819172646912 4677104761256804352 4643035293958537216 4645716455253131199 4607182418800017408 4681608360884174848 4643035293958537216']
SOURCE_RELPATH = 'axia/testes/b0030_swap_thrashing.ax'
REQUIRED_TOKENS = ['afirmar(', 'bits_f64(', 'residente', 'faults_s', 'stall', 'efetivo_ops', 'residente_axia', 'efetivo_axia_ops', 'ganho_axia']
EXPECTED_MEC = 'MECANISMO 16384 4710765210229538816 4647714815446351872'
MEC_MARKER = 'B0030-MECANISMO-OK'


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
    log = mv.EvidenceLog("B-0030:L5_axia")
    axia = axia_binary()
    test_src = REPO / SOURCE_RELPATH
    if not test_src.exists():
        raise mv.VerificationError(f"missing Axia source {test_src}")
    text = test_src.read_text(encoding="utf-8", errors="replace")
    if "afirmar(" not in text:
        raise mv.VerificationError("Axia source has no afirmar invariants")
    for tok in REQUIRED_TOKENS:
        if tok not in text:
            raise mv.VerificationError(f"Axia source lost required token {tok}")
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l5"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_30_"))
    try:
        def build_run(src: Path, name: str, final: str):
            exe = tmp / f"{name}.exe"
            b = safe_runner.run_command(
                [str(axia), "build", str(src), "-o", str(exe)],
                cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.build.out.txt"),
                stderr_path=str(outdir / f"{name}.build.err.txt"),
                meta_path=str(outdir / f"{name}.build.meta.json"),
                label=f"B-0030:build:{name}",
            )
            if b.exit_code != 0 or not exe.exists():
                raise mv.VerificationError(f"Axia build failed for {src}: {b.stdout_tail} {b.stderr_tail}")
            r = safe_runner.run_command(
                [str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.out.txt"),
                stderr_path=str(outdir / f"{name}.run.err.txt"),
                meta_path=str(outdir / f"{name}.run.meta.json"),
                label=f"B-0030:run:{name}",
            )
            out_text = (outdir / f"{name}.run.out.txt").read_text("utf-8", "replace")
            lines = [l.rstrip("\r") for l in out_text.strip().splitlines()]
            if r.exit_code != 0 or not lines or lines[-1] != final:
                raise mv.VerificationError(
                    f"Axia run failed for {src}: rc={r.exit_code} out={out_text!r} err={r.stderr_tail}"
                )
            return exe, lines

        exe, lines = build_run(test_src, "teste", "AXIA-OK")
        for exp in EXPECTED_LINES:
            if exp not in lines:
                raise mv.VerificationError(f"expected line missing: {exp!r} in {lines!r}")
        log.add({
            "kind": "axia_positive",
            "label": "b0030_swap_thrashing.ax compilado e executado com invariantes e bits f64 fixos",
            "source": SOURCE_RELPATH,
            "source_sha256": sha256_file(test_src),
            "binary_sha256": sha256_file(exe),
            "stdout_lines": lines,
            "passed": True,
        })

        mec_src = BARRIER_DIR / "src" / "mecanismo.ax"
        exe2, lines2 = build_run(mec_src, "mecanismo", MEC_MARKER)
        if EXPECTED_MEC not in lines2:
            raise mv.VerificationError(f"unexpected mecanismo output: {lines2!r}")
        log.add({
            "kind": "axia_mechanism",
            "label": 'O programa Axia calcula residente de 50%, 50000 faults/s contra 200 IOPS de disco: fator de parada 251 e vazão efetiva de apenas 398.4 ops/s. O mecanismo Axia comprime a RAM 2:1 via zRAM, cobrindo 100% do working set: 100000 ops/s (ganho 251x).',
            "source": "axia_barriers/barriers/B-0030/src/mecanismo.ax",
            "source_sha256": sha256_file(mec_src),
            "binary_sha256": sha256_file(exe2),
            "stdout_lines": lines2,
            "passed": True,
        })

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
            label="B-0030:neg",
        )
        neg_ok = b.exit_code == 0
        if neg_ok:
            rr = safe_runner.run_command(
                [str(tmp / "negativo.exe")], cwd=str(REPO), timeout=60,
                stdout_path=str(outdir / "negativo.run.out.txt"),
                stderr_path=str(outdir / "negativo.run.err.txt"),
                meta_path=str(outdir / "negativo.run.meta.json"),
                label="B-0030:neg-run",
            )
            neg_ok = rr.exit_code == 0
        if neg_ok:
            raise mv.VerificationError("negative control over-claim was not rejected")
        log.add({
            "kind": "negative_control",
            "label": "afirmacao impossivel P>teto e rejeitada pelo programa Axia",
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
