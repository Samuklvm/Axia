#!/usr/bin/env python3
"""B-0055 L6 — deterministic Type A benchmark: baseline minifilter scan vs content-hash cache."""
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
EXPECTED_TEST = "BITS 4650981097988598443 4657184542592510635 4647005263942560428 4659127013134914902 4653674168468897792 4612403381467664017 4617076811267570785 4605380978949069210"
EXPECTED_MEC = "MECANISMO 4659127013134914902 4653674168468897792 4612403381467664017 4617076811267570785"


def axia_binary() -> Path:
    m = platform.machine().lower()
    arm = m in ("arm64", "aarch64")
    if sys.platform.startswith("win"):
        t, exe = ("windows-arm64" if arm else "windows-x64"), "axia.exe"
    else:
        t, exe = ("linux-arm64" if arm else "linux-x64"), "axia"
    return REPO / "axia" / "bin" / t / exe


def b2f(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0055:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0055_l6_"))
    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0055:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0055:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()
    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0055_minifilter_io.ax", "b0055_minifilter_io")
        if EXPECTED_TEST not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != "B0055-MECANISMO-OK":
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = EXPECTED_TEST.split()
        mtoks = EXPECTED_MEC.split()
        with mv.mp.workdps(100):
            N = mv.mp.mpf(5000)
            U = mv.mp.mpf(1000)
            s = mv.mp.mpf("0.5")
            vs = mv.mp.mpf(1200)
            vd = mv.mp.mpf(3000)
            cb = mv.mp.mpf(35)
            cc = mv.mp.mpf(5)
            copen = mv.mp.mpf(10)
            per = cb + s / vs * 1000000
            native = N * s / vd * 1000 + N * copen / 1000
            base_oh = N * per / 1000
            axia_oh = (U * per + (N - U) * cc) / 1000
            base_total = native + base_oh
            axia_total = native + axia_oh
            gain_total = base_total / axia_total
            oh_reduction = base_oh / axia_oh
            refs = {
                "native_ms": native,
                "base_oh_ms": base_oh,
                "axia_oh_ms": axia_oh,
                "base_total_ms": base_total,
                "axia_total_ms": axia_total,
                "gain_total": gain_total,
                "oh_reduction": oh_reduction,
                "cache_hit": (N - U) / N,
            }
            rel = {}
            for i, name in enumerate(refs):
                val = mv.mp.mpf(b2f(int(toks[i + 1])))
                ref = refs[name]
                err = abs(val - ref) / abs(ref)
                if err > mv.mp.mpf("1e-15"):
                    raise mv.VerificationError(f"{name} rel err {mv.mp.nstr(err, 6)}")
                rel[name] = mv.mp.nstr(err, 8)
            for k, name in enumerate(["base_total_ms", "axia_total_ms", "gain_total", "oh_reduction"]):
                if mtoks[k + 1] != toks[list(refs).index(name) + 1]:
                    raise mv.VerificationError(f"mecanismo bit mismatch for {name}")
            if not (base_total > 3 * native and axia_total < mv.mp.mpf("1.6") * native):
                raise mv.VerificationError("slowdown boundary mismatch")
            table = {
                "classification": "A",
                "scenario": "5000 opens of 0.5 MB files, 1000 unique (5x amplification), disk 3000 MB/s, open 10 us, filter callback 35 us, scan 1200 MB/s, cache lookup 5 us",
                "baseline": {
                    "native_floor_ms": mv.mp.nstr(native, 30),
                    "overhead_ms": mv.mp.nstr(base_oh, 30),
                    "total_ms": mv.mp.nstr(base_total, 30),
                    "slowdown_vs_native": mv.mp.nstr(base_total / native, 30),
                    "valid": False,
                },
                "axia": {
                    "overhead_ms": mv.mp.nstr(axia_oh, 30),
                    "total_ms": mv.mp.nstr(axia_total, 30),
                    "slowdown_vs_native": mv.mp.nstr(axia_total / native, 30),
                    "total_gain": mv.mp.nstr(gain_total, 30),
                    "overhead_reduction": mv.mp.nstr(oh_reduction, 30),
                    "cache_hit_rate": mv.mp.nstr((N - U) / N, 30),
                    "unique_files_still_scanned": "1000/1000 (100%)",
                    "scanned_overhead_ms": mv.mp.nstr(U * per / 1000, 30),
                    "cache_lookup_overhead_ms": mv.mp.nstr((N - U) * cc / 1000, 30),
                    "valid": True,
                    "axia_f64_bits": {name: int(toks[i + 1]) for i, name in enumerate(refs)},
                    "axia_f64_rel_errors": rel,
                    "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                    "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest(),
                },
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: 3141.67 -> 1355.0 ms (2.3186x); imposto 2258.33 -> 471.67 ms (4.7880x); desaceleracao 3.5566x -> 1.5340x; 1000 unicos ainda varridos", "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
