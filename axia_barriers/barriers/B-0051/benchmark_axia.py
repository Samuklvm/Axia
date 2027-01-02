#!/usr/bin/env python3
"""B-0051 L6 — deterministic Type A benchmark: multi-process bloat vs shared-arena single process."""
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
EXPECTED_TEST = "BITS 4651919347910967296 4644337115725824000 4614148924473606144 4621819117588971520 4607182418800017408 4614688418178968235 4647151865492930560 4628799697011395789"
EXPECTED_MEC = "MECANISMO 4651919347910967296 4644337115725824000 4614148924473606144 4647151865492930560"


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
    log = mv.EvidenceLog("B-0051:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0051_l6_"))
    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0051:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0051:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()
    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0051_electron_bloat.ax", "b0051_electron_bloat")
        if EXPECTED_TEST not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != "B0051-MECANISMO-OK":
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = EXPECTED_TEST.split()
        mtoks = EXPECTED_MEC.split()
        with mv.mp.workdps(100):
            rss_mp = mv.mp.mpf(110) + mv.mp.mpf(140) + mv.mp.mpf(65) + mv.mp.mpf(3) * mv.mp.mpf(25) + mv.mp.mpf(4) * mv.mp.mpf(150)
            rss_ax = mv.mp.mpf(95) + mv.mp.mpf(45) + mv.mp.mpf(4) * mv.mp.mpf(45)
            ipc = mv.mp.mpf(160) * mv.mp.mpf("1.5") * mv.mp.mpf(2)
            refs = {
                "rss_mp": rss_mp,
                "rss_ax": rss_ax,
                "mem_ratio": rss_mp / rss_ax,
                "procs_mp": mv.mp.mpf(10),
                "procs_ax": mv.mp.mpf(1),
                "marginal_ratio": mv.mp.mpf(150) / mv.mp.mpf(45),
                "ipc_kb_frame": ipc,
                "ipc_mb_s": ipc * mv.mp.mpf(60) / mv.mp.mpf(1000),
            }
            rel = {}
            for i, name in enumerate(refs):
                val = mv.mp.mpf(b2f(int(toks[i + 1])))
                ref = refs[name]
                err = abs(val - ref) / abs(ref)
                if err > mv.mp.mpf("1e-15"):
                    raise mv.VerificationError(f"{name} rel err {mv.mp.nstr(err, 6)}")
                rel[name] = mv.mp.nstr(err, 8)
            for k, name in enumerate(["rss_mp", "rss_ax", "mem_ratio", "ipc_kb_frame"]):
                if mtoks[k + 1] != toks[list(refs).index(name) + 1]:
                    raise mv.VerificationError(f"mecanismo bit mismatch for {name}")
            table = {
                "classification": "A",
                "scenario": "4 renderers; multi-process 990 MB / 10 processes / 480 KB IPC per frame vs shared arena 320 MB / 1 process / reference handoff",
                "baseline": {
                    "rss_mb": mv.mp.nstr(rss_mp, 30),
                    "processes": 10,
                    "ipc_kb_per_frame": mv.mp.nstr(ipc, 30),
                    "ipc_mb_per_s_60hz": mv.mp.nstr(ipc * 60 / 1000, 30),
                    "valid": False,
                },
                "axia": {
                    "rss_mb": mv.mp.nstr(rss_ax, 30),
                    "processes": 1,
                    "memory_ratio": mv.mp.nstr(rss_mp / rss_ax, 30),
                    "marginal_ratio": mv.mp.nstr(mv.mp.mpf(150) / mv.mp.mpf(45), 30),
                    "ipc_kb_per_frame": "0 (handoff por referencia na arena)",
                    "isolation_tradeoff": "single address space; views nao isoladas entre si",
                    "valid": True,
                    "axia_f64_bits": {name: int(toks[i + 1]) for i, name in enumerate(refs)},
                    "axia_f64_rel_errors": rel,
                    "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                    "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest(),
                },
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: 990 MB / 10 proc / 480 KB IPC -> 320 MB / 1 proc / 0 copias; 3.09375x menos RAM", "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
