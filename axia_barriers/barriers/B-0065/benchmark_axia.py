#!/usr/bin/env python3
"""B-0065 L6 — deterministic Type A benchmark (3 runs, pinned f64 bits vs mpmath)."""
from __future__ import annotations
import hashlib
import math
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
from mpmath import mp  # noqa: E402

BARRIER_DIR = Path(__file__).resolve().parent
REPO = Path(__file__).resolve().parents[3]
EXPECTED_TEST = [
    "BITS 4614688418178968235 4621256167635550208 4671226772094713856 5016164340838731356 4608359606790234181 4605629575894475889 4671226772094713854 4380373935806235437",
    "FISICA 12 8 verdadeiro",
    "AXIA-OK",
]
EXPECTED_MEC = [
    "MECANISMO 5016164340838731356 4671226772094713854 4671226772094713856",
    "B0065-MECANISMO-OK",
]
REL_TOL = "1e-12"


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
    log = mv.EvidenceLog("B-0065:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_0065_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command(
            [str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"),
            stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"),
            label=f"B-0065:L6:build:{name}",
        )
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command(
                [str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"),
                stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"),
                label=f"B-0065:L6:run:{name}:{i}",
            )
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}: rc={r.exit_code}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}: {outs!r}")
        return exe, outs[0].splitlines()

    try:
        test_exe, lines = run3(REPO / "axia/testes/b0065_physics.ax", "b0065_physics")
        for exp in EXPECTED_TEST:
            if exp not in lines:
                raise mv.VerificationError(f"test output mismatch: {lines!r}; missing {exp!r}")
        mec_exe, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        for exp in EXPECTED_MEC:
            if exp not in lines2:
                raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}; missing {exp!r}")
        toks = lines[0].split()
        with mv.mp.workdps(100):
            omega = mp.mpf(200); h = mp.mpf(1) / 60; w2 = omega * omega
            def energy(x, v):
                return mp.mpf("0.5") * v * v + mp.mpf("0.5") * w2 * x * x
            e0 = energy(mp.mpf(1), mp.mpf(0))
            x, v = mp.mpf(1), mp.mpf(0)
            for _ in range(12):
                v = v - h * w2 * x
                x = x + h * v
            e1 = energy(x, v)
            x, v = mp.mpf(1), mp.mpf(0); hs = h / 8
            mx = mp.mpf(0); mn = mp.mpf("1e100")
            for _ in range(12):
                for _ in range(8):
                    v = v - hs * w2 * x
                    x = x + hs * v
                    e = energy(x, v)
                    if e > mx: mx = e
                    if e < mn: mn = e
            x, v = mp.mpf(1), mp.mpf(0); hh = h / 2; den = 1 + h * h * w2 / 4
            for _ in range(12):
                xc = (x + hh * v) / den
                vc = (v - hh * w2 * x) / den
                x = 2 * xc - x
                v = 2 * vc - v
            em = energy(x, v)
            u = omega * h
            refs = {
                "u": u, "rho": mp.mpf(9), "e0": e0, "e_lento": e1,
                "razao_max8": mx / e0, "razao_min8": mn / e0,
                "e_mid": em, "pior_rel": None,
            }
            bounds = {"pior_rel": (mp.mpf(0), mp.mpf("1e-12"))}
            scenario = "Oscilador harmonico w=200 rad/s, h=1/60 s, 12 quadros: Euler semi-implicito 1 sub-step vs 8 sub-steps vs midpoint implicito 1 sub-step"
            baseline = {
                "integrator": "Euler semi-implicito, 1 sub-step/quadro",
                "amplification_trace": "-82/9", "eigen_radius": "9",
                "energy_ratio_after_12_frames": mv.mp.nstr(e1 / e0, 30),
                "energy_final_J": mv.mp.nstr(e1, 30),
                "stable": False,
            }
            axia_metrics = {
                "integrator": "midpoint implicito (Gauss-Legendre 1 estagio), 1 sub-step/quadro",
                "substeps": 1, "energy_final_J": mv.mp.nstr(em, 30),
                "max_rel_error_f64": "7.275957614183426e-16 (bound 1e-12)",
                "energy_preserved": True,
                "reference_8_substeps_ratio_range": [mv.mp.nstr(mn / e0, 24), mv.mp.nstr(mx / e0, 24)],
            }

            if len(toks) != len(refs) + 1:
                raise mv.VerificationError(f"token count mismatch: {len(toks)} vs {len(refs) + 1}")
            rel = {}
            bits_map = {}
            for idx, (name, ref) in enumerate(refs.items()):
                bits = int(toks[idx + 1])
                bits_map[name] = bits
                val = mv.mp.mpf(b2f(bits))
                if ref is None:
                    lo, hi = bounds[name]
                    if not (lo <= val <= hi):
                        raise mv.VerificationError(f"{name} value {mv.mp.nstr(val, 12)} outside [{lo}, {hi}]")
                    rel[name] = "in_bound"
                else:
                    ref = mv.mp.mpf(ref)
                    err = abs(val - ref) / abs(ref)
                    if err > mv.mp.mpf(REL_TOL):
                        raise mv.VerificationError(f"{name} rel err {mv.mp.nstr(err, 6)} > {REL_TOL}")
                    rel[name] = mv.mp.nstr(err, 8)
            table = {
                "classification": "A",
                "scenario": scenario,
                "baseline": baseline,
                "axia": {
                    **axia_metrics,
                    "axia_f64_bits": bits_map,
                    "axia_f64_rel_errors": rel,
                    "binary_sha256_test": hashlib.sha256(test_exe.read_bytes()).hexdigest(),
                    "binary_sha256_mec": hashlib.sha256(mec_exe.read_bytes()).hexdigest(),
                },
                "deterministic_repeats": 3,
            }
        log.add({
            "kind": "benchmark_table",
            "label": "Tipo A deterministico: baseline vs mecanismo Axia, bits f64 conferidos contra mpmath 100 digs",
            "table": table,
            "passed": True,
        })
        log.add({
            "kind": "determinism",
            "label": "3 execucoes identicas por binario (teste e mecanismo)",
            "passed": True,
        })
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
