#!/usr/bin/env python3
"""B-0054 L6 — deterministic Type A benchmark: DPC/ISR contention baseline vs IRQ isolation + chunking."""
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
EXPECTED_TEST = "BITS 4616358503040784794 4616639978017495450 4607632778762754458 4598175219545276416 4589168020290535424 4613487458278336102 4604480259023595110 4625647177272236442"
EXPECTED_MEC = "MECANISMO 4616639978017495450 4598175219545276416 4607632778762754458 4589168020290535424 4604480259023595110 4625647177272236442"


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
    log = mv.EvidenceLog("B-0054:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0054_l6_"))
    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0054:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0054:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()
    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0054_dpc_isr.ax", "b0054_dpc_isr")
        if EXPECTED_TEST not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != "B0054-MECANISMO-OK":
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = EXPECTED_TEST.split()
        mtoks = EXPECTED_MEC.split()
        with mv.mp.workdps(100):
            T = mv.mp.mpf("4.0")
            audio = mv.mp.mpf("0.25")
            gpu = mv.mp.mpf("2.8")
            espera = mv.mp.mpf("2.8") + mv.mp.mpf("0.6") + mv.mp.mpf("0.45") + mv.mp.mpf("0.3")
            c_base = audio + espera
            c_ax = audio
            u_base = c_base / T
            u_ax = c_ax / T
            lote = gpu / 4
            gain = c_base / c_ax
            refs = {
                "espera_base": espera,
                "conclusao_base": c_base,
                "util_base": u_base,
                "conclusao_axia": c_ax,
                "util_axia": u_ax,
                "gpu_ms": gpu,
                "maior_lote": lote,
                "gain": gain,
            }
            rel = {}
            for i, name in enumerate(refs):
                val = mv.mp.mpf(b2f(int(toks[i + 1])))
                ref = refs[name]
                err = abs(val - ref) / abs(ref)
                if err > mv.mp.mpf("1e-15"):
                    raise mv.VerificationError(f"{name} rel err {mv.mp.nstr(err, 6)}")
                rel[name] = mv.mp.nstr(err, 8)
            for k, name in enumerate(["conclusao_base", "conclusao_axia", "util_base", "util_axia", "maior_lote", "gain"]):
                if mtoks[k + 1] != toks[list(refs).index(name) + 1]:
                    raise mv.VerificationError(f"mecanismo bit mismatch for {name}")
            if not (c_base > T > c_ax):
                raise mv.VerificationError("deadline boundary mismatch")
            table = {
                "classification": "A",
                "scenario": "audio period T=4.0 ms (192 samples @48 kHz), service 0.25 ms; baseline same-core DPCs GPU 2.8 + NVMe 0.6 + net 0.45 + USB 0.3 = 4.15 ms; Axia IRQ affinity/MSI-X on 3 cores + GPU burst split into 4 chunks of 0.7 ms",
                "baseline": {
                    "completion_ms": mv.mp.nstr(c_base, 30),
                    "utilization": mv.mp.nstr(u_base, 30),
                    "slack_ms": mv.mp.nstr(T - c_base, 30),
                    "meets_deadline": False,
                    "valid": False,
                },
                "axia": {
                    "completion_ms": mv.mp.nstr(c_ax, 30),
                    "utilization": mv.mp.nstr(u_ax, 30),
                    "slack_ms": mv.mp.nstr(T - c_ax, 30),
                    "max_dpc_ms": mv.mp.nstr(lote, 30),
                    "other_dpcs_per_core_ms": mv.mp.nstr(espera / 3, 30),
                    "completion_gain": mv.mp.nstr(gain, 30),
                    "dpc_burst_reduction": "4x (2.8 -> 0.7 ms)",
                    "meets_deadline": True,
                    "valid": True,
                    "axia_f64_bits": {name: int(toks[i + 1]) for i, name in enumerate(refs)},
                    "axia_f64_rel_errors": rel,
                    "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                    "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest(),
                },
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: conclusao audio 4.4 -> 0.25 ms (17.6x), utilizacao 110% -> 6.25%, folga -0.4 -> +3.75 ms; DPC max 2.8 -> 0.7 ms; 3 nucleos a 1.3833 ms", "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
