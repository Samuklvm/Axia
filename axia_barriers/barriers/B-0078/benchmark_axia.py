#!/usr/bin/env python3
"""B-0078 L6 — deterministic Type A benchmark."""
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
TEST_REL = 'axia/testes/b0078_scratchpad_ceiling.ax'
MEC_REL = 'axia_barriers/barriers/B-0078/src/mecanismo.ax'
EXPECTED_TEST = ['BITS 4728779608739020800 4701758010974797824 4634204016564240384 4636033603912859648 4598175219545276416 4625196817309499392 4602678819172646912 4674736413210574848', 'SCRATCHPAD 256 4 65536 64 90 4 524288', 'AXIA-OK']
EXPECTED_MEC = ['MECANISMO 4728779608739020800 4701758010974797824 4634204016564240384 64 90 4', 'B0078-MECANISMO-OK']
BITS_NAMES = ['naive', 'tiled', 'speedup', 't_max', 'ai_base', 'ai_tiled', 'ws_ratio', 'tiled_ws']
BITS_TOL = '1e-15'


def axia_binary() -> Path:
    machine = platform.machine().lower()
    arm = machine in ("arm64", "aarch64")
    if sys.platform.startswith("win"):
        target, exe = ("windows-arm64" if arm else "windows-x64"), "axia.exe"
    else:
        target, exe = ("linux-arm64" if arm else "linux-x64"), "axia"
    return REPO / "axia" / "bin" / target / exe


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits & ((1 << 64) - 1)))[0]


def main():
    log = mv.EvidenceLog("B-0078:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0078_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command(
            [str(axia), "build", str(src), "-o", str(exe)],
            cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"),
            stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"),
            label=f"B-0078:L6:build:{name}",
        )
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command(
                [str(exe)],
                cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"),
                stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"),
                label=f"B-0078:L6:run:{name}:{i}",
            )
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}: rc={r.exit_code}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}: {outs}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / TEST_REL, 'b0078_scratchpad_ceiling')
        for expected in EXPECTED_TEST:
            if expected not in lines:
                raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(REPO / MEC_REL, "mecanismo")
        for expected in EXPECTED_MEC:
            if expected not in lines2:
                raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = lines[0].split()
        if toks[0] != "BITS" or len(toks) != len(BITS_NAMES) + 1:
            raise mv.VerificationError(f"unexpected BITS line: {lines[0]!r}")
        with mv.mp.workdps(100):
            n = mv.mp.mpf(256); e = mv.mp.mpf(4); S = mv.mp.mpf(65536); T = mv.mp.mpf(64)
            naive = 2 * e * n**3
            tiled = (n / T)**3 * (2 * T * T * e)
            refs = {
                "naive": naive,
                "tiled": tiled,
                "speedup": naive / tiled,
                "t_max": mv.mp.floor(mv.mp.sqrt(S / (2 * e))),
                "ai_base": (2 * n**3) / naive,
                "ai_tiled": (2 * n**3) / tiled,
                "ws_ratio": (2 * T * T * e) / S,
                "tiled_ws": 2 * T * T * e,
            }
            table = {
                "classification": "A",
                "scenario": "matmul 256x256 f32, scratchpad/TCM 64 KiB; sem tiling vs tiling T=64 (32 KiB, T_max=90)",
                "baseline": {"dram_traffic_bytes": mv.mp.nstr(refs["naive"], 30), "ai_flop_per_B": mv.mp.nstr(refs["ai_base"], 30), "full_matrices_bytes": "524288", "valid": False},
                "axia": {"dram_traffic_bytes": mv.mp.nstr(refs["tiled"], 30), "ai_flop_per_B": mv.mp.nstr(refs["ai_tiled"], 30), "speedup": mv.mp.nstr(refs["speedup"], 30), "t_max": mv.mp.nstr(refs["t_max"], 30), "working_set_ratio": mv.mp.nstr(refs["ws_ratio"], 30), "valid": True},
                "deterministic_repeats": 3,
            }
            rel = {}
            for idx, name in enumerate(BITS_NAMES, start=1):
                val = mv.mp.mpf(bits_to_float(int(toks[idx])))
                ref = refs[name]
                err = abs(val - ref) / abs(ref) if ref != 0 else abs(val - ref)
                if err > mv.mp.mpf(BITS_TOL):
                    raise mv.VerificationError(
                        f"Axia f64 {name} relative error {mv.mp.nstr(err, 6)} > {BITS_TOL}"
                    )
                rel[name] = mv.mp.nstr(err, 8)
            table["axia"]["axia_f64_bits"] = {name: int(toks[idx]) for idx, name in enumerate(BITS_NAMES, start=1)}
            table["axia"]["axia_f64_rel_errors"] = rel
            table["axia"]["binary_sha256_test"] = hashlib.sha256(exe.read_bytes()).hexdigest()
            table["axia"]["binary_sha256_mec"] = hashlib.sha256(exe2.read_bytes()).hexdigest()
        log.add({"kind": "benchmark_table", "label": 'Tipo A: trafego DRAM 128 MiB -> 2 MiB (64x), AI 0,25 -> 16 FLOP/B, T=64 <= T_max=90, working set 32 KiB', "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
