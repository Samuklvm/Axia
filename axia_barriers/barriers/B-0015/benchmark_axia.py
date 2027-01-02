#!/usr/bin/env python3
"""B-0015 L6 — deterministic Type A benchmark: baseline 250 W/PUE 1.5 vs Axia 60 W/PUE 1.05."""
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
EXPECTED_BITS = "BITS 4642648265865560064 4645052238088529510 4644216609251419750 4671501650001657856 4674387868024569856 4638821965400899584 4662263553305083904 4662540630235283456 4626899740918598861 4623507967449235456 4635259547726905344 4618528025553585388 4602941829390885349 4672933214141022208 4605669209325220921 4631060879324304725"
EXPECTED_RACK = "RACK 42 2 13 79 26208 5292"
EXPECTED_MEC = "MECANISMO 4674387868024569856 4662540630235283456 4638821965400899584 4626899740918598861 4618528025553585388 4602941829390885349 4631530004285489152 42"
NAMES = ["p_chip_max", "t_j_base", "t_j_mec", "p_it_base", "p_total_base", "i_base",
         "p_it_mec", "p_total_mec", "i_mec", "serv_base", "serv_mec", "ganho",
         "utilizacao", "poupado", "fracao_poupada", "razao_refrig"]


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
    log = mv.EvidenceLog("B-0015:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0015_l6_"))
    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0015:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0015:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()
    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0015_power_wall.ax", "b0015_power_wall")
        if EXPECTED_BITS not in lines or EXPECTED_RACK not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != "B0015-MECANISMO-OK":
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = lines[0].split()
        rack = lines[1].split()
        with mv.mp.workdps(130):
            T_amb = mv.mp.mpf("298.15")
            T_jmax = mv.mp.mpf("358.15")
            R_th = mv.mp.mpf("0.25")
            p_chip_max = (T_jmax - T_amb) / R_th
            t_j_base = T_amb + R_th * mv.mp.mpf(250)
            t_j_mec = T_amb + R_th * mv.mp.mpf(60)
            p_it_base = mv.mp.mpf(84) * 250
            p_total_base = p_it_base * mv.mp.mpf("1.5")
            i_base = p_total_base / 240
            p_it_mec = mv.mp.mpf(84) * 60
            p_total_mec = p_it_mec * mv.mp.mpf("1.05")
            i_mec = p_total_mec / 240
            serv_base = mv.mp.mpf(13)
            serv_mec = mv.mp.mpf(79)
            ganho = serv_mec / serv_base
            utilizacao = p_total_mec / 10000
            poupado = p_total_base - p_total_mec
            fracao = poupado / p_total_base
            razao = (p_total_base - p_it_base) / (p_total_mec - p_it_mec)
            refs = {
                "p_chip_max": p_chip_max, "t_j_base": t_j_base, "t_j_mec": t_j_mec,
                "p_it_base": p_it_base, "p_total_base": p_total_base, "i_base": i_base,
                "p_it_mec": p_it_mec, "p_total_mec": p_total_mec, "i_mec": i_mec,
                "serv_base": serv_base, "serv_mec": serv_mec, "ganho": ganho,
                "utilizacao": utilizacao, "poupado": poupado, "fracao_poupada": fracao,
                "razao_refrig": razao,
            }
            rel = {}
            for i, name in enumerate(NAMES):
                val = mv.mp.mpf(b2f(int(toks[i + 1])))
                ref = refs[name]
                err = abs(val - ref) / abs(ref)
                if err > mv.mp.mpf("1e-14"):
                    raise mv.VerificationError(f"{name} rel err {mv.mp.nstr(err, 6)}")
                rel[name] = mv.mp.nstr(err, 8)
            if [int(x) for x in rack[1:]] != [42, 2, 13, 79, 26208, 5292]:
                raise mv.VerificationError(f"RACK mismatch: {rack}")
            table = {
                "classification": "A",
                "scenario": "Rack 42 servidores x 2 chips, alimentador 10 kW / 240 V, T_jmax=358.15 K, R_th=0.25 K/W; baseline 250 W + PUE 1.5 vs Axia 60 W + PUE 1.05",
                "baseline": {"p_chip_W": 250, "pue": "1.5", "t_j_K": "360.65", "thermal_violation": True,
                             "p_it_W": 21000, "p_total_W": 31500, "current_A": "131.25", "max_servers": 13,
                             "servers_fit": False, "valid": False},
                "axia": {"p_chip_W": 60, "pue": "1.05", "t_j_K": "313.15", "thermal_margin_K": 45,
                         "p_it_W": 5040, "p_total_W": 5292, "current_A": "22.05", "feeder_utilization": "0.5292",
                         "max_servers": 79, "gain_vs_baseline": "6.076923076923077",
                         "saved_W": 26208, "saved_fraction": "0.832", "cooling_ratio": "41.666666666666664",
                         "servers_fit": True, "valid": True,
                         "axia_f64_bits": {k: int(toks[i + 1]) for i, k in enumerate(NAMES)},
                         "axia_f64_rel_errors": rel,
                         "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest()},
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: 31500 -> 5292 W (83.2% poupado), 13 -> 79 servidores (6.0769x), Tj 360.65 -> 313.15 K, corrente 131.25 -> 22.05 A", "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
