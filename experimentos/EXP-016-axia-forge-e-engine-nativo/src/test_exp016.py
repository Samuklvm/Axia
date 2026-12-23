import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_exp016 as r


def test_exp016_axia_forge_e_engine_nativo_zero_mul():
    res = r.run_benchmark(write_outputs=False)
    f = res["forge"]
    e = res["engine"]
    assert f["codecs_all_ok"] is True and f["page_alignment_ok"] is True
    assert f["conversion"]["tensors"] >= 6 and f["conversion"]["moe_tensors"] >= 3
    assert f["conversion"]["layers_moe"] == [0]
    assert f["page_size"] == 262144 and f["conversion"]["data_offset"] % 262144 == 0
    assert f["tamper_detected"] is True
    assert f["lru_reader"]["evictions_happened"] is True
    a = f["abliteration"]
    assert a["residual_ok"] is True and a["residual_ratio"] < 1e-5
    assert a["orthogonal_ok"] is True and a["preserved_pct"] >= 99.0
    assert a["streaming_file_ok"] is True and a["streaming_modified"] >= 1
    na = e["native_audit"]
    assert na["zero_mul_assembly"] is True and na["mul_instructions_total"] == 0
    assert na["mul_in_matvec_functions"] == 0 and na["zero_mul_matvec"] is True
    assert e["axpkg"]["page_alignment_ok"] is True and e["axpkg"]["tensors"] == 21
    assert e["equivalence"]["exact_all"] is True and e["equivalence"]["max_abs_diff"] == 0
    assert e["generation"]["deterministic_same_seed"] is True
    assert e["generation"]["cancelled"] is True and e["generation"]["cancelled_after_tokens"] >= 3
    assert e["generation"]["anti_loop_detector_ok"] is True
    assert e["benchmark"]["median_tokens_per_s"] > 1.0
    assert e["benchmark"]["median_ms_per_token"] > 0
    out = r.EXP / "resultados" / "run_01" / "resultado_exp016_run_01.json"
    if out.exists():
        d = json.loads(out.read_text(encoding="utf-8"))
        assert d["summary"]["mul_instructions_total"] == 0 and d["summary"]["engine_equivalent_exact"] is True

