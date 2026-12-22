"""Testes unitários e de integração da Fase 1 (v0.6.7):
Forja Anti-Crash (seek/readinto sem mmap, Watchdog 75% RAM, FP16, <=4 threads)
+ Motor Híbrido Kimi-K3.1-Pro (.axpkg-v6.5 Split, KDA+DSA+MoE, <=200 MiB RSS).
"""
from __future__ import annotations

import json
import os
import struct
import subprocess
import sys
import threading
from pathlib import Path

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _write_st(path: Path, tensors: dict) -> Path:
    from axia_forge import surgical_tier0 as T0
    hdr = {"__metadata__": {"format": "pt"}}
    blobs = []
    off = 0
    for name, (arr, dt) in tensors.items():
        a = np.asarray(arr)
        if dt == "BF16":
            raw = T0.f32_to_bf16_bits(a.astype(np.float32)).tobytes()
        elif dt == "U8":
            raw = np.ascontiguousarray(a, dtype=np.uint8).tobytes()
        else:
            raw = np.ascontiguousarray(a, dtype="<f4").tobytes()
        hdr[name] = {"dtype": dt, "shape": list(a.shape), "data_offsets": [off, off + len(raw)]}
        blobs.append(raw)
        off += len(raw)
    hb = json.dumps(hdr, separators=(",", ":")).encode("utf-8")
    path.write_bytes(struct.pack("<Q", len(hb)) + hb + b"".join(blobs))
    return path


# ---------------------------------------------------------------------------
# 1) Leitor seek() + readinto() sem mmap gigante
# ---------------------------------------------------------------------------
def test_streaming_reader_readinto_buffer_reutilizavel_sem_mmap(tmp_path):
    from axia_forge import hf_stream as HFS

    rng = np.random.default_rng(67)
    w_big = rng.normal(0, 0.1, (512, 512)).astype(np.float32)  # 1 MiB F32
    w_small = rng.integers(0, 255, (16, 32), dtype=np.uint8)
    st = _write_st(tmp_path / "shard.safetensors", {
        "a.weight": (w_big, "F32"),
        "b.packed": (w_small, "U8"),
    })
    with HFS.StreamingSafetensorsReader(st, reusable_buffer_bytes=2 * 1024 * 1024) as rd:
        assert rd.mmap_used is False
        assert rd.stats()["buffer_allocated"] is False  # lazy allocation
        got_a = rd.read("a.weight")
        got_b = rd.read_uint8("b.packed")
        st_info = rd.stats()
        assert st_info["mmap_used"] is False
        assert st_info["buffer_allocated"] is True
        assert st_info["readinto_calls"] >= 2
        assert st_info["bytes_read_total"] == w_big.nbytes + w_small.nbytes
        assert np.allclose(got_a, w_big)
        assert np.array_equal(got_b, w_small)


# ---------------------------------------------------------------------------
# 2) Watchdog de RAM Global (<= 75% pausa + GC + retoma; timeout -> pausa cooperativa)
# ---------------------------------------------------------------------------
def test_ram_watchdog_pausa_gc_retoma_e_timeout_cooperativo():
    from axia_forge import ram_watchdog as RW

    # Cenário A: RAM sobe para 79%, faz GC e cai para 65% -> retoma normalmente
    seq = iter([62.0, 79.5, 76.0, 65.0])
    events = []
    wd = RW.SystemRAMWatchdog(
        max_ram_pct=75.0, resume_ram_pct=68.0, poll_interval_s=0.01, max_wait_s=2.0,
        enabled=True, mem_percent_fn=lambda: next(seq, 65.0),
        sleep_fn=lambda _s: None, on_event=events.append,
    )
    r1 = wd.check("COMPRESS")
    assert r1["ok"] is True and r1["paused"] is False
    r2 = wd.check("COMPRESS", "expert 16/896")
    assert r2["ok"] is True and r2["paused"] is True and r2["ram_pct"] == 65.0
    st = wd.stats()
    assert st["pauses_triggered"] == 1 and st["gc_runs"] >= 2 and st["max_observed_pct"] == 79.5
    assert any(e["evento"] == "ram_watchdog_pause" for e in events)
    assert any(e["evento"] == "ram_watchdog_resume" for e in events)

    # Cenário B: RAM permanece >= 82% além de max_wait_s -> pausa cooperativa (nunca trava o Windows)
    wd2 = RW.SystemRAMWatchdog(
        max_ram_pct=75.0, resume_ram_pct=68.0, poll_interval_s=0.01, max_wait_s=0.03,
        abort_on_timeout=True, enabled=True, mem_percent_fn=lambda: 82.5,
    )
    with pytest.raises(RW.RAMWatchdogPauseRequested, match="75.0%"):
        wd2.check("COMPRESS")
    assert wd2.stats()["status"] == "RAM_HIGH_TIMEOUT"


