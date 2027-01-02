#!/usr/bin/env python3
"""B-0038 L6 — deterministic Type A benchmark: serial layer load vs double-buffered pipeline."""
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
EXPECTED_BITS = "BITS 4726527808925335552 4731031408552706048 4724276009111650304 4620936320981208041 4617295069601680129 4610301231187275936 4604886105945276416"
EXPECTED_AUX = "DBUF 24 2 1"
EXPECTED_MEC = "MECANISMO 4728779608739020800 4733283208366391296 4620936320981208039 4617295069601680129 4610301231187275933 3"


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
    log = mv.EvidenceLog("B-0038:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0038_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0038:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0038:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0038_double_buffer.ax", "b0038_double_buffer")
        if EXPECTED_BITS not in lines or EXPECTED_AUX not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != "B0038-MECANISMO-OK":
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = lines[0].split()
        with mv.mp.workdps(100):
            L = mv.mp.mpf(100663296)
            B = mv.mp.mpf(268435456)
            N = mv.mp.mpf(24)
            R = mv.mp.mpf(500000000)
            tio = L / R
            tcpu = mv.mp.mpf("0.15")
            T1 = N * (tio + tcpu)
            T2 = tio + (N - 1) * max(tio, tcpu) + tcpu
            refs = {
                "camada": L,
                "ram_dupla": 2 * L,
                "folga": B - 2 * L,
                "t_base": T1,
                "t_duplo": T2,
                "ganho": T1 / T2,
                "ocupacao": tcpu / tio,
            }
            rel = {}
            for i, (name, ref) in enumerate(refs.items()):
                val = mv.mp.mpf(b2f(int(toks[i + 1])))
                err = abs(val - ref) / abs(ref)
                if err > mv.mp.mpf("1e-12"):
                    raise mv.VerificationError(f"{name} rel err {mv.mp.nstr(err, 6)}")
                rel[name] = mv.mp.nstr(err, 8)
            meco = lines2[0].split()
            ref_mec = [B / 2, B, T1, T2, T1 / T2]
            for i, ref in enumerate(ref_mec):
                val = mv.mp.mpf(b2f(int(meco[i + 1])))
                if abs(val - ref) > mv.mp.mpf("1e-12") * ref:
                    raise mv.VerificationError("mecanismo ref mismatch")
            table = {
                "classification": "A",
                "scenario": "24 camadas de 96 MiB, disco 500 MB/s, tcpu=0.15 s, orcamento 256 MiB",
                "baseline": {"mode": "buffer unico serial", "time_s": mv.mp.nstr(T1, 30), "ram_bytes": 100663296, "valid": False},
                "axia": {"mode": "duplo buffer assincrono", "time_s": mv.mp.nstr(T2, 30), "speedup": mv.mp.nstr(T1 / T2, 20),
                         "ram_bytes": 201326592, "headroom_bytes": 67108864, "overhead": "100%",
                         "triple_buffer_bytes": 301989888, "triple_fits": False,
                         "max_layer_bytes": 134217728, "cpu_utilization": mv.mp.nstr(tcpu / tio, 20),
                         "layer_sizes_mib": {"64": True, "96": True, "128": True, "160": False},
                         "axia_f64_bits": {k: int(toks[i + 1]) for i, k in enumerate(refs)},
                         "axia_f64_rel_errors": rel,
                         "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest(),
                         "valid": True},
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: serial 8.4318 s -> pipeline 4.9818 s (1.6925x) com 192 MiB; triplo 288 MiB rejeitado; L_max=128 MiB", "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
