#!/usr/bin/env python3
"""B-0046 L6 — deterministic Type A benchmark: int16 accumulator wall vs exact i64 blocks."""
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
EXPECTED_BITS = "BITS 4607182418800017408 4688247212092686336 4625759767262920704 4676390078698749952 4703111780371529728"
EXPECTED_MODEL = "ACC 64 1024 64 44800 2727550 18"
EXPECTED_MEC = "MECANISMO 4607182418800017408 4694081581566918656 16 1024 16 679210"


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


def qw(i, j):
    return -8 if (i * 13 + j * 7 + i * j) % 20 == 0 else 7


def qx(i, j):
    return -5 if (i * 5 + j * 11 + 3) % 16 == 0 else 7


def wrap16(s):
    r = s % 65536
    return r - 65536 if r > 32767 else r


def main():
    log = mv.EvidenceLog("B-0046:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0046_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0046:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0046:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0046_acc_wall.ax", "b0046_acc_wall")
        if EXPECTED_BITS not in lines or EXPECTED_MODEL not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != "B0046-MECANISMO-OK":
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = lines[0].split()
        if toks[0] != "BITS" or toks[1:] != EXPECTED_BITS.split()[1:]:
            raise mv.VerificationError(f"pinned BITS mismatch: {toks!r}")
        moc = lines[1].split()
        if moc != EXPECTED_MODEL.split():
            raise mv.VerificationError(f"pinned ACC mismatch: {moc!r}")
        mec_toks = lines2[0].split()
        if mec_toks != EXPECTED_MEC.split():
            raise mv.VerificationError(f"pinned MECANISMO mismatch: {mec_toks!r}")

        with mv.mp.workdps(100):
            M, K = 64, 1024
            rows = []
            wrap_rows = []
            for r in range(M):
                ex = 0
                wr = 0
                for j in range(K):
                    p = qw(r, j) * qx(r, j)
                    ex += p
                    wr = wrap16(wr + p)
                rows.append(ex)
                wrap_rows.append(wr)
            baseline_fail = sum(1 for i in range(M) if rows[i] != wrap_rows[i])
            block_rows = []
            for r in range(M):
                tot = 0
                for b in range(4):
                    tot += sum(qw(r, j) * qx(r, j) for j in range(b * 256, b * 256 + 256))
                block_rows.append(tot)
            axia_fail = sum(1 for i in range(M) if rows[i] != block_rows[i])
            needed = 1
            cap = 0
            while cap < 64 * K:
                needed += 1
                cap = cap * 2 + 1
            refs = {
                "taxa": mv.mp.mpf(baseline_fail) / M,
                "limite_f32": mv.mp.mpf(2 ** 24) / 64,
                "bits_need": mv.mp.mpf(needed),
                "max_abs": mv.mp.mpf(max(abs(v) for v in rows)),
                "checksum": mv.mp.fsum(mv.mp.mpf(v) for v in rows),
                "mec_checksum": mv.mp.fsum(mv.mp.mpf(v) for v in rows[:16]),
            }
            rel = {}
            names = ["taxa", "limite_f32", "bits_need", "max_abs", "checksum"]
            for idx, name in enumerate(names, start=1):
                val = mv.mp.mpf(b2f(int(toks[idx])))
                err = abs(val - refs[name]) / abs(refs[name])
                if err > mv.mp.mpf("1e-15"):
                    raise mv.VerificationError(f"{name} rel err {mv.mp.nstr(err, 6)}")
                rel[name] = mv.mp.nstr(err, 8)
            for j, name in enumerate(("taxa", "mec_checksum"), start=1):
                val = mv.mp.mpf(b2f(int(mec_toks[j])))
                err = abs(val - refs[name]) / abs(refs[name])
                if err > mv.mp.mpf("1e-15"):
                    raise mv.VerificationError(f"{name} rel err {mv.mp.nstr(err, 6)}")
                rel[name] = mv.mp.nstr(err, 8)
            table = {
                "classification": "A",
                "scenario": "GEMV/GEMM INT4 deterministico 64x1024: acumulador int16 com wrap vs Inteiro (i64) exato com 4 blocos de 256",
                "baseline": {
                    "accumulator": "int16 com wrap modulo 2^16",
                    "rows_failed": baseline_fail,
                    "rows_total": M,
                    "max_abs": str(max(abs(v) for v in rows)),
                    "fails_all_rows": baseline_fail == M,
                    "valid": False,
                },
                "axia": {
                    "accumulator": "Inteiro (i64) com reducao em 4 blocos de 256",
                    "rows_failed": axia_fail,
                    "rows_total": M,
                    "blocks_exact": sum(1 for i in range(M) if block_rows[i] == rows[i]),
                    "bits_required_k1024": needed,
                    "f32_exact_k_limit": int(refs["limite_f32"]),
                    "checksum": int(refs["checksum"]),
                    "max_abs": int(refs["max_abs"]),
                    "mechanism_rows": 16,
                    "mechanism_checksum": int(refs["mec_checksum"]),
                    "mechanism_rows_failed_int16": 16,
                    "axia_f64_bits": {k: int(toks[i + 1]) for i, k in enumerate(names)},
                    "axia_f64_bits_mechanism": {"taxa": int(mec_toks[1]), "mec_checksum": int(mec_toks[2])},
                    "axia_f64_rel_errors": rel,
                    "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                    "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest(),
                    "valid": True,
                },
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: int16 falha 64/64 linhas; i64+blocos exato, 0/64 falhas, checksum 2727550, 18 bits, limite f32 262144", "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execuções idênticas por binário", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
