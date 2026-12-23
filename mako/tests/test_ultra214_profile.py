"""Testes isolados do perfil `ultra214` (Split C:NVMe + D:SATA, Tier-0 Elite BF16/MXFP6, 880 deltas MXFP4 r=192)."""
from __future__ import annotations

import json
import struct
from pathlib import Path

import numpy as np
import pytest

from axia_engine import kimi_v65_engine as KE
from axia_engine import storage_layout as SL
from axia_forge import forge_fast as FF
from axia_forge import local_forge_k31 as LF
from axia_forge import moe_tier0_routing as MTR
from axia_forge import sc_slbf_delta as SC
from axia_forge import surgical_tier0 as T0
from scripts import forge_monitor_ui as MUI


def _write_safetensors(path: Path, tensors: dict[str, tuple[str, list[int], bytes]]) -> None:
    hdr: dict = {"__metadata__": {"format": "pt"}}
    body = bytearray()
    for name, (dt, shape, raw) in tensors.items():
        start = len(body)
        body.extend(raw)
        end = len(body)
        hdr[name] = {"dtype": dt, "shape": shape, "data_offsets": [start, end]}
    hdr_b = json.dumps(hdr, separators=(",", ":")).encode("utf-8")
    with path.open("wb") as f:
        f.write(struct.pack("<Q", len(hdr_b)))
        f.write(hdr_b)
        f.write(body)


def _f32_to_bf16_bytes(arr: np.ndarray) -> bytes:
    return T0.f32_to_bf16_bits(np.asarray(arr, dtype=np.float32)).tobytes()


def test_c99_mxfp4_and_mxfp6_bit_exact_vs_numpy():
    lib = FF.build_forge_fast()
    assert lib is not None
    rng = np.random.default_rng(2026)
    edge = np.array([
        0.0, -0.0, 0.25, -0.25, 0.75, -0.75, 1.25, -1.25, 1.75, -1.75,
        2.5, -2.5, 3.5, -3.5, 5.0, -5.0, 6.0, -6.0, 0.0625, -0.0625,
        0.1875, -0.1875, 7.25, -7.25, 7.5, -7.5, 0.0, 0.0, 0.0, 0.0,
        1e-5, -1e-5, 0.42, -0.42, 3.14,
    ], dtype=np.float32)
    for arr in (edge, rng.standard_normal((128, 97)).astype(np.float32)):
        c4 = T0.quantizar_mxfp4_e2m1(arr, use_fast_c=True)
        p4 = T0.quantizar_mxfp4_e2m1(arr, use_fast_c=False)
        assert c4["packed"] == p4["packed"]
        assert c4["scales"] == p4["scales"]

        c6 = T0.quantizar_mxfp6_e2m3(arr, return_cos=True, use_fast_c=True)
        p6 = T0.quantizar_mxfp6_e2m3(arr, return_cos=True, use_fast_c=False)
        assert c6["packed"] == p6["packed"]
        assert c6["scales"] == p6["scales"]
        assert abs(c6["cos"] - p6["cos"]) < 1e-12


def test_ultra214_and_ultra165_profile_specs_and_storage_layout():
    u214 = SC.profile_spec("ultra214")
    assert u214["id"] == "ultra214"
    assert u214["H_super"] == 16
    assert u214["K_bases"] == 16
    assert u214["M_residual"] == 880
    assert u214["tcsd_rank"] == 192
    assert u214["tail"] == 0
    assert u214["factor_codec"] == "mxfp4"
    assert u214["tier0_banda01_bf16_rans"] is True
    assert u214["tier0_banda2_mxfp6"] is True
    assert u214["tier0_min_cos"] == pytest.approx(0.995)
    assert u214["hot_gib"] == pytest.approx(86.1)
    assert u214["cold_gib"] == pytest.approx(127.6)

    assert SC.profile_spec("ultra-214")["id"] == "ultra214"
    u165 = SC.profile_spec("ultra165")
    assert u165["id"] == "ultra-165"
    assert u165["tcsd_rank"] == 128
    assert SC.profile_spec("72gib")["factor_codec"] == "tcsd"

    assert SL.profile_info("ultra214")["id"] == "ultra214"
    assert SL.profile_info("ultra165")["id"] == "ultra-165"
    assert MUI.resumo_meta_perfil("ultra214")["hot_gib"] == pytest.approx(86.1)
    assert MUI.resumo_meta_perfil("ultra214")["cold_gib"] == pytest.approx(127.6)


