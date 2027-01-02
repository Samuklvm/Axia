#!/usr/bin/env python3
"""B-0095 L6 — deterministic Type A benchmark: LRU dictionary cache C=8 vs pinned K=32."""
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
EXPECTED_TEST = "BITS 4598175219545276416 4673975551164153856 4665518107723300864 4656539055966230938 4616160886956657152 4749505952678412288 4705135710695325696 4651457553027301376"
EXPECTED_EXTRA = "CACHE 40000 32 8 30000 32"
EXPECTED_MEC = "MECANISMO 4665518107723300864 4656539055966230938 4616160886956657152 4749505952678412288 4705135710695325696 4651457553027301376 30000 32"
MEC_MARKER = "B0095-MECANISMO-OK"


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
    log = mv.EvidenceLog("B-0095:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0095_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0095:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0095:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0095_dict_cache.ax", "b0095_dict_cache")
        if EXPECTED_TEST not in lines or EXPECTED_EXTRA not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != MEC_MARKER:
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = EXPECTED_TEST.split()
        with mp.workdps(100):
            N = mp.mpf(40000)
            K = mp.mpf(32)
            C = mp.mpf(8)
            cb = mp.mpf(5) / 100
            cl = mp.mpf(2) / 10
            d = mp.mpf(114688)
            hit = C / K
            misses = N * (1 - hit)
            base_ms = N * cb + misses * cl
            pin_ms = K * cl + N * cb
            load_base = misses * d
            load_pin = K * d
            refs = {
                "hit": hit,
                "misses": misses,
                "base_ms": base_ms,
                "pin_ms": pin_ms,
                "speedup": base_ms / pin_ms,
                "load_base": load_base,
                "load_pin": load_pin,
                "load_ratio": load_base / load_pin,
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
                "scenario": "N=40,000 blocks, K=32 dictionaries x 112 KiB, LRU cache C=8, cb=0.05 ms, cl=0.2 ms",
                "baseline": {"cache_entries": 8, "hit_rate": "0.25", "misses": 30000, "time_ms": "8000",
                             "dict_bytes_read": 3440640000, "valid": False},
                "axia": {"pinned_dicts": 32, "misses": 32, "time_ms": "2006.4", "speedup": "2500/627 (3.9873x)",
                         "dict_bytes_read": 3670016, "load_ratio": "937.5x",
                         "extra_memory_mib": "2.625 (pinned 3.5 MiB vs cache 896 KiB)", "valid": True,
                         "axia_f64_bits": {k: int(toks[i + 1]) for i, k in enumerate(refs)},
                         "axia_f64_rel_errors": rel,
                         "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest()},
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: 8.000 ms -> 2.006,4 ms (3,987x); falhas 30.000 -> 32; bytes 3,44 GB -> 3,67 MB (937,5x)",
                 "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
