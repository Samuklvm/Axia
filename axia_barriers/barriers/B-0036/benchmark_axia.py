#!/usr/bin/env python3
"""B-0036 L6 — deterministic Type A benchmark: Zipf long-tail I/O with top-k expert cache."""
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
EXPECTED_BITS = "BITS 4617027164753941799 4613302489007926242 4603335599775039324 4601365257967862088 4646401254241567048 4763494844553199944 4751297606875873280 4619379656477344072 4634141191061356956"
EXPECTED_AUX = "ZIPF 64 8 1024"
EXPECTED_MEC = "MECANISMO 4646401254241567048 4643884072055950564 4639409444629968384 4603335599775039324 4604594190867847566 4605881061783585408 8 16 32"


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
    log = mv.EvidenceLog("B-0036:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0036_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0036:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0036:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0036_zipf_moe.ax", "b0036_zipf_moe")
        if EXPECTED_BITS not in lines or EXPECTED_AUX not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != "B0036-MECANISMO-OK":
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = lines[0].split()
        with mv.mp.workdps(100):
            H64 = sum(mv.mp.mpf(1) / r for r in range(1, 65))
            H8 = sum(mv.mp.mpf(1) / r for r in range(1, 9))
            cov = H8 / H64
            tail = 1 - cov
            T = mv.mp.mpf(1024)
            Se = mv.mp.mpf(64 * 1024 * 1024)
            refs = {
                "h64": H64,
                "h8": H8,
                "cobertura": cov,
                "cauda": tail,
                "faltas": T * tail,
                "bytes_cauda": T * tail * Se,
                "bytes_total": 64 * Se,
                "razao_total": (T * tail * Se) / (64 * Se),
                "distintos": sum(1 - (1 - (mv.mp.mpf(1) / r) / H64) ** 1024 for r in range(1, 65)),
            }
            rel = {}
            for i, (name, ref) in enumerate(refs.items()):
                val = mv.mp.mpf(b2f(int(toks[i + 1])))
                err = abs(val - ref) / abs(ref)
                if err > mv.mp.mpf("1e-12"):
                    raise mv.VerificationError(f"{name} rel err {mv.mp.nstr(err, 6)}")
                rel[name] = mv.mp.nstr(err, 8)
            meco = lines2[0].split()
            ref_mec = []
            for k in (8, 16, 32):
                hk = sum(mv.mp.mpf(1) / r for r in range(1, k + 1))
                ck = hk / H64
                ref_mec.extend([1024 * (1 - ck), ck])
            ref_mec = [ref_mec[0], ref_mec[2], ref_mec[4], ref_mec[1], ref_mec[3], ref_mec[5]]
            for i, ref in enumerate(ref_mec):
                val = mv.mp.mpf(b2f(int(meco[i + 1])))
                if abs(val - ref) > mv.mp.mpf("1e-12") * ref:
                    raise mv.VerificationError("mecanismo ref mismatch")
            table = {
                "classification": "A",
                "scenario": "Zipf s=1, 64 especialistas de 64 MiB, 1024 despachos, cache top-k",
                "baseline": {"cache": "none", "misses": 1024, "bytes_read": 68719476736, "valid": False},
                "axia": {"cache_top8": {"misses": mv.mp.nstr(refs["faltas"], 30), "coverage": mv.mp.nstr(cov, 30),
                                        "bytes_read": mv.mp.nstr(refs["bytes_cauda"], 30), "ratio_vs_one_pass": mv.mp.nstr(refs["razao_total"], 20)},
                         "top16": {"misses": "294.247448911147", "coverage": "0.712648975672708"},
                         "top32": {"misses": "147.947163944991", "coverage": "0.855520347709969"},
                         "naive_vs_top8_speedup": mv.mp.nstr(1024 / refs["faltas"], 20),
                         "axia_f64_bits": {k: int(toks[i + 1]) for i, k in enumerate(refs)},
                         "axia_f64_rel_errors": rel,
                         "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest(),
                         "valid": True},
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: 1024 -> 437.33 faltas (top-8), cauda 29.35 GB = 6.833x uma passada de 4 GiB", "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
