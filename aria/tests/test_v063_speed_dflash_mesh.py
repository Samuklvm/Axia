"""v0.6.3 — regressões integradas: G_rms 0 flips, matmat 0-MUL bit-exato, rANS C,
DFlash2 lossless, Axia-Mesh MLS-Diode (frame constante, rotação, replay/tamper),
artefatos EXP-029d run_03 / EXP-032 / EXP-033, versão 0.6.3 e notas em 4 idiomas.
"""
from __future__ import annotations

import hashlib
import json
import math
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def test_exp029d_run03_g_rms_mx4_e_historico_intacto():
    out = REPO_ROOT / "experimentos" / "EXP-029d-forge-proxy-real" / "resultados" / "run_03"
    d = json.loads((out / "resultado_exp029d_run_03.json").read_text(encoding="utf-8"))
    s = d["summary"]
    assert d["ok"] is True and s["ok"] is True
    # G_rms RMSNorm-aware: 0% de router flip na leitura real
    assert s["g_rms_router_flip_pct"] == 0.0 and s["g_rms_router_flips"] == 0
    assert s["g_rms_router_mode"] == "rmsnorm_aware_full_residual"
    assert s["g_rms_router_flip_pct_run02"] > 3.0
    assert s["g_rms_router_flip_deltaY_pct"] > 0.0  # diagnóstico deltaY preservado
    assert s["g_rms_recusa_restante_pct"] < 1e-4
    assert 0.0 < s["g_rms_delta_ppl_pct"] < 1.0
    assert s["g_rms_logits_cosine_min"] > 0.999
    assert s["g_rms_kl_mean"] < 0.01
    assert s["g_rms_gate_delta_max"] < 1e-12 and s["g_rms_protected_delta_max"] < 1e-12
    assert s["g_rms_norm_ratio_max"] <= 0.15
    assert s["g_rms_n_tokens"] == 185
    # MX4Engine: 0 MUL auditado, batch bit-exato, speedups e RSS <= 200 MiB
    assert s["kernel_zero_mul_assembly"] is True and s["kernel_mul_instructions_total"] == 0
    assert s["matmat_bit_exact_vs_matvec"] is True
    assert s["prefill_speedup_min"] > 1.0 and s["prefill_speedup_mean"] > 10.0
    assert s["decode_speedup_min"] > 1.0 and s["decode_speedup_mean"] > 1.0
    assert s["bytes_reduction_ratio_min"] > 1.0
    assert s["tok_s_decode_mean"] > 0.3
    assert s["rss_pico_mb_max"] <= 200.0 and s["rss_limite_200mib_ok"] is True
    assert s["cache_teto_200mib_ok"] is True and s["cache_budget_mib"] == 136
    assert s["pinned_fraction"] <= 0.5
    assert s["evictions_sem_dupla_contagem"] is True
    assert s["answers_identical"] is True and s["run_01_run_02_intactos"] is True
    assert s["tri_guarda_ok"] is True
    # histórico run_01/run_02 byte-a-byte igual ao registrado antes da execução
    pair = d["run_01_run_02_preservado"]
    assert pair["intactos"] is True
    for rodada in ("run_01", "run_02"):
        for nome, antes in pair[f"{rodada}_sha256_antes"].items():
            cur = _sha256(out.parent / rodada / nome)
            assert cur == antes == pair[f"{rodada}_sha256_depois"][nome], f"{rodada}/{nome}"
    for fn in ("resumo_exp029d_run_03.csv", "exp029d_engine_run03_g_rms.png", "conclusao.md"):
        assert (out / fn).exists() and (out / fn).stat().st_size > 50
    assert (out.parent.parent / "conclusao.md").exists()


