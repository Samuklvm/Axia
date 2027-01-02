#!/usr/bin/env python3
"""B-0069 L6 — deterministic Type A benchmark (3 runs, pinned f64 bits vs mpmath)."""
from __future__ import annotations
import hashlib
import math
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
from mpmath import mp  # noqa: E402

BARRIER_DIR = Path(__file__).resolve().parent
REPO = Path(__file__).resolve().parents[3]
EXPECTED_TEST = [
    "BITS 4642155684656316416 4635189178982727680 4613706864414028511 4631952216750555136 4620693217682128896 4618441417868443648",
    "NPU 34 4 2 42 2 2",
    "AXIA-OK",
]
EXPECTED_MEC = [
    "MECANISMO 206 58 2 4615180190552071910",
    "B0069-MECANISMO-OK",
]
REL_TOL = "1e-15"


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
    log = mv.EvidenceLog("B-0069:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_0069_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command(
            [str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"),
            stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"),
            label=f"B-0069:L6:build:{name}",
        )
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command(
                [str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"),
                stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"),
                label=f"B-0069:L6:run:{name}:{i}",
            )
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}: rc={r.exit_code}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}: {outs!r}")
        return exe, outs[0].splitlines()

    try:
        test_exe, lines = run3(REPO / "axia/testes/b0069_npu_fallback.ax", "b0069_npu_fallback")
        for exp in EXPECTED_TEST:
            if exp not in lines:
                raise mv.VerificationError(f"test output mismatch: {lines!r}; missing {exp!r}")
        mec_exe, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        for exp in EXPECTED_MEC:
            if exp not in lines2:
                raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}; missing {exp!r}")
        toks = lines[0].split()
        with mv.mp.workdps(100):
            refs = {
                "custo_base": mp.mpf(226), "custo_axia": mp.mpf(78),
                "razao_custo": mp.mpf(226) / 78,
                "bytes_base_mb": mp.mpf(48), "bytes_axia_mb": mp.mpf(8),
                "razao_bytes": mp.mpf(6),
            }
            bounds = {}
            scenario = "Grafo de 40 ops: 34 nativas NPU, 4 redutíveis, 2 exclusivas de CPU adjacentes; tensao 4 MiB; transferencia 14 unidades"
            baseline = {
                "npu_ops": 34, "fallback_ops": 6, "transfers": 12,
                "cost_units": 226, "transferred_MiB": 48, "valid": False,
            }
            axia_metrics = {
                "npu_ops_after_lowering": 42, "cpu_ops_clustered": 2,
                "transfers": 2, "cost_units": 78, "transferred_MiB": 8,
                "cost_speedup": mv.mp.nstr(mp.mpf(226) / 78, 30),
                "bytes_reduction": "6x", "valid": True,
            }

            if len(toks) != len(refs) + 1:
                raise mv.VerificationError(f"token count mismatch: {len(toks)} vs {len(refs) + 1}")
            rel = {}
            bits_map = {}
            for idx, (name, ref) in enumerate(refs.items()):
                bits = int(toks[idx + 1])
                bits_map[name] = bits
                val = mv.mp.mpf(b2f(bits))
                if ref is None:
                    lo, hi = bounds[name]
                    if not (lo <= val <= hi):
                        raise mv.VerificationError(f"{name} value {mv.mp.nstr(val, 12)} outside [{lo}, {hi}]")
                    rel[name] = "in_bound"
                else:
                    ref = mv.mp.mpf(ref)
                    err = abs(val - ref) / abs(ref)
                    if err > mv.mp.mpf(REL_TOL):
                        raise mv.VerificationError(f"{name} rel err {mv.mp.nstr(err, 6)} > {REL_TOL}")
                    rel[name] = mv.mp.nstr(err, 8)
            table = {
                "classification": "A",
                "scenario": scenario,
                "baseline": baseline,
                "axia": {
                    **axia_metrics,
                    "axia_f64_bits": bits_map,
                    "axia_f64_rel_errors": rel,
                    "binary_sha256_test": hashlib.sha256(test_exe.read_bytes()).hexdigest(),
                    "binary_sha256_mec": hashlib.sha256(mec_exe.read_bytes()).hexdigest(),
                },
                "deterministic_repeats": 3,
            }
        log.add({
            "kind": "benchmark_table",
            "label": "Tipo A deterministico: baseline vs mecanismo Axia, bits f64 conferidos contra mpmath 100 digs",
            "table": table,
            "passed": True,
        })
        log.add({
            "kind": "determinism",
            "label": "3 execucoes identicas por binario (teste e mecanismo)",
            "passed": True,
        })
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
