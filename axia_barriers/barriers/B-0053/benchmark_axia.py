#!/usr/bin/env python3
"""B-0053 L6 — deterministic Type A benchmark: VBS/HVCI tax baseline vs mitigated tax."""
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
EXPECTED_TEST = "BITS 4639622409865920512 4629784859429883085 4624859047337446605 4614523286192631317 4625565549528990351 4624909149883301101 4633327232581326545 4634243560082177139 4617004686698975759"
EXPECTED_MEC = "MECANISMO 4639622409865920512 4629784859429883085 4617004686698975759 4607711894874744096"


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
    log = mv.EvidenceLog("B-0053:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0053_l6_"))
    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0053:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0053:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()
    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0053_vbs_hvci.ax", "b0053_vbs_hvci")
        if EXPECTED_TEST not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != "B0053-MECANISMO-OK":
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = EXPECTED_TEST.split()
        mtoks = EXPECTED_MEC.split()
        with mv.mp.workdps(100):
            sys_b = mv.mp.mpf(80000) * mv.mp.mpf("1.2") / 1000
            mem_b = mv.mp.mpf(2000000000) * mv.mp.mpf("0.0005") * mv.mp.mpf(40) / 1000000
            code_b = mv.mp.mpf(1500) * mv.mp.mpf(12) / 1000
            tax_base = sys_b + mem_b + code_b
            tax_ax = sys_b / 4 + mem_b / 8 + code_b / 5
            frame_base = mv.mp.mpf(15) * (1 + tax_base / 1000)
            frame_ax = mv.mp.mpf(15) * (1 + tax_ax / 1000)
            refs = {
                "tax_base": tax_base,
                "tax_ax": tax_ax,
                "pct_base": tax_base / 10,
                "pct_ax": tax_ax / 10,
                "frame_base": frame_base,
                "frame_ax": frame_ax,
                "fps_base": mv.mp.mpf(1000) / frame_base,
                "fps_ax": mv.mp.mpf(1000) / frame_ax,
                "reduction": tax_base / tax_ax,
            }
            speedup = frame_base / frame_ax
            rel = {}
            for i, name in enumerate(refs):
                val = mv.mp.mpf(b2f(int(toks[i + 1])))
                ref = refs[name]
                err = abs(val - ref) / abs(ref)
                if err > mv.mp.mpf("1e-15"):
                    raise mv.VerificationError(f"{name} rel err {mv.mp.nstr(err, 6)}")
                rel[name] = mv.mp.nstr(err, 8)
            mec_pairs = [("tax_base", "tax_base"), ("tax_ax", "tax_ax"), ("reduction", "reduction")]
            for k, (mname, tname) in enumerate(mec_pairs):
                if mtoks[k + 1] != toks[list(refs).index(tname) + 1]:
                    raise mv.VerificationError(f"mecanismo bit mismatch for {mname}")
            if mtoks[4] != str(4607711894874744096):
                raise mv.VerificationError("mecanismo speedup bit mismatch")
            val = mv.mp.mpf(b2f(4607711894874744096))
            if abs(val - speedup) / speedup > mv.mp.mpf("1e-15"):
                raise mv.VerificationError("mecanismo speedup rel err")
            if not (frame_ax < mv.mp.mpf(1000) / 60 < frame_base):
                raise mv.VerificationError("60 Hz budget boundary mismatch")
            table = {
                "classification": "A",
                "scenario": "80k syscalls/s @1.2us + 2e9 accesses/s @0.05% TLB miss *40ns SLAT + 1500 exec grants/s @12us HVCI; useful frame 15 ms",
                "baseline": {
                    "tax_ms_per_s": mv.mp.nstr(tax_base, 30),
                    "percent_of_core": mv.mp.nstr(tax_base / 10, 30),
                    "frame_ms": mv.mp.nstr(frame_base, 30),
                    "fps": mv.mp.nstr(mv.mp.mpf(1000) / frame_base, 30),
                    "meets_60hz": False,
                    "valid": False,
                },
                "axia": {
                    "tax_ms_per_s": mv.mp.nstr(tax_ax, 30),
                    "percent_of_core": mv.mp.nstr(tax_ax / 10, 30),
                    "frame_ms": mv.mp.nstr(frame_ax, 30),
                    "fps": mv.mp.nstr(mv.mp.mpf(1000) / frame_ax, 30),
                    "frame_speedup": mv.mp.nstr(speedup, 30),
                    "tax_reduction": mv.mp.nstr(tax_base / tax_ax, 30),
                    "vbs_hvci_still_active": True,
                    "meets_60hz": True,
                    "valid": True,
                    "axia_f64_bits": {name: int(toks[i + 1]) for i, name in enumerate(refs)},
                    "axia_f64_rel_errors": rel,
                    "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                    "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest(),
                },
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: 154 -> 32.6 ms/s (4.7239x), 15.4% -> 3.26%; frame 17.31 -> 15.489 ms (57.77 -> 64.56 FPS); VBS/HVCI ativos", "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
