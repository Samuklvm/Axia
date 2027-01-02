#!/usr/bin/env python3
"""B-0014 L6 — deterministic Type A benchmark: fresh data wall vs curated epoch reuse."""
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
EXPECTED_BITS = "BITS 4793470403894837248 4981134201117475472 4778545258417927174 4797742070278709512 4611346000696595759 4972499530892580672 4990513929402062656 4598535507515466056 4615522418109962770 4805511101934326154 4618538027054839797 4626322717216342016 4618441417868443648"
EXPECTED_EPOCAS = "EPOCAS 2 4 1 1 3000000000000"
EXPECTED_MEC = "MECANISMO 4778545258417927174 4797742070278709512 4611346000696595759 4972499530892580672 4990513929402062656 4615522418109962770 2"
NAMES = ["H", "C", "N", "D", "E_req", "C_wall", "C_max4", "util", "ganho", "D_far", "E_far", "k", "alpha"]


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
    log = mv.EvidenceLog("B-0014:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0014_l6_"))
    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0014:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0014:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()
    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0014_data_wall.ax", "b0014_data_wall")
        if EXPECTED_BITS not in lines or EXPECTED_EPOCAS not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != "B0014-MECANISMO-OK":
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = lines[0].split()
        ep = lines[1].split()
        with mv.mp.workdps(140):
            H = mv.mp.mpf(3000000000000)
            C = mv.mp.mpf(10) ** 25
            k = mv.mp.mpf(20)
            alpha = mv.mp.mpf(6)
            N = mv.mp.sqrt(C / (alpha * k))
            D = k * N
            E_req = D / H
            C_wall = alpha * (H / k) * H
            C_max4 = alpha * (4 * H / k) * (4 * H)
            util = C_wall / C
            ganho = C / C_wall
            D_far = mv.mp.sqrt((k / alpha) * (mv.mp.mpf(10) ** 26))
            E_far = D_far / H
            refs = {
                "H": H, "C": C, "N": N, "D": D, "E_req": E_req, "C_wall": C_wall,
                "C_max4": C_max4, "util": util, "ganho": ganho, "D_far": D_far,
                "E_far": E_far, "k": k, "alpha": alpha,
            }
            rel = {}
            for i, name in enumerate(NAMES):
                val = mv.mp.mpf(b2f(int(toks[i + 1])))
                ref = refs[name]
                err = abs(val - ref) / abs(ref)
                if err > mv.mp.mpf("1e-14"):
                    raise mv.VerificationError(f"{name} rel err {mv.mp.nstr(err, 6)}")
                rel[name] = mv.mp.nstr(err, 8)
            if [int(x) for x in ep[1:]] != [2, 4, 1, 1, 3000000000000]:
                raise mv.VerificationError(f"EPOCAS mismatch: {ep}")
            table = {
                "classification": "A",
                "scenario": "C=1e25 FLOPs, C=6ND, D=20N, H=3e12 tokens humanos de alta qualidade; fresco vs reuso curado em epocas (teto 4)",
                "baseline": {"data_regime": "fresco (E=1)", "C_wall_FLOPs": "2.7e24", "D_req_tokens": "5.773502691896258e12",
                             "H_tokens": "3e12", "E_req": "1.9245008972987525", "fresh_utilization": "0.27",
                             "feasible": False},
                "axia": {"data_regime": "reuso curado em epocas (E<=4)", "epoch_cap": 4, "epochs_required": "1.9245008972987525",
                         "integer_epochs": 2, "C_max4_FLOPs": "4.32e25", "utilization_at_1e25": "1.0",
                         "gain_vs_fresh": "3.7037037037037033", "far_C_1e26_E_req": "6.0858061945018465",
                         "far_feasible": False, "valid": True,
                         "axia_f64_bits": {k2: int(toks[i + 1]) for i, k2 in enumerate(NAMES)},
                         "axia_f64_rel_errors": rel,
                         "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest()},
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: fresco cobre 27% (2.7e24); 2 epocas curadas cobrem 100% de 1e25 (ganho 3.7037x); teto C_max(4)=4.32e25; 1e26 exige 6.086 epocas", "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
