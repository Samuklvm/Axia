#!/usr/bin/env python3
"""B-0100 L6 - deterministic Type A benchmark: full CJK MSDF atlas vs on-demand SDF cache."""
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
EXPECTED_TEST = ("BITS 4732522346319970304 4725269967623159808 4732720258412969984 "
                 "4725401909018492928 4715268809856909312 4613937818241073151 "
                 "4599075939470750515 4624633867356078080 4621819117588971519 "
                 "4604772289311932416")
EXPECTED_MEC = "MECANISMO 4096 3000 5000 12288000 16777216 4634854377692069888"
MEC_MARKER = "B0100-MECANISMO-OK"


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
    log = mv.EvidenceLog("B-0100:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0100_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0100:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0100:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0100_cjk_atlas.ax", "b0100_cjk_atlas")
        if EXPECTED_TEST not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != MEC_MARKER:
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = lines[0].split()
        with mv.mp.workdps(100):
            G = mv.mp.mpf(20000)
            cell = mv.mp.mpf(64)
            page = mv.mp.mpf(4096)
            ws = mv.mp.mpf(3000)
            slots = (page / cell) ** 2
            raw_msdf = G * cell * cell * 3
            raw_sdf = G * cell * cell
            pages = mv.mp.mpf(5)
            msdf_atlas = pages * page * page * 3
            sdf_atlas = pages * page * page
            cache = page * page
            gen_msdf = G * mv.mp.mpf("0.00015")
            gen_cache = ws * mv.mp.mpf("0.0001")
            refs = {
                "raw_msdf": raw_msdf, "raw_sdf": raw_sdf, "msdf_atlas": msdf_atlas,
                "sdf_atlas": sdf_atlas, "cache_bytes": cache, "gen_msdf_s": gen_msdf,
                "gen_cache_s": gen_cache, "mem_reduction": msdf_atlas / cache,
                "time_speedup": gen_msdf / gen_cache, "fill": ws / slots,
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
                "scenario": "20k CJK glyphs, 64x64 cells, 4096x4096 atlas pages, MSDF 3 channels vs on-demand SDF cache with 3000-glyph working set",
                "baseline": {"msdf_atlas_bytes": "251658240", "sdf_atlas_bytes": "83886080",
                             "pages": "5", "gen_s": "3.0", "memory_budget_128MiB": "EXCEEDED", "valid": False},
                "axia": {"cache_bytes": "16777216", "pages": "1", "gen_s": "0.3",
                         "memory_reduction": "15", "time_speedup": "10",
                         "fill_ratio": mv.mp.nstr(ws / slots, 30), "memory_budget_128MiB": "FITS",
                         "valid": True,
                         "axia_f64_bits": {k: int(toks[i + 1]) for i, k in enumerate(refs)},
                         "axia_f64_rel_errors": rel,
                         "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest()},
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: atlas MSDF 240 MiB/3,0 s -> cache SDF 16 MiB/0,3 s (15x memoria, 10x tempo)",
                 "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execuções idênticas por binário", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