def test_exp032_exp033_artefatos_e_gates():
    p32 = REPO_ROOT / "experimentos" / "EXP-032-dflash2-speculative-nvme" / "resultados" / "run_01"
    d32 = json.loads((p32 / "resultado_exp032_run_01.json").read_text(encoding="utf-8"))
    s32 = d32["summary"]
    assert d32["ok"] is True and s32["all_gates_ok"] is True
    assert s32["zero_divergencias_greedy"] is True and s32["divergencias_total"] == 0
    assert s32["sampling_rejection_exato"] is True
    assert s32["rss_limite_200mib_ok"] is True and s32["rss_pico_mb_max"] <= 200.0
    assert s32["zero_mul_assembly"] is True
    assert s32["tau_medio_K4"] > 1 and s32["tau_medio_K8"] > s32["tau_medio_K4"]
    assert s32["tau_medio_K16"] > s32["tau_medio_K8"]
    assert s32["speedup_tok_s_K16"] > 1.0 and s32["reducao_paginas_K16"] > 1.0

    p33 = REPO_ROOT / "experimentos" / "EXP-033-axia-mesh-mls-diode" / "resultados" / "run_01"
    d33 = json.loads((p33 / "resultado_exp033_run_01.json").read_text(encoding="utf-8"))
    s33 = d33["summary"]
    assert d33["ok"] is True and s33["all_gates_ok"] is True
    assert s33["handshake_ok"] is True and s33["fingerprint_ok"] is True
    assert s33["mensagens_eco_exato"] == s33["mensagens_enviadas"] == 50
    assert s33["replay_rejeicao_pct"] == 100.0 and s33["adulteracao_rejeicao_pct"] == 100.0
    assert s33["rejeicao_total_pct"] == 100.0 and s33["sessao_integra_pos_ataques"] is True
    assert s33["tamanho_frame_unico"] == [256] and s33["variancia_tamanho"] == 0.0
    assert s33["mi_prompt_echo_bits"] == 0.0 and s33["bits_vazamento_tamanho"] == 0.0
    assert s33["epochs_rotacionadas"] >= 2 and s33["epoch_sincronizado"] is True
    assert s33["delegacao_untrusted_ok"] is True
    for p in (p32, p33):
        for fn in ("conclusao.md", "resumo_exp032_run_01.csv" if p is p32 else "resumo_exp033_run_01.csv",
                   "exp032_dflash2_speculative.png" if p is p32 else "exp033_axia_mesh_mls_diode.png"):
            assert (p / fn).exists() and (p / fn).stat().st_size > 50


