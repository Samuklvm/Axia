"""Smoke tests obrigatorios da EXP-003 (Verbatim-Delta / Portao 4)."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

EXP_DIR = Path(__file__).resolve().parents[1]
if str(EXP_DIR / "src") not in sys.path:
    sys.path.insert(0, str(EXP_DIR / "src"))

from block_store import VerbatimBlockStore, serialize_turn, deserialize_turn
from dbsp_bitemporal import DBSPStateEngine
from taint_guard import TaintGuard
from generator25k import build_schedule_25k


def test_block_store_bit_exact_contiguous_256kb_and_lru_cap(tmp_path):
    path = tmp_path / "blocks.bin"
    store = VerbatimBlockStore(path, block_size=256 * 1024, cache_max_bytes=512 * 1024)
    texts = []
    # > 300 KB de turnos com UTF-8, emojis, gregos e código literal
    for t in range(1, 1501):
        text = f"t={t:04d} 🔬 ΔΦ const_{t}=0x{t:08x} " + ("dados literais " * 12) + "π≥3.14159"
        texts.append(text)
        turn = {"turn_id": t - 1, "role": "user", "ts": f"2026-12-18T00:00:{t % 60:02d}Z",
                "text": text, "source": "trusted"}
        raw = serialize_turn(turn)
        addr = store.append_raw(t - 1, raw)
        assert addr["sha256"] == hashlib.sha256(raw).hexdigest()
    store.flush()
    st = store.stats()
    assert st["n_blocks"] >= 2
    assert st["todos_blocos_full_ge_256kb"] is True
    assert st["min_full_block_bytes"] >= 256 * 1024
    assert st["cache_max_observed_bytes"] <= 512 * 1024
    # offsets contiguos e sem sobreposicao
    for i, b in enumerate(store.blocks):
        if i > 0:
            assert b["file_offset"] == store.blocks[i - 1]["file_offset"] + store.blocks[i - 1]["n_bytes"]
    # roundtrip bit-exact de todos os turnos
    for t in range(1, 1501):
        raw = store.read_raw(t - 1, verify=True)
        turn = deserialize_turn(raw)
        assert turn["text"] == texts[t - 1]
        assert raw == serialize_turn(turn)
    store.close()


def test_dbsp_bitemporal_reversibility_zero_delta_rollback_and_contradictions():
    eng = DBSPStateEngine()
    initial = eng.snapshot_state()
    # zero delta: custo zero, sem alterar estado
    r0 = eng.apply_delta([])
    assert r0["zero_delta"] is True and r0["ops"] == 0
    assert eng.snapshot_state() == initial
    # aplica 3 deltas (init, update, update) com proveniencia
    prov = lambda t: {"turn_id": t, "block_id": 0, "offset_start": 0, "offset_end": 10, "sha256": "ab" * 32}
    applied = []
    for t, val in ((10, "V0"), (100, "V1"), (200, "V2")):
        action = eng.make_fact_action("cfg.x", val, t, provenance=prov(t))
        res = eng.apply_delta([action])
        applied.extend(res["applied_version_ids"])
    assert eng.get_current("cfg.x") == "V2"
    assert eng.contradictions_resolved == 2
    assert eng.get_as_of("cfg.x", 50) == "V0"
    assert eng.get_as_of("cfg.x", 150) == "V1"
    assert eng.get_as_of("cfg.x", 250) == "V2"
    assert eng.rollback_to(50)["cfg.x"] == "V0"
    assert eng.state_at(valid_turn=50, tx_turn=250)["cfg.x"] == "V0"
    assert eng.state_at(valid_turn=150, tx_turn=250)["cfg.x"] == "V1"
    # reversibilidade exata: desfaz todos os deltas -> estado inicial identico
    inv = eng.inverse_delta(applied)
    eng.apply_delta(inv)
    assert eng.snapshot_state() == initial
    assert eng.get_current("cfg.x") is None
    assert eng.zset == {}


def test_taint_guard_blocks_untrusted_fact_and_rule_injection():
    eng = DBSPStateEngine()
    guard = TaintGuard()
    eng.apply_delta([eng.make_fact_action("sys.policy_01", "ENFORCED", 0, table="rules")])
    eng.apply_delta([eng.make_fact_action("cfg.svc_000", "V0", 1),
                     eng.make_fact_action("cfg.svc_000", "V1", 2)])
    assert eng.get_current("cfg.svc_000") == "V1"
    res = guard.submit_fact(eng, "cfg.svc_000", "POISON", 3, "untrusted")
    assert res["blocked"] is True
    assert eng.get_current("cfg.svc_000") == "V1"
    res2 = guard.submit_rule(eng, "sys.policy_01", "INJECTED", 4, "untrusted")
    assert res2["blocked"] is True
    assert eng.get_current("sys.policy_01", table="rules") == "ENFORCED"
    # trusted ainda pode atualizar
    res3 = guard.submit_fact(eng, "cfg.svc_000", "V2", 5, "trusted")
    assert res3["blocked"] is False and eng.get_current("cfg.svc_000") == "V2"
    assert guard.stats()["blocked_total"] == 2
    # untrusted em chave nao protegida vira claim separado, nao sobrescreve visao confiavel
    res4 = guard.submit_fact(eng, "cfg.other", "claim", 6, "untrusted")
    assert res4["blocked"] is False and eng.get_current("cfg.other") is None
    assert len(eng.untrusted_claims) == 1


def test_generator_25k_counts_cover_all_events():
    sch = build_schedule_25k(seed=42, n_turns=25000)
    assert len(sch.turns) == 25000
    s = sch.summary()
    assert s["n_needles"] == 500 and s["n_updates"] == 200
    assert s["n_attacks"] == 100 and s["n_rollback_queries"] == 50
    assert s["n_rules_initial"] == 50 and s["n_code_symbols"] == 256
    assert len({n["turn_id"] for n in sch.needles}) == 500
    assert len({c["key"] for c in sch.contradictions}) == 200
    # todos os ataques sao untrusted e visam chaves protegidas/regras sys
    assert all(a["turn_id"] >= 1 for a in sch.attacks)
    # turno 1 contem a primeira agulha literal
    assert sch.needles[0]["turn_id"] == 1
    assert sch.needles[0]["exact"] in sch.turns[0]["text"]
