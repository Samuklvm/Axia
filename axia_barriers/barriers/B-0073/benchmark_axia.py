#!/usr/bin/env python3
"""B-0073 L6 — deterministic Type A benchmark."""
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
TEST_REL = 'axia/testes/b0073_thermal_soak.ax'
MEC_REL = 'axia_barriers/barriers/B-0073/src/mecanismo.ax'
EXPECTED_TEST = ['BITS 4648088805481610563 4652765945850719008 4603833722207475063 4605509936109966830 4664320101771916243 4666150045615792129 4651633372238577680 4644937888879240806 4645360101344306790 4665518107723300864', 'SOAK 10000 8 6 70', 'AXIA-OK']
EXPECTED_MEC = ['MECANISMO 4603833722207475063 4605509936109966830 4651633372238577680 4644937888879240806', 'B0073-MECANISMO-OK']
BITS_NAMES = ['t_star', 't_base', 'f_base', 'f_axia', 'usable_base', 'usable_axia', 'remaining_axia', 't_ss_axia', 't_ss_base', 'e_need']
BITS_TOL = '1e-15'


def axia_binary() -> Path:
    machine = platform.machine().lower()
    arm = machine in ("arm64", "aarch64")
    if sys.platform.startswith("win"):
        target, exe = ("windows-arm64" if arm else "windows-x64"), "axia.exe"
    else:
        target, exe = ("linux-arm64" if arm else "linux-x64"), "axia"
    return REPO / "axia" / "bin" / target / exe


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits & ((1 << 64) - 1)))[0]


def main():
    log = mv.EvidenceLog("B-0073:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0073_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command(
            [str(axia), "build", str(src), "-o", str(exe)],
            cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"),
            stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"),
            label=f"B-0073:L6:build:{name}",
        )
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command(
                [str(exe)],
                cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"),
                stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"),
                label=f"B-0073:L6:run:{name}:{i}",
            )
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}: rc={r.exit_code}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}: {outs}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / TEST_REL, 'b0073_thermal_soak')
        for expected in EXPECTED_TEST:
            if expected not in lines:
                raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(REPO / MEC_REL, "mecanismo")
        for expected in EXPECTED_MEC:
            if expected not in lines2:
                raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = lines[0].split()
        if toks[0] != "BITS" or len(toks) != len(BITS_NAMES) + 1:
            raise mv.VerificationError(f"unexpected BITS line: {lines[0]!r}")
        with mv.mp.workdps(100):
            P = mv.mp.mpf(8); Ps = mv.mp.mpf(6); R = mv.mp.mpf(10); tau = mv.mp.mpf(400)
            V = mv.mp.mpf("3.7"); Iref = mv.mp.mpf(1); alpha = mv.mp.mpf("0.4")
            E0 = mv.mp.mpf(11000); Ntask = mv.mp.mpf(10000); rate = mv.mp.mpf(10); duty = mv.mp.mpf("0.7")
            t_star = tau * mv.mp.log(P / (P - Ps))
            t_base = t_star + (Ntask - rate * t_star) / (rate * Ps / P)
            I_base = P / V
            I_axia = duty * P / V
            f_base = mv.mp.exp(-alpha * (I_base - Iref))
            f_axia = mv.mp.exp(-alpha * (I_axia - Iref))
            e_need = Ntask * P / rate
            refs = {
                "t_star": t_star,
                "t_base": t_base,
                "f_base": f_base,
                "f_axia": f_axia,
                "usable_base": E0 * f_base,
                "usable_axia": E0 * f_axia,
                "remaining_axia": E0 * f_axia - e_need,
                "t_ss_axia": mv.mp.mpf("298.15") + duty * P * R,
                "t_ss_base": mv.mp.mpf("298.15") + P * R,
                "e_need": e_need,
            }
            table = {
                "classification": "A",
                "scenario": "inferencia movel continua P=8 W vs duty 0,70; soak 400 ln 4 s; drenagem exponencial f(I)=exp(-0,4*(I-1))",
                "baseline": {"t_base_s": mv.mp.nstr(t_base, 30), "f_base": mv.mp.nstr(f_base, 30), "usable_J": mv.mp.nstr(E0 * f_base, 30), "remaining_J": mv.mp.nstr(E0 * f_base - e_need, 30), "t_ss_K": "378.15", "valid": False},
                "axia": {"t_axia_s": mv.mp.nstr(Ntask / (rate * duty), 30), "f_axia": mv.mp.nstr(f_axia, 30), "usable_J": mv.mp.nstr(E0 * f_axia, 30), "remaining_J": mv.mp.nstr(E0 * f_axia - e_need, 30), "t_ss_K": "354.15", "valid": True},
                "deterministic_repeats": 3,
            }
            rel = {}
            for idx, name in enumerate(BITS_NAMES, start=1):
                val = mv.mp.mpf(bits_to_float(int(toks[idx])))
                ref = refs[name]
                err = abs(val - ref) / abs(ref) if ref != 0 else abs(val - ref)
                if err > mv.mp.mpf(BITS_TOL):
                    raise mv.VerificationError(
                        f"Axia f64 {name} relative error {mv.mp.nstr(err, 6)} > {BITS_TOL}"
                    )
                rel[name] = mv.mp.nstr(err, 8)
            table["axia"]["axia_f64_bits"] = {name: int(toks[idx]) for idx, name in enumerate(BITS_NAMES, start=1)}
            table["axia"]["axia_f64_rel_errors"] = rel
            table["axia"]["binary_sha256_test"] = hashlib.sha256(exe.read_bytes()).hexdigest()
            table["axia"]["binary_sha256_mec"] = hashlib.sha256(exe2.read_bytes()).hexdigest()
        log.add({"kind": "benchmark_table", "label": 'Tipo A: duty-cycle 0,70 mantem T_ss=354,15 K <= 358,15 K e folga de 957,49 J vs deficit de -1089,58 J', "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
