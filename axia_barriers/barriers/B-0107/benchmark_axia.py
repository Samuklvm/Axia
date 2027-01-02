#!/usr/bin/env python3
"""B-0107 L6 — deterministic Type A benchmark: unsorted cyclic materials vs material-sorted batching."""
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
EXPECTED_BITS = (
    "BITS 4633639659235935519 4597454643604897137 4643296117238587036 "
    "4643000109586448384 4625385249299242682 4661502500039249386 "
    "4607182418800017408 4643000109586448384 4625319728049329712"
)
EXPECTED_INST = "INSTANCING 2000 8 2000 8 59990 230 8 250"
EXPECTED_MEC = "MECANISMO 2000 8 59990 230 2000"
EXPECTED_MEC_BITS = (
    "BITS 4633639659235935519 4597454643604897137 4643296117238587036 "
    "4643000109586448384"
)


def axia_binary() -> Path:
    machine = platform.machine().lower()
    arm = machine in ("arm64", "aarch64")
    if sys.platform.startswith("win"):
        target, exe = ("windows-arm64" if arm else "windows-x64"), "axia.exe"
    else:
        target, exe = ("linux-arm64" if arm else "linux-x64"), "axia"
    return REPO / "axia" / "bin" / target / exe


def b2f(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits & ((1 << 64) - 1)))[0]


def main():
    log = mv.EvidenceLog("B-0107:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0107_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command(
            [str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0107:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command(
                [str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"),
                stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"),
                label=f"B-0107:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0107_instancing_divergence.ax", "b0107_instancing_divergence")
        if EXPECTED_BITS not in lines or EXPECTED_INST not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or EXPECTED_MEC_BITS not in lines2 or lines2[-1] != "B0107-MECANISMO-OK":
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = lines[0].split()
        names = ["cpu_ms_orig", "cpu_ms_ord", "razao_tempo", "razao_draws", "fps_orig",
                 "fps_ord", "lote_medio_orig", "lote_medio_ord", "folga_ms"]
        with mv.mp.workdps(100):
            n, m = mv.mp.mpf(2000), mv.mp.mpf(8)
            cd, cs = mv.mp.mpf(20), mv.mp.mpf(10)
            c_orig = n * cd + (n - 1) * cs
            c_ord = m * cd + (m - 1) * cs
            refs = {
                "cpu_ms_orig": c_orig / 1000,
                "cpu_ms_ord": c_ord / 1000,
                "razao_tempo": c_orig / c_ord,
                "razao_draws": n / m,
                "fps_orig": mv.mp.mpf(1000000) / c_orig,
                "fps_ord": mv.mp.mpf(1000000) / c_ord,
                "lote_medio_orig": mv.mp.mpf(1),
                "lote_medio_ord": n / m,
                "folga_ms": mv.mp.mpf(1000) / 60 - c_ord / 1000,
            }
            rel = {}
            bits_out = {}
            for idx, name in enumerate(names):
                bits = int(toks[idx + 1])
                val = mv.mp.mpf(b2f(bits))
                err = abs(val - refs[name]) / abs(refs[name])
                if err > mv.mp.mpf("1e-15"):
                    raise mv.VerificationError(f"{name} rel err {mv.mp.nstr(err, 6)}")
                rel[name] = mv.mp.nstr(err, 8)
                bits_out[name] = bits
            table = {
                "classification": "A",
                "scenario": "N=2000 instancias, M=8 materiais, c_draw=20 us, c_state=10 us, alvo 60 fps (16,667 us/quadro)",
                "baseline": {
                    "name": "sem ordenacao (material ciclico i%8)",
                    "runs_draws": 2000,
                    "state_changes": 1999,
                    "cost_us": "59990",
                    "cost_ms": "59.99",
                    "fps_cpu_limit": "16.66944490748458",
                    "avg_batch": 1,
                    "valid": False,
                },
                "axia": {
                    "name": "ordenacao por material (counting sort em 8 grupos contiguos)",
                    "runs_draws": 8,
                    "state_changes": 7,
                    "cost_us": "230",
                    "cost_ms": "0.23",
                    "fps_cpu_limit": "4347.826086956522",
                    "avg_batch": 250,
                    "ratio_time": "5999/23 = 260.82608695652175x",
                    "ratio_draws": "250x",
                    "cpu_headroom_ms": "4931/300 = 16.436666666666667",
                    "fits_60fps": True,
                    "valid": True,
                    "axia_f64_bits": bits_out,
                    "axia_f64_rel_errors": rel,
                    "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                    "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest(),
                },
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table",
                 "label": "Tipo A: 2000 draws/59,99 ms (16,67 fps) -> 8 draws/0,23 ms; reducao 250x de draws e 260,826x de tempo",
                 "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
