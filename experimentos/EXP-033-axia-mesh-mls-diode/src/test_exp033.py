"""Testes offline do EXP-033 — Axia-Mesh MLS-Diode (transporte real AEAD anti-PromptEcho)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SRC_DIR = Path(__file__).resolve().parent
for p in (str(ROOT), str(SRC_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import run_exp033 as R  # noqa: E402


def test_exp033_artefatos_run01_gates():
    out = R.OUT01
    d = json.loads((out / "resultado_exp033_run_01.json").read_text(encoding="utf-8"))
    s = d["summary"]
    assert d["ok"] is True and s["all_gates_ok"] is True
    assert s["handshake_ok"] is True and s["fingerprint_ok"] is True
    assert s["mensagens_enviadas"] == 50 and s["mensagens_eco_exato"] == 50
    assert s["tamanhos_msg_min_bytes"] == 1 and s["tamanhos_msg_max_bytes"] == 4096
    assert s["replay_rejeicao_pct"] == 100.0 and s["adulteracao_rejeicao_pct"] == 100.0
    assert s["rejeicao_total_pct"] == 100.0 and s["sessao_integra_pos_ataques"] is True
    assert s["tamanho_frame_unico"] == [256] and s["variancia_tamanho"] == 0.0
    assert s["mi_prompt_echo_bits"] == 0.0 and s["bits_vazamento_tamanho"] == 0.0
    assert s["epochs_rotacionadas"] >= 2 and s["epoch_sincronizado"] is True
    assert s["delegacao_untrusted_ok"] is True
    lat = d["latencia"]
    assert lat["n"] == 50 and 0.0 < lat["p50_ms"] <= lat["p95_ms"]
    assert d["auditoria_trafego"]["tamanho_constante_256b"] is True
    assert d["auditoria_trafego"]["chaff_tx"] > 0
    for fn in ("resumo_exp033_run_01.csv", "exp033_axia_mesh_mls_diode.png", "conclusao.md"):
        assert (out / fn).exists() and (out / fn).stat().st_size > 50
    assert (R.EXP_DIR / "conclusao.md").exists()


def test_exp033_execucao_reduzida_em_tmp(tmp_path):
    res = R.run_exp033(out_dir=str(tmp_path / "run_tmp"), n_messages=10, cadence_ms=2.0, verbose=False)
    s = res["summary"]
    assert res["ok"] is True and s["all_gates_ok"] is True
    assert s["mensagens_eco_exato"] == 10 and s["rejeicao_total_pct"] == 100.0
    assert s["tamanho_frame_unico"] == [256] and s["mi_prompt_echo_bits"] == 0.0
    assert (tmp_path / "run_tmp" / "resultado_exp033_run_01.json").exists()
    assert (tmp_path / "run_tmp" / "conclusao.md").exists()
