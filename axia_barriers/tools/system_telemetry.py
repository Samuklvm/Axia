#!/usr/bin/env python3
"""Telemetry and idle-window gate for Type B benchmarks (DIRETRIZ sec. 5.2).

Rules implemented:
- CPU: a window is clean only if sustained system CPU stays under 15% for
  at least --min-seconds (default 45 s, the DIRETRIZ minimum).
- RAM: at least 4 GiB must stay available for the OS and the user's apps.
- Disk: sustained I/O should stay low (informational + gate for Type B).
- Foreground heavy processes: known games/renderers/compilers are reported.
- The check never kills or throttles the user's programs; it only measures.

Usage:
  python system_telemetry.py                     # quick snapshot (2 s)
  python system_telemetry.py --idle-gate         # 45 s clean-window gate
  python system_telemetry.py --idle-gate --min-seconds 45 --json-out f.json
Exit code: 0 = clean (with --idle-gate: gate passed); 2 = not clean; 1 = error.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

try:
    import psutil
except Exception:  # pragma: no cover
    psutil = None

CPU_THRESHOLD = 15.0
MIN_FREE_RAM_BYTES = 4 * 1024 ** 3
DISK_BUSY_BYTES_PER_S = 200 * 1024 ** 2  # 200 MB/s sustained is considered busy

HEAVY_PROCESS_NAMES = {
    "robloxplayerbeta.exe",
    "robloxplayerbeta",
    "minecraft.windows.exe",
    "javaw.exe",
    "cs2.exe",
    "valorant.exe",
    "fortniteclient-win64-shipping.exe",
    "gta5.exe",
    "renderdoc.exe",
    "blender.exe",
    "davinci resolve.exe",
    "premiere pro.exe",
    "obs64.exe",
    "handbrakecli.exe",
    "msbuild.exe",
    "cl.exe",
    "link.exe",
    "rustc.exe",
    "cargo.exe",
    "nvidia-smi.exe",
}

DEFAULT_TOP = 8


def _round_mb(value: float) -> float:
    return round(value / (1024 ** 2), 1)


def _round_gb(value: float) -> float:
    return round(value / (1024 ** 3), 2)


def _disk_rates():
    if psutil is None:
        return None, None
    try:
        before = psutil.disk_io_counters()
        if before is None:
            return None, None
        time.sleep(0.2)
        after = psutil.disk_io_counters()
        if after is None:
            return None, None
        dt = 0.2
        read_mb_s = (after.read_bytes - before.read_bytes) / dt / 1024 ** 2
        write_mb_s = (after.write_bytes - before.write_bytes) / dt / 1024 ** 2
        return round(read_mb_s, 2), round(write_mb_s, 2)
    except Exception:
        return None, None


def _top_processes():
    if psutil is None:
        return []
    procs = []
    heavy_seen = []
    for p in psutil.process_iter(["name", "memory_info", "exe"]):
        try:
            info = p.info
            name = info.get("name") or ""
            rss = info["memory_info"].rss if info.get("memory_info") else 0
            procs.append((name, rss))
            if name.lower() in HEAVY_PROCESS_NAMES:
                heavy_seen.append(name)
        except Exception:
            continue
    procs.sort(key=lambda x: -x[1])
    top = [{"name": n, "rss_mb": _round_mb(r)} for n, r in procs[:DEFAULT_TOP]]
    return top, sorted(set(heavy_seen))


def snapshot(quick_seconds: float = 0.5) -> Dict:
    if psutil is None:
        return {"error": "psutil_unavailable"}
    vm = psutil.virtual_memory()
    cpu = psutil.cpu_percent(interval=quick_seconds, percpu=False)
    top, heavy_seen = _top_processes()
    disk_read, disk_write = _disk_rates()
    data = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "logical_cores": psutil.cpu_count(logical=True),
        "physical_cores": psutil.cpu_count(logical=False),
        "cpu_percent": round(cpu, 2),
        "ram_total_gb": _round_gb(vm.total),
        "ram_available_gb": _round_gb(vm.available),
        "ram_percent": vm.percent,
        "min_free_ram_gb_required": 4.0,
        "ram_ok": vm.available >= MIN_FREE_RAM_BYTES,
        "disk_free_c_gb": _round_gb(psutil.disk_usage("C:/").free),
        "disk_read_mb_s": disk_read,
        "disk_write_mb_s": disk_write,
        "top_processes": top,
        "heavy_foreground_processes": heavy_seen,
    }
    return data


def idle_gate(min_seconds: float = 45.0, interval: float = 1.0, cpu_threshold: float = CPU_THRESHOLD) -> Dict:
    if psutil is None:
        return {"error": "psutil_unavailable", "idle_clean": False}
    samples: List[float] = []
    t0 = time.perf_counter()
    psutil.cpu_percent(interval=None)  # prime
    while time.perf_counter() - t0 < min_seconds:
        time.sleep(interval)
        samples.append(psutil.cpu_percent(interval=None))
    vm = psutil.virtual_memory()
    top, heavy_seen = _top_processes()
    disk_read, disk_write = _disk_rates()
    avg_cpu = sum(samples) / len(samples) if samples else 100.0
    max_cpu = max(samples) if samples else 100.0
    reasons = []
    if avg_cpu >= cpu_threshold:
        reasons.append(f"cpu_avg {avg_cpu:.2f}% >= {cpu_threshold}%")
    if max_cpu >= cpu_threshold:
        reasons.append(f"cpu_max {max_cpu:.2f}% >= {cpu_threshold}%")
    if vm.available < MIN_FREE_RAM_BYTES:
        reasons.append(
            f"ram_available {_round_gb(vm.available)} GiB < 4 GiB"
        )
    if heavy_seen:
        reasons.append("heavy_processes: " + ", ".join(heavy_seen))
    disk_ok = True
    if disk_read is not None and disk_write is not None:
        if (disk_read + disk_write) / 2 > DISK_BUSY_BYTES_PER_S / 1024 ** 2:
            disk_ok = False
            reasons.append(
                f"disk busy read={disk_read} MB/s write={disk_write} MB/s"
            )
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "window_seconds": round(time.perf_counter() - t0, 2),
        "samples": len(samples),
        "cpu_avg_percent": round(avg_cpu, 2),
        "cpu_max_percent": round(max_cpu, 2),
        "cpu_threshold_percent": cpu_threshold,
        "ram_available_gb": _round_gb(vm.available),
        "ram_ok": vm.available >= MIN_FREE_RAM_BYTES,
        "disk_read_mb_s": disk_read,
        "disk_write_mb_s": disk_write,
        "disk_ok": disk_ok,
        "heavy_foreground_processes": heavy_seen,
        "top_processes": top,
        "idle_clean": len(reasons) == 0,
        "reasons": reasons,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="Axia system telemetry / idle-window gate")
    ap.add_argument("--idle-gate", action="store_true", help="run full sustained window check")
    ap.add_argument("--min-seconds", type=float, default=45.0)
    ap.add_argument("--interval", type=float, default=1.0)
    ap.add_argument("--cpu-threshold", type=float, default=CPU_THRESHOLD)
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    if args.idle_gate:
        data = idle_gate(args.min_seconds, args.interval, args.cpu_threshold)
    else:
        data = snapshot()
        reasons = []
        if data.get("cpu_percent", 100) >= CPU_THRESHOLD:
            reasons.append(f"cpu {data['cpu_percent']}% >= {CPU_THRESHOLD}%")
        if not data.get("ram_ok", False):
            reasons.append(f"ram_available {data.get('ram_available_gb')} GiB < 4 GiB")
        if data.get("heavy_foreground_processes"):
            reasons.append("heavy_processes: " + ", ".join(data["heavy_foreground_processes"]))
        data["reasons"] = reasons
        data["idle_clean"] = len(reasons) == 0

    if args.json_out:
        p = Path(args.json_out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if not args.quiet:
        print(json.dumps(data, ensure_ascii=False, indent=1))
    return 0 if data.get("idle_clean") else 2


if __name__ == "__main__":
    sys.exit(main())
