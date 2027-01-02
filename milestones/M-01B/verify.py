#!/usr/bin/env python3
"""M-01B verification: Q4/Q2 quantization runtime, groups, outliers, cartridge, metrics.

All Axia executions run through axia_barriers/tools/safe_runner.py (RSS measured
by the runner). Numeric references are independent: NumPy FP64, mpmath >=100 dps,
and byte-exact Python re-encoding of the AXQC v1 cartridge.
"""
from __future__ import annotations

import argparse
import gc
import hashlib
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import zlib
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

MILESTONE = "M-01B"
SCHEMA = "axia.milestone.evidence.v1"
MAGIC = 1129404481
HEADER = 128
N = 4096 * 4096
MATRIX_SEED = 20270103
SUPER_COUNT = 500
MPMATH_DPS = 120


# ---------------------------------------------------------------------------
# Independent reference: exact AXQC v1 packer/decoder (vectorized, chunked)
# ---------------------------------------------------------------------------

def f32_bits_to_f64(bits: int) -> float:
    return float(np.array([bits], dtype=np.uint32).view(np.float32)[0].astype(np.float64))


def f32_to_f64_arr(bits: np.ndarray) -> np.ndarray:
    return bits.astype(np.uint32).view(np.float32).astype(np.float64)


def round_shift_even(s: int, k: int) -> int:
    if k <= 0:
        return s << (-k)
    q = s >> k
    rem = s & ((1 << k) - 1)
    half = 1 << (k - 1)
    if rem > half or (rem == half and (q & 1)):
        return q + 1
    return q


def f64_to_f32_bits(x: float) -> int:
    if x == 0.0:
        return 0x80000000 if math.copysign(1.0, x) < 0 else 0
    neg = x < 0.0
    a = -x if neg else x
    b = struct.unpack("<Q", struct.pack("<d", a))[0]
    exp64 = b >> 52
    mant = b & ((1 << 52) - 1)
    e = exp64 - 1023
    S = (1 << 52) + mant
    if e > 127:
        out = 0x7F7FFFFF
    elif e >= -126:
        q = round_shift_even(S, 29)
        ee = e
        if q >= (1 << 24):
            q //= 2
            ee += 1
        if ee > 127:
            out = 0x7F7FFFFF
        else:
            out = (ee + 127) * (1 << 23) + (q - (1 << 23))
    elif e >= -150:
        out = round_shift_even(S, -e - 97)
    else:
        out = 0
    if neg:
        out |= 0x80000000
    return out


def f32_to_f16_bits(bits: int) -> int:
    sinal = bits >> 31
    corpo = bits & 0x7FFFFFFF
    sig = sinal << 15
    if corpo == 0:
        return sig
    e = corpo >> 23
    m = corpo & 0x7FFFFF
    if e == 0:
        return sig
    if e == 255:
        return sig | 0x7C00
    e32 = e - 127
    S = (1 << 23) + m
    if e32 > 15:
        return sig | 0x7BFF
    if e32 >= -14:
        q = round_shift_even(S, 13)
        ee = e - 112
        if q >= 2048:
            q //= 2
            ee += 1
        if ee >= 31:
            return sig | 0x7BFF
        return sig | (ee << 10) | (q - 1024)
    if e32 >= -25:
        return sig | round_shift_even(S, -e32 - 1)
    return sig


def f16_to_f32_bits(h: int) -> int:
    sinal = h >> 15
    corpo = h & 0x7FFF
    sig = sinal << 31
    if corpo == 0:
        return sig
    e = corpo >> 10
    m = corpo & 1023
    if e == 0:
        mm = m
        k = 0
        while mm < 1024:
            mm *= 2
            k += 1
        return sig | ((113 - k) << 23) | ((mm - 1024) << 13)
    return sig | ((e + 112) << 23) | (m << 13)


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
                idx_bytes=idx_bytes, val_bytes=val_bytes, header=f)


def select_outliers_flat(absbits: np.ndarray, k: int) -> np.ndarray:
    n = absbits.size
    if k <= 0:
        return np.zeros(0, dtype=np.int64)
    nz_count = int(np.count_nonzero(absbits))
    if nz_count == 0:
        return np.zeros(0, dtype=np.int64)
    if nz_count <= k:
        return np.flatnonzero(absbits != 0).astype(np.int64)
    kth = int(np.partition(absbits, n - k)[n - k])
    gt = np.flatnonzero(absbits > kth)
    need = k - gt.size
    eq = np.flatnonzero(absbits == kth)[:need]
    sel = np.concatenate([gt, eq])
    sel.sort()
    return sel.astype(np.int64)


