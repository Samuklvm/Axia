#!/usr/bin/env python3
"""B-0113 L6 — deterministic Type A benchmark (baseline vs Axia)."""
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
EXPECTED_TEST = ['BITS 4607580696318084187 4648277765399773184 4634204016564240384 4621256167635550208 4722690513344397312 4708355080741453824 4680365912744787968 4723526142181507072 4621249421231314799 4647151865492930560 4652218415073722368 4626698017185289557', 'RESAMPLE 0 12720 48000 44100 32']
EXPECTED_MEC = 'MECANISMO 4708355080741453824 4680365912744787968 5120 160 32'
MEC_MARKER = 'B0113-MECANISMO-OK'
REFS = [
    ("ratio_out_in", lambda p: p.mpf(160) / 147),
    ("naive_sample", lambda p: p.mpf(576)),
    ("poly_sample", lambda p: p.mpf(64)),
    ("speedup", lambda p: p.mpf(9)),
    ("naive_s", lambda p: p.mpf(55296000)),
    ("poly_s", lambda p: p.mpf(6144000)),
    ("table_build", lambda p: p.mpf(81920)),
    ("poly_10s", lambda p: p.mpf(61521920)),
    ("gain_10s", lambda p: p.mpf(552960000) / 61521920),
    ("wasapi_frames", lambda p: p.mpf(480)),
    ("pipewire_frames", lambda p: p.mpf(1024)),
    ("latency_pw_ms", lambda p: p.mpf(1024) * 1000 / 48000),
]
MEC_REFS = [
    (1, lambda p: p.mpf(6144000)),
    (2, lambda p: p.mpf(81920)),
]
SCENARIO = 'Reamostragem 44100->48000 Hz (160/147), sinc direto 32 taps vs tabela polifase 160 fases; WASAPI 480 frames vs PipeWire 1024 frames'
BASELINE_SRC = '{"name": \'sinc direto 32 taps reavaliado por amostra\', "flops_per_sample_channel": mp.nstr(refs[\'naive_sample\'], 30), "stereo_flops_per_s": mp.nstr(refs[\'naive_s\'], 30), "valid": False}'
AXIA_SRC = '{"name": \'polifase 160 fases x 32 taps (48000/44100)\', "flops_per_sample_channel": mp.nstr(refs[\'poly_sample\'], 30), "stereo_flops_per_s": mp.nstr(refs[\'poly_s\'], 30), "speedup": mp.nstr(refs[\'speedup\'], 30), "gain_10s_with_table": mp.nstr(refs[\'gain_10s\'], 30), "table_build_flops": mp.nstr(refs[\'table_build\'], 30), "valid": True}'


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
    log = mv.EvidenceLog("B-0113:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0113_l6_"))

    def run3(src: Path, name: str, final: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0113:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0113:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        lines = outs[0].splitlines()
        if not lines or lines[-1] != final:
            raise mv.VerificationError(f"missing final {final} for {name}: {lines!r}")
        return exe, lines

    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0113_audio_resample.ax", "b0113_audio_resample", "AXIA-OK")
        for expected in EXPECTED_TEST:
            if expected not in lines:
                raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo", MEC_MARKER)
        if EXPECTED_MEC not in lines2:
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = lines[0].split()
        toks_mec = lines2[0].split()
        with mv.mp.workdps(100):
            mp = mv.mp
            refs = {name: fn(mp) for name, fn in REFS}
            rel = {}
            bit_map = {}
            if toks[0] != "BITS" or len(toks) != len(REFS) + 1:
                raise mv.VerificationError(f"BITS line malformed: {toks!r}")
            for idx, (name, _) in enumerate(REFS):
                ref = refs[name]
                bits = int(toks[idx + 1])
                bit_map[name] = bits
                val = mp.mpf(b2f(bits))
                err = abs(val - ref) / abs(ref)
                if err > mp.mpf("1e-15"):
                    raise mv.VerificationError(f"{name} rel err {mp.nstr(err, 6)}")
                rel[name] = mp.nstr(err, 8)
            mec_rel = {}
            for idx, fn in MEC_REFS:
                bits = int(toks_mec[idx])
                ref = fn(mp)
                err = abs(mp.mpf(b2f(bits)) - ref) / abs(ref)
                if err > mp.mpf("1e-15"):
                    raise mv.VerificationError(f"mecanismo token {idx} rel err {mp.nstr(err, 6)}")
                mec_rel[str(idx)] = mp.nstr(err, 8)
            base_row = eval(BASELINE_SRC, {"__builtins__": {}}, {"mp": mp, "refs": refs})
            axia_row = eval(AXIA_SRC, {"__builtins__": {}}, {"mp": mp, "refs": refs})
            table = {
                "classification": "A",
                "scenario": SCENARIO,
                "baseline": base_row,
                "axia": dict(axia_row, axia_f64_bits=bit_map, axia_f64_rel_errors=rel,
                             mecanismo_f64_rel_errors=mec_rel,
                             binary_sha256_test=hashlib.sha256(exe.read_bytes()).hexdigest(),
                             binary_sha256_mec=hashlib.sha256(exe2.read_bytes()).hexdigest()),
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A deterministico: baseline vs mecanismo Axia com bits f64 conferidos contra referencias de 100 digitos", "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
