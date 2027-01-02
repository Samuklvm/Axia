#!/usr/bin/env python3
"""B-0099 L6 - deterministic Type A benchmark: RGBA8 expansion vs compressed ASTC tiles."""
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
EXPECTED_TEST = ("BITS 4724276009111650304 4706261610602168320 4625196817309499392 "
                 "4742290407621132288 4724276009111650304 4638926383047110030 "
                 "4620911984537628046 4708715857994317824 4612046306397577544 "
                 "4623485449451098603")
EXPECTED_MEC = "MECANISMO 4096 1024 256 16384 522240 4623395377458551194"
MEC_MARKER = "B0099-MECANISMO-OK"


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
    log = mv.EvidenceLog("B-0099:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0099_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0099:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0099:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0099_rgba8_expand.ax", "b0099_rgba8_expand")
        if EXPECTED_TEST not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != MEC_MARKER:
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = lines[0].split()
        with mv.mp.workdps(100):
            W = mv.mp.mpf(4096); H = mv.mp.mpf(4096); T = mv.mp.mpf(16)
            bw = mv.mp.mpf(8) * mv.mp.mpf(10) ** 9
            P = mv.mp.mpf(1920) * mv.mp.mpf(1080)
            rgba8 = W * H * 4
            astc = (W / 8) * (H / 8) * 16
            refs = {
                "rgba8_bytes": rgba8, "astc_bytes": astc, "ratio_astc": rgba8 / astc,
                "mem16_rgba": T * rgba8, "mem16_astc": T * astc,
                "upload16_rgba_ms": T * rgba8 / bw * 1000, "upload16_astc_ms": T * astc / bw * 1000,
                "decode_cycles": (P / 64) * 200,
                "decode_ms": ((P / 64) * 200) / (mv.mp.mpf(3) * mv.mp.mpf(10) ** 9) * 1000,
                "decode_pct": (((P / 64) * 200) / (mv.mp.mpf(3) * mv.mp.mpf(10) ** 9) * 1000) / (mv.mp.mpf(1000) / 60) * 100,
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
                "scenario": "16 textures 4096x4096, RGBA8 32 bpp vs ASTC 8x8 2 bpp; upload 8 GB/s; 1080p software block decode 200 cycles/block at 3 GHz",
                "baseline": {"memory_bytes": "1073741824", "upload_ms": mv.mp.nstr(refs["upload16_rgba_ms"], 30),
                             "read_bw_60fps_Bps": "497664000", "valid": False},
                "axia": {"memory_bytes": "67108864", "upload_ms": mv.mp.nstr(refs["upload16_astc_ms"], 30),
                         "ratio": "16", "decode_ms": mv.mp.nstr(refs["decode_ms"], 30),
                         "decode_pct_60hz_budget": mv.mp.nstr(refs["decode_pct"], 30),
                         "read_bw_saved_Bps": "466560000", "valid": True,
                         "axia_f64_bits": {k: int(toks[i + 1]) for i, k in enumerate(refs)},
                         "axia_f64_rel_errors": rel,
                         "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest()},
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: 1 GiB -> 64 MiB e upload 134,2 -> 8,39 ms (16x); decodificacao 2,16 ms/frame (12,96% do orcamento)",
                 "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execuções idênticas por binário", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
