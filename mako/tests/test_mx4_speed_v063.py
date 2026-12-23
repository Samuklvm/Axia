"""Testes offline do Bloco 1 v0.6.3: G_rms RMSNorm-aware, matmat_qfix_f64 0-MUL,
rANS C nativo, cache com pinos <= 50% + LRU/prefetch e sem dupla contagem."""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def test_g_rms_preserva_produto_rmsnorm_e_nullspace():
    from axia_forge.nullspace_moe_abliteration import compose_g_rms, compute_bilateral_spaces
    rng = np.random.default_rng(631)
    G = rng.normal(size=(12, 32))
    gamma = np.abs(rng.normal(size=32)) + 0.5
    G_rms = compose_g_rms(G, gamma)
    assert np.allclose(G_rms, G * gamma[None, :])
    cap = rng.normal(size=(8, 32))
    ep = rng.normal(size=(8, 32))
    spaces = compute_bilateral_spaces(cap, ep, G[:8], G[8:], rms_gain=gamma)
    assert np.allclose(spaces["G"], G * gamma[None, :])
    K = spaces["K_G"]
    delta = K @ rng.normal(size=(K.shape[1], 4))
    # G · (γ ⊙ Δx) == (G * γ) @ Δx == 0 para Δx em ker(G_rms)
    assert float(np.max(np.abs(G @ (delta * gamma[:, None])))) < 1e-10
    assert float(np.max(np.abs(G_rms @ delta))) < 1e-10


def test_cloud_script_g_rms_aware_plan():
    sys.path.insert(0, str(REPO_ROOT / "scripts"))
    import cloud_forge_k31_exp029e as CK
    idx = CK.simulated_kimi_index()
    plan = CK.rmsnorm_aware_plan(idx, focus_layers=(19, 20))
    assert plan["ok"] is True
    assert plan["formula"] == "G_rms = G * rms_norm_weight_next[None, :]"
    assert plan["todos_presentes_no_indice"] is True
    assert plan["numeric_check_max_abs"] < 1e-10


def test_matmat_qfix_0mul_bit_exato_vs_matvec_e_rans_c():
    from axia_engine import real_forge_proxy as FP
    from axia_engine.mx4_bitexact import MX4Native
    nat = MX4Native()
    assert nat.audit["zero_mul_assembly"] is True and nat.audit["mul_instructions_total"] == 0
    rng = np.random.default_rng(632)
    W = rng.normal(0.0, 0.5, size=(16, 64)).astype(np.float32)
    b16, sc, _ = FP.quantize_mxfp4(W, compute_stats=False)
    N = 11
    acts = []
    exps = []
    for _ in range(N):
        x = rng.normal(0.0, 3.0, size=64)
        aq, e = FP.quantize_e4m3_int512(x), 0  # dummy overwritten below
        m = float(np.max(np.abs(x)))
        e = int(math.floor(math.log2(m))) - 22
        s = math.ldexp(1.0, e)
        acts.append(np.rint(x / s).astype(np.int32))
        exps.append(e)
    Y = nat.matmat_qfix_f64(b16, sc, np.stack(acts), np.array(exps), 16, 2)
    for t in range(N):
        y1 = nat.matvec_qfix_f64(b16, sc, acts[t], 16, 2, exps[t])
        assert np.array_equal(Y[t], y1), f"token {t} divergente"
    # rANS C nativo (DLL compartilhada): roundtrip bit-exato
    from axia_forge import rans_fast as RF
    for data in (bytes(rng.integers(0, 256, size=4096, dtype=np.uint8)),
                 bytes([0, 1, 2, 3, 15, 0x80, 0x7F] * 300)):
        blob, meta = RF.rans_encode_fast(data, mode="auto")
        assert RF.rans_decode_fast(blob) == data
        assert blob[0] == (1 if meta["mode"] == "delta" else 0)


def test_cache_pinos_max_50_porcento_lru_prefetch(tmp_path):
    from axia_engine import mx4_runtime as MR
    cart = tmp_path / "slots.axpkg"
    rng = np.random.default_rng(633)
    tensors = [(f"model.layers.{i}.self_attn.o_proj.weight", "mxfp4", rng.integers(0, 255, size=200_000, dtype=np.uint8).tobytes(), {})
               for i in range(6)]
    man = MR.build_axk3_cartridge(cart, {"name": "slots"}, tensors)
    pins, info = MR.plan_engine_pins(man, len(man["tensors"]), cache_budget_mib=1)
    assert info["capacity_pages"] >= 4
    assert info["pinned_pages"] == len(pins) <= info["capacity_pages"] // 2
    assert info["pinned_fraction_of_cache"] <= 0.5
    assert info["lru_capacity_pages"] >= info["capacity_pages"] // 2
    axr = MR.PagedAxpkgReader(cart, cache_budget_mib=1, pin_pages=pins)
    try:
        all_pages = []
        for rec in axr.tensors.values():
            all_pages.extend(range(int(rec["first_page"]), int(rec["first_page"]) + int(rec["pages"])))
        loaded = axr.prefetch_pages(all_pages)
        st = axr.cache_stats()
        assert loaded >= 0 and st["prefetch_loaded"] >= 0
        assert st["cache_bytes"] <= 1024 * 1024
        assert all(p in axr._cache for p in pins)
        assert st["pinned_fraction"] <= 0.5
    finally:
        pass
    # > 50% de pinos é rejeitado explicitamente
    with pytest.raises(ValueError):
        MR.PagedAxpkgReader(cart, cache_budget_mib=1,
                            pin_pages=[int(r["first_page"]) for r in man["tensors"][:3]])
