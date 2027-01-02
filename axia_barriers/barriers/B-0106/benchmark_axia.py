#!/usr/bin/env python3
"""B-0106 L6 — deterministic Type A benchmark: split passes vs single-pass uniform palette skinning."""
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
    "BITS 4638077648386591793 4633574048759221297 4634211233871335529 "
    "4611686018427387904 4611042647052049262 4607528849540584369 "
    "4711673269395128320 4716176869022498816 4715790321965858816 "
    "4705500748555747328"
)
EXPECTED_SKIN = "SKIN 60000 10080000 20160000 18720000 4 8 40 16 3840000 1920000"
EXPECTED_MEC = (
    "MECANISMO 4633574048759221297 4634211233871335529 4607528849540584369 "
    "4611042647052049262 4 8"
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
    log = mv.EvidenceLog("B-0106:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0106_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command(
            [str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0106:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command(
                [str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"),
                stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"),
                label=f"B-0106:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0106_skinning_bones.ax", "b0106_skinning_bones")
        if EXPECTED_BITS not in lines or EXPECTED_SKIN not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != "B0106-MECANISMO-OK":
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = lines[0].split()
        names = ["fps_base", "fps_s8", "fps_u8", "ratio_split", "ratio_single",
                 "ganho_single", "flop_base", "flop_s8", "flop_u8", "bytes_s8"]
        with mv.mp.workdps(100):
            S = mv.mp.mpf("1.2e9")
            V = mv.mp.mpf(60000)
            c0, c1 = mv.mp.mpf(24), mv.mp.mpf(36)
            flop_base = V * (c0 + 4 * c1)
            flop_s8 = V * 2 * (c0 + 4 * c1)
            flop_u8 = V * (c0 + 8 * c1)
            refs = {
                "fps_base": S / flop_base,
                "fps_s8": S / flop_s8,
                "fps_u8": S / flop_u8,
                "ratio_split": flop_s8 / flop_base,
                "ratio_single": flop_u8 / flop_base,
                "ganho_single": flop_s8 / flop_u8,
                "flop_base": flop_base,
                "flop_s8": flop_s8,
                "flop_u8": flop_u8,
                "bytes_s8": V * 2 * 32,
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
                "scenario": "60.000 vertices/quadro, c0=24 FLOP, c1=36 FLOP/osso, GPU edge 1,2 GFLOP/s, alvo 60 fps (orcamento 20M FLOP)",
                "baseline": {
                    "name": "split em passes p(K)=ceil(K/4) para K=8",
                    "passes_K8": 2,
                    "flops_K8": "20160000",
                    "fps_K8": "59.523809523809526",
                    "vertex_fetches_K8": 120000,
                    "bytes_K8": 3840000,
                    "ratio_vs_K4": "2x",
                    "kmax_60fps": 4,
                    "valid": False,
                },
                "axia": {
                    "name": "passe unico com paleta em array uniforme FLOP(K)=60000*(24+36K)",
                    "passes_K8": 1,
                    "flops_K8": "18720000",
                    "fps_K8": "64.1025641025641",
                    "vertex_fetches_K8": 60000,
                    "bytes_K8": 1920000,
                    "ratio_vs_K4": "13/7 = 1.8571428571428572x",
                    "gain_vs_split": "14/13 = 1.0769230769230769x",
                    "kmax_60fps": 8,
                    "valid": True,
                    "axia_f64_bits": bits_out,
                    "axia_f64_rel_errors": rel,
                    "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                    "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest(),
                },
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table",
                 "label": "Tipo A: K=8 split 20,16M FLOP/59,52 fps vs passe unico 18,72M/64,10 fps; K_max 4->8; razao 13/7 contra 2x",
                 "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
