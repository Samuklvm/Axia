#!/usr/bin/env python3
"""B-0047 L6 — deterministic Type A benchmark: brute-force vs BVH software tracing."""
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
EXPECTED_BITS = "BITS 4620766689966850591 4650419863072040631 4607720933098283987"
EXPECTED_MODEL = "RAYS 1024 256 262144 32242 732"
EXPECTED_MEC = "MECANISMO 4616290797277540064 4639763320483725801 16384 4006 138"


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


def inter_mp(ox, oy, oz, dx, dy, dz, bx):
    minx, maxx, miny, maxy, minz, maxz = bx
    tmin = mv.mp.mpf(-10) ** 9
    tmax = mv.mp.mpf(10) ** 9
    for o, d, mn, mx in ((ox, dx, minx, maxx), (oy, dy, miny, maxy), (oz, dz, minz, maxz)):
        if d == 0:
            if o < mn or o > mx:
                return None
        else:
            t1 = (mn - o) / d
            t2 = (mx - o) / d
            if t1 > t2:
                t1, t2 = t2, t1
            if t1 > tmin:
                tmin = t1
            if t2 < tmax:
                tmax = t2
    if tmax < tmin or tmax < 0:
        return None
    return tmin if tmin > 0 else mv.mp.mpf(0)


def geometry_ref(n, grid, ray, center):
    boxes = []
    for p in range(n):
        gx = p // grid
        gy = p % grid
        cx = mv.mp.mpf(gx * 2 - center)
        cy = mv.mp.mpf(gy * 2 - center)
        cz = mv.mp.mpf(10 + ((p * 7) % 5) * 2)
        h = mv.mp.mpf("0.9")
        boxes.append((cx - h, cx + h, cy - h, cy + h, cz - h, cz + h))
    block = 8 if n == 256 else 4
    leaves = n // block
    nodes = []
    for l in range(leaves):
        p0 = l * block
        b0 = boxes[p0]
        mnx, mxx, mny, mxy, mnz, mxz = b0
        for p in range(p0 + 1, p0 + block):
            bx = boxes[p]
            mnx = min(mnx, bx[0])
            mxx = max(mxx, bx[1])
            mny = min(mny, bx[2])
            mxy = max(mxy, bx[3])
            mnz = min(mnz, bx[4])
            mxz = max(mxz, bx[5])
        nodes.append(((mnx, mxx, mny, mxy, mnz, mxz), -1, -1, p0, block))
    level = list(range(leaves))
    while len(level) > 1:
        new_level = []
        for k in range(0, len(level), 2):
            l = level[k]
            r = level[k + 1]
            a = nodes[l][0]
            b = nodes[r][0]
            bounds = (min(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]),
                      max(a[3], b[3]), min(a[4], b[4]), max(a[5], b[5]))
            nodes.append((bounds, l, r, -1, 0))
            new_level.append(len(nodes) - 1)
        level = new_level
    root = level[0]
    origin = mv.mp.mpf("-15.5") if ray == 32 else mv.mp.mpf("-7.5")

    def test_node(no, tx, ty, best, counter):
        tn = inter_mp(mv.mp.mpf(0), mv.mp.mpf(0), mv.mp.mpf(0), tx, ty, mv.mp.mpf(10), nodes[no][0])
        counter[0] += 1
        if tn is None or tn >= best:
            return best
        left = nodes[no][1]
        if left < 0:
            m = best
            start = nodes[no][3]
            for k in range(nodes[no][4]):
                tp = inter_mp(mv.mp.mpf(0), mv.mp.mpf(0), mv.mp.mpf(0), tx, ty, mv.mp.mpf(10), boxes[start + k])
                counter[0] += 1
                if tp is not None and tp < m:
                    m = tp
            return m
        m1 = test_node(left, tx, ty, best, counter)
        return test_node(nodes[no][2], tx, ty, m1, counter)

    brute_tests = 0
    bvh_tests = 0
    hits = 0
    vals = []
    for iy in range(ray):
        for ix in range(ray):
            tx = origin + ix
            ty = origin + iy
            best_b = None
            for bx in boxes:
                brute_tests += 1
                t = inter_mp(mv.mp.mpf(0), mv.mp.mpf(0), mv.mp.mpf(0), tx, ty, mv.mp.mpf(10), bx)
                if t is not None and (best_b is None or t < best_b):
                    best_b = t
            counter = [0]
            best_v = test_node(root, tx, ty, mv.mp.mpf(10) ** 9, counter)
            bvh_tests += counter[0]
            best_v_none = best_v >= mv.mp.mpf(10) ** 9
            if (best_b is None) != best_v_none:
                raise mv.VerificationError("acerto BVH difere da forca bruta")
            if best_b is not None:
                if best_b != best_v:
                    raise mv.VerificationError("distancia BVH difere bit a bit da forca bruta")
                hits += 1
                vals.append(best_b)
    return root, brute_tests, bvh_tests, hits, vals