def test_ultra214_tier0_banda01_bf16_lossless_and_banda2_mxfp6_zero_mxfp4(tmp_path):
    rng = np.random.default_rng(7)
    sh_path = tmp_path / "layer.safetensors"
    tensors = {
        # Banda 0 -> BF16-rANS lossless
        "language_model.model.layers.1.block_sparse_moe.gate.weight": (
            "BF16", [64, 128], _f32_to_bf16_bytes(rng.standard_normal((64, 128)).astype(np.float32)),
        ),
        "language_model.model.layers.1.input_layernorm.weight": (
            "BF16", [128], _f32_to_bf16_bytes(rng.standard_normal(128).astype(np.float32)),
        ),
        "language_model.model.layers.1.self_attention_res_proj.weight": (
            "BF16", [64, 128], _f32_to_bf16_bytes(rng.standard_normal((64, 128)).astype(np.float32)),
        ),
        "language_model.model.layers.3.self_attn.indexer.wq_b.weight": (
            "BF16", [64, 128], _f32_to_bf16_bytes(rng.standard_normal((64, 128)).astype(np.float32)),
        ),
        # Banda 1 -> BF16-rANS lossless (embed_tokens, lm_head, Gated DSA L3, L0 dense mlp)
        "language_model.model.embed_tokens.weight": (
            "BF16", [64, 128], _f32_to_bf16_bytes(rng.standard_normal((64, 128)).astype(np.float32)),
        ),
        "language_model.lm_head.weight": (
            "BF16", [64, 128], _f32_to_bf16_bytes(rng.standard_normal((64, 128)).astype(np.float32)),
        ),
        "language_model.model.layers.3.self_attn.kv_a_proj_with_mqa.weight": (
            "BF16", [64, 128], _f32_to_bf16_bytes(rng.standard_normal((64, 128)).astype(np.float32)),
        ),
        "language_model.model.layers.0.mlp.down_proj.weight": (
            "BF16", [64, 128], _f32_to_bf16_bytes(rng.standard_normal((64, 128)).astype(np.float32)),
        ),
        # Banda 2 -> MXFP6-E2M3 0-MUL (KDA L1 + shared_experts; 0% MXFP4!)
        "language_model.model.layers.1.self_attn.q_proj.weight": (
            "BF16", [64, 128], _f32_to_bf16_bytes(rng.standard_normal((64, 128)).astype(np.float32)),
        ),
        "language_model.model.layers.1.block_sparse_moe.shared_experts.down_proj.weight": (
            "BF16", [64, 128], _f32_to_bf16_bytes(rng.standard_normal((64, 128)).astype(np.float32)),
        ),
    }
    _write_safetensors(sh_path, tensors)
    from axia_forge import hf_stream as HFS
    rd = HFS.StreamingSafetensorsReader(sh_path)
    try:
        for name, (dt, shape, _) in tensors.items():
            L = 3 if ".layers.3." in name else (0 if ".layers.0." in name else 1)
            enc = MTR.comprimir_tier0_tensor(
                {"name": name, "dtype": dt, "shape": shape},
                rd, profile="ultra214", layer_idx=L, is_dsa_layer=(L == 3),
            )
            assert enc["codec"] != "MXFP4-E2M1", f"MXFP4 proibido no Tier-0 ultra214: {name}"
            assert enc["cos"] >= 0.995
            if "q_proj" in name or "shared_experts" in name:
                assert enc["tier"] == "tier0_band2"
                assert enc["codec"] == "MXFP6-E2M3"
            else:
                assert enc["codec"] == "BF16-rANS"
                assert enc["cos"] == 1.0
                if any(k in name for k in ("gate.weight", "layernorm", "res_proj", "indexer")):
                    assert enc["tier"] == "tier0_band0"
                else:
                    assert enc["tier"] == "tier0_band1"
    finally:
        rd.close()


def test_ultra214_layer_budget_enforcement():
    GIB = 1024 ** 3
    # L1 MoE dentro dos limites (Hot <= 1.25, Cold <= 1.75, Total <= 2.85)
    ok = MTR.verificar_orcamento_camada(1, int(0.94 * GIB), int(1.39 * GIB), profile="ultra214")
    assert ok["ok"] is True
    assert ok["profile"] == "ultra214"

    # Viola hot (> 1.25 GiB)
    with pytest.raises(MTR.LayerBudgetError):
        MTR.verificar_orcamento_camada(1, int(1.30 * GIB), int(1.00 * GIB), profile="ultra214")
    # Viola cold (> 1.75 GiB)
    with pytest.raises(MTR.LayerBudgetError):
        MTR.verificar_orcamento_camada(1, int(0.90 * GIB), int(1.80 * GIB), profile="ultra214")
    # Viola total (> 2.85 GiB mesmo com hot<=1.25 e cold<=1.75)
    with pytest.raises(MTR.LayerBudgetError):
        MTR.verificar_orcamento_camada(1, int(1.20 * GIB), int(1.70 * GIB), profile="ultra214")
    # L0 densa permite Hot ate 8 GiB (embed/lm_head/dense MLP BF16)
    ok0 = MTR.verificar_orcamento_camada(0, int(1.60 * GIB), 0, profile="ultra214")
    assert ok0["ok"] is True


