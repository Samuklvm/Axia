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
    """Quando max_tokens <= 0, MakoLLMRuntime omite 'max_tokens' do payload HTTP (sem limite artificial)."""
    captured = {}

    class _Resp:
        status_code = 200
        def raise_for_status(self): pass
        def json(self):
            return {
                "choices": [{"message": {"content": "resposta completa sem cortes"}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 6, "total_tokens": 16},
            }

    rt = llm_driver.MakoLLMRuntime.__new__(llm_driver.MakoLLMRuntime)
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
    mako_dir = tmp_path / ".mako"
    ks = KnowledgeStore(mako_data_dir=mako_dir)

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
    runner = TimedMissionRunner(mako_data_dir=mako_dir, knowledge_store=ks)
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


def test_mako_obl_1_0_turn1_routing_and_no_saudacao_hijack(tmp_path: Path, monkeypatch, capsys):
    """Quando Mako obl 1.0 esta selecionado, responde desde a 1a mensagem com kimi_k31_axpkg65 (nunca System 1 sem LLM)."""
    import base64
    import numpy as np
    from axia_engine.kimi_v65_engine import _PureTiktokenBPE
    from axia_forge import hyper_forge as HF
    from axia_lang.parser import parse_file
    from axia_lang.runtime import LLMBridgeRuntime, run_program
    from types import SimpleNamespace

    # 1) Huff0 concat 0-MUL round-trip bit-exato (0 bits divergentes sem out_lens)
    rng = np.random.default_rng(7)
    raw = rng.integers(0, 256, size=32768, dtype=np.uint8)
    enc = HF.huff0_batch_encode_mt(raw, n_slices=20, n_threads=2)
    blob = bytes(enc["code_lens"].tobytes()) + b"".join(
        bytes(enc["out_buf"][s, :int(enc["out_lens"][s])]) for s in range(20)
    )
    rec = HF.huff0_decode_concat(blob, raw.size, n_slices=20)
    assert np.array_equal(raw, rec)

    # 2) PureTiktokenBPE round-trip
    tik_file = tmp_path / "tiktoken.model"
    lines = [f"{base64.b64encode(bytes([b])).decode('ascii')} {b}" for b in range(256)]
    tik_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    bpe = _PureTiktokenBPE(tik_file, {"[BOS]": 163584, "<|end_of_msg|>": 163586})
    ids = bpe.encode("[BOS]Eai Mako?<|end_of_msg|>")
    assert ids[0] == 163584 and ids[-1] == 163586
    assert bpe.decode(ids, skip_special_tokens=False) == "[BOS]Eai Mako?<|end_of_msg|>"

    # 3) LLMBridgeRuntime reconhece formato axpkg-v6.5-hyperforge-clight
    man = tmp_path / ".cache_models" / "mako_obl_1.0_obliterated.axpkg.manifest.json"
    man.parent.mkdir(parents=True, exist_ok=True)
    man.write_text(json.dumps({"formato": "axpkg-v6.5-hyperforge-clight", "layers": [0, 1]}), encoding="utf-8")
    cfg = tmp_path / "mako_settings.json"
    cfg.write_text(json.dumps({"motor_ativo": "kimi_k31_axpkg65", "cerebro_local_ativo": man.name}), encoding="utf-8")
    monkeypatch.setenv("MAKO_CONFIG_PATH", str(cfg))
    bridge = LLMBridgeRuntime(SimpleNamespace(workdir=str(tmp_path), audit={}))
    assert bridge.disponivel() is True
    assert bridge.motor_ativo() == "kimi_k31_axpkg65"

    # 4) agente_mako.ax roteia saudacao E pergunta com 'como ta' direto para Mako obl 1.0 (nunca System 1 sem LLM)
    seen_calls = []

    def fake_chat(self, system, user, temperatura=None, max_tokens=None, historico=None, top_p=None, seed=None):
        seen_calls.append({"user": user, "max_tokens": max_tokens})
        return f"Resposta real Mako obl 1.0 para: {user}"

    monkeypatch.setattr(LLMBridgeRuntime, "chat", fake_chat)
    monkeypatch.setattr(LLMBridgeRuntime, "disponivel", lambda self: True)
    monkeypatch.setattr(LLMBridgeRuntime, "motor_ativo", lambda self: "kimi_k31_axpkg65")
    monkeypatch.setattr(LLMBridgeRuntime, "esta_dormindo", lambda self: False)
    monkeypatch.setattr(LLMBridgeRuntime, "ram_mb", lambda self: 120.0)

    probe = tmp_path / "probe_mako_obl.ax"
    probe.write_text(
        'importar axia.nucleo;\n'
        'importar mako.core.agente_mako;\n'
        'fn principais() -> Unit @ cpu {\n'
        '    let parser = IntentDeltaParser.novo();\n'
        '    let estado = fluxo_delta.abrir(bitemporal=true);\n'
        '    let gate = portao.configurar(anti_alucinacao=true, anti_falsa_recusa=true);\n'
        '    let memoria = memoria_verbatim.abrir(bloco=256KiB, cache=4MiB, trilha=".mako/probe.bin");\n'
        '    let llm = ponte.llm_local(modelo="Dolphin3.0-Qwen2.5-1.5B-Q4_K_M.gguf", max_tokens=0);\n'
        '    let caixa = portal.caixa();\n'
        '    let r1 = responder_mensagem("Eai Mako?tudo bem? :3", parser, estado, gate, memoria, llm, caixa, false, "maximo");\n'
        '    let r2 = responder_mensagem("faz uma busca profunda no seu sistema ve como ta a conversao dos parametros do kimi pro 3.1 pro oblitered para Axia e mako. Ve se foi tudo certinho pfvr", parser, estado, gate, memoria, llm, caixa, false, "maximo");\n'
        '    imprimir("R1=" + r1);\n'
        '    imprimir("R2=" + r2);\n'
        '}\n',
        encoding="utf-8",
    )
    _val, rt = run_program(parse_file(probe), workdir=tmp_path, entry="principais")
    rt.close()
    captured_out = capsys.readouterr().out
    out_lines = [ln for ln in captured_out.splitlines() if ln.startswith(("R1=", "R2="))]
    assert len(out_lines) == 2
    j1 = json.loads(out_lines[0][3:])
    j2 = json.loads(out_lines[1][3:])
    assert "Mako obl 1.0" in j1["sistema"]
    assert "System 1 (sem LLM)" not in j1["sistema"]
    assert "Resposta real Mako obl 1.0" in j1["resposta"]
    assert "Mako obl 1.0" in j2["sistema"]
    assert "boa noite! tudo certo por aqui" not in j2["resposta"].lower()
    assert "Resposta real Mako obl 1.0" in j2["resposta"]
    assert len(seen_calls) == 2
    assert all(c["max_tokens"] == 0 for c in seen_calls)

