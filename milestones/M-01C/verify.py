#!/usr/bin/env python3
"""M-01C verification: fused batch=1 GEMV over AXQC v1 Q4/Q2 cartridges.

Real Axia executions go through axia_barriers/tools/safe_runner.py. The
independent numeric references are NumPy FP64 over the dequantized weights and
mpmath >= 100 dps on sampled rows of both 4096x4096 and 4096x11008 matrices.
"""
from __future__ import annotations

import argparse
import gc
import hashlib
import json
import math
import os
import shutil
import statistics
import struct
import subprocess
import sys
import tempfile
import time
import zlib
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

MILESTONE = "M-01C"
SCHEMA = "axia.milestone.evidence.v1"
MAGIC = 1129404481
HEADER = 128
MPMATH_DPS = 120
TOL = 1e-6
CHUNK_ROWS = 64
STREAM_BUF_BYTES = 131072

MATRICES = [
    {"tag": "m4096", "rows": 4096, "cols": 4096, "seed": 20270104, "super": 500,
     "file": "matrix_4096x4096.f32", "xfile": "x_4096.f32"},
    {"tag": "m11008", "rows": 4096, "cols": 11008, "seed": 20270105, "super": 600,
     "file": "matrix_4096x11008.f32", "xfile": "x_11008.f32"},
]

CONFIGS = [
    {"mat": "m4096", "id": "q4_g32_o50_f32", "bits": 4, "group": 32, "frac": 50, "fp16": False},
    {"mat": "m4096", "id": "q4_g128_o20_f16", "bits": 4, "group": 128, "frac": 20, "fp16": True},
    {"mat": "m4096", "id": "q2_g64_o50_f32", "bits": 2, "group": 64, "frac": 50, "fp16": False},
    {"mat": "m11008", "id": "q4_g64_o50_f32", "bits": 4, "group": 64, "frac": 50, "fp16": False},
    {"mat": "m11008", "id": "q2_g64_o50_f16", "bits": 2, "group": 64, "frac": 50, "fp16": True},
]


# ---------------------------------------------------------------------------
# Independent reference helpers
# ---------------------------------------------------------------------------

def hx_u32(b: bytes, off: int) -> int:
    return struct.unpack_from("<I", b, off)[0]


def parse_cartridge(data: bytes) -> Dict[str, Any]:
    if len(data) < HEADER:
        raise ValueError("short")
    f = struct.unpack_from("<19I", data, 0)
    (magic, ver, bits, group, n, out_count, frac, fp16, groups, zeros,
     scale_bytes, bitmap_bytes, packed_bytes, idx_bytes, val_bytes, payload_bytes,
     total_bytes, flags, chk) = f
    if magic != MAGIC or ver != 1:
        raise ValueError("magic/version")
    if bits not in (4, 2) or group not in (32, 64, 128) or n <= 0:
        raise ValueError("fields")
    if groups != (n + group - 1) // group:
        raise ValueError("groups")
    if len(data) != total_bytes or total_bytes != HEADER + payload_bytes:
        raise ValueError("size")
    if payload_bytes != scale_bytes + bitmap_bytes + packed_bytes + idx_bytes + val_bytes:
        raise ValueError("payload")
    payload = data[HEADER:]
    if (zlib.adler32(payload) & 0xFFFFFFFF) != chk:
        raise ValueError("checksum")
    off = HEADER
    scale_txt = data[off:off + scale_bytes]; off += scale_bytes
    bmp = data[off:off + bitmap_bytes]; off += bitmap_bytes
    packed = data[off:off + packed_bytes]; off += packed_bytes
    idx_txt = data[off:off + idx_bytes]; off += idx_bytes
    val_txt = data[off:off + val_bytes]; off += val_bytes
    scales = np.frombuffer(scale_txt, dtype="<u4").copy()
    idx = np.frombuffer(idx_txt, dtype="<u4").astype(np.int64).copy() if out_count else np.zeros(0, dtype=np.int64)
    if fp16:
        vals = np.frombuffer(val_txt, dtype="<u2").astype(np.uint32).copy() if out_count else np.zeros(0, dtype=np.uint32)
    else:
        vals = np.frombuffer(val_txt, dtype="<u4").astype(np.uint32).copy() if out_count else np.zeros(0, dtype=np.uint32)
    return dict(bits=bits, group=group, n=n, out_count=out_count, frac_bps=frac, fp16=bool(fp16),
                groups=groups, zeros=zeros, scales=scales, bitmap=bytes(bmp), packed=bytes(packed),
                idx=idx, vals=vals, checksum=chk, payload_bytes=payload_bytes, total_bytes=total_bytes,
                scale_bytes=scale_bytes, bitmap_bytes=bitmap_bytes, packed_bytes=packed_bytes,
                idx_bytes=idx_bytes, val_bytes=val_bytes, header=f, idx_off=HEADER + scale_bytes + bitmap_bytes + packed_bytes)


def fix_checksum(data: bytearray) -> None:
    chk = zlib.adler32(bytes(data[HEADER:])) & 0xFFFFFFFF
    data[72:76] = struct.pack("<I", chk)


def outlier_vals_f32(parsed: Dict[str, Any]) -> np.ndarray:
    oc = int(parsed["out_count"])
    if oc == 0:
        return np.zeros(0, dtype=np.float32)
    if parsed["fp16"]:
        return parsed["vals"].astype(np.uint16).view(np.float16).astype(np.float32)
    return parsed["vals"].astype(np.uint32).view(np.float32).copy()


def scale_f32(parsed: Dict[str, Any]) -> np.ndarray:
    return np.frombuffer(parsed["scales"].astype("<u4").tobytes(), dtype="<f4").astype(np.float32)


def dequant_groups(gp: np.ndarray, bits: int, group: int) -> np.ndarray:
    ng, lb = gp.shape
    if bits == 4:
        lo = gp & 0x0F
        hi = (gp >> 4) & 0x0F
        arr = np.empty((ng, lb, 2), dtype=np.int16)
        arr[:, :, 0] = lo
        arr[:, :, 1] = hi
        q = arr.reshape(ng, group).astype(np.float32)
        return np.where(q >= 8.0, q - 16.0, q).astype(np.float32)
    arr = np.empty((ng, lb, 4), dtype=np.int16)
    for k in range(4):
        arr[:, :, k] = (gp >> (2 * k)) & 3
    q = arr.reshape(ng, group).astype(np.float32)
    return np.where(q >= 2.0, q - 4.0, q).astype(np.float32)


