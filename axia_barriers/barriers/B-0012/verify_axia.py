#!/usr/bin/env python3
"""B-0012 L5 — real Axia implementation check (write endurance test + mecanismo)."""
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
EXPECTED_BITS = "BITS 4621819117588971520 4608308318706860032 4832151293936009216 4816881276449456128 4830392075331567616 4620693217682128896 4637437542182403515 4650948341064515003 4637437542182403515 4650948341064515003 4733072102133858304 4688247212092686336"
EXPECTED_CAP = "CAP 4096 16384 4194304 1099511627776 262144 1000 109951162777600 879609302220800 262144000 100 100"
EXPECTED_MEC = "MECANISMO 4621819117588971520 4608308318706860032 4816881276449456128 4830392075331567616 4620693217682128896 64"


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
    log = mv.EvidenceLog("B-0012:L5_axia")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l5"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0012_"))
    try:
        def build_run(src: Path, name: str, final="AXIA-OK"):
            exe = tmp / f"{name}.exe"
            b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.build.out.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
                meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0012:build:{name}")
            if b.exit_code != 0 or not exe.exists():
                raise mv.VerificationError(f"build failed for {src}: {b.stderr_tail}")
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.out.txt"), stderr_path=str(outdir / f"{name}.run.err.txt"),
                meta_path=str(outdir / f"{name}.run.meta.json"), label=f"B-0012:run:{name}")
            text = (outdir / f"{name}.run.out.txt").read_text("utf-8", "replace")
            lines = text.strip().splitlines()
            if r.exit_code != 0 or not lines or lines[-1] != final:
                raise mv.VerificationError(f"run failed for {src}: rc={r.exit_code} out={text!r}")
            return exe, lines

        test_src = REPO / "axia" / "testes" / "b0012_write_endurance.ax"
        src_text = test_src.read_text("utf-8", "replace")
        for token in ("afirmar(", "bits_f64(", "lista_adicionar", "imprimir("):
            if token not in src_text:
                raise mv.VerificationError(f"Axia source lost required token {token}")
        exe, lines = build_run(test_src, "b0012_write_endurance")
        if EXPECTED_BITS not in lines or EXPECTED_CAP not in lines:
            raise mv.VerificationError(f"unexpected test output: {lines!r}")
        log.add({"kind": "axia_positive", "label": "b0012_write_endurance.ax compilou e retornou AXIA-OK com orcamentos fixos",
                 "source": "axia/testes/b0012_write_endurance.ax", "source_sha256": sha256_file(test_src),
                 "binary_sha256": sha256_file(exe), "stdout_lines": lines, "passed": True})

        mec_src = BARRIER_DIR / "src" / "mecanismo.ax"
        mec_text = mec_src.read_text("utf-8", "replace")
        if "bits_f64(" not in mec_text or "afirmar(" not in mec_text:
            raise mv.VerificationError("mecanismo.ax is not computing/asserting values")
        exe2, lines2 = build_run(mec_src, "mecanismo", final="B0012-MECANISMO-OK")
        if EXPECTED_MEC not in lines2:
            raise mv.VerificationError(f"unexpected mecanismo output: {lines2!r}")
        log.add({"kind": "axia_mechanism", "label": "src/mecanismo.ax: extensao 1 MiB alinhada, WA 1.25, ganho 8x e rodizio exato",
                 "source": "axia_barriers/barriers/B-0012/src/mecanismo.ax", "source_sha256": sha256_file(mec_src),
                 "binary_sha256": sha256_file(exe2), "stdout_lines": lines2, "passed": True})

        # Negative control: claiming baseline WA <= 1 must be rejected at runtime.
        neg = tmp / "negativo.ax"
        neg.write_text("""fn principais() -> Unit {
    let wa_base = (16384.0 / 4096.0) * (1.0 / (1.0 - 0.6));
    afirmar(wa_base <= 1.0, "WA baseline deveria ser <= 1");
    imprimir("AXIA-OK");
}
""", encoding="utf-8")
        b = safe_runner.run_command([str(axia), "build", str(neg), "-o", str(tmp / "negativo.exe")], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / "negativo.build.out.txt"), stderr_path=str(outdir / "negativo.build.err.txt"),
            meta_path=str(outdir / "negativo.build.meta.json"), label="B-0012:neg")
        neg_ok = b.exit_code == 0
        if neg_ok:
            rr = safe_runner.run_command([str(tmp / "negativo.exe")], cwd=str(REPO), timeout=60,
                stdout_path=str(outdir / "negativo.run.out.txt"), stderr_path=str(outdir / "negativo.run.err.txt"),
                meta_path=str(outdir / "negativo.run.meta.json"), label="B-0012:neg-run")
            neg_ok = rr.exit_code == 0
        if neg_ok:
            raise mv.VerificationError("negative control wa_base <= 1 was not rejected")
        log.add({"kind": "negative_control", "label": "asserção falsa WA baseline <= 1 rejeitada pelo programa Axia", "passed": True})
        log.add({"kind": "axia_compiler", "label": "compilador nativo Axia usado", "path": str(axia.relative_to(REPO)).replace("\\", "/"),
                 "sha256": sha256_file(axia), "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L5_PASS")


if __name__ == "__main__":
    main()
