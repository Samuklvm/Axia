#!/usr/bin/env python3
"""B-0117 L6 — deterministic Type A benchmark (baseline vs Axia)."""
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
EXPECTED_TEST = ['BITS 4631952216750555136 4630826316843712512 4681494561430700032 4627730092099895296 4681773287628341248 4672495608513167360 4619567317775286272 4673610513303732224 4679802962791366656 4616178640805097926 4615224560991750437 4616189618054758400', 'PLT 512 1536 25 7 98344']
EXPECTED_MEC = 'MECANISMO 4672495608513167360 4615224560991750437 512 7 40'
MEC_MARKER = 'B0117-MECANISMO-OK'
REFS = [
    ("per_symbol", lambda p: p.mpf(48)),
    ("header", lambda p: p.mpf(40)),
    ("base_bytes", lambda p: p.mpf(98344)),
    ("base_pages", lambda p: p.mpf(25)),
    ("base_resident", lambda p: p.mpf(102400)),
    ("mec_bytes", lambda p: p.mpf(24616)),
    ("mec_pages", lambda p: p.mpf(7)),
    ("mec_resident", lambda p: p.mpf(28672)),
    ("saved", lambda p: p.mpf(73728)),
    ("ratio_bytes", lambda p: p.mpf(98344) / 24616),
    ("ratio_pages", lambda p: p.mpf(25) / 7),
    ("ratio_symbols", lambda p: p.mpf(4)),
]
MEC_REFS = [
    (1, lambda p: p.mpf(24616)),
    (2, lambda p: p.mpf(25) / 7),
]
SCENARIO = 'DSO PIC com 2048 simbolos PLT/GOT/RELA (48 B/simbolo + 40 B cabecalho) vs binding direto/hidden mantendo 512 imports externos'
BASELINE_SRC = '{"name": \'2048 simbolos PIC/PLT sem binding direto\', "bytes": mp.nstr(refs[\'base_bytes\'], 30), "pages_4k": mp.nstr(refs[\'base_pages\'], 30), "resident_bytes": mp.nstr(refs[\'base_resident\'], 30), "valid": False}'
AXIA_SRC = '{"name": \'binding direto/hidden para 1536 simbolos internos\', "imports_remaining": \'512\', "bytes": mp.nstr(refs[\'mec_bytes\'], 30), "pages_4k": mp.nstr(refs[\'mec_pages\'], 30), "resident_bytes": mp.nstr(refs[\'mec_resident\'], 30), "bytes_saved": mp.nstr(refs[\'saved\'], 30), "ratio_bytes": mp.nstr(refs[\'ratio_bytes\'], 30), "ratio_pages": mp.nstr(refs[\'ratio_pages\'], 30), "ratio_symbols": mp.nstr(refs[\'ratio_symbols\'], 30), "valid": True}'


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
    log = mv.EvidenceLog("B-0117:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0117_l6_"))

    def run3(src: Path, name: str, final: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0117:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0117:L6:run:{name}:{i}")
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
        exe, lines = run3(REPO / "axia" / "testes" / "b0117_plt_reloc.ax", "b0117_plt_reloc", "AXIA-OK")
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