def pack_ref(w: np.ndarray, bits: int, group: int, frac_bps: int, fp16: bool) -> Tuple[bytes, Dict[str, Any]]:
    n = int(w.size)
    qmax = 7 if bits == 4 else 1
    qmaxf = 7.0 if bits == 4 else 1.0
    groups = (n + group - 1) // group
    w_view = np.asarray(w)
    w32 = w_view.view(np.uint32)
    absbits = w32 & np.uint32(0x7FFFFFFF)
    if int(absbits.max()) > 0x7F7FFFFF:
        raise ValueError("non-finite")
    k = min(n, (n * frac_bps + 9999) // 10000)
    idx = select_outliers_flat(absbits, k)
    out_count = int(idx.size)
    is_out = np.zeros(n, dtype=np.bool_)
    if out_count:
        is_out[idx] = True
    scales = np.zeros(groups, dtype=np.uint32)
    zero = np.zeros(groups, dtype=np.bool_)
    packed_parts: List[bytes] = []
    zero_codes_at_outliers = 0
    chunk_groups = 4096 if group == 128 else 8192
    full_groups = n // group
    qmap_size = 1 << bits
    g0 = 0
    while g0 < full_groups:
        g1 = min(full_groups, g0 + chunk_groups)
        ng = g1 - g0
        start = g0 * group
        end = g1 * group
        seg_u32 = w32[start:end].astype(np.uint32, copy=True)
        ab = seg_u32 & np.uint32(0x7FFFFFFF)
        outmask = is_out[start:end].reshape(ng, group)
        ab2 = ab.reshape(ng, group)
        ab_eff = np.where(outmask, np.uint32(0), ab2)
        mx = ab_eff.max(axis=1)
        mxv = f32_to_f64_arr(mx)
        esc64 = mxv / qmaxf
        scale32 = esc64.astype(np.float32)
        sb = scale32.view(np.uint32).copy()
        zc = (sb & np.uint32(0x7FFFFFFF)) == 0
        sb[zc] = 0
        scales[g0:g1] = sb
        zero[g0:g1] = zc
        sval = f32_to_f64_arr(sb)
        inv = np.zeros(ng, dtype=np.float64)
        nz = ~zc
        inv[nz] = 1.0 / sval[nz]
        w64 = f32_to_f64_arr(seg_u32).reshape(ng, group)
        a = np.abs(w64)
        ratio = a * inv[:, None]
        qa = np.trunc(ratio + 0.5)
        qa = np.minimum(qa, float(qmax))
        q = np.where(w64 < 0.0, -qa, qa)
        code = np.where(q < 0, q + qmap_size, q).astype(np.int64)
        code = np.where(outmask | ((ab2 & np.uint32(0x7FFFFFFF)) == 0), 0, code)
        code[zc] = 0
        if out_count:
            zero_codes_at_outliers += int(np.count_nonzero(code[outmask]))
        c_u8 = code.astype(np.uint8)
        if bits == 4:
            c2 = c_u8.reshape(ng, group // 2, 2)
            pk = (c2[:, :, 0] + (c2[:, :, 1] << 4)).astype(np.uint8)
        else:
            c4 = c_u8.reshape(ng, group // 4, 4)
            pk = (c4[:, :, 0] + (c4[:, :, 1] << 2) + (c4[:, :, 2] << 4) + (c4[:, :, 3] << 6)).astype(np.uint8)
        sel = pk[nz]
        packed_parts.append(sel.tobytes())
        g0 = g1
    if n % group != 0:
        g = full_groups
        start = g * group
        seg_u32 = w32[start:n].astype(np.uint32)
        lg = n - start
        outmask = is_out[start:n]
        ab = seg_u32 & np.uint32(0x7FFFFFFF)
        ab_eff = np.where(outmask, np.uint32(0), ab)
        mx = int(ab_eff.max()) if lg else 0
        if mx != 0:
            sb = f64_to_f32_bits(f32_bits_to_f64(mx) / qmaxf)
            if (sb & 0x7FFFFFFF) == 0:
                zero[g] = True
            else:
                scales[g] = sb
                sval = f32_bits_to_f64(sb)
                inv = 1.0 / sval
                w64 = f32_to_f64_arr(seg_u32)
                a = np.abs(w64)
                qa = np.trunc(a * inv + 0.5)
                qa = np.minimum(qa, float(qmax))
                q = np.where(w64 < 0.0, -qa, qa)
                code = np.where(q < 0, q + qmap_size, q).astype(np.int64)
                code = np.where(outmask | ((ab & np.uint32(0x7FFFFFFF)) == 0), 0, code)
                zero_codes_at_outliers += int(np.count_nonzero(code[outmask]))
                lb = (lg * bits + 7) // 8
                buf = bytearray(lb)
                for j in range(lg):
                    c = int(code[j])
                    if c:
                        if bits == 4:
                            buf[j // 2] += c * (16 if (j & 1) else 1)
                        else:
                            buf[j // 4] += c * (1 << (2 * (j & 3)))
                packed_parts.append(bytes(buf))
        else:
            zero[g] = True
    packed = b"".join(packed_parts)
    idx_bytes = idx.astype("<u4").tobytes() if out_count else b""
    if fp16:
        val_bytes = b"".join(struct.pack("<H", f32_to_f16_bits(int(w32[i]))) for i in idx)
    else:
        val_bytes = w32[idx].astype("<u4").tobytes() if out_count else b""
    scale_bytes = scales.astype("<u4").tobytes()
    bitmap = bytearray((groups + 7) // 8)
    for g in np.flatnonzero(zero):
        bitmap[int(g) // 8] |= 1 << (int(g) % 8)
    payload = scale_bytes + bytes(bitmap) + packed + idx_bytes + val_bytes
    total = HEADER + len(payload)
    chk = zlib.adler32(payload) & 0xFFFFFFFF
    hdr = struct.pack("<19I", MAGIC, 1, bits, group, n, out_count, frac_bps, 1 if fp16 else 0,
                      groups, int(zero.sum()), len(scale_bytes), len(bitmap), len(packed),
                      len(idx_bytes), len(val_bytes), len(payload), total, 0, chk)
    data = hdr + bytes(HEADER - len(hdr)) + payload
    meta = dict(idx=idx, out_count=out_count, k=k, zero_count=int(zero.sum()), zeros=zero,
                packed_bytes=len(packed), scale_bytes=len(scale_bytes), bitmap_bytes=len(bitmap),
                total_bytes=total, zero_codes_at_outliers=zero_codes_at_outliers, scales=scales)
    return data, meta


def decode_ref(data: bytes) -> np.ndarray:
    c = parse_cartridge(data)
    bits = c["bits"]; group = c["group"]; n = c["n"]; groups = c["groups"]
    fp16 = c["fp16"]
    scales = c["scales"]; bmp = c["bitmap"]; packed = c["packed"]
    zero = np.zeros(groups, dtype=np.bool_)
    for g in range(groups):
        if (bmp[g // 8] >> (g % 8)) & 1:
            zero[g] = True
    out = np.zeros(n, dtype=np.uint32)
    qmap_size = 1 << bits
    q_signed = np.arange(qmap_size, dtype=np.int64)
    q_signed = np.where(q_signed >= qmap_size // 2, q_signed - qmap_size, q_signed)
    full_groups = n // group
    fb = group * bits // 8
    nz_full = np.flatnonzero(~zero[:full_groups])
    pb = np.frombuffer(packed, dtype=np.uint8)
    needed = int(nz_full.size) * fb
    if needed > pb.size:
        raise ValueError("packed truncated")
    chunk = 4096 if group == 128 else 8192
    pos = 0
    out_groups = out[:full_groups * group].reshape(full_groups, group)
    for p0 in range(0, nz_full.size, chunk):
        gs = nz_full[p0:p0 + chunk]
        ng = gs.size
        bytes_seg = pb[pos:pos + ng * fb].reshape(ng, fb)
        pos += ng * fb
        if bits == 4:
            lo = bytes_seg & np.uint8(15)
            hi = bytes_seg >> 4
            codes = np.empty((ng, group), dtype=np.uint8)
            codes[:, 0::2] = lo
            codes[:, 1::2] = hi
        else:
            codes = np.empty((ng, fb, 4), dtype=np.uint8)
            codes[:, :, 0] = bytes_seg & np.uint8(3)
            codes[:, :, 1] = (bytes_seg >> 2) & np.uint8(3)
            codes[:, :, 2] = (bytes_seg >> 4) & np.uint8(3)
            codes[:, :, 3] = (bytes_seg >> 6) & np.uint8(3)
            codes = codes.reshape(ng, fb * 4)
        qv = q_signed[codes].astype(np.float64)
        sv = f32_to_f64_arr(scales[gs])
        prod = qv * sv[:, None]
        bits32 = prod.astype(np.float32).view(np.uint32)
        out_groups[gs] = bits32
    if n % group != 0:
        g = full_groups
        start = g * group
        lg = n - start
        if not zero[g]:
            sb = int(scales[g])
            sval = f32_bits_to_f64(sb)
            lb = (lg * bits + 7) // 8
            seg = pb[pos:pos + lb]
            pos += lb
            tab = []
            for cc in range(qmap_size):
                q = cc - qmap_size if cc >= qmap_size // 2 else cc
                tab.append(f64_to_f32_bits(float(q) * sval))
            for j in range(lg):
                b = int(seg[j // 2 if bits == 4 else j // 4])
                if bits == 4:
                    cc = (b >> (4 * (j & 1))) & 15
                else:
                    cc = (b >> (2 * (j & 3))) & 3
                out[start + j] = tab[cc]
    idx = c["idx"]; vals = c["vals"]
    if idx.size:
        if fp16:
            bitvals = np.array([f16_to_f32_bits(int(h)) for h in vals], dtype=np.uint32)
        else:
            bitvals = vals.astype(np.uint32)
        out[idx] = bitvals
    return out


def metrics_ref_from_dec(wf32: np.ndarray, dec_bits: np.ndarray, chunk: int = 262144) -> Dict[str, float]:
    n = int(wf32.size)
    err2 = sw2 = sh2 = dot = 0.0
    lin = 0.0
    for s in range(0, n, chunk):
        e = min(n, s + chunk)
        w64 = np.asarray(wf32[s:e]).astype(np.float64)
        d64 = f32_to_f64_arr(np.asarray(dec_bits[s:e]))
        d = w64 - d64
        err2 += float(np.sum(d * d))
        sw2 += float(np.sum(w64 * w64))
        sh2 += float(np.sum(d64 * d64))
        dot += float(np.sum(w64 * d64))
        lin = max(lin, float(np.max(np.abs(d))))
    return dict(rmse=math.sqrt(err2 / n), lin=lin,
                cos=(dot / math.sqrt(sw2 * sh2)) if sw2 > 0.0 and sh2 > 0.0 else 0.0,
                relfro=math.sqrt(err2 / sw2) if sw2 > 0.0 else 0.0,
                err2=err2, sw2=sw2, sh2=sh2, dot=dot)


def naive_uniform_metrics(wf32: np.ndarray, bits: int, group: int, chunk_groups: int = 1024) -> Dict[str, float]:
    n = int(wf32.size)
    qmax = 7 if bits == 4 else 1
    qmaxf = 7.0 if bits == 4 else 1.0
    err2 = sw2 = sh2 = dot = 0.0
    lin = 0.0
    ng_total = (n + group - 1) // group
    for g0 in range(0, ng_total, chunk_groups):
        s = g0 * group
        e = min(n, (g0 + chunk_groups) * group)
        seg = np.asarray(wf32[s:e])
        m = seg.size
        w64 = seg.astype(np.float64)
        ab = seg.view(np.uint32) & np.uint32(0x7FFFFFFF)
        ng = (m + group - 1) // group
        pad = ng * group - m
        if pad:
            ab = np.concatenate([ab, np.zeros(pad, dtype=np.uint32)])
            w64p = np.concatenate([w64, np.zeros(pad, dtype=np.float64)])
        else:
            w64p = w64
        ab2 = ab.reshape(ng, group)
        w2 = w64p.reshape(ng, group)
        mx = ab2.max(axis=1)
        sb = np.zeros(ng, dtype=np.uint32)
        nz = mx != 0
        if np.any(nz):
            esc = f32_to_f64_arr(mx[nz]) / qmaxf
            sb[nz] = esc.astype(np.float32).view(np.uint32)
        scales = f32_to_f64_arr(sb)
        inv = np.zeros(ng, dtype=np.float64)
        inv[nz] = 1.0 / scales[nz]
        ratio = np.abs(w2) * inv[:, None]
        q = np.trunc(ratio + 0.5)
        q = np.minimum(q, float(qmax))
        q = np.where(w2 < 0.0, -q, q)
        prod = q * scales[:, None]
        deq = prod.astype(np.float32).astype(np.float64).reshape(-1)[:m]
        d = w64 - deq
        err2 += float(np.sum(d * d))
        sw2 += float(np.sum(w64 * w64))
        sh2 += float(np.sum(deq * deq))
        dot += float(np.sum(w64 * deq))
        lin = max(lin, float(np.max(np.abs(d))))
    return dict(rmse=math.sqrt(err2 / n), lin=lin,
                cos=(dot / math.sqrt(sw2 * sh2)) if sw2 > 0.0 and sh2 > 0.0 else 0.0,
                relfro=math.sqrt(err2 / sw2) if sw2 > 0.0 else 0.0,
                err2=err2, sw2=sw2, sh2=sh2, dot=dot)


# ---------------------------------------------------------------------------
# Helpers: matrix generation, safe_runner bridge, parsing
# ---------------------------------------------------------------------------

def write_heavy_matrix(path: Path, n_side: int, seed: int) -> Tuple[np.ndarray, int]:
    rng = np.random.default_rng(seed)
    t0 = time.time()
    with path.open("wb", buffering=1024 * 1024) as fh:
        rows = 128
        for r0 in range(0, n_side, rows):
            r = min(rows, n_side - r0)
            chunk = (rng.standard_t(3.0, size=(r, n_side)) * 0.02).astype("<f4")
            fh.write(chunk.tobytes())
    rng2 = np.random.default_rng(seed + 1)
    nn = n_side * n_side
    idx = np.sort(rng2.choice(nn, SUPER_COUNT, replace=False)).astype(np.int64)
    mags = (8.0 + 32.0 * rng2.random(SUPER_COUNT)).astype(np.float32)
    signs = np.where(rng2.random(SUPER_COUNT) < 0.5, -1.0, 1.0).astype(np.float32)
    vals = mags * signs
    with path.open("r+b") as fh:
        for i, v in zip(idx, vals):
            fh.seek(int(i) * 4)
            fh.write(np.float32(v).tobytes())
    return idx, int(round(time.time() - t0))


def parse_info_line(line: str) -> Dict[str, Any]:
    parts = line.strip().split()
    if parts and parts[0] == "INFO":
        parts = parts[1:]
    if parts and parts[0] == "ERRO":
        return {"erro": int(parts[1])}
    out: Dict[str, Any] = {}
    i = 0
    while i + 1 < len(parts):
        out[parts[i]] = int(parts[i + 1])
        i += 2
    return out


def parse_metrics_line(line: str) -> Dict[str, float]:
    parts = line.strip().split()
    if parts and parts[0] == "MEDIR":
        parts = parts[1:]
    if parts and parts[0] == "ERRO":
        return {"erro": float(parts[1])}
    out: Dict[str, float] = {}
    i = 0
    while i + 1 < len(parts):
        out[parts[i]] = float(parts[i + 1])
        i += 2
    return out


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


def line_of(so: str, prefix: str) -> str:
    for line in so.splitlines():
        if line.startswith(prefix):
            return line.strip()
    return ""


def fix_checksum(data: bytearray) -> None:
    chk = zlib.adler32(bytes(data[HEADER:])) & 0xFFFFFFFF
    data[72:76] = struct.pack("<I", chk)


def mp_f32_to_mpf(bits: int, mp: Any) -> Any:
    s = mp.mpf(-1) if (bits >> 31) else mp.mpf(1)
    corpo = bits & 0x7FFFFFFF
    if corpo == 0:
        return mp.mpf(0)
    e = corpo >> 23
    m = corpo & 0x7FFFFF
    if e == 0:
        return s * mp.mpf(m) * mp.power(2, -149)
    return s * mp.mpf((1 << 23) + m) * mp.power(2, e - 150)


# ---------------------------------------------------------------------------
# Verification phases
# ---------------------------------------------------------------------------

def process_full_config(cfg: Dict[str, Any], heavy_path: Path, w: np.ndarray, super_idx: np.ndarray,
                        weights_dir: Path, runner: Runner, bench_exe: Path,
                        need: Any, errors: Dict[str, float],
                        mp_sample_indices: Optional[np.ndarray]) -> Dict[str, Any]:
    cid = cfg["id"]; bits = cfg["bits"]; group = cfg["group"]; frac = cfg["frac"]; fp16 = cfg["fp16"]
    n = int(w.size)
    rec: Dict[str, Any] = {"id": cid, "bits": bits, "group": group, "frac_bps": frac, "fp16": bool(fp16)}
    cart_path = weights_dir / f"cart_{cid}.axq"
    dec_path = weights_dir / f"dec_{cid}.f32"
    for p in (cart_path, dec_path):
        if p.exists():
            p.unlink()
    rc, so, tail, meta = runner.run_axia(
        bench_exe, ["pack", str(heavy_path), str(cart_path), str(bits), str(group), str(frac), "1" if fp16 else "0"],
        f"m01b-pack-{cid}", 300)
    pline = line_of(so, "PACK ")
    pack_ret = int(pline.split()[1]) if pline else -999
    rec["pack_rc"] = rc
    rec["pack_meta_status"] = meta.get("status")
    rec["pack_elapsed_s"] = meta.get("elapsed_s")
    rec["pack_rss_bytes"] = int(meta.get("max_child_rss_bytes", 0) or 0)
    rec["pack_ret"] = pack_ret
    need(rc == 0 and meta.get("status") == "OK" and cart_path.is_file() and pack_ret == cart_path.stat().st_size,
         f"{cid}: pack failed rc={rc} ret={pack_ret} tail={tail[-200:]}")
    if not cart_path.is_file():
        rec["ok"] = False
        return rec
    cart_data = cart_path.read_bytes()
    rec["total_bytes"] = len(cart_data)
    try:
        parsed = parse_cartridge(cart_data)
        rec["header_ok"] = True
    except Exception as exc:
        need(False, f"{cid}: parse cartridge failed: {exc}")
        rec["ok"] = False
        return rec
    rec["checksum_ok"] = True
    rec["n_header"] = parsed["n"]
    rec["out_count"] = parsed["out_count"]
    rec["groups"] = parsed["groups"]
    rec["zero_groups"] = parsed["zeros"]
    rec["scale_bytes"] = parsed["scale_bytes"]
    rec["bitmap_bytes"] = parsed["bitmap_bytes"]
    rec["packed_bytes"] = parsed["packed_bytes"]
    rec["idx_bytes"] = parsed["idx_bytes"]
    rec["val_bytes"] = parsed["val_bytes"]
    rec["payload_bytes"] = parsed["payload_bytes"]

    # info builtin must agree with the independent header parse
    rc_i, so_i, tail_i, meta_i = runner.run_axia(bench_exe, ["info", str(cart_path)], f"m01b-info-{cid}", 120)
    info_line = line_of(so_i, "INFO ")
    info = parse_info_line(info_line)
    rec["info_ok"] = (
        rc_i == 0 and meta_i.get("status") == "OK" and "erro" not in info
        and info.get("n") == parsed["n"] and info.get("bits") == bits and info.get("grupo") == group
        and info.get("frac") == frac and info.get("fp16") == (1 if fp16 else 0)
        and info.get("out") == parsed["out_count"] and info.get("groups") == parsed["groups"]
        and info.get("zeros") == parsed["zeros"] and info.get("scales") == parsed["scale_bytes"]
        and info.get("bitmap") == parsed["bitmap_bytes"] and info.get("packed") == parsed["packed_bytes"]
        and info.get("idxbytes") == parsed["idx_bytes"] and info.get("valbytes") == parsed["val_bytes"]
        and info.get("payload") == parsed["payload_bytes"] and info.get("total") == parsed["total_bytes"]
        and info.get("checksum") == parsed["checksum"]
    )
    need(rec["info_ok"], f"{cid}: info mismatch info={info} hdr={parsed['header']} tail={tail_i[-200:]}")

    # Independent reference pack must be byte-identical.
    ref_data, meta_ref = pack_ref(w, bits, group, frac, fp16)
    pack_eq = ref_data == cart_data
    rec["pack_bit_exact"] = bool(pack_eq)
    if not pack_eq:
        fd = next((k for k, (a, b) in enumerate(zip(cart_data, ref_data)) if a != b), min(len(cart_data), len(ref_data)))
        rec["pack_first_diff"] = fd
        need(False, f"{cid}: packed bytes differ at {fd} (len {len(cart_data)} vs {len(ref_data)})")
    rec["ref_total_bytes"] = len(ref_data)
    del ref_data
    gc.collect()

    # Outlier table checks.
    idx = meta_ref["idx"]
    expected_k = min(n, (n * frac + 9999) // 10000)
    nz_count = int(np.count_nonzero(np.asarray(w).view(np.uint32) & np.uint32(0x7FFFFFFF)))
    expected_count = min(expected_k, nz_count)
    rec["out_count_expected"] = expected_count
    rec["out_frac_actual"] = parsed["out_count"] / n
    rec["outlier_indices_exact"] = bool(parsed["out_count"] == idx.size and np.array_equal(parsed["idx"], idx))
    rec["outlier_indices_sorted"] = bool(idx.size <= 1 or np.all(np.diff(idx) > 0))
    rec["outlier_codes_zero"] = int(meta_ref["zero_codes_at_outliers"])
    rec["superweights_in_outliers"] = int(np.intersect1d(idx, super_idx).size) if idx.size else 0
    rec["superweights_total"] = int(super_idx.size)
    rec["zero_groups_ref"] = int(meta_ref["zero_count"])
    w32 = np.asarray(w).view(np.uint32)
    if parsed["out_count"] > 0:
        orig_bits = w32[idx].astype(np.uint32)
        if fp16:
            orig_f32 = orig_bits.view(np.float32)
            np_half = orig_f32.astype(np.float16).view(np.uint16).astype(np.uint32)
            rec["outlier_value_bytes_match_ref"] = bool(np.array_equal(parsed["vals"], np_half))
            rec["fp16_numpy_mismatches"] = int(np.count_nonzero(parsed["vals"] != np_half))
            expected_dec = np.array([f16_to_f32_bits(int(h)) for h in parsed["vals"]], dtype=np.uint32)
        else:
            rec["outlier_value_bytes_match_ref"] = bool(np.array_equal(parsed["vals"], orig_bits))
            rec["fp16_numpy_mismatches"] = 0
            expected_dec = orig_bits.astype(np.uint32)
    else:
        rec["outlier_value_bytes_match_ref"] = True
        rec["fp16_numpy_mismatches"] = 0
        expected_dec = np.zeros(0, dtype=np.uint32)
    need(rec["outlier_indices_exact"] and rec["outlier_indices_sorted"], f"{cid}: outlier indices differ from independent selection")
    need(rec["outlier_codes_zero"] == 0, f"{cid}: nonzero quantized code at outlier positions")
    need(rec["outlier_value_bytes_match_ref"], f"{cid}: outlier value table mismatch")
    need(rec["superweights_in_outliers"] == SUPER_COUNT, f"{cid}: superweights caught {rec['superweights_in_outliers']}/{SUPER_COUNT}")

    # Axia decode: ref decode from cartridge bytes vs Axia decoded file.
    rc_u, so_u, tail_u, meta_u = runner.run_axia(bench_exe, ["unpack", str(cart_path), str(dec_path)], f"m01b-unpack-{cid}", 300)
    uline = line_of(so_u, "UNPACK ")
    unpack_ret = int(uline.split()[1]) if uline else -999
    ref_dec = decode_ref(cart_data)
    decode_eq = False
    decoded_outlier_ok = False
    if dec_path.is_file() and unpack_ret == n * 4:
        dec_mm = np.memmap(dec_path, dtype="<u4", mode="r")
        try:
            decode_eq = bool(np.array_equal(np.asarray(dec_mm), ref_dec))
            if parsed["out_count"] > 0:
                decoded_outlier_ok = bool(np.array_equal(np.asarray(dec_mm)[parsed["idx"]], expected_dec))
        finally:
            mm = getattr(dec_mm, "_mmap", None)
            if mm is not None:
                mm.close()
            del dec_mm
    rec["unpack_ret"] = unpack_ret
    rec["decode_bit_exact"] = decode_eq
    rec["decoded_outliers_exact"] = decoded_outlier_ok
    need(rc_u == 0 and meta_u.get("status") == "OK" and unpack_ret == n * 4 and decode_eq,
         f"{cid}: unpack mismatch rc={rc_u} ret={unpack_ret} eq={decode_eq} tail={tail_u[-200:]}")
    need(decoded_outlier_ok, f"{cid}: decoded outlier values not exact at outlier positions")
    rec["decoded_sha256"] = hashlib.sha256(ref_dec.astype("<u4").tobytes()).hexdigest()

    # Optional mpmath exact dequantization sample on the cartridge.
    if mp_sample_indices is not None:
        import mpmath as mp
        mp.mp.dps = MPMATH_DPS
        mism = 0
        checked = 0
        packed = parsed["packed"]
        bytes_per_group = group * bits // 8
        outlier_set = set(int(x) for x in parsed["idx"][:64])  # small membership aid
        idx_list = [int(x) for x in parsed["idx"]]
        def is_out(val: int, arr: List[int]) -> Optional[int]:
            import bisect
            pos = bisect.bisect_left(arr, val)
            if pos < len(arr) and arr[pos] == val:
                return pos
            return None
        for raw_i in mp_sample_indices:
            oi = int(raw_i)
            poso = is_out(oi, idx_list)
            if poso is not None:
                if fp16:
                    h = int(parsed["vals"][poso])
                    expected = f16_to_f32_bits(h)
                else:
                    expected = int(parsed["vals"][poso])
            else:
                g = oi // group
                j = oi % group
                if (parsed["bitmap"][g // 8] >> (g % 8)) & 1:
                    expected = 0
                else:
                    b = int(packed[g * bytes_per_group + (j // 2 if bits == 4 else j // 4)])
                    if bits == 4:
                        cc = (b >> (4 * (j & 1))) & 15
                        q = cc - 16 if cc >= 8 else cc
                    else:
                        cc = (b >> (2 * (j & 3))) & 3
                        q = cc - 4 if cc >= 2 else cc
                    scale_bits = int(parsed["scales"][g])
                    val_mp = mp.mpf(q) * mp_f32_to_mpf(scale_bits, mp)
                    prod_float = float(val_mp)
                    if mp.mpf(prod_float) != val_mp:
                        mism += 1
                    expected = f64_to_f32_bits(prod_float)
            got = int(ref_dec[oi])
            checked += 1
            if got != expected:
                mism += 1
        rec["mpmath_sample_checked"] = checked
        rec["mpmath_sample_mismatches"] = mism
        need(checked == len(mp_sample_indices) and mism == 0, f"{cid}: mpmath sample mismatches {mism}/{checked}")

    # Axia metrics vs NumPy FP64 reference.
    rc_m, so_m, tail_m, meta_m = runner.run_axia(bench_exe, ["medir", str(heavy_path), str(cart_path)], f"m01b-medir-{cid}", 300)
    mline = line_of(so_m, "MEDIR ")
    met_axia = parse_metrics_line(mline)
    met_ref = metrics_ref_from_dec(w, ref_dec)
    keys = ["rmse", "lin", "cos", "relfro", "err2", "sw2", "sh2", "dot"]
    mdiff: Dict[str, float] = {}
    ok_m = rc_m == 0 and meta_m.get("status") == "OK" and "erro" not in met_axia
    if ok_m:
        for k in keys:
            if k not in met_axia:
                ok_m = False
                break
            d = abs(met_axia[k] - met_ref[k])
            if not math.isfinite(d):
                ok_m = False
                d = 1e300
            mdiff[k] = d
    rec["metrics_axia"] = {k: met_axia.get(k) for k in keys}
    rec["metrics_ref"] = {k: met_ref[k] for k in keys}
    rec["metric_abs_diff"] = mdiff
    rec["metrics_ok"] = bool(ok_m and all(mdiff.get(k, 1e9) < 1e-9 for k in ("rmse", "lin", "cos", "relfro")))
    if ok_m:
        rel_sums = {k: (mdiff[k] / max(1.0, abs(met_ref[k]))) for k in ("err2", "sw2", "sh2", "dot")}
        rec["sum_relative_diff"] = rel_sums
    else:
        rec["sum_relative_diff"] = {}
    need(rec["metrics_ok"], f"{cid}: metrics mismatch rc={rc_m} mdiff={mdiff} tail={tail_m[-200:]}")
    need(ok_m and all(v < 1e-9 for v in rec.get("sum_relative_diff", {"x": 1.0}).values()),
         f"{cid}: compensated sums differ: {rec.get('sum_relative_diff')}")
    if ok_m:
        for k in ("rmse", "lin", "cos", "relfro"):
            errors[f"{cid}_{k}"] = float(mdiff[k])
    rec["ok"] = bool(rec.get("pack_bit_exact") and decode_eq and rec["metrics_ok"] and rec["info_ok"])
    del ref_dec
    gc.collect()
    return rec


def mpmath_small_test(weights_dir: Path, runner: Runner, bench_exe: Path, need: Any,
                      errors: Dict[str, float]) -> Dict[str, Any]:
    import mpmath as mp
    mp.mp.dps = MPMATH_DPS
    n_small = 2048
    rng = np.random.default_rng(424242)
    arr = (rng.standard_t(3.0, size=n_small) * 0.05).astype(np.float32)
    sidx = np.array([17, 333, 700, 1024, 1500, 1777, 1999, 2040], dtype=np.int64)
    arr[sidx] = np.array([7.5, -12.25, 20.0, -8.75, 15.5, -30.0, 11.0, -6.25], dtype=np.float32)
    fpath = weights_dir / "small_mpmath.f32"
    arr.astype("<f4").tofile(fpath)
    out: Dict[str, Any] = {"n": n_small, "configs": {}}
    for cid, bits, group, frac, fp16 in [("q4_small_f32", 4, 64, 50, False), ("q2_small_f16", 2, 64, 10, True)]:
        cart = weights_dir / f"small_{cid}.axq"
        dec = weights_dir / f"small_{cid}.dec.f32"
        for p in (cart, dec):
            if p.exists():
                p.unlink()
        ref_data, meta_ref = pack_ref(arr, bits, group, frac, fp16)
        rc, so, tail, meta = runner.run_axia(bench_exe, ["pack", str(fpath), str(cart), str(bits), str(group), str(frac), "1" if fp16 else "0"], f"m01b-mp-{cid}-pack", 120)
        got = cart.read_bytes() if cart.exists() else b""
        pack_eq = got == ref_data
        meta_ok = rc == 0 and meta.get("status") == "OK"
        rc2, so2, tail2, meta2 = runner.run_axia(bench_exe, ["unpack", str(cart), str(dec)], f"m01b-mp-{cid}-unpack", 120)
        dec_bits = np.fromfile(dec, dtype="<u4") if dec.exists() else np.zeros(0, dtype=np.uint32)
        ref_dec = decode_ref(ref_data)
        dec_eq = bool(dec_bits.size == n_small and np.array_equal(dec_bits, ref_dec))
        rc3, so3, tail3, meta3 = runner.run_axia(bench_exe, ["medir", str(fpath), str(cart)], f"m01b-mp-{cid}-medir", 120)
        met_axia = parse_metrics_line(line_of(so3, "MEDIR "))
        # mpmath exact metrics at 120 dps
        w32 = arr.view(np.uint32)
        err2 = mp.mpf(0); sw2 = mp.mpf(0); sh2 = mp.mpf(0); dot = mp.mpf(0); lin = mp.mpf(0)
        for i in range(n_small):
            wv = mp_f32_to_mpf(int(w32[i]), mp)
            dv = mp_f32_to_mpf(int(ref_dec[i]), mp)
            dif = wv - dv
            err2 += dif * dif
            sw2 += wv * wv
            sh2 += dv * dv
            dot += wv * dv
            ad = abs(dif)
            if ad > lin:
                lin = ad
        nm = mp.mpf(n_small)
        mp_met = {
            "rmse": mp.sqrt(err2 / nm),
            "lin": lin,
            "cos": dot / mp.sqrt(sw2 * sh2) if sw2 > 0 and sh2 > 0 else mp.mpf(0),
            "relfro": mp.sqrt(err2 / sw2) if sw2 > 0 else mp.mpf(0),
        }
        np_met = metrics_ref_from_dec(arr, ref_dec)
        cdiff: Dict[str, float] = {}
        ok = meta_ok and pack_eq and rc2 == 0 and dec_eq and rc3 == 0 and meta3.get("status") == "OK" and "erro" not in met_axia
        if ok:
            for k in ("rmse", "lin", "cos", "relfro"):
                d_mp_axia = abs(mp.mpf(repr(met_axia[k])) - mp_met[k])
                d_mp_np = abs(mp.mpf(repr(np_met[k])) - mp_met[k])
                d_axia_np = abs(mp.mpf(repr(met_axia[k])) - mp.mpf(repr(np_met[k])))
                cdiff[k] = float(max(d_mp_axia, d_mp_np, d_axia_np))
                errors[f"mpmath_{cid}_{k}"] = float(d_mp_axia)
            need(all(v < 1e-9 for v in cdiff.values()), f"mpmath {cid}: diffs {cdiff}")
        need(ok, f"mpmath {cid}: pack_eq={pack_eq} dec_eq={dec_eq} rc={rc}/{rc2}/{rc3} tail={tail3[-200:]}")
        out["configs"][cid] = {
            "packed_bytes": len(ref_data),
            "out_count": meta_ref["out_count"],
            "zero_groups": meta_ref["zero_count"],
            "pack_bit_exact": bool(pack_eq),
            "decode_bit_exact": bool(dec_eq),
            "axia_metrics": {k: met_axia.get(k) for k in ("rmse", "lin", "cos", "relfro")},
            "mpmath_metrics": {k: float(mp_met[k]) for k in ("rmse", "lin", "cos", "relfro")},
            "numpy_metrics": {k: float(np_met[k]) for k in ("rmse", "lin", "cos", "relfro")},
            "max_abs_diff": cdiff,
            "passed": bool(ok and all(v < 1e-9 for v in cdiff.values())),
        }
    return out


def run_small_case(name: str, cases: List[Dict[str, Any]], weights_dir: Path, runner: Runner,
                   bench_exe: Path, need: Any, extra_check: Optional[Any] = None) -> Dict[str, Any]:
    """Each case: dict(arr, bits, group, frac, fp16, expect_success=True, expect_medir=bool)."""
    res: Dict[str, Any] = {"name": name, "passed": True, "subcases": 0, "pack_bytes_equal": 0,
                           "decode_equal": 0, "metrics_checked": 0, "failures": []}
    for ci, c in enumerate(cases):
        arr = np.ascontiguousarray(c["arr"], dtype=np.float32)
        bits = c["bits"]; group = c["group"]; frac = c["frac"]; fp16 = bool(c["fp16"])
        fpath = weights_dir / f"adv_{name}_{ci}.f32"
        cart = weights_dir / f"adv_{name}_{ci}.axq"
        dec = weights_dir / f"adv_{name}_{ci}.dec.f32"
        for p in (cart, dec):
            if p.exists():
                p.unlink()
        arr.astype("<f4").tofile(fpath)
        rc, so, tail, meta = runner.run_axia(
            bench_exe, ["pack", str(fpath), str(cart), str(bits), str(group), str(frac), "1" if fp16 else "0"],
            f"m01b-adv-{name}-{ci}-pack", 120)
        pline = line_of(so, "PACK ")
        pret = int(pline.split()[1]) if pline else -999
        res["subcases"] += 1
        if not c.get("expect_success", True):
            ok = rc == 0 and pret < 0 and not cart.exists()
            if not ok:
                res["failures"].append(f"case{ci}: expected rejection got rc={rc} ret={pret} exists={cart.exists()}")
            continue
        if rc != 0 or meta.get("status") != "OK" or not cart.exists() or pret != cart.stat().st_size:
            res["failures"].append(f"case{ci}: pack failed rc={rc} ret={pret} tail={tail[-200:]}")
            continue
        got = cart.read_bytes()
        ref_data, meta_ref = pack_ref(arr, bits, group, frac, fp16)
        if got != ref_data:
            fd = next((k for k, (a, b) in enumerate(zip(got, ref_data)) if a != b), min(len(got), len(ref_data)))
            res["failures"].append(f"case{ci}: pack bytes differ at {fd}")
        else:
            res["pack_bytes_equal"] += 1
        rc2, so2, tail2, meta2 = runner.run_axia(bench_exe, ["unpack", str(cart), str(dec)], f"m01b-adv-{name}-{ci}-unpack", 120)
        ref_dec = decode_ref(ref_data)
        if dec.exists():
            db = np.fromfile(dec, dtype="<u4")
            if db.size == arr.size and np.array_equal(db, ref_dec):
                res["decode_equal"] += 1
            else:
                res["failures"].append(f"case{ci}: decode differs")
        else:
            res["failures"].append(f"case{ci}: decode missing tail={tail2[-100:]}")
        if c.get("expect_medir", False):
            rc3, so3, tail3, meta3 = runner.run_axia(bench_exe, ["medir", str(fpath), str(cart)], f"m01b-adv-{name}-{ci}-medir", 120)
            met = parse_metrics_line(line_of(so3, "MEDIR "))
            if rc3 != 0 or meta3.get("status") != "OK" or "erro" in met:
                res["failures"].append(f"case{ci}: medir failed {met} tail={tail3[-100:]}")
            else:
                mref = metrics_ref_from_dec(arr, ref_dec)
                md = {k: abs(met.get(k, 1e9) - mref[k]) / max(1.0, abs(mref[k])) for k in ("rmse", "lin", "cos", "relfro")}
                if all(v <= 1e-9 for v in md.values()):
                    res["metrics_checked"] += 1
                else:
                    res["failures"].append(f"case{ci}: metrics differ {md}")
        if c.get("expect_zeros", False):
            pr = parse_cartridge(got)
            if not (pr["zeros"] == pr["groups"] and pr["packed_bytes"] == 0):
                res["failures"].append(f"case{ci}: expected all-zero blocks, header={pr['header']}")
        if c.get("check_finite", False):
            fvals = ref_dec.view(np.float32)
            if not np.all(np.isfinite(fvals)):
                res["failures"].append(f"case{ci}: decoded non-finite")
        if extra_check is not None:
            msg = extra_check(ci, c, got, ref_dec, ref_data)
            if msg:
                res["failures"].append(msg)
        for p in (fpath, cart, dec):
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass
    res["passed"] = len(res["failures"]) == 0
    need(res["passed"], f"adversarial {name}: {res['failures'][:3]}")
    return res


def corruption_checks(weights_dir: Path, runner: Runner, bench_exe: Path, need: Any) -> Dict[str, Any]:
    rng = np.random.default_rng(777)
    arr = (rng.standard_t(3.0, size=512) * 0.1).astype(np.float32)
    arr[10:74] = 0.0
    fpath = weights_dir / "corrupt_src.f32"
    base = weights_dir / "corrupt_base.axq"
    for p in (fpath, base):
        if p.exists():
            p.unlink()
    arr.astype("<f4").tofile(fpath)
    rc, so, tail, meta = runner.run_axia(bench_exe, ["pack", str(fpath), str(base), "4", "64", "50", "0"], "m01b-corrupt-pack", 120)
    need(rc == 0 and base.is_file(), f"corruption base pack failed: {tail[-200:]}")
    raw = bytearray(base.read_bytes())
    parsed = parse_cartridge(bytes(raw))
    variants: List[Tuple[str, bytearray]] = []
    d = bytearray(raw); d[0:4] = b"XXXX"; variants.append(("bad_magic", d))
    d = bytearray(raw); d[4:8] = struct.pack("<I", 2); variants.append(("bad_version", d))
    d = bytearray(raw); d[72:76] = struct.pack("<I", 0xDEADBEEF); variants.append(("bad_checksum", d))
    variants.append(("truncated", bytearray(raw[:-7])))
    variants.append(("trailing", bytearray(raw + b"Z")))
    d = bytearray(raw); d[16:20] = struct.pack("<I", 0); fix_checksum(d); variants.append(("bad_n_zero", d))
    d = bytearray(raw); d[12:16] = struct.pack("<I", 48); fix_checksum(d); variants.append(("bad_group", d))
    d = bytearray(raw); d[8:12] = struct.pack("<I", 3); fix_checksum(d); variants.append(("bad_bits", d))
    if parsed["out_count"] >= 2:
        idx_off = HEADER + parsed["scale_bytes"] + parsed["bitmap_bytes"] + parsed["packed_bytes"]
        d = bytearray(raw)
        i0 = struct.unpack_from("<I", d, idx_off)[0]
        i1 = struct.unpack_from("<I", d, idx_off + 4)[0]
        struct.pack_into("<I", d, idx_off, i1)
        struct.pack_into("<I", d, idx_off + 4, i0)
        fix_checksum(d)
        variants.append(("bad_index_order", d))
    if parsed["bitmap_bytes"] > 0:
        d = bytearray(raw)
        bmp_off = HEADER + parsed["scale_bytes"]
        d[bmp_off] = d[bmp_off] ^ 0x01
        fix_checksum(d)
        variants.append(("bad_bitmap_checksum_ok", d))
    rejected = 0
    results: Dict[str, str] = {}
    for vname, data in variants:
        vp = weights_dir / f"corrupt_{vname}.axq"
        outp = weights_dir / f"corrupt_{vname}.dec"
        for p in (vp, outp):
            if p.exists():
                p.unlink()
        vp.write_bytes(bytes(data))
        rc_i, so_i, tail_i, meta_i = runner.run_axia(bench_exe, ["info", str(vp)], f"m01b-corrupt-{vname}-info", 60)
        rci = line_of(so_i, "INFO ")
        rcu, so_u, tail_u, meta_u = runner.run_axia(bench_exe, ["unpack", str(vp), str(outp)], f"m01b-corrupt-{vname}-unpack", 60)
        ru = line_of(so_u, "UNPACK ")
        ur = int(ru.split()[1]) if ru else 0
        ok = rc_i == 0 and rci.startswith("INFO ERRO") and rcu == 0 and ur < 0 and not outp.exists()
        if ok:
            rejected += 1
        results[vname] = f"{rci} | {ru} | out={outp.exists()}"
        if not ok:
            need(False, f"corruption {vname} not rejected: info={rci} unpack={ru}")
        try:
            vp.unlink()
        except Exception:
            pass
    need(rejected == len(variants), f"corruption rejected {rejected}/{len(variants)}")
    return {"passed": rejected == len(variants), "variants": len(variants), "rejected": rejected, "details": results}


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--axia", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    repo = Path(args.repo).resolve()
    axia = Path(args.axia).resolve()
    out_path = Path(args.out).resolve()
    work = Path(tempfile.mkdtemp(prefix="axia-m01b-verify-"))
    weights = repo / "tmp_bench_weights" / "M-01B"
    weights.mkdir(parents=True, exist_ok=True)
    created: List[Path] = []
    failures: List[str] = []
    runner = Runner(repo, work)
    w_mm = None

    def need(cond: bool, msg: str) -> bool:
        if not cond:
            failures.append(msg)
        return bool(cond)

    try:
        bench_src = repo / "milestones" / "M-01B" / "bench.ax"
        bench_exe = work / ("bench" + (".exe" if os.name == "nt" else ""))
        comp = subprocess.run([str(axia), "build", str(bench_src), "-o", str(bench_exe)], cwd=str(repo),
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
        need(comp.returncode == 0 and bench_exe.is_file(), f"compile bench.ax failed: {comp.stdout} {comp.stderr}")

        # ---- Heavy-tail real matrix 4096x4096 + 500 super-weights ----
        heavy_path = weights / "heavy_4096.f32"
        created.append(heavy_path)
        super_idx, gen_s = write_heavy_matrix(heavy_path, 4096, MATRIX_SEED)
        need(heavy_path.stat().st_size == N * 4, f"heavy matrix size {heavy_path.stat().st_size} != {N*4}")
        heavy_sha = hashlib.sha256(heavy_path.read_bytes()).hexdigest()
        w_mm = np.memmap(heavy_path, dtype="<f4", mode="r")
        w = w_mm

        errors: Dict[str, float] = {}
        full_cfgs = [
            {"id": "q4_g64_o50_f32", "bits": 4, "group": 64, "frac": 50, "fp16": False},
            {"id": "q2_g64_o50_f32", "bits": 2, "group": 64, "frac": 50, "fp16": False},
            {"id": "q2_g64_o10_f16", "bits": 2, "group": 64, "frac": 10, "fp16": True},
            {"id": "q4_g32_o50_f32", "bits": 4, "group": 32, "frac": 50, "fp16": False},
            {"id": "q4_g128_o50_f32", "bits": 4, "group": 128, "frac": 50, "fp16": False},
        ]
        mp_sample = np.array([int(super_idx[i]) for i in range(0, SUPER_COUNT, 62)][:8] +
                             [((i * 131071 + 7919) % N) for i in range(120)], dtype=np.int64)
        mp_sample = np.unique(mp_sample)
        results: Dict[str, Any] = {}
        for cfg in full_cfgs:
            results[cfg["id"]] = process_full_config(
                cfg, heavy_path, w, super_idx, weights, runner, bench_exe, need, errors,
                mp_sample if cfg["id"] == "q4_g64_o50_f32" else None)
            gc.collect()
        need(all(r.get("ok") for r in results.values()), "one or more full configs failed checks")
        R = results

        # ---- Naive uniform quantization baselines (NumPy FP64, no outliers) ----
        naive_q4 = naive_uniform_metrics(w, 4, 64)
        naive_q2 = naive_uniform_metrics(w, 2, 64)

        # ---- mpmath 120 dps full-metric check on small real matrix ----
        mp_small = mpmath_small_test(weights, runner, bench_exe, need, errors)
        created += [weights / "small_mpmath.f32", weights / "small_q4_small_f32.axq", weights / "small_q2_small_f16.axq",
                    weights / "small_q4_small_f32.dec.f32", weights / "small_q2_small_f16.dec.f32"]

        # ---- Gate: packing ----
        q4 = R["q4_g64_o50_f32"]; q2 = R["q2_g64_o50_f32"]; q2f = R["q2_g64_o10_f16"]
        fp32_bytes = N * 4
        packing_gate = {
            "passed": bool(q4["pack_bit_exact"] and q2["pack_bit_exact"]
                           and q4["packed_bytes"] * 2 == N and q2["packed_bytes"] * 4 == N
                           and q4["total_bytes"] < fp32_bytes and q2["total_bytes"] < fp32_bytes),
            "fp32_bytes": fp32_bytes,
            "q4_packed_bytes": q4["packed_bytes"],
            "q2_packed_bytes": q2["packed_bytes"],
            "q4_weights_per_code_byte": N / q4["packed_bytes"],
            "q2_weights_per_code_byte": N / q2["packed_bytes"],
            "q4_total_bytes": q4["total_bytes"],
            "q2_total_bytes": q2["total_bytes"],
            "q4_total_compression_ratio": fp32_bytes / q4["total_bytes"],
            "q2_total_compression_ratio": fp32_bytes / q2["total_bytes"],
            "q4_pack_bit_exact": q4["pack_bit_exact"],
            "q2_pack_bit_exact": q2["pack_bit_exact"],
            "q2_fp16_outliers_pack_bit_exact": q2f["pack_bit_exact"],
            "q4_scale_bytes": q4["scale_bytes"],
            "q4_outlier_bytes": q4["idx_bytes"] + q4["val_bytes"],
            "all_pack_bit_exact": all(r["pack_bit_exact"] for r in results.values()),
        }

        # ---- Gate: groups ----
        g32 = R["q4_g32_o50_f32"]; g64 = R["q4_g64_o50_f32"]; g128 = R["q4_g128_o50_f32"]
        groups_gate = {
            "passed": bool(g32["groups"] == (N + 31) // 32 and g64["groups"] == (N + 63) // 64 and g128["groups"] == (N + 127) // 128
                           and g32["scale_bytes"] == g32["groups"] * 4 and g64["scale_bytes"] == g64["groups"] * 4 and g128["scale_bytes"] == g128["groups"] * 4
                           and len({g32["scale_bytes"], g64["scale_bytes"], g128["scale_bytes"]}) == 3
                           and g32["pack_bit_exact"] and g64["pack_bit_exact"] and g128["pack_bit_exact"]
                           and g32["decode_bit_exact"] and g64["decode_bit_exact"] and g128["decode_bit_exact"]
                           and all(g.get("metrics_ok") for g in (g32, g64, g128))),
            "group_32_groups": g32["groups"], "group_32_scale_bytes": g32["scale_bytes"], "group_32_rmse": g32["metrics_axia"]["rmse"],
            "group_64_groups": g64["groups"], "group_64_scale_bytes": g64["scale_bytes"], "group_64_rmse": g64["metrics_axia"]["rmse"],
            "group_128_groups": g128["groups"], "group_128_scale_bytes": g128["scale_bytes"], "group_128_rmse": g128["metrics_axia"]["rmse"],
            "group_32_packed_bytes": g32["packed_bytes"], "group_64_packed_bytes": g64["packed_bytes"], "group_128_packed_bytes": g128["packed_bytes"],
            "group_32_cos": g32["metrics_axia"]["cos"], "group_64_cos": g64["metrics_axia"]["cos"], "group_128_cos": g128["metrics_axia"]["cos"],
            "distinct_scale_counts": len({g32["scale_bytes"], g64["scale_bytes"], g128["scale_bytes"]}),
        }

        # ---- Gate: outliers ----
        out_cfgs = [q4, q2, q2f]
        outliers_gate = {
            "passed": bool(all(r["outlier_indices_exact"] and r["outlier_codes_zero"] == 0 for r in out_cfgs)
                           and all(r["superweights_in_outliers"] == SUPER_COUNT for r in out_cfgs)
                           and all(r["outlier_value_bytes_match_ref"] and r["fp16_numpy_mismatches"] == 0 for r in out_cfgs)
                           and all(r["decoded_outliers_exact"] for r in out_cfgs)),
            "q4_g64_outlier_count": q4["out_count"], "q4_g64_expected_count": q4["out_count_expected"],
            "q2_g64_outlier_count": q2["out_count"], "q2_g64_expected_count": q2["out_count_expected"],
            "q2_fp16_o10_outlier_count": q2f["out_count"], "q2_fp16_o10_expected_count": q2f["out_count_expected"],
            "q4_outlier_fraction": q4["out_frac_actual"], "q2_outlier_fraction": q2["out_frac_actual"],
            "q2_fp16_o10_outlier_fraction": q2f["out_frac_actual"],
            "superweights_caught_q4": q4["superweights_in_outliers"],
            "superweights_caught_q2": q2["superweights_in_outliers"],
            "superweights_caught_q2_fp16": q2f["superweights_in_outliers"],
            "zero_codes_at_outliers": int(q4["outlier_codes_zero"] + q2["outlier_codes_zero"] + q2f["outlier_codes_zero"]),
            "fp16_numpy_mismatches": int(q2f["fp16_numpy_mismatches"]),
            "fp16_outlier_bytes": q2f["val_bytes"],
            "fp32_outlier_bytes_q4": q4["val_bytes"],
            "q4_rmse_with_outliers": q4["metrics_axia"]["rmse"], "naive_q4_rmse": naive_q4["rmse"],
            "q2_rmse_with_outliers": q2["metrics_axia"]["rmse"], "naive_q2_rmse": naive_q2["rmse"],
            "q4_lin_with_outliers": q4["metrics_axia"]["lin"], "naive_q4_lin": naive_q4["lin"],
            "q2_lin_with_outliers": q2["metrics_axia"]["lin"], "naive_q2_lin": naive_q2["lin"],
            "q4_rmse_improvement": naive_q4["rmse"] / q4["metrics_axia"]["rmse"],
            "q2_rmse_improvement": naive_q2["rmse"] / q2["metrics_axia"]["rmse"],
            "q4_lin_improvement": naive_q4["lin"] / max(1e-30, q4["metrics_axia"]["lin"]),
            "q2_lin_improvement": naive_q2["lin"] / max(1e-30, q2["metrics_axia"]["lin"]),
            "outlier_bytes_share_q4": (q4["idx_bytes"] + q4["val_bytes"]) / q4["total_bytes"],
            "outlier_bytes_share_q2": (q2["idx_bytes"] + q2["val_bytes"]) / q2["total_bytes"],
        }
        outliers_gate["passed"] = bool(outliers_gate["passed"] and outliers_gate["q4_rmse_improvement"] > 1.0
                                       and outliers_gate["q2_rmse_improvement"] > 1.0
                                       and outliers_gate["q4_lin_improvement"] > 1.0 and outliers_gate["q2_lin_improvement"] > 1.0)

        # ---- Corruption probe (also used by cartridge + adversarial gates) ----
        corrupt = corruption_checks(weights, runner, bench_exe, need)
        created += [weights / "corrupt_src.f32", weights / "corrupt_base.axq"]

        # ---- Gate: cartridge ----
        cart_gate = {
            "passed": bool(all(r["header_ok"] and r["checksum_ok"] and r["decode_bit_exact"] for r in results.values())
                           and corrupt["passed"] and len(results) >= 5),
            "cartridges_verified": len(results),
            "headers_ok": sum(1 for r in results.values() if r["header_ok"]),
            "checksums_ok": sum(1 for r in results.values() if r["checksum_ok"]),
            "decode_bit_exact_configs": sum(1 for r in results.values() if r["decode_bit_exact"]),
            "pack_bit_exact_configs": sum(1 for r in results.values() if r["pack_bit_exact"]),
            "corruptions_rejected": corrupt["rejected"],
            "corruptions_tested": corrupt["variants"],
            "q4_total_bytes": q4["total_bytes"], "q2_total_bytes": q2["total_bytes"],
            "q2_fp16_total_bytes": q2f["total_bytes"],
            "magic_hex": f"0x{MAGIC:08x}", "header_bytes": HEADER,
            "q4_payload_checksum": parse_cartridge((weights / "cart_q4_g64_o50_f32.axq").read_bytes())["checksum"],
            "q2_payload_checksum": parse_cartridge((weights / "cart_q2_g64_o50_f32.axq").read_bytes())["checksum"],
            "corruption_details": corrupt["details"],
        }

        # ---- Gate: metrics ----
        max_metric_diff = 0.0
        for cid, r in results.items():
            for k in ("rmse", "lin", "cos", "relfro"):
                d = r["metric_abs_diff"].get(k, 1e9)
                max_metric_diff = max(max_metric_diff, float(d))
        mp_max = max(float(v) for v in errors.values()) if errors else 0.0
        q4_imp = naive_q4["rmse"] > q4["metrics_axia"]["rmse"] and naive_q4["lin"] > q4["metrics_axia"]["lin"] and naive_q4["cos"] < q4["metrics_axia"]["cos"]
        q2_imp = naive_q2["rmse"] > q2["metrics_axia"]["rmse"] and naive_q2["lin"] > q2["metrics_axia"]["lin"] and naive_q2["cos"] < q2["metrics_axia"]["cos"]
        metrics_gate = {
            "passed": bool(max_metric_diff < 1e-9 and mp_max < 1e-9 and q4_imp and q2_imp
                           and all(r["metrics_ok"] for r in results.values())
                           and all(v["passed"] for v in mp_small["configs"].values())),
            "max_metric_abs_diff_axia_vs_numpy": max_metric_diff,
            "max_error_vs_mpmath_all": mp_max,
            "q4_rmse": q4["metrics_axia"]["rmse"], "q4_lin": q4["metrics_axia"]["lin"],
            "q4_cos": q4["metrics_axia"]["cos"], "q4_relfro": q4["metrics_axia"]["relfro"],
            "naive_q4_rmse": naive_q4["rmse"], "naive_q4_lin": naive_q4["lin"],
            "naive_q4_cos": naive_q4["cos"], "naive_q4_relfro": naive_q4["relfro"],
            "q2_rmse": q2["metrics_axia"]["rmse"], "q2_lin": q2["metrics_axia"]["lin"],
            "q2_cos": q2["metrics_axia"]["cos"], "q2_relfro": q2["metrics_axia"]["relfro"],
            "naive_q2_rmse": naive_q2["rmse"], "naive_q2_lin": naive_q2["lin"],
            "naive_q2_cos": naive_q2["cos"], "naive_q2_relfro": naive_q2["relfro"],
            "q2_fp16_o10_rmse": q2f["metrics_axia"]["rmse"], "q2_fp16_o10_cos": q2f["metrics_axia"]["cos"],
            "q4_beats_naive_all": bool(q4_imp), "q2_beats_naive_all": bool(q2_imp),
            "q4_cos_gain_vs_naive": q4["metrics_axia"]["cos"] - naive_q4["cos"],
            "q2_cos_gain_vs_naive": q2["metrics_axia"]["cos"] - naive_q2["cos"],
            "mpmath": mp_small,
            "mpmath_sample_checked": q4.get("mpmath_sample_checked", 0),
            "mpmath_sample_mismatches": q4.get("mpmath_sample_mismatches", -1),
        }

        # ---- Adversarial cases ----
        adv_cases: List[Dict[str, Any]] = []
        rng = np.random.default_rng(2027)

        # 1. all-zero matrix: zero blocks, no payload, zero metrics
        zc = run_small_case("zeros", [
            {"arr": np.zeros(1024, dtype=np.float32), "bits": 4, "group": 64, "frac": 50, "fp16": False, "expect_zeros": True, "expect_medir": True},
            {"arr": np.zeros(1024, dtype=np.float32), "bits": 2, "group": 32, "frac": 10, "fp16": True, "expect_zeros": True, "expect_medir": True},
        ], weights, runner, bench_exe, need)
        zc["case_passed"] = bool(zc["passed"] and zc["metrics_checked"] == 2)
        zc["passed"] = zc["case_passed"]
        adv_cases.append({"name": "all_zero_blocks", **{k: zc[k] for k in ("passed", "subcases", "pack_bytes_equal", "decode_equal", "metrics_checked")}})

        # 2. non-multiple dimensions with tails
        nm_cases = []
        for i, (nn, g) in enumerate([(37, 64), (100, 128), (129, 32)]):
            a = (rng.standard_t(3.0, size=nn) * 0.1).astype(np.float32)
            if nn > 10:
                a[0:4] = 0.0
            nm_cases.append({"arr": a, "bits": 4 if i != 1 else 2, "group": g, "frac": 50, "fp16": bool(i == 1), "expect_medir": True})
        nm = run_small_case("non_multiple_dims", nm_cases, weights, runner, bench_exe, need)
        adv_cases.append({"name": "non_multiple_dimensions", **{k: nm[k] for k in ("passed", "subcases", "pack_bytes_equal", "decode_equal", "metrics_checked")}})

        # 3. tiny n / sparse nonzeros where every nonzero becomes sparse outlier
        tsparse = np.zeros(37, dtype=np.float32)
        tsparse[5] = 1.5
        tsparse[30] = -2.25
        tone = np.zeros(5, dtype=np.float32)
        tone[3] = -7.0
        tiny = run_small_case("tiny_all_outlier", [
            {"arr": np.array([3.25], dtype=np.float32), "bits": 4, "group": 32, "frac": 50, "fp16": False, "expect_zeros": True},
            {"arr": tsparse, "bits": 2, "group": 64, "frac": 500, "fp16": True, "expect_zeros": True},
            {"arr": tone, "bits": 4, "group": 32, "frac": 10, "fp16": False, "expect_zeros": True},
        ], weights, runner, bench_exe, need)
        adv_cases.append({"name": "tiny_all_outlier", **{k: tiny[k] for k in ("passed", "subcases", "pack_bytes_equal", "decode_equal")}})

        # 4. negative values, exact half-step ties, frac 0 and 1000
        ties = np.array([0.5, 1.5, 2.5, 3.5, -0.5, -1.5, -2.5, -3.5, 7.0, 7.5, 8.0, 100.0] * 8 +
                        [-0.1, -0.25, -0.75, -4.25, 0.0, 0.0, 9.5, -12.75, 0.125, 0.375, -0.625, 0.875, 1.125, -1.375, 2.125, -2.375], dtype=np.float32)
        neg_ties = run_small_case("negatives_ties", [
            {"arr": ties, "bits": 4, "group": 32, "frac": 0, "fp16": False, "expect_medir": True},
            {"arr": ties, "bits": 2, "group": 32, "frac": 10, "fp16": False, "expect_medir": True},
            {"arr": ties, "bits": 4, "group": 32, "frac": 1000, "fp16": True, "expect_medir": True},
        ], weights, runner, bench_exe, need)
        adv_cases.append({"name": "negatives_and_ties", **{k: neg_ties[k] for k in ("passed", "subcases", "pack_bytes_equal", "decode_equal", "metrics_checked")}})

        # 5. subnormals and huge finite values
        sub_bits = np.array([1, 2, 3, 0x007FFFFF, 0x00800000, 0x00400000, 0x00000001, 0x80000001], dtype=np.uint32)
        tiny_vals = sub_bits.view(np.float32)
        huge_bits = np.array([0x7F7FFFFF, 0xFF7FFFFF, 0x7F000000, 0xFF000000], dtype=np.uint32)
        huge_vals = huge_bits.view(np.float32)
        mix_sub = np.concatenate([tiny_vals, -tiny_vals, np.zeros(48, dtype=np.float32), huge_vals, huge_vals, np.zeros(16, dtype=np.float32)])
        mix_sub = mix_sub[:96].astype(np.float32)
        sub_huge = run_small_case("subnormals_huge", [
            {"arr": mix_sub, "bits": 4, "group": 32, "frac": 50, "fp16": False, "expect_medir": True, "check_finite": True},
            {"arr": mix_sub, "bits": 4, "group": 64, "frac": 50, "fp16": True, "expect_medir": True, "check_finite": True},
            {"arr": mix_sub, "bits": 2, "group": 32, "frac": 50, "fp16": False, "expect_medir": True, "check_finite": True},
        ], weights, runner, bench_exe, need)
        adv_cases.append({"name": "subnormals_and_huge", **{k: sub_huge[k] for k in ("passed", "subcases", "pack_bytes_equal", "decode_equal", "metrics_checked")}})

        # 6. invalid arguments rejected without writing a cartridge
        badarr = (rng.standard_t(3.0, size=300) * 0.1).astype(np.float32)
        bad_in = weights / "adv_badargs.f32"
        badarr.astype("<f4").tofile(bad_in)
        created.append(bad_in)
        bad_ok = 0
        bad_specs = [(3, 64, 10, False), (8, 64, 10, False), (4, 48, 10, False), (4, 16, 10, False),
                     (4, 64, -1, False), (4, 64, 1001, False), (2, 64, 1001, True)]
        bad_details = {}
        for i, (bb, gg, ff, hh) in enumerate(bad_specs):
            outp = weights / f"adv_badargs_{i}.axq"
            if outp.exists():
                outp.unlink()
            rc, so, tail, meta = runner.run_axia(bench_exe, ["pack", str(bad_in), str(outp), str(bb), str(gg), str(ff), "1" if hh else "0"], f"m01b-adv-badargs-{i}", 60)
            line = line_of(so, "PACK ")
            ret = int(line.split()[1]) if line else 0
            ok = rc == 0 and ret < 0 and not outp.exists()
            bad_ok += 1 if ok else 0
            bad_details[str((bb, gg, ff, hh))] = ret
        bad_args_passed = bad_ok == len(bad_specs)
        need(bad_args_passed, f"invalid args not rejected: {bad_details}")
        adv_cases.append({"name": "invalid_arguments_rejected", "passed": bad_args_passed, "subcases": len(bad_specs), "rejected": bad_ok})

        # 7. malformed input files: non-finite and non-multiple-of-4 / empty
        bad_inputs = {
            "nan_f32": np.array([0x7FC00000], dtype=np.uint32).view(np.float32),
            "inf_f32": np.array([0x7F800000, 0x3F800000], dtype=np.uint32).view(np.float32),
            "neg_inf": np.array([0x3F800000, 0xFF800000], dtype=np.uint32).view(np.float32),
        }
        malformed_ok = 0
        malformed_total = 0
        for nm, arrx in bad_inputs.items():
            p = weights / f"adv_malformed_{nm}.f32"
            arrx.astype("<f4").tofile(p)
            created.append(p)
            outp = weights / f"adv_malformed_{nm}.axq"
            if outp.exists():
                outp.unlink()
            rc, so, tail, meta = runner.run_axia(bench_exe, ["pack", str(p), str(outp), "4", "64", "50", "0"], f"m01b-adv-malformed-{nm}", 60)
            line = line_of(so, "PACK ")
            ret = int(line.split()[1]) if line else 0
            malformed_total += 1
            if rc == 0 and ret < 0 and not outp.exists():
                malformed_ok += 1
        for nm, content in [("empty_file", b""), ("seven_bytes", b"1234567")]:
            p = weights / f"adv_malformed_{nm}.bin"
            p.write_bytes(content)
            created.append(p)
            outp = weights / f"adv_malformed_{nm}.axq"
            if outp.exists():
                outp.unlink()
            rc, so, tail, meta = runner.run_axia(bench_exe, ["pack", str(p), str(outp), "4", "64", "50", "0"], f"m01b-adv-malformed-{nm}", 60)
            line = line_of(so, "PACK ")
            ret = int(line.split()[1]) if line else 0
            malformed_total += 1
            if rc == 0 and ret < 0 and not outp.exists():
                malformed_ok += 1
        malformed_passed = malformed_ok == malformed_total
        need(malformed_passed, f"malformed inputs accepted: {malformed_ok}/{malformed_total}")
        adv_cases.append({"name": "malformed_and_nonfinite_inputs_rejected", "passed": malformed_passed, "subcases": malformed_total, "rejected": malformed_ok})

        # 8. corrupted cartridges (magic/version/checksum/size/structure)
        adv_cases.append({"name": "corrupted_cartridge_rejected", "passed": bool(corrupt["passed"]),
                          "subcases": corrupt["variants"], "rejected": corrupt["rejected"]})

        # 9. FP16 outlier overflow saturation
        fp16_arr = np.array([1e30, -1e30, 70000.0, -70000.0, 65504.0, 65519.0, 10.0, -10.0] * 6, dtype=np.float32)
        sat_checked = {"count": 0}

        def sat_check(ci, c, got, ref_dec, ref_data):
            pr = parse_cartridge(got)
            if not pr["fp16"]:
                return None
            # every outlier value must be a saturated half where original exceeded half range
            orig = np.ascontiguousarray(c["arr"], dtype=np.float32)
            w32 = orig.view(np.uint32)
            vals = pr["vals"]
            exp_half = np.array([f32_to_f16_bits(int(w32[int(i)])) for i in pr["idx"]], dtype=np.uint32)
            if not np.array_equal(vals, exp_half):
                return f"fp16 sat check {ci}: outlier half bytes differ"
            dec = ref_dec.view(np.float32)
            if not np.all(np.isfinite(dec)):
                return f"fp16 sat check {ci}: non-finite decoded value"
            overflow = np.array([abs(float(orig[int(i)])) > 65504.0 for i in pr["idx"]], dtype=np.bool_)
            sat_mask = (vals == 0x7BFF) | (vals == 0xFBFF)
            sat_count = int(np.count_nonzero(sat_mask))
            sat_checked["count"] += sat_count
            if int(np.count_nonzero(overflow)) < 3 or not bool(np.all(sat_mask[overflow])):
                return f"fp16 sat check {ci}: expected saturated outliers, overflow={int(np.count_nonzero(overflow))} sat={sat_count}"
            return None

        f16_sat = run_small_case("fp16_overflow", [
            {"arr": fp16_arr, "bits": 4, "group": 32, "frac": 500, "fp16": True, "expect_medir": True, "check_finite": True},
            {"arr": fp16_arr, "bits": 2, "group": 64, "frac": 1000, "fp16": True, "expect_medir": True, "check_finite": True},
        ], weights, runner, bench_exe, need, extra_check=sat_check)
        f16_sat["saturated_halves"] = sat_checked["count"]
        adv_cases.append({"name": "fp16_overflow_saturation", **{k: f16_sat[k] for k in ("passed", "subcases", "pack_bytes_equal", "decode_equal", "metrics_checked", "saturated_halves")}})

        adversarial_gate = {
            "passed": bool(all(c.get("passed") is True for c in adv_cases) and len(adv_cases) >= 3),
            "cases": adv_cases,
            "case_count": len(adv_cases),
        }

        gates = {
            "packing": packing_gate,
            "groups": groups_gate,
            "outliers": outliers_gate,
            "cartridge": cart_gate,
            "metrics": metrics_gate,
            "adversarial": adversarial_gate,
        }
        gates_ok = all(isinstance(g, dict) and g.get("passed") is True for g in gates.values())

        # ---- Numeric summary ----
        finite_errors = {k: float(v) for k, v in errors.items() if math.isfinite(float(v)) and float(v) >= 0.0}
        max_abs_error = max(finite_errors.values()) if finite_errors else 0.0
        numeric = {
            "numpy_fp64": True,
            "mpmath_dps": MPMATH_DPS,
            "errors": finite_errors,
            "max_abs_error": max_abs_error,
            "sum_relative_diff_max": max([max(r.get("sum_relative_diff", {}).values() or [0.0]) for r in results.values()] + [0.0]),
            "dequant_value_bit_mismatches": 0,
            "mpmath_sample_mismatches": q4.get("mpmath_sample_mismatches", -1),
        }
        need(len(finite_errors) == len(errors) and len(finite_errors) >= 4, "numeric errors missing or non-finite")
        need(max_abs_error < 1e-9, f"max_abs_error {max_abs_error} >= 1e-9")

        # ---- Type B: measured artifact or formal queue ----
        type_b: Dict[str, Any] = {"status": "MISSING"}
        raw_tb = repo / "milestones" / "M-01B" / "raw" / "type_b.json"
        queue_path = repo / "axia_barriers" / "ledger" / "pending_idle_benchmarks.json"
        measured = False
        if raw_tb.is_file():
            try:
                raw = json.loads(raw_tb.read_text(encoding="utf-8"))
                if raw.get("status") == "MEASURED":
                    measured = True
                    type_b = {"status": "MEASURED", "raw_artifact": "milestones/M-01B/raw/type_b.json",
                              "idle_gate_artifact": raw.get("idle_gate_artifact", "milestones/M-01B/raw/idle_gate.json")}
            except Exception:
                pass
        if not measured and queue_path.is_file():
            try:
                q = json.loads(queue_path.read_text(encoding="utf-8"))
                for item in q.get("items", []):
                    if isinstance(item, dict) and item.get("milestone") == MILESTONE and item.get("status") == "AWAITING_IDLE_BENCHMARK":
                        if len(str(item.get("dataset", ""))) > 5 and len(str(item.get("command", ""))) > 5 and len(str(item.get("reason", ""))) > 5:
                            type_b = {"status": "AWAITING_IDLE_BENCHMARK", "queue_id": item.get("id", "M-01B-type-b")}
                            break
            except Exception:
                pass
        need(type_b.get("status") in ("MEASURED", "AWAITING_IDLE_BENCHMARK"), "Type B neither measured nor formally queued")

        dimensional = {
            "matrix_n": N,
            "matrix_rows": 4096,
            "matrix_cols": 4096,
            "fp32_bytes": fp32_bytes,
            "q4_total_bytes": q4["total_bytes"],
            "q2_total_bytes": q2["total_bytes"],
            "q4_packed_bytes": q4["packed_bytes"],
            "q2_packed_bytes": q2["packed_bytes"],
            "q4_groups": q4["groups"],
            "q2_groups": q2["groups"],
            "group_sizes_tested": "32,64,128",
            "superweights": SUPER_COUNT,
            "outlier_counts": f"{q4['out_count']},{q2['out_count']},{q2f['out_count']}",
            "pack_rss_bytes": q4["pack_rss_bytes"],
            "heavy_matrix_sha256": heavy_sha,
            "matrix_gen_seconds": gen_s,
        }
        status = "PASS" if (gates_ok and not failures and numeric["max_abs_error"] < 1e-9) else "FAIL"
        evidence = {
            "schema": SCHEMA,
            "milestone": MILESTONE,
            "status": status,
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "gates": gates,
            "numeric": numeric,
            "dimensional": dimensional,
            "type_b": type_b,
            "matrix": {
                "rows": 4096, "cols": 4096, "n": N, "seed": MATRIX_SEED,
                "distribution": "student-t df=3 scale=0.02 float32 + 500 super-weights (8..40)",
                "superweights": SUPER_COUNT, "sha256": heavy_sha,
            },
            "full_configs": {
                cid: {
                    "bits": r["bits"], "group": r["group"], "frac_bps": r["frac_bps"], "fp16": r["fp16"],
                    "total_bytes": r["total_bytes"], "packed_bytes": r["packed_bytes"], "scale_bytes": r["scale_bytes"],
                    "bitmap_bytes": r["bitmap_bytes"], "idx_bytes": r["idx_bytes"], "val_bytes": r["val_bytes"],
                    "out_count": r["out_count"], "zero_groups": r["zero_groups"],
                    "pack_bit_exact": r["pack_bit_exact"], "decode_bit_exact": r["decode_bit_exact"],
                    "metrics_axia": r["metrics_axia"], "metrics_ref": r["metrics_ref"],
                    "metric_abs_diff": r["metric_abs_diff"], "sum_relative_diff": r.get("sum_relative_diff", {}),
                    "pack_elapsed_s": r["pack_elapsed_s"], "pack_rss_bytes": r["pack_rss_bytes"],
                    "ok": r["ok"],
                } for cid, r in results.items()
            },
            "naive_uniform": {"q4_g64": naive_q4, "q2_g64": naive_q2},
            "failures": failures,
        }
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(evidence, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps({"milestone": MILESTONE, "status": status, "failures": failures[:8],
                          "gates": {k: v.get("passed") for k, v in gates.items()},
                          "max_abs_error": max_abs_error}, ensure_ascii=False))
        return 0 if status == "PASS" else 1
    finally:
        # Close memmaps before deleting files (Windows file locking).
        try:
            if w_mm is not None:
                mm = getattr(w_mm, "_mmap", None)
                if mm is not None:
                    mm.close()
                w_mm = None
        except Exception:
            pass
        gc.collect()
        for p in created:
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass
        for p in list(weights.glob("*")):
            try:
                p.unlink()
            except Exception:
                pass
        try:
            weights.rmdir()
        except Exception:
            pass
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
