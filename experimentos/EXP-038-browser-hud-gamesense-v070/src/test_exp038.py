"""Testes de validação científica do EXP-038 (v0.7.0)."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

EXP_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = EXP_DIR.parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _load_runner():
    spec = importlib.util.spec_from_file_location("run_exp038_mod", EXP_DIR / "src" / "run_exp038.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_exp038_gates_g1_g2_g3_em_tmp(tmp_path):
    mod = _load_runner()
    res = mod.run_exp038(tmp_path / "run_tmp")
    assert res["ok"] is True and res["summary"]["gates_ok"] == "3/3"
    assert res["summary"]["g1_max_observed_tabs"] <= 2
    assert res["summary"]["g1_gpu_disabled"] is True
    assert res["summary"]["g1_personal_profile_touched"] is False
    assert res["summary"]["g1_bring_to_front_calls"] == 0
    assert res["summary"]["g2_ws_max_latency_ms"] < 250.0
    assert res["summary"]["g2_rss_modo_jogo_mb"] < 350.0
    assert res["summary"]["g2_cooperative_pause_ok"] is True
    assert res["summary"]["g2_auto_resume_ok"] is True
    assert res["summary"]["g3_dbsp_chain_ok"] is True
    assert res["summary"]["g3_dynamic_rule_blocked_slop"] is True


def test_exp038_resultado_oficial_run01():
    run01 = EXP_DIR / "resultados" / "run_01"
    for fn in (
        "resultado_exp038_run_01.json",
        "resumo_exp038_run_01.csv",
        "exp038_browser_hud_gamesense_v070.png",
        "conclusao.md",
    ):
        p = run01 / fn
        assert p.exists() and p.stat().st_size > 50, fn
    data = json.loads((run01 / "resultado_exp038_run_01.json").read_text(encoding="utf-8"))
    s = data["summary"]
    assert data["ok"] is True and s["all_gates_ok"] is True and s["gates_ok"] == "3/3"
    assert s["g1_max_observed_tabs"] <= 2 and s["g1_gpu_disabled"] is True
    assert s["g2_ws_max_latency_ms"] < 250.0 and s["g2_rss_modo_jogo_mb"] < 350.0
    assert s["g3_dbsp_chain_ok"] is True and s["g3_dynamic_rule_blocked_slop"] is True
