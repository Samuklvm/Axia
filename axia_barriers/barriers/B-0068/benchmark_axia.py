#!/usr/bin/env python3
"""B-0068 L6 — deterministic Type A benchmark (3 runs, pinned f64 bits vs mpmath)."""
from __future__ import annotations
import hashlib
import math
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
from mpmath import mp  # noqa: E402

BARRIER_DIR = Path(__file__).resolve().parent
REPO = Path(__file__).resolve().parents[3]
EXPECTED_TEST = [
    "BITS 4656722014701092864 4656721662857371976 4656722102662023086 4649104598143860736 4653775323538653184 4599565002242785280 4650511973027414016",
    "LMK 2067 2066 800 4096",
    "AXIA-OK",
]
EXPECTED_MEC = [
    "MECANISMO 4654470654692058726 4647433340469641216 4599488769436592811",
    "B0068-MECANISMO-OK",
]
REL_TOL = "1e-15"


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
    log = mv.EvidenceLog("B-0068:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_0068_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command(
            [str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"),
            stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"),
            label=f"B-0068:L6:build:{name}",
        )
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command(
                [str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"),
                stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"),
                label=f"B-0068:L6:run:{name}:{i}",
            )
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}: rc={r.exit_code}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}: {outs!r}")
        return exe, outs[0].splitlines()

    try:
        test_exe, lines = run3(REPO / "axia/testes/b0068_mobile_lmk.ax", "b0068_mobile_lmk")
        for exp in EXPECTED_TEST:
            if exp not in lines:
                raise mv.VerificationError(f"test output mismatch: {lines!r}; missing {exp!r}")
        mec_exe, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        for exp in EXPECTED_MEC:
            if exp not in lines2:
                raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}; missing {exp!r}")
        toks = lines[0].split()
        with mv.mp.workdps(100):
            limite = mp.mpf(2048); t2066 = mp.mpf(51198) / 25
            t2067 = mp.mpf(51201) / 25; pico = mp.mpf(670)
            folga = mp.mpf(1378); ocupacao = mp.mpf(335) / 1024
            estresse = mp.mpf(830)
            refs = {
                "limite": limite, "t2066": t2066, "t2067": t2067,
                "pico": pico, "folga": folga, "ocupacao": ocupacao, "estresse": estresse,
            }
            bounds = {}
            scenario = "Jetsam ceiling 2048 MiB, contexto 4096 tokens: baseline pesos fp16 1400 MiB + KV 0,12 MiB/token vs Axia int4 350 MiB + KV paginado cap 96 MiB"
            baseline = {
                "weights_MiB": 1400, "workspace_MiB": 320, "runtime_MiB": 80,
                "fixed_MiB": 1800, "kv_MiB_per_token": 0.12,
                "footprint_t2066_MiB": mv.mp.nstr(t2066, 30),
                "footprint_t2067_MiB": mv.mp.nstr(t2067, 30),
                "killed_at_token": 2067, "survives_4096": False,
            }
            axia_metrics = {
                "weights_int4_MiB": 350, "workspace_MiB": 160, "runtime_MiB": 64,
                "kv_cap_MiB": 96, "kv_saturation_token": 800,
                "peak_MiB": 670, "headroom_MiB": 1378,
                "occupancy": mv.mp.nstr(ocupacao, 30),
                "stress_double_workspace_MiB": 830,
                "survives_4096": True,
            }

            if len(toks) != len(refs) + 1:
                raise mv.VerificationError(f"token count mismatch: {len(toks)} vs {len(refs) + 1}")
            rel = {}
            bits_map = {}
            for idx, (name, ref) in enumerate(refs.items()):
                bits = int(toks[idx + 1])
                bits_map[name] = bits
                val = mv.mp.mpf(b2f(bits))
                if ref is None:
                    lo, hi = bounds[name]
                    if not (lo <= val <= hi):
                        raise mv.VerificationError(f"{name} value {mv.mp.nstr(val, 12)} outside [{lo}, {hi}]")
                    rel[name] = "in_bound"
                else:
                    ref = mv.mp.mpf(ref)
                    err = abs(val - ref) / abs(ref)
                    if err > mv.mp.mpf(REL_TOL):
                        raise mv.VerificationError(f"{name} rel err {mv.mp.nstr(err, 6)} > {REL_TOL}")
                    rel[name] = mv.mp.nstr(err, 8)
            table = {
                "classification": "A",
                "scenario": scenario,
                "baseline": baseline,
                "axia": {
                    **axia_metrics,
                    "axia_f64_bits": bits_map,
                    "axia_f64_rel_errors": rel,
                    "binary_sha256_test": hashlib.sha256(test_exe.read_bytes()).hexdigest(),
                    "binary_sha256_mec": hashlib.sha256(mec_exe.read_bytes()).hexdigest(),
                },
                "deterministic_repeats": 3,
            }
        log.add({
            "kind": "benchmark_table",
            "label": "Tipo A deterministico: baseline vs mecanismo Axia, bits f64 conferidos contra mpmath 100 digs",
            "table": table,
            "passed": True,
        })
        log.add({
            "kind": "determinism",
            "label": "3 execucoes identicas por binario (teste e mecanismo)",
            "passed": True,
        })
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
