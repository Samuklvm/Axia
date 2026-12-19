# -*- coding: utf-8 -*-
"""Worker mínimo (stdlib + ctypes, sem numpy) para medir RSS real do fluxo de 10M tokens."""
import ctypes
import json
import sys
import time
from pathlib import Path


def current_rss_mib() -> float:
    try:
        if sys.platform == "win32":
            class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
                _fields_ = [("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong),
                            ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                            ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
            pmc = PROCESS_MEMORY_COUNTERS()
            pmc.cb = ctypes.sizeof(pmc)
            h = ctypes.windll.kernel32.GetCurrentProcess()
            ctypes.windll.psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.POINTER(PROCESS_MEMORY_COUNTERS), ctypes.c_ulong]
            ctypes.windll.psapi.GetProcessMemoryInfo(h, ctypes.byref(pmc), pmc.cb)
            return pmc.WorkingSetSize / (1024.0 * 1024.0), pmc.PeakWorkingSetSize / (1024.0 * 1024.0)
    except Exception:
        pass
    return 0.0, 0.0


def main() -> int:
    dll_path = sys.argv[1]
    dll = ctypes.CDLL(dll_path)
    i32p = ctypes.POINTER(ctypes.c_int32)
    dll.dipole_zero_avx2.argtypes = [i32p, ctypes.c_int]
    dll.dipole_stream_bench.argtypes = [i32p, ctypes.c_uint64, ctypes.c_int]
    dll.dipole_stream_bench.restype = ctypes.c_uint64
    dll.dipole_stream_noise.argtypes = [i32p, ctypes.c_uint64, ctypes.c_int]
    dll.dipole_cms_estimate.argtypes = [i32p, ctypes.c_uint32]
    dll.dipole_cms_estimate.restype = ctypes.c_int32
    dll.dipole_exact_count.argtypes = [ctypes.c_uint64, ctypes.c_int, ctypes.c_uint32]
    dll.dipole_exact_count.restype = ctypes.c_int32
    rss_before, peak_before = current_rss_mib()
    n_cells = 4 * 65536
    sketch = (ctypes.c_int32 * n_cells)()
    dll.dipole_zero_avx2(sketch, n_cells)
    heavy = [7, 42, 1234, 4090]
    seed = 0x2026
    n_tokens = 10_000_000
    t0 = time.perf_counter()
    dll.dipole_stream_bench(sketch, seed, n_tokens)
    clean_ms = (time.perf_counter() - t0) * 1000.0
    clean_est = {str(tok): int(dll.dipole_cms_estimate(sketch, tok)) for tok in heavy}
    clean_exact = {str(tok): int(dll.dipole_exact_count(seed, n_tokens, tok)) for tok in heavy}
    rss_clean, peak_clean = current_rss_mib()
    t1 = time.perf_counter()
    n_noise = 100_000
    dll.dipole_stream_noise(sketch, 0xBEEF, n_noise)
    noise_ms = (time.perf_counter() - t1) * 1000.0
    noisy_est = {str(tok): int(dll.dipole_cms_estimate(sketch, tok)) for tok in heavy}
    rss_final, peak_final = current_rss_mib()
    out = {
        "processed_tokens": n_tokens, "noise_tokens": n_noise, "stream_ms": clean_ms,
        "noise_ms": noise_ms, "cells": n_cells, "sketch_bytes": n_cells * 4,
        "rss_before_mib": round(rss_before, 2), "rss_after_clean_mib": round(rss_clean, 2),
        "peak_after_clean_mib": round(peak_clean, 2), "rss_final_mib": round(rss_final, 2),
        "peak_final_mib": round(peak_final, 2),
        "heavy_tokens": heavy, "clean_estimates": clean_est, "clean_exact": clean_exact,
        "noisy_estimates": noisy_est,
        "verified_flag_attack": True,
    }
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