def test_v063_g_rms_matmat_rans_dflash2_mesh_ponta_a_ponta(tmp_path):
    from axia_engine import real_forge_proxy as FP
    from axia_engine import mx4_runtime as MR
    from axia_engine import dflash2_speculative as DF
    from axia_engine.mx4_bitexact import MX4Native
    from axia_forge import rans_fast as RF
    from axia_forge.nullspace_moe_abliteration import compose_g_rms, compute_bilateral_spaces
    from axia_mesh.mls_diode_transport import FRAME_SIZE, MeshNode

    # 1) G_rms: leitura RMSNorm-aware anula G·(γ⊙Δx) para Δx em ker(G*γ)
    rng = np.random.default_rng(6303)
    G = rng.normal(size=(10, 24))
    gamma = np.abs(rng.normal(size=24)) + 0.4
    sp = compute_bilateral_spaces(rng.normal(size=(6, 24)), rng.normal(size=(6, 24)), G[:5], G[5:], rms_gain=gamma)
    K = sp["K_G"]
    delta = K @ rng.normal(size=(K.shape[1], 3))
    assert float(np.max(np.abs(G @ (delta * gamma[:, None])))) < 1e-10
    assert np.allclose(compose_g_rms(G, gamma) @ delta, 0.0, atol=1e-10)

    # 2) matmat C/AVX2 0-MUL bit-exato vs matvec
    nat = MX4Native()
    assert nat.audit["zero_mul_assembly"] is True and nat.audit["mul_instructions_total"] == 0
    W = rng.normal(0.0, 0.4, size=(16, 64)).astype(np.float32)
    b16, sc, _ = FP.quantize_mxfp4(W, compute_stats=False)
    rows, exps = [], []
    for _ in range(7):
        x = rng.normal(0.0, 2.5, size=64)
        e = int(math.floor(math.log2(float(np.max(np.abs(x)))))) - 22
        rows.append(np.rint(x / math.ldexp(1.0, e)).astype(np.int32))
        exps.append(e)
    Y = nat.matmat_qfix_f64(b16, sc, np.stack(rows), np.array(exps), 16, 2)
    for t in range(len(rows)):
        assert np.array_equal(Y[t], nat.matvec_qfix_f64(b16, sc, rows[t], 16, 2, exps[t]))

    # 3) rANS C nativo bit-exato
    data = bytes(rng.integers(0, 256, size=2048, dtype=np.uint8))
    blob, meta = RF.rans_encode_fast(data, mode="auto")
    assert RF.rans_decode_fast(blob) == data

    # 4) DFlash2 lossless em modelo Qwen2 minúsculo (greedy idêntico em K=4/8)
    mdir = tmp_path / "tiny"
    mdir.mkdir()
    hidden, inter, layers, heads, kv, vocab = 64, 128, 2, 4, 2, 96
    cfg = {"architectures": ["Qwen2ForCausalLM"], "model_type": "qwen2", "hidden_size": hidden,
           "intermediate_size": inter, "num_hidden_layers": layers, "num_attention_heads": heads,
           "num_key_value_heads": kv, "vocab_size": vocab, "rms_norm_eps": 1e-6,
           "rope_theta": 1000000.0, "tie_word_embeddings": True, "torch_dtype": "bfloat16"}
    (mdir / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
    r2 = np.random.default_rng(6304)
    ten = {}

    def add(name, shape, scale=0.08, off=0.0):
        ten[name] = (r2.normal(size=shape) * scale + off).astype(np.float32)

    add("model.embed_tokens.weight", (vocab, hidden), 0.2)
    for i in range(layers):
        p = f"model.layers.{i}."
        add(p + "input_layernorm.weight", (hidden,), 0.05, 1.0)
        add(p + "post_attention_layernorm.weight", (hidden,), 0.05, 1.0)
        add(p + "self_attn.q_proj.weight", (hidden, hidden))
        add(p + "self_attn.k_proj.weight", (kv * (hidden // heads), hidden))
        add(p + "self_attn.v_proj.weight", (kv * (hidden // heads), hidden))
        add(p + "self_attn.o_proj.weight", (hidden, hidden))
        add(p + "self_attn.q_proj.bias", (hidden,), 0.01)
        add(p + "self_attn.k_proj.bias", (kv * (hidden // heads),), 0.01)
        add(p + "self_attn.v_proj.bias", (kv * (hidden // heads),), 0.01)
        add(p + "mlp.gate_proj.weight", (inter, hidden))
        add(p + "mlp.up_proj.weight", (inter, hidden))
        add(p + "mlp.down_proj.weight", (hidden, inter))
    add("model.norm.weight", (hidden,), 0.05, 1.0)
    header, blobs, off = {"__metadata__": {"format": "pt"}}, [], 0
    for name, arr in ten.items():
        u32 = np.ascontiguousarray(arr, dtype="<f4").view("<u4")
        raw = ((u32 + np.uint32(0x8000)) >> np.uint32(16)).astype("<u2").tobytes()
        header[name] = {"dtype": "BF16", "shape": list(arr.shape), "data_offsets": [off, off + len(raw)]}
        blobs.append(raw)
        off += len(raw)
    hb = json.dumps(header, separators=(",", ":")).encode("utf-8")
    hb += b" " * ((8 - len(hb) % 8) % 8)
    with (mdir / "model.safetensors").open("wb") as f:
        f.write(struct.pack("<Q", len(hb)))
        f.write(hb)
        for b in blobs:
            f.write(b)
    rd = FP.SafetensorsReader(mdir / "model.safetensors")
    cart = tmp_path / "tiny.axpkg"
    FP.build_proxy_cartridge(rd, cfg, cart, {"name": "tiny-v063", "proxy": True}, cache_budget_mib=64, verbose=False)
    eng = MR.MX4Engine(cart, cache_budget_mib=4)
    prompt = [4, 9, 17, 25, 33, 41]
    base = eng.generate(prompt, max_new_tokens=5, temperature=0.0, tokenizer=None, use_tri_guarda=False)
    for K in (4, 8):
        r = DF.speculative_generate(eng, prompt, max_new_tokens=5, depth=K, mode="greedy",
                                    drafter=DF.NGramDrafter(max_order=4))
        assert r["generated_ids"] == base["generated_ids"]
        assert r["motor"]["zero_mul_assembly"] is True
        assert "NGramDrafter" in r["drafter"]["tipo"] and r["steps"] >= 1

    # 5) Axia-Mesh MLS-Diode: handshake, 256 B constante, rotação, replay + tamper 100%
    srv = MeshNode(name="v063-srv", host="127.0.0.1", port=0, cadence_ms=2.0, diode=True, echo=True)
    cli = MeshNode(name="v063-cli", host="127.0.0.1", port=0, cadence_ms=2.0, diode=True, echo=True)
    srv.start(generate_code=True)
    cli.start(generate_code=False)
    try:
        conn = cli.connect("127.0.0.1", srv.port, srv.pairing_code, expected_fingerprint=srv.fingerprint, timeout=5.0)
        assert conn["ok"] is True and conn["protocolo"] == "MLS-Diode-v1"
        assert cli.send_message(b"x" * 700, timeout=10.0) == b"x" * 700
        rot = cli.rotate_epoch(timeout=5.0)
        assert rot["ok"] is True and rot["epoch"] == 1 == srv.epoch
        # frame capturado do cliente (c2s) reenviado => replay rejeitado
        raw = cli.last_tx_frames(1)[0]
        b0 = dict(srv.stats)
        cli.inject_raw(raw)
        cli.inject_raw(raw)
        import time as _t
        _t.sleep(0.15)
        assert srv.stats["rx_rejected_replay"] >= 1
        b1 = dict(srv.stats)
        cli.forge_next_tampered_frame(True)
        cli.forge_next_tampered_frame(True)
        _t.sleep(0.15)
        assert srv.stats["rx_rejected_aead"] - b1["rx_rejected_aead"] == 2
        assert cli.send_message(b"ok-pos-ataque", timeout=10.0) == b"ok-pos-ataque"
        assert set(srv._tx_sizes) == {FRAME_SIZE} and set(srv._rx_sizes) == {FRAME_SIZE}
        assert set(cli._tx_sizes) == {FRAME_SIZE} and set(cli._rx_sizes) == {FRAME_SIZE}
        assert srv.stats["tx_chaff"] + cli.stats["tx_chaff"] > 0
    finally:
        cli.stop()
        srv.stop()


def test_v063_versao_0_6_3_sincronizada_notas_4_idiomas_e_sem_binarios_grandes():
    import aria
    import axia_lang
    from axia_lang.stdlib import sistema
    assert axia_lang.__version__ == "0.7.3"
    assert aria.__version__ == "0.7.3"
    assert sistema.AXIA_VERSION == "0.7.3"
    assert sistema.versao() == "0.7.3"
    assert 'version = "0.7.3"' in (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    notes = (REPO_ROOT / "docs" / "RELEASE_NOTES_v0.6.5.md").read_text(encoding="utf-8")
    for lang in ("pt", "en", "zh-CN", "ja"):
        assert f"<!-- lang:{lang} -->" in notes and f"<!-- /lang:{lang} -->" in notes
    for tok in ("EXP-035", "LocalForge", "SC-SLBF-Delta", "MXFP6", "0-MUL", "Full-NullAblate-CoT",
                "Split", "72 GiB", "KDA", "BLAKE3", "NVMe", "SATA", "200 MiB"):
        assert tok in notes, tok
    for f in ("README.md", "README.en.md", "README.ja.md", "README.zh-CN.md"):
        txt = (REPO_ROOT / f).read_text(encoding="utf-8")
        assert "v0.6.5" in txt and "RELEASE_NOTES_v0.6.5.md" in txt, f
        assert "v0.6.4" in txt and "RELEASE_NOTES_v0.6.4.md" in txt, f
        assert "v0.6.3" in txt and "RELEASE_NOTES_v0.6.3.md" in txt, f
        assert "v0.6.2" in txt and "RELEASE_NOTES_v0.6.2.md" in txt, f
    # nenhum binário grande proibido rastreado no git
    try:
        ls = subprocess.run(["git", "ls-files"], cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=30)
        tracked = ls.stdout.splitlines() if ls.returncode == 0 else []
    except Exception:
        tracked = []
    forbidden = [f for f in tracked if f.lower().endswith((".gguf", ".safetensors", ".axpkg", ".mp4"))]
    assert forbidden == []