# ---------------------------------------------------------------------------
# 3) Disciplina de threads <= 4, FP16 e Watchdog integrado na forja
# ---------------------------------------------------------------------------
def test_forja_threads_le_4_fp16_e_pausa_limpa_watchdog(tmp_path):
    from axia_forge import local_forge_k31 as LF
    from axia_forge import ram_watchdog as RW

    assert LF.MAX_THREADS <= 4
    plan = LF.montar_plano(hot_dir=str(tmp_path / "hot"), cold_dir=str(tmp_path / "cold"),
                           temp_dir=str(tmp_path / "tmp"))
    assert plan["max_threads"] <= 4 and plan["max_system_ram_pct"] == 75.0

    rng = np.random.default_rng(77)
    tensors = {
        "model.layers.0.self_attn.q_proj.weight": (rng.normal(0, 0.03, (64, 64)).astype(np.float32), "BF16"),
        "model.layers.0.input_layernorm.weight": (np.ones((64,), dtype=np.float32), "BF16"),
    }
    src = tmp_path / "src"; src.mkdir()
    st = _write_st(src / "model-00001-of-00001.safetensors", tensors)
    idx = src / "model.safetensors.index.json"
    idx.write_text(json.dumps({"metadata": {"total_size": st.stat().st_size},
                               "weight_map": {k: st.name for k in tensors}}), encoding="utf-8")

    # Watchdog sempre alto (85%) -> forja pausa limpo sem crash e sem corromper estado
    wd_high = RW.SystemRAMWatchdog(max_ram_pct=75.0, resume_ram_pct=68.0, poll_interval_s=0.01,
                                   max_wait_s=0.02, abort_on_timeout=True, enabled=True,
                                   mem_percent_fn=lambda: 85.0)
    res_p = LF.forjar_local_k31(
        str(idx), tmp_path / "out_p", profile="72gib", storage_mode="split", layers="0",
        hot_dir=str(tmp_path / "hot"), cold_dir=str(tmp_path / "cold"), temp_dir=str(tmp_path / "tmp_p"),
        schedule="", ablate="off", resume=False, threads=8, progress_enabled=True,
        ram_watchdog=wd_high,
    )
    assert res_p["ok"] is True and res_p["paused"] is True
    assert res_p["threads_limit"] <= 4
    assert os.environ.get("OMP_NUM_THREADS") == "4"
    assert "75.0%" in str(res_p.get("pause_reason") or "")

    # Agora com RAM saudável (60%) -> conclui sem mmap e com readinto_calls > 0
    wd_ok = RW.SystemRAMWatchdog(max_ram_pct=75.0, enabled=True, mem_percent_fn=lambda: 60.0)
    res_ok = LF.forjar_local_k31(
        str(idx), tmp_path / "out_ok", profile="72gib", storage_mode="split", layers="0",
        hot_dir=str(tmp_path / "hot"), cold_dir=str(tmp_path / "cold"), temp_dir=str(tmp_path / "tmp_ok"),
        schedule="", ablate="off", resume=False, threads=4, progress_enabled=True,
        ram_watchdog=wd_ok,
    )
    assert res_ok["ok"] is True and res_ok["paused"] is False
    li0 = res_ok["manifest"]["layers_info"][0]
    assert li0["mmap_used"] is False and li0["readinto_calls"] > 0
    assert res_ok["manifest"]["pipeline_version"] == "0.6.7"


