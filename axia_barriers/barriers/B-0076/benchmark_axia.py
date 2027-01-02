#!/usr/bin/env python3
"""B-0076 L6 — deterministic Type A benchmark."""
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
TEST_REL = 'axia/testes/b0076_inorder_window.ax'
MEC_REL = 'axia_barriers/barriers/B-0076/src/mecanismo.ax'
EXPECTED_TEST = ['BITS 4691132330603970560 4683180662511894528 4615063718147915776 4576643724183943188 4584964660638322961 4681773287628341248 4605681218924227243 4672482964129447936', 'JANELA 4096 4 1024 4096 100 5', 'AXIA-OK']
EXPECTED_MEC = ['MECANISMO 4691132330603970560 4683180662511894528 4615063718147915776 4681773287628341248 1024', 'B0076-MECANISMO-OK']
BITS_NAMES = ['cycles_base', 'cycles_axia', 'speedup', 'ipc_base', 'ipc_axia', 'ceiling', 'eff_ceiling', 'acc']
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
    log = mv.EvidenceLog("B-0076:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0076_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command(
            [str(axia), "build", str(src), "-o", str(exe)],
            cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"),
            stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"),
            label=f"B-0076:L6:build:{name}",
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
                label=f"B-0076:L6:run:{name}:{i}",
            )
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}: rc={r.exit_code}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}: {outs}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / TEST_REL, 'b0076_inorder_window')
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
            n = mv.mp.mpf(4096); W = mv.mp.mpf(4); L = mv.mp.mpf(100); c = mv.mp.mpf(5)
            refs = {
                "cycles_base": n * (L + c),
                "cycles_axia": (n / W) * (L + W * c),
                "speedup": (n * (L + c)) / ((n / W) * (L + W * c)),
                "ipc_base": 1 / (L + c),
                "ipc_axia": W / (L + W * c),
                "ceiling": n * L / W,
                "eff_ceiling": (n * L / W) / ((n / W) * (L + W * c)),
                "acc": mv.mp.mpf(24570),
            }
            table = {
                "classification": "A",
                "scenario": "n=4096, janela W=4 cargas em voo, latencia L=100 ciclos, computo c=5 ciclos",
                "baseline": {"cycles": mv.mp.nstr(refs["cycles_base"], 30), "ipc": mv.mp.nstr(refs["ipc_base"], 30), "valid": False},
                "axia": {"cycles": mv.mp.nstr(refs["cycles_axia"], 30), "ipc": mv.mp.nstr(refs["ipc_axia"], 30), "speedup": mv.mp.nstr(refs["speedup"], 30), "window_ceiling_cycles": mv.mp.nstr(refs["ceiling"], 30), "efficiency": mv.mp.nstr(refs["eff_ceiling"], 30), "valid": True},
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
        log.add({"kind": "benchmark_table", "label": 'Tipo A: 430.080 -> 122.880 ciclos (3,5x), IPC 1/105 -> 1/30, teto de janela 102.400 respeitado (eficiencia 5/6)', "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
