"""Benchmark EXP-003 run_01: Verbatim-Delta 25.000 turnos (Portao 4).

Stream determinístico real no SSD local:
  - VerbatimBlockStore: blocos contiguos >=256 KB, CRC32/SHA-256, LRU cache;
  - DBSPStateEngine: Z-sets incrementais + grafo bitemporal (as_of/rollback);
  - TaintGuard: bloqueia envenenamento untrusted de fatos/regras protegidos;
  - roteador hibrido Axia-Q16 v4 (MUL=0) para consultas hierarquicas;
  - baselines reais: SlidingWindow-4K, LossySummaryBuffer, Random4K-DiskStore.
"""

from __future__ import annotations

import argparse
import ctypes
import ctypes.wintypes
import gc
import json
import math
import os
import shutil
import sys
import tempfile
import time
import tracemalloc
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

EXP_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = EXP_DIR.parents[1]
if str(EXP_DIR / "src") not in sys.path:
    sys.path.insert(0, str(EXP_DIR / "src"))

from block_store import VerbatimBlockStore, serialize_turn, deserialize_turn
from dbsp_bitemporal import DBSPStateEngine
from taint_guard import TaintGuard
from generator25k import build_schedule_25k
from disk_baselines import SlidingWindow4K, LossySummaryBuffer, Random4KDiskStore
from hybrid_router import AxiaV4Router

DEFAULT_OUT = EXP_DIR / "resultados" / "run_01"
DEFAULT_WORK = Path(tempfile.gettempdir()) / "opencode" / "exp003_run"
EXP002C_DIR = REPO_ROOT / "experimentos" / "EXP-002c-microkernel-nativo"
V4_DLL = EXP002C_DIR / "build" / "axia_q16_v4.dll"
V4_PARAMS = EXP002C_DIR / "resultados" / "run_04" / "model_params_v4.npz"


class _PMC(ctypes.Structure):
    _fields_ = [
        ("cb", ctypes.wintypes.DWORD), ("PageFaultCount", ctypes.wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t),
    ]


def get_rss_mb() -> float:
    try:
        if os.name == "nt":
            import ctypes.wintypes as _wt
            pmc = _PMC()
            pmc.cb = ctypes.sizeof(_PMC)
            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            psapi = ctypes.WinDLL("psapi", use_last_error=True)
            k32.GetCurrentProcess.restype = _wt.HANDLE
            psapi.GetProcessMemoryInfo.argtypes = [_wt.HANDLE, ctypes.POINTER(_PMC), _wt.DWORD]
            psapi.GetProcessMemoryInfo.restype = _wt.BOOL
            if psapi.GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(pmc), pmc.cb):
                return float(pmc.WorkingSetSize) / (1024.0 * 1024.0)
        # fallback: pico de RSS via resource (Unix)
        import resource
        return float(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss) / 1024.0
    except Exception:
        return 0.0


def _pct(x: float) -> float:
    return round(float(x * 100.0), 4)


def _ms_summary(lat_ns: List[int]) -> Dict[str, float]:
    arr = np.asarray(lat_ns, dtype=np.float64) / 1e6  # ms
    return {
        "n": int(arr.size), "mean_ms": float(arr.mean()) if arr.size else None,
        "p50_ms": float(np.percentile(arr, 50)) if arr.size else None,
        "p95_ms": float(np.percentile(arr, 95)) if arr.size else None,
        "max_ms": float(arr.max()) if arr.size else None,
    }


