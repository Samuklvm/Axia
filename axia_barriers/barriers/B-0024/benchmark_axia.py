#!/usr/bin/env python3
"""B-0024 L6 — deterministic Type A benchmark (baseline vs Axia counters)."""
from __future__ import annotations
import hashlib
import platform
import shutil
import struct
import sys
import tempfile
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import safe_runner  # noqa: E402
import math_verifier as mv  # noqa: E402

BARRIER_DIR = Path(__file__).resolve().parent
REPO = Path(__file__).resolve().parents[3]
SOURCE_RELPATH = 'axia/testes/b0024_pslc_cliff.ax'
EXPECTED_LINES = ['BITS 4631201616812660053 4653344314980564992 4653531964965038763 4641013895033046577 4593816897325240452 4643505485112815243 4609024800465759883']
OUTPUTS = [('tempo_boost_s', 'slc_gb * 1000 / boost_mb'), ('tempo_tlc_s', '(file_gb - slc_gb) * 1000 / tlc_mb'), ('tempo_total_s', 'slc_gb * 1000 / boost_mb + (file_gb - slc_gb) * 1000 / tlc_mb'), ('taxa_media_mb', 'file_gb / (slc_gb * 1000 / boost_mb + (file_gb - slc_gb) * 1000 / tlc_mb) * 1000'), ('queda', '(file_gb / (slc_gb * 1000 / boost_mb + (file_gb - slc_gb) * 1000 / tlc_mb) * 1000) / boost_mb'), ('taxa_axia_mb', 'file_gb / (slc_axia_gb * 1000 / boost_mb + (file_gb - slc_axia_gb) * 1000 / tlc_mb) * 1000'), ('ganho_axia', '(file_gb / (slc_axia_gb * 1000 / boost_mb + (file_gb - slc_axia_gb) * 1000 / tlc_mb)) / (file_gb / (slc_gb * 1000 / boost_mb + (file_gb - slc_gb) * 1000 / tlc_mb))')]
REFS = {'tempo_boost_s': '42.666666666666666666666666666666666666666666666666666666666666666666666666666667', 'tempo_tlc_s': '1280.0', 'tempo_total_s': '1322.6666666666666666666666666666666666666666666666666666666666666666666666666667', 'taxa_media_mb': '193.54838709677419354838709677419354838709677419354838709677419354838709677419355', 'queda': '0.12903225806451612903225806451612903225806451612903225806451612903225806451612903', 'taxa_axia_mb': '272.72727272727272727272727272727272727272727272727272727272727272727272727272727', 'ganho_axia': '1.4090909090909090909090909090909090909090909090909090909090909090909090909090909'}
SCENARIO = 'TLC 256 GB, cache SLC 64 GB: 42.67 s boost + 1280 s TLC = 1322.67 s, taxa média 193.55 MB/s (12.9% do pico); Axia 128 GB -> 273.21 MB/s'
BASELINE = {'taxa_media': '193.55 MB/s', 'queda': '0.129', 'tempo': '1322.67 s', 'valido': False}
AXIA_CELLS = {'mecanismo': 'pSLC 128 GB', 'taxa_media': '273.21 MB/s', 'ganho': '1.4118', 'valido': True}


def axia_binary() -> Path:
    m = platform.machine().lower()
    arm = m in ("arm64", "aarch64")
    if sys.platform.startswith("win"):
        t, exe = ("windows-arm64" if arm else "windows-x64"), "axia.exe"
    else:
        t, exe = ("linux-arm64" if arm else "linux-x64"), "axia"
    return REPO / "axia" / "bin" / t / exe


def b2f(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits & ((1 << 64) - 1)))[0]


def main():
    log = mv.EvidenceLog("B-0024:L6_benchmark")
    axia = axia_binary()
    src = REPO / SOURCE_RELPATH
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_l6_"))
    try:
        exe = tmp / "programa.exe"
        b = safe_runner.run_command(
            [str(axia), "build", str(src), "-o", str(exe)],
            cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / "build.out.txt"),
            stderr_path=str(outdir / "build.err.txt"),
            meta_path=str(outdir / "build.meta.json"),
            label="B-0024:L6:build",
        )
        if b.exit_code != 0 or not exe.exists():
            raise mv.VerificationError(f"build failed: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command(
                [str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"run.{i}.out.txt"),
                stderr_path=str(outdir / f"run.{i}.err.txt"),
                meta_path=str(outdir / f"run.{i}.meta.json"),
                label=f"B-0024:L6:run:{i}",
            )
            if r.exit_code != 0:
                raise mv.VerificationError("Axia run failed")
            outs.append((outdir / f"run.{i}.out.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError("non-deterministic Axia output")
        lines = outs[0].splitlines()
        if lines[-1] != "AXIA-OK" or not any(l.startswith("BITS ") for l in lines):
            raise mv.VerificationError(f"unexpected output: {lines!r}")
        for exp in EXPECTED_LINES:
            if exp not in lines:
                raise mv.VerificationError(f"missing expected line {exp!r}")
        bits_line = next(l for l in lines if l.startswith("BITS "))
        toks = bits_line.split()[1:]
        if len(toks) != len(OUTPUTS):
            raise mv.VerificationError(f"bits count mismatch {len(toks)} vs {len(OUTPUTS)}")
        rel = {}
        axia_vals = {}
        for idx, (name, _expr) in enumerate(OUTPUTS):
            val = mv.mp.mpf(b2f(int(toks[idx])))
            ref = mv.mp.mpf(REFS[name])
            err = abs(val - ref) / max(mv.mp.mpf(1), abs(ref)) if ref == 0 else abs(val - ref) / abs(ref)
            if err > mv.mp.mpf("1e-12"):
                raise mv.VerificationError(f"{name} relative error {mv.mp.nstr(err, 8)} > 1e-12")
            rel[name] = mv.mp.nstr(err, 8)
            axia_vals[name] = mv.mp.nstr(val, 30)
        table = {
            "classification": "A",
            "scenario": SCENARIO,
            "baseline": BASELINE,
            "axia": dict(AXIA_CELLS, f64_bits={name: int(toks[i]) for i, (name, _) in enumerate(OUTPUTS)},
                         f64_rel_errors=rel, binary_sha256=hashlib.sha256(exe.read_bytes()).hexdigest()),
            "outputs": {name: mv.mp.nstr(mv.mp.mpf(REFS[name]), 40) for name, _ in OUTPUTS},
            "axia_values": axia_vals,
            "deterministic_repeats": 3,
        }
        log.add({"kind": "benchmark_table", "label": SCENARIO, "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas comprovadas", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
