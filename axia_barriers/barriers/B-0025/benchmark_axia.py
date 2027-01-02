#!/usr/bin/env python3
"""B-0025 L6 — deterministic Type A benchmark (baseline vs Axia counters)."""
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
SOURCE_RELPATH = 'axia/testes/b0025_l2p_thrash.ax'
EXPECTED_LINES = ['BITS 4647714815446351872 4593671619917905920 4606056518893174784 4640185359819341824 4663189730158598746 4607182418800017408 4636737291354636288 4666723172467343360 4610334938539176756']
OUTPUTS = [('tabela_mb', 'cap_gb * 1'), ('hit_rate', 'min(1, sram_mb / (cap_gb * 1))'), ('miss_rate', '1 - min(1, sram_mb / (cap_gb * 1))'), ('lat_efetiva_us', 'base_us + (1 - min(1, sram_mb / (cap_gb * 1))) * miss_us'), ('iops', '1000000 / (base_us + (1 - min(1, sram_mb / (cap_gb * 1))) * miss_us)'), ('hit_axia', 'min(1, hmb_mb / (cap_gb * 1))'), ('lat_axia_us', 'base_us + (1 - min(1, hmb_mb / (cap_gb * 1))) * miss_us'), ('iops_axia', '1000000 / (base_us + (1 - min(1, hmb_mb / (cap_gb * 1))) * miss_us)'), ('ganho', '(1000000 / (base_us + (1 - min(1, hmb_mb / (cap_gb * 1))) * miss_us)) / (1000000 / (base_us + (1 - min(1, sram_mb / (cap_gb * 1))) * miss_us))')]
REFS = {'tabela_mb': '512.0', 'hit_rate': '0.125', 'miss_rate': '0.875', 'lat_efetiva_us': '170.0', 'iops': '5882.3529411764705882352941176470588235294117647058823529411764705882352941176471', 'hit_axia': '1', 'lat_axia_us': '100.0', 'iops_axia': '10000.0', 'ganho': '1.7'}
SCENARIO = 'DRAM-less 512 GB, SRAM 64 MB: hit 12.5%, latência 170 µs, 5882 IOPS; Axia HMB 512 MB: 100% hit, 10000 IOPS'
BASELINE = {'hit': '0.125', 'lat_us': '170', 'iops': '5882', 'valido': False}
AXIA_CELLS = {'mecanismo': 'Host Memory Buffer 512 MB', 'lat_us': '100', 'iops': '10000', 'ganho': '1.7', 'valido': True}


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
    log = mv.EvidenceLog("B-0025:L6_benchmark")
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
            label="B-0025:L6:build",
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
                label=f"B-0025:L6:run:{i}",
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