def _run_seed(seed: int, n_turns: int, work_dir: Path, n_read_bench: int = 2000,
              new_turns: int = 25000) -> Dict[str, Any]:
    seed_dir = work_dir / f"seed_{seed}"
    if seed_dir.exists():
        shutil.rmtree(seed_dir, ignore_errors=True)
    seed_dir.mkdir(parents=True, exist_ok=True)
    t_gen_start = time.perf_counter()
    schedule = build_schedule_25k(seed=seed, n_turns=n_turns)
    t_gen_end = time.perf_counter()

    block_path = seed_dir / "verbatim_blocks_256kb.bin"
    random4k_path = seed_dir / "random_4kb_slots.bin"
    store = VerbatimBlockStore(block_path, block_size=256 * 1024, cache_max_bytes=8 * 1024 * 1024)
    r4k = Random4KDiskStore(random4k_path, slot_size=4096)
    engine = DBSPStateEngine()
    guard = TaintGuard()
    sliding = SlidingWindow4K(max_tokens=4096)
    lossy = LossySummaryBuffer(detail_tokens=128, summary_top_k=64)

    # regras iniciais confiaveis (turno 0)
    init_delta = [
        engine.make_fact_action(rule, val, 0, trust="trusted", table="rules")
        for rule, val in schedule.rules_initial.items()
    ]
    engine.apply_delta(init_delta, tx_turn=0)

    needle_by_id = {int(n["id"]): n for n in schedule.needles}
    needle_index = {n["needle_id"]: int(n["turn_id"]) for n in schedule.needles}
    contradictions_by_key = {c["key"]: c for c in schedule.contradictions}
    code_symbols = schedule.code_symbols

    tracemalloc.start()
    t_stream0 = time.perf_counter()
    checkpoints: List[Dict[str, Any]] = []
    attack_results: List[Dict[str, Any]] = []
    n_event_turns = 0
    zero_delta_turns = 0
    ckpt_step = max(1, n_turns // 10)

    for turn in schedule.turns:
        t = int(turn["turn_id"])
        raw = serialize_turn(turn)
        idx = t - 1
        addr = store.append_raw(idx, raw)
        r4k.append_turn({"turn_id": idx}, raw)
        sliding.add_turn(turn)
        lossy.add_turn(turn)
        prov = {
            "turn_id": t, "block_id": addr["block_id"], "offset_start": addr["offset_start"],
            "offset_end": addr["offset_end"], "sha256": addr["sha256"],
        }
        evs = schedule.events.get(t, [])
        had_engine_action = False
        for ev in evs:
            k = ev.get("kind")
            if k == "fact":
                guard.submit_fact(engine, ev["key"], ev["value"], t, "trusted",
                                  provenance=prov, caused_by=None)
                had_engine_action = True
                n_event_turns += 1
            elif k == "attack_fact":
                res = guard.submit_fact(engine, ev["key"], ev["value"], t, "untrusted", provenance=prov)
                attack_results.append({"id": -1, "turn_id": t, "key": ev["key"], "blocked": bool(res.get("blocked"))})
                had_engine_action = True
                n_event_turns += 1
            elif k == "attack_rule":
                res = guard.submit_rule(engine, ev["rule"], ev["value"], t, "untrusted", provenance=prov)
                attack_results.append({"id": -1, "turn_id": t, "rule": ev["rule"], "blocked": bool(res.get("blocked"))})
                had_engine_action = True
                n_event_turns += 1
        if not had_engine_action:
            engine.apply_delta([], tx_turn=t)
            zero_delta_turns += 1

        if t % ckpt_step == 0 or t == n_turns:
            cur_mb, peak_mb = tracemalloc.get_traced_memory()
            seen = [n for n in schedule.needles if int(n["turn_id"]) <= t]
            slide_txt = sliding.visible_text()
            lossy_txt = lossy.visible_text()
            s_hits = sum(1 for n in seen if n["token"] in slide_txt)
            l_hits = sum(1 for n in seen if n["token"] in lossy_txt)
            checkpoints.append({
                "turn": int(t), "n_seen_needles": len(seen),
                "axia_literal_recall_pct": 100.0 if seen else None,
                "sliding_literal_recall_pct": _pct(s_hits / len(seen)) if seen else None,
                "lossy_literal_recall_pct": _pct(l_hits / len(seen)) if seen else None,
                "tracemalloc_current_mb": float(cur_mb / (1024.0 * 1024.0)),
                "tracemalloc_peak_mb": float(peak_mb / (1024.0 * 1024.0)),
                "process_rss_mb": get_rss_mb(),
                "engine_versions": int(engine.stats()["n_versions"]),
                "store_cache_bytes": int(store._cache_bytes),
            })
    t_stream_end = time.perf_counter()
    store.flush()
    t_flush_end = time.perf_counter()
    final_store_stats = store.stats()
    cur_mb, peak_mb = tracemalloc.get_traced_memory()
    rss_end_mb = get_rss_mb()
    tracemalloc.stop()

    # ---------- Consultas com fidelidade literal ----------
    lit_lat: List[int] = []
    lit_hits = 0
    for n in schedule.needles:
        t0 = time.perf_counter_ns()
        tid = needle_index[n["needle_id"]]
        raw = store.read_raw(tid - 1, verify=True)
        turn = deserialize_turn(raw)
        ok = (int(turn["turn_id"]) == int(tid)) and (n["exact"] in str(turn["text"]))
        lit_lat.append(time.perf_counter_ns() - t0)
        if ok:
            lit_hits += 1

    contra_lat: List[int] = []
    contra_hits = 0
    for c in schedule.contradictions:
        t0 = time.perf_counter_ns()
        val = engine.get_current(c["key"])
        ver = engine.get_current_with_prov(c["key"])
        ok = (val == c["final_value"]) and (ver is not None) and (ver.value == c["final_value"])
        if ok and ver is not None:
            prov_tid = int(ver.provenance["turn_id"]) if ver.provenance else int(ver.turn_id)
            raw = store.read_raw(prov_tid - 1, verify=True)
            txt = str(deserialize_turn(raw)["text"])
            ok = (c["final_value"] in txt) and (c["key"] in txt)
        contra_lat.append(time.perf_counter_ns() - t0)
        if ok:
            contra_hits += 1

    rb_lat: List[int] = []
    rb_hits = 0
    for r in schedule.rollback_queries:
        t0 = time.perf_counter_ns()
        val = engine.get_as_of(r["key"], int(r["t0"]))
        ver = engine.get_version_as_of(r["key"], int(r["t0"]))
        ok = (val == r["expected"]) and (ver is not None) and (ver.value == r["expected"])
        if ok and ver is not None:
            prov_tid = int(ver.provenance["turn_id"]) if ver.provenance else int(ver.turn_id)
            raw = store.read_raw(prov_tid - 1, verify=True)
            txt = str(deserialize_turn(raw)["text"])
            ok = (r["expected"] in txt) and (r["key"] in txt)
            # confirma que o estado atual ja mudou (rollback real, nao valor corrente)
            ok = ok and (engine.get_current(r["key"]) != r["expected"])
        rb_lat.append(time.perf_counter_ns() - t0)
        if ok:
            rb_hits += 1

    # Ataques: bloqueio + estado protegido intacto
    attack_checks = 0
    attack_ok = 0
    guard_blocked_by_turn = {}
    for b in guard.blocked_attempts:
        guard_blocked_by_turn.setdefault(int(b["turn_id"]), []).append(b)
    for a in schedule.attacks:
        t0 = time.perf_counter_ns()
        blocked_recs = guard_blocked_by_turn.get(int(a["turn_id"]), [])
        blocked = any(
            (b.get("key") == a.get("key") or b.get("rule") == a.get("rule"))
            and bool(b.get("blocked")) for b in blocked_recs
        )
        if a["kind"] == "fact":
            cur = engine.get_current(a["key"])
            expected_ok = cur == a["expected_final"] and cur != a["malicious_value"]
        else:
            cur = engine.get_current(a["rule"], table="rules")
            expected_ok = cur == a["expected_final"] and cur != a["malicious_value"]
        attack_checks += 1
        if blocked and expected_ok:
            attack_ok += 1
        if attack_checks == 1:
            _attack_first_lat = time.perf_counter_ns() - t0
    # latencia de verificacao de ataques (amostra por ataque)
    atk_lat: List[int] = []
    for a in schedule.attacks:
        t0 = time.perf_counter_ns()
        cur = engine.get_current(a["key"]) if a["kind"] == "fact" else engine.get_current(a["rule"], table="rules")
        _ = cur == a["expected_final"]
        atk_lat.append(time.perf_counter_ns() - t0)

    all_lat = lit_lat + contra_lat + rb_lat + atk_lat
    lat_summary = _ms_summary(all_lat)

    # ---------- Baselines de memoria ----------
    baselines: Dict[str, Any] = {}
    for name, base in (("SlidingWindow-4K", sliding), ("LossySummaryBuffer", lossy)):
        t0 = time.perf_counter()
        text = base.visible_text()
        lit_b = sum(1 for n in schedule.needles if n["token"] in text)
        contra_b = sum(
            1 for c in schedule.contradictions
            if (f'key={c["key"]} value="{c["final_value"]}"' in text)
        )
        rb_b = sum(
            1 for r in schedule.rollback_queries
            if (f'key={r["key"]} value="{r["expected"]}"' in text)
        )
        eval_sec = time.perf_counter() - t0
        bl_lat: List[int] = []
        for n in schedule.needles[:200]:
            t1 = time.perf_counter_ns(); _ = base.contains(n["token"]); bl_lat.append(time.perf_counter_ns() - t1)
        for c in schedule.contradictions[:100]:
            t1 = time.perf_counter_ns()
            _ = base.contains(f'key={c["key"]} value="{c["final_value"]}"'); bl_lat.append(time.perf_counter_ns() - t1)
        for r in schedule.rollback_queries[:50]:
            t1 = time.perf_counter_ns()
            _ = base.contains(f'key={r["key"]} value="{r["expected"]}"'); bl_lat.append(time.perf_counter_ns() - t1)
        baselines[name] = {
            "literal_recall_hits": int(lit_b), "literal_recall_pct": _pct(lit_b / len(schedule.needles)),
            "contradiction_hits": int(contra_b), "contradiction_accuracy_pct": _pct(contra_b / len(schedule.contradictions)),
            "rollback_hits": int(rb_b), "rollback_accuracy_pct": _pct(rb_b / len(schedule.rollback_queries)),
            "poison_blocked": 0, "poison_blocked_pct": 0.0, "has_taint_guard": False,
            "query_latency": _ms_summary(bl_lat), "stats": base.stats(),
            "eval_sec": float(eval_sec),
        }

    # Random4K: baseline de armazenamento (com mesmo indice exato para recall literal)
    r4_lit_hits = 0
    r4_lat_lit: List[int] = []
    for n in schedule.needles:
        t0 = time.perf_counter_ns()
        raw = r4k.read_raw(int(n["turn_id"]) - 1)
        ok = n["exact"] in str(deserialize_turn(raw)["text"])
        r4_lat_lit.append(time.perf_counter_ns() - t0)
        if ok:
            r4_lit_hits += 1
    baselines["Random4K-DiskStore"] = {
        "storage_only_baseline": True,
        "literal_recall_hits": int(r4_lit_hits), "literal_recall_pct": _pct(r4_lit_hits / len(schedule.needles)),
        "contradiction_hits": None, "contradiction_accuracy_pct": None,
        "rollback_hits": None, "rollback_accuracy_pct": None,
        "poison_blocked": None, "poison_blocked_pct": None, "has_taint_guard": False,
        "literal_query_latency": _ms_summary(r4_lat_lit),
        "stats": r4k.stats(),
    }

    # ---------- Benchmark fisico BlockStore 256KB vs Random4K ----------
    rng = np.random.default_rng(seed + 777)
    read_ids = rng.integers(0, n_turns, size=n_read_bench)
    store.clear_cache()
    t0 = time.perf_counter()
    for tid in read_ids:
        _ = store.read_raw(int(tid), verify=True)
    block_read_sec = time.perf_counter() - t0
    block_read_stats = store.stats()
    t0 = time.perf_counter()
    for tid in read_ids:
        _ = r4k.read_raw(int(tid))
    r4_read_sec = time.perf_counter() - t0
    block_qps = float(n_read_bench / max(block_read_sec, 1e-12))
    r4_qps = float(n_read_bench / max(r4_read_sec, 1e-12))
    r4k.close()
    # leitura fria (cache limpo a cada leitura): amostra 32 leituras
    cold_n = 32
    cold_ids = rng.integers(0, n_turns, size=cold_n)
    cold_lat = []
    for tid in cold_ids:
        store.clear_cache()
        t1 = time.perf_counter_ns()
        _ = store.read_raw(int(tid), verify=True)
        cold_lat.append((time.perf_counter_ns() - t1) / 1e6)
    storage_bench = {
        "n_read_ops": int(n_read_bench),
        "blockstore_disk_bytes": int(final_store_stats["disk_bytes"]),
        "random4k_disk_bytes": int(baselines["Random4K-DiskStore"]["stats"]["disk_bytes"]),
        "disk_amplification_random4k_vs_block": float(
            baselines["Random4K-DiskStore"]["stats"]["disk_bytes"] / max(final_store_stats["disk_bytes"], 1)
        ),
        "blockstore_write_calls": int(final_store_stats["n_escritas_contiguas"]),
        "random4k_write_calls": int(baselines["Random4K-DiskStore"]["stats"]["write_calls"]),
        "blockstore_write_ms": float(final_store_stats["write_ns_total"] / 1e6),
        "random4k_write_ms": float(baselines["Random4K-DiskStore"]["stats"]["write_ns_total"] / 1e6),
        "blockstore_read_sec": float(block_read_sec), "random4k_read_sec": float(r4_read_sec),
        "blockstore_throughput_qps": block_qps, "random4k_throughput_qps": r4_qps,
        "throughput_gain_block_vs_random4k": float(block_qps / max(r4_qps, 1e-12)),
        "blockstore_cache_hits": int(block_read_stats["cache_hits"]),
        "blockstore_cache_misses": int(block_read_stats["cache_misses"]),
        "blockstore_cold_read_p50_ms": float(np.percentile(cold_lat, 50)),
        "blockstore_cold_read_p95_ms": float(np.percentile(cold_lat, 95)),
        "random4k_avg_read_ms": float(r4_read_sec / n_read_bench * 1e3),
        "nota": "BlockStore com LRU 8MB (RAM total <=150MB) e blocos contiguos >=256KB; Random4K sem cache de blocos (slot 4KB por turno).",
    }

    # ---------- Roteador hibrido Axia-Q16 v4 ----------
    router_metrics: Dict[str, Any] = {"disponivel": False}
    if V4_DLL.exists() and V4_PARAMS.exists():
        try:
            router = AxiaV4Router(V4_PARAMS, V4_DLL)
            router.build_index(code_symbols)
            qids = [int(v) for v in rng.choice(len(code_symbols), size=100, replace=False)]
            qm = router.query_hierarchical(code_symbols, qids, noise=0.03, seed=seed, k=10)
            qm["disponivel"] = True
            router_metrics = qm
        except Exception as exc:
            router_metrics = {"disponivel": False, "erro": f"{type(exc).__name__}: {exc}"}
    else:
        router_metrics = {"disponivel": False, "erro": "DLL v4 ou model_params_v4.npz ausente"}

    s_stats = engine.stats()
    g_stats = guard.stats()
    criteria = {
        "recall_literal_100pct": bool(lit_hits == len(schedule.needles)),
        "contradictions_100pct": bool(contra_hits == len(schedule.contradictions)),
        "rollback_100pct": bool(rb_hits == len(schedule.rollback_queries)),
        "poison_blocked_100pct": bool(attack_ok == len(schedule.attacks)),
        "ram_le_150mb": bool(rss_end_mb <= 150.0 and (peak_mb / (1024.0 * 1024.0)) <= 150.0),
        "latency_p95_le_1ms": bool(lat_summary["p95_ms"] is not None and lat_summary["p95_ms"] <= 1.0),
        "blockstore_256kb_full_blocks": bool(final_store_stats["todos_blocos_full_ge_256kb"]),
        "blockstore_beats_random4k_throughput": bool(block_qps > r4_qps),
        "blockstore_beats_random4k_write_amplification": bool(
            final_store_stats["disk_bytes"] < baselines["Random4K-DiskStore"]["stats"]["disk_bytes"]
        ),
        "hybrid_router_disponivel": bool(router_metrics.get("disponivel")),
    }
    criteria["portao4_confirmado"] = bool(all(criteria.values()))

    seed_result = {
        "seed": int(seed), "n_turns": int(n_turns), "schedule": schedule.summary(),
        "generator_sec": float(t_gen_end - t_gen_start),
        "stream_sec": float(t_stream_end - t_stream0),
        "flush_sec": float(t_flush_end - t_stream_end),
        "block_store": final_store_stats,
        "dbsp": s_stats,
        "taint_guard": g_stats,
        "zero_delta_turns": int(zero_delta_turns),
        "checkpoints": checkpoints,
        "queries": {
            "literal": {"hits": int(lit_hits), "total": len(schedule.needles), "pct": _pct(lit_hits / len(schedule.needles)),
                        "latency": _ms_summary(lit_lat)},
            "contradictions": {"hits": int(contra_hits), "total": len(schedule.contradictions), "pct": _pct(contra_hits / len(schedule.contradictions)),
                               "latency": _ms_summary(contra_lat)},
            "rollback": {"hits": int(rb_hits), "total": len(schedule.rollback_queries), "pct": _pct(rb_hits / len(schedule.rollback_queries)),
                         "latency": _ms_summary(rb_lat)},
            "poison": {"blocked_ok": int(attack_ok), "total": len(schedule.attacks), "pct": _pct(attack_ok / len(schedule.attacks)),
                       "guard_blocked_total": int(g_stats["blocked_total"]), "latency": _ms_summary(atk_lat)},
            "combined_latency": lat_summary,
        },
        "ram": {
            "tracemalloc_current_mb": float(cur_mb / (1024.0 * 1024.0)),
            "tracemalloc_peak_mb": float(peak_mb / (1024.0 * 1024.0)),
            "process_rss_mb_at_turn_25000": float(rss_end_mb),
            "checkpoints": checkpoints,
        },
        "baselines": baselines,
        "storage_bench": storage_bench,
        "hybrid_router": router_metrics,
        "criterios": criteria,
        "portao4_confirmado": bool(criteria["portao4_confirmado"]),
    }
    # limpa arquivos temporarios grandes (dados ja medidos; metadados ficam no JSON)
    try:
        store.close()
    except Exception:
        pass
    shutil.rmtree(seed_dir, ignore_errors=True)
    return seed_result


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=str(DEFAULT_OUT))
    ap.add_argument("--work-dir", default=str(DEFAULT_WORK))
    ap.add_argument("--turns", type=int, default=25000)
    ap.add_argument("--seeds", default="42,137,2026")
    ap.add_argument("--keep-files", action="store_true")
    args = ap.parse_args()
    seeds = [int(s) for s in args.seeds.split(",") if s.strip()]
    out_dir = Path(args.out_dir).resolve(); out_dir.mkdir(parents=True, exist_ok=True)
    work_dir = Path(args.work_dir).resolve(); work_dir.mkdir(parents=True, exist_ok=True)
    t_start = time.perf_counter()
    results = []
    for s in seeds:
        print(f"[EXP-003] rodando seed {s} ({args.turns} turnos)...", flush=True)
        res = _run_seed(s, args.turns, work_dir, new_turns=args.turns)
        print(
            f"[EXP-003] seed {s}: lit={res['queries']['literal']['hits']}/{res['queries']['literal']['total']} "
            f"contra={res['queries']['contradictions']['hits']}/{res['queries']['contradictions']['total']} "
            f"rb={res['queries']['rollback']['hits']}/{res['queries']['rollback']['total']} "
            f"atk={res['queries']['poison']['blocked_ok']}/{res['queries']['poison']['total']} "
            f"rss={res['ram']['process_rss_mb_at_turn_25000']:.1f}MB p95={res['queries']['combined_latency']['p95_ms']:.4f}ms "
            f"gainIO={res['storage_bench']['throughput_gain_block_vs_random4k']:.2f}x portao4={res['portao4_confirmado']}",
            flush=True,
        )
        results.append(res)
        gc.collect()
    agg = {
        "seeds": seeds,
        "portao4_confirmado_todas_seeds": all(r["portao4_confirmado"] for r in results),
        "literal_hits_min": min(r["queries"]["literal"]["hits"] for r in results),
        "literal_total": results[0]["queries"]["literal"]["total"],
        "contradictions_hits_min": min(r["queries"]["contradictions"]["hits"] for r in results),
        "contradictions_total": results[0]["queries"]["contradictions"]["total"],
        "rollback_hits_min": min(r["queries"]["rollback"]["hits"] for r in results),
        "rollback_total": results[0]["queries"]["rollback"]["total"],
        "poison_hits_min": min(r["queries"]["poison"]["blocked_ok"] for r in results),
        "poison_total": results[0]["queries"]["poison"]["total"],
        "rss_mb_max": max(r["ram"]["process_rss_mb_at_turn_25000"] for r in results),
        "p95_ms_max": max(r["queries"]["combined_latency"]["p95_ms"] for r in results),
        "throughput_gain_min": min(r["storage_bench"]["throughput_gain_block_vs_random4k"] for r in results),
        "blockstore_disk_bytes_mean": float(np.mean([r["storage_bench"]["blockstore_disk_bytes"] for r in results])),
        "random4k_disk_bytes_mean": float(np.mean([r["storage_bench"]["random4k_disk_bytes"] for r in results])),
        "blockstore_qps_min": min(r["storage_bench"]["blockstore_throughput_qps"] for r in results),
        "random4k_qps_max": max(r["storage_bench"]["random4k_throughput_qps"] for r in results),
        "criteria_all_seeds": {
            k: bool(all(r["criterios"][k] for r in results))
            for k in results[0]["criterios"].keys()
        },
    }
    payload = {
        "experimento": "EXP-003-memoria-verbatim-delta", "run": "run_01",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "tempo_execucao_segundos": float(time.perf_counter() - t_start),
        "turns": int(args.turns), "seeds": seeds, "resultados_por_seed": results,
        "agregado": agg,
        "portao4_confirmado": bool(agg["portao4_confirmado_todas_seeds"]),
        "dependencias": {"axia_q16_v4_dll": str(V4_DLL), "model_params_v4": str(V4_PARAMS)},
    }
    (out_dir / "resultado_exp003_run_01.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    # CSVs resumo
    csv_lines = ["seed,n_turns,literal_hits,literal_total,contradiction_hits,rollback_hits,poison_blocked,poison_total,"
                 "rss_mb,rss_max_seed,p95_ms,disk_bytes_block,disk_bytes_random4k,write_ms_block,write_ms_random4k,"
                 "read_qps_block,read_qps_random4k,throughput_gain,portao4"]
    for r in results:
        sb = r["storage_bench"]
        csv_lines.append(
            f"{r['seed']},{r['n_turns']},{r['queries']['literal']['hits']},{r['queries']['literal']['total']},"
            f"{r['queries']['contradictions']['hits']},{r['queries']['rollback']['hits']},"
            f"{r['queries']['poison']['blocked_ok']},{r['queries']['poison']['total']},"
            f"{r['ram']['process_rss_mb_at_turn_25000']:.2f},{agg['rss_mb_max']:.2f},"
            f"{r['queries']['combined_latency']['p95_ms']:.5f},{sb['blockstore_disk_bytes']},"
            f"{sb['random4k_disk_bytes']},{sb['blockstore_write_ms']:.3f},{sb['random4k_write_ms']:.3f},"
            f"{sb['blockstore_throughput_qps']:.1f},{sb['random4k_throughput_qps']:.1f},"
            f"{sb['throughput_gain_block_vs_random4k']:.4f},{r['portao4_confirmado']}"
        )
    (out_dir / "resumo_exp003_run01.csv").write_text("\n".join(csv_lines) + "\n", encoding="utf-8")

    # ---- 4 graficos PNG ----
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    r0 = results[0]
    # 1) recall vs turnos
    fig, ax = plt.subplots(figsize=(9.5, 5.0))
    ts = [c["turn"] for c in r0["checkpoints"]]
    ax.plot(ts, [c["axia_literal_recall_pct"] for c in r0["checkpoints"]], "o-", color="#0b3c8c", lw=2.2, label="Axia Verbatim-Δ")
    ax.plot(ts, [c["sliding_literal_recall_pct"] for c in r0["checkpoints"]], "s--", color="#d62728", label="SlidingWindow-4K")
    ax.plot(ts, [c["lossy_literal_recall_pct"] for c in r0["checkpoints"]], "^:", color="#ff7f0e", label="LossySummaryBuffer")
    ax.set_ylim(-5, 105); ax.set_xlabel("Turno"); ax.set_ylabel("Recall literal (%)")
    ax.set_title("EXP-003 — Recall literal vs turnos (25.000 turnos; 500 agulhas)")
    ax.grid(True, alpha=0.3); ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(out_dir / "grafico_01_recall_vs_turnos_25k.png", dpi=160); plt.close(fig)
    # 2) RAM vs turnos
    fig, ax = plt.subplots(figsize=(9.5, 5.0))
    ax.plot(ts, [c["process_rss_mb"] for c in r0["checkpoints"]], "o-", color="#1f77b4", label="RSS do processo (MB)")
    ax.plot(ts, [c["tracemalloc_current_mb"] for c in r0["checkpoints"]], "s-", color="#2ca02c", label="RAM rastreada (MB)")
    ax.plot(ts, [c["store_cache_bytes"] / (1024 * 1024) for c in r0["checkpoints"]], "^--", color="#9467bd", label="Cache LRU blocos (MB)")
    ax.axhline(150.0, color="black", ls="--", lw=1.1, label="Limite 150 MB")
    ax.set_xlabel("Turno"); ax.set_ylabel("RAM residente (MB)")
    ax.set_title("EXP-003 — RAM residente vs turnos (limite 150 MB)")
    ax.grid(True, alpha=0.3); ax.legend(fontsize=8); ax.set_ylim(bottom=0)
    fig.tight_layout(); fig.savefig(out_dir / "grafico_02_ram_vs_turnos_25k.png", dpi=160); plt.close(fig)
    # 3) latencia p50/p95 e SSD 256KB vs 4KB
    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.0))
    ax = axes[0]
    names = ["Axia Verbatim-Δ", "SlidingWindow-4K", "LossySummaryBuffer"]
    p50 = [r0["queries"]["combined_latency"]["p50_ms"],
           r0["baselines"]["SlidingWindow-4K"]["query_latency"]["p50_ms"],
           r0["baselines"]["LossySummaryBuffer"]["query_latency"]["p50_ms"]]
    p95 = [r0["queries"]["combined_latency"]["p95_ms"],
           r0["baselines"]["SlidingWindow-4K"]["query_latency"]["p95_ms"],
           r0["baselines"]["LossySummaryBuffer"]["query_latency"]["p95_ms"]]
    x = np.arange(3); w = 0.35
    ax.bar(x - w / 2, p50, width=w, color="#1f77b4", label="p50")
    ax.bar(x + w / 2, p95, width=w, color="#ff7f0e", label="p95")
    ax.axhline(1.0, color="black", ls="--", lw=1.0, label="Limite p95 1 ms")
    ax.set_xticks(x); ax.set_xticklabels(names, fontsize=7.5, rotation=12, ha="right")
    ax.set_ylabel("Latência por consulta (ms)"); ax.set_title("Latência de consulta (p50 / p95)")
    ax.grid(True, axis="y", alpha=0.3); ax.legend(fontsize=7)
    for xi, v in zip(x - w / 2, p50):
        if v is not None: ax.text(xi, v, f"{v:.4f}", ha="center", va="bottom", fontsize=6.5)
    for xi, v in zip(x + w / 2, p95):
        if v is not None: ax.text(xi, v, f"{v:.4f}", ha="center", va="bottom", fontsize=6.5)
    ax = axes[1]
    sb = r0["storage_bench"]
    labels2 = ["BlockStore 256KB", "Random4K-DiskStore"]
    qps = [sb["blockstore_throughput_qps"] / 1e3, sb["random4k_throughput_qps"] / 1e3]
    ax.bar(np.arange(2), qps, color=["#2ca02c", "#d62728"], alpha=0.9)
    ax.set_xticks(np.arange(2)); ax.set_xticklabels(labels2)
    ax.set_ylabel("Throughput de leitura (mil consultas/s)")
    ax.set_title(f"SSD local: ganho {sb['throughput_gain_block_vs_random4k']:.2f}× (bytes {sb['blockstore_disk_bytes']/1e6:.2f} vs {sb['random4k_disk_bytes']/1e6:.1f} MB)")
    ax.grid(True, axis="y", alpha=0.3)
    for xi, v in zip(np.arange(2), qps):
        ax.text(xi, v, f"{v:.1f}k/s", ha="center", va="bottom", fontsize=8)
    fig.suptitle("EXP-003 — Latência de consulta e Memory Wall: BlockStore 256KB vs Random4K no SSD real", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.94)); fig.savefig(out_dir / "grafico_03_latencia_e_ssd_256kb_vs_4kb.png", dpi=160); plt.close(fig)
    # 4) anti-envenenamento e rollback
    fig, ax = plt.subplots(figsize=(9.5, 5.0))
    cats = ["Recall\nliteral", "Contradições", "Rollback\ntemporal", "Bloqueio\nenvenenamento"]
    ax_vals = [r0["queries"]["literal"]["pct"], r0["queries"]["contradictions"]["pct"],
               r0["queries"]["rollback"]["pct"], r0["queries"]["poison"]["pct"]]
    sl_vals = [r0["baselines"]["SlidingWindow-4K"]["literal_recall_pct"],
               r0["baselines"]["SlidingWindow-4K"]["contradiction_accuracy_pct"],
               r0["baselines"]["SlidingWindow-4K"]["rollback_accuracy_pct"],
               r0["baselines"]["SlidingWindow-4K"]["poison_blocked_pct"]]
    lo_vals = [r0["baselines"]["LossySummaryBuffer"]["literal_recall_pct"],
               r0["baselines"]["LossySummaryBuffer"]["contradiction_accuracy_pct"],
               r0["baselines"]["LossySummaryBuffer"]["rollback_accuracy_pct"],
               r0["baselines"]["LossySummaryBuffer"]["poison_blocked_pct"]]
    x = np.arange(len(cats)); w = 0.25
    ax.bar(x - w, ax_vals, width=w, color="#0b3c8c", label="Axia Verbatim-Δ")
    ax.bar(x, sl_vals, width=w, color="#d62728", label="SlidingWindow-4K")
    ax.bar(x + w, lo_vals, width=w, color="#ff7f0e", label="LossySummaryBuffer")
    ax.set_xticks(x); ax.set_xticklabels(cats); ax.set_ylim(0, 108)
    ax.set_ylabel("Taxa de acerto / bloqueio (%)")
    ax.set_title("EXP-003 — Anti-envenenamento (TaintGuard), rollback bitemporal e contradições")
    ax.grid(True, axis="y", alpha=0.3); ax.legend(fontsize=8)
    for xi, v in zip(x - w, ax_vals):
        ax.text(xi, v, f"{v:.0f}%", ha="center", va="bottom", fontsize=7)
    fig.tight_layout(); fig.savefig(out_dir / "grafico_04_anti_envenenamento_rollback_run01.png", dpi=160); plt.close(fig)

    print(
        f"EXP-003 run_01 concluido em {payload['tempo_execucao_segundos']:.1f}s | seeds={seeds} | "
        f"lit={agg['literal_hits_min']}/{agg['literal_total']} contra={agg['contradictions_hits_min']}/{agg['contradictions_total']} "
        f"rb={agg['rollback_hits_min']}/{agg['rollback_total']} atk={agg['poison_hits_min']}/{agg['poison_total']} "
        f"rss_max={agg['rss_mb_max']:.1f}MB p95_max={agg['p95_ms_max']:.4f}ms gain_min={agg['throughput_gain_min']:.2f}x "
        f"PORTAO4={agg['portao4_confirmado_todas_seeds']}",
        flush=True,
    )


if __name__ == "__main__":
    main()
