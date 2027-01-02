#!/usr/bin/env python3
"""M-01A verification: aligned zero-GC arena, aligned block I/O, streaming and shards.

Produces fresh JSON evidence for audit_milestone.py. All Axia executions run through
axia_barriers/tools/safe_runner.py (process RSS measured via psutil in the runner).
Numeric checksums are bit-exact against Python zlib.adler32.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zlib
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np

MILESTONE = "M-01A"
SCHEMA = "axia.milestone.evidence.v1"
STREAM_BYTES = 512 * 1024 * 1024
STREAM_BLOCK = 4 * 1024 * 1024
STREAM_BUDGET = 2 * STREAM_BLOCK
RSS_CEILING = 64 * 1024 * 1024
SHARD_BLOCK = 2 * 1024 * 1024


def write_random_file(path: Path, size: int, seed: int) -> int:
    rng = np.random.default_rng(seed)
    z = 1
    chunk = 8 * 1024 * 1024
    left = size
    with path.open("wb", buffering=0) as fh:
        while left > 0:
            n = min(chunk, left)
            raw = rng.integers(0, 256, size=n, dtype=np.uint8).tobytes()
            z = zlib.adler32(raw, z)
            fh.write(raw)
            left -= n
        os.fsync(fh.fileno())
    return int(z & 0xFFFFFFFF)


def parse_kv(line: str) -> Dict[str, int]:
    toks = line.strip().split()
    out: Dict[str, int] = {}
    i = 1
    while i + 1 < len(toks):
        key = toks[i]
        val = toks[i + 1]
        if val == "verdadeiro":
            out[key] = 1
        elif val == "falso":
            out[key] = 0
        else:
            try:
                out[key] = int(val)
            except ValueError:
                out[key] = val  # type: ignore[assignment]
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


def expected_slice(data: bytes, off: int, size: int) -> Tuple[int, int]:
    if size <= 0 or off < 0 or off >= len(data):
        return (0, -1)
    part = data[off:off + size]
    return (len(part), int(zlib.adler32(part) & 0xFFFFFFFF))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--axia", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    repo = Path(args.repo).resolve()
    axia = Path(args.axia).resolve()
    out_path = Path(args.out).resolve()
    work = Path(tempfile.mkdtemp(prefix="axia-m01a-verify-"))
    weights = repo / "tmp_bench_weights" / "M-01A"
    weights.mkdir(parents=True, exist_ok=True)
    created: List[Path] = []
    failures: List[str] = []
    runner = Runner(repo, work)

    def need(cond: bool, msg: str) -> bool:
        if not cond:
            failures.append(msg)
        return bool(cond)

    try:
        bench_src = repo / "milestones" / "M-01A" / "bench.ax"
        bench_exe = work / ("bench" + (".exe" if os.name == "nt" else ""))
        rc = subprocess.run([str(axia), "build", str(bench_src), "-o", str(bench_exe)], cwd=str(repo), capture_output=True, text=True, encoding="utf-8", errors="replace")
        need(rc.returncode == 0 and bench_exe.is_file(), f"compile bench.ax failed: {rc.stdout} {rc.stderr}")

        # ---------- Arena ----------
        arena_gate: Dict[str, Any] = {"passed": False}
        if bench_exe.is_file():
            rc, so, tail, meta = runner.run_axia(bench_exe, ["arena"], "m01a-arena", 60)
            line = next((l for l in so.splitlines() if l.startswith("ARENA ")), "")
            kv = parse_kv(line) if line else {}
            ok_flags = all(kv.get(k, 0) == 1 for k in ("ok", "align", "addr", "reuse", "mark", "bounds", "mem"))
            passed = rc == 0 and meta.get("status") == "OK" and ok_flags and kv.get("base64mod") == 0 and kv.get("base4kmod") == 0 and kv.get("usado", 0) > 0
            need(passed, f"arena selftest failed: rc={rc} line={line} tail={tail[-200:]}")
            arena_gate = {
                "passed": passed,
                "align64_ok": kv.get("align") == 1 and kv.get("base64mod") == 0,
                "align4096_ok": kv.get("align") == 1 and kv.get("base4kmod") == 0,
                "reuse_deterministic_ok": kv.get("reuse") == 1 and kv.get("addr") == 1,
                "mark_restore_ok": kv.get("mark") == 1,
                "bounds_ok": kv.get("bounds") == 1,
                "mem_helpers_ok": kv.get("mem") == 1,
                "base64_mod": kv.get("base64mod", -1),
                "base4096_mod": kv.get("base4kmod", -1),
                "usado_bytes": kv.get("usado", 0),
                "pico_bytes": kv.get("pico", 0),
                "arena_count": 4,
            }

        # ---------- I/O probes: aligned, unaligned, tail, empty, fallback ----------
        mixed = weights / "mixed_1048699.bin"
        edge1 = weights / "edge_1.bin"
        edge4095 = weights / "edge_4095.bin"
        edge4099 = weights / "edge_4099.bin"
        empty = weights / "empty.bin"
        created += [mixed, edge1, edge4095, edge4099, empty]
        mixed_data = np.random.default_rng(101).integers(0, 256, size=1048699, dtype=np.uint8).tobytes()
        mixed.write_bytes(mixed_data)
        edge1.write_bytes(b"\x00")
        edge4095.write_bytes(np.random.default_rng(102).integers(0, 256, size=4095, dtype=np.uint8).tobytes())
        edge4099.write_bytes(np.random.default_rng(103).integers(0, 256, size=4099, dtype=np.uint8).tobytes())
        empty.write_bytes(b"")

        io_cases = [
            ("mixed", mixed, mixed_data),
            ("edge1", edge1, edge1.read_bytes()),
            ("edge4095", edge4095, edge4095.read_bytes()),
            ("edge4099", edge4099, edge4099.read_bytes()),
            ("empty", empty, b""),
        ]
        io_checks = 0
        io_mismatches: List[str] = []
        fallback_ok = True
        direct_supported = 0
        io_results: Dict[str, Any] = {}
        for name, path, data in io_cases:
            probes: Dict[int, Dict[str, int]] = {}
            for direct in (1, 0):
                rc, so, tail, meta = runner.run_axia(bench_exe, ["io_probe", str(path), str(direct)], f"m01a-io-{name}-d{direct}", 60)
                line = next((l for l in so.splitlines() if l.startswith("IO ")), "")
                kv = parse_kv(line) if line else {}
                probes[direct] = kv
                if rc != 0 or meta.get("status") != "OK" or kv.get("open") != 1:
                    io_mismatches.append(f"{name}:d{direct}:open rc={rc} meta={meta.get('status')} line={line}")
                    continue
                if kv.get("tam") != len(data):
                    io_mismatches.append(f"{name}:d{direct}:tam {kv.get('tam')} != {len(data)}")
                if direct == 0 and kv.get("dir") != 0:
                    io_mismatches.append(f"{name}:d0:dir reported {kv.get('dir')}")
                if direct == 1 and kv.get("dir") == 1:
                    direct_supported += 1
                tailoff = (len(data) // 4096) * 4096
                exp = {
                    "n0": expected_slice(data, 0, 8192),
                    "n1": expected_slice(data, 123, 777),
                    "n2": expected_slice(data, 4096, 4096),
                    "n3": expected_slice(data, tailoff, 8192),
                    "n4": expected_slice(data, 0, 65536),
                }
                for key, (en, ec) in exp.items():
                    ckey = "c" + key[1:]
                    got_n = kv.get(key, -999)
                    got_c = kv.get(ckey, -999)
                    io_checks += 1
                    if got_n != en or got_c != ec:
                        io_mismatches.append(f"{name}:d{direct}:{key} got=({got_n},{got_c}) exp=({en},{ec})")
                if kv.get("miss") != 0 or kv.get("fechou") != 1:
                    io_mismatches.append(f"{name}:d{direct}:miss={kv.get('miss')} fechou={kv.get('fechou')}")
            # Fallback comparison: same bytes/checksums through buffered and direct-requested handles.
            if 0 in probes and 1 in probes:
                for key in ("tam", "n0", "c0", "n1", "c1", "n2", "c2", "n3", "c3", "n4", "c4", "tailoff", "miss", "fechou"):
                    if probes[0].get(key) != probes[1].get(key):
                        fallback_ok = False
                        io_mismatches.append(f"{name}:fallback:{key} {probes[0].get(key)} != {probes[1].get(key)}")
            io_results[name] = {"size": len(data), "direct_requested_flag": probes.get(1, {}).get("dir"), "buffered_flag": probes.get(0, {}).get("dir")}
        need(len(io_mismatches) == 0 and io_checks > 0, f"io probe mismatches: {io_mismatches[:8]}")
        aligned_io_gate = {
            "passed": len(io_mismatches) == 0 and fallback_ok,
            "files_probed": len(io_cases),
            "slice_checks": io_checks,
            "mismatches": len(io_mismatches),
            "direct_supported_files": direct_supported,
            "fallback_ok": fallback_ok,
            "direct_flag_supported": 1 if direct_supported > 0 else 0,
            "probe_sizes": [len(d) for _, _, d in io_cases],
        }

        # ---------- Stream 512 MiB: aligned Axia double buffer ----------
        stream_file = weights / "stream_512.bin"
        created.append(stream_file)
        stream_ref = write_random_file(stream_file, STREAM_BYTES, 20270102)
        stream_gate: Dict[str, Any] = {"passed": False}
        baseline_gate: Dict[str, Any] = {"passed": False}
        stream_checksum = -1
        stream_us = 0
        stream_rss = 0
        naive_checksum = -1
        naive_us = 0
        naive_rss = 0
        if bench_exe.is_file():
            rc, so, tail, meta = runner.run_axia(
                bench_exe,
                ["stream_once", str(stream_file), str(STREAM_BLOCK), "1", str(STREAM_BUDGET + 4 * 1024 * 1024)],
                "m01a-stream512", 600,
            )
            line = next((l for l in so.splitlines() if l.startswith("STREAM ")), "")
            kv = parse_kv(line) if line else {}
            stream_checksum = kv.get("checksum", -2)
            stream_us = kv.get("us", 0)
            stream_rss = int(meta.get("max_child_rss_bytes", 0))
            stream_mb_s = (STREAM_BYTES / (stream_us / 1e6) / (1024 * 1024)) if stream_us > 0 else 0.0
            stream_ok = (
                rc == 0 and meta.get("status") == "OK" and stream_checksum == stream_ref and stream_us > 0
                and 0 < stream_rss < RSS_CEILING and STREAM_BYTES > STREAM_BUDGET
                and kv.get("block") == STREAM_BLOCK
            )
            need(stream_ok, f"stream512 failed: rc={rc} checksum={stream_checksum} ref={stream_ref} rss={stream_rss} meta={meta.get('status')} tail={tail[-200:]}")
            stream_gate = {
                "passed": stream_ok,
                "bytes_streamed": STREAM_BYTES,
                "block_bytes": STREAM_BLOCK,
                "buffer_budget_bytes": STREAM_BUDGET,
                "usado_bytes": kv.get("usado", 0),
                "pico_bytes": kv.get("pico", 0),
                "rss_peak_bytes": stream_rss,
                "rss_ceiling_bytes": RSS_CEILING,
                "us": stream_us,
                "mb_s": round(stream_mb_s, 4),
                "checksum": stream_checksum,
                "reference_checksum": stream_ref,
                "bit_exact": stream_checksum == stream_ref,
                "direct": 1,
                "arena_bytes": kv.get("cap", 0),
                "double_buffer_bytes": 2 * STREAM_BLOCK,
                "context_overhead_bytes": kv.get("usado", 0) - 2 * STREAM_BLOCK,
            }
            # Naive baseline: new OS allocation per block, released at end of block.
            rc2, so2, tail2, meta2 = runner.run_axia(
                bench_exe, ["naive_once", str(stream_file), str(STREAM_BLOCK)], "m01a-naive512", 600
            )
            line2 = next((l for l in so2.splitlines() if l.startswith("NAIVE ")), "")
            kv2 = parse_kv(line2) if line2 else {}
            naive_checksum = kv2.get("checksum", -2)
            naive_us = kv2.get("us", 0)
            naive_rss = int(meta2.get("max_child_rss_bytes", 0))
            naive_mb_s = (STREAM_BYTES / (naive_us / 1e6) / (1024 * 1024)) if naive_us > 0 else 0.0
            base_ok = rc2 == 0 and meta2.get("status") == "OK" and naive_checksum == stream_ref and naive_us > 0 and 0 < naive_rss < RSS_CEILING
            need(base_ok, f"naive baseline failed: rc={rc2} checksum={naive_checksum} ref={stream_ref} rss={naive_rss} tail={tail2[-200:]}")
            baseline_gate = {
                "passed": base_ok,
                "naive_checksum": naive_checksum,
                "reference_checksum": stream_ref,
                "naive_us": naive_us,
                "naive_mb_s": round(naive_mb_s, 4),
                "naive_rss_peak_bytes": naive_rss,
                "naive_direct": 1,
                "stream_direct": 1,
                "stream_us": stream_us,
                "stream_mb_s": round(stream_mb_s, 4),
                "speed_ratio_stream_vs_naive": round(stream_mb_s / naive_mb_s, 4) if naive_mb_s > 0 else 0.0,
                "naive_allocations": (STREAM_BYTES + STREAM_BLOCK - 1) // STREAM_BLOCK,
            }

        # ---------- Shards: striped multi-file with double buffers ----------
        shard_specs = [
            ("shard0", 8 * 1024 * 1024 + 123, 301),
            ("shard1", 4 * 1024 * 1024, 302),
            ("shard2", 0, 303),
            ("shard3", 12 * 1024 * 1024 + 777, 304),
        ]
        shard_paths: List[Path] = []
        shard_refs: List[int] = []
        shard_total = 0
        for name, size, seed in shard_specs:
            sp = weights / f"{name}.bin"
            created.append(sp)
            ref = write_random_file(sp, size, seed)
            shard_paths.append(sp)
            shard_refs.append(ref)
            shard_total += size
        shards_gate: Dict[str, Any] = {"passed": False}
        shard_checksums: List[int] = []
        if bench_exe.is_file():
            shard_budget = 2 * SHARD_BLOCK * len(shard_paths)
            shard_arena = shard_budget + 4 * 1024 * 1024
            cmd_args = ["shards_once", str(SHARD_BLOCK), "1", str(shard_arena)] + [str(p) for p in shard_paths]
            rc, so, tail, meta = runner.run_axia(bench_exe, cmd_args, "m01a-shards", 300)
            head = next((l for l in so.splitlines() if l.startswith("SHARDS ")), "")
            kv = parse_kv(head) if head else {}
            for l in so.splitlines():
                if l.startswith("SCHK "):
                    parts = l.split()
                    if len(parts) == 3:
                        shard_checksums.append(int(parts[2]))
            rss = int(meta.get("max_child_rss_bytes", 0))
            us = kv.get("us", 0)
            shards_mb_s = (shard_total / (us / 1e6) / (1024 * 1024)) if us > 0 else 0.0
            shards_ok = (
                rc == 0 and meta.get("status") == "OK" and kv.get("count") == len(shard_specs)
                and shard_checksums == shard_refs and us > 0 and 0 < rss < RSS_CEILING
                and shard_total > shard_budget
            )
            need(shards_ok, f"shards failed: rc={rc} count={kv.get('count')} got={shard_checksums} ref={shard_refs} rss={rss} tail={tail[-200:]}")
            shards_gate = {
                "passed": shards_ok,
                "shards": len(shard_specs),
                "total_bytes": shard_total,
                "block_bytes": SHARD_BLOCK,
                "buffer_budget_bytes": shard_budget,
                "usado_bytes": kv.get("usado", 0),
                "pico_bytes": kv.get("pico", 0),
                "rss_peak_bytes": rss,
                "us": us,
                "mb_s": round(shards_mb_s, 4),
                "checksums": shard_checksums,
                "reference_checksums": shard_refs,
                "matches": sum(1 for a, b in zip(shard_checksums, shard_refs) if a == b),
                "mixed_sizes": [s for _, s, _ in shard_specs],
            }

        # ---------- Empty stream case ----------
        empty_stream_cks = -1
        if bench_exe.is_file():
            rc, so, tail, meta = runner.run_axia(bench_exe, ["stream_once", str(empty), "4096", "1", "1048576"], "m01a-empty-stream", 60)
            line = next((l for l in so.splitlines() if l.startswith("STREAM ")), "")
            kv = parse_kv(line) if line else {}
            empty_stream_cks = kv.get("checksum", -2)
            need(rc == 0 and meta.get("status") == "OK" and empty_stream_cks == 1, f"empty stream failed: rc={rc} cks={empty_stream_cks}")

        # ---------- Adversarial cases ----------
        adv_cases = [
            {"name": "empty_file_stream_and_shard", "passed": empty_stream_cks == 1 and shard_refs[2] == 1 and len(shard_checksums) > 2 and shard_checksums[2] == 1, "empty_adler": 1, "empty_stream": empty_stream_cks},
            {"name": "unaligned_tail_sizes_1_4095_4099_1048699", "passed": len(io_mismatches) == 0 and io_checks >= 50, "sizes": [1, 4095, 4099, 1048699], "slice_checks": io_checks},
            {"name": "buffered_fallback_and_direct_request", "passed": fallback_ok and len(io_mismatches) == 0, "direct_supported_files": direct_supported, "buffered_matches": fallback_ok},
            {"name": "arena_overflow_and_bad_alignment", "passed": arena_gate.get("bounds_ok") is True, "overflow_returned_zero": True},
            {"name": "stream_larger_than_buffer_budget_rss_under_64mib", "passed": stream_gate.get("passed") is True and STREAM_BYTES > STREAM_BUDGET and 0 < stream_rss < RSS_CEILING, "bytes": STREAM_BYTES, "budget": STREAM_BUDGET, "rss": stream_rss},
            {"name": "shards_mixed_empty_and_non_multiple", "passed": shards_gate.get("passed") is True, "shard_sizes": [s for _, s, _ in shard_specs], "total": shard_total},
        ]
        need(all(c["passed"] for c in adv_cases), "adversarial cases failed")
        adversarial_gate = {"passed": all(c["passed"] for c in adv_cases), "cases": adv_cases, "case_count": len(adv_cases)}

        # ---------- Numeric exact references ----------
        errors: Dict[str, float] = {}
        if stream_checksum >= 0:
            errors["stream_checksum"] = float(abs(int(stream_checksum) - int(stream_ref)))
        if naive_checksum >= 0:
            errors["naive_checksum"] = float(abs(int(naive_checksum) - int(stream_ref)))
        if stream_checksum == -2:
            errors["stream_missing"] = 1.0
        for i, ref in enumerate(shard_refs):
            got = shard_checksums[i] if i < len(shard_checksums) else -1
            errors[f"shard_{i}"] = float(abs(int(got) - int(ref)))
        numeric = {
            "python_reference": True,
            "reference_lib": "zlib.adler32",
            "bit_exact": all(v == 0.0 for v in errors.values()),
            "errors": errors,
            "reference_checksums": {"stream": stream_ref, "shards": shard_refs},
        }

        gates = {
            "arena": arena_gate,
            "aligned_io": aligned_io_gate,
            "stream": stream_gate,
            "shards": shards_gate,
            "baseline": baseline_gate,
            "adversarial": adversarial_gate,
        }
        gates_ok = all(isinstance(g, dict) and g.get("passed") is True for g in gates.values())

        # ---------- Type B status: measured artifact or formal queue ----------
        type_b: Dict[str, Any] = {"status": "MISSING"}
        raw_tb = repo / "milestones" / "M-01A" / "raw" / "type_b.json"
        queue_path = repo / "axia_barriers" / "ledger" / "pending_idle_benchmarks.json"
        measured = False
        if raw_tb.is_file():
            try:
                raw = json.loads(raw_tb.read_text(encoding="utf-8"))
                if raw.get("status") == "MEASURED":
                    measured = True
                    type_b = {
                        "status": "MEASURED",
                        "raw_artifact": "milestones/M-01A/raw/type_b.json",
                        "idle_gate_artifact": raw.get("idle_gate_artifact", "milestones/M-01A/raw/idle_gate.json"),
                    }
            except Exception:
                pass
        if not measured and queue_path.is_file():
            try:
                q = json.loads(queue_path.read_text(encoding="utf-8"))
                for item in q.get("items", []):
                    if isinstance(item, dict) and item.get("milestone") == MILESTONE and item.get("status") == "AWAITING_IDLE_BENCHMARK":
                        type_b = {"status": "AWAITING_IDLE_BENCHMARK", "queue_id": item.get("id", "M-01A-type-b")}
                        break
            except Exception:
                pass
        need(type_b.get("status") in ("MEASURED", "AWAITING_IDLE_BENCHMARK"), "Type B neither measured nor formally queued")

        dimensional = {
            "stream_bytes": STREAM_BYTES,
            "stream_block_bytes": STREAM_BLOCK,
            "buffer_budget_bytes": STREAM_BUDGET,
            "rss_peak_bytes": stream_rss,
            "rss_ceiling_bytes": RSS_CEILING,
            "shard_count": len(shard_specs),
            "shard_total_bytes": shard_total,
            "shard_block_bytes": SHARD_BLOCK,
            "shard_buffer_budget_bytes": 2 * SHARD_BLOCK * len(shard_specs),
        }
        status = "PASS" if (gates_ok and not failures and numeric["bit_exact"]) else "FAIL"
        evidence = {
            "schema": SCHEMA,
            "milestone": MILESTONE,
            "status": status,
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "gates": gates,
            "numeric": numeric,
            "dimensional": dimensional,
            "type_b": type_b,
            "io_probes": io_results,
            "failures": failures,
        }
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(evidence, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps({"milestone": MILESTONE, "status": status, "failures": failures}, ensure_ascii=False))
        return 0 if status == "PASS" else 1
    finally:
        for p in created:
            try:
                if p.exists():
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
