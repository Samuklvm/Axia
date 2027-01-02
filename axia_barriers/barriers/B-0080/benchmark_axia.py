#!/usr/bin/env python3
"""B-0080 L6 - deterministic Type A benchmark: baseline vs Axia mechanism."""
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
EXPECTED_TEST = "BITS 4590068740216009536 4589691694665811074 4753036692271758597 4550176653114903610 4533371180425036273 4550630000297259097 4550178424002334686 4607518770817486747 4661225614328463360"
EXPECTED_MEC = "MECANISMO 4607518770817486747 4589691694665811075 4753036692271758597"
MEC_MARKER = "B0080-MECANISMO-OK"
MEC_TAIL_INT = 0
SCENARIO = "B-0080 scatter-gather DMA: 256 descritores de 4 KiB (S=1 MiB, cd=48 ns, B=6.4 GB/s) vs 1 descritor contiguo coalescido"
BASELINE = {'name': '256 descritores nao-contiguos', 'descriptors': 256, 'descriptor_bytes': 4096, 't_total_s': '1.76128e-4', 'bandwidth_bytes_s': '5.953488372093023e9', 'valid': False}
AXIA_TABLE = {'name': 'buffer contiguo coalescido (1 descritor)', 'descriptors': 1, 'descriptor_bytes': 16, 't_total_s': '1.63888e-4', 'gain': '1.0746851508347164x', 'valid': True}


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
    log = mv.EvidenceLog("B-0080:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_0080_l6_"))
    repeats = 3

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        if exe.exists():
            exe.unlink()
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label="B-0080:L6:build:" + name)
        if b.exit_code != 0 or not exe.exists():
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(repeats):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label="B-0080:L6:run:" + name + f":{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()

    try:
        test_src = REPO / "axia" / "testes" / "b0080_dma_descriptors.ax"
        mec_src = BARRIER_DIR / "src" / "mecanismo.ax"
        exe, lines = run3(test_src, "b0080_dma_descriptors")
        if EXPECTED_TEST not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(mec_src, "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != MEC_MARKER:
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = lines[0].split()
        if toks[0] != "BITS":
            raise mv.VerificationError(f"missing BITS line: {lines!r}")
        mec_toks = lines2[0].split()
        if mec_toks[0] != "MECANISMO":
            raise mv.VerificationError(f"missing MECANISMO line: {lines2!r}")

        with mv.mp.workdps(100):
            payload = mv.mp.mpf(1048576)
            seg = mv.mp.mpf(4096)
            bw = mv.mp.mpf("6.4e9")
            cd = mv.mp.mpf("48e-9")
            n = payload / seg
            tp = payload / bw
            td = n * cd
            tt = tp + td
            tc = tp + cd
            rho = td / tp
            eta = rho / (1 + rho)
            beff = payload / tt
            gain = tt / tc
            desc_b = n * 16
            refs = [("rho", rho), ("eta", eta), ("beff", beff), ("tp", tp), ("td", td),
                    ("tt", tt), ("tc", tc), ("gain", gain), ("desc_bytes", desc_b)]
        if len(toks) != len(refs) + 1:
            raise mv.VerificationError(f"token count mismatch: {len(toks)} vs {len(refs) + 1}")
        rel = {}
        ref_table = {}
        axia_bits = {}
        with mv.mp.workdps(100):
            for idx, (name, ref) in enumerate(refs):
                bits = int(toks[idx + 1])
                val = mv.mp.mpf(b2f(bits))
                err = abs(val - ref) / abs(ref) if ref != 0 else abs(val)
                if err > mv.mp.mpf("1e-12"):
                    raise mv.VerificationError(f"Axia f64 {name} relative error {mv.mp.nstr(err, 6)} > 1e-12")
                rel[name] = mv.mp.nstr(err, 8)
                ref_table[name] = mv.mp.nstr(ref, 30)
                axia_bits[name] = bits

            mec_expected = [gain, eta, beff]
            mec_rel = {}
            mec_table = {}
            for idx, exp in enumerate(mec_expected):
                tok = mec_toks[idx + 1]
                if MEC_TAIL_INT and idx == len(mec_expected) - 1:
                    val_i = int(tok)
                    if val_i != int(exp):
                        raise mv.VerificationError(f"mecanismo int token mismatch: {val_i} vs {exp}")
                    mec_table["mec_int"] = val_i
                else:
                    bits = int(tok)
                    val = mv.mp.mpf(b2f(bits))
                    err = abs(val - exp) / abs(exp)
                    if err > mv.mp.mpf("1e-12"):
                        raise mv.VerificationError(f"mecanismo f64 {idx} relative error {mv.mp.nstr(err, 6)}")
                    mec_rel[str(idx)] = mv.mp.nstr(err, 8)
                    mec_table["token_" + str(idx + 1)] = bits

            table = {
                "classification": "A",
                "barrier_id": "B-0080",
                "scenario": SCENARIO,
                "baseline": BASELINE,
                "axia": AXIA_TABLE,
                "reference_values_100dps": ref_table,
                "axia_f64_bits": axia_bits,
                "axia_f64_rel_errors": rel,
                "mecanismo_f64_bits": mec_table,
                "mecanismo_rel_errors": mec_rel,
                "deterministic_repeats": repeats,
                "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest(),
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A deterministico B-0080: baseline vs mecanismo Axia, bits f64 conferidos contra mpmath 100 dps",
                 "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario (teste e mecanismo)", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
