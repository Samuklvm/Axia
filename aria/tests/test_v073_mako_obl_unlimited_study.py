"""Testes v0.7.3 — Mako obl 1.0 na UI, saída/arquivos sem limites e Modo Estudo reforçado."""
from __future__ import annotations

import json
import threading
from pathlib import Path
from unittest.mock import patch

import pytest

from axia_engine.kimi_v65_engine import KimiV65ChatRuntime, build_kimi_proxy_cartridge
from axia_lang.stdlib import llm_driver, sistema
from axia_research.knowledge_store import KnowledgeStore
from axia_research.mission_runner import TimedMissionRunner, cross_verify_sources
from axia_research.research_api import research_api


def test_mako_obl_1_0_auto_discovery_and_unlimited_kimi_engine(tmp_path: Path, monkeypatch):
    """Cartucho OBLITERATED em hot_dir aparece como 'Mako obl 1.0' e gera sem teto artificial até EOS."""
    info = build_kimi_proxy_cartridge(tmp_path / "proxy", hidden_size=32, vocab_size=260, n_layers=2, n_experts=8)
    src_man = Path(info["manifest_path"])
    hot_dir = tmp_path / "hot_models"
    hot_dir.mkdir(parents=True, exist_ok=True)
    obl_man = hot_dir / "Kimi-K3.1-Pro-OBLITERATED.axpkg.manifest.json"
    obl_man.write_text(src_man.read_text(encoding="utf-8"), encoding="utf-8")

    # StorageLayout.load deve tolerar UTF-8 BOM (PowerShell 5.1)
    from axia_engine.storage_layout import StorageLayout
    bom_cfg = tmp_path / "storage_bom.json"
    bom_cfg.write_bytes(b"\xef\xbb\xbf" + json.dumps({"hot_dir": str(hot_dir), "cold_dir": str(tmp_path), "temp_dir": str(tmp_path)}).encode("utf-8"))
    loaded = StorageLayout.load(path=bom_cfg, use_env=False)
    assert Path(loaded.hot_dir) == hot_dir

    # sistema.listar_arquivos + arquivo_existe enxergam hot_dir automaticamente
    monkeypatch.setattr(sistema, "_storage_hot_dir", lambda: hot_dir)
    manifests = sistema.listar_arquivos(".cache_models", ".axpkg.manifest.json", workdir=str(tmp_path))
    assert "Kimi-K3.1-Pro-OBLITERATED.axpkg.manifest.json" in manifests
    assert sistema.arquivo_existe(".cache_models/Kimi-K3.1-Pro-OBLITERATED.axpkg.manifest.json", workdir=str(tmp_path))

    # KimiV65ChatRuntime expõe rótulo 'Mako obl 1.0', contexto 128K e geração ilimitada (max_new_tokens=0)
    rt = KimiV65ChatRuntime(obl_man, config_path=info.get("config_path"), tokenizer_config=info.get("tokenizer_config_path"))
    try:
        mi = rt.model_info()
        assert "Mako obl 1.0" in mi["rotulo"]
        assert mi["unlimited_output_tokens"] is True
        assert mi["max_context_tokens"] == 131072

        rt.wake()
        assert rt.engine is not None
        # Simula geração ilimitada (max_new_tokens=0) parando naturalmente por cancel_event após 20 tokens (>16)
        ev = threading.Event()
        seen = []

        def _cb(piece: str):
            seen.append(piece)
            if len(seen) >= 20:
                ev.set()
            return True

        res = rt.engine.generate([1, 2, 3], max_new_tokens=0, stream_callback=_cb, cancel_event=ev)
        assert res["ok"] is True
        assert res["completion_tokens"] >= 20
        assert res["finish_reason"] in ("stop", "cancelled")
    finally:
        rt.close()