def test_conversor_hf_llama_para_axia_engine_codec_t3(tmp_path):
    """Conversor canônico HF (Llama) -> .axpkg axia_engine_v1 com --codec t3 e forward nativo real."""
    import numpy as np
    from axia_forge.converter import convert_hf_to_axia_engine_axpkg, write_safetensors
    from axia_engine.runtime import AxiaEngine

    rng = np.random.default_rng(411)
    V, D, L, H, KVH, F = 48, 16, 2, 4, 2, 32
    KV_D = KVH * (D // H)
    cfg = {
        "architectures": ["LlamaForCausalLM"], "model_type": "llama", "hidden_size": D,
        "intermediate_size": F, "num_hidden_layers": L, "num_attention_heads": H,
        "num_key_value_heads": KVH, "vocab_size": V, "max_position_embeddings": 2048,
        "tie_word_embeddings": False, "rope_theta": 10000.0,
    }
    tensors = {
        "model.embed_tokens.weight": (rng.standard_normal((V, D)).astype(np.float32) * 0.02, "F32"),
        "model.norm.weight": (np.ones(D, dtype=np.float32), "F32"),
        "lm_head.weight": (rng.standard_normal((V, D)).astype(np.float32) * 0.02, "F32"),
        "model.layers.0.self_attn.rotary_emb.inv_freq": (np.ones(8, dtype=np.float32), "F32"),
    }
    for li in range(L):
        p = f"model.layers.{li}."
        tensors[p + "input_layernorm.weight"] = (np.ones(D, dtype=np.float32), "F32")
        tensors[p + "post_attention_layernorm.weight"] = (np.ones(D, dtype=np.float32), "F32")
        tensors[p + "self_attn.q_proj.weight"] = (rng.standard_normal((D, D)).astype(np.float32) * 0.02, "F32")
        tensors[p + "self_attn.k_proj.weight"] = (rng.standard_normal((KV_D, D)).astype(np.float32) * 0.02, "F32")
        tensors[p + "self_attn.v_proj.weight"] = (rng.standard_normal((KV_D, D)).astype(np.float32) * 0.02, "F32")
        tensors[p + "self_attn.o_proj.weight"] = (rng.standard_normal((D, D)).astype(np.float32) * 0.02, "F32")
        tensors[p + "mlp.gate_proj.weight"] = (rng.standard_normal((F, D)).astype(np.float32) * 0.02, "F32")
        tensors[p + "mlp.up_proj.weight"] = (rng.standard_normal((F, D)).astype(np.float32) * 0.02, "F32")
        tensors[p + "mlp.down_proj.weight"] = (rng.standard_normal((D, F)).astype(np.float32) * 0.02, "F32")
    st = tmp_path / "toy_llama.safetensors"
    write_safetensors(st, tensors)
    out = tmp_path / "toy_llama.axpkg"
    res = convert_hf_to_axia_engine_axpkg([st], out, hf_config=cfg, codec="t3")
    assert res["config"]["arch"] == "axia_engine_v1"
    assert res["codec_requested"] == "t3" and res["codec_dense"] == "T3_DYADIC_LUT"
    assert res["codecs"].get("T3_DYADIC_LUT", 0) >= 8 and res["codecs"].get("Q8_EMBED", 0) >= 5
    assert res["tensors"] == 21 and res["lm_head_tied"] is False
    assert "model.layers.0.self_attn.rotary_emb.inv_freq" in res["skipped"]
    assert res["page_size"] == 16384 and res["data_offset"] % res["page_size"] == 0
    with AxiaEngine(out, max_hot_mib=1.0) as eng:
        logits = eng.forward(1, 0)
        assert logits.shape == (V,) and logits.dtype == np.int32
        b = eng.benchmark(new_tokens=2, repeats=1)
        assert b["zero_mul_matvec"] is True and b["rss_mb"] > 0 and b["axpkg_bytes"] > 0
        assert b["native_audit"]["mul_in_matvec_functions"] == 0
    # tie_word_embeddings=true: lm_head reaproveita o embedding (Q8) sem tensor lm_head no shard
    cfg_tied = dict(cfg, tie_word_embeddings=True)
    st2 = tmp_path / "toy_llama_tied.safetensors"
    write_safetensors(st2, {k: v for k, v in tensors.items() if k != "lm_head.weight"})
    res2 = convert_hf_to_axia_engine_axpkg([st2], tmp_path / "toy_tied.axpkg", hf_config=cfg_tied, codec="t3")
    assert res2["lm_head_tied"] is True and res2["tensors"] == 21


def test_exp016_run_02_real_model_artefatos_e_metricas():
    """Prova real (modelo aberto HF -> forge --codec t3 -> engine bench) registrada em run_02_real_model."""
    import csv
    import numpy as np  # noqa: F401

    out = r.EXP / "resultados" / "run_02_real_model"
    j = out / "resultado_exp016_run_02_real_model.json"
    c = out / "resumo_exp016_run_02_real_model.csv"
    p = out / "exp016_run_02_real_model_metricas.png"
    md = out / "conclusao_run_02.md"
    for f in (j, c, p, md):
        assert f.is_file() and f.stat().st_size > 100, f
    d = json.loads(j.read_text(encoding="utf-8"))
    assert d["run"] == "run_02_real_model" and d["zero_mul"] is True
    assert "tiny-random-LlamaForCausalLM" in d["model"]["repo"] or "SmolLM2-135M-Instruct" in d["model"]["repo"]
    m = d["metrics"]
    assert m["tokens_per_s"] > 0 and m["ms_per_token"] > 0
    assert m["rss_mb"] > 0 and m["peak_rss_mb"] >= m["rss_mb"]
    assert m["compression_ratio"] > 1.0 and d["compression"]["ratio"] > 1.0
    assert d["compression"]["axpkg_bytes"] == d["axpkg"]["bytes"] > 0
    assert m["zero_mul_matvec"] is True and m["zero_mul_assembly"] is True
    assert m["mul_in_matvec_functions"] == 0 and m["mul_instructions_total"] == 0
    assert d["forge"]["codec_requested"] == "t3" and d["axpkg"]["codecs"].get("T3_DYADIC_LUT", 0) > 0
    assert d["axpkg"]["path"] in (".cache_models/aria_native_v1.axpkg", ".cache_models/mako_native_v1.axpkg")
    assert "--codec t3" in d["commands"]["forge"] and "engine bench" in d["commands"]["bench"]
    rows = list(csv.DictReader(c.open(encoding="utf-8")))
    assert len(rows) == 1
    assert float(rows[0]["compression_ratio"]) > 1.0 and rows[0]["zero_mul_matvec"] == "true"
    assert int(rows[0]["mul_in_matvec_functions"]) == 0
    txt = md.read_text(encoding="utf-8")
    for tok in ("Axia-Forge", "--codec t3", "tok/s", "RSS", "0 MUL", "run_02_real_model"):
        assert tok in txt, tok
    # .axpkg não é versionado dentro de resultados/
    assert not list(out.glob("*.axpkg")) and not list(out.glob("*.gguf")) and not list(out.glob("*.safetensors"))
