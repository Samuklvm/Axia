#!/usr/bin/env python3
"""B-0023 L6 — deterministic Type A benchmark: single SATA III queue vs 4-port striped pager."""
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
EXPECTED_TEST = "BITS 4738316373166391296 4737896942766391296 4738780766505271296 4737896942766391296 4552924211795845949 4746904142021132288 4593456608442180413 4584449409187439421 4616189618054758400"
EXPECTED_CARGA = "CARGA 4 4096 67108864 1024"
EXPECTED_MEC = "MECANISMO 4593456608442180413 4584449409187439421 4616189618054758400"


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
    log = mv.EvidenceLog("B-0023:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0023_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0023:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0023:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0023_sata_ahci.ax", "b0023_sata_ahci")
        if EXPECTED_TEST not in lines or EXPECTED_CARGA not in lines:
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != "B0023-MECANISMO-OK":
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = lines[0].split()
        mecx = lines2[0].split()
        with mv.mp.workdps(100):
            wire = mv.mp.mpf(600000000)
            sust = mv.mp.mpf(550000000)
            qd = mv.mp.mpf(32) * mv.mp.mpf(4096) / mv.mp.mpf("0.0002")
            eff = min(wire, sust, qd)
            lat = mv.mp.mpf(32) * mv.mp.mpf(4096) / sust
            stripe = 4 * eff
            chunk = mv.mp.mpf(64) * mv.mp.mpf(2**20)
            t1 = chunk / eff
            ts = chunk / stripe
            refs = {
                "wire": wire,
                "sustentado": sust,
                "fila": qd,
                "efetivo": eff,
                "lat_necessaria": lat,
                "listrado": stripe,
                "t_single": t1,
                "t_striped": ts,
                "ganho": t1 / ts,
            }
            rel = {}
            for name, ref in refs.items():
                idx = list(refs).index(name) + 1
                val = mv.mp.mpf(b2f(int(toks[idx])))
                err = abs(val - ref) / abs(ref)
                if err > mv.mp.mpf("1e-15"):
                    raise mv.VerificationError(f"{name} rel err {mv.mp.nstr(err, 6)}")
                rel[name] = mv.mp.nstr(err, 8)
            mec_refs = {"mec_t_single": t1, "mec_t_striped": ts, "mec_ganho": mv.mp.mpf(4)}
            mec_rel = {}
            for j, (name, ref) in enumerate(mec_refs.items()):
                val = mv.mp.mpf(b2f(int(mecx[j + 1])))
                err = abs(val - ref) / abs(ref)
                if err > mv.mp.mpf("1e-15"):
                    raise mv.VerificationError(f"{name} rel err {mv.mp.nstr(err, 6)}")
                mec_rel[name] = mv.mp.nstr(err, 8)
            table = {
                "classification": "A",
                "scenario": "SSD SATA III 6 Gb/s 8b/10b: fio 600 MB/s, teto AHCI/NAND 550 MB/s, fila QD32 x 4 KiB / 200 us = 655.36 MB/s; 64 MiB em porta unica vs pager listrado em 4 portas (4096 blocos de 16 KiB, 1024 por porta)",
                "baseline": {
                    "ports": 1,
                    "effective_mbs": mv.mp.nstr(eff / 10**6, 30),
                    "queue_capacity_mbs": mv.mp.nstr(qd / 10**6, 30),
                    "wire_mbs": "600",
                    "latency_us": "200",
                    "chunk_64MiB_ms": mv.mp.nstr(1000 * t1, 30),
                    "valid": False,
                },
                "axia": {
                    "ports": 4,
                    "per_port_mbs": mv.mp.nstr(eff / 10**6, 30),
                    "aggregate_gbs": mv.mp.nstr(stripe / 10**9, 30),
                    "per_port_ceiling_respected": True,
                    "chunk_64MiB_ms": mv.mp.nstr(1000 * ts, 30),
                    "speedup": mv.mp.nstr(t1 / ts, 30),
                    "max_latency_for_550MBs_us": mv.mp.nstr(1000 * 1000 * lat, 30),
                    "blocks_total": 4096,
                    "blocks_per_port": 1024,
                    "valid": True,
                    "axia_f64_bits": {k: int(toks[i + 1]) for i, k in enumerate(refs)},
                    "axia_f64_rel_errors": rel,
                    "mecanismo_f64_bits": {k: int(mecx[j + 1]) for j, k in enumerate(mec_refs)},
                    "mecanismo_f64_rel_errors": mec_rel,
                    "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                    "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest(),
                },
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: 550 MB/s (1 porta) vs 2.2 GB/s (4 portas listradas, 4x), 64 MiB 122.016 -> 30.504 ms; cada porta permanece em 550 MB/s (limite AHCI) e o fio de 600 MB/s nunca e violado", "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
