#!/usr/bin/env python3
"""B-0012 L6 — deterministic Type A benchmark: baseline WA vs Axia log-structured WA."""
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
EXPECTED_BITS = "BITS 4621819117588971520 4608308318706860032 4832151293936009216 4816881276449456128 4830392075331567616 4620693217682128896 4637437542182403515 4650948341064515003 4637437542182403515 4650948341064515003 4733072102133858304 4688247212092686336"
EXPECTED_CAP = "CAP 4096 16384 4194304 1099511627776 262144 1000 109951162777600 879609302220800 262144000 100 100"
EXPECTED_MEC = "MECANISMO 4621819117588971520 4608308318706860032 4816881276449456128 4830392075331567616 4620693217682128896 64"
NAMES = ["wa_base", "wa_mec", "bruto", "host_base", "host_mec", "ganho",
         "tbw_base", "tbw_mec", "dias_base", "dias_mec", "apagamentos", "blocos"]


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
    log = mv.EvidenceLog("B-0012:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0012_l6_"))
    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0012:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0012:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()
    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0012_write_endurance.ax", "b0012_write_endurance")
        if EXPECTED_BITS not in lines or EXPECTED_CAP not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != "B0012-MECANISMO-OK":
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = lines[0].split()
        cap_toks = lines[1].split()
        with mv.mp.workdps(140):
            two = mv.mp.mpf(2)
            cap = two ** 40
            e = mv.mp.mpf(1000)
            bruto = cap * e
            wa_base = (mv.mp.mpf(16384) / mv.mp.mpf(4096)) * (1 / (1 - mv.mp.mpf(3) / 5))
            wa_mec = mv.mp.mpf(5) / 4
            host_base = bruto / wa_base
            host_mec = bruto / wa_mec
            ganho = host_mec / host_base
            tbw_base = host_base / (mv.mp.mpf(10) ** 12)
            tbw_mec = host_mec / (mv.mp.mpf(10) ** 12)
            apag = (cap / mv.mp.mpf(4194304)) * e
            blocos = cap / mv.mp.mpf(4194304)
            refs = {
                "wa_base": wa_base, "wa_mec": wa_mec, "bruto": bruto,
                "host_base": host_base, "host_mec": host_mec, "ganho": ganho,
                "tbw_base": tbw_base, "tbw_mec": tbw_mec, "dias_base": tbw_base,
                "dias_mec": tbw_mec, "apagamentos": apag, "blocos": blocos,
            }
            rel = {}
            for i, name in enumerate(NAMES):
                val = mv.mp.mpf(b2f(int(toks[i + 1])))
                ref = refs[name]
                err = abs(val - ref) / abs(ref)
                if err > mv.mp.mpf("1e-15"):
                    raise mv.VerificationError(f"{name} rel err {mv.mp.nstr(err, 6)}")
                rel[name] = mv.mp.nstr(err, 8)
            if [int(x) for x in cap_toks[1:]] != [4096, 16384, 4194304, 1099511627776, 262144, 1000,
                                                  109951162777600, 879609302220800, 262144000, 100, 100]:
                raise mv.VerificationError(f"CAP counters mismatch: {cap_toks}")
            table = {
                "classification": "A",
                "scenario": "NAND TLC 1 TiB, pagina 16 KiB, bloco 4 MiB, E=1000 P/E; escrita aleatoria 4 KiB (baseline) vs log sequencial alinhado (Axia)",
                "baseline": {"wa": "10", "page_rounding": 4, "gc_factor": "2.5",
                             "host_bytes": "109951162777600", "tbw_decimal_TB": "109.9511627776",
                             "tbw_binary_TiB": "100", "erasures": 262144000, "valid": False},
                "axia": {"wa": "1.25", "host_bytes": "879609302220800", "tbw_decimal_TB": "879.6093022208",
                         "tbw_binary_TiB": "800", "gain": "8", "extent_bytes": 1048576, "extent_pages": 64,
                         "wear_leveling_min": 100, "wear_leveling_max": 100, "valid": True,
                         "axia_f64_bits": {k: int(toks[i + 1]) for i, k in enumerate(NAMES)},
                         "axia_f64_rel_errors": rel,
                         "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest()},
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: WA 10 -> 1.25; TBW 109.95 -> 879.61 TB (8x) na mesma NAND; teto fisico E=1000 permanece", "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
