#!/usr/bin/env python3
"""B-0015 L5 — real Axia implementation check (power wall test + mecanismo)."""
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
EXPECTED_BITS = "BITS 4642648265865560064 4645052238088529510 4644216609251419750 4671501650001657856 4674387868024569856 4638821965400899584 4662263553305083904 4662540630235283456 4626899740918598861 4623507967449235456 4635259547726905344 4618528025553585388 4602941829390885349 4672933214141022208 4605669209325220921 4631060879324304725"
EXPECTED_RACK = "RACK 42 2 13 79 26208 5292"
EXPECTED_MEC = "MECANISMO 4674387868024569856 4662540630235283456 4638821965400899584 4626899740918598861 4618528025553585388 4602941829390885349 4631530004285489152 42"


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
    log = mv.EvidenceLog("B-0015:L5_axia")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l5"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0015_"))
    try:
        def build_run(src: Path, name: str, final="AXIA-OK"):
            exe = tmp / f"{name}.exe"
            b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.build.out.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
                meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0015:build:{name}")
            if b.exit_code != 0 or not exe.exists():
                raise mv.VerificationError(f"build failed for {src}: {b.stderr_tail}")
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.out.txt"), stderr_path=str(outdir / f"{name}.run.err.txt"),
                meta_path=str(outdir / f"{name}.run.meta.json"), label=f"B-0015:run:{name}")
            text = (outdir / f"{name}.run.out.txt").read_text("utf-8", "replace")
            lines = text.strip().splitlines()
            if r.exit_code != 0 or not lines or lines[-1] != final:
                raise mv.VerificationError(f"run failed for {src}: rc={r.exit_code} out={text!r}")
            return exe, lines

        test_src = REPO / "axia" / "testes" / "b0015_power_wall.ax"
        src_text = test_src.read_text("utf-8", "replace")
        for token in ("afirmar(", "bits_f64(", "inteiro(", "imprimir("):
            if token not in src_text:
                raise mv.VerificationError(f"Axia source lost required token {token}")
        exe, lines = build_run(test_src, "b0015_power_wall")
        if EXPECTED_BITS not in lines or EXPECTED_RACK not in lines:
            raise mv.VerificationError(f"unexpected test output: {lines!r}")
        log.add({"kind": "axia_positive", "label": "b0015_power_wall.ax compilou e retornou AXIA-OK com potencias, correntes e pisos fixos",
                 "source": "axia/testes/b0015_power_wall.ax", "source_sha256": sha256_file(test_src),
                 "binary_sha256": sha256_file(exe), "stdout_lines": lines, "passed": True})

        mec_src = BARRIER_DIR / "src" / "mecanismo.ax"
        mec_text = mec_src.read_text("utf-8", "replace")
        for token in ("afirmar(", "bits_f64(", "inteiro(", "imprimir("):
            if token not in mec_text:
                raise mv.VerificationError(f"mecanismo.ax lost required token {token}")
        exe2, lines2 = build_run(mec_src, "mecanismo", final="B0015-MECANISMO-OK")
        if EXPECTED_MEC not in lines2:
            raise mv.VerificationError(f"unexpected mecanismo output: {lines2!r}")
        log.add({"kind": "axia_mechanism", "label": "src/mecanismo.ax: rack 42 servidores, 31500 vs 5292 W, 79 vs 13 servidores, 45 K de margem",
                 "source": "axia_barriers/barriers/B-0015/src/mecanismo.ax", "source_sha256": sha256_file(mec_src),
                 "binary_sha256": sha256_file(exe2), "stdout_lines": lines2, "passed": True})

        # Negative control: baseline junction temperature cannot be <= limit.
        neg = tmp / "negativo.ax"
        neg.write_text("""fn principais() -> Unit {
    let t_j_base = 298.15 + 0.25 * 250.0;
    afirmar(t_j_base <= 358.15, "baseline deveria respeitar o limite termico");
    imprimir("AXIA-OK");
}
""", encoding="utf-8")
        b = safe_runner.run_command([str(axia), "build", str(neg), "-o", str(tmp / "negativo.exe")], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / "negativo.build.out.txt"), stderr_path=str(outdir / "negativo.build.err.txt"),
            meta_path=str(outdir / "negativo.build.meta.json"), label="B-0015:neg")
        neg_ok = b.exit_code == 0
        if neg_ok:
            rr = safe_runner.run_command([str(tmp / "negativo.exe")], cwd=str(REPO), timeout=60,
                stdout_path=str(outdir / "negativo.run.out.txt"), stderr_path=str(outdir / "negativo.run.err.txt"),
                meta_path=str(outdir / "negativo.run.meta.json"), label="B-0015:neg-run")
            neg_ok = rr.exit_code == 0
        if neg_ok:
            raise mv.VerificationError("negative control T_j_base <= T_jmax was not rejected")
        log.add({"kind": "negative_control", "label": "asserção falsa T_j_baseline <= 358.15 K rejeitada pelo programa Axia", "passed": True})
        log.add({"kind": "axia_compiler", "label": "compilador nativo Axia usado", "path": str(axia.relative_to(REPO)).replace("\\", "/"),
                 "sha256": sha256_file(axia), "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L5_PASS")


if __name__ == "__main__":
    main()
