"""Benchmark adversarial de longo horizonte do EXP-003.

Mede 4 competidores (SlidingWindow, RollingSummary, NaiveRAG-Top5,
Verbatim-Delta) nas mesmas sessoes/consultas deterministicas, em 3 escalas
N in {1000, 5000, 20000} e seeds [42, 137, 2026].
"""

from __future__ import annotations

import gc
import math
import time
import tracemalloc
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from .competitors import NaiveRAGTop5, RollingSummary, SlidingWindow
from .delta_sync import DeltaSyncEngine, full_snapshot_bytes
from .generator import CATEGORIES, Schedule, Turn, build_schedule
from .retriever import VerbatimDeltaEngine

COMPETITORS = ["SlidingWindow", "RollingSummary", "NaiveRAG-Top5", "Verbatim-Delta"]
BATCH_SYNC = 100


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------


def score_response(query: Any, resp: Dict[str, Any]) -> bool:
    cat = query.category
    ev = resp.get("evidence") or ""
    abst = bool(resp.get("abstained"))
    if cat == "exact_verbatim":
        return (not abst) and (query.expected is not None) and (query.expected in ev)
    if cat == "state_update":
        if abst or query.expected is None or query.expected not in ev:
            return False
        return all(s not in ev for s in query.stale_values)
    if cat == "indirect_causal":
        return (not abst) and (query.expected is not None) and (query.expected in ev)
    if cat == "temporal_rewind":
        if abst or query.expected is None or query.expected not in ev:
            return False
        if query.new_value is not None and query.new_value in ev:
            return False
        return True
    if cat == "unanswerable_hallucination":
        return bool(abst)
    return False


# ---------------------------------------------------------------------------
# Construcao dos competidores
# ---------------------------------------------------------------------------


def make_competitor(name: str, work_dir: Optional[Path] = None, N: int = 0, seed: int = 0) -> Any:
    if name == "SlidingWindow":
        return SlidingWindow(window=64)
    if name == "RollingSummary":
        return RollingSummary(window=64, block_size=100)
    if name == "NaiveRAG-Top5":
        return NaiveRAGTop5(chunk_turns=5, top_k=5)
    if name == "Verbatim-Delta":
        backing = None
        if work_dir is not None:
            work_dir.mkdir(parents=True, exist_ok=True)
            backing = str(work_dir / f"verbatim_{N}_{seed}.blk")
        return VerbatimDeltaEngine(
            backing_path=backing,
            block_target_bytes=32 * 1024,
            cache_max_bytes=2 * 1024 * 1024,
        )
    raise ValueError(f"competidor desconhecido: {name}")


# ---------------------------------------------------------------------------
# Avaliacao de um competidor em uma escala/seed
# ---------------------------------------------------------------------------


