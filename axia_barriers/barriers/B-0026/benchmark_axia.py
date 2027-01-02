#!/usr/bin/env python3
"""B-0026 L6 — deterministic Type A benchmark (baseline vs Axia counters)."""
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
SOURCE_RELPATH = 'axia/testes/b0026_l3_cache.ax'
EXPECTED_LINES = ['BITS 4598175219545276416 4633992910331707392 4602678819172646912 4631530004285489152 4608933818655105934 4607182418800017408 4621819117588971520 4618722892845154304']
OUTPUTS = [('hit_apu', 'min(1, l3_apu_gb / work_gb)'), ('lat_apu_ns', 'hit_ns * min(1, l3_apu_gb / work_gb) + miss_ns * (1 - min(1, l3_apu_gb / work_gb))'), ('hit_full', 'min(1, l3_full_gb / work_gb)'), ('lat_full_ns', 'hit_ns * min(1, l3_full_gb / work_gb) + miss_ns * (1 - min(1, l3_full_gb / work_gb))'), ('razao_apu_full', '(hit_ns * min(1, l3_apu_gb / work_gb) + miss_ns * (1 - min(1, l3_apu_gb / work_gb))) / (hit_ns * min(1, l3_full_gb / work_gb) + miss_ns * (1 - min(1, l3_full_gb / work_gb)))'), ('hit_axia', 'min(1, l3_apu_gb / work_axia)'), ('lat_axia_ns', 'hit_ns * min(1, l3_apu_gb / work_axia) + miss_ns * (1 - min(1, l3_apu_gb / work_axia))'), ('ganho_axia', '(hit_ns * min(1, l3_apu_gb / work_gb) + miss_ns * (1 - min(1, l3_apu_gb / work_gb))) / (hit_ns * min(1, l3_apu_gb / work_axia) + miss_ns * (1 - min(1, l3_apu_gb / work_axia)))')]
REFS = {'hit_apu': '0.25', 'lat_apu_ns': '62.5', 'hit_full': '0.5', 'lat_full_ns': '45.0', 'razao_apu_full': '1.3888888888888888888888888888888888888888888888888888888888888888888888888888889', 'hit_axia': '1', 'lat_axia_ns': '10.0', 'ganho_axia': '6.25'}
SCENARIO = 'APU L3 16 MB, working set 64 MB: hit 25%, latência 62.5 ns vs CPU 45 ns (1.389x); Axia tiling 16 MB -> 10 ns (6.25x)'
BASELINE = {'hit': '0.25', 'lat_ns': '62.5', 'razao': '1.389', 'valido': False}
AXIA_CELLS = {'mecanismo': 'cache tiling working set 16 MB', 'hit': '1.0', 'lat_ns': '10', 'ganho': '6.25', 'valido': True}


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
    log = mv.EvidenceLog("B-0026:L6_benchmark")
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
            label="B-0026:L6:build",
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
                label=f"B-0026:L6:run:{i}",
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
