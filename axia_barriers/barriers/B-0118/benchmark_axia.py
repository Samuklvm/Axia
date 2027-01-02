#!/usr/bin/env python3
"""B-0118 L6 — deterministic Type A benchmark (baseline vs Axia)."""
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
EXPECTED_TEST = ['BITS 4657847914607935488 4647873145120751616 4638707616191610880 4626322717216342016 4616347947729158144 4609164002636060426 4607542706770207048 4599075939470750515 4612586738352862003 4610785298501913805 4602678819172646912 4657566439631224832', 'COMPAT 200000 24000000 18000000 5000000 2560']
EXPECTED_MEC = 'MECANISMO 4626322717216342016 4635271275850934955 24000000 5000000 128'
MEC_MARKER = 'B0118-MECANISMO-OK'
REFS = [
    ("wsl_mem", lambda p: p.mpf(2560)),
    ("proton_mem", lambda p: p.mpf(530)),
    ("native_mem", lambda p: p.mpf(128)),
    ("wsl_ratio", lambda p: p.mpf(20)),
    ("proton_ratio", lambda p: p.mpf(530) / 128),
    ("t60_wsl", lambda p: p.mpf("1.44")),
    ("t60_proton", lambda p: p.mpf("1.08")),
    ("t60_native", lambda p: p.mpf("0.30")),
    ("pct_wsl", lambda p: p.mpf("2.4")),
    ("pct_proton", lambda p: p.mpf("1.8")),
    ("pct_native", lambda p: p.mpf("0.5")),
    ("wsl_saved", lambda p: p.mpf(2432)),
]
MEC_REFS = [
    (1, lambda p: p.mpf(20)),
    (2, lambda p: p.mpf(19000000) * 100 / 24000000),
]
SCENARIO = 'WSL2 (2560 MB, 120 ns/syscall) e Proton (530 MB, 90 ns) vs caminho nativo (128 MB, 25 ns) a 200k syscalls/s por 60 s'
BASELINE_SRC = '{"name": \'camadas de compatibilidade WSL2/Proton\', "wsl2_tax_mb": mp.nstr(refs[\'wsl_mem\'], 30), "proton_tax_mb": mp.nstr(refs[\'proton_mem\'], 30), "wsl2_cpu_60s_s": mp.nstr(refs[\'t60_wsl\'], 30), "proton_cpu_60s_s": mp.nstr(refs[\'t60_proton\'], 30), "wsl2_overhead_pct_core": mp.nstr(refs[\'pct_wsl\'], 30), "valid": False}'
AXIA_SRC = '{"name": \'caminho nativo sem camada\', "native_tax_mb": mp.nstr(refs[\'native_mem\'], 30), "wsl2_memory_reduction": mp.nstr(refs[\'wsl_ratio\'], 30), "proton_memory_reduction": mp.nstr(refs[\'proton_ratio\'], 30), "native_cpu_60s_s": mp.nstr(refs[\'t60_native\'], 30), "native_overhead_pct_core": mp.nstr(refs[\'pct_native\'], 30), "wsl2_mb_saved": mp.nstr(refs[\'wsl_saved\'], 30), "valid": True}'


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
    log = mv.EvidenceLog("B-0118:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0118_l6_"))

    def run3(src: Path, name: str, final: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0118:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0118:L6:run:{name}:{i}")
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
        exe, lines = run3(REPO / "axia" / "testes" / "b0118_compat_tax.ax", "b0118_compat_tax", "AXIA-OK")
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
