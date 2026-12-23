"""Testes do monitor desktop de precisão (Adendo v0.6.6) — sem abrir janela."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "forge_monitor_ui.py"


def _load():
    spec = importlib.util.spec_from_file_location("forge_monitor_ui", str(SCRIPT))
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def _progress(tmp_path: Path, **over):
    d = {
        "status": "RUNNING", "pid": 999999, "model": "OBLITERATUS/Kimi-K3.1-Pro-OBLITERATED",
        "profile": "72gib", "storage_mode": "split", "started_utc": "2026-12-21T03:00:00+00:00",
        "updated_utc": "2026-12-21T03:01:00+00:00", "overall_pct": 42.37, "layers_done": 39,
        "total_layers": 93, "current_layer": 40, "current_stage": "COMPRESS",
        "stage_detail": "Camada 40/93 · SC-SLBF Passagem 2 · especialista 412/896", "sub_pct": 61.25,
        "download_speed_mb_s": 0.0, "shard_current": 0, "shard_total": 0,
        "expert_current": 412, "expert_total": 896, "ram_rss_gib": 1.25, "ram_peak_gib": 2.75,
        "temp_ssd_gb": 31.2, "temp_cap_gb": 48.0, "hot_gib": 11.4, "cold_gib": 2.6,
        "elapsed_s": 3725, "eta_s": 5400, "last_error": "",
    }
    d.update(over)
    p = tmp_path / "forge_progress.json"
    p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    return p


def test_monitor_helpers_e_smoke_test_headless(tmp_path):
    mod = _load()
    _progress(tmp_path)
    assert mod.ler_progresso(tmp_path)["overall_pct"] == 42.37
    assert mod.formatar_tempo(3725) == "01:02:05" and mod.formatar_tempo(None) == "--:--:--"
    (tmp_path / "forge_kimi_obliterated.log").write_text("linha1\nlinha2\n", encoding="utf-8")
    assert mod.ler_ultimas_linhas(tmp_path / "forge_kimi_obliterated.log", 1) == ["linha2"]
    # escrita concorrente/JSON parcial não derruba o leitor
    (tmp_path / "forge_progress.json").write_text("{incompleto", encoding="utf-8")
    d = mod.ler_progresso(tmp_path)
    assert "_erro" in d
    _progress(tmp_path, status="COMPLETED", overall_pct=100.0, blake3_status="OK",
              manifest_blake3="a" * 64, eta_s=0.0)
    rc = mod.smoke_test(tmp_path)
    assert rc == 0
    # CLI --smoke-test em subprocesso (não abre tkinter)
    p = subprocess.run([sys.executable, str(SCRIPT), "--temp-dir", str(tmp_path), "--smoke-test"],
                       cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=30)
    assert p.returncode == 0, p.stderr
    out = json.loads(p.stdout)
    assert out["ok"] is True and out["smoke_test"] is True and out["status"] == "COMPLETED"
    assert out["overall_pct"] == 100.0 and out["elapsed"] == "01:02:05"
    # pasta sem progresso -> rc=2 honesto
    empty = tmp_path / "vazio"; empty.mkdir()
    p2 = subprocess.run([sys.executable, str(SCRIPT), "--temp-dir", str(empty), "--smoke-test"],
                        cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=30)
    assert p2.returncode == 2 and json.loads(p2.stdout)["ok"] is False
