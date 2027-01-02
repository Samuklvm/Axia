#!/usr/bin/env python3
"""B-0035 L6 — deterministic Type A benchmark: unsorted LRU thrash vs expert-grouped batches."""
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
EXPECTED_BITS = "BITS 0 4606900943823306752 4755801206503243776 4733283208366391296 4629700416936869888 4724276009111650304"
EXPECTED_AUX = "MOE 128 128 128 4 4 8589934592 268435456"
EXPECTED_MEC = "MECANISMO 4755801206503243776 4733283208366391296 4629700416936869888 128 4"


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
    log = mv.EvidenceLog("B-0035:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0035_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0035:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0035:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0035_moe_thrash.ax", "b0035_moe_thrash")
        if EXPECTED_BITS not in lines or EXPECTED_AUX not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != "B0035-MECANISMO-OK":
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = lines[0].split()
        with mv.mp.workdps(100):
            Se = mv.mp.mpf(64) * 1024 * 1024
            refs = {
                "hit_k3": mv.mp.mpf(0),
                "hit_k4": mv.mp.mpf(124) / 128,
                "bytes_k3": 128 * Se,
                "bytes_k4": 4 * Se,
                "ganho": (128 * Se) / (4 * Se),
                "expert_bytes": Se,
            }
            rel = {}
            for i, (name, ref) in enumerate(refs.items()):
                val = mv.mp.mpf(b2f(int(toks[i + 1])))
                err = abs(val - ref) / abs(ref) if ref != 0 else abs(val)
                if err > mv.mp.mpf("1e-12"):
                    raise mv.VerificationError(f"{name} rel err {mv.mp.nstr(err, 6)}")
                rel[name] = mv.mp.nstr(err, 8)
            meco = lines2[0].split()
            ref_mec = [128 * Se, 4 * Se, mv.mp.mpf(32)]
            for i, ref in enumerate(ref_mec):
                val = mv.mp.mpf(b2f(int(meco[i + 1])))
                if abs(val - ref) > mv.mp.mpf("1e-12") * ref:
                    raise mv.VerificationError("mecanismo ref mismatch")
            table = {
                "classification": "A",
                "scenario": "MoE 4 especialistas ativos de 64 MiB, 128 despachos em ciclo; LRU K=3 vs K=4/agrupado",
                "baseline": {"capacity": 3, "misses": 128, "bytes_read": 8589934592, "hit_rate": "0", "valid": False},
                "axia": {"capacity": 4, "misses": 4, "bytes_read": 268435456, "hit_rate": "0.96875", "speedup": "32x",
                         "grouped_capacity_1": {"misses": 4, "bytes_read": 268435456},
                         "axia_f64_bits": {k: int(toks[i + 1]) for i, k in enumerate(refs)},
                         "axia_f64_rel_errors": rel,
                         "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest(),
                         "valid": True},
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: 8 GiB -> 256 MiB, faltas 128 -> 4, ganho 32x (K=4 e agrupamento K=1)", "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
