#!/usr/bin/env python3
"""B-0033 L6 — deterministic Type A benchmark: naive page cache vs protected bypass."""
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
EXPECTED_BITS = "BITS 4594572339843380019 4604930618986332160 4622945017495814144 4634204016564240384"
EXPECTED_AUX = "CACHE 0 80 12 68 12 0"
EXPECTED_MEC = "MECANISMO 4591670020083519033 4606056518893174784 28 28"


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
    log = mv.EvidenceLog("B-0033:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0033_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0033:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0033:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0033_pagecache_stream.ax", "b0033_pagecache_stream")
        if EXPECTED_BITS not in lines or EXPECTED_AUX not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != "B0033-MECANISMO-OK":
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = lines[0].split()
        with mv.mp.workdps(100):
            refs = {
                "taxa_bypass": mv.mp.mpf(12) / 80,
                "taxa_quente": mv.mp.mpf(12) / 16,
                "expulsoes_base": mv.mp.mpf(12),
                "paginas_stream": mv.mp.mpf(64),
            }
            rel = {}
            for i, (name, ref) in enumerate(refs.items()):
                val = mv.mp.mpf(b2f(int(toks[i + 1])))
                err = abs(val - ref) / abs(ref)
                if err > mv.mp.mpf("1e-12"):
                    raise mv.VerificationError(f"{name} rel err {mv.mp.nstr(err, 6)}")
                rel[name] = mv.mp.nstr(err, 8)
            mec_toks = lines2[0].split()
            ref_mec = [mv.mp.mpf(28) / 288, mv.mp.mpf("0.875")]
            for i, ref in enumerate(ref_mec):
                val = mv.mp.mpf(b2f(int(mec_toks[i + 1])))
                if abs(val - ref) > mv.mp.mpf("1e-12") * ref:
                    raise mv.VerificationError("mecanismo rate mismatch")
            table = {
                "classification": "A",
                "scenario": "cache LRU 8 paginas, 4 quentes, 4 rodadas de 16 paginas frias (80 acessos)",
                "baseline": {"hits": 0, "misses": 80, "hot_hits": 0, "hot_evictions": 12, "hit_rate": "0", "valid": False},
                "axia": {"hits": 12, "misses": 68, "hot_hits": 12, "hot_evictions": 0,
                         "hit_rate": mv.mp.nstr(mv.mp.mpf(12) / 80, 30),
                         "hot_hit_rate": mv.mp.nstr(mv.mp.mpf(12) / 16, 30),
                         "mechanism_hits_8_rounds": 28, "mechanism_hot_rate": "0.875",
                         "axia_f64_bits": {k: int(toks[i + 1]) for i, k in enumerate(refs)},
                         "axia_f64_rel_errors": rel,
                         "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest(),
                         "valid": True},
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: acertos 0 -> 12, taxa quente 0 -> 0.75, expulsoes quentes 12 -> 0; mecanismo 28 acertos", "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
