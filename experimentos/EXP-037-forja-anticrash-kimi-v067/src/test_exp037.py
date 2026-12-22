"""Teste automatizado do EXP-037 (v0.6.7 — Forja Anti-Crash & Ponte Híbrida Kimi)."""
from __future__ import annotations

import json
from pathlib import Path

from run_exp037 import EXP_DIR, JSON_NAME, OUT01, run_exp037


def test_exp037_gates_g1_g2_g3_em_tmp(tmp_path):
    res = run_exp037(out_dir=tmp_path, write_outputs=True)
    assert res["ok"] is True
    assert res["summary"]["gates_ok"] == "3/3"
    assert res["G1_forja_anticrash_896_moe"]["ok"] is True
    assert res["G1_forja_anticrash_896_moe"]["mmap_used"] is False
    assert res["G1_forja_anticrash_896_moe"]["threads_limit"] <= 4
    assert res["G1_forja_anticrash_896_moe"]["l1_moe_experts"] == 896
    assert res["G2_kimi_v65_hybrid_engine"]["ok"] is True
    assert res["G2_kimi_v65_hybrid_engine"]["rss_limite_200mib_ok"] is True
    assert res["G3_studio_selector_e_integridade"]["ok"] is True
    assert (tmp_path / JSON_NAME).exists()


def test_exp037_resultado_oficial_run01():
    p = OUT01 / JSON_NAME
    assert p.exists(), f"resultado oficial ausente: {p}"
    d = json.loads(p.read_text(encoding="utf-8"))
    assert d["ok"] is True and d["summary"]["gates_ok"] == "3/3"
    assert (EXP_DIR / "conclusao.md").stat().st_size > 100
