#!/usr/bin/env python3
"""B-0115 L6 — deterministic Type A benchmark (baseline vs Axia)."""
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
EXPECTED_TEST = ['BITS 4605380978949069210 4620693217682128897 4622945017495814145 4617690817930548566 4612248968380809216 4616752568008179712 4591870180066957722 4597174419628082973 4616439818034056761 4613582270902070219 4629700416936869888 4672601161629433856', 'MSIX 64 2 4 32 32 25000']
EXPECTED_MEC = 'MECANISMO 4616439818034056761 4613582270902070218 4591870180066957722 32 32'
MEC_MARKER = 'B0115-MECANISMO-OK'
REFS = [
    ("rho_base", lambda p: p.mpf(8) / 10),
    ("wq_base", lambda p: p.mpf(8)),
    ("w_base", lambda p: p.mpf(12)),
    ("w_bal", lambda p: p.mpf(16) / 3),
    ("gain_bal", lambda p: p.mpf(9) / 4),
    ("w_coal1", lambda p: p.mpf("4.5")),
    ("rho_mec", lambda p: p.mpf(1) / 10),
    ("wq_mec", lambda p: p.mpf(2) / 9),
    ("w_mec", lambda p: p.mpf(38) / 9),
    ("gain_mec", lambda p: p.mpf(54) / 19),
    ("vec_per_core", lambda p: p.mpf(32)),
    ("lambda_core", lambda p: p.mpf(25000)),
]
MEC_REFS = [
    (1, lambda p: p.mpf(38) / 9),
    (2, lambda p: p.mpf(54) / 19),
    (3, lambda p: p.mpf(1) / 10),
]
SCENARIO = '64 vetores MSI-X, lambda=200k/s, servico 4 us, 2 nucleos fisicos: fila M/D/1 baseline 1 nucleo vs steering + coalescencia K=4'
BASELINE_SRC = '{"name": \'64 vetores em 1 nucleo fisico\', "rho": mp.nstr(refs[\'rho_base\'], 30), "mean_wait_us": mp.nstr(refs[\'w_base\'], 30), "valid": False}'
AXIA_SRC = '{"name": \'steering 2 nucleos + coalescencia K=4\', "rho": mp.nstr(refs[\'rho_mec\'], 30), "mean_wait_us": mp.nstr(refs[\'w_mec\'], 30), "gain_mean_latency": mp.nstr(refs[\'gain_mec\'], 30), "balanced_only_us": mp.nstr(refs[\'w_bal\'], 30), "coalesce_only_us": mp.nstr(refs[\'w_coal1\'], 30), "vectors_per_core": mp.nstr(refs[\'vec_per_core\'], 30), "valid": True}'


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
    log = mv.EvidenceLog("B-0115:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0115_l6_"))

    def run3(src: Path, name: str, final: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0115:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0115:L6:run:{name}:{i}")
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
        exe, lines = run3(REPO / "axia" / "testes" / "b0115_msix_contention.ax", "b0115_msix_contention", "AXIA-OK")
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
