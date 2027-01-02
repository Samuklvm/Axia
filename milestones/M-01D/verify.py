#!/usr/bin/env python3
"""M-01D verification: out-of-core MoE scheduler over real AXQC v1 Q4/Q2 shards.

Real Axia executions go through axia_barriers/tools/safe_runner.py. Process I/O
counters come from GetProcessIoCounters over the child handle; peak RSS comes
from tight polling plus safe_runner. Independent references are NumPy FP64 over
the dequantized weights and mpmath >= 100 dps on sampled rows.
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
import textwrap
import time
import zlib
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

os.environ.setdefault("OPENBLAS_NUM_THREADS", "4")
os.environ.setdefault("OMP_NUM_THREADS", "4")
os.environ.setdefault("MKL_NUM_THREADS", "4")

import numpy as np

MILESTONE = "M-01D"
SCHEMA = "axia.milestone.evidence.v1"
MAGIC = 1129404481
HEADER = 128
MPMATH_DPS = 120
TOL = 1e-6
CHUNK_ROWS = 64

E_MAIN = 16
ROWS = 3072
COLS = 1536
K_MAIN = 4
LOTE = 6
T_ZIPF = 128
T_BURST = 16
T_SCAN = 16
T_MAIN = T_ZIPF + T_BURST + T_SCAN
ROUTE_SEED = 20270106
ZIPF_S = 1.35
EXPERT_SEED = 20270110
X_SEED = 20270200

ADV_ROWS = 67
ADV_COLS = 101
ADV_REPS = 3
ADV_LOTE = 3
ADV_ROUTES = [2, 0, 1, 0, 2, 1, 0, 2, 0, 1]
ADV_CONFIGS = [
    {"bits": 4, "group": 32, "frac": 50, "fp16": False},
    {"bits": 2, "group": 64, "frac": 50, "fp16": True},
    {"bits": 4, "group": 128, "frac": 20, "fp16": False},
]

MOE_KEYS = [
    "status", "tokens", "hits", "misses", "groups", "sync_loads",
    "prefetch_started", "prefetch_completed", "prefetch_used", "evictions",
    "bytes_experts", "bytes_x", "capacity", "max_shard_bytes", "mode", "policy",
    "out_bytes", "prefetch_pending",
]

MEASURE_CHILD_SRC = r'''
import ctypes, json, os, subprocess, sys, time
import psutil

class IO_COUNTERS(ctypes.Structure):
    _fields_ = [
        ("ReadOperationCount", ctypes.c_ulonglong),
        ("WriteOperationCount", ctypes.c_ulonglong),
        ("OtherOperationCount", ctypes.c_ulonglong),
        ("ReadTransferCount", ctypes.c_ulonglong),
        ("WriteTransferCount", ctypes.c_ulonglong),
        ("OtherTransferCount", ctypes.c_ulonglong),
    ]

def main():
    cfg = json.loads(open(sys.argv[1], "r", encoding="utf-8").read())
    swap_before = psutil.swap_memory()._asdict()
    t0 = time.perf_counter()
    flags = 0x00004000 if os.name == "nt" else 0
    with open(cfg["stdout"], "wb") as fo, open(cfg["stderr"], "wb") as fe:
        p = subprocess.Popen(cfg["cmd"], cwd=cfg["cwd"], stdout=fo, stderr=fe, creationflags=flags)
        proc = psutil.Process(p.pid)
        max_rss = 0
        max_pagefile = 0
        last_io = {}
        while p.poll() is None:
            try:
                mi = proc.memory_info()
                if mi.rss > max_rss:
                    max_rss = mi.rss
                pf = int(getattr(mi, "pagefile", 0) or 0)
                if pf > max_pagefile:
                    max_pagefile = pf
            except Exception:
                pass
            try:
                ic = proc.io_counters()
                last_io = {"read_bytes": int(ic.read_bytes), "write_bytes": int(ic.write_bytes),
                           "read_count": int(ic.read_count), "write_count": int(ic.write_count)}
            except Exception:
                pass
            time.sleep(0.002)
        rc = p.wait()
        io = {}
        if os.name == "nt":
            try:
                c = IO_COUNTERS()
                ok = ctypes.windll.kernel32.GetProcessIoCounters(ctypes.c_void_p(int(p._handle)), ctypes.byref(c))
                if ok:
                    io = {"read_bytes": int(c.ReadTransferCount), "write_bytes": int(c.WriteTransferCount),
                          "other_bytes": int(c.OtherTransferCount), "read_ops": int(c.ReadOperationCount),
                          "write_ops": int(c.WriteOperationCount), "other_ops": int(c.OtherOperationCount),
                          "source": "GetProcessIoCounters"}
            except Exception as exc:
                io = {"error": str(exc)}
        if not io:
            io = dict(last_io)
            io["source"] = "psutil_last_sample"
        swap_after = psutil.swap_memory()._asdict()
    elapsed = time.perf_counter() - t0
    out = {"rc": rc, "max_rss": int(max_rss), "max_pagefile": int(max_pagefile),
           "io": io, "elapsed": elapsed, "swap_before": swap_before, "swap_after": swap_after}
    open(cfg["result"], "w", encoding="utf-8").write(json.dumps(out))

main()
'''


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
                idx_bytes=idx_bytes, val_bytes=val_bytes, header=f,
                idx_off=HEADER + scale_bytes + bitmap_bytes + packed_bytes)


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


def reference_multi(parsed: Dict[str, Any], rows: int, cols: int, X_f32: np.ndarray) -> np.ndarray:
    """Return Y[token, row] FP64 for tokens X_f32 shape (nt, cols)."""
    X64 = X_f32.astype(np.float64)
    nt = X64.shape[0]
    Y = np.zeros((nt, rows), dtype=np.float64)
    if fast_layout(parsed, rows, cols):
        for r0 in range(0, rows, CHUNK_ROWS):
            r1 = min(rows, r0 + CHUNK_ROWS)
            wq = dequant_chunk(parsed, rows, cols, r0, r1)
            Y[:, r0:r1] = X64 @ wq.astype(np.float64).T
        return Y
    dec = decode_small(parsed).reshape(rows, cols).astype(np.float64)
    for r0 in range(0, rows, CHUNK_ROWS):
        r1 = min(rows, r0 + CHUNK_ROWS)
        Y[:, r0:r1] = X64 @ dec[r0:r1].T
    return Y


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


def write_heavy_matrix(path: Path, rows: int, cols: int, seed: int, spikes: int) -> Dict[str, Any]:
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
    idx = np.sort(rng2.choice(n, spikes, replace=False)).astype(np.int64)
    mags = (8.0 + 32.0 * rng2.random(spikes)).astype(np.float32)
    signs = np.where(rng2.random(spikes) < 0.5, -1.0, 1.0).astype(np.float32)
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
    return {"rows": rows, "cols": cols, "n": n, "seed": seed, "spikes": spikes,
            "sha256": h.hexdigest(), "bytes": path.stat().st_size,
            "gen_seconds": round(time.time() - t0, 3)}


def write_adv_matrix(path: Path, rows: int, cols: int, seed: int, zero_blocks: List[Tuple[int, int]]) -> None:
    rng = np.random.default_rng(seed)
    mat = (rng.standard_t(3.0, size=(rows, cols)) * 0.05).astype(np.float32)
    flat = mat.reshape(-1)
    for a, b in zero_blocks:
        flat[a:b] = 0.0
    idx = rng.choice(flat.size, 12, replace=False).astype(np.int64)
    vals = (rng.choice([-1.0, 1.0], size=12) * (6.0 + 20.0 * rng.random(12))).astype(np.float32)
    flat[idx] = vals
    path.write_bytes(mat.astype("<f4").tobytes())


# ---------------------------------------------------------------------------
# Execution helpers
# ---------------------------------------------------------------------------

class Runner:
    def __init__(self, repo: Path, work: Path) -> None:
        self.repo = repo
        self.work = work
        self.safe = repo / "axia_barriers" / "tools" / "safe_runner.py"
        self.count = 0
        self.wrapper = work / "measure_child.py"
        self.wrapper.write_text(MEASURE_CHILD_SRC, encoding="utf-8")

    def run_safe(self, args: List[str], label: str, timeout: float = 600.0) -> Tuple[int, str, str, Dict[str, Any]]:
        self.count += 1
        out_path = self.work / f"{label}-{self.count}.out"
        meta_path = self.work / f"{label}-{self.count}.meta.json"
        cmd = [
            sys.executable, "-B", str(self.safe),
            "--cwd", str(self.repo), "--timeout", str(timeout),
            "--label", label, "--stdout", str(out_path), "--meta", str(meta_path),
            "--", *args,
        ]
        p = subprocess.run(cmd, cwd=str(self.repo), capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        stdout = out_path.read_text(encoding="utf-8", errors="replace") if out_path.exists() else ""
        meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
        return p.returncode, stdout, (p.stdout or "") + (p.stderr or ""), meta

    def run_measured(self, exe: Path, argv_: List[str], label: str, timeout: float = 600.0) -> Dict[str, Any]:
        self.count += 1
        tag = f"{label}-{self.count}"
        child_out = self.work / f"{tag}.child.out"
        child_err = self.work / f"{tag}.child.err"
        result_path = self.work / f"{tag}.result.json"
        cfg_path = self.work / f"{tag}.cfg.json"
        safe_out = self.work / f"{tag}.safe.out"
        safe_meta = self.work / f"{tag}.safe.meta.json"
        cfg = {"cmd": [str(exe), *argv_], "cwd": str(self.repo), "stdout": str(child_out),
               "stderr": str(child_err), "result": str(result_path)}
        cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
        cmd = [
            sys.executable, "-B", str(self.safe),
            "--cwd", str(self.repo), "--timeout", str(timeout),
            "--label", label, "--stdout", str(safe_out), "--meta", str(safe_meta),
            "--", sys.executable, "-B", str(self.wrapper), str(cfg_path),
        ]
        p = subprocess.run(cmd, cwd=str(self.repo), capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        res = json.loads(result_path.read_text(encoding="utf-8")) if result_path.exists() else {}
        meta = json.loads(safe_meta.read_text(encoding="utf-8")) if safe_meta.exists() else {}
        out = child_out.read_text(encoding="utf-8", errors="replace") if child_out.exists() else ""
        err = child_err.read_text(encoding="utf-8", errors="replace") if child_err.exists() else ""
        return {"safe_rc": p.returncode, "safe_tail": (p.stdout or "") + (p.stderr or ""),
                "meta": meta, "result": res, "stdout": out, "stderr": err}


def find_line(out: str, prefix: str) -> str:
    for line in out.splitlines():
        s = line.strip()
        if s.startswith(prefix):
            return s
    return ""


def parse_moe(out: str) -> Dict[str, Any]:
    line = find_line(out, "MOE ")
    parts = line.split()
    if len(parts) == 1 + len(MOE_KEYS):
        vals = [int(x) for x in parts[1:]]
        rec = dict(zip(MOE_KEYS, vals))
        rec["parsed"] = True
        rec["line"] = line
        return rec
    eline = find_line(out, "MOEERR ")
    ep = eline.split()
    return {"parsed": False, "error_code": int(ep[1]) if len(ep) >= 2 else -999999, "line": eline}


def parse_moe_us(out: str) -> int:
    line = find_line(out, "MOEUS ")
    sp = line.split()
    return int(sp[1]) if len(sp) >= 2 else -1


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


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
    work = Path(tempfile.mkdtemp(prefix="axia-m01d-verify-"))
    weights = repo / "tmp_bench_weights" / "M-01D"
    if weights.exists():
        shutil.rmtree(weights, ignore_errors=True)
    weights.mkdir(parents=True, exist_ok=True)
    experts_dir = weights / "experts"
    xs_dir = weights / "xs"
    adv_dir = weights / "adv"
    for d in (experts_dir, xs_dir, adv_dir):
        d.mkdir(parents=True, exist_ok=True)
    failures: List[str] = []
    runner = Runner(repo, work)
    errors: Dict[str, float] = {}
    mp = None
    created_weights = True

    def need(cond: bool, msg: str) -> bool:
        if not cond:
            failures.append(msg)
        return bool(cond)

    def run_moe(label: str, exp_manifest: Path, xs_manifest: Path, routes_manifest: Path,
                rows: int, cols: int, k: int, pol: int, mode: int, lote: int,
                out_file: Path, timeout: float = 600.0) -> Dict[str, Any]:
        if out_file.exists():
            out_file.unlink()
        argv_ = ["moe", str(exp_manifest), str(xs_manifest), str(routes_manifest),
                 str(rows), str(cols), str(k), str(pol), str(mode), str(lote), str(out_file)]
        raw = runner.run_measured(bench_exe, argv_, label, timeout)
        parsed = parse_moe(raw["stdout"])
        rec: Dict[str, Any] = {
            "label": label, "mode": mode, "policy": pol, "capacity": k, "lote": lote,
            "rows": rows, "cols": cols,
            "moe": parsed, "us": parse_moe_us(raw["stdout"]),
            "child_rc": raw["result"].get("rc"),
            "elapsed_s": raw["result"].get("elapsed"),
            "max_rss_bytes": int(raw["result"].get("max_rss", 0) or 0),
            "max_pagefile_bytes": int(raw["result"].get("max_pagefile", 0) or 0),
            "io": raw["result"].get("io", {}),
            "swap_before": raw["result"].get("swap_before", {}),
            "swap_after": raw["result"].get("swap_after", {}),
            "safe_status": raw["meta"].get("status"),
            "safe_elapsed_s": raw["meta"].get("elapsed_s"),
            "safe_max_rss_bytes": int(raw["meta"].get("max_child_rss_bytes", 0) or 0),
            "min_system_available_bytes": int(raw["meta"].get("min_system_available_bytes", 0) or 0),
            "stderr": raw["stderr"][-400:],
            "stdout_tail": raw["stdout"][-400:],
        }
        sb = rec["swap_before"].get("used", 0)
        sa = rec["swap_after"].get("used", 0)
        rec["swap_delta_bytes"] = int(sa) - int(sb)
        rec["output_exists"] = out_file.is_file()
        rec["output_bytes"] = out_file.stat().st_size if out_file.is_file() else 0
        rec["output_sha256"] = sha256_file(out_file) if out_file.is_file() else ""
        m = parsed
        ok = (raw["result"].get("rc") == 0 and raw["meta"].get("status") == "OK"
              and m.get("parsed") is True and m.get("status") == 0 and rec["output_exists"])
        rec["ok"] = bool(ok)
        return rec

    try:
        import mpmath as mpmod
        mp = mpmod
        mp.mp.dps = MPMATH_DPS

        bench_src = repo / "milestones" / "M-01D" / "bench.ax"
        bench_exe = work / ("bench" + (".exe" if os.name == "nt" else ""))
        if bench_exe.exists():
            bench_exe.unlink()
        comp = subprocess.run([str(axia), "build", str(bench_src), "-o", str(bench_exe)], cwd=str(repo),
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
        need(comp.returncode == 0 and bench_exe.is_file(), f"compile bench.ax failed: {comp.stdout} {comp.stderr}")
        if not bench_exe.is_file():
            raise RuntimeError("bench executable missing")

        # ---- Real expert corpus on disk (E=16 Q4/Q2 AXQC v1 cartridges) --------
        expert_cfg = []
        for e in range(E_MAIN):
            kind = e % 4
            if kind == 0:
                cfg = {"bits": 4, "group": 32, "frac": 50, "fp16": False}
            elif kind == 1:
                cfg = {"bits": 4, "group": 32, "frac": 50, "fp16": True}
            elif kind == 2:
                cfg = {"bits": 2, "group": 64, "frac": 50, "fp16": False}
            else:
                cfg = {"bits": 2, "group": 64, "frac": 50, "fp16": True}
            expert_cfg.append(cfg)

        expert_paths: List[Path] = []
        expert_parsed: List[Dict[str, Any]] = []
        expert_records: List[Dict[str, Any]] = []
        experts_ok = True
        for e, cfg in enumerate(expert_cfg):
            mpath = weights / f"mat_{e:02d}.f32"
            cpath = experts_dir / f"exp_{e:02d}.axq"
            minfo = write_heavy_matrix(mpath, ROWS, COLS, EXPERT_SEED + e, 96)
            rc_p, so_p, tail_p, meta_p = runner.run_safe(
                [str(bench_exe), "pack", str(mpath), str(cpath), str(cfg["bits"]),
                 str(cfg["group"]), str(cfg["frac"]), "1" if cfg["fp16"] else "0"],
                f"m01d-pack-e{e:02d}", 600)
            pl = find_line(so_p, "PACK ")
            pret = int(pl.split()[1]) if len(pl.split()) >= 2 else -999
            p_ok = (rc_p == 0 and meta_p.get("status") == "OK" and cpath.is_file()
                    and pret == cpath.stat().st_size and pret > 0)
            need(p_ok, f"expert {e} pack failed rc={rc_p} ret={pret} tail={tail_p[-200:]}")
            rec_e: Dict[str, Any] = {"expert": e, **cfg, "pack_ok": bool(p_ok), "pack_ret": int(pret),
                                     "matrix_words": ROWS * COLS, "matrix_seed": EXPERT_SEED + e,
                                     "matrix_sha256": minfo["sha256"]}
            if p_ok:
                data = cpath.read_bytes()
                parsed = parse_cartridge(data)
                hdr_ok = (parsed["bits"] == cfg["bits"] and parsed["group"] == cfg["group"]
                          and parsed["n"] == ROWS * COLS and parsed["fp16"] == cfg["fp16"]
                          and parsed["frac_bps"] == cfg["frac"])
                need(hdr_ok, f"expert {e} header mismatch")
                rec_e.update({"total_bytes": int(parsed["total_bytes"]),
                              "packed_bytes": int(parsed["packed_bytes"]),
                              "scale_bytes": int(parsed["scale_bytes"]),
                              "bitmap_bytes": int(parsed["bitmap_bytes"]),
                              "idx_bytes": int(parsed["idx_bytes"]),
                              "val_bytes": int(parsed["val_bytes"]),
                              "out_count": int(parsed["out_count"]),
                              "zero_groups": int(parsed["zeros"]),
                              "header_ok": bool(hdr_ok), "sha256": sha256_file(cpath)})
                if not hdr_ok:
                    experts_ok = False
                expert_parsed.append(parsed)
            else:
                experts_ok = False
                expert_parsed.append({})
            expert_paths.append(cpath)
            expert_records.append(rec_e)
            try:
                mpath.unlink()
            except OSError:
                pass
        for rec_e in expert_records:
            if not rec_e.get("pack_ok"):
                experts_ok = False
        corpus_bytes = sum(int(r.get("total_bytes", 0)) for r in expert_records)
        max_shard_bytes = max(int(r.get("total_bytes", 0)) for r in expert_records)
        min_shard_bytes = min(int(r.get("total_bytes", 0)) for r in expert_records)
        bits_present = sorted(set(int(r["bits"]) for r in expert_records if r.get("pack_ok")))
        fp16_present = sorted(set(bool(r["fp16"]) for r in expert_records if r.get("pack_ok")))
        need(bits_present == [2, 4], f"bits mix {bits_present}")
        need(fp16_present == [False, True], f"fp16 mix {fp16_present}")
        need(corpus_bytes > 10 * 1024 * 1024, f"corpus too small: {corpus_bytes}")
        stride = ((max_shard_bytes + 4095) // 4096) * 4096

        # ---- Input vectors and Zipf + adversarial burst/scan routes ------------
        rng_route = np.random.default_rng(ROUTE_SEED)
        zipf = ((rng_route.zipf(ZIPF_S, size=T_ZIPF) - 1) % E_MAIN).astype(int)
        burst = np.zeros(T_BURST, dtype=int)
        scan = np.arange(E_MAIN, dtype=int)
        routes = np.concatenate([zipf[:T_ZIPF // 2], burst, scan, zipf[T_ZIPF // 2:]]).astype(int)
        need(len(routes) == T_MAIN, "route length")
        path_counts = np.bincount(routes, minlength=E_MAIN)
        top_expert = int(np.argmax(path_counts))
        top_share = float(path_counts[top_expert] / T_MAIN)
        scan_start = T_ZIPF // 2 + T_BURST
        scan_ok = bool(np.array_equal(routes[scan_start:scan_start + E_MAIN], np.arange(E_MAIN)))
        burst_ok = bool(np.all(routes[T_ZIPF // 2:T_ZIPF // 2 + T_BURST] == 0))

        x_matrix = np.zeros((T_MAIN, COLS), dtype=np.float32)
        x_paths: List[Path] = []
        for t in range(T_MAIN):
            rngx = np.random.default_rng(X_SEED + t)
            xv = (rngx.standard_normal(COLS) * 0.5).astype("<f4")
            xp = xs_dir / f"x_{t:03d}.f32"
            xv.tofile(xp)
            x_paths.append(xp)
            x_matrix[t] = xv.astype(np.float32)
        need(len(x_paths) == T_MAIN, "x count")

        exp_manifest = weights / "expertes.txt"
        xs_manifest = weights / "main_xs.txt"
        routes_manifest = weights / "main_routes.txt"
        exp_manifest.write_text("\n".join(str(p) for p in expert_paths), encoding="utf-8", newline="\n")
        xs_manifest.write_text("\n".join(str(p) for p in x_paths), encoding="utf-8", newline="\n")
        routes_manifest.write_text("\n".join(str(int(r)) for r in routes), encoding="utf-8", newline="\n")

        # ---- Main arms (all run through safe_runner; child I/O measured) -------
        outp = {k: weights / f"out_{k}.bin" for k in (
            "cache_lru_prefetch", "cache_lfu_prefetch", "cache_lru_no_prefetch",
            "naive_reload", "naive_resident")}
        arm_specs = [
            ("cache_lru_prefetch", 0, 0),
            ("cache_lfu_prefetch", 0, 1),
            ("cache_lru_no_prefetch", 3, 0),
            ("naive_reload", 1, 0),
            ("naive_resident", 2, 0),
        ]
        arms: Dict[str, Dict[str, Any]] = {}
        for name, mode, pol in arm_specs:
            rec = run_moe(f"m01d-{name}", exp_manifest, xs_manifest, routes_manifest,
                          ROWS, COLS, K_MAIN, pol, mode, LOTE, outp[name])
            arms[name] = rec
            need(rec["ok"], f"main arm {name} failed: {rec.get('stderr')} {rec.get('stdout_tail')}")
            need(rec["output_bytes"] == T_MAIN * ROWS * 8, f"arm {name} output size {rec['output_bytes']}")

        # Extra alternating prefetch timing pairs (5 samples per arm, median).
        pf_us_samples = [arms["cache_lru_prefetch"]["us"]]
        nopf_us_samples = [arms["cache_lru_no_prefetch"]["us"]]
        extra_ok = True
        extra_hashes: List[str] = []
        for rep in range(4):
            order = [("pf", 0, 0), ("nopf", 3, 0)] if rep % 2 == 0 else [("nopf", 3, 0), ("pf", 0, 0)]
            for tag, mode, pol in order:
                ex_out = weights / f"out_extra_{tag}_{rep}.bin"
                rec = run_moe(f"m01d-extra-{tag}-{rep}", exp_manifest, xs_manifest, routes_manifest,
                              ROWS, COLS, K_MAIN, pol, mode, LOTE, ex_out)
                if not rec["ok"]:
                    extra_ok = False
                    failures.append(f"extra prefetch rep {tag}/{rep} failed")
                else:
                    if tag == "pf":
                        pf_us_samples.append(rec["us"])
                    else:
                        nopf_us_samples.append(rec["us"])
                    extra_hashes.append(rec["output_sha256"])
                if ex_out.exists():
                    try:
                        ex_out.unlink()
                    except OSError:
                        pass
        need(extra_ok, "extra prefetch timing runs failed")
        pf_median_us = int(statistics.median(pf_us_samples)) if pf_us_samples else -1
        nopf_median_us = int(statistics.median(nopf_us_samples)) if nopf_us_samples else -1
        prefetch_speedup = (nopf_median_us / pf_median_us) if pf_median_us > 0 else 0.0

        # ---- Bit-exact output comparison and FP64 / mpmath references ----------
        main_hash = arms["cache_lru_prefetch"]["output_sha256"] if arms["cache_lru_prefetch"]["ok"] else ""
        bitwise_all = bool(main_hash)
        for name, rec in arms.items():
            same = bool(rec["ok"] and rec["output_sha256"] == main_hash
                        and rec["output_bytes"] == arms["cache_lru_prefetch"]["output_bytes"])
            rec["bitwise_equal_to_lru_prefetch"] = same
            if not same:
                bitwise_all = False
        for h in extra_hashes:
            if h != main_hash:
                bitwise_all = False
        need(bitwise_all, "outputs not bit-identical across arms")

        y_axia: Optional[np.ndarray] = None
        y_ref: Optional[np.ndarray] = None
        numeric_ok = False
        if arms["cache_lru_prefetch"]["ok"]:
            raw_out = outp["cache_lru_prefetch"].read_bytes()
            need(len(raw_out) == T_MAIN * ROWS * 8, "main output size")
            y_axia = np.frombuffer(raw_out, dtype="<f8").reshape(T_MAIN, ROWS)
            finite_all = bool(np.all(np.isfinite(y_axia)))
            need(finite_all, "non-finite output in main run")
            y_ref = np.zeros((T_MAIN, ROWS), dtype=np.float64)
            for e in range(E_MAIN):
                toks = [int(t) for t in np.nonzero(routes == e)[0]]
                if not toks:
                    continue
                Xe = x_matrix[toks]
                Ye = reference_multi(expert_parsed[e], ROWS, COLS, Xe)
                for j, t in enumerate(toks):
                    y_ref[t] = Ye[j]
            diff = np.abs(y_axia - y_ref)
            for t in range(T_MAIN):
                err_t = float(diff[t].max()) if diff[t].size else 0.0
                errors[f"main_token_{t:03d}_max_abs"] = err_t
            for e in range(E_MAIN):
                toks = [int(t) for t in np.nonzero(routes == e)[0]]
                if toks:
                    errors[f"expert_{e:02d}_max_abs"] = float(diff[toks].max())
            main_max_err = float(diff.max()) if diff.size else 0.0
            need(finite_all and main_max_err < TOL, f"main numeric error {main_max_err}")
            numeric_ok = finite_all and main_max_err < TOL

        # mpmath >=100 dps on four sampled (token,row) pairs covering Q4/Q2/fp16/f32.
        mp_samples: List[Dict[str, Any]] = []
        mp_max_err = 0.0
        if y_axia is not None and mp is not None:
            for kind in range(4):
                tok = next((t for t in range(T_MAIN) if int(routes[t]) % 4 == kind), None)
                if tok is None:
                    need(False, f"no token routed to expert kind {kind}")
                    continue
                e = int(routes[tok])
                row = (137 * kind + 11) % ROWS
                w_row = dequant_row(expert_parsed[e], ROWS, COLS, row)
                dot_mp = mp_row_dot(w_row, x_matrix[tok], mp)
                got_mp = mp.mpf(float(y_axia[tok, row]))
                err_mp = float(abs(got_mp - dot_mp))
                key = f"mpmath_token_{tok:03d}_row_{row}"
                errors[key] = err_mp
                if err_mp > mp_max_err:
                    mp_max_err = err_mp
                mp_samples.append({"kind": kind, "expert": e, "token": tok, "row": row,
                                   "abs_error": err_mp, "bits": expert_parsed[e]["bits"],
                                   "group": expert_parsed[e]["group"], "fp16": expert_parsed[e]["fp16"]})
                need(err_mp < TOL, f"mpmath error {key}={err_mp}")
        else:
            need(False, "mpmath samples unavailable")

        # ---- Adversarial dataset: non-multiple dims, zero groups, fp16, thrash --
        adv_exp_paths: List[Path] = []
        adv_parsed: List[Dict[str, Any]] = []
        adv_records: List[Dict[str, Any]] = []
        adv_ok = True
        for e, cfg in enumerate(ADV_CONFIGS):
            mpath = adv_dir / f"adv_mat_{e}.f32"
            cpath = adv_dir / f"adv_exp_{e}.axq"
            write_adv_matrix(mpath, ADV_ROWS, ADV_COLS, 20270300 + e, [(0, 128), (512, 640)])
            rc_p, so_p, tail_p, meta_p = runner.run_safe(
                [str(bench_exe), "pack", str(mpath), str(cpath), str(cfg["bits"]),
                 str(cfg["group"]), str(cfg["frac"]), "1" if cfg["fp16"] else "0"],
                f"m01d-adv-pack-{e}", 300)
            pl = find_line(so_p, "PACK ")
            pret = int(pl.split()[1]) if len(pl.split()) >= 2 else -999
            p_ok = (rc_p == 0 and meta_p.get("status") == "OK" and cpath.is_file() and pret == cpath.stat().st_size)
            need(p_ok, f"adv pack {e} failed rc={rc_p} ret={pret} tail={tail_p[-200:]}")
            rec_a: Dict[str, Any] = {"expert": e, "pack_ok": bool(p_ok), **cfg}
            if p_ok:
                parsed = parse_cartridge(cpath.read_bytes())
                adv_parsed.append(parsed)
                rec_a.update({"total_bytes": int(parsed["total_bytes"]), "zeros": int(parsed["zeros"]),
                              "out_count": int(parsed["out_count"]), "n": int(parsed["n"])})
                if int(parsed["zeros"]) <= 0:
                    adv_ok = False
            else:
                adv_parsed.append({})
                adv_ok = False
            adv_records.append(rec_a)
            adv_exp_paths.append(cpath)
            try:
                mpath.unlink()
            except OSError:
                pass

        adv_xs_paths: List[Path] = []
        adv_x_matrix = np.zeros((len(ADV_ROUTES), ADV_COLS), dtype=np.float32)
        adv_ok_runs = True
        adv_cmp: Dict[str, Any] = {}
        adv_max_err = 0.0
        if all(r["pack_ok"] for r in adv_records):
            for t in range(len(ADV_ROUTES)):
                rngx = np.random.default_rng(20270400 + t)
                xv = (rngx.standard_normal(ADV_COLS) * 0.35).astype("<f4")
                if t == 1:
                    xv[:] = 0.0
                xp = adv_dir / f"adv_x_{t}.f32"
                xv.tofile(xp)
                adv_xs_paths.append(xp)
                adv_x_matrix[t] = xv.astype(np.float32)
            adv_exp_manifest = adv_dir / "adv_expertes.txt"
            adv_xs_manifest = adv_dir / "adv_xs.txt"
            adv_routes_manifest = adv_dir / "adv_routes.txt"
            adv_exp_manifest.write_text("\n".join(str(p) for p in adv_exp_paths), encoding="utf-8", newline="\n")
            adv_xs_manifest.write_text("\n".join(str(p) for p in adv_xs_paths), encoding="utf-8", newline="\n")
            adv_routes_manifest.write_text("\n".join(str(r) for r in ADV_ROUTES), encoding="utf-8", newline="\n")
            adv_arms: Dict[str, Dict[str, Any]] = {}
            for name, mode, pol in (("lru_pf", 0, 0), ("lfu_pf", 0, 1), ("naive", 1, 0),
                                    ("resident", 2, 0), ("nopf", 3, 0)):
                af = adv_dir / f"adv_out_{name}.bin"
                rec = run_moe(f"m01d-adv-{name}", adv_exp_manifest, adv_xs_manifest, adv_routes_manifest,
                              ADV_ROWS, ADV_COLS, 2, pol, mode, ADV_LOTE, af, 300)
                adv_arms[name] = rec
                if not rec["ok"]:
                    adv_ok_runs = False
                    failures.append(f"adv arm {name} failed: {rec.get('stderr')}")
            adv_hash = adv_arms["lru_pf"]["output_sha256"] if adv_arms["lru_pf"]["ok"] else ""
            adv_bits = bool(adv_hash) and all(a["ok"] and a["output_sha256"] == adv_hash for a in adv_arms.values())
            if not adv_bits:
                adv_ok_runs = False
                failures.append("adv outputs differ")
            if adv_hash:
                arr = np.frombuffer((adv_dir / "adv_out_lru_pf.bin").read_bytes(), dtype="<f8").reshape(len(ADV_ROUTES), ADV_ROWS)
                adv_finite = bool(np.all(np.isfinite(arr)))
                yref_adv = np.zeros_like(arr)
                for e in range(len(ADV_CONFIGS)):
                    toks = [t for t, r in enumerate(ADV_ROUTES) if r == e]
                    if not toks:
                        continue
                    Ye = reference_multi(adv_parsed[e], ADV_ROWS, ADV_COLS, adv_x_matrix[toks])
                    for j, t in enumerate(toks):
                        yref_adv[t] = Ye[j]
                adv_diff = np.abs(arr - yref_adv)
                adv_max_err = float(adv_diff.max()) if adv_diff.size else 0.0
                errors["adv_all_max_abs"] = adv_max_err
                # mpmath on one adversarial row
                tok_mp = next(t for t in range(len(ADV_ROUTES)) if adv_x_matrix[t].any())
                e_mp = ADV_ROUTES[tok_mp]
                row_mp = 13
                wrow_mp = dequant_row(adv_parsed[e_mp], ADV_ROWS, ADV_COLS, row_mp)
                dot_mp = mp_row_dot(wrow_mp, adv_x_matrix[tok_mp], mp)
                got_mp = mp.mpf(float(arr[tok_mp, row_mp]))
                adv_mp_err = float(abs(got_mp - dot_mp))
                errors["adv_mpmath_abs"] = adv_mp_err
                adv_ok_runs = adv_ok_runs and adv_finite and adv_max_err < TOL and adv_mp_err < TOL
                adv_cmp = {"bitwise_equal": bool(adv_bits), "finite": adv_finite,
                           "max_abs_error_numpy": adv_max_err, "mpmath_abs_error": adv_mp_err,
                           "zero_groups": [int(p["zeros"]) for p in adv_parsed],
                           "out_count": [int(p["out_count"]) for p in adv_parsed],
                           "arms": {k: {kk: v[kk] for kk in ("ok", "us", "max_rss_bytes", "output_sha256")}
                                    for k, v in adv_arms.items()},
                           "lru_counters": adv_arms["lru_pf"]["moe"]}
                need(adv_ok_runs, f"adversarial nonaligned case failed err={adv_max_err}")
        else:
            need(False, "adversarial cartridges unavailable")
        case_adv = {
            "name": "non_multiple_dims_zero_groups_fp16",
            "passed": bool(adv_ok and adv_ok_runs and adv_max_err < TOL),
            "rows": ADV_ROWS, "cols": ADV_COLS, "experts": len(ADV_CONFIGS),
            "routes": len(ADV_ROUTES), "max_abs_error": adv_max_err,
            "details": adv_cmp,
        }

        # ---- Negative / corrupted inputs (all must be rejected) ----------------
        corrupt_sub: List[Dict[str, Any]] = []
        if all(r["pack_ok"] for r in adv_records):
            base_adv_exp = adv_dir / "neg_experts_ok.txt"
            base_adv_exp.write_text("\n".join(str(p) for p in adv_exp_paths), encoding="utf-8", newline="\n")
            neg_out = adv_dir / "neg_out.bin"

            def run_neg(tag: str, exp_manifest_p: Path, xs_manifest_p: Path, routes_manifest_p: Path,
                        rows: int, cols: int, k: int, pol: int, mode: int, lote: int,
                        expect: int) -> None:
                if neg_out.exists():
                    neg_out.unlink()
                argv_ = ["moe", str(exp_manifest_p), str(xs_manifest_p), str(routes_manifest_p),
                         str(rows), str(cols), str(k), str(pol), str(mode), str(lote), str(neg_out)]
                raw = runner.run_measured(bench_exe, argv_, f"m01d-neg-{tag}", 120)
                pm = parse_moe(raw["stdout"])
                got = pm.get("error_code") if not pm.get("parsed") else 0
                passed = (raw["result"].get("rc") == 0 and raw["meta"].get("status") == "OK"
                          and pm.get("parsed") is False and got == expect and not neg_out.exists())
                corrupt_sub.append({"name": tag, "expected": expect, "got_rc": got,
                                    "output_absent": not neg_out.exists(), "passed": bool(passed)})

            exp_man = adv_dir / "adv_expertes.txt"
            xs_man = adv_dir / "adv_xs.txt"
            rt_man = adv_dir / "adv_routes.txt"
            run_neg("k_equals_e", exp_man, xs_man, rt_man, ADV_ROWS, ADV_COLS, len(ADV_CONFIGS), 0, 0, ADV_LOTE, -1)
            run_neg("k_zero", exp_man, xs_man, rt_man, ADV_ROWS, ADV_COLS, 0, 0, 0, ADV_LOTE, -1)
            run_neg("bad_policy", exp_man, xs_man, rt_man, ADV_ROWS, ADV_COLS, 2, 2, 0, ADV_LOTE, -1)
            run_neg("bad_mode", exp_man, xs_man, rt_man, ADV_ROWS, ADV_COLS, 2, 0, 4, ADV_LOTE, -1)
            run_neg("bad_lote", exp_man, xs_man, rt_man, ADV_ROWS, ADV_COLS, 2, 0, 0, 0, -1)
            run_neg("bad_dims", exp_man, xs_man, rt_man, ADV_ROWS + 1, ADV_COLS, 2, 0, 0, ADV_LOTE, -4)
            # routes out of range
            bad_routes = adv_dir / "neg_routes_bad.txt"
            bad_routes.write_text("0\n3\n1\n", encoding="utf-8", newline="\n")
            bad_xs3 = adv_dir / "neg_xs3.txt"
            bad_xs3.write_text("\n".join(str(p) for p in adv_xs_paths[:3]), encoding="utf-8", newline="\n")
            run_neg("route_out_of_range", exp_man, bad_xs3, bad_routes, ADV_ROWS, ADV_COLS, 2, 0, 0, ADV_LOTE, -1)
            # xs count mismatch
            run_neg("xs_count_mismatch", exp_man, bad_xs3, rt_man, ADV_ROWS, ADV_COLS, 2, 0, 0, ADV_LOTE, -1)
            # missing expert path
            miss_man = adv_dir / "neg_experts_missing.txt"
            miss_man.write_text("\n".join([str(adv_exp_paths[0]), str(adv_dir / "nao_existe.axq"), str(adv_exp_paths[2])]),
                                encoding="utf-8", newline="\n")
            run_neg("missing_shard", miss_man, xs_man, rt_man, ADV_ROWS, ADV_COLS, 2, 0, 0, ADV_LOTE, -2)
            # corrupted checksum
            base_bytes = adv_exp_paths[0].read_bytes()
            d = bytearray(base_bytes)
            d[-4] ^= 0x5A
            bad_chk = adv_dir / "neg_bad_checksum.axq"
            bad_chk.write_bytes(bytes(d))
            chk_man = adv_dir / "neg_experts_badchk.txt"
            chk_man.write_text("\n".join([str(bad_chk), str(adv_exp_paths[1]), str(adv_exp_paths[2])]),
                               encoding="utf-8", newline="\n")
            run_neg("corrupt_checksum", chk_man, xs_man, rt_man, ADV_ROWS, ADV_COLS, 2, 0, 0, ADV_LOTE, -3)
            # truncated cartridge
            trunc = adv_dir / "neg_truncated.axq"
            trunc.write_bytes(base_bytes[:len(base_bytes) // 2])
            tr_man = adv_dir / "neg_experts_trunc.txt"
            tr_man.write_text("\n".join([str(trunc), str(adv_exp_paths[1]), str(adv_exp_paths[2])]),
                              encoding="utf-8", newline="\n")
            run_neg("truncated_shard", tr_man, xs_man, rt_man, ADV_ROWS, ADV_COLS, 2, 0, 0, ADV_LOTE, -3)
        case_corrupt = {
            "name": "corrupted_and_invalid_inputs",
            "passed": bool(len(corrupt_sub) >= 8 and all(s["passed"] for s in corrupt_sub)),
            "subcases_checked": len(corrupt_sub),
            "rejected_count": sum(1 for s in corrupt_sub if s["passed"]),
            "subcases": corrupt_sub,
        }
        need(case_corrupt["passed"], "negative input rejection incomplete")

        # ---- Adversarial cache thrash on main corpus (full scan x3) ------------
        scan_routes = []
        for rep in range(3):
            rng_s = range(E_MAIN) if rep % 2 == 0 else range(E_MAIN - 1, -1, -1)
            scan_routes.extend(int(x) for x in rng_s)
        scan_routes_manifest = weights / "scan_routes.txt"
        scan_routes_manifest.write_text("\n".join(str(r) for r in scan_routes), encoding="utf-8", newline="\n")
        scan_xs_manifest = weights / "scan_xs.txt"
        scan_xs_manifest.write_text("\n".join(str(p) for p in x_paths[:len(scan_routes)]), encoding="utf-8", newline="\n")
        scan_pf = run_moe("m01d-scan-pf", exp_manifest, scan_xs_manifest, scan_routes_manifest,
                          ROWS, COLS, K_MAIN, 0, 0, 4, weights / "out_scan_pf.bin")
        scan_naive = run_moe("m01d-scan-naive", exp_manifest, scan_xs_manifest, scan_routes_manifest,
                             ROWS, COLS, K_MAIN, 0, 1, 4, weights / "out_scan_naive.bin")
        scan_ok = bool(scan_pf["ok"] and scan_naive["ok"]
                       and scan_pf["output_sha256"] == scan_naive["output_sha256"]
                       and scan_pf["output_bytes"] == len(scan_routes) * ROWS * 8)
        scan_err = 0.0
        scan_finite = False
        if scan_ok:
            arr_scan = np.frombuffer((weights / "out_scan_pf.bin").read_bytes(), dtype="<f8").reshape(len(scan_routes), ROWS)
            scan_finite = bool(np.all(np.isfinite(arr_scan)))
            yref_scan = np.zeros_like(arr_scan)
            for e in range(E_MAIN):
                toks = [t for t, r in enumerate(scan_routes) if r == e]
                if not toks:
                    continue
                Xe = x_matrix[toks]
                Ye = reference_multi(expert_parsed[e], ROWS, COLS, Xe)
                for j, t in enumerate(toks):
                    yref_scan[t] = Ye[j]
            scan_diff = np.abs(arr_scan - yref_scan)
            scan_err = float(scan_diff.max()) if scan_diff.size else 0.0
            errors["scan_thrash_max_abs"] = scan_err
            scan_ok = scan_ok and scan_finite and scan_err < TOL
        scan_m = scan_pf["moe"]
        case_scan = {
            "name": "cache_thrash_full_scan_reverse",
            "passed": bool(scan_ok),
            "tokens": len(scan_routes),
            "experts": E_MAIN,
            "lote": 4,
            "capacity": K_MAIN,
            "max_abs_error": scan_err,
            "finite": scan_finite,
            "bitwise_equal_naive": bool(scan_pf["output_sha256"] == scan_naive["output_sha256"]),
            "lru_counters": scan_m,
            "naive_counters": scan_naive["moe"],
            "lru_read_bytes_process": scan_pf["io"].get("read_bytes"),
            "naive_read_bytes_process": scan_naive["io"].get("read_bytes"),
        }
        need(case_scan["passed"], "scan thrash case failed")

        adv_cases = [case_adv, case_corrupt, case_scan]

        # ---- Gates -------------------------------------------------------------
        experts_gate = {
            "passed": bool(experts_ok and corpus_bytes > 0 and bits_present == [2, 4]
                           and fp16_present == [False, True]),
            "experts": E_MAIN,
            "matrix_rows": ROWS,
            "matrix_cols": COLS,
            "weights_per_expert": ROWS * COLS,
            "bits_present": bits_present,
            "fp16_present": [bool(x) for x in fp16_present],
            "corpus_bytes": corpus_bytes,
            "max_shard_bytes": max_shard_bytes,
            "min_shard_bytes": min_shard_bytes,
            "stride_bytes": stride,
            "total_weights": E_MAIN * ROWS * COLS,
            "shards": expert_records,
        }

        lru = arms["cache_lru_prefetch"]
        lfu = arms["cache_lfu_prefetch"]
        lru_m, lfu_m = lru["moe"], lfu["moe"]

        def hit_rate(m: Dict[str, Any]) -> float:
            denom = int(m.get("hits", 0)) + int(m.get("misses", 0))
            return float(m.get("hits", 0)) / denom if denom > 0 else 0.0

        def loads(m: Dict[str, Any]) -> int:
            return int(m.get("sync_loads", 0)) + int(m.get("prefetch_completed", 0))

        cache_ok = (lru["ok"] and lfu["ok"] and K_MAIN < E_MAIN
                    and int(lru_m.get("capacity", 0)) == K_MAIN
                    and int(lru_m.get("hits", 0)) > 0 and int(lfu_m.get("hits", 0)) > 0
                    and int(lru_m.get("misses", 0)) < T_MAIN and int(lfu_m.get("misses", 0)) < T_MAIN
                    and int(lru_m.get("groups", T_MAIN)) < T_MAIN
                    and loads(lru_m) < T_MAIN and loads(lfu_m) < T_MAIN
                    and int(lru_m.get("evictions", 0)) > 0)
        cache_gate = {
            "passed": bool(cache_ok),
            "capacity_k": K_MAIN,
            "experts_e": E_MAIN,
            "budget_strictly_less": K_MAIN < E_MAIN,
            "tokens": T_MAIN,
            "lote": LOTE,
            "lru_hits": int(lru_m.get("hits", 0)),
            "lru_misses": int(lru_m.get("misses", 0)),
            "lru_hit_rate": hit_rate(lru_m),
            "lru_groups": int(lru_m.get("groups", 0)),
            "lru_loads": loads(lru_m),
            "lru_evictions": int(lru_m.get("evictions", 0)),
            "lfu_hits": int(lfu_m.get("hits", 0)),
            "lfu_misses": int(lfu_m.get("misses", 0)),
            "lfu_hit_rate": hit_rate(lfu_m),
            "lfu_groups": int(lfu_m.get("groups", 0)),
            "lfu_loads": loads(lfu_m),
            "lfu_evictions": int(lfu_m.get("evictions", 0)),
            "grouping_reduction_groups_vs_tokens": (T_MAIN / max(1, int(lru_m.get("groups", 1)))),
            "cache_buffer_budget_bytes": (K_MAIN + 1) * stride,
            "lru": lru,
            "lfu": lfu,
        }

        nopf_m = arms["cache_lru_no_prefetch"]["moe"]
        prefetch_ok = (lru["ok"] and arms["cache_lru_no_prefetch"]["ok"]
                       and int(lru_m.get("prefetch_started", 0)) > 0
                       and int(lru_m.get("prefetch_completed", 0)) == int(lru_m.get("prefetch_started", 0))
                       and int(lru_m.get("prefetch_used", 0)) > 0
                       and int(lru_m.get("prefetch_pending", 0)) > 0
                       and int(nopf_m.get("prefetch_started", 0)) == 0
                       and int(lru_m.get("bytes_experts", 0)) == int(nopf_m.get("bytes_experts", 0))
                       and prefetch_speedup > 1.0)
        prefetch_gate = {
            "passed": bool(prefetch_ok),
            "prefetch_started": int(lru_m.get("prefetch_started", 0)),
            "prefetch_completed": int(lru_m.get("prefetch_completed", 0)),
            "prefetch_used_direct": int(lru_m.get("prefetch_used", 0)),
            "prefetch_pending_async": int(lru_m.get("prefetch_pending", 0)),
            "no_prefetch_started": int(nopf_m.get("prefetch_started", 0)),
            "bytes_experts_equal_with_without_prefetch": int(lru_m.get("bytes_experts", 0)) == int(nopf_m.get("bytes_experts", 0)),
            "bytes_experts_prefetch": int(lru_m.get("bytes_experts", 0)),
            "bytes_experts_no_prefetch": int(nopf_m.get("bytes_experts", 0)),
            "pf_us_samples": [int(x) for x in pf_us_samples],
            "nopf_us_samples": [int(x) for x in nopf_us_samples],
            "pf_median_us": pf_median_us,
            "nopf_median_us": nopf_median_us,
            "prefetch_speedup_median": prefetch_speedup,
            "lru_prefetch": lru,
            "lru_no_prefetch": arms["cache_lru_no_prefetch"],
        }

        naive_m = arms["naive_reload"]["moe"]
        res_m = arms["naive_resident"]["moe"]
        routing_ok = (lru["ok"] and arms["naive_reload"]["ok"] and scan_ok and adv_ok_runs
                      and len(routes) == T_MAIN and top_share > 0.1
                      and scan_ok and burst_ok
                      and routes_manifest.is_file() and paths_are_files(expert_paths)
                      and paths_are_files(x_paths))
        routing_gate = {
            "passed": bool(routing_ok),
            "tokens": T_MAIN,
            "experts": E_MAIN,
            "zipf_s": ZIPF_S,
            "zipf_tokens": T_ZIPF,
            "route_seed": ROUTE_SEED,
            "burst_tokens_expert0": T_BURST,
            "burst_contiguous_expert0": burst_ok,
            "scan_tokens_0_to_e_minus_1": T_SCAN,
            "scan_contiguous_all_experts": scan_ok,
            "top_expert": top_expert,
            "top_expert_tokens": int(path_counts[top_expert]),
            "top_expert_share": top_share,
            "expert_token_counts": [int(x) for x in path_counts],
            "distinct_experts_routed": int(np.count_nonzero(path_counts)),
            "groups_vs_tokens": [int(lru_m.get("groups", 0)), T_MAIN],
            "scan_thrash_bitwise_equal": bool(case_scan["bitwise_equal_naive"]),
            "scan_thrash_max_abs_error": scan_err,
            "nonaligned_bitwise_equal": bool(adv_cmp.get("bitwise_equal", False)),
        }

        # IO gate: external process counters + internal byte accounting + RSS + swap
        ext_read = int(lru["io"].get("read_bytes", 0) or 0)
        ext_write = int(lru["io"].get("write_bytes", 0) or 0)
        ext_other = int(lru["io"].get("other_bytes", 0) or 0)
        internal_read = int(lru_m.get("bytes_experts", 0)) + int(lru_m.get("bytes_x", 0))
        naive_ext_read = int(arms["naive_reload"]["io"].get("read_bytes", 0) or 0)
        naive_internal = int(naive_m.get("bytes_experts", 0)) + int(naive_m.get("bytes_x", 0))
        resident_ext_read = int(arms["naive_resident"]["io"].get("read_bytes", 0) or 0)
        io_consistent = (ext_read >= internal_read and ext_read > 0
                         and (ext_read - internal_read) < max(2 * 1024 * 1024, int(0.05 * ext_read)))
        read_reduction = (naive_ext_read / ext_read) if ext_read > 0 else 0.0
        internal_reduction = (naive_internal / internal_read) if internal_read > 0 else 0.0
        rss_cache = int(lru["max_rss_bytes"] or 0)
        rss_resident = int(arms["naive_resident"]["max_rss_bytes"] or 0)
        rss_naive_reload = int(arms["naive_reload"]["max_rss_bytes"] or 0)
        rss_ratio_resident = (rss_resident / rss_cache) if rss_cache > 0 else 0.0
        rss_ok = (rss_cache > 0 and rss_resident > rss_cache and rss_ratio_resident >= 1.3)
        swap_delta = int(lru["swap_delta_bytes"])
        swap_abs_ok = abs(swap_delta) <= 4 * 1024 * 1024
        time_ratio = (arms["naive_reload"]["us"] / lru["us"]) if lru["us"] > 0 else 0.0
        io_ok = (lru["ok"] and arms["naive_reload"]["ok"] and arms["naive_resident"]["ok"]
                 and io_consistent and read_reduction >= 1.3 and internal_reduction >= 1.3
                 and rss_ok and swap_abs_ok and time_ratio > 1.0)
        io_gate = {
            "passed": bool(io_ok),
            "process_io_source": lru["io"].get("source"),
            "cache_lru_process_read_bytes": ext_read,
            "cache_lru_process_write_bytes": ext_write,
            "cache_lru_process_other_bytes": ext_other,
            "cache_lru_internal_read_bytes": internal_read,
            "cache_lru_internal_experts_bytes": int(lru_m.get("bytes_experts", 0)),
            "cache_lru_internal_x_bytes": int(lru_m.get("bytes_x", 0)),
            "io_accounting_consistent": bool(io_consistent),
            "naive_reload_process_read_bytes": naive_ext_read,
            "naive_reload_internal_read_bytes": naive_internal,
            "naive_reload_process_write_bytes": int(arms["naive_reload"]["io"].get("write_bytes", 0) or 0),
            "read_reduction_factor_process": read_reduction,
            "read_reduction_factor_internal": internal_reduction,
            "naive_resident_process_read_bytes": resident_ext_read,
            "naive_resident_internal_read_bytes": int(res_m.get("bytes_experts", 0)) + int(res_m.get("bytes_x", 0)),
            "cache_lru_us": int(lru["us"]),
            "naive_reload_us": int(arms["naive_reload"]["us"]),
            "naive_resident_us": int(arms["naive_resident"]["us"]),
            "time_speedup_vs_naive_reload": time_ratio,
            "cache_lru_max_rss_bytes": rss_cache,
            "cache_lru_safe_max_rss_bytes": int(lru["safe_max_rss_bytes"]),
            "naive_reload_max_rss_bytes": rss_naive_reload,
            "naive_resident_max_rss_bytes": rss_resident,
            "rss_ratio_resident_over_cache": rss_ratio_resident,
            "cache_lru_max_pagefile_bytes": int(lru["max_pagefile_bytes"]),
            "swap_before_used_bytes": int(lru["swap_before"].get("used", 0) or 0),
            "swap_after_used_bytes": int(lru["swap_after"].get("used", 0) or 0),
            "swap_delta_bytes": swap_delta,
            "swap_sin": int(lru["swap_before"].get("sin", 0) or 0),
            "swap_sout": int(lru["swap_after"].get("sout", 0) or 0),
            "zero_swap_observed": bool(swap_abs_ok),
            "output_bytes_per_arm": T_MAIN * ROWS * 8,
            "bitwise_all_arms_equal": bool(bitwise_all),
            "arms": {k: {kk: v[kk] for kk in (
                "ok", "mode", "policy", "capacity", "lote", "us", "elapsed_s",
                "max_rss_bytes", "safe_max_rss_bytes", "max_pagefile_bytes", "io",
                "swap_delta_bytes", "output_bytes", "output_sha256", "bitwise_equal_to_lru_prefetch",
                "min_system_available_bytes")} for k, v in arms.items()},
            "moe_counters": {k: v["moe"] for k, v in arms.items()},
        }

        all_err_values = [float(v) for v in errors.values()]
        max_all_err = max(all_err_values) if all_err_values else 0.0
        numeric_gate = {
            "passed": bool(numeric_ok and adv_ok_runs and scan_ok and max_all_err < TOL and len(errors) > 0),
            "numpy_fp64": True,
            "mpmath_dps": MPMATH_DPS,
            "max_abs_error": max_all_err,
            "tolerance": TOL,
            "main_max_abs_error": float(max(errors.get(f"main_token_{t:03d}_max_abs", 0.0) for t in range(T_MAIN))),
            "mpmath_max_abs_error": mp_max_err,
            "mpmath_samples": mp_samples,
            "adversarial_max_abs_error": adv_max_err,
            "scan_max_abs_error": scan_err,
            "bitwise_identical_outputs": bool(bitwise_all),
            "errors": {k: float(v) for k, v in errors.items()},
        }

        adv_gate = {
            "passed": bool(len(adv_cases) >= 3 and all(c.get("passed") is True for c in adv_cases)),
            "cases_checked": len(adv_cases),
            "cases_passed": sum(1 for c in adv_cases if c.get("passed") is True),
            "cases": adv_cases,
        }

        gates = {
            "experts": experts_gate,
            "cache": cache_gate,
            "prefetch": prefetch_gate,
            "routing": routing_gate,
            "numeric": numeric_gate,
            "io": io_gate,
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
                    type_b = {"status": "MEASURED", "raw_artifact": "milestones/M-01D/raw/type_b.json",
                              "idle_gate_artifact": raw.get("idle_gate_artifact", "milestones/M-01D/raw/idle_gate.json")}
            except Exception:
                pass
        if not measured and queue_path.is_file():
            try:
                q = json.loads(queue_path.read_text(encoding="utf-8"))
                for item in q.get("items", []):
                    if isinstance(item, dict) and item.get("milestone") == MILESTONE and item.get("status") == "AWAITING_IDLE_BENCHMARK":
                        if len(str(item.get("dataset", ""))) > 5 and len(str(item.get("command", ""))) > 5 and len(str(item.get("reason", ""))) > 5:
                            type_b = {"status": "AWAITING_IDLE_BENCHMARK", "queue_id": item.get("id", "M-01D-type-b-moe")}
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
                "experts_e": E_MAIN,
                "cache_capacity_k": K_MAIN,
                "rows": ROWS,
                "cols": COLS,
                "weights_per_expert": ROWS * COLS,
                "tokens": T_MAIN,
                "zipf_tokens": T_ZIPF,
                "burst_tokens": T_BURST,
                "scan_tokens": T_SCAN,
                "lote": LOTE,
                "zipf_s": ZIPF_S,
                "adv_rows": ADV_ROWS,
                "adv_cols": ADV_COLS,
                "adv_experts": len(ADV_CONFIGS),
                "adv_tokens": len(ADV_ROUTES),
                "bits": "4,2",
                "groups": "32,64,128",
                "corpus_bytes": corpus_bytes,
                "max_shard_bytes": max_shard_bytes,
            },
            "experts": expert_records,
            "arms": {k: v for k, v in arms.items()},
            "extra_prefetch_samples": {"pf_us": [int(x) for x in pf_us_samples],
                                       "nopf_us": [int(x) for x in nopf_us_samples]},
            "adversarial": adv_cases,
            "type_b": type_b,
            "failures": failures,
        }
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(evidence, indent=2, ensure_ascii=False), encoding="utf-8")
        summary = {
            "milestone": MILESTONE,
            "status": status,
            "failures": failures[:8],
            "gates": {k: g["passed"] for k, g in gates.items()},
            "max_abs_error": max_all_err,
            "lru_hit_rate": hit_rate(lru_m),
            "lfu_hit_rate": hit_rate(lfu_m),
            "read_reduction_process": read_reduction,
            "rss_cache": rss_cache,
            "rss_resident": rss_resident,
            "prefetch_speedup": prefetch_speedup,
        }
        print(json.dumps(summary, ensure_ascii=False))
        return 0 if status == "PASS" else 1
    finally:
        if created_weights and weights.exists():
            shutil.rmtree(weights, ignore_errors=True)
        shutil.rmtree(work, ignore_errors=True)


def paths_are_files(paths: List[Path]) -> bool:
    return all(Path(p).is_file() for p in paths)


if __name__ == "__main__":
    sys.exit(main())
