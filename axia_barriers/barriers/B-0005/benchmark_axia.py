#!/usr/bin/env python3
"""B-0005 L6 — deterministic Type A benchmark: baseline Amdahl vs serial-fraction reduction."""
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
EXPECTED_BITS = "BITS 4621336589057467536 4624871255890653326 4625933769975796378 4626322717216342011 4603322190547985552 4645058395353645163"
EXPECTED_AMDAHL = "AMDAHL 16 64 361"
EXPECTED_MEC = "MECANISMO 4621336589057467538 4624568408059168625 4626322717216342016 4641240890982006784 4610010260426505859"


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
    log = mv.EvidenceLog("B-0005:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0005_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0005:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0005:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0005_amdahl.ax", "b0005_amdahl")
        if EXPECTED_BITS not in lines or EXPECTED_AMDAHL not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != "B0005-MECANISMO-OK":
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = lines[0].split()
        with mv.mp.workdps(100):
            f = mv.mp.mpf(19) / 20
            s = mv.mp.mpf(1) / 20
            refs = {
                "s16": 1 / (s + f / 16),
                "s64": 1 / (s + f / 64),
                "s256": 1 / (s + f / 256),
                "limite": 1 / s,
                "ef16": (1 / (s + f / 16)) / 16,
                "p_req": 19 * f / (1 - 19 * s),
            }
            rel = {}
            for i, name in enumerate(refs):
                val = mv.mp.mpf(b2f(int(toks[i + 1])))
                err = abs(val - refs[name]) / abs(refs[name])
                tol = mv.mp.mpf("1e-12") if name == "p_req" else mv.mp.mpf("1e-15")
                if err > tol:
                    raise mv.VerificationError(f"{name} rel err {mv.mp.nstr(err, 6)}")
                rel[name] = mv.mp.nstr(err, 8)
            # Mechanism references.
            s_v, s_n = mv.mp.mpf("0.05"), mv.mp.mpf("0.005")
            sp_v = 1 / (s_v + (1 - s_v) / 16)
            sp_n = 1 / (s_n + (1 - s_n) / 16)
            lim_v, lim_n = 1 / s_v, 1 / s_n
            ganho = sp_n / sp_v
            mt = lines2[0].split()
            mrefs = {"sp_velho": sp_v, "sp_novo": sp_n, "lim_velho": lim_v, "lim_novo": lim_n, "ganho": ganho}
            for i, name in enumerate(mrefs):
                val = mv.mp.mpf(b2f(int(mt[i + 1])))
                err = abs(val - mrefs[name]) / abs(mrefs[name])
                if err > mv.mp.mpf("1e-15"):
                    raise mv.VerificationError(f"mec {name} rel err {mv.mp.nstr(err, 6)}")
                rel["mec_" + name] = mv.mp.nstr(err, 8)
            if abs(lim_n / lim_v - 10) > mv.mp.mpf("1e-90"):
                raise mv.VerificationError("teto nao cresceu 10x")
            table = {
                "classification": "A",
                "scenario": "Amdahl f=0.95 p=16: serial fraction 0.05 -> 0.005 via parallel reduction",
                "baseline": {
                    "serial_fraction": "0.05",
                    "S16": mv.mp.nstr(sp_v, 30),
                    "limit": mv.mp.nstr(lim_v, 30),
                    "valid": False,
                },
                "axia": {
                    "serial_fraction": "0.005",
                    "S16": mv.mp.nstr(sp_n, 30),
                    "limit": mv.mp.nstr(lim_n, 30),
                    "gain_at_p16": mv.mp.nstr(ganho, 30),
                    "p_for_19x": "361",
                    "valid": True,
                    "axia_f64_bits_test": {k: int(toks[i + 1]) for i, k in enumerate(refs)},
                    "axia_f64_bits_mec": {k: int(mt[i + 1]) for i, k in enumerate(mrefs)},
                    "axia_f64_rel_errors": rel,
                    "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                    "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest(),
                },
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: S(16) 9.1429 -> 14.8837, teto 20 -> 200 (ganho 70/43)",
                 "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execuções idênticas por binário", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
