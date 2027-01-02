#!/usr/bin/env python3
"""B-0044 L6 — deterministic Type A benchmark: baseline vs fused dequantization."""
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
EXPECTED_BITS = "BITS 4611521937137033082 4647714815446351872 4629805970053136384 4624352392379367424"
EXPECTED_MODEL = "DEQUANT 32 512 65536 33376 32768 64"
EXPECTED_MEC = "MECANISMO 4611063702842514890 4638707616191610880 4616189618054758400 4096 2200"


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
    log = mv.EvidenceLog("B-0044:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0044_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0044:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0044:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0044_dequant_tax.ax", "b0044_dequant_tax")
        if EXPECTED_BITS not in lines or EXPECTED_MODEL not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != "B0044-MECANISMO-OK":
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = lines[0].split()
        if toks[1:] != EXPECTED_BITS.split()[1:]:
            raise mv.VerificationError(f"pinned BITS mismatch: {toks!r}")
        with mv.mp.workdps(100):
            M, N = 32, 512
            xs = [(c * 7 + 3) % 9 - 4 for c in range(N)]
            sx = mv.mp.fsum(mv.mp.mpf(v) for v in xs)
            base_rows = []
            fused_rows = []
            for r in range(M):
                qs = [((r * 31 + c * 11 + 5) % 17) - 8 for c in range(N)]
                base_rows.append(mv.mp.fsum(
                    (mv.mp.mpf(1) / 4 * mv.mp.mpf(qs[c]) - 1) * mv.mp.mpf(xs[c]) for c in range(N)
                ))
                fused_rows.append(
                    mv.mp.mpf(1) / 4 * mv.mp.fsum(mv.mp.mpf(qs[c]) * mv.mp.mpf(xs[c]) for c in range(N)) - sx
                )
            if base_rows != fused_rows:
                raise mv.VerificationError("100-digit rows diverge")
            ops_base = mv.mp.mpf(4 * M * N)
            ops_fus = mv.mp.mpf(2 * M * N + 3 * M + N)
            refs = {
                "speedup": ops_base / ops_fus,
                "reducao_dequant": mv.mp.mpf(2 * M * N) / mv.mp.mpf(2 * M),
                "soma_fus": mv.mp.fsum(fused_rows),
                "row0": fused_rows[0],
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
                "scenario": "GEMV 32x512 com w=s*q+z (s=1/4,z=-1): baseline materializa w; mecanismo funde via sum(q*x) e Sx",
                "baseline": {"ops": 65536, "dequant_ops": 32768, "valid": False},
                "axia": {"ops": 33376, "dequant_ops": 64, "dequant_reduction": "512x",
                         "speedup": "2048/1043 (~1.9636x)", "total": "32.75", "row0": "14.5", "valid": True,
                         "axia_f64_bits": {k: int(toks[i + 1]) for i, k in enumerate(refs)},
                         "axia_f64_rel_errors": rel,
                         "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest()},
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: ops 65536 -> 33376 (2048/1043), dequant 32768 -> 64 (512x), soma 32.75 identica", "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execuções idênticas por binário", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
