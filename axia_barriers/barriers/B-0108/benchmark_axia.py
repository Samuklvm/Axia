#!/usr/bin/env python3
"""B-0108 L6 — deterministic Type A benchmark: synchronous vs deferred occlusion queries."""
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
    "BITS 4627448617123184640 4621256167635550208 4631060879324304725 "
    "4637519166289943666 4613187218303178069 4603804719079489536 "
    "4600427019358961664 4619942617744233812 4625384467293973163 "
    "4624633867356078080"
)
EXPECTED_OCL = "OCLUSION 12 6 6 0 9 15 24"
EXPECTED_MEC = (
    "MECANISMO 4627448617123184640 4631060879324304725 4637519166289943666 "
    "4613187218303178069 4600427019358961664 6 58 0"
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
    log = mv.EvidenceLog("B-0108:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0108_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command(
            [str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0108:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command(
                [str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"),
                stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"),
                label=f"B-0108:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0108_occlusion_sync.ax", "b0108_occlusion_sync")
        if EXPECTED_BITS not in lines or EXPECTED_OCL not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != "B0108-MECANISMO-OK":
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = lines[0].split()
        names = ["t_sync", "t_async", "fps_sync", "fps_async", "speedup",
                 "idle_frac", "gpu_util", "excess", "budget_ms", "stall_total"]
        with mv.mp.workdps(100):
            G = mv.mp.mpf(9)
            l = mv.mp.mpf("1.25")
            Q = mv.mp.mpf(12)
            budget = mv.mp.mpf(1000) / 60
            t_sync = G + Q * l
            stall_total = Q * l
            refs = {
                "t_sync": t_sync,
                "t_async": G,
                "fps_sync": mv.mp.mpf(1000) / t_sync,
                "fps_async": mv.mp.mpf(1000) / G,
                "speedup": t_sync / G,
                "idle_frac": stall_total / t_sync,
                "gpu_util": G / t_sync,
                "excess": t_sync - budget,
                "budget_ms": budget,
                "stall_total": stall_total,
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
                "scenario": "G=9 ms de trabalho GPU/quadro, l=1,25 ms de stall por query sincrona, Q=12 queries, alvo 60 fps (16,667 ms)",
                "baseline": {
                    "name": "queries de oclusao sincronas (glGetQueryObject a cada query)",
                    "frame_ms": "24",
                    "fps": "41.666666666666664",
                    "idle_fraction": "0.625",
                    "gpu_utilization": "0.375",
                    "q_max_60fps": 6,
                    "sweep_q0_12_violations": 6,
                    "excess_over_budget_ms": "7.333333333333333",
                    "valid": False,
                },
                "axia": {
                    "name": "queries assincronas/deferidas por 1 quadro (leitura do quadro anterior)",
                    "frame_ms": "9",
                    "fps": "111.11111111111111",
                    "speedup": "8/3 = 2.6666666666666665x",
                    "idle_fraction": "0.0",
                    "gpu_utilization": "1.0",
                    "q_max_60fps": "ilimitado (T=G=9 ms < 16,667 ms)",
                    "sweep_q0_12_violations": 0,
                    "valid": True,
                    "axia_f64_bits": bits_out,
                    "axia_f64_rel_errors": rel,
                    "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                    "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest(),
                },
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table",
                 "label": "Tipo A: quadro sincrono 24 ms/41,67 fps (62,5% de espera) -> assincrono 9 ms/111,11 fps; Q_max 6 -> ilimitado",
                 "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
