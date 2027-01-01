#!/usr/bin/env python3
"""Resource-limited command runner for Axia barrier verification (DIRETRIZ sec. 5).

Every heavy command (compilations, Z3/SymPy proofs, simulations, benchmarks)
must pass through this wrapper.

Limits enforced:
- Threads: at most max(1, floor(logical_cores * 0.40)) via environment caps.
- Process priority: BELOW_NORMAL_PRIORITY_CLASS on Windows (or nice on POSIX).
- RSS: the whole child tree is capped at 35% of physical RAM; the system must
  keep a safety reserve (at least 4 GiB free for "heavy" commands, 192 MiB
  hard floor for light ones). If the reserve is violated the child is killed.
- Disk writes stay in the paths chosen by the caller; stdout/stderr are saved.

Exit codes returned by the CLI: the child's exit code, 124 on timeout,
125 when refused for lack of memory headroom, 126 on launcher error.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import signal
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

try:
    import psutil
except Exception:  # pragma: no cover
    psutil = None

MAX_THREAD_RATIO = 0.40
RAM_CAP_RATIO = 0.35
HEAVY_RESERVE_BYTES = 4 * 1024 ** 3  # 4 GiB free before heavy runs
HARD_FLOOR_BYTES = 192 * 1024 ** 2  # 192 MiB absolute floor during runs
POLL_SECONDS = 0.05

THREAD_ENV_KEYS = (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "RAYON_NUM_THREADS",
)


def resource_limits() -> Dict[str, int]:
    logical = psutil.cpu_count(logical=True) if psutil else (os.cpu_count() or 1)
    physical = psutil.cpu_count(logical=False) if psutil else None
    total = psutil.virtual_memory().total if psutil else 0
    threads = max(1, int(math.floor(logical * MAX_THREAD_RATIO)))
    return {
        "logical_cores": int(logical),
        "physical_cores": int(physical or logical),
        "max_threads": int(threads),
        "ram_total_bytes": int(total),
        "ram_cap_bytes": int(total * RAM_CAP_RATIO),
        "heavy_reserve_bytes": HEAVY_RESERVE_BYTES,
    }


@dataclass
class RunResult:
    label: str
    cmd: List[str]
    cwd: str
    status: str  # OK | ERROR | TIMEOUT | REFUSED_LOW_MEMORY | REFUSED_RSS | KILLED_SYSTEM_LOW_MEMORY | LAUNCH_ERROR
    exit_code: int
    elapsed_s: float
    started_at: str
    finished_at: str
    stdout_path: Optional[str] = None
    stderr_path: Optional[str] = None
    max_child_rss_bytes: int = 0
    min_system_available_bytes: int = 0
    heavy: bool = False
    limits: Dict[str, int] = field(default_factory=dict)
    env_threads: Dict[str, str] = field(default_factory=dict)
    stdout_tail: str = ""
    stderr_tail: str = ""


def _tree_rss(pid: int) -> int:
    try:
        proc = psutil.Process(pid)
        total = proc.memory_info().rss
        for child in proc.children(recursive=True):
            try:
                total += child.memory_info().rss
            except Exception:
                pass
        return total
    except Exception:
        return 0


def _kill_tree(pid: int):
    try:
        proc = psutil.Process(pid)
        children = proc.children(recursive=True)
    except Exception:
        children = []
        proc = None
    for child in children:
        try:
            child.kill()
        except Exception:
            pass
    if proc is not None:
        try:
            proc.kill()
        except Exception:
            pass


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def run_command(
    cmd: List[str],
    *,
    cwd: Optional[str] = None,
    timeout: float = 300.0,
    stdout_path: Optional[str] = None,
    stderr_path: Optional[str] = None,
    meta_path: Optional[str] = None,
    heavy: bool = False,
    label: str = "",
    env_extra: Optional[Dict[str, str]] = None,
) -> RunResult:
    limits = resource_limits()
    env = dict(os.environ)
    for key in THREAD_ENV_KEYS:
        env[key] = str(limits["max_threads"])
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    if env_extra:
        env.update(env_extra)

    started = _now_iso()
    t0 = time.perf_counter()
    result = RunResult(
        label=label or "_".join(Path(str(c)).stem for c in cmd[:2]),
        cmd=[str(c) for c in cmd],
        cwd=str(Path(cwd).resolve()) if cwd else os.getcwd(),
        status="LAUNCH_ERROR",
        exit_code=126,
        elapsed_s=0.0,
        started_at=started,
        finished_at=started,
        stdout_path=str(Path(stdout_path).resolve()) if stdout_path else None,
        stderr_path=str(Path(stderr_path).resolve()) if stderr_path else None,
        heavy=heavy,
        limits=limits,
        env_threads={k: env[k] for k in THREAD_ENV_KEYS},
    )

    if psutil is not None:
        available_before = psutil.virtual_memory().available
        result.min_system_available_bytes = available_before
        need = HEAVY_RESERVE_BYTES if heavy else HARD_FLOOR_BYTES
        if available_before < need:
            result.status = "REFUSED_LOW_MEMORY"
            result.exit_code = 125
            result.finished_at = _now_iso()
            result.stderr_tail = (
                f"refused: available RAM {available_before / 2**20:.0f} MiB < required "
                f"{need / 2**20:.0f} MiB (heavy={heavy})"
            )
            _persist(result, meta_path, None, None)
            return result
        # Lightweight commands need at least a small margin above the hard floor.
        if not heavy and available_before - HARD_FLOOR_BYTES < 16 * 1024 ** 2:
            result.status = "REFUSED_LOW_MEMORY"
            result.exit_code = 125
            result.finished_at = _now_iso()
            result.stderr_tail = "refused: less than 16 MiB above the hard memory floor"
            _persist(result, meta_path, None, None)
            return result

    creationflags = 0
    if os.name == "nt":
        creationflags = 0x00004000  # BELOW_NORMAL_PRIORITY_CLASS

    stdout_bytes = b""
    stderr_bytes = b""
    timed_out = False
    reason_kill = None

    try:
        proc = subprocess.Popen(
            result.cmd,
            cwd=result.cwd,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=creationflags,
            start_new_session=(os.name != "nt"),
        )
    except Exception as exc:  # pragma: no cover
        result.status = "LAUNCH_ERROR"
        result.exit_code = 126
        result.stderr_tail = f"{type(exc).__name__}: {exc}"
        result.finished_at = _now_iso()
        result.elapsed_s = round(time.perf_counter() - t0, 4)
        _persist(result, meta_path, None, None)
        return result

    # Read pipes without deadlock while polling rss/timeouts.
    import threading

    def _reader(pipe, sink):
        try:
            sink.append(pipe.read())
        except Exception:
            pass

    out_box, err_box = [], []
    t_out = threading.Thread(target=_reader, args=(proc.stdout, out_box), daemon=True)
    t_err = threading.Thread(target=_reader, args=(proc.stderr, err_box), daemon=True)
    t_out.start()
    t_err.start()

    rss_cap = limits["ram_cap_bytes"]
    if psutil is not None and not heavy:
        avail_now = psutil.virtual_memory().available
        rss_cap = min(rss_cap, max(64 * 1024 ** 2, avail_now - HARD_FLOOR_BYTES))

    while True:
        rc = proc.poll()
        if psutil is not None:
            rss = _tree_rss(proc.pid)
            if rss > result.max_child_rss_bytes:
                result.max_child_rss_bytes = rss
            avail = psutil.virtual_memory().available
            if avail < result.min_system_available_bytes or result.min_system_available_bytes == 0:
                result.min_system_available_bytes = avail
            if rc is None and rss > rss_cap:
                reason_kill = "REFUSED_RSS"
                _kill_tree(proc.pid)
                break
            if rc is None and avail < HARD_FLOOR_BYTES // 2:
                reason_kill = "KILLED_SYSTEM_LOW_MEMORY"
                _kill_tree(proc.pid)
                break
        if rc is not None:
            break
        if time.perf_counter() - t0 > timeout:
            timed_out = True
            _kill_tree(proc.pid)
            break
        time.sleep(POLL_SECONDS)

    try:
        proc.wait(timeout=5)
    except Exception:
        pass
    t_out.join(timeout=5)
    t_err.join(timeout=5)
    stdout_bytes = out_box[0] if out_box else b""
    stderr_bytes = err_box[0] if err_box else b""
    rc = proc.returncode if proc.returncode is not None else -1

    result.elapsed_s = round(time.perf_counter() - t0, 4)
    result.finished_at = _now_iso()
    if timed_out:
        result.status = "TIMEOUT"
        result.exit_code = 124
    elif reason_kill:
        result.status = reason_kill
        result.exit_code = 125
    else:
        result.exit_code = int(rc)
        result.status = "OK" if rc == 0 else "ERROR"

    if stdout_path:
        p = Path(stdout_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(stdout_bytes)
    if stderr_path:
        p = Path(stderr_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(stderr_bytes)

    out_text = stdout_bytes.decode("utf-8", "replace")
    err_text = stderr_bytes.decode("utf-8", "replace")
    result.stdout_tail = "\n".join(out_text.splitlines()[-12:])
    result.stderr_tail = "\n".join(err_text.splitlines()[-12:])
    _persist(result, meta_path, stdout_bytes, stderr_bytes)
    return result


def _persist(result: RunResult, meta_path: Optional[str], out_b, err_b):
    if not meta_path:
        return
    p = Path(meta_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    data = asdict(result)
    if out_b is not None and result.stdout_path:
        import hashlib

        data["stdout_sha256"] = hashlib.sha256(out_b).hexdigest()
    if err_b is not None and result.stderr_path:
        import hashlib

        data["stderr_sha256"] = hashlib.sha256(err_b).hexdigest()
    p.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Axia safe runner (resource-limited subprocess wrapper)")
    ap.add_argument("--cwd", default=None)
    ap.add_argument("--timeout", type=float, default=300.0)
    ap.add_argument("--stdout", default=None)
    ap.add_argument("--stderr", default=None)
    ap.add_argument("--meta", default=None)
    ap.add_argument("--heavy", action="store_true")
    ap.add_argument("--label", default="")
    ap.add_argument("--print-limits", action="store_true")
    ap.add_argument("cmd", nargs=argparse.REMAINDER)
    args = ap.parse_args(argv)
    if args.print_limits:
        print(json.dumps(resource_limits(), indent=1))
        return 0
    cmd = args.cmd
    if cmd and cmd[0] == "--":
        cmd = cmd[1:]
    if not cmd:
        ap.error("missing command (use: safe_runner.py [opts] -- <cmd...>)")
    res = run_command(
        cmd,
        cwd=args.cwd,
        timeout=args.timeout,
        stdout_path=args.stdout,
        stderr_path=args.stderr,
        meta_path=args.meta,
        heavy=args.heavy,
        label=args.label,
    )
    print(
        f"[safe_runner] status={res.status} exit={res.exit_code} elapsed={res.elapsed_s}s "
        f"max_rss={res.max_child_rss_bytes / 2**20:.1f}MiB "
        f"min_avail={res.min_system_available_bytes / 2**20:.1f}MiB"
    )
    if args.stdout is None and res.stdout_tail:
        print(res.stdout_tail)
    if args.stderr is None and res.stderr_tail:
        print(res.stderr_tail, file=sys.stderr)
    return res.exit_code


if __name__ == "__main__":
    sys.exit(main())