def main():
    log = mv.EvidenceLog("B-0047:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0047_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0047:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0047:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0047_sw_raytrace.ax", "b0047_sw_raytrace")
        if EXPECTED_BITS not in lines or EXPECTED_MODEL not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != "B0047-MECANISMO-OK":
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = lines[0].split()
        if toks[1:] != EXPECTED_BITS.split()[1:]:
            raise mv.VerificationError(f"pinned BITS mismatch: {toks!r}")
        mec_toks = lines2[0].split()
        if mec_toks[1:] != EXPECTED_MEC.split()[1:]:
            raise mv.VerificationError(f"pinned MECANISMO mismatch: {mec_toks!r}")
        with mv.mp.workdps(100):
            root1, brute1, bvh1, hits1, vals1 = geometry_ref(256, 16, 32, 15)
            root2, brute2, bvh2, hits2, vals2 = geometry_ref(64, 8, 16, 7)
            soma1 = mv.mp.fsum(vals1)
            media1 = soma1 / hits1
            soma2 = mv.mp.fsum(vals2)
            refs = {
                "speedup": mv.mp.mpf(brute1) / bvh1,
                "soma_t": soma1,
                "media_t": media1,
            }
            refs_mec = {
                "speedup_mec": mv.mp.mpf(brute2) / bvh2,
                "soma_mec": soma2,
            }
            rel = {}
            for name, ref in refs.items():
                idx = list(refs).index(name) + 1
                val = mv.mp.mpf(b2f(int(toks[idx])))
                err = abs(val - ref) / abs(ref)
                if err > mv.mp.mpf("1e-15"):
                    raise mv.VerificationError(f"{name} rel err {mv.mp.nstr(err, 6)}")
                rel[name] = mv.mp.nstr(err, 8)
            for j, name in enumerate(("speedup_mec", "soma_mec"), start=1):
                val = mv.mp.mpf(b2f(int(mec_toks[j])))
                ref = refs_mec[name]
                err = abs(val - ref) / abs(ref)
                if err > mv.mp.mpf("1e-15"):
                    raise mv.VerificationError(f"{name} rel err {mv.mp.nstr(err, 6)}")
                rel[name] = mv.mp.nstr(err, 8)
            table = {
                "classification": "A",
                "scenario": "Ray tracing software deterministico: 256 caixas AABB, 1024 raios 32x32; forca bruta vs BVH 32 folhas/63 nos com poda",
                "baseline": {"aabb_tests": 262144, "hits": 732, "valid": False},
                "axia": {"aabb_tests": 32242, "bvh_nodes": 63, "root_index": 62, "hits": 732,
                         "speedup": "8.130512995471745x", "soma_t_kahan": "819.5283104509207",
                         "media_t": "1.119574194605083", "same_image_bits": True,
                         "mechanism_tests": "16384 -> 4006", "mechanism_hits": 138, "valid": True,
                         "axia_f64_bits": {k: int(toks[i + 1]) for i, k in enumerate(refs)},
                         "axia_f64_rel_errors": rel,
                         "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest()},
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: 262144 -> 32242 testes de AABB (8.13x), 732 hits identicos, soma Kahan 819.5283", "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execuções idênticas por binário", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
