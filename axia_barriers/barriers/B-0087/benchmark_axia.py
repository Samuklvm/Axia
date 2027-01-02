#!/usr/bin/env python3
"""B-0087 L6 - deterministic Type A benchmark: baseline vs Axia mechanism."""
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
EXPECTED_TEST = "BITS 4710664055159783424 4719671254414524416 4727008570384580608 4720835087472525312 4753577908092534784 4747508792885772288 4633550182002954283 4639633703614986063 4613037098315599053 4656686830329004032"
EXPECTED_MEC = "MECANISMO 4613037098315599053 4633550182002954283 4639633703614986063 2040"
MEC_MARKER = "B0087-MECANISMO-OK"
MEC_TAIL_INT = 1
SCENARIO = "B-0087 HiDPI 4K blit: 1080p->4K em 2 passes (107.8272 MB/frame, 6.469632 GB/s a 60 fps > 6.4 GB/s, 59.35 fps) vs passe unico direto (41.472 MB/frame, 154.32 fps, ganho 2.6x)"
BASELINE = {'name': 'escala em 2 passes com FBO intermediario', 'traffic_bytes_per_frame': 107827200, 'bandwidth_at_60fps': '6469632000.0', 'fps_at_6_4_gbs': '59.35422602089269', 'valid': False}
AXIA_TABLE = {'name': 'escala bilinear em passe unico para o framebuffer', 'traffic_bytes_per_frame': 41472000, 'bandwidth_at_60fps': '2488320000.0', 'fps_at_6_4_gbs': '154.320987654321', 'gain': '2.6x', 'valid': True}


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
    log = mv.EvidenceLog("B-0087:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_0087_l6_"))
    repeats = 3

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        if exe.exists():
            exe.unlink()
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label="B-0087:L6:build:" + name)
        if b.exit_code != 0 or not exe.exists():
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(repeats):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label="B-0087:L6:run:" + name + f":{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()

    try:
        test_src = REPO / "axia" / "testes" / "b0087_hidpi_blit_4k.ax"
        mec_src = BARRIER_DIR / "src" / "mecanismo.ax"
        exe, lines = run3(test_src, "b0087_hidpi_blit_4k")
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
            src = mv.mp.mpf(1920 * 1080 * 4)
            out = mv.mp.mpf(3840 * 2160 * 4)
            t2 = src + 3 * out
            t1 = src + out
            bw = mv.mp.mpf("6.4e9")
            bw2 = t2 * 60
            bw1 = t1 * 60
            fps2 = bw / t2
            fps1 = bw / t1
            gain = t2 / t1
            tiles = mv.mp.mpf(2040)
            refs = [("src", src), ("out", out), ("trafego_2pass", t2), ("trafego_1pass", t1),
                    ("bw_2pass", bw2), ("bw_1pass", bw1), ("fps_2pass", fps2), ("fps_1pass", fps1),
                    ("gain", gain), ("tiles", tiles)]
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

            mec_expected = [gain, fps2, fps1, tiles]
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
                "barrier_id": "B-0087",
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
        log.add({"kind": "benchmark_table", "label": "Tipo A deterministico B-0087: baseline vs mecanismo Axia, bits f64 conferidos contra mpmath 100 dps",
                 "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario (teste e mecanismo)", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
