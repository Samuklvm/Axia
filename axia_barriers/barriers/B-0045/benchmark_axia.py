#!/usr/bin/env python3
"""B-0045 L6 — deterministic Type A benchmark: group size vs scale metadata."""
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
EXPECTED_BITS = "BITS 4587860566580355248 4583341490417257288 4611695088921986033 4613937818241073152 4614219293217783808 4614219293217783808"
EXPECTED_MODEL = "QUANT 64 8 512 8 64"
EXPECTED_MEC = "MECANISMO 4587860566580355248 4583341490417257288 4611695088921986033 4614219293217783808 64 8"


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
    log = mv.EvidenceLog("B-0045:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0045_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0045:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0045:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0045_group_quant.ax", "b0045_group_quant")
        if EXPECTED_BITS not in lines or EXPECTED_MODEL not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != "B0045-MECANISMO-OK":
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = lines[0].split()
        if toks[1:] != EXPECTED_BITS.split()[1:]:
            raise mv.VerificationError(f"pinned BITS mismatch: {toks!r}")
        with mv.mp.workdps(100):
            w = []
            for i in range(512):
                a = (mv.mp.mpf(i % 64) - mv.mp.mpf("31.5")) / 32
                b = mv.mp.mpf("0.25") * mv.mp.mpf((i * 7) % 11 - 5) / 5
                w.append(a + b)

            def quant_mse(g, dqt):
                scales = []
                for gi in range(0, 512, g):
                    mx = max(abs(w[i]) for i in range(gi, gi + g))
                    scales.append(mx / mv.mp.mpf("1.5"))
                if dqt:
                    ss = max(scales)
                    reused = []
                    for s in scales:
                        code = int(mv.mp.floor(s / ss * 255 + mv.mp.mpf("0.5")))
                        code = max(1, min(255, code))
                        reused.append(ss * mv.mp.mpf(code) / 255)
                    scales = reused
                mse = mv.mp.mpf(0)
                for gi in range(0, 512, g):
                    s = scales[gi // g]
                    for i in range(gi, gi + g):
                        wi = w[i]
                        u = wi / s + mv.mp.mpf("1.5")
                        if u < 0:
                            u = mv.mp.mpf(0)
                        if u > 3:
                            u = mv.mp.mpf(3)
                        k = int(mv.mp.floor(u + mv.mp.mpf("0.5")))
                        if k > 3:
                            k = 3
                        e = wi - (mv.mp.mpf(k) - mv.mp.mpf("1.5")) * s
                        mse += e * e
                return mse / 512

            mb = quant_mse(64, False)
            md = quant_mse(8, True)
            refs = {
                "mse_base": mb,
                "mse_dqt": md,
                "ratio": mb / md,
                "bpe_base": mv.mp.mpf(3),
                "bpe_dqt": mv.mp.mpf(25) / 8,
                "budget": mv.mp.mpf(25) / 8,
            }
            rel = {}
            for name, ref in refs.items():
                idx = list(refs).index(name) + 1
                val = mv.mp.mpf(b2f(int(toks[idx])))
                err = abs(val - ref) / abs(ref)
                if err > mv.mp.mpf("1e-15"):
                    raise mv.VerificationError(f"{name} rel err {mv.mp.nstr(err, 6)}")
                rel[name] = mv.mp.nstr(err, 8)
            table = {
                "classification": "A",
                "scenario": "512 pesos 2-bit em orcamento 3.125 bpe: escala f64/grupo (g=64, 3.0 bpe) vs escala mestre + codigo 8-bit/grupo (g=8, 3.125 bpe)",
                "baseline": {"group_size": 64, "bpe": 3.0, "scale_bits_per_group": 64, "valid": False},
                "axia": {"group_size": 8, "bpe": 3.125, "scale_bits_per_group": 8,
                         "metadata": "64/n + 8/g = 1/8 + 1", "mse_ratio": "2.004028108779x",
                         "mse_base": "0.05342771742078989", "mse_dqt": "0.026660163690688493", "valid": True,
                         "axia_f64_bits": {k: int(toks[i + 1]) for i, k in enumerate(refs)},
                         "axia_f64_rel_errors": rel,
                         "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest()},
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: g=64/3.0 bpe -> g=8/3.125 bpe, MSE 0.05343 -> 0.02666 (2.004x), mesmo orcamento", "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execuções idênticas por binário", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
