#!/usr/bin/env python3
"""B-0074 L6 — deterministic Type A benchmark."""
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
TEST_REL = 'axia/testes/b0074_fabric_saturation.ax'
MEC_REL = 'axia_barriers/barriers/B-0074/src/mecanismo.ax'
EXPECTED_TEST = ['BITS 4764189814503243776 4767015692530614272 4766596262130614272 4609434218613702656 4606619468846596096 4739574664366391296 4730567465111650304 4714851545194168320 4749001294021132288', 'FABRIC 4 12 4 64', 'AXIA-OK']
EXPECTED_MEC = ['MECANISMO 4764189814503243776 4767015692530614272 4609434218613702656 4606619468846596096 4730567465111650304', 'B0074-MECANISMO-OK']
BITS_NAMES = ['cap_base', 'cap_axia', 'demand', 'util_base', 'util_axia', 'tx_base', 'tx_axia', 'backlog', 'folga_axia']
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
    log = mv.EvidenceLog("B-0074:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0074_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command(
            [str(axia), "build", str(src), "-o", str(exe)],
            cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"),
            stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"),
            label=f"B-0074:L6:build:{name}",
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
                label=f"B-0074:L6:run:{name}:{i}",
            )
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}: rc={r.exit_code}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}: {outs}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / TEST_REL, 'b0074_fabric_saturation')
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
            beat = mv.mp.mpf(64); freq = mv.mp.mpf("1e9"); a = mv.mp.mpf(1); burst = mv.mp.mpf(4)
            masters = mv.mp.mpf(4); per_master = mv.mp.mpf("12e9")
            demand = masters * per_master
            cap_base = beat * freq / (a + 1)
            cap_axia = beat * freq * burst / (a + burst)
            refs = {
                "cap_base": cap_base,
                "cap_axia": cap_axia,
                "demand": demand,
                "util_base": demand / cap_base,
                "util_axia": demand / cap_axia,
                "tx_base": demand / beat,
                "tx_axia": demand / (beat * burst),
                "backlog": (demand - cap_base) * mv.mp.mpf("1e-3"),
                "folga_axia": cap_axia - demand,
            }
            table = {
                "classification": "A",
                "scenario": "malha AXI 1 GHz, beat 64 B, endereco 1 ciclo; 4 mestres x 12 GB/s = 48 GB/s; rajada de 4 beats",
                "baseline": {"cap_GBps": mv.mp.nstr(cap_base / mv.mp.mpf("1e9"), 30), "util": mv.mp.nstr(refs["util_base"], 30), "tx_per_s": mv.mp.nstr(refs["tx_base"], 30), "backlog_bytes_1ms": mv.mp.nstr(refs["backlog"], 30), "valid": False},
                "axia": {"cap_GBps": mv.mp.nstr(cap_axia / mv.mp.mpf("1e9"), 30), "util": mv.mp.nstr(refs["util_axia"], 30), "tx_per_s": mv.mp.nstr(refs["tx_axia"], 30), "tx_reduction": "4x", "valid": True},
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
        log.add({"kind": "benchmark_table", "label": 'Tipo A: capacidade 32 -> 51,2 GB/s, utilizacao 1,5 -> 0,9375, transacoes 750M -> 187,5M/s', "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
