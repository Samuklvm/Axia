#!/usr/bin/env python3
"""B-0003 L5 — real Axia implementation check.

Compiles and runs real Axia sources with the native Axia compiler:
1. axia/testes/bremermann.ax (registered in the CI core test list): computes
   c^2, R_B(1 kg), R_B(1 g), R_B(electron), t_bit, bits/J, R_B(2 kg), the
   10^51 attempt, excess and ratio with pinned f64 bits and @reversivel(8).
2. Negative control src/colisao.ax: collapsing 8->1 map annotated
   @reversivel(8) MUST be rejected at compile time with collision.
3. Baseline src/irreversivel.ax (10^51 bits/s attempt) and mechanism
   src/reversivel.ax (Bremermann-limit scenes with bijection).
4. Head-on Mecanismo de Quebra src/mecanismo.ax: Margolus-Levitin 4E/h =
   5.4255699586e50 ops/s for 1 kg = 4x the stated Bremermann number.
"""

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

EXPECTED = {
    "irreversivel.ax": {
        "marker": "B0003-IRREVERSIVEL-OK",
        "counter": "IRREVERSIVEL 5356807149596556735 5369805687274470848 5368989338239419912 4619986712477466128",
    },
    "reversivel.ax": {
        "marker": "B0003-REVERSIVEL-OK",
        "counter": "REVERSIVEL 5356807149596556735 5311927892337581555 4907457837229291385 3856788998109702250 5103310833452079263 5361310749223927231",
    },
    "mecanismo.ax": {
        "marker": "B0003-MECANISMO-OK",
        "counter": "MECANISMO 5356807149596556735 5365814348851297727 4",
    },
}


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
    log = mv.EvidenceLog("B-0003:L5_axia")
    axia = axia_binary()
    log_dir = BARRIER_DIR / "raw_outputs" / "axia_l5"
    log_dir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0003_"))
    try:
        def build(src: Path, name: str):
            out = tmp / name
            res = safe_runner.run_command(
                [str(axia), "build", str(src), "-o", str(out)],
                cwd=str(REPO),
                timeout=120,
                stdout_path=str(log_dir / f"{name}.build.out.txt"),
                stderr_path=str(log_dir / f"{name}.build.err.txt"),
                meta_path=str(log_dir / f"{name}.build.meta.json"),
                label=f"B-0003:build:{name}",
            )
            out_text = (log_dir / f"{name}.build.out.txt").read_text("utf-8", "replace")
            err_text = (log_dir / f"{name}.build.err.txt").read_text("utf-8", "replace")
            return res, out, out_text, err_text

        def run_exe(exe: Path, name: str):
            res = safe_runner.run_command(
                [str(exe)],
                cwd=str(REPO),
                timeout=120,
                stdout_path=str(log_dir / f"{name}.run.out.txt"),
                stderr_path=str(log_dir / f"{name}.run.err.txt"),
                meta_path=str(log_dir / f"{name}.run.meta.json"),
                label=f"B-0003:run:{name}",
            )
            out_text = (log_dir / f"{name}.run.out.txt").read_text("utf-8", "replace")
            err_text = (log_dir / f"{name}.run.err.txt").read_text("utf-8", "replace")
            return res, out_text, err_text

        # 1) Real Axia test integrated in the CI test list.
        src_test = REPO / "axia" / "testes" / "bremermann.ax"
        test_text = src_test.read_text(encoding="utf-8")
        if "@reversivel(8)" not in test_text:
            raise mv.VerificationError("bremermann.ax should reference @reversivel(8)")
        for needle in ("rate1", "t_bit", "bits_per_joule", "ratio", "BITS"):
            if needle not in test_text:
                raise mv.VerificationError(f"bremermann.ax lost expected computation {needle}")
        res, exe, out, err = build(src_test, "bremermann.exe")
        if res.exit_code != 0:
            raise mv.VerificationError(f"bremermann.ax build failed: {out} {err}")
        res2, out2, err2 = run_exe(exe, "bremermann.exe")
        lines2 = out2.strip().splitlines()
        if res2.exit_code != 0 or not lines2 or lines2[-1] != "AXIA-OK":
            raise mv.VerificationError(f"bremermann.ax run failed: rc={res2.exit_code} out={out2!r} err={err2!r}")
        expected_bits = "BITS 4860497618172499798 5356807149596556735 5311927892337581555 4907457837229291385 3856788998109702250 5103310833452079263 5361310749223927231 5369805687274470848 5368989338239419912 4619986712477466128"
        if expected_bits not in lines2:
            raise mv.VerificationError(f"bremermann.ax missing pinned BITS line: {lines2!r}")
        log.add({
            "kind": "axia_positive",
            "label": "axia/testes/bremermann.ax compiled and returned AXIA-OK with pinned f64 bits",
            "source": "axia/testes/bremermann.ax",
            "source_sha256": sha256_file(src_test),
            "binary_sha256": sha256_file(exe),
            "stdout_lines": lines2,
            "passed": True,
        })

        # 2) Negative control: collapsing map rejected.
        src_bad = BARRIER_DIR / "src" / "colisao.ax"
        res, exe_bad, out, err = build(src_bad, "colisao.exe")
        combined = out + err
        if res.exit_code == 0 or "colisao" not in combined.lower():
            raise mv.VerificationError(f"negative control was not rejected with collision: rc={res.exit_code} out={combined!r}")
        log.add({
            "kind": "axia_negative_control",
            "label": "collapsing map 'apagar_estado' 8->1 rejected at compile time by @reversivel(8)",
            "source": "axia_barriers/barriers/B-0003/src/colisao.ax",
            "source_sha256": sha256_file(src_bad),
            "compiler_exit_code": res.exit_code,
            "compiler_message": " ".join(combined.split())[:240],
            "passed": True,
        })

        # 3) Baseline, mechanism and head-on ML programs.
        for name, expected in EXPECTED.items():
            src = BARRIER_DIR / "src" / name
            res, exe, out, err = build(src, name.replace(".ax", ".exe"))
            if res.exit_code != 0:
                raise mv.VerificationError(f"{name} build failed: {out} {err}")
            res2, out2, err2 = run_exe(exe, name.replace(".ax", ".exe"))
            lines = out2.strip().splitlines()
            if res2.exit_code != 0 or not lines or lines[-1] != expected["marker"]:
                raise mv.VerificationError(f"{name} run failed: rc={res2.exit_code} out={out2!r} err={err2!r}")
            if expected["counter"] not in lines:
                raise mv.VerificationError(f"{name} missing expected counter line {expected['counter']!r}: {lines!r}")
            log.add({
                "kind": "axia_program",
                "label": f"{name} compiled and printed exact deterministic counters ({expected['marker']})",
                "source": f"axia_barriers/barriers/B-0003/src/{name}",
                "source_sha256": sha256_file(src),
                "binary_sha256": sha256_file(exe),
                "stdout_lines": lines,
                "passed": True,
            })

        log.add({
            "kind": "axia_compiler",
            "label": "native Axia compiler used",
            "path": str(axia.relative_to(REPO)).replace("\\", "/"),
            "sha256": sha256_file(axia),
            "version": "Axia Core 0.26.0-dev",
            "passed": True,
        })
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L5_PASS")


if __name__ == "__main__":
    main()
