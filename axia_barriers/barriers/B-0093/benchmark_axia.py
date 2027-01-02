#!/usr/bin/env python3
"""B-0093 L6 — deterministic Type A benchmark: solid archive prefix scan vs independent blocks."""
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
from mpmath import mp  # noqa: E402

BARRIER_DIR = Path(__file__).resolve().parent
REPO = Path(__file__).resolve().parents[3]
EXPECTED_TEST = "BITS 4617321147461135237 4612879472328641085 4588087156379966505 4636103972657037312 4631670741773844479 4726483295884279808 4728161017484279808 4717476096629538816"
EXPECTED_EXTRA = "SEEK 100 99 91 46"
EXPECTED_MEC = "MECANISMO 4617321147461135237 4612879472328641086 4588087156379966505 4636103972657037312 4631670741773844481 400000000 4726483295884279808 4728161017484279808"
MEC_MARKER = "B0093-MECANISMO-OK"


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
    log = mv.EvidenceLog("B-0093:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0093_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0093:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0093:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0093_solid_seek.ax", "b0093_solid_seek")
        if EXPECTED_TEST not in lines or EXPECTED_EXTRA not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != MEC_MARKER:
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = EXPECTED_TEST.split()
        with mp.workdps(100):
            f = mp.mpf(4000000)
            D = mp.mpf(80000000)
            s = mp.mpf(5) / 1000
            pior = s + mp.mpf(100) * f / D
            media = s + mp.mpf(101) / 2 * f / D
            bloco = s + f / D
            U = mp.mpf(400000000)
            solido = U / 4
            blocos_comp = U / (mp.mpf(32) / 10)
            refs = {
                "pior": pior,
                "media": media,
                "bloco": bloco,
                "ganho_pior": pior / bloco,
                "ganho_medio": media / bloco,
                "solido_comp": solido,
                "bloco_comp": blocos_comp,
                "penalidade": blocos_comp - solido,
            }
            rel = {}
            for idx, (name, ref) in enumerate(refs.items()):
                val = mp.mpf(b2f(int(toks[idx + 1])))
                err = abs(val - ref) / abs(ref)
                if err > mp.mpf("1e-15"):
                    raise mv.VerificationError(f"{name} rel err {mp.nstr(err, 6)}")
                rel[name] = mp.nstr(err, 8)
            table = {
                "classification": "A",
                "scenario": "solid 7z/tar.xz: 100 files x 4 MB (U=400 MB), D=80 MB/s, seek=5 ms",
                "baseline": {"worst_s": "5.005", "mean_s": "2.53", "block_s": "0.055", "fits_interactive": False,
                             "valid": False},
                "axia": {"worst_gain": "91x", "mean_gain": "46x", "worst_s": "0.055", "mean_s": "0.055",
                         "solid_store_mb": "100", "blocks_store_mb": "125", "storage_penalty_mb": "25 (+25%)",
                         "valid": True,
                         "axia_f64_bits": {k: int(toks[i + 1]) for i, k in enumerate(refs)},
                         "axia_f64_rel_errors": rel,
                         "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest()},
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: 5,005 s -> 0,055 s (91x) pior; 2,53 s -> 0,055 s (46x) medio; custo honesto +25 MB",
                 "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