# ---------------------------------------------------------------------------
# 4) Motor Híbrido Kimi-K3.1-Pro (.axpkg-v6.5 Split) + LLMBridgeRuntime + RSS <= 200 MiB
# ---------------------------------------------------------------------------
def test_kimi_v65_hybrid_engine_e2e_split_e_llm_bridge(tmp_path, monkeypatch):
    from axia_engine.kimi_v65_engine import (
        KimiTokenizerAdapter, KimiV65HybridEngine, build_kimi_proxy_cartridge,
    )
    from axia_lang.runtime import LLMBridgeRuntime

    built = build_kimi_proxy_cartridge(
        tmp_path / "kimi_proxy", hidden_size=64, vocab_size=260, n_layers=4, n_experts=32, top_k_experts=4,
    )
    assert built["ok"] is True and built["layers_done"] == [0, 1, 2, 3]
    man_path = Path(built["manifest_path"])
    assert man_path.exists() and Path(built["hot_path"]).exists() and Path(built["cold_path"]).exists()

    # Template oficial Kimi-K3.1-Pro
    tok = KimiTokenizerAdapter(tokenizer_config=Path(built["tokenizer_config_path"]), vocab_size=260)
    prompt = tok.format_chat_prompt("Você é a Aria.", "Olá Kimi!")
    assert "[BOS][start_header_id]system[end_header_id]" in prompt
    assert "<|end_of_msg|>[start_header_id]assistant[end_header_id]" in prompt

    # Forward híbrido completo: KDA paginado + Gated DSA 0-MUL + Block AttnRes + MoE Top-K
    eng = KimiV65HybridEngine(man_path, cache_budget_mib=16)
    try:
        streamed = []
        gen = eng.generate(
            eng.tokenizer.encode("Axia"), max_new_tokens=6, temperature=0.0, seed=42,
            stream_callback=lambda piece: (streamed.append(piece), True)[1],
        )
        assert gen["ok"] is True and gen["completion_tokens"] == 6
        assert gen["engine_stats"]["kda_steps"] > 0
        assert gen["engine_stats"]["dsa_steps"] > 0
        assert gen["engine_stats"]["gated_dsa_zero_mul"] is True
        assert gen["engine_stats"]["moe_layers_executed"] > 0
        assert gen["engine_stats"]["attnres_blocks_aggregated"] > 0
        assert gen["store_stats"]["nan_inf_detected"] == 0
        assert gen["store_stats"]["experts_reconstructed"] > 0
        # Reconstrói apenas ativos (4 por camada MoE, nunca todos os 32 por passo)
        n_tok_total = gen["prompt_tokens"] + gen["completion_tokens"] - 1
        assert gen["engine_stats"]["experts_routed_total"] == n_tok_total * 3 * 4
        assert gen["kda_stats"]["double_buffer"] is True
        assert gen["kda_stats"]["ram_mib"] <= 6.0
        assert gen["rss_limite_200mib_ok"] is True

        # Cancelamento cooperativo imediato
        ev = threading.Event()
        ev.set()
        gen_c = eng.generate([65, 66], max_new_tokens=8, cancel_event=ev)
        assert gen_c["cancelled"] is True and gen_c["completion_tokens"] == 0
    finally:
        eng.close()

    # Integração via LLMBridgeRuntime com motor_ativo = "kimi_k31_axpkg65"
    cfg_p = tmp_path / "aria_settings.json"
    cfg_p.write_text(json.dumps({
        "motor_ativo": "kimi_k31_axpkg65",
        "cerebro_local_ativo": str(man_path),
        "cache_budget_mib": 16,
    }), encoding="utf-8")
    monkeypatch.setenv("ARIA_CONFIG_PATH", str(cfg_p))

    class _Work:
        def __init__(self, wd):
            self.workdir = Path(wd)
            self.audit = {}

    bridge = LLMBridgeRuntime(_Work(tmp_path), temperatura=0.0, max_tokens=4)
    try:
        assert bridge.disponivel() is True
        minfo = json.loads(bridge.motor_info_json())
        assert minfo["ok"] is True and minfo["motor"] == "kimi_k31_axpkg65"
        out_txt = bridge.chat("Sistema", "Teste Kimi", max_tokens=4, temperatura=0.0)
        assert isinstance(out_txt, str)
        assert bridge._motor_ativo == "kimi_k31_axpkg65"
        assert bridge._runtime is not None and len(bridge._runtime.calls) == 1
        assert bridge._runtime.calls[0]["ok"] is True
        assert bridge._runtime.calls[0]["completion_tokens"] == 4
        assert bridge._runtime.ram_stats()["total_peak_wset_mb"] <= 200.0
    finally:
        bridge._drop_runtime()


