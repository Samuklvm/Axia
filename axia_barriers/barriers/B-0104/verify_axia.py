#!/usr/bin/env python3
"""B-0104 L5 — real Axia implementation check (texture atlas bleeding)."""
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
    "BITS 4593390144941195264 4606091703265263616 4608378687451037696 "
    "4598456694521987072 4670232813583204352 4671429082234224640"
)
EXPECTED_ATLAS = "ATLAS 4096 496 0 496 4096 5184"
EXPECTED_MEC = "MECANISMO 4604930618986332160 0 1 0 0 0 17 4608378687451037696"
NEG_SOURCE = """fn principais() -> Unit {
    let s = 16;
    let bleed = 496;
    afirmar(bleed == 0, "sangramento sem gutter deve ser zero");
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
    log = mv.EvidenceLog("B-0104:L5_axia")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l5"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0104_"))
    try:
        def build_run(src: Path, name: str, final="AXIA-OK"):
            exe = tmp / f"{name}.exe"
            b = safe_runner.run_command(
                [str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.build.out.txt"),
                stderr_path=str(outdir / f"{name}.build.err.txt"),
                meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0104:build:{name}")
            if b.exit_code != 0 or not exe.exists():
                raise mv.VerificationError(f"build failed for {src}: {b.stderr_tail}")
            r = safe_runner.run_command(
                [str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.out.txt"),
                stderr_path=str(outdir / f"{name}.run.err.txt"),
                meta_path=str(outdir / f"{name}.run.meta.json"), label=f"B-0104:run:{name}")
            text = (outdir / f"{name}.run.out.txt").read_text("utf-8", "replace")
            lines = text.strip().splitlines()
            if r.exit_code != 0 or not lines or lines[-1] != final:
                raise mv.VerificationError(f"run failed for {src}: rc={r.exit_code} out={text!r}")
            return exe, lines

        test_src = REPO / "axia" / "testes" / "b0104_texture_bleed.ax"
        exe, lines = build_run(test_src, "b0104_texture_bleed")
        if EXPECTED_BITS not in lines or EXPECTED_ATLAS not in lines:
            raise mv.VerificationError(f"unexpected test output: {lines!r}")
        log.add({"kind": "axia_positive",
                 "label": "axia/testes/b0104_texture_bleed.ax compilou e retornou AXIA-OK com bits e contagens fixos",
                 "source": "axia/testes/b0104_texture_bleed.ax", "source_sha256": sha256_file(test_src),
                 "binary_sha256": sha256_file(exe), "stdout_lines": lines, "passed": True})

        mec_src = BARRIER_DIR / "src" / "mecanismo.ax"
        exe2, lines2 = build_run(mec_src, "mecanismo", final="B0104-MECANISMO-OK")
        if EXPECTED_MEC not in lines2 or lines2[-1] != "B0104-MECANISMO-OK":
            raise mv.VerificationError(f"unexpected mecanismo output: {lines2!r}")
        log.add({"kind": "axia_mechanism",
                 "label": "src/mecanismo.ax: gutter G=1 mantem taps 16,17 na celula 0..17 e zera sangramento",
                 "source": "axia_barriers/barriers/B-0104/src/mecanismo.ax", "source_sha256": sha256_file(mec_src),
                 "binary_sha256": sha256_file(exe2), "stdout_lines": lines2, "passed": True})

        # Negative control: claiming zero bleed without gutter must fail at runtime.
        neg = tmp / "negativo.ax"
        neg.write_text(NEG_SOURCE, encoding="utf-8")
        b = safe_runner.run_command(
            [str(axia), "build", str(neg), "-o", str(tmp / "negativo.exe")], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / "negativo.build.out.txt"), stderr_path=str(outdir / "negativo.build.err.txt"),
            meta_path=str(outdir / "negativo.build.meta.json"), label="B-0104:neg")
        neg_ok = b.exit_code == 0
        if neg_ok:
            rr = safe_runner.run_command(
                [str(tmp / "negativo.exe")], cwd=str(REPO), timeout=60,
                stdout_path=str(outdir / "negativo.run.out.txt"), stderr_path=str(outdir / "negativo.run.err.txt"),
                meta_path=str(outdir / "negativo.run.meta.json"), label="B-0104:neg-run")
            neg_ok = rr.exit_code == 0
        if neg_ok:
            raise mv.VerificationError("negative control over-claim was not rejected")
        log.add({"kind": "negative_control",
                 "label": "afirmar sangramento zero sem gutter e rejeitada pelo programa Axia", "passed": True})
        log.add({"kind": "axia_compiler", "label": "compilador nativo Axia usado",
                 "path": str(axia.relative_to(REPO)).replace("\\", "/"),
                 "sha256": sha256_file(axia), "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L5_PASS")


if __name__ == "__main__":
    main()