def test_ultra214_end_to_end_split_forge_and_engine_reconstruct(tmp_path):
    """Forja streaming ultra214 split Hot/Cold com 0 cauda, MXFP4 r=192 deltas e reconstrucao no KimiV65HybridEngine."""
    rng = np.random.default_rng(1234)
    hot_dir = tmp_path / "hot"
    cold_dir = tmp_path / "cold"
    temp_dir = tmp_path / "temp"
    src_dir = tmp_path / "src"
    src_dir.mkdir(parents=True)

    # 40 especialistas (H=16 super + K=16 base + M=8 deltas MXFP4 -> 0 tail!)
    n_exp = 40
    rows, cols = 64, 64  # packed=(64,32), scale=(64,2)
    t_l0 = {
        "language_model.model.layers.0.self_attn.q_proj.weight": (
            "BF16", [64, 64], _f32_to_bf16_bytes(rng.standard_normal((64, 64)).astype(np.float32)),
        ),
        "language_model.model.layers.0.mlp.down_proj.weight": (
            "BF16", [64, 64], _f32_to_bf16_bytes(rng.standard_normal((64, 64)).astype(np.float32)),
        ),
        "language_model.model.layers.0.input_layernorm.weight": (
            "BF16", [64], _f32_to_bf16_bytes(rng.standard_normal(64).astype(np.float32)),
        ),
    }
    t_l1 = {
        "language_model.model.layers.1.self_attn.q_proj.weight": (
            "BF16", [64, 64], _f32_to_bf16_bytes(rng.standard_normal((64, 64)).astype(np.float32)),
        ),
        "language_model.model.layers.1.block_sparse_moe.gate.weight": (
            "BF16", [64, 64], _f32_to_bf16_bytes(rng.standard_normal((64, 64)).astype(np.float32)),
        ),
        "language_model.model.layers.1.block_sparse_moe.shared_experts.down_proj.weight": (
            "BF16", [64, 64], _f32_to_bf16_bytes(rng.standard_normal((64, 64)).astype(np.float32)),
        ),
    }
    for eid in range(n_exp):
        W = rng.standard_normal((rows, cols)).astype(np.float32) * (1.0 + 0.05 * eid)
        q = T0.quantizar_mxfp4_e2m1(W)
        t_l1[f"language_model.model.layers.1.block_sparse_moe.experts.{eid}.w1.weight_packed"] = (
            "U8", [rows, cols // 2], q["packed"],
        )
        t_l1[f"language_model.model.layers.1.block_sparse_moe.experts.{eid}.w1.weight_scale"] = (
            "U8", [rows, cols // 32], q["scales"],
        )

    s0 = src_dir / "model-00001-of-00002.safetensors"
    s1 = src_dir / "model-00002-of-00002.safetensors"
    _write_safetensors(s0, t_l0)
    _write_safetensors(s1, t_l1)
    wm = {k: s0.name for k in t_l0}
    wm.update({k: s1.name for k in t_l1})
    idx_path = src_dir / "model.safetensors.index.json"
    idx_path.write_text(json.dumps({"metadata": {"total_size": 100000}, "weight_map": wm}), encoding="utf-8")

    res = LF.forjar_local_k31(
        str(idx_path), str(hot_dir),
        profile="ultra214", storage_mode="split", layers="0..1",
        hot_dir=str(hot_dir), cold_dir=str(cold_dir), temp_dir=str(temp_dir),
        schedule="", resume=False, ablate="off", threads=2,
        model="Test/Kimi-Ultra214-Mock", progress_enabled=False,
    )
    assert res["ok"] is True
    assert res["layers_done"] == [0, 1]
    assert Path(res["hot_path"]).exists()
    assert Path(res["cold_path"]).exists()
    assert Path(res["cold_path"]).stat().st_size > 0

    # Verifica recon L1: 0 cauda, H=16 super, K=16 base, 8 deltas slbf_delta_mxfp4
    recon_l1 = json.loads((hot_dir / "Kimi-Ultra214-Mock.reconstruction.L001.json").read_text(encoding="utf-8"))
    counts = recon_l1["counts"]
    assert counts.get("se_mxfp4") == 16
    assert counts.get("slbf_base") == 16
    assert counts.get("slbf_delta_mxfp4") == 8
    assert counts.get("slbf_delta_tcsd", 0) == 0
    assert counts.get("slbf_tail_alpha", 0) == 0
    for ent in recon_l1["entries"]:
        if ent["tier"].startswith("tier0_"):
            assert ent["storage"] == "hot"
            assert ent["codec"] != "MXFP4-E2M1"
            assert float(ent["cosseno"]) >= 0.995
        elif ent["tier"] in ("se_mxfp4", "slbf_base"):
            assert ent["storage"] == "hot"
        elif ent["tier"] == "slbf_delta_mxfp4":
            assert ent["storage"] == "cold"

    # Reconstrucao real no KimiV65HybridEngine (Hot + Cold)
    eng = KE.KimiV65HybridEngine(res["manifest_path"])
    try:
        # Reconstrói um super, uma base e um delta MXFP4
        by_tier: dict[str, int] = {}
        for ent in recon_l1["entries"]:
            if ent.get("proj") == "w1" and ent["tier"] not in by_tier:
                by_tier[ent["tier"]] = int(ent["expert_id"])
        for tier_k in ("se_mxfp4", "slbf_base", "slbf_delta_mxfp4"):
            W_rec = eng.store.reconstruct_expert(1, "w1", by_tier[tier_k])
            assert W_rec.shape == (rows, cols)
            assert np.all(np.isfinite(W_rec))
            assert float(np.linalg.norm(W_rec)) > 0.0
    finally:
        eng.close()
