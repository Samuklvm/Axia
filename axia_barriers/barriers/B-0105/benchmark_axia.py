#!/usr/bin/env python3
"""B-0105 L6 — deterministic Type A benchmark: particle overdraw collapse vs screen-size clamp."""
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
    "BITS 4727110763762679807 4588040318943841851 4625841365404317392 "
    "4632618520796987391 4719561303251746816 4580379587891293581 "
    "4633786751901499392 4614696893581099007 4606332207022573368 "
    "4606402270757462235 4623704092835839999 4610479282544200874"
)
EXPECTED_FILL = "FILL 2000 2073600 4 0 181 0"
EXPECTED_MEC = (
    "MECANISMO 4719561303251746816 4580379587891293581 4633786751901499392 "
    "4614696893581099007 364 361"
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
    log = mv.EvidenceLog("B-0105:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0105_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command(
            [str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0105:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command(
                [str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"),
                stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"),
                label=f"B-0105:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0105_particle_overdraw.ax", "b0105_particle_overdraw")
        if EXPECTED_BITS not in lines or EXPECTED_FILL not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != "B0105-MECANISMO-OK":
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = lines[0].split()
        names = ["frag", "tempo", "fps", "overdraw", "frag_lim", "tempo_lim", "fps_lim",
                 "ganho", "d_estrela", "d_c", "ganho_025", "sqrt3"]
        with mv.mp.workdps(100):
            N = mv.mp.mpf(2000)
            r = mv.mp.mpf(1) / 16
            H = mv.mp.mpf(1080)
            W = mv.mp.mpf(1920)
            R = mv.mp.mpf("2e9")
            coef = 3 * r * r * H * H
            d = mv.mp.mpf("0.5")
            frag = N * coef / (d * d)
            tempo = frag / R
            frag_lim = N * mv.mp.mpf(128) ** 2
            refs = {
                "frag": frag,
                "tempo": tempo,
                "fps": 1 / tempo,
                "overdraw": frag / (W * H),
                "frag_lim": frag_lim,
                "tempo_lim": frag_lim / R,
                "fps_lim": R / frag_lim,
                "ganho": frag / frag_lim,
                "d_estrela": mv.mp.sqrt(N * coef * mv.mp.mpf(60) / R),
                "d_c": r * H * mv.mp.sqrt(3) / 128,
                "ganho_025": (N * coef / (mv.mp.mpf("0.25") ** 2)) / frag_lim,
                "sqrt3": mv.mp.sqrt(3),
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
                "scenario": "1920x1080, FOV 60, N=2000 billboards r=1/16 m, R=2 Gpx/s, alvo 60 fps, d=0.5 m",
                "baseline": {
                    "fragments_d05": "109350000",
                    "frame_time_ms_d05": "54.675",
                    "fps_d05": "18.28989483310471",
                    "overdraw_d05": "52.734375x",
                    "critical_distance_m": mv.mp.nstr(refs["d_estrela"], 30),
                    "scan_collapses": "4/5 distancias [1.0, 0.75, 0.5, 0.25, 0.1]",
                    "fine_scan_violations": 181,
                    "valid": False,
                },
                "axia": {
                    "clamp_side_px": 128,
                    "fragments_cap": "32768000",
                    "frame_time_ms_cap": "16.384",
                    "fps_cap": "61.03515625",
                    "gain_d05": "54675/16384 = 3.33709716796875x",
                    "gain_d025": "13.348388671875x",
                    "clamp_engage_distance_m": mv.mp.nstr(refs["d_c"], 30),
                    "scan_collapses": 0,
                    "fine_scan_violations": 0,
                    "valid": True,
                    "axia_f64_bits": bits_out,
                    "axia_f64_rel_errors": rel,
                    "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                    "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest(),
                },
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table",
                 "label": "Tipo A: 109.35M fragmentos (18.29 fps) -> clamp 128 px = 32.768M (16.384 ms, 61.035 fps), ganho 3.337x em d=0.5 m",
                 "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