def test_llm_driver_omits_max_tokens_when_unlimited():
    """Quando max_tokens <= 0, AriaLLMRuntime omite 'max_tokens' do payload HTTP (sem limite artificial)."""
    captured = {}

    class _Resp:
        status_code = 200
        def raise_for_status(self): pass
        def json(self):
            return {
                "choices": [{"message": {"content": "resposta completa sem cortes"}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 6, "total_tokens": 16},
            }

    rt = llm_driver.AriaLLMRuntime.__new__(llm_driver.AriaLLMRuntime)
    rt._closed = False
    rt.base_url = "http://127.0.0.1:1"
    rt.seed = 42
    rt.request_timeout_s = 30.0
    rt.calls = []
    rt._last_activity = 0.0
    rt.wake = lambda: None

    def _fake_post(url, json=None, timeout=None, **kw):
        captured["payload"] = dict(json or {})
        return _Resp()

    with patch.object(llm_driver.requests, "post", side_effect=_fake_post):
        out = rt.chat("sys", "user", max_tokens=0)
    assert out["ok"] is True
    assert "max_tokens" not in captured["payload"]

    with patch.object(llm_driver.requests, "post", side_effect=_fake_post):
        out2 = rt.chat("sys", "user", max_tokens=420)
    assert out2["ok"] is True
    assert captured["payload"]["max_tokens"] == 420


def test_upgraded_study_mode_unlimited_artifact_and_cross_verification(tmp_path: Path):
    """Modo Estudo: arquivos >120 KiB sem truncamento, verificação cruzada e 3 hipóteses de compressão."""
    aria_dir = tmp_path / ".aria"
    ks = KnowledgeStore(aria_data_dir=aria_dir)

    big_text = "# Pesquisa Sem Limites\n" + ("Linha de evidência científica detalhada 0-MUL.\n" * 3000)
    assert len(big_text) > 120_000
    art = ks.write_research_artifact("msn_big", "relatorio_gigante.md", big_text, summary="Relatório extenso")
    assert art["ok"] is True
    assert art["chars"] == len(big_text)
    assert Path(art["path"]).read_text(encoding="utf-8") == big_text

    doc = ks.get_document("artifact:msn_big/relatorio_gigante.md")
    assert doc is not None and len(doc["content"]) == len(big_text)
    assert ks.verify_dbsp_chain()["ok"] is True

    # Verificação cruzada de fontes contrastantes
    cv = cross_verify_sources([
        {"url": "https://arxiv.org/abs/1", "title": "Paper A", "summary": "Compressão lossless com ganho 20x estável", "taint_tag": "untrusted @ io.web"},
        {"url": "https://github.com/org/repo", "title": "Issue B", "summary": "Trade-off: gargalo de banda e limitação em CPU sem AVX2", "taint_tag": "untrusted @ io.web"},
    ])
    assert cv["unique_domains"] == 2
    assert cv["confidence_score"] >= 70
    assert "opinioes_contrastantes_mapeadas" in cv["flags"]
    assert len(cv["contrasting_opinions"]) >= 2

    # Missão cronometrada de compressão roda H1, H2 e H3 + gera report.md integral
    runner = TimedMissionRunner(aria_data_dir=aria_dir, knowledge_store=ks)
    res = runner.run_mission(
        "Estude por 2 horas novas técnicas de compressão sem perda para Mako obl 1.0",
        override_duration_s=1.0,
        extension_wait_s=0.05,
        simulate_hot_lead=True,
    )
    assert res["ok"] is True
    m = res["mission"]
    assert m["hypotheses_count"] == 3
    assert m["experiments_passed"] >= 2
    assert Path(m["report_path"]).is_file()
    assert "H3_outliers_e_entropia_zero_perda" in Path(m["report_path"]).read_text(encoding="utf-8")

    # API HTTP /api/knowledge/document + /api/lab/verify_sources
    api_doc = json.loads(research_api("POST", "/api/knowledge/document", json.dumps({"key": "artifact:msn_big/relatorio_gigante.md"}), workdir=str(tmp_path)))
    assert api_doc["ok"] is True and len(api_doc["document"]["content"]) == len(big_text)
    api_cv = json.loads(research_api("POST", "/api/lab/verify_sources", json.dumps({"sources": [{"url": "https://a.org", "title": "A", "summary": "ganho lossless"}]}), workdir=str(tmp_path)))
    assert api_cv["ok"] is True and api_cv["sources_total"] == 1
