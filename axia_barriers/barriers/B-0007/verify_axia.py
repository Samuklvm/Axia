#!/usr/bin/env python3
"""B-0007 L5 — real Axia implementation check.

Compiles and runs real Axia sources with the native Axia compiler:
1. axia/testes/von_neumann.ax (registered in the CI core test list):
   computes S for pure (0), I/2 (1 bit), diag(0.9,0.1) via ln_f64,
   dyadic 3-level (1.5 bits), I/3 = log2(3), purities 1/0.5/0.82,
   Bell reduced S=1 / global S=0, additivity 2*S(0.9), pinned f64 bits
   and the @reversivel(4) basis bijection (unitary).
2. Negative control src/colisao.ax: collapsing measurement 4->1 annotated
   @reversivel(4) MUST be rejected at compile time with collision.
3. Baseline src/irreversivel.ax (raw fixed 1-qubit storage wasting
   1-S ~ 0.531) and mechanism src/reversivel.ax (Schumacher compression
   to S, bijective basis unitary) compile, run and print exact f64 bits.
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
        "marker": "B0007-IRREVERSIVEL-OK",
        "counter": "IRREVERSIVEL 4607182418800017408 4602120293440014284 4602958082038963226",
    },
    "reversivel.ax": {
        "marker": "B0007-REVERSIVEL-OK",
        "counter": (
            "REVERSIVEL 4609434218613702656 4602120293440014284 "
            "4607182418800017408 4609816855700290920 0"
        ),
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
    log = mv.EvidenceLog("B-0007:L5_axia")
    axia = axia_binary()
    log_dir = BARRIER_DIR / "raw_outputs" / "axia_l5"
    log_dir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0007_"))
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
                label=f"B-0007:build:{name}",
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
                label=f"B-0007:run:{name}",
            )
            out_text = (log_dir / f"{name}.run.out.txt").read_text("utf-8", "replace")
            err_text = (log_dir / f"{name}.run.err.txt").read_text("utf-8", "replace")
            return res, out_text, err_text

        # 1) Real Axia test integrated in the CI test list.
        src_test = REPO / "axia" / "testes" / "von_neumann.ax"
        test_text = src_test.read_text(encoding="utf-8")
        if "@reversivel(4)" not in test_text:
            raise mv.VerificationError("von_neumann.ax should reference @reversivel(4)")
        for needle in (
            "4602120293440014284",
            "4609434218613702656",
            "4609816855700290920",
            "4605561122934164030",
        ):
            if needle not in test_text:
                raise mv.VerificationError(f"von_neumann.ax lost pinned constant {needle}")
        res, exe, out, err = build(src_test, "von_neumann.exe")
        if res.exit_code != 0:
            raise mv.VerificationError(f"von_neumann.ax build failed: {out} {err}")
        res2, out2, err2 = run_exe(exe, "von_neumann.exe")
        if res2.exit_code != 0 or out2.strip().splitlines()[-1:] != ["AXIA-OK"]:
            raise mv.VerificationError(
                f"von_neumann.ax run failed: rc={res2.exit_code} out={out2!r} err={err2!r}"
            )
        log.add(
            {
                "kind": "axia_positive",
                "label": "axia/testes/von_neumann.ax compiled and returned AXIA-OK",
                "source": "axia/testes/von_neumann.ax",
                "source_sha256": sha256_file(src_test),
                "binary_sha256": sha256_file(exe),
                "stdout_tail": out2.strip().splitlines()[-3:],
                "passed": True,
            }
        )

        # 2) Negative control: collapsing measurement rejected.
        src_bad = BARRIER_DIR / "src" / "colisao.ax"
        res, exe_bad, out, err = build(src_bad, "colisao.exe")
        combined = out + err
        if res.exit_code == 0 or "colisao" not in combined.lower():
            raise mv.VerificationError(
                f"negative control was not rejected with collision: rc={res.exit_code} out={combined!r}"
            )
        log.add(
            {
                "kind": "axia_negative_control",
                "label": "collapsing measurement 'medir_colapsando' 4->1 rejected at compile time by @reversivel(4)",
                "source": "axia_barriers/barriers/B-0007/src/colisao.ax",
                "source_sha256": sha256_file(src_bad),
                "compiler_exit_code": res.exit_code,
                "compiler_message": " ".join(combined.split())[:240],
                "passed": True,
            }
        )

        # 3) Baseline and mechanism programs compile, run and print exact counters.
        for name, expected in EXPECTED.items():
            src = BARRIER_DIR / "src" / name
            res, exe, out, err = build(src, name.replace(".ax", ".exe"))
            if res.exit_code != 0:
                raise mv.VerificationError(f"{name} build failed: {out} {err}")
            res2, out2, err2 = run_exe(exe, name.replace(".ax", ".exe"))
            lines = out2.strip().splitlines()
            if res2.exit_code != 0 or not lines or lines[-1] != expected["marker"]:
                raise mv.VerificationError(
                    f"{name} run failed: rc={res2.exit_code} out={out2!r} err={err2!r}"
                )
            if expected["counter"] not in lines:
                raise mv.VerificationError(
                    f"{name} missing expected counter line {expected['counter']!r}: {lines!r}"
                )
            log.add(
                {
                    "kind": "axia_program",
                    "label": f"{name} compiled and printed exact deterministic counters",
                    "source": f"axia_barriers/barriers/B-0007/src/{name}",
                    "source_sha256": sha256_file(src),
                    "binary_sha256": sha256_file(exe),
                    "stdout_lines": lines,
                    "passed": True,
                }
            )

        log.add(
            {
                "kind": "axia_compiler",
                "label": "native Axia compiler used",
                "path": str(axia.relative_to(REPO)).replace("\\", "/"),
                "sha256": sha256_file(axia),
                "version": "Axia Core 0.26.0-dev",
                "passed": True,
            }
        )
        # 4) Deep mechanism (Mecanismo de Quebra): real Axia bypass protocol.
        src_mech = BARRIER_DIR / "src" / "mecanismo.ax"
        res, exe_mech, out_mech, err_mech = build(src_mech, "mecanismo.exe")
        if res.exit_code != 0:
            raise mv.VerificationError(f"mecanismo.ax build failed: {out_mech} {err_mech}")
        res2, out2, err2 = run_exe(exe_mech, "mecanismo.exe")
        mech_lines = out2.strip().splitlines()
        if res2.exit_code != 0 or not mech_lines or mech_lines[-1] != "B0007-MECANISMO-OK":
            raise mv.VerificationError(f"mecanismo.ax run failed: rc={res2.exit_code} out={out2!r} err={err2!r}")
        if 'MECANISMO 972000000 900000000 1000000000 8 8' not in mech_lines:
            raise mv.VerificationError(f"mecanismo.ax missing expected counters: {mech_lines!r}")
        log.add({
            "kind": "mecanismo_quebra",
            "label": 'codigo quantico 3 qubits: sobrevivencia logica 0,972 vs 0,900 fisico',
            "source": 'axia_barriers/barriers/B-0007/src/mecanismo.ax',
            "source_sha256": sha256_file(src_mech),
            "binary_sha256": sha256_file(exe_mech),
            "stdout_lines": mech_lines,
            "passed": True,
        })

    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L5_PASS")


if __name__ == "__main__":
    main()
