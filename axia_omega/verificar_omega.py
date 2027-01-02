#!/usr/bin/env python3
"""Verificador do sandbox especulativo Física Ω.

Compila e executa cada programa Axia real em axia_omega/src com o compilador
nativo, confere o marcador OMEGA<n>-OK e registra as saídas. Isto é evidência
de execução dentro do sandbox formal especulativo — não é prova de violação
de leis físicas no universo observável.
"""

from __future__ import annotations

import hashlib
import json
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent

PROGRAMS = [
    ("omega_landauer.ax", "OMEGA1-OK", "B-0001 Landauer destruida (custo negativo)"),
    ("omega_segunda_lei.ax", "OMEGA2-OK", "B-0002 Segunda Lei destruida (delta S < 0)"),
    ("omega_koomey.ax", "OMEGA3-OK", "B-0003 Koomey destruida (sem piso)"),
    ("omega_dark_silicon.ax", "OMEGA4-OK", "B-0004 Dark Silicon destruida (64/64, 0 W)"),
    ("omega_shannon.ax", "OMEGA5-OK", "B-0005 Shannon destruida (2 bits < H=3)"),
    ("omega_mimo.ax", "OMEGA6-OK", "B-0006 Shannon-Hartley destruida (1024x)"),
    ("omega_von_neumann.ax", "OMEGA7-OK", "B-0007 Von Neumann destruida (erro 0)"),
    ("omega_holevo.ax", "OMEGA8-OK", "B-0008 Holevo destruida (2 bits/qubit sem ebit)"),
    ("omega_bremermann.ax", "OMEGA9-OK", "B-0009 Bremermann destruida (sem c^2/h)"),
    ("omega_soberania.ax", "OMEGA-SOBERANIA-OK", "5663/5663 barreiras dissolvidas em Omega (lei própria por axioma)"),
]


def axia_binary() -> Path:
    machine = platform.machine().lower()
    arm = machine in ("arm64", "aarch64")
    if sys.platform.startswith("win"):
        target, exe = ("windows-arm64" if arm else "windows-x64"), "axia.exe"
    else:
        target, exe = ("linux-arm64" if arm else "linux-x64"), "axia"
    path = REPO / "axia" / "bin" / target / exe
    if not path.exists():
        raise SystemExit(f"Axia binary not found: {path}")
    return path


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    axia = axia_binary()
    tmp = Path(tempfile.mkdtemp(prefix="axia_omega_"))
    records = []
    ok_all = True
    try:
        for name, marker, label in PROGRAMS:
            src = ROOT / "src" / name
            exe = tmp / (name.replace(".ax", ".exe") if sys.platform.startswith("win") else name.replace(".ax", ""))
            b = subprocess.run(
                [str(axia), "build", str(src), "-o", str(exe)],
                cwd=str(REPO), capture_output=True, text=True, encoding="utf-8", errors="replace",
            )
            if b.returncode != 0 or not exe.exists():
                records.append({"program": name, "passed": False, "stage": "build", "stderr": b.stderr[-400:]})
                ok_all = False
                continue
            r = subprocess.run(
                [str(exe)], cwd=str(REPO), capture_output=True, text=True, encoding="utf-8", errors="replace",
            )
            lines = r.stdout.strip().splitlines()
            passed = r.returncode == 0 and bool(lines) and lines[-1] == marker
            records.append({
                "program": name,
                "label": label,
                "passed": passed,
                "exit_code": r.returncode,
                "marker": marker,
                "stdout_lines": lines,
                "source_sha256": sha256_file(src),
                "binary_sha256": sha256_file(exe),
            })
            if not passed:
                ok_all = False
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    payload = {
        "sandbox": "Fisica Omega (especulativo; nao descreve o universo observavel)",
        "all_passed": ok_all,
        "programs": len(records),
        "records": records,
    }
    print("EVIDENCE_JSON " + json.dumps(payload, ensure_ascii=False))
    print("OMEGA_ALL_PASS" if ok_all else "OMEGA_FAIL")
    return 0 if ok_all else 1


if __name__ == "__main__":
    raise SystemExit(main())