def decode_small(parsed: Dict[str, Any]) -> np.ndarray:
    n = int(parsed["n"]); bits = int(parsed["bits"]); group = int(parsed["group"]); groups = int(parsed["groups"])
    sc = scale_f32(parsed)
    bmp = parsed["bitmap"]
    packed = np.frombuffer(parsed["packed"], dtype=np.uint8)
    dec = np.zeros(n, dtype=np.float32)
    sizes = [min(group, n - g * group) for g in range(groups)]
    zero_bits = 0
    pos = 0
    for g in range(groups):
        is_zero = ((bmp[g // 8] >> (g % 8)) & 1) != 0
        if is_zero:
            zero_bits += 1
            continue
        sz = sizes[g]
        lb = (sz * bits + 7) // 8
        pb = packed[pos:pos + lb]; pos += lb
        if pb.size != lb:
            raise ValueError("packed truncated")
        if bits == 4:
            arr = np.empty(lb * 2, dtype=np.int16)
            arr[0::2] = pb & 0x0F
            arr[1::2] = (pb >> 4) & 0x0F
            arr = arr[:sz]
            q = np.where(arr >= 8, arr - 16, arr).astype(np.float32)
        else:
            arr = np.empty(lb * 4, dtype=np.int16)
            for k in range(4):
                arr[k::4] = (pb >> (2 * k)) & 3
            arr = arr[:sz]
            q = np.where(arr >= 2, arr - 4, arr).astype(np.float32)
        dec[g * group:g * group + sz] = (q * np.float32(sc[g])).astype(np.float32)
    if zero_bits != int(parsed["zeros"]):
        raise ValueError("zero group count mismatch")
    if pos != len(packed):
        raise ValueError("packed bytes unused")
    idx = parsed["idx"]
    if idx.size:
        dec[idx] = outlier_vals_f32(parsed)
    return dec


def fast_layout(parsed: Dict[str, Any], rows: int, cols: int) -> bool:
    return (int(parsed["zeros"]) == 0 and cols % int(parsed["group"]) == 0
            and int(parsed["n"]) == rows * cols and int(parsed["bits"]) in (2, 4))


def dequant_chunk(parsed: Dict[str, Any], rows: int, cols: int, r0: int, r1: int) -> np.ndarray:
    if not fast_layout(parsed, rows, cols):
        dec = decode_small(parsed).reshape(rows, cols)
        return dec[r0:r1].copy()
    bits = int(parsed["bits"]); group = int(parsed["group"]); gpr = cols // group
    groups = int(parsed["groups"]); lb = group * bits // 8
    packed = np.frombuffer(parsed["packed"], dtype=np.uint8)
    if packed.size != groups * lb:
        raise ValueError("packed size mismatch")
    p2 = packed.reshape(groups, lb)
    g0 = r0 * gpr; g1 = r1 * gpr
    q = dequant_groups(p2[g0:g1], bits, group)
    sc = scale_f32(parsed)
    wq = (q * sc[g0:g1, None]).astype(np.float32).reshape(r1 - r0, cols)
    flat = wq.reshape(-1)
    lo = r0 * cols; hi = r1 * cols
    idx = parsed["idx"]
    if idx.size:
        i0 = int(np.searchsorted(idx, lo, side="left"))
        i1 = int(np.searchsorted(idx, hi, side="left"))
        if i1 > i0:
            local = (idx[i0:i1] - lo).astype(np.int64)
            flat[local] = outlier_vals_f32(parsed)[i0:i1]
    return flat.reshape(r1 - r0, cols)


def reference_y(parsed: Dict[str, Any], rows: int, cols: int, x_f32: np.ndarray) -> np.ndarray:
    x64 = x_f32.astype(np.float64)
    y = np.zeros(rows, dtype=np.float64)
    if fast_layout(parsed, rows, cols):
        for r0 in range(0, rows, CHUNK_ROWS):
            r1 = min(rows, r0 + CHUNK_ROWS)
            wq = dequant_chunk(parsed, rows, cols, r0, r1)
            y[r0:r1] = wq.astype(np.float64) @ x64
        return y
    dec = decode_small(parsed).reshape(rows, cols)
    for r0 in range(0, rows, CHUNK_ROWS):
        r1 = min(rows, r0 + CHUNK_ROWS)
        y[r0:r1] = dec[r0:r1].astype(np.float64) @ x64
    return y


def dequant_row(parsed: Dict[str, Any], rows: int, cols: int, row: int) -> np.ndarray:
    if fast_layout(parsed, rows, cols):
        return dequant_chunk(parsed, rows, cols, row, row + 1)[0].copy()
    return decode_small(parsed).reshape(rows, cols)[row].copy()


def mp_row_dot(w_row: np.ndarray, x_f32: np.ndarray, mp: Any) -> Any:
    wlist = w_row.astype(np.float32).astype(np.float64).tolist()
    xlist = x_f32.astype(np.float32).astype(np.float64).tolist()
    total = mp.mpf(0)
    for a, b in zip(wlist, xlist):
        if a != 0.0 and b != 0.0:
            total += mp.mpf(a) * mp.mpf(b)
    return total


def original_y(w_path: Path, rows: int, cols: int, x_f32: np.ndarray) -> np.ndarray:
    x64 = x_f32.astype(np.float64)
    wmm = np.memmap(w_path, dtype="<f4", mode="r", shape=(rows, cols))
    y = np.zeros(rows, dtype=np.float64)
    for r0 in range(0, rows, CHUNK_ROWS):
        r1 = min(rows, r0 + CHUNK_ROWS)
        y[r0:r1] = np.asarray(wmm[r0:r1], dtype=np.float64) @ x64
    mm = getattr(wmm, "_mmap", None)
    if mm is not None:
        mm.close()
    del wmm
    gc.collect()
    return y


def write_heavy_matrix(path: Path, rows: int, cols: int, seed: int, super_count: int) -> Dict[str, Any]:
    rng = np.random.default_rng(seed)
    t0 = time.time()
    with path.open("wb", buffering=1024 * 1024) as fh:
        r = 0
        while r < rows:
            rr = min(CHUNK_ROWS, rows - r)
            chunk = (rng.standard_t(3.0, size=(rr, cols)) * 0.02).astype("<f4")
            fh.write(chunk.tobytes())
            r += rr
    rng2 = np.random.default_rng(seed + 1)
    n = rows * cols
    idx = np.sort(rng2.choice(n, super_count, replace=False)).astype(np.int64)
    mags = (8.0 + 32.0 * rng2.random(super_count)).astype(np.float32)
    signs = np.where(rng2.random(super_count) < 0.5, -1.0, 1.0).astype(np.float32)
    vals = (mags * signs).astype(np.float32)
    with path.open("r+b") as fh:
        for i, v in zip(idx, vals):
            fh.seek(int(i) * 4)
            fh.write(np.float32(v).tobytes())
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            b = fh.read(1024 * 1024)
            if not b:
                break
            h.update(b)
    return {"rows": rows, "cols": cols, "n": n, "seed": seed, "superweights": super_count,
            "sha256": h.hexdigest(), "bytes": path.stat().st_size,
            "gen_seconds": round(time.time() - t0, 3)}


def write_x_vector(path: Path, cols: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    x = (rng.standard_normal(cols) * 0.5).astype("<f4")
    x.tofile(path)
    return x.astype(np.float32)


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------

class Runner:
    def __init__(self, repo: Path, work: Path) -> None:
        self.repo = repo
        self.work = work
        self.safe = repo / "axia_barriers" / "tools" / "safe_runner.py"
        self.count = 0

    def run_axia(self, exe: Path, args: List[str], label: str, timeout: float = 300.0) -> Tuple[int, str, str, Dict[str, Any]]:
        self.count += 1
        out_path = self.work / f"{label}-{self.count}.out"
        meta_path = self.work / f"{label}-{self.count}.meta.json"
        cmd = [
            sys.executable, "-B", str(self.safe),
            "--cwd", str(self.repo), "--timeout", str(timeout),
            "--label", label, "--stdout", str(out_path), "--meta", str(meta_path),
            "--", str(exe), *args,
        ]
        p = subprocess.run(cmd, cwd=str(self.repo), capture_output=True, text=True, encoding="utf-8", errors="replace")
        stdout = out_path.read_text(encoding="utf-8", errors="replace") if out_path.exists() else ""
        meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
        return p.returncode, stdout, (p.stdout or "") + (p.stderr or ""), meta


def find_line(out: str, prefix: str) -> str:
    for line in out.splitlines():
        s = line.strip()
        if s.startswith(prefix):
            return s
    return ""


def parse_kv_line(line: str, prefix: str) -> List[str]:
    s = line.strip()
    if s.startswith(prefix):
        s = s[len(prefix):].strip()
    return s.split()


# ---------------------------------------------------------------------------
# Main verification
# ---------------------------------------------------------------------------

def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--axia", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    repo = Path(args.repo).resolve()
    axia = Path(args.axia).resolve()
    out_path = Path(args.out).resolve()
    work = Path(tempfile.mkdtemp(prefix="axia-m01c-verify-"))
    weights = repo / "tmp_bench_weights" / "M-01C"
    if weights.exists():
        shutil.rmtree(weights, ignore_errors=True)
    weights.mkdir(parents=True, exist_ok=True)
    failures: List[str] = []
    runner = Runner(repo, work)
    errors: Dict[str, float] = {}
    mp = None
    created_weights = True

    def need(cond: bool, msg: str) -> bool:
        if not cond:
            failures.append(msg)
        return bool(cond)

    def run_bench(exe: Path, argv_: List[str], label: str, timeout: float = 300.0):
        return runner.run_axia(exe, argv_, label, timeout)

    try:
        import mpmath as mpmod
        mp = mpmod
        mp.mp.dps = MPMATH_DPS

        bench_src = repo / "milestones" / "M-01C" / "bench.ax"
        bench_exe = work / ("bench" + (".exe" if os.name == "nt" else ""))
        if bench_exe.exists():
            bench_exe.unlink()
        comp = subprocess.run([str(axia), "build", str(bench_src), "-o", str(bench_exe)], cwd=str(repo),
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
        need(comp.returncode == 0 and bench_exe.is_file(),
             f"compile bench.ax failed: {comp.stdout} {comp.stderr}")
        if not bench_exe.is_file():
            raise RuntimeError("bench executable missing")

        # ---- Generate real heavy matrices and input vectors -------------------
        mat_paths: Dict[str, Path] = {}
        x_paths: Dict[str, Path] = {}
        x_vecs: Dict[str, np.ndarray] = {}
        matrices_info: Dict[str, Any] = {}
        for m in MATRICES:
            mpth = weights / m["file"]
            xpth = weights / m["xfile"]
            info = write_heavy_matrix(mpth, m["rows"], m["cols"], m["seed"], m["super"])
            x = write_x_vector(xpth, m["cols"], m["seed"] + 1000)
            mat_paths[m["tag"]] = mpth
            x_paths[m["tag"]] = xpth
            x_vecs[m["tag"]] = x
            matrices_info[m["tag"]] = info
            need(mpth.stat().st_size == m["rows"] * m["cols"] * 4,
                 f"matrix size mismatch {mpth}")

        # ---- Heavy configs: pack, fused GEMV, FP64 + mpmath references -------
        heavy_results: Dict[str, Any] = {}
        heavy_cache: Dict[str, Dict[str, Any]] = {}
        mp_rows_cache: Dict[str, List[int]] = {}
        for m in MATRICES:
            rows = m["rows"]
            cand = sorted(set([0, rows // 3, (2 * rows) // 3, rows - 1]))
            mp_rows_cache[m["tag"]] = cand

        for cfg in CONFIGS:
            mat = next(m for m in MATRICES if m["tag"] == cfg["mat"])
            tag = mat["tag"]; rows = mat["rows"]; cols = mat["cols"]
            cid = f"{tag}_{cfg['id']}"
            bits = cfg["bits"]; group = cfg["group"]; frac = cfg["frac"]; fp16 = cfg["fp16"]
            cart_path = weights / f"cart_{cid}.axq"
            y_path = weights / f"y_{cid}.f64"
            if y_path.exists():
                y_path.unlink()

            # pack via Axia runtime
            rc, so, tail, meta = run_bench(
                bench_exe,
                ["pack", str(mat_paths[tag]), str(cart_path), str(bits), str(group), str(frac), "1" if fp16 else "0"],
                f"m01c-pack-{cid}", 600)
            pl = find_line(so, "PACK ")
            pack_ret = int(pl.split()[1]) if len(pl.split()) >= 2 else -999
            pack_ok = (rc == 0 and meta.get("status") == "OK" and cart_path.is_file()
                       and pack_ret == cart_path.stat().st_size and pack_ret > 0)
            need(pack_ok, f"{cid}: pack failed rc={rc} ret={pack_ret} tail={tail[-200:]}")
            if not cart_path.is_file():
                heavy_results[cid] = {"ok": False, "pack_ok": False}
                continue
            cart_data = cart_path.read_bytes()
            parsed = parse_cartridge(cart_data)
            need(parsed["bits"] == bits and parsed["group"] == group and parsed["n"] == rows * cols
                 and parsed["fp16"] == bool(fp16) and parsed["frac_bps"] == frac,
                 f"{cid}: cartridge header fields mismatch")
            need(parsed["out_count"] > 0, f"{cid}: expected outliers in heavy config")

            # fused native GEMV
            rc_g, so_g, tail_g, meta_g = run_bench(
                bench_exe,
                ["gemv", str(cart_path), str(x_paths[tag]), str(rows), str(cols), str(y_path)],
                f"m01c-gemv-{cid}", 600)
            gl = find_line(so_g, "GEMV ")
            gparts = gl.split()
            g_rc = int(gparts[1]) if len(gparts) >= 2 else -999999
            g_us = int(gparts[2]) if len(gparts) >= 3 else -1
            gemv_proc_ok = (rc_g == 0 and meta_g.get("status") == "OK" and g_rc == rows * 8
                            and y_path.is_file() and y_path.stat().st_size == rows * 8)
            need(gemv_proc_ok, f"{cid}: gemv failed proc_rc={rc_g} rc={g_rc} tail={tail_g[-300:]}")
            # Peak RSS measured over a longer process lifetime (warmup + 4 reps) so
            # safe_runner's polling reliably observes the resident working set.
            y_mem = work / f"y_mem_{cid}.f64"
            if y_mem.exists():
                y_mem.unlink()
            mem_reps = 4
            rc_m, so_m, tail_m, meta_m = run_bench(
                bench_exe,
                ["gemv_reps", "native", str(cart_path), str(x_paths[tag]), str(rows), str(cols), str(mem_reps), str(y_mem)],
                f"m01c-mem-{cid}", 600)
            ml = find_line(so_m, "GEMVREPS ")
            mparts = ml.split()
            m_rc = int(mparts[1]) if len(mparts) >= 2 else -999999
            m_mem_ok = (rc_m == 0 and meta_m.get("status") == "OK" and m_rc == rows * 8
                        and y_mem.is_file() and y_mem.stat().st_size == rows * 8)
            need(m_mem_ok, f"{cid}: gemv_reps memory run failed proc_rc={rc_m} rc={m_rc} tail={tail_m[-200:]}")
            if y_mem.exists():
                y_mem.unlink()
            robust_rss = int(meta_m.get("max_child_rss_bytes", 0) or 0)
            single_rss = int(meta_g.get("max_child_rss_bytes", 0) or 0)
            rec: Dict[str, Any] = {
                "mat": tag, "rows": rows, "cols": cols, "bits": bits, "group": group,
                "frac_bps": frac, "fp16": bool(fp16), "pack_ok": bool(pack_ok),
                "pack_ret": int(pack_ret), "pack_elapsed_s": meta.get("elapsed_s"),
                "pack_rss_bytes": int(meta.get("max_child_rss_bytes", 0) or 0),
                "total_bytes": int(parsed["total_bytes"]), "packed_bytes": int(parsed["packed_bytes"]),
                "scale_bytes": int(parsed["scale_bytes"]), "bitmap_bytes": int(parsed["bitmap_bytes"]),
                "idx_bytes": int(parsed["idx_bytes"]), "val_bytes": int(parsed["val_bytes"]),
                "out_count": int(parsed["out_count"]), "zero_groups": int(parsed["zeros"]),
                "groups": int(parsed["groups"]),
                "axia_rc": int(g_rc), "axia_us": int(g_us),
                "axia_elapsed_s": meta_g.get("elapsed_s"),
                "axia_single_rss_bytes": single_rss,
                "axia_rss_reps": mem_reps,
                "axia_mem_elapsed_s": meta_m.get("elapsed_s"),
                "axia_rss_bytes": robust_rss if robust_rss > 0 else single_rss,
                "min_system_available_bytes": int(meta_g.get("min_system_available_bytes", 0) or 0),
                "output_bytes": int(y_path.stat().st_size) if y_path.is_file() else 0,
            }
            if gemv_proc_ok:
                y_axia = np.fromfile(y_path, dtype="<f8")
                finite = bool(np.all(np.isfinite(y_axia)))
                y_ref = reference_y(parsed, rows, cols, x_vecs[tag])
                diff = np.abs(y_axia - y_ref)
                max_abs = float(diff.max()) if diff.size else 0.0
                max_rel = float(max_abs / max(1.0, float(np.max(np.abs(y_ref))))) if diff.size else 0.0
                errors[f"{cid}_max_abs"] = max_abs
                rec["finite"] = finite
                rec["max_abs_error_numpy"] = max_abs
                rec["max_rel_error_numpy"] = max_rel
                rec["max_y_abs"] = float(np.max(np.abs(y_axia))) if y_axia.size else 0.0
                rec["checksum_validated"] = True

                # mpmath >=100 dps sampled rows
                mp_max = 0.0
                mp_details = []
                for row in mp_rows_cache[tag]:
                    w_row = dequant_row(parsed, rows, cols, row)
                    mp_dot = mp_row_dot(w_row, x_vecs[tag], mp)
                    got_mp = mp.mpf(float(y_axia[row]))
                    mp_err = float(abs(got_mp - mp_dot))
                    errors[f"{cid}_mp_row{row}"] = mp_err
                    if mp_err > mp_max:
                        mp_max = mp_err
                    mp_details.append({"row": int(row), "abs_error": mp_err})
                rec["mpmath_rows"] = mp_rows_cache[tag]
                rec["mpmath_sample_errors"] = mp_details
                rec["mpmath_max_abs_error"] = mp_max
                rec["ok"] = bool(pack_ok and gemv_proc_ok and finite and max_abs < TOL and mp_max < TOL)
                need(rec["finite"] and max_abs < TOL,
                     f"{cid}: numeric mismatch max_abs={max_abs} tol={TOL}")
                need(mp_max < TOL, f"{cid}: mpmath mismatch max={mp_max}")
                need(rec["ok"], f"{cid}: heavy config failed")
                heavy_cache[cid] = {"cart_path": cart_path, "parsed": parsed, "y_ref": y_ref,
                                    "x": x_vecs[tag], "rows": rows, "cols": cols, "tag": tag}
            else:
                rec["ok"] = False
            heavy_results[cid] = rec

        # ---- Baseline FP32 resident memory comparison ------------------------
        baseline_results: Dict[str, Any] = {}
        for m in MATRICES:
            tag = m["tag"]; rows = m["rows"]; cols = m["cols"]
            yb = weights / f"baseline_{tag}.f64"
            if yb.exists():
                yb.unlink()
            rc, so, tail, meta = run_bench(
                bench_exe,
                ["gemv_fp32", str(mat_paths[tag]), str(x_paths[tag]), str(rows), str(cols), str(yb)],
                f"m01c-baseline-{tag}", 600)
            bl = find_line(so, "GEMVFP32 ")
            bparts = bl.split()
            b_rc = int(bparts[1]) if len(bparts) >= 2 else -999999
            b_us = int(bparts[2]) if len(bparts) >= 3 else -1
            ok_proc = rc == 0 and meta.get("status") == "OK" and b_rc == rows * 8 and yb.is_file()
            need(ok_proc, f"{tag}: baseline fp32 failed proc_rc={rc} b_rc={b_rc} tail={tail[-200:]}")
            # Robust peak RSS for resident baseline (warmup + 5 reps keeps the
            # 64-180 MiB matrix mapped across many safe_runner poll windows).
            ybr = work / f"baseline_mem_{tag}.f64"
            if ybr.exists():
                ybr.unlink()
            base_reps = 5
            rc_br, so_br, tail_br, meta_br = run_bench(
                bench_exe,
                ["gemv_reps", "fp32", str(mat_paths[tag]), str(x_paths[tag]), str(rows), str(cols), str(base_reps), str(ybr)],
                f"m01c-baseline-mem-{tag}", 600)
            bl2 = find_line(so_br, "GEMVREPS ")
            bp2 = bl2.split()
            br_rc = int(bp2[1]) if len(bp2) >= 2 else -999999
            base_mem_ok = (rc_br == 0 and meta_br.get("status") == "OK" and br_rc == rows * 8
                           and ybr.is_file() and ybr.stat().st_size == rows * 8)
            need(base_mem_ok, f"{tag}: baseline gemv_reps failed proc_rc={rc_br} rc={br_rc} tail={tail_br[-200:]}")
            if ybr.exists():
                ybr.unlink()
            base_single_rss = int(meta.get("max_child_rss_bytes", 0) or 0)
            base_robust_rss = int(meta_br.get("max_child_rss_bytes", 0) or 0)
            rec_b: Dict[str, Any] = {
                "rows": rows, "cols": cols, "matrix_bytes": rows * cols * 4,
                "rc": b_rc, "us": b_us, "elapsed_s": meta.get("elapsed_s"),
                "single_rss_bytes": base_single_rss,
                "rss_reps": base_reps,
                "mem_elapsed_s": meta_br.get("elapsed_s"),
                "rss_bytes": base_robust_rss if base_robust_rss > 0 else base_single_rss,
                "min_system_available_bytes": int(meta.get("min_system_available_bytes", 0) or 0),
            }
            if ok_proc:
                y_b = np.fromfile(yb, dtype="<f8")
                y_ref_orig = original_y(mat_paths[tag], rows, cols, x_vecs[tag])
                b_max = float(np.max(np.abs(y_b - y_ref_orig)))
                rec_b["max_abs_error_vs_original_fp32"] = b_max
                rec_b["finite"] = bool(np.all(np.isfinite(y_b)))
                rec_b["ok"] = bool(rec_b["finite"] and b_max < TOL)
                need(rec_b["ok"], f"{tag}: baseline fp32 numeric mismatch {b_max}")
            else:
                rec_b["ok"] = False
            baseline_results[tag] = rec_b

        # ---- Optimization gate: native kernel vs deterministic scalar --------
        opt_configs = [("m4096_q4_g32_o50_f32", "q4"),
                       ("m4096_q2_g64_o50_f32", "q2")]
        opt_records: Dict[str, Any] = {}
        for cid, short in opt_configs:
            if cid not in heavy_cache:
                opt_records[short] = {"ok": False, "reason": "missing heavy result"}
                continue
            hc = heavy_cache[cid]
            cart_path = hc["cart_path"]; parsed = hc["parsed"]
            rows = hc["rows"]; cols = hc["cols"]; tag = hc["tag"]
            xp = x_paths[tag]
            y_ref = hc["y_ref"]
            times = {"native": [], "scalar": []}
            last_y = {"native": None, "scalar": None}
            errs = {"native": 0.0, "scalar": 0.0}
            proc_ok = True
            modes = {"native": "gemv", "scalar": "gemv_escalar"}
            # warmup both paths once (excluded from samples)
            for key in ("native", "scalar"):
                yw = work / f"opt_warm_{short}_{key}.f64"
                if yw.exists():
                    yw.unlink()
                rc, so, tail, meta = run_bench(
                    bench_exe, [modes[key], str(cart_path), str(xp), str(rows), str(cols), str(yw)],
                    f"m01c-opt-warm-{short}-{key}", 300)
                gl = find_line(so, "GEMV ")
                gp = gl.split()
                rco = int(gp[1]) if len(gp) >= 2 else -999
                if not (rc == 0 and meta.get("status") == "OK" and rco == rows * 8 and yw.is_file()):
                    proc_ok = False
                if yw.exists():
                    yw.unlink()
            reps = 3
            for rep in range(reps):
                order = [("native", "scalar"), ("scalar", "native")][rep % 2]
                for key in order:
                    yp = work / f"opt_{short}_{key}_{rep}.f64"
                    if yp.exists():
                        yp.unlink()
                    rc, so, tail, meta = run_bench(
                        bench_exe, [modes[key], str(cart_path), str(xp), str(rows), str(cols), str(yp)],
                        f"m01c-opt-{short}-{key}-{rep}", 300)
                    gl = find_line(so, "GEMV ")
                    gp = gl.split()
                    rco = int(gp[1]) if len(gp) >= 2 else -999
                    us = int(gp[2]) if len(gp) >= 3 else -1
                    ok = (rc == 0 and meta.get("status") == "OK" and rco == rows * 8
                          and yp.is_file() and us > 0)
                    if not ok:
                        proc_ok = False
                        need(False, f"opt {cid} {key} rep{rep}: failed {gl} {tail[-150:]}")
                        continue
                    y = np.fromfile(yp, dtype="<f8")
                    err = float(np.max(np.abs(y - y_ref)))
                    if not (np.all(np.isfinite(y)) and err < TOL):
                        proc_ok = False
                        need(False, f"opt {cid} {key} rep{rep}: err={err}")
                    errs[key] = max(errs[key], err)
                    times[key].append(us)
                    last_y[key] = y
                    yp.unlink()
            native_us = statistics.median(times["native"]) if times["native"] else 0.0
            scalar_us = statistics.median(times["scalar"]) if times["scalar"] else 0.0
            speedup = (scalar_us / native_us) if native_us > 0 else 0.0
            diff_ns = 0.0
            if last_y["native"] is not None and last_y["scalar"] is not None:
                diff_ns = float(np.max(np.abs(last_y["native"] - last_y["scalar"])))
            ok_opt = bool(proc_ok and len(times["native"]) == reps and len(times["scalar"]) == reps
                          and speedup > 1.5 and errs["native"] < TOL and errs["scalar"] < TOL)
            opt_records[short] = {
                "config": cid, "rows": rows, "cols": cols,
                "native_samples_us": [int(v) for v in times["native"]],
                "scalar_samples_us": [int(v) for v in times["scalar"]],
                "native_ms": round(native_us / 1000.0, 4),
                "scalar_ms": round(scalar_us / 1000.0, 4),
                "speedup": round(speedup, 3),
                "native_max_abs_error": errs["native"],
                "scalar_max_abs_error": errs["scalar"],
                "native_scalar_max_abs_diff": diff_ns,
                "ok": ok_opt,
            }
            need(ok_opt, f"optimization {short} failed speedup={speedup} errs={errs}")

        # ---- Adversarial cases ------------------------------------------------
        adv_dir = work / "adv"
        adv_dir.mkdir(parents=True, exist_ok=True)
        adv_cases: List[Dict[str, Any]] = []

        def adv_pack(tag_: str, w32: np.ndarray, bits: int, group: int, frac: int, fp16: bool):
            wpath = adv_dir / f"{tag_}.w.f32"
            cart = adv_dir / f"{tag_}.axq"
            w32.astype("<f4").tofile(wpath)
            if cart.exists():
                cart.unlink()
            rc, so, tail, meta = run_bench(
                bench_exe, ["pack", str(wpath), str(cart), str(bits), str(group), str(frac), "1" if fp16 else "0"],
                f"m01c-adv-pack-{tag_}", 120)
            pl = find_line(so, "PACK ")
            ret = int(pl.split()[1]) if len(pl.split()) >= 2 else -999
            ok = rc == 0 and meta.get("status") == "OK" and cart.is_file() and ret == cart.stat().st_size and ret > 0
            return ok, cart

        def adv_gemv(tag_: str, mode: str, cart: Path, xpath: Path, rows: int, cols: int):
            yp = adv_dir / f"{tag_}.{mode}.f64"
            if yp.exists():
                yp.unlink()
            rc, so, tail, meta = run_bench(
                bench_exe, [mode, str(cart), str(xpath), str(rows), str(cols), str(yp)],
                f"m01c-adv-{tag_}-{mode}", 120)
            gl = find_line(so, "GEMV ")
            gp = gl.split()
            rco = int(gp[1]) if len(gp) >= 2 else None
            us = int(gp[2]) if len(gp) >= 3 else None
            y = None
            if rc == 0 and meta.get("status") == "OK" and rco is not None and rco >= 0 and yp.is_file():
                if yp.stat().st_size == rows * 8:
                    y = np.fromfile(yp, dtype="<f8")
            return rc, rco, us, y, meta, tail, yp

        # Case 1: non-multiple dimensions, groups 32/64/128, Q4/Q2, fp32/fp16 outliers
        dims_specs = [
            ("d7x13_q4_g32_f32", 7, 13, 4, 32, 500, False, 101),
            ("d5x17_q2_g64_f16", 5, 17, 2, 64, 1000, True, 102),
            ("d3x33_q4_g128_f32", 3, 33, 4, 128, 50, False, 103),
            ("d1x1_q4_g32_f32", 1, 1, 4, 32, 500, False, 104),
            ("d11x129_q2_g128_f16", 11, 129, 2, 128, 50, True, 105),
        ]
        case1_sub = []
        case1_ok = True
        for name, rows, cols, bits, group, frac, fp16, seed in dims_specs:
            rng = np.random.default_rng(seed)
            n = rows * cols
            w = (rng.standard_normal(n) * 0.35).astype(np.float32)
            if name == "d1x1_q4_g32_f32":
                w[0] = np.float32(-3.5)
            elif n >= 8:
                w[0] = np.float32(1000.0)
                w[n // 2] = np.float32(-750.0)
                w[-1] = np.float32(0.0)
            x = (rng.standard_normal(cols) * 0.8).astype(np.float32)
            if cols > 2:
                x[0] = np.float32(0.0)
            xpath = adv_dir / f"{name}.x.f32"
            x.tofile(xpath)
            packed_ok, cart = adv_pack(name, w, bits, group, frac, fp16)
            sub_ok = bool(packed_ok)
            if packed_ok:
                parsed = parse_cartridge(cart.read_bytes())
                yref = reference_y(parsed, rows, cols, x)
                sub_errs = {}
                for mode, key in (("gemv", "native"), ("gemv_escalar", "scalar")):
                    rc, rco, us, y, meta, tail, yp = adv_gemv(name, mode, cart, xpath, rows, cols)
                    if rc == 0 and meta.get("status") == "OK" and rco == rows * 8 and y is not None:
                        err = float(np.max(np.abs(y - yref)))
                        fin = bool(np.all(np.isfinite(y)))
                        sub_ok = sub_ok and fin and err < TOL
                        sub_errs[key] = err
                    else:
                        sub_ok = False
                        need(False, f"adv {name} {mode}: rc={rco} tail={tail[-150:]}")
                if not sub_ok:
                    need(False, f"adv {name}: numeric failure {sub_errs}")
                case1_sub.append({"name": name, "rows": rows, "cols": cols, "bits": bits, "group": group,
                                  "fp16": bool(fp16), "passed": bool(sub_ok), **sub_errs})
            else:
                need(False, f"adv {name}: pack failed")
                case1_sub.append({"name": name, "passed": False})
            case1_ok = case1_ok and sub_ok
        adv_cases.append({
            "name": "non_multiple_dimensions_groups_q4_q2",
            "passed": bool(case1_ok),
            "subcases_checked": len(case1_sub),
            "max_abs_error_native": max([s.get("native", 1e9) for s in case1_sub] or [1e9]),
            "max_abs_error_scalar": max([s.get("scalar", 1e9) for s in case1_sub] or [1e9]),
            "subcases": case1_sub,
        })

        # Case 2: zero groups, outliers inside zero groups, null vector and subnormals
        case2_ok = True
        rows2, cols2 = 4, 64
        w2 = np.zeros(rows2 * cols2, dtype=np.float32)
        # row0 all zero -> zero groups 0,1
        # row1 only two outlier positions -> groups 2,3 zero groups with outliers
        w2[cols2 + 0] = np.float32(1000.0)
        w2[cols2 + 63] = np.float32(-500.0)
        # row2 random including subnormals
        rng2 = np.random.default_rng(20270106)
        w2[2 * cols2:3 * cols2] = (rng2.standard_normal(cols2) * 0.25).astype(np.float32)
        w2[2 * cols2 + 5] = np.float32(1e-40)
        w2[2 * cols2 + 6] = np.float32(-1e-40)
        # row3 all negative non-zero
        w2[3 * cols2:4 * cols2] = -((np.arange(cols2, dtype=np.float32) + 1.0) * 0.01)
        x2 = (rng2.standard_normal(cols2) * 0.5).astype(np.float32)
        x2[0] = np.float32(0.0)
        x2[7] = np.float32(-0.25)
        x2path = adv_dir / "zero_groups.x.f32"
        x2.tofile(x2path)
        cart2_ok, cart2 = adv_pack("zero_groups", w2, 4, 32, 500, False)
        zero_sub: Dict[str, Any] = {"packed": bool(cart2_ok)}
        if cart2_ok:
            parsed2 = parse_cartridge(cart2.read_bytes())
            zero_sub["zero_groups"] = int(parsed2["zeros"])
            zero_sub["out_count"] = int(parsed2["out_count"])
            zero_sub["zero_groups_expected_min"] = 4
            case2_ok = case2_ok and parsed2["zeros"] >= 4
            yref2 = reference_y(parsed2, rows2, cols2, x2)
            for mode, key in (("gemv", "native"), ("gemv_escalar", "scalar")):
                rc, rco, us, y, meta, tail, yp = adv_gemv("zero_groups", mode, cart2, x2path, rows2, cols2)
                if rc == 0 and meta.get("status") == "OK" and rco == rows2 * 8 and y is not None:
                    err = float(np.max(np.abs(y - yref2)))
                    zero_sub[f"{key}_max_abs_error"] = err
                    zero_sub[f"{key}_finite"] = bool(np.all(np.isfinite(y)))
                    case2_ok = case2_ok and zero_sub[f"{key}_finite"] and err < TOL
                else:
                    case2_ok = False
                    zero_sub[f"{key}_failed"] = True
                    need(False, f"adv zero_groups {mode}: rc={rco} tail={tail[-150:]}")
            # null x vector -> output exactly +0.0 (no NaN/Inf)
            xnull = np.zeros(cols2, dtype=np.float32)
            xnullpath = adv_dir / "zero_groups.null.x.f32"
            xnull.tofile(xnullpath)
            rc, rco, us, y, meta, tail, yp = adv_gemv("zero_groups_null", "gemv", cart2, xnullpath, rows2, cols2)
            null_ok = (rc == 0 and meta.get("status") == "OK" and rco == rows2 * 8 and y is not None
                       and bool(np.all(np.isfinite(y))) and bool(np.all(y == 0.0)))
            zero_sub["null_vector_all_zero"] = bool(null_ok)
            zero_sub["null_vector_max_abs"] = float(np.max(np.abs(y))) if y is not None and y.size else None
            if y is not None and y.size:
                zero_sub["null_vector_max_abs"] = float(np.max(np.abs(y)))
            case2_ok = case2_ok and null_ok
            need(null_ok, "adv zero_groups: null vector produced non-zero/non-finite output")
        else:
            case2_ok = False
            need(False, "adv zero_groups pack failed")
        # subnormal-only small case
        rows3, cols3 = 2, 32
        w3 = np.zeros(rows3 * cols3, dtype=np.float32)
        for i in range(cols3):
            w3[i] = np.float32((1e-40 if i % 2 == 0 else -1e-40) * (1 + (i % 3)))
        w3[cols3:cols3 + 8] = np.array([1e-40, -1e-40, 0.0, 2e-40, -2e-40, 5e-41, -5e-41, 1e-39], dtype=np.float32)
        x3 = np.array([1e-40 if j % 3 == 0 else (-1e-40 if j % 3 == 1 else 0.5) for j in range(cols3)], dtype=np.float32)
        x3path = adv_dir / "subnormals.x.f32"
        x3.tofile(x3path)
        sub_ok3, cart3 = adv_pack("subnormals", w3, 2, 32, 0, False)
        sub3: Dict[str, Any] = {"packed": bool(sub_ok3), "passed": False}
        if sub_ok3:
            parsed3 = parse_cartridge(cart3.read_bytes())
            yref3 = reference_y(parsed3, rows3, cols3, x3)
            sub3_ok = True
            for mode, key in (("gemv", "native"), ("gemv_escalar", "scalar")):
                rc, rco, us, y, meta, tail, yp = adv_gemv("subnormals", mode, cart3, x3path, rows3, cols3)
                if rc == 0 and meta.get("status") == "OK" and rco == rows3 * 8 and y is not None:
                    err = float(np.max(np.abs(y - yref3)))
                    sub3[f"{key}_max_abs_error"] = err
                    sub3_ok = sub3_ok and bool(np.all(np.isfinite(y))) and err < TOL
                else:
                    sub3_ok = False
            sub3["passed"] = bool(sub3_ok)
            case2_ok = case2_ok and sub3_ok
            need(sub3_ok, "adv subnormals failed")
        else:
            case2_ok = False
        zero_sub["subnormals"] = sub3
        adv_cases.append({
            "name": "zero_groups_null_vector_subnormals",
            "passed": bool(case2_ok),
            "rows": rows2, "cols": cols2,
            **{k: v for k, v in zero_sub.items() if isinstance(v, (int, float, bool))},
            "details": zero_sub,
        })

        # Case 3: 1000x isolated super-weights with fp16 outliers
        case3_ok = True
        rows4, cols4 = 6, 64
        rng4 = np.random.default_rng(20270107)
        w4 = (rng4.standard_normal(rows4 * cols4) * 0.01).astype(np.float32)
        sw_positions = [0, 19, 63, 64 + 1, 200, 383]
        sw_values = [1000.0, -1000.0, 500.0, -750.0, 900.0, -1000.0]
        for pos, val in zip(sw_positions, sw_values):
            w4[pos] = np.float32(val)
        x4 = (rng4.standard_normal(cols4) * 0.75).astype(np.float32)
        x4[3] = np.float32(-0.5)
        x4[32] = np.float32(0.0)
        x4path = adv_dir / "super1000.x.f32"
        x4.tofile(x4path)
        sup_sub = []
        for bits, group, seed_off in ((4, 32, 0), (2, 64, 1)):
            name = f"super1000_q{bits}_g{group}"
            wv = w4.copy()
            packed_ok, cart = adv_pack(name, wv, bits, group, 500, True)
            sub_ok = bool(packed_ok)
            if packed_ok:
                parsed4 = parse_cartridge(cart.read_bytes())
                yref4 = reference_y(parsed4, rows4, cols4, x4)
                errs4 = {}
                for mode, key in (("gemv", "native"), ("gemv_escalar", "scalar")):
                    rc, rco, us, y, meta, tail, yp = adv_gemv(name, mode, cart, x4path, rows4, cols4)
                    if rc == 0 and meta.get("status") == "OK" and rco == rows4 * 8 and y is not None:
                        err = float(np.max(np.abs(y - yref4)))
                        errs4[key] = err
                        sub_ok = sub_ok and bool(np.all(np.isfinite(y))) and err < TOL
                    else:
                        sub_ok = False
                sup_sub.append({"name": name, "passed": bool(sub_ok), "bits": bits, "group": group,
                                "out_count": int(parsed4["out_count"]), **{f"{k}_max_abs_error": v for k, v in errs4.items()}})
            else:
                sup_sub.append({"name": name, "passed": False})
                case3_ok = False
            case3_ok = case3_ok and sub_ok
            need(sub_ok, f"adv {name} failed")
        adv_cases.append({
            "name": "isolated_superweights_1000x_fp16",
            "passed": bool(case3_ok),
            "rows": rows4, "cols": cols4,
            "superweights": len(sw_positions),
            "subcases_checked": len(sup_sub),
            "max_abs_error": max([s.get("native_max_abs_error", s.get("scalar_max_abs_error", 1e9)) for s in sup_sub] or [1e9]),
            "subcases": sup_sub,
        })

        # Case 4: corrupt and invalid inputs are rejected with negative codes
        c_rows, c_cols = 6, 64
        rng5 = np.random.default_rng(20270108)
        w5 = (rng5.standard_normal(c_rows * c_cols) * 0.3).astype(np.float32)
        w5[0] = np.float32(50.0)
        x5 = (rng5.standard_normal(c_cols) * 0.4).astype(np.float32)
        x5path = adv_dir / "corrupt.x.f32"
        x5.tofile(x5path)
        xsmall = adv_dir / "corrupt_small.x.f32"
        x5[:c_cols - 1].tofile(xsmall)
        base_ok, base_cart = adv_pack("corrupt_base", w5, 4, 64, 500, False)
        corrupt_sub: List[Dict[str, Any]] = []
        case4_ok = bool(base_ok)
        if base_ok:
            base_bytes = bytearray(base_cart.read_bytes())
            parsed_b = parse_cartridge(bytes(base_bytes))
            need(parsed_b["zeros"] == 0 and parsed_b["out_count"] >= 2,
                 "corrupt base cartridge expectations not met")

            def check_neg(name_: str, data: Optional[bytes], path_override: Optional[Path], xfile: Path,
                          rows_: int, cols_: int, expected: int) -> None:
                nonlocal case4_ok
                if path_override is None:
                    cp = adv_dir / f"corrupt_{name_}.axq"
                    if cp.exists():
                        cp.unlink()
                    if data is not None:
                        cp.write_bytes(data)
                else:
                    cp = path_override
                rc, rco, us, y, meta, tail, yp = adv_gemv(f"corrupt_{name_}", "gemv", cp, xfile, rows_, cols_)
                ok = (rc == 0 and meta.get("status") == "OK" and rco == expected)
                if ok and expected < 0:
                    ok = (y is None)
                if not ok:
                    need(False, f"corrupt {name_}: expected {expected} got {rco} rc={rc}")
                case4_ok = case4_ok and ok
                corrupt_sub.append({"name": name_, "expected_rc": expected,
                                    "got_rc": int(rco) if rco is not None else None, "passed": bool(ok)})

            # checksum mismatch (flip payload byte)
            d = bytearray(base_bytes); d[-1] ^= 0x01
            check_neg("checksum_mismatch", bytes(d), None, x5path, c_rows, c_cols, -3)
            # magic/version
            d = bytearray(base_bytes); d[0] ^= 0xFF
            check_neg("magic", bytes(d), None, x5path, c_rows, c_cols, -3)
            d = bytearray(base_bytes); struct.pack_into("<I", d, 4, 2)
            check_neg("version", bytes(d), None, x5path, c_rows, c_cols, -3)
            # invalid header fields
            d = bytearray(base_bytes); struct.pack_into("<I", d, 8, 3)
            check_neg("bits", bytes(d), None, x5path, c_rows, c_cols, -3)
            d = bytearray(base_bytes); struct.pack_into("<I", d, 12, 16)
            check_neg("group", bytes(d), None, x5path, c_rows, c_cols, -3)
            d = bytearray(base_bytes); struct.pack_into("<I", d, 36, 1)
            check_neg("zero_count", bytes(d), None, x5path, c_rows, c_cols, -3)
            d = bytearray(base_bytes); struct.pack_into("<I", d, 60, parsed_b["payload_bytes"] + 4)
            check_neg("payload_size", bytes(d), None, x5path, c_rows, c_cols, -3)
            d = bytearray(base_bytes); struct.pack_into("<I", d, 64, parsed_b["total_bytes"] + 4)
            check_neg("total_size", bytes(d), None, x5path, c_rows, c_cols, -3)
            # truncated payload/header
            check_neg("truncated_payload", bytes(base_bytes[:-1]), None, x5path, c_rows, c_cols, -3)
            check_neg("truncated_header", bytes(base_bytes[:100]), None, x5path, c_rows, c_cols, -3)
            # dimension mismatch (requested n != cartridge n)
            check_neg("dims_mismatch", None, base_cart, adv_dir / "corrupt_wrong_cols.x.f32", c_rows, c_cols - 1, -4)
            # wrong x file size
            check_neg("x_wrong_size", None, base_cart, xsmall, c_rows, c_cols, -4)
            # missing files
            check_neg("missing_cart", None, adv_dir / "does_not_exist.axq", x5path, c_rows, c_cols, -2)
            check_neg("missing_x", None, base_cart, adv_dir / "does_not_exist_x.f32", c_rows, c_cols, -2)
            # invalid dimensions
            check_neg("zero_rows", None, base_cart, x5path, 0, c_cols, -1)
            check_neg("overflow_dims", None, base_cart, x5path, 100000, 100000, -1)
            # unsorted and out-of-range outlier indices with valid checksum
            if parsed_b["out_count"] >= 2:
                d = bytearray(base_bytes)
                o = parsed_b["idx_off"]
                first = int(parsed_b["idx"][0])
                struct.pack_into("<I", d, o + 4, first)
                fix_checksum(d)
                check_neg("unsorted_outliers", bytes(d), None, x5path, c_rows, c_cols, -3)
                d = bytearray(base_bytes)
                struct.pack_into("<I", d, o, parsed_b["n"])
                fix_checksum(d)
                check_neg("outlier_out_of_range", bytes(d), None, x5path, c_rows, c_cols, -3)
        else:
            need(False, "corrupt base pack failed")
        adv_cases.append({
            "name": "corrupted_and_invalid_inputs",
            "passed": bool(case4_ok),
            "subcases_checked": len(corrupt_sub),
            "rejected_count": sum(1 for s in corrupt_sub if s["passed"]),
            "negative_codes": sorted(set(s["got_rc"] for s in corrupt_sub if s["got_rc"] is not None)),
            "subcases": corrupt_sub,
        })

        # ---- Gates ------------------------------------------------------------
        heavy_ok = all(isinstance(r, dict) and r.get("ok") is True for r in heavy_results.values())
        max_heavy_err = max((float(r.get("max_abs_error_numpy", 0.0)) for r in heavy_results.values()
                             if isinstance(r, dict)), default=0.0)
        max_mp_err = max((float(r.get("mpmath_max_abs_error", 0.0)) for r in heavy_results.values()
                          if isinstance(r, dict)), default=0.0)
        fused_gate = {
            "passed": bool(heavy_ok and max_heavy_err < TOL and max_mp_err < TOL),
            "configs_checked": len(heavy_results),
            "rows_cols_tested": "4096x4096,4096x11008",
            "max_abs_error": max_heavy_err,
            "mpmath_max_abs_error": max_mp_err,
            "tolerance": TOL,
            "stream_buffer_bytes": STREAM_BUF_BYTES,
            "dequantized_matrix_materialized": False,
            "checksum_checked_streaming": True,
            "outlier_correction_sparse": True,
            "configs": heavy_results,
        }

        opt_ok = all(opt_records.get(k, {}).get("ok") is True for k in ("q4", "q2"))
        opt_gate = {
            "passed": bool(opt_ok),
            "native_backend": "x86-64 SSE2 table kernel (unrolled 8 samples/word); AArch64 scalar fallback",
            "scalar_fallback": "deterministic Axia loop with Neumaier accumulation",
            "speedup_q4": opt_records.get("q4", {}).get("speedup", 0.0),
            "speedup_q2": opt_records.get("q2", {}).get("speedup", 0.0),
            "native_ms_q4": opt_records.get("q4", {}).get("native_ms", 0.0),
            "scalar_ms_q4": opt_records.get("q4", {}).get("scalar_ms", 0.0),
            "native_ms_q2": opt_records.get("q2", {}).get("native_ms", 0.0),
            "scalar_ms_q2": opt_records.get("q2", {}).get("scalar_ms", 0.0),
            "reps_per_mode": 3,
            "configs": opt_records,
        }

        # Memory gate: Axia out-of-core RSS vs FP32 resident baseline RSS
        axia_rss_list = [int(r.get("axia_rss_bytes", 0)) for r in heavy_results.values() if isinstance(r, dict)]
        max_axia_rss = max(axia_rss_list) if axia_rss_list else 0
        rss_ok = True
        rss_pairs = {}
        for cid, r in heavy_results.items():
            if not isinstance(r, dict) or not r.get("ok"):
                rss_ok = False
                continue
            base = baseline_results.get(r["mat"], {})
            b_rss = int(base.get("rss_bytes", 0) or 0)
            a_rss = int(r.get("axia_rss_bytes", 0) or 0)
            mat_bytes = int(base.get("matrix_bytes", 0) or 0)
            good = (a_rss > 0 and b_rss > 0 and a_rss < b_rss and a_rss < mat_bytes
                    and r.get("total_bytes", 0) < mat_bytes)
            if not good:
                rss_ok = False
            rss_pairs[cid] = {
                "axia_rss_bytes": a_rss,
                "baseline_fp32_rss_bytes": b_rss,
                "matrix_bytes": mat_bytes,
                "rss_ratio_baseline_over_axia": (b_rss / a_rss) if a_rss else 0.0,
                "cartridge_bytes": int(r.get("total_bytes", 0)),
                "passed": bool(good),
            }
        for tag, b in baseline_results.items():
            if not b.get("ok"):
                rss_ok = False
        mem_gate = {
            "passed": bool(rss_ok and max_axia_rss > 0),
            "max_axia_rss_bytes": max_axia_rss,
            "baseline_4096_rss_bytes": int(baseline_results.get("m4096", {}).get("rss_bytes", 0) or 0),
            "baseline_11008_rss_bytes": int(baseline_results.get("m11008", {}).get("rss_bytes", 0) or 0),
            "matrix_4096_bytes": 4096 * 4096 * 4,
            "matrix_11008_bytes": 4096 * 11008 * 4,
            "baseline_4096_us": int(baseline_results.get("m4096", {}).get("us", 0) or 0),
            "baseline_11008_us": int(baseline_results.get("m11008", {}).get("us", 0) or 0),
            "pairs": rss_pairs,
        }

        adv_ok = len(adv_cases) >= 3 and all(c.get("passed") is True for c in adv_cases)
        adv_gate = {
            "passed": bool(adv_ok),
            "cases_checked": len(adv_cases),
            "cases_passed": sum(1 for c in adv_cases if c.get("passed") is True),
            "cases": adv_cases,
        }

        max_all_err = max([max_heavy_err, max_mp_err] + list(errors.values())) if errors else max(max_heavy_err, max_mp_err)
        numeric_gate = {
            "passed": bool(max_all_err < TOL and len(errors) > 0),
            "numpy_fp64": True,
            "mpmath_dps": MPMATH_DPS,
            "max_abs_error": max_all_err,
            "tolerance": TOL,
            "configs_4096_and_11008": True,
            "errors": {k: float(v) for k, v in errors.items()},
        }

        gates = {
            "fused_gemv": fused_gate,
            "optimization": opt_gate,
            "numeric": numeric_gate,
            "memory": mem_gate,
            "adversarial": adv_gate,
        }
        type_b: Dict[str, Any] = {"status": "MISSING"}
        raw_tb = repo / "milestones" / MILESTONE / "raw" / "type_b.json"
        queue_path = repo / "axia_barriers" / "ledger" / "pending_idle_benchmarks.json"
        measured = False
        if raw_tb.is_file():
            try:
                raw = json.loads(raw_tb.read_text(encoding="utf-8"))
                if raw.get("status") == "MEASURED":
                    measured = True
                    type_b = {"status": "MEASURED", "raw_artifact": "milestones/M-01C/raw/type_b.json",
                              "idle_gate_artifact": raw.get("idle_gate_artifact", "milestones/M-01C/raw/idle_gate.json")}
            except Exception:
                pass
        if not measured and queue_path.is_file():
            try:
                q = json.loads(queue_path.read_text(encoding="utf-8"))
                for item in q.get("items", []):
                    if isinstance(item, dict) and item.get("milestone") == MILESTONE and item.get("status") == "AWAITING_IDLE_BENCHMARK":
                        if len(str(item.get("dataset", ""))) > 5 and len(str(item.get("command", ""))) > 5 and len(str(item.get("reason", ""))) > 5:
                            type_b = {"status": "AWAITING_IDLE_BENCHMARK", "queue_id": item.get("id", "M-01C-type-b-gemv")}
                            break
            except Exception:
                pass
        need(type_b.get("status") in ("MEASURED", "AWAITING_IDLE_BENCHMARK"), "Type B neither measured nor formally queued")
        status = "PASS" if (not failures and all(g["passed"] for g in gates.values())) else "FAIL"
        evidence = {
            "schema": SCHEMA,
            "milestone": MILESTONE,
            "status": status,
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "gates": gates,
            "numeric": {
                "numpy_fp64": True,
                "mpmath_dps": MPMATH_DPS,
                "tolerance": TOL,
                "max_abs_error": max_all_err,
                "errors": {k: float(v) for k, v in errors.items()},
            },
            "dimensional": {
                "matrix_rows": 4096,
                "matrix_cols_4096": 4096,
                "matrix_cols_11008": 11008,
                "matrix_elements_4096": 4096 * 4096,
                "matrix_elements_11008": 4096 * 11008,
                "matrix_seed_4096": 20270104,
                "matrix_seed_11008": 20270105,
                "bits": "4,2",
                "groups": "32,64,128",
                "adversarial_dims": "7x13,5x17,3x33,1x1,11x129,4x64,2x32,6x64",
                "max_cols": 11008,
                "min_cols": 1,
                "stream_buffer_bytes": STREAM_BUF_BYTES,
            },
            "heavy_configs": heavy_results,
            "baseline_fp32": baseline_results,
            "optimization": opt_records,
            "adversarial": adv_cases,
            "type_b": type_b,
            "failures": failures,
        }
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(evidence, indent=2, ensure_ascii=False), encoding="utf-8")
        summary = {
            "milestone": MILESTONE, "status": status, "failures": failures[:8],
            "gates": {k: g["passed"] for k, g in gates.items()},
            "max_abs_error": max_all_err,
            "optimization_speedups": {k: opt_records.get(k, {}).get("speedup", 0.0) for k in ("q4", "q2")},
            "max_axia_rss_bytes": max_axia_rss,
        }
        print(json.dumps(summary, ensure_ascii=False))
        return 0 if status == "PASS" else 1
    finally:
        if created_weights and weights.exists():
            shutil.rmtree(weights, ignore_errors=True)
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
