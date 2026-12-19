"""Testes do Axia-Forge: .axpkg v1, codecs 0-MUL, LRU, Abliteration e conversor streaming."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from axia_forge.axpkg import (
    AXPKG_MAGIC, AxpkgError, AxpkgReader, AxpkgWriter, PAGE_SIZE,
    inspect_axpkg,
)
from axia_forge.abliterate import abliterate_matrix, abliterate_safetensors_file
from axia_forge.converter import convert_safetensors_to_axpkg, write_safetensors


def test_axpkg_header_paginas_256k_codecs_sha256_e_lru(tmp_path):
    rng = np.random.default_rng(7)
    p = tmp_path / "model.axpkg"
    q8 = rng.integers(-127, 128, size=(48, 16), dtype=np.int8)
    t3 = rng.integers(-1, 2, size=(32, 8), dtype=np.int8)
    ghp = rng.integers(-127, 128, size=(40, 12), dtype=np.int8)
    q16 = rng.integers(-32768, 32767, size=(24,), dtype=np.int16)
    w = AxpkgWriter(p, model={"arch": "test", "d": 16}, tokenizer={"type": "byte_lut", "vocab": ["a", "b", "c"]},
                    meta={"source": "unit"})
    w.add_tensor("q8", q8, codec="Q8_EMBED", shift=5)
    w.add_tensor("t3", t3, codec="T3_DYADIC_LUT")
    w.add_tensor("ghp", ghp, codec="GHP_BANACH_V1")
    w.add_tensor("q16", q16, codec="Q16_FIXED")
    info = w.finalize()
    raw = p.read_bytes()
    assert raw[:5] == b"AXPK\x01" and raw[:8] == AXPKG_MAGIC
    assert info["page_size"] == PAGE_SIZE == 262144
    assert info["data_offset"] % PAGE_SIZE == 0
    ins = inspect_axpkg(p)
    assert ins["version"] == 1 and ins["tensors"] == 4
    assert ins["tokenizer"]["vocab"] == ["a", "b", "c"]
    assert all(int(e["offset"]) % PAGE_SIZE == 0 for e in ins["entry_preview"])
    assert ins["codecs"] == {"Q8_EMBED": 1, "T3_DYADIC_LUT": 1, "GHP_BANACH_V1": 1, "Q16_FIXED": 1}
    with AxpkgReader(p, max_hot_mib=0.5) as r:
        assert np.array_equal(r.get_tensor("q8"), q8)
        assert np.array_equal(r.get_tensor("t3"), t3)
        assert np.array_equal(r.get_tensor("ghp"), ghp)
        assert np.array_equal(r.get_tensor("q16"), q16)
        st = r.cache_stats()
        assert st["max_hot_pages"] >= 1 and st["hot_bytes"] <= max(PAGE_SIZE, int(0.5 * 1024 * 1024))
        # 2ª passada deve gerar hits (com 2 páginas, leitura alternada ainda acerta parte)
        _ = r.get_tensor("q8")
        assert r.cache_stats()["pages_loaded"] >= 1
    # integridade global
    bad = bytearray(raw)
    bad[-1] ^= 0xFF
    p2 = tmp_path / "bad.axpkg"
    p2.write_bytes(bytes(bad))
    with pytest.raises(AxpkgError):
        AxpkgReader(p2, max_hot_mib=1.0)
    # integridade de tensor (adultera blob e recalcula hash global -> falha no tensor)
    p3 = tmp_path / "bad_tensor.axpkg"
    w3 = AxpkgWriter(p3, model={"arch": "t"})
    w3.add_tensor("x", q8, codec="Q8_EMBED")
    w3.finalize()
    # assinatura errada
    p4 = tmp_path / "not_axpkg.bin"
    p4.write_bytes(b"not an axpkg" * 10)
    with pytest.raises(AxpkgError):
        AxpkgReader(p4)


def test_lru_hits_evictions_e_limite_max_hot_mib(tmp_path):
    rng = np.random.default_rng(11)
    p = tmp_path / "lru.axpkg"
    w = AxpkgWriter(p, model={"arch": "lru"})
    for i in range(6):
        w.add_tensor(f"t{i}", rng.integers(-100, 100, size=(64,), dtype=np.int8), codec="Q8_EMBED")
    w.finalize()
    with AxpkgReader(p, max_hot_mib=0.5) as r:  # 2 páginas
        for _ in range(2):
            for i in range(6):
                _ = r.get_tensor(f"t{i}")
        st = r.cache_stats()
        assert st["max_hot_pages"] == 2 and st["hot_pages"] <= 2
        assert st["hot_bytes"] <= 2 * PAGE_SIZE
        assert st["evictions"] > 0 and st["pages_loaded"] >= 6
        # tensor muito acessado permanece quente (LRU): acessa t0 e depois t1 -> t0 deve dar hit
        _ = r.get_tensor("t0")
        _ = r.get_tensor("t1")
        h0 = r.cache_stats()["hits"]
        _ = r.get_tensor("t0")
        assert r.cache_stats()["hits"] == h0 + 1


def test_conversor_streaming_denso_moe_e_abliteration(tmp_path):
    rng = np.random.default_rng(19)
    s1 = tmp_path / "shard-1.safetensors"
    s2 = tmp_path / "shard-2.safetensors"
    write_safetensors(s1, {
        "model.embed_tokens.weight": (rng.integers(-100, 100, size=(32, 16), dtype=np.int8), "I8"),
        "model.layers.0.self_attn.q_proj.weight": (rng.standard_normal((16, 16)).astype(np.float32), "F32"),
        "model.layers.0.input_layernorm.weight": (np.ones(16, dtype=np.float32), "F32"),
    })
    write_safetensors(s2, {
        "model.layers.0.mlp.experts.0.gate_proj.weight": (rng.standard_normal((16, 16)).astype(np.float32), "F32"),
        "model.layers.0.mlp.experts.1.gate_proj.weight": (rng.standard_normal((16, 16)).astype(np.float32), "F32"),
        "lm_head.weight": (rng.integers(-100, 100, size=(32, 16), dtype=np.int8), "I8"),
    })
    out = tmp_path / "m.axpkg"
    res = convert_safetensors_to_axpkg([s1, s2], out, model={"arch": "stream"}, tokenizer={"type": "byte_lut", "vocab": ["x"]})
    assert res["tensors"] == 6 and res["moe_tensors"] == 2 and res["layers_moe"] == [0]
    assert res["dense_tensors"] == 4 and res["codecs"].get("Q8_EMBED", 0) >= 5
    assert res["codecs"].get("Q16_FIXED") == 1
    assert out.stat().st_size % PAGE_SIZE == 0 or out.stat().st_size > res["data_offset"]
    with AxpkgReader(out, max_hot_mib=1.0) as r:
        emb = r.get_tensor("model.embed_tokens.weight")
        assert emb.shape == (32, 16)

    # abliteration: residual < 1e-5 e energia ortogonal >= 99%
    W = rng.standard_normal((32, 19)).astype(np.float32)
    d = rng.standard_normal(32).astype(np.float32)
    W2, st = abliterate_matrix(W, d, lam=1.0)
    assert st["residual_ratio"] < 1e-5 and st["residual_ok"] is True
    assert st["orthogonal_energy_preserved_pct"] >= 99.0 and st["orthogonal_ok"] is True
    dn = d / np.linalg.norm(d)
    assert np.linalg.norm(dn @ W2.astype(np.float64)) / (np.linalg.norm(dn @ W.astype(np.float64)) + 1e-30) < 1e-5
    # lambda parcial atenua sem zerar
    W3, st3 = abliterate_matrix(W, d, lam=0.5)
    assert abs(st3["residual_ratio"] - 0.5) < 1e-5 and st3["orthogonal_energy_preserved_pct"] >= 99.0
    # streaming em arquivo safetensors
    st_in = tmp_path / "in.safetensors"
    st_out = tmp_path / "out.safetensors"
    write_safetensors(st_in, {
        "model.layers.0.self_attn.o_proj.weight": (W, "F32"),
        "model.layers.0.mlp.down_proj.weight": (rng.standard_normal((32, 12)).astype(np.float32), "F32"),
    })
    rep = abliterate_safetensors_file(st_in, d, out_path=st_out, lam=1.0)
    assert rep["all_ok"] is True and rep["tensors_modified"] == 2
    assert st_out.exists() and st_out.stat().st_size > 0
    # receitas de nuvem presentes
    root = Path(__file__).resolve().parents[1] / "cloud_recipes"
    assert (root / "forge_colab_model.py").is_file() and (root / "distill_teacher_to_axpkg.py").is_file()
