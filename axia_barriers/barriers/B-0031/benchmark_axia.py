#!/usr/bin/env python3
"""B-0031 L6 — deterministic Type A benchmark (baseline vs Axia counters)."""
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
SOURCE_RELPATH = "axia/testes/b0031_tbw_wear.ax"
EXPECTED_LINES = [
    "BITS 4760304806130614272 4774941504919568384 4780852479430492160 4653858815446351872 4600662126584572587 4627246817682128896 4659898415073722368 4855015363357704192 4675332969384703569 4580317559186201714 4675332969384703569 4682463922000725176 4746794007248502784 4753549406689558528 4834043553447411712 4698935564626296832 4694431964998926336 4688543612465315840 4694431964998926336",
    "TBW 13970 16",
]
OUTPUTS = [
    ("escrita_token", "S * f * 1"),
    ("taxa_host", "S * f * T"),
    ("taxa_nand", "S * f * T * WA"),
    ("vida_s", "TBW / (S * f * T * WA)"),
    ("vida_h", "TBW / (S * f * T * WA) / 3600"),
    ("vida_min", "TBW / (S * f * T * WA) / 60"),
    ("vida_s_wa1", "TBW / (S * f * T)"),
    ("nand_dia", "S * f * T * WA * 86400"),
    ("nand_dia_tb", "S * f * T * WA * 86400 / 1e12"),
    ("dias_vida", "TBW / (S * f * T * WA * 86400)"),
    ("dwpd", "S * f * T * WA * 86400 / 1e12"),
    ("excesso_dwpd", "(S * f * T * WA * 86400 / 1e12) / 0.33"),
    ("modelo_q", "S / 16"),
    ("sobra_ram", "8 * GiB - S / 16"),
    ("hora_offload", "S * f * T * WA * 3600"),
    ("hora_offload_gib", "S * f * T * WA * 3600 / GiB"),
    ("razao_hora", "(S * f * T * WA * 3600) / (S / 16)"),
    ("instalacoes_tbw", "TBW / (S / 16)"),
    ("economia_hora", "(S * f * T * WA * 3600) / (S / 16)"),
]
REFS = {
    "escrita_token": "17179869184.0",
    "taxa_host": "171798691840.0",
    "taxa_nand": "429496729600.0",
    "vida_s": "1396.9838619232177734375",
    "vida_h": "0.3880510727564493815104166666666666666666666666666666666666666666666666666666666666666666666666666667",
    "vida_min": "23.283064365386962890625",
    "vida_s_wa1": "3492.45965480804443359375",
    "nand_dia": "37108517437440000.0",
    "nand_dia_tb": "37108.51743744",
    "dias_vida": "0.0161687946981853908962673611111111111111111111111111111111111111111111111111111111111111111111111111",
    "dwpd": "37108.51743744",
    "excesso_dwpd": "112450.0528407272727272727272727272727272727272727272727272727272727272727272727272727272727272727273",
    "modelo_q": "2147483648.0",
    "sobra_ram": "6442450944.0",
    "hora_offload": "1546188226560000.0",
    "hora_offload_gib": "1440000.0",
    "razao_hora": "720000.0",
    "instalacoes_tbw": "279396.7723846435546875",
    "economia_hora": "720000.0",
}
SCENARIO = (
    "Offload 32 GiB f64 (50% reescrito, 10 tok/s) => 160 GiB/s host * WA 2.5 = "
    "400 GiB/s NAND; TBW 600 TB dura 1396.98 s (23.3 min); 37,108 DWPD/dia; "
    "Axia int4 2 GiB em RAM => 720,000x menos escrita por hora"
)
BASELINE = {
    "escrita_host_gib_s": "160",
    "escrita_nand_gib_s": "400",
    "vida_min": "23.3",
    "dwpd": "37108.5",
    "valido": False,
}
AXIA_CELLS = {
    "mecanismo": "pesos int4 2 GiB em RAM, inferencia somente leitura",
    "modelo_gib": "2.0",
    "escrita_swap_gib_h": "0.0",
    "razao_hora": "720000",
    "valido": True,
}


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
    log = mv.EvidenceLog("B-0031:L6_benchmark")
    axia = axia_binary()
    src = REPO / SOURCE_RELPATH
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_l6_"))
    try:
        exe = tmp / "programa.exe"
        b = safe_runner.run_command(
            [str(axia), "build", str(src), "-o", str(exe)],
            cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / "build.out.txt"),
            stderr_path=str(outdir / "build.err.txt"),
            meta_path=str(outdir / "build.meta.json"),
            label="B-0031:L6:build",
        )
        if b.exit_code != 0 or not exe.exists():
            raise mv.VerificationError(f"build failed: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command(
                [str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"run.{i}.out.txt"),
                stderr_path=str(outdir / f"run.{i}.err.txt"),
                meta_path=str(outdir / f"run.{i}.meta.json"),
                label=f"B-0031:L6:run:{i}",
            )
            if r.exit_code != 0:
                raise mv.VerificationError("Axia run failed")
            outs.append((outdir / f"run.{i}.out.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError("non-deterministic Axia output")
        lines = outs[0].splitlines()
        if lines[-1] != "AXIA-OK" or not any(l.startswith("BITS ") for l in lines):
            raise mv.VerificationError(f"unexpected output: {lines!r}")
        for exp in EXPECTED_LINES:
            if exp not in lines:
                raise mv.VerificationError(f"missing expected line {exp!r}")
        bits_line = next(l for l in lines if l.startswith("BITS "))
        toks = bits_line.split()[1:]
        if len(toks) != len(OUTPUTS):
            raise mv.VerificationError(f"bits count mismatch {len(toks)} vs {len(OUTPUTS)}")
        rel = {}
        axia_vals = {}
        for idx, (name, _expr) in enumerate(OUTPUTS):
            val = mv.mp.mpf(b2f(int(toks[idx])))
            ref = mv.mp.mpf(REFS[name])
            err = abs(val - ref) / max(mv.mp.mpf(1), abs(ref)) if ref == 0 else abs(val - ref) / abs(ref)
            if err > mv.mp.mpf("1e-12"):
                raise mv.VerificationError(f"{name} relative error {mv.mp.nstr(err, 8)} > 1e-12")
            rel[name] = mv.mp.nstr(err, 8)
            axia_vals[name] = mv.mp.nstr(val, 30)
        table = {
            "classification": "A",
            "scenario": SCENARIO,
            "baseline": BASELINE,
            "axia": dict(
                AXIA_CELLS,
                f64_bits={name: int(toks[i]) for i, (name, _) in enumerate(OUTPUTS)},
                f64_rel_errors=rel,
                binary_sha256=hashlib.sha256(exe.read_bytes()).hexdigest(),
            ),
            "outputs": {name: mv.mp.nstr(mv.mp.mpf(REFS[name]), 40) for name, _ in OUTPUTS},
            "axia_values": axia_vals,
            "deterministic_repeats": 3,
        }
        log.add({"kind": "benchmark_table", "label": SCENARIO, "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas comprovadas", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