def test_kimi_v65_rss_subprocesso_le_200mib(tmp_path):
    """Mede RSS real de um subprocesso limpo executando inferência híbrida Kimi <= 200 MiB."""
    from axia_engine.kimi_v65_engine import build_kimi_proxy_cartridge

    built = build_kimi_proxy_cartridge(
        tmp_path / "sub_proxy", hidden_size=64, vocab_size=260, n_layers=4, n_experts=32, top_k_experts=4,
    )
    code = f"""
import json, sys
sys.path.insert(0, {str(REPO_ROOT)!r})
import psutil
from axia_engine.kimi_v65_engine import KimiV65ChatRuntime
rt = KimiV65ChatRuntime({built['manifest_path']!r}, cache_budget_mib=16)
res = rt.chat("Sistema", "Teste RSS", max_tokens=4, temperature=0.0)
rss = psutil.Process().memory_info().rss / (1024*1024)
rt.close()
print(json.dumps({{"ok": res["ok"], "rss_mb": round(rss, 2), "rss_pico_mb": res["rss_pico_mb"], "tokens": res["completion_tokens"]}}))
"""
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    data = json.loads(r.stdout.strip().splitlines()[-1])
    assert data["ok"] is True and data["tokens"] == 4
    assert data["rss_pico_mb"] <= 200.0 and data["rss_mb"] <= 200.0


def test_comprimir_streaming_moe_bit_exact_fast_diagnostics():
    """Otimização de diagnóstico amostrado no Pass 2 deve emitir bytes 100% bit-a-bit idênticos (SHA-256 == SHA-256)."""
    import hashlib
    from axia_forge import sc_slbf_delta as SC

    rng = np.random.default_rng(77)
    n_esp = 72
    shape = (128, 64)
    mats = [rng.standard_normal(shape).astype(np.float32) * (1.0 + 0.08 * (i % 5)) for i in range(n_esp)]
    raw_secs = [SC.T0.quantizar_mxfp4_e2m1(m) for m in mats]
    raw_bytes = {i: int(raw_secs[i]["bytes"]) for i in range(n_esp)}

    def _digest(records):
        h = hashlib.sha256()
        for eid, tipo, payload, meta in records:
            h.update(f"{eid}|{tipo}|{json.dumps(meta, sort_keys=True)}".encode())
            for k in sorted(payload.keys()):
                v = payload[k]
                if isinstance(v, dict):
                    for sk in sorted(v.keys()):
                        sv = v[sk]
                        if isinstance(sv, (bytes, bytearray)):
                            h.update(sk.encode() + b":" + bytes(sv))
                        elif isinstance(sv, np.ndarray):
                            h.update(sk.encode() + b":" + sv.tobytes())
                        else:
                            h.update(f"{sk}:{sv}".encode())
                else:
                    h.update(f"{k}:{v}".encode())
        return h.hexdigest()

    rec_full, rec_fast = [], []
    r1 = SC.SCSLBFDelta("72gib").comprimir_streaming_moe(
        list(range(n_esp)), lambda i: mats[i].copy(), lambda i: raw_secs[i], shape,
        super_top_k=4, K_bases=8, M_residual=40, rank=8, raw_bytes_by_id=raw_bytes,
        emitir=lambda *a: rec_full.append(a), diagnostic_sample_every=1,
    )
    r2 = SC.SCSLBFDelta("72gib").comprimir_streaming_moe(
        list(range(n_esp)), lambda i: mats[i].copy(), lambda i: raw_secs[i], shape,
        super_top_k=4, K_bases=8, M_residual=40, rank=8, raw_bytes_by_id=raw_bytes,
        emitir=lambda *a: rec_fast.append(a), diagnostic_sample_every=16,
    )
    assert _digest(rec_full) == _digest(rec_fast)
    assert r1["bytes"] == r2["bytes"] and r1["bpw_fatores_medio"] == r2["bpw_fatores_medio"]