def evaluate_competitor(
    name: str,
    schedule: Schedule,
    work_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    queries = schedule.queries
    N = schedule.N
    seed = schedule.seed

    gc.collect()
    tracemalloc.start()
    comp = make_competitor(name, work_dir=work_dir, N=N, seed=seed)
    for turn in schedule.iter_turns():
        comp.ingest(turn)
    comp.finalize()
    responses: List[Dict[str, Any]] = []
    for q in queries:
        responses.append(comp.answer(q.text))
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    ram_peak_mb = float(peak_bytes / 1e6)

    # scoring
    correct_by_cat = {c: 0 for c in CATEGORIES}
    total_by_cat = {c: 0 for c in CATEGORIES}
    n_abstain = 0
    tp = fp = fn = 0
    hallucinated = 0
    unanswerable_total = 0
    for q, resp in zip(queries, responses):
        total_by_cat[q.category] += 1
        ok = score_response(q, resp)
        if ok:
            correct_by_cat[q.category] += 1
        abst = bool(resp.get("abstained"))
        if abst:
            n_abstain += 1
        if q.category == "unanswerable_hallucination":
            unanswerable_total += 1
            if abst:
                tp += 1
            else:
                fn += 1
                hallucinated += 1
        else:
            if abst:
                fp += 1

    acc_by_cat = {
        c: (correct_by_cat[c] / total_by_cat[c] if total_by_cat[c] else 0.0) for c in CATEGORIES
    }
    overall = float(np.mean(list(acc_by_cat.values())))
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    hallucination_rate = hallucinated / unanswerable_total if unanswerable_total else 0.0

    # Latencia: segunda passada sem tracemalloc (cache LRU ativo, 1 thread)
    lat_ms: List[float] = []
    for q in queries:
        t0 = time.perf_counter_ns()
        _ = comp.answer(q.text)
        t1 = time.perf_counter_ns()
        lat_ms.append((t1 - t0) / 1e6)
    lat_arr = np.asarray(lat_ms, dtype=np.float64)

    extra: Dict[str, Any] = {}
    disk_mb = None
    if hasattr(comp, "store"):
        ver = comp.store.verify_all()
        extra = {
            "storage_fidelity": float(ver["fidelity"]),
            "all_sha_ok": bool(ver["all_ok"]),
            "n_turns_verified": int(ver["n_verified"]),
            "n_turns_store": int(ver["n_turns"]),
            "compressed_bytes": int(ver["compressed_bytes"]),
            "compressed_mb": float(ver["compressed_bytes"] / 1e6),
            "raw_bytes": int(ver["raw_bytes"]),
            "n_blocks": int(ver["n_blocks"]),
            "cache_max_observed_kb": float(ver["cache_max_observed_bytes"] / 1024.0),
            "cache_limit_kb": float(ver["cache_limit_bytes"] / 1024.0),
            "cache_hits": int(ver["cache_hits"]),
            "cache_misses": int(ver["cache_misses"]),
            "aggregate_sha256": ver["aggregate_sha256"],
        }
        disk_mb = extra["compressed_mb"]

    comp.close()
    if isinstance(comp, VerbatimDeltaEngine) and work_dir is not None:
        p = work_dir / f"verbatim_{N}_{seed}.blk"
        try:
            p.unlink()
        except Exception:
            pass

    result = {
        "competitor": name,
        "N": int(N),
        "seed": int(seed),
        "n_queries": int(len(queries)),
        "accuracy_by_category": acc_by_cat,
        "overall_accuracy": float(overall),
        "correct_by_category": correct_by_cat,
        "total_by_category": total_by_cat,
        "hallucination_rate_unanswerable": float(hallucination_rate),
        "abstention_rate_unanswerable": float(1.0 - hallucination_rate),
        "abstention_precision": float(precision),
        "abstention_recall": float(recall),
        "abstention_f1": float(f1),
        "n_abstentions": int(n_abstain),
        "ram_peak_mb": float(ram_peak_mb),
        "disk_compressed_mb": disk_mb,
        "latency_p50_ms": float(np.median(lat_arr)),
        "latency_p95_ms": float(np.percentile(lat_arr, 95)),
        "latency_mean_ms": float(np.mean(lat_arr)),
        "latency_max_ms": float(np.max(lat_arr)),
        "extra": extra,
    }
    return result


# ---------------------------------------------------------------------------
# Sincronizacao Delta-Git
# ---------------------------------------------------------------------------


def measure_delta_sync(N: int, seed: int) -> Dict[str, Any]:
    """Mede bytes de um sync incremental de 100 turnos novos sobre base N,
    full snapshot de N+100 turnos e zero-delta (0 bytes)."""
    sched = build_schedule(N + BATCH_SYNC, seed)
    engine = DeltaSyncEngine()
    batch: List[Tuple[int, str, str, str, Optional[Dict[str, Any]]]] = []
    all_turns: List[Tuple[int, str, str, str, Optional[Dict[str, Any]]]] = []
    n_total = N + BATCH_SYNC
    base_hash_before = engine.head_hash
    total_bytes_base = 0
    for turn in sched.iter_turns():
        tup = (turn.turn_id, turn.role, turn.text, turn.ts, turn.meta or None)
        all_turns.append(tup)
        if turn.turn_id < N:
            batch.append(tup)
            if len(batch) >= BATCH_SYNC:
                res = engine.commit(batch)
                total_bytes_base += int(res["bytes"])
                batch = []
    # turnos novos: exatamente os 100 turnos com ids N..N+99
    new_batch = [t for t in all_turns if t[0] >= N]
    delta = engine.commit(new_batch)
    delta_bytes = int(delta["bytes"])
    bytes_per_turn = delta_bytes / max(len(new_batch), 1)
    head_after_delta = engine.head_hash
    zero = engine.commit_empty()
    full_bytes = full_snapshot_bytes(all_turns)
    full_per_turn = full_bytes / n_total
    out = {
        "N": int(N),
        "seed": int(seed),
        "n_new_turns": int(len(new_batch)),
        "delta_bytes": int(delta_bytes),
        "bytes_per_turn_delta": float(bytes_per_turn),
        "zero_delta_bytes": int(zero["bytes"]),
        "zero_delta_payload_empty": bool(zero["payload_empty"]),
        "zero_delta_hash_unchanged": bool(zero["hash_unchanged"]),
        "head_after_delta": head_after_delta,
        "full_snapshot_bytes": int(full_bytes),
        "full_bytes_per_turn": float(full_per_turn),
        "base_bytes_total": int(total_bytes_base),
        "base_bytes_per_turn": float(total_bytes_base / max(N, 1)),
        "ratio_full_over_delta": float(full_bytes / max(delta_bytes, 1)),
    }
    return out


# ---------------------------------------------------------------------------
# Agregacao multi-seed e criterios
# ---------------------------------------------------------------------------


def _ms(vals: List[float]) -> Dict[str, Optional[float]]:
    vals = [float(v) for v in vals if v is not None and math.isfinite(float(v))]
    if not vals:
        return {"mean": None, "std": None, "min": None, "max": None, "n": 0}
    arr = np.asarray(vals, dtype=np.float64)
    return {
        "mean": float(np.mean(arr)),
        "std": float(np.std(arr, ddof=0)),
        "min": float(np.min(arr)),
        "max": float(np.max(arr)),
        "n": int(arr.size),
    }


def aggregate_results(
    raw_results: List[Dict[str, Any]],
    delta_results: List[Dict[str, Any]],
    scales: List[int],
    seeds: List[int],
) -> Dict[str, Any]:
    by_scale: Dict[str, Any] = {}
    for N in scales:
        comp_agg: Dict[str, Any] = {}
        for comp in COMPETITORS:
            subset = [r for r in raw_results if r["N"] == N and r["competitor"] == comp]
            if not subset:
                continue
            acc_cat = {}
            for cat in CATEGORIES:
                acc_cat[cat] = _ms([r["accuracy_by_category"][cat] for r in subset])
            comp_agg[comp] = {
                "n_seeds": len(subset),
                "overall_accuracy": _ms([r["overall_accuracy"] for r in subset]),
                "accuracy_by_category": acc_cat,
                "hallucination_rate_unanswerable": _ms(
                    [r["hallucination_rate_unanswerable"] for r in subset]
                ),
                "abstention_rate_unanswerable": _ms(
                    [r["abstention_rate_unanswerable"] for r in subset]
                ),
                "abstention_f1": _ms([r["abstention_f1"] for r in subset]),
                "ram_peak_mb": _ms([r["ram_peak_mb"] for r in subset]),
                "disk_compressed_mb": _ms(
                    [r["disk_compressed_mb"] for r in subset if r["disk_compressed_mb"] is not None]
                ),
                "latency_p50_ms": _ms([r["latency_p50_ms"] for r in subset]),
                "latency_p95_ms": _ms([r["latency_p95_ms"] for r in subset]),
                "latency_mean_ms": _ms([r["latency_mean_ms"] for r in subset]),
            }
            if comp == "Verbatim-Delta":
                ex = [r["extra"] for r in subset if r.get("extra")]
                if ex:
                    comp_agg[comp]["storage"] = {
                        "fidelity_min": float(min(e["storage_fidelity"] for e in ex)),
                        "all_sha_ok_all_seeds": bool(all(e["all_sha_ok"] for e in ex)),
                        "n_turns_verified_min": int(min(e["n_turns_verified"] for e in ex)),
                        "compressed_bytes": _ms([e["compressed_bytes"] for e in ex]),
                        "cache_max_observed_kb": _ms([e["cache_max_observed_kb"] for e in ex]),
                        "cache_limit_kb": float(ex[0]["cache_limit_kb"]),
                        "raw_bytes": _ms([e["raw_bytes"] for e in ex]),
                        "n_blocks": _ms([e["n_blocks"] for e in ex]),
                    }
        by_scale[str(N)] = comp_agg

    delta_agg: Dict[str, Any] = {}
    for N in scales:
        sub = [d for d in delta_results if d["N"] == N]
        if not sub:
            continue
        delta_agg[str(N)] = {
            "n_seeds": len(sub),
            "delta_bytes": _ms([d["delta_bytes"] for d in sub]),
            "bytes_per_turn_delta": _ms([d["bytes_per_turn_delta"] for d in sub]),
            "full_snapshot_bytes": _ms([d["full_snapshot_bytes"] for d in sub]),
            "full_bytes_per_turn": _ms([d["full_bytes_per_turn"] for d in sub]),
            "ratio_full_over_delta": _ms([d["ratio_full_over_delta"] for d in sub]),
            "zero_delta_bytes": _ms([d["zero_delta_bytes"] for d in sub]),
            "zero_delta_all_zero": bool(all(d["zero_delta_bytes"] == 0 for d in sub)),
            "zero_delta_hash_unchanged_all": bool(all(d["zero_delta_hash_unchanged"] for d in sub)),
        }
    return {"por_escala": by_scale, "delta_sync": delta_agg}


def compute_criteria(agg: Dict[str, Any], scales: List[int]) -> Dict[str, Any]:
    target = str(max(scales))
    s = agg["por_escala"].get(target, {})
    vd = s.get("Verbatim-Delta", {})
    naive = s.get("NaiveRAG-Top5", {})
    roll = s.get("RollingSummary", {})
    crit: Dict[str, Any] = {}

    def _mean(block: Dict[str, Any]) -> Optional[float]:
        v = block.get("mean") if isinstance(block, dict) else None
        return None if v is None else float(v)

    vd_overall = _mean(vd.get("overall_accuracy", {}))
    naive_overall = _mean(naive.get("overall_accuracy", {}))
    roll_overall = _mean(roll.get("overall_accuracy", {}))
    vd_state = _mean(vd.get("accuracy_by_category", {}).get("state_update", {}))
    vd_indirect = _mean(vd.get("accuracy_by_category", {}).get("indirect_causal", {}))
    storage = vd.get("storage", {})
    fidelity = storage.get("fidelity_min")
    all_sha = storage.get("all_sha_ok_all_seeds")
    gap_naive = (vd_overall - naive_overall) if (vd_overall is not None and naive_overall is not None) else None
    gap_roll = (vd_overall - roll_overall) if (vd_overall is not None and roll_overall is not None) else None
    m1 = {
        "N": int(target),
        "storage_fidelity": fidelity,
        "all_sha_ok_all_seeds": all_sha,
        "vat_overall_accuracy": vd_overall,
        "ver_bat_state_update": vd_state,
        "ver_bat_indirect_causal": vd_indirect,
        "naive_overall_accuracy": naive_overall,
        "rolling_overall_accuracy": roll_overall,
        "gap_vs_naiverag_pp": None if gap_naive is None else 100.0 * gap_naive,
        "gap_vs_rollingsummary_pp": None if gap_roll is None else 100.0 * gap_roll,
        "confirmado": bool(
            fidelity is not None and fidelity >= 1.0 - 1e-12
            and all_sha
            and vd_overall is not None and vd_overall >= 0.95 - 1e-12
            and vd_state is not None and vd_state >= 0.90 - 1e-12
            and vd_indirect is not None and vd_indirect >= 0.90 - 1e-12
            and gap_naive is not None and gap_naive >= 0.30 - 1e-12
            and gap_roll is not None and gap_roll >= 0.30 - 1e-12
        ),
    }
    hall = _mean(vd.get("hallucination_rate_unanswerable", {}))
    abst = _mean(vd.get("abstention_rate_unanswerable", {}))
    m2 = {
        "N": int(target),
        "hallucination_rate_unanswerable": hall,
        "abstention_rate_unanswerable": abst,
        "abstention_f1": _mean(vd.get("abstention_f1", {})),
        "confirmado": bool(
            hall is not None and hall <= 0.02 + 1e-12
            and abst is not None and abst >= 0.98 - 1e-12
        ),
    }
    ram = _mean(vd.get("ram_peak_mb", {}))
    disk = _mean(vd.get("disk_compressed_mb", {}))
    lat50 = _mean(vd.get("latency_p50_ms", {}))
    lat95 = _mean(vd.get("latency_p95_ms", {}))
    delta = agg["delta_sync"].get(target, {})
    zero_ok = bool(delta.get("zero_delta_all_zero")) and bool(delta.get("zero_delta_hash_unchanged_all"))
    m3 = {
        "N": int(target),
        "ram_peak_mb": ram,
        "disk_compressed_mb": disk,
        "latency_p50_ms": lat50,
        "latency_p95_ms": lat95,
        "zero_delta_all_zero": zero_ok,
        "confirmado": bool(
            ram is not None and ram < 50.0
            and disk is not None and disk < 5.0
            and lat50 is not None and lat50 < 15.0
            and zero_ok
        ),
    }
    crit["M1"] = m1
    crit["M2"] = m2
    crit["M3"] = m3
    return crit
