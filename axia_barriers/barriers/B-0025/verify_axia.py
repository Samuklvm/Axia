#!/usr/bin/env python3
"""B-0025 L5 — real Axia implementation check (test + mecanismo)."""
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
EXPECTED_LINES = ['BITS 4647714815446351872 4593671619917905920 4606056518893174784 4640185359819341824 4663189730158598746 4607182418800017408 4636737291354636288 4666723172467343360 4610334938539176756']
SOURCE_RELPATH = 'axia/testes/b0025_l2p_thrash.ax'
REQUIRED_TOKENS = ['afirmar(', 'bits_f64(', 'tabela_mb', 'hit_rate', 'miss_rate', 'lat_efetiva_us', 'iops', 'hit_axia', 'lat_axia_us', 'iops_axia', 'ganho']
EXPECTED_MEC = 'MECANISMO 4652218415073722368 4607173631288549368 256'
MEC_MARKER = 'B0025-MECANISMO-OK'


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
    log = mv.EvidenceLog("B-0025:L5_axia")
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
    tmp = Path(tempfile.mkdtemp(prefix="axia_25_"))
    try:
        def build_run(src: Path, name: str, final: str):
            exe = tmp / f"{name}.exe"
            b = safe_runner.run_command(
                [str(axia), "build", str(src), "-o", str(exe)],
                cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.build.out.txt"),
                stderr_path=str(outdir / f"{name}.build.err.txt"),
                meta_path=str(outdir / f"{name}.build.meta.json"),
                label=f"B-0025:build:{name}",
            )
            if b.exit_code != 0 or not exe.exists():
                raise mv.VerificationError(f"Axia build failed for {src}: {b.stdout_tail} {b.stderr_tail}")
            r = safe_runner.run_command(
                [str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.out.txt"),
                stderr_path=str(outdir / f"{name}.run.err.txt"),
                meta_path=str(outdir / f"{name}.run.meta.json"),
                label=f"B-0025:run:{name}",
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
            "label": "b0025_l2p_thrash.ax compilado e executado com invariantes e bits f64 fixos",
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
            "label": 'O programa Axia calcula tabela L2P de 512 MB contra 64 MB de SRAM: hit rate de apenas 12.5%, latência efetiva de 170 µs e 5882 IOPS. O mecanismo Axia usa Host Memory Buffer de 512 MB, cobrindo 100% da tabela: latência de 100 µs e 10000 IOPS (ganho 1.7x).',
            "source": "axia_barriers/barriers/B-0025/src/mecanismo.ax",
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
            label="B-0025:neg",
        )
        neg_ok = b.exit_code == 0
        if neg_ok:
            rr = safe_runner.run_command(
                [str(tmp / "negativo.exe")], cwd=str(REPO), timeout=60,
                stdout_path=str(outdir / "negativo.run.out.txt"),
                stderr_path=str(outdir / "negativo.run.err.txt"),
                meta_path=str(outdir / "negativo.run.meta.json"),
                label="B-0025:neg-run",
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
