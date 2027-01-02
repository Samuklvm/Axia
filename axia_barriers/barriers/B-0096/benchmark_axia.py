#!/usr/bin/env python3
"""B-0096 L6 - deterministic Type A benchmark: full hash vs Merkle page cache."""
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
EXPECTED_TEST = ("BITS 4738913546761404416 4642075800181426087 4711890766538997760 "
                 "4739001502322917376 4688430280778711040 4657628823534947879 "
                 "4649398421617736051 4738913621923332096")
EXPECTED_MEC = "MECANISMO 942548846 15 4 4657628823534947879"
MEC_MARKER = "B0096-MECANISMO-OK"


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
    log = mv.EvidenceLog("B-0096:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0096_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0096:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0096:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0096_sig_verify.ax", "b0096_sig_verify")
        if EXPECTED_TEST not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != MEC_MARKER:
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = lines[0].split()
        with mv.mp.workdps(100):
            base_cycles = mv.mp.mpf(671188640)
            tree_cycles = mv.mp.mpf(10485120)
            cold = base_cycles + tree_cycles
            reload_c = mv.mp.mpf(272800)
            worst = mv.mp.mpf(671197600)
            refs = {
                "base_cycles": base_cycles,
                "base_ms": base_cycles / mv.mp.mpf(3000000),
                "tree_cycles": tree_cycles,
                "cold_cycles": cold,
                "reload_cycles": reload_c,
                "speedup": base_cycles / reload_c,
                "amort_speedup": (1000 * base_cycles) / (cold + 999 * reload_c),
                "worst_reload": worst,
            }
            rel = {}
            for i, (name, ref) in enumerate(refs.items()):
                val = mv.mp.mpf(b2f(int(toks[i + 1])))
                err = abs(val - ref) / abs(ref)
                if err > mv.mp.mpf("1e-15"):
                    raise mv.VerificationError(f"{name} rel err {mv.mp.nstr(err, 6)}")
                rel[name] = mv.mp.nstr(err, 8)
            table = {
                "classification": "A",
                "scenario": "64 MiB signed binary, SHA-256 10 cycles/B + 100k cycles signature at 3 GHz",
                "baseline": {"cycles_per_load": "671188640", "ms_per_load": mv.mp.nstr(base_cycles / mv.mp.mpf(3000000), 30),
                             "valid": False, "note": "full rehash of every page on every load"},
                "axia": {"cycles_per_reload_4_pages": "272800",
                         "ms_per_reload": mv.mp.nstr(reload_c / mv.mp.mpf(3000000), 30),
                         "speedup_reload": mv.mp.nstr(base_cycles / reload_c, 30),
                         "amortized_speedup_1000_loads": mv.mp.nstr((1000 * base_cycles) / (cold + 999 * reload_c), 30),
                         "tree_extra_cycles": "10485120", "honest_boundary": "all 16384 pages dirty => 671197600 > baseline",
                         "valid": True, "axia_f64_bits": {k: int(toks[i + 1]) for i, k in enumerate(refs)},
                         "axia_f64_rel_errors": rel,
                         "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest()},
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: 671.188.640 -> 272.800 ciclos por recarga (2.460x); 703x amortizado em 1000 cargas",
                 "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execuções idênticas por binário", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
