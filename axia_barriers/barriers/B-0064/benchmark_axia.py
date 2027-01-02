#!/usr/bin/env python3
"""B-0064 L6 — deterministic Type A benchmark (3 runs, pinned f64 bits vs mpmath)."""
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
    "BITS 4732865943703650304 4722791599694675968 4616828475821778309 4605698009383043072 4712199248270065664 4535052767168823296",
    "ENTIDADES 2000000 4096 8000000 147456 47901696 872413",
    "AXIA-OK",
]
EXPECTED_MEC = [
    "MECANISMO 100000 2048 12800000 2824576 4616788206793919938 4604240950317809664",
    "B0064-MECANISMO-OK",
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
    log = mv.EvidenceLog("B-0064:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_0064_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command(
            [str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"),
            stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"),
            label=f"B-0064:L6:build:{name}",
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
                label=f"B-0064:L6:run:{name}:{i}",
            )
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}: rc={r.exit_code}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}: {outs!r}")
        return exe, outs[0].splitlines()

    try:
        test_exe, lines = run3(REPO / "axia/testes/b0064_entity_mem.ax", "b0064_entity_mem")
        for exp in EXPECTED_TEST:
            if exp not in lines:
                raise mv.VerificationError(f"test output mismatch: {lines!r}; missing {exp!r}")
        mec_exe, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        for exp in EXPECTED_MEC:
            if exp not in lines2:
                raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}; missing {exp!r}")
        toks = lines[0].split()
        with mv.mp.workdps(100):
            N = mp.mpf(2000000); H = mp.mpf(4096); BUD = mp.mpf(67108864)
            aos = mp.mpf(128) * N
            axia = mp.mpf(4) * N + mp.mpf(36) * H + mp.mpf(24) * (N - H)
            scale = mp.mpf(65536)
            max_err = mp.mpf(0)
            for i in range(256):
                xf = float(i) * 0.37 - 47.123
                q = math.trunc(xf * 65536.0)
                err = abs(mp.mpf(xf) - mp.mpf(q) / scale)
                if err > max_err:
                    max_err = err
            refs = {
                "aos": aos, "axia": axia, "razao": aos / axia,
                "ocupacao": axia / BUD, "economia": BUD - axia, "max_err": max_err,
            }
            bounds = {}
            scenario = "Mundo denso N=2.000.000 entidades, 4.096 quentes, orcamento 64 MiB: AoS 128 B/ent vs SoA+diretorio+Q16.16"
            baseline = {
                "layout": "AoS 16 f64 (128 B/entidade)",
                "bytes": 256000000, "budget_bytes": 67108864,
                "fits_budget": False, "occupancy": mv.mp.nstr(aos / BUD, 20),
                "over_budget_bytes": 188891136,
            }
            axia_metrics = {
                "layout": "diretorio i32 + colunas quentes 36 B + frias 24 B (Q16.16)",
                "bytes": 56049152, "budget_bytes": 67108864,
                "fits_budget": True, "occupancy": mv.mp.nstr(axia / BUD, 30),
                "ratio_vs_aos": mv.mp.nstr(aos / axia, 30),
                "saved_bytes": 11059712, "hot_cap": 4096,
                "quantization_max_abs_error": mv.mp.nstr(max_err, 30),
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
