"""Testes de validação científica do EXP-039 (v0.7.1)."""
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
    spec = importlib.util.spec_from_file_location("run_exp039_mod", EXP_DIR / "src" / "run_exp039.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_exp039_gates_g1_g2_g3_em_tmp(tmp_path):
    mod = _load_runner()
    res = mod.run_exp039(tmp_path / "run_tmp")
    assert res["ok"] is True and res["summary"]["gates_ok"] == "3/3"
    assert res["summary"]["g1_phases_count"] == 4 and res["summary"]["g1_auto_closed_anti_zombie"] is True
    assert res["summary"]["g2_pragmatic_accepted"] == 2 and res["summary"]["g2_slop_gimmicks_rejected"] == 3
    assert res["summary"]["g3_code_gate_ok"] is True and res["summary"]["g3_eyes_gate_ok"] is True
    assert res["summary"]["g3_js_errors"] == 0 and res["summary"]["g3_http_errors"] == 0
    assert res["summary"]["g3_screenshot_captured"] is True and res["summary"]["g3_chronoboot_rollback_ok"] is True


def test_exp039_resultado_oficial_run01():
    run01 = EXP_DIR / "resultados" / "run_01"
    for fn in (
        "resultado_exp039_run_01.json",
        "resumo_exp039_run_01.csv",
        "exp039_mako_lab_self_upgrade_v071.png",
        "conclusao.md",
    ):
        p = run01 / fn
        assert p.exists() and p.stat().st_size > 50, fn
    data = json.loads((run01 / "resultado_exp039_run_01.json").read_text(encoding="utf-8"))
    s = data["summary"]
    assert data["ok"] is True and s["all_gates_ok"] is True and s["gates_ok"] == "3/3"
    assert s["g1_auto_closed_anti_zombie"] is True and s["g2_slop_gimmicks_rejected"] == 3
    assert s["g3_eyes_gate_ok"] is True and s["g3_chronoboot_rollback_ok"] is True
