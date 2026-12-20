"""Testes offline do Bloco 2 v0.6.3: DFlash2 especulação lossless sobre MX4Engine."""
from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _bf16(arr: np.ndarray) -> bytes:
    u32 = np.ascontiguousarray(arr, dtype="<f4").view("<u4")
    return ((u32 + np.uint32(0x8000)) >> np.uint32(16)).astype("<u2").tobytes()


def _tiny_model(dirpath: Path, seed: int = 655) -> Path:
    dirpath.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    hidden, inter, layers, heads, kv, vocab = 64, 128, 2, 4, 2, 128
    cfg = {"architectures": ["Qwen2ForCausalLM"], "model_type": "qwen2",
           "hidden_size": hidden, "intermediate_size": inter, "num_hidden_layers": layers,
           "num_attention_heads": heads, "num_key_value_heads": kv, "vocab_size": vocab,
           "rms_norm_eps": 1e-6, "rope_theta": 1000000.0, "tie_word_embeddings": True,
           "torch_dtype": "bfloat16"}
    (dirpath / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
    hd, kv_dim = hidden // heads, kv * (hidden // heads)
    ten = {}

    def add(name, shape, scale=0.08, off=0.0):
        ten[name] = (rng.normal(size=shape) * scale + off).astype(np.float32)

    add("model.embed_tokens.weight", (vocab, hidden), 0.2)
    for i in range(layers):
        p = f"model.layers.{i}."
        add(p + "input_layernorm.weight", (hidden,), 0.05, 1.0)
        add(p + "post_attention_layernorm.weight", (hidden,), 0.05, 1.0)
        add(p + "self_attn.q_proj.weight", (hidden, hidden))
        add(p + "self_attn.k_proj.weight", (kv_dim, hidden))
        add(p + "self_attn.v_proj.weight", (kv_dim, hidden))
        add(p + "self_attn.o_proj.weight", (hidden, hidden))
        add(p + "self_attn.q_proj.bias", (hidden,), 0.01)
        add(p + "self_attn.k_proj.bias", (kv_dim,), 0.01)
        add(p + "self_attn.v_proj.bias", (kv_dim,), 0.01)
        add(p + "mlp.gate_proj.weight", (inter, hidden))
        add(p + "mlp.up_proj.weight", (inter, hidden))
        add(p + "mlp.down_proj.weight", (hidden, inter))
    add("model.norm.weight", (hidden,), 0.05, 1.0)
    header = {"__metadata__": {"format": "pt"}}
    blobs = []
    off = 0
    for name, arr in ten.items():
        data = _bf16(arr)
        header[name] = {"dtype": "BF16", "shape": list(arr.shape), "data_offsets": [off, off + len(data)]}
        blobs.append(data); off += len(data)
    hb = json.dumps(header, separators=(",", ":")).encode("utf-8")
    hb += b" " * ((8 - len(hb) % 8) % 8)
    with (dirpath / "model.safetensors").open("wb") as f:
        f.write(struct.pack("<Q", len(hb))); f.write(hb)
        for b in blobs:
            f.write(b)
    return dirpath


def test_ngram_drafter_e_rejection_sampling_exato():
    from axia_engine import dflash2_speculative as DF
    seq = [1, 2, 3, 4, 1, 2, 3, 4, 1, 2]
    dr = DF.NGramDrafter(max_order=4)
    q = dr.next_distribution(seq)
    assert abs(sum(q.values()) - 1.0) < 1e-9 and 3 in q
    drafts = dr.draft(seq, 4, mode="greedy")
    assert len(drafts) == 4 and all(isinstance(t, int) for t, _ in drafts)
    # rejection sampling exato reproduz p (estatístico determinístico)
    rng = np.random.default_rng(656)
    logits = np.log(np.array([0.2, 0.3, 0.5]))
    p = DF.target_probs_from_logits(logits, temperature=1.0, top_p=1.0)
    qd = {0: 0.15, 1: 0.35, 2: 0.50}
    qp = np.array([qd[0], qd[1], qd[2]])
    counts = np.zeros(3)
    n = 4000
    for _ in range(n):
        d = int(rng.choice(3, p=qp))
        ok, corr = DF.rejection_sample_check(p, d, qd, rng)
        counts[d if ok else int(corr)] += 1
    emp = counts / n
    assert float(np.max(np.abs(emp - p))) < 0.04


def test_dflash2_lossless_em_engine_tiny_e_argmax_batch(tmp_path):
    from axia_engine import mx4_runtime as MR
    from axia_engine import real_forge_proxy as FP
    from axia_engine import dflash2_speculative as DF
    mdir = _tiny_model(tmp_path / "tiny")
    rd = FP.SafetensorsReader(mdir / "model.safetensors")
    cfg = json.loads((mdir / "config.json").read_text(encoding="utf-8"))
    cart = tmp_path / "tiny.axpkg"
    FP.build_proxy_cartridge(rd, cfg, cart, {"name": "tiny-dflash", "proxy": True},
                             cache_budget_mib=64, verbose=False)
    eng = MR.MX4Engine(cart, cache_budget_mib=4)
    prompt = [4, 9, 17, 25, 33, 41]
    base = eng.generate(prompt, max_new_tokens=6, temperature=0.0, tokenizer=None, use_tri_guarda=False)
    for K in (4, 8):
        r = DF.speculative_generate(eng, prompt, max_new_tokens=6, depth=K, mode="greedy",
                                    drafter=DF.NGramDrafter(max_order=4))
        assert r["generated_ids"] == base["generated_ids"], f"K={K} divergiu"
        assert r["motor"]["zero_mul_assembly"] is True
        assert r["steps"] >= 1 and r["drafted_total"] >= 1
        assert "tau_aceitos_por_passo" in r and "pages_256k_lidas" in r["cache"]
        assert r["rss"]["pico_mb"] > 0
    # modo amostral com rejection sampling executa e devolve tokens válidos
    rs = DF.speculative_generate(eng, prompt, max_new_tokens=4, depth=4, mode="sample",
                                 temperature=0.8, top_p=0.9, seed=7)
    assert 1 <= len(rs["generated_ids"]) <= 4
    assert rs["mode"] == "sample"
    # forward_batch argmax == argmax(full logits) bit-exato
    toks = [5, 11, 23]
    c1 = eng._new_caches(16)
    out_full = eng.forward_batch(toks, 0, c1, need_logits=True, logits_mode="full")
    c2 = eng._new_caches(16)
    out_arg = eng.forward_batch(toks, 0, c2, need_logits=True, logits_mode="argmax")
    assert np.array_equal(out_arg["argmax"], np.argmax(out_full, axis=1))
    assert np.allclose(out_arg["max_logit"], np.max(out_full, axis=1))


def test_exp032_artefatos_lossless_e_gates():
    p = REPO_ROOT / "experimentos" / "EXP-032-dflash2-speculative-nvme" / "resultados" / "run_01"
    d = json.loads((p / "resultado_exp032_run_01.json").read_text(encoding="utf-8"))
    s = d["summary"]
    assert d["ok"] is True and s["all_gates_ok"] is True
    assert s["zero_divergencias_greedy"] is True and s["divergencias_total"] == 0
    assert s["sampling_rejection_exato"] is True
    assert s["rss_limite_200mib_ok"] is True and s["rss_pico_mb_max"] <= 200.0
    assert s["zero_mul_assembly"] is True
    assert s["speedup_tok_s_K16"] > 1.0 and s["reducao_paginas_K16"] > 1.0
    assert s["projecao_perfil_c"]["fator_reducao_paginas_por_token_K16"] > 1.0
    for fn in ("resumo_exp032_run_01.csv", "exp032_dflash2_speculative.png", "conclusao.md"):
        assert (p / fn).exists() and (p / fn).stat().st_size > 50
