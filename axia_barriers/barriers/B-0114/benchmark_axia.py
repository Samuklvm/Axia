#!/usr/bin/env python3
"""B-0114 L6 — deterministic Type A benchmark (baseline vs Axia)."""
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
EXPECTED_TEST = ['BITS 4632402576713292186 4627898977085921690 4630000656912027921 4630601136862343988 4607745368753438721 4631201616812660053 4608308318706860032 4630000656912027921 4607182418800017408 4609434218613702656 4608683618675807573', 'FLEX 80 40 80 40 100']
EXPECTED_MEC = 'MECANISMO 4630601136862343987 4607745368753438720 80 40 120'
MEC_MARKER = 'B0114-MECANISMO-OK'
REFS = [
    ("bf", lambda p: p.mpf("51.2")),
    ("bs", lambda p: p.mpf("25.6")),
    ("beff_naive", lambda p: 1 / (p.mpf("0.5") / p.mpf("51.2") + p.mpf("0.5") / p.mpf("25.6"))),
    ("beff_12", lambda p: p.mpf("38.4")),
    ("gain_12", lambda p: p.mpf("1.125")),
    ("beff_10", lambda p: 1 / (p.mpf("0.8") / p.mpf("51.2") + p.mpf("0.2") / p.mpf("25.6"))),
    ("gain_10", lambda p: p.mpf("1.25")),
    ("beff_16", lambda p: 1 / (p.mpf("0.5") / p.mpf("51.2") + p.mpf("0.5") / p.mpf("25.6"))),
    ("gain_16", lambda p: p.mpf(1)),
    ("deg_naive", lambda p: p.mpf("1.5")),
    ("deg_12", lambda p: p.mpf(4) / 3),
]
MEC_REFS = [
    (1, lambda p: p.mpf("38.4")),
    (2, lambda p: p.mpf("1.125")),
]
SCENARIO = 'Flex mode 8 GB dual (51.2 GB/s) + 8 GB single (25.6 GB/s): interleave 50/50 vs alocacao ciente de regiao para W=12/10/16 GB'
BASELINE_SRC = '{"name": \'interleave 50/50 entre regioes\', "effective_gbs": mp.nstr(refs[\'beff_naive\'], 30), "degradation": mp.nstr(refs[\'deg_naive\'], 30), "valid": False}'
AXIA_SRC = '{"name": \'alocacao ciente de regiao (8 GB rapidos primeiro)\', "effective_gbs_w12": mp.nstr(refs[\'beff_12\'], 30), "gain_w12": mp.nstr(refs[\'gain_12\'], 30), "effective_gbs_w10": mp.nstr(refs[\'beff_10\'], 30), "gain_w10": mp.nstr(refs[\'gain_10\'], 30), "floor_w16_gbs": mp.nstr(refs[\'beff_16\'], 30), "gain_w16": mp.nstr(refs[\'gain_16\'], 30), "degradation_w12": mp.nstr(refs[\'deg_12\'], 30), "valid": True}'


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
    log = mv.EvidenceLog("B-0114:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0114_l6_"))

    def run3(src: Path, name: str, final: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0114:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0114:L6:run:{name}:{i}")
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
        exe, lines = run3(REPO / "axia" / "testes" / "b0114_flex_ram.ax", "b0114_flex_ram", "AXIA-OK")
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
