"""Testes do Bloco 2 v0.6.5 — MXFP6-E2M3/E3M2/T-CSD 0-MUL, GEMM tiled AVX2 e 3-Tier SC-SLBF-Delta."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def test_mx6_kernels_0mul_8192_pares_e_wgsl():
    from axia_engine import mx6_tcsd as MX
    nat = MX.MX6Native()
    assert nat.audit["zero_mul_assembly"] is True and nat.audit["mul_instructions_total"] == 0
    assert nat.audit["avx2_ymm_lines"] > 20
    wg = MX.audit_wgsl_mx6()
    assert wg["zero_mul_wgsl"] is True and wg["mul_ops"] == 0
    assert wg["workgroup_size_64"] is True and wg["lds_lut"] is True and wg["entry_mxfp6"] is True
    # 8.192 pares (E2M3 x BF16): max_abs_diff == 0.0 contra FP64 exato
    res = MX.run_8192_pairs_check(nat)
    assert res["ok"] is True and res["pares_testados"] == 8192 and res["max_abs_diff"] == 0.0 and res["erros"] == 0
    assert res["zero_mul_assembly"] is True and res["wgsl_zero_mul"] is True
    # fórmula E2M3 exata em todos os 64 códigos
    for code in range(64):
        assert nat.e2m3_q8(code) == MX.decode_e2m3_q8(code)
        assert nat.e3m2_q8(code) == MX.decode_e3m2_q8(code)
    # dot de bloco 32 E2M3 e E3M2 (<=2 termos CSD) exatos
    rng = np.random.default_rng(6501)
    for _ in range(10):
        codes = rng.integers(0, 64, size=32)
        acts = rng.integers(-127, 128, size=32, dtype=np.int32)
        blk = MX.pack_codes6(codes)
        assert nat.e2m3_dot_block32(blk, acts) == sum(MX.decode_e2m3_q8(int(c)) * int(a) for c, a in zip(codes, acts))
        assert nat.e3m2_dot_block32(blk, acts) == sum(MX.decode_e3m2_q8(int(c)) * int(a) for c, a in zip(codes, acts))
        # T-CSD ternário {-1,0,+1} + escala E8M0
        trits = rng.integers(0, 3, size=32)
        p = nat.tcsd_pack32(trits)
        ref = sum((1 if int(t) == 1 else -1 if int(t) == 2 else 0) * int(a) for t, a in zip(trits, acts))
        assert nat.tcsd_dot_q(trits, acts) == ref and nat.tcsd_dot32_packed(p, acts) == ref
        assert nat.tcsd_scale_e8m0(ref, 127) == float(ref)
        assert nat.tcsd_scale_e8m0(ref, 130) == float(ref) * 8.0
    assert MX.INT32_HEADROOM > 4.38 and MX.MX6_MAX_S_B >= 489600


def test_gemm_tiled_csr_e_f64_exatos():
    from axia_engine import mx6_tcsd as MX
    nat = MX.MX6Native()
    rng = np.random.default_rng(6502)
    for N, K, T in ((16, 128, 16), (8, 64, 24), (17, 96, 13)):
        codes_mat = rng.integers(0, 64, size=(N, K)).astype(np.uint8)
        packed = b"".join(MX.pack_codes6(codes_mat[n]) for n in range(N))
        acts_T = rng.integers(-50, 51, size=(K, T), dtype=np.int32)
        got = nat.gemm_tiled_i32(packed, acts_T, N, K, T)
        qmat = np.array([[MX.decode_e2m3_q8(int(c)) for c in row] for row in codes_mat], dtype=np.int64)
        ref = qmat @ acts_T.astype(np.int64)
        assert np.array_equal(got.astype(np.int64), ref)
        scales = bytes([127] * (N * (K // 32)))
        gotf = nat.gemm_tiled_f64(packed, scales, acts_T.T.copy(), np.zeros(T, dtype=np.int32), N, K, T)
        assert float(np.max(np.abs(gotf - ref.astype(np.float64) / 8.0))) == 0.0
    # inversão de roteamento CSR (agrupa tokens por especialista)
    eids = rng.integers(0, 8, size=257, dtype=np.int32)
    off, tidx = nat.csr_invert(eids, 8)
    assert int(off[0]) == 0 and int(off[-1]) == len(eids)
    for e in range(8):
        seg = tidx[off[e]:off[e + 1]]
        assert len(seg) == int(np.sum(eids == e))
        assert all(int(eids[int(t)]) == e for t in seg)
    assert sorted(tidx.tolist()) == list(range(len(eids)))


def test_tier0_fwht_rans_mxfp6_mxfp4_e_sc_slbf(tmp_path):
    from axia_forge import sc_slbf_delta as SC, surgical_tier0 as T0
    # FWHT 0-MUL e inversa exata
    assert T0.fwht_source_zero_mul() is True
    x = np.arange(1, 17, dtype=np.int64) * 3
    y = T0.fwht_0mul(x)
    assert np.array_equal(T0.fwht_inverse_0mul(y), x)
    # codecs roundtrip: BF16-rANS lossless, MXFP6-E2M3, MXFP4-E2M1, T-CSD
    rng = np.random.default_rng(6503)
    W = rng.normal(0, 1, size=(8, 16)).astype(np.float32)
    s = T0.codificar_bf16_rans(W)
    assert float(np.max(np.abs(T0.decodificar_bf16_rans(s) - T0.bf16_bits_to_f32(T0.f32_to_bf16_bits(W))))) == 0.0
    q6 = T0.quantizar_mxfp6_e2m3(W); rec6 = T0.decodificar_mxfp6_e2m3(q6)
    assert rec6.shape == W.shape and float(np.max(np.abs(rec6 - W))) < 0.35
    q4 = T0.quantizar_mxfp4_e2m1(W); rec4 = T0.decodificar_mxfp4_e2m1(q4)
    assert rec4.shape == W.shape and float(np.max(np.abs(rec4 - W))) < 0.55
    tcsd = SC.quantizar_tcsd_int8(np.array([0, 1, -1, 7, -7, 120, -127]))
    assert tcsd["codec"] == "T-CSD ternário" and tcsd["zero_mul"] is True and tcsd["termos_csd_max"] <= 8
    # catálogo oficial de perfis (72gib como padrão + ultra214)
    assert set(SC.PROFILES) == {"46.5gib", "64gib", "72gib", "ultra-161", "ultra-165", "ultra214"}
    p72 = SC.profile_spec("72gib")
    assert p72["total_gb"] == 77.3 and p72["tier0_gib"] == 30.30 and p72["H_super"] == 8 and p72["K_bases"] == 14
    assert p72["M_residual"] == 578 and p72["tcsd_rank"] == 64 and p72["tail"] == 296
    assert p72["hot_gib"] == 58.54 and p72["cold_gib"] == 13.48 and p72["meta_gib"] == 0.22 and p72["tail_max_mib"] == 3.5
    assert SC.profile_spec("46.5gib")["M_residual"] == 325 and SC.profile_spec("64gib")["K_bases"] == 12
    assert SC.profile_spec("ultra-161")["M_residual"] == 880 and SC.profile_spec("ultra-165")["tcsd_rank"] == 128
    # Super-Especialistas: a > P99.5 e a > 0.1*a_max
    scores = np.array([1.0] * 200 + [50.0, 80.0, 95.0])
    sup = SC.detectar_super_especialistas(scores)
    assert sup["threshold"] == max(sup["percentil_99_5"], 9.5) and sup["n_super"] >= 1 and 202 in sup["indices"]
    # T-CSD/KL/compressão 3-Tier SC-SLBF-Delta vs REAP duro vs HC-SMoE
    n_exp, m, n, Ktrue = 32, 64, 64, 4
    bases_true = rng.normal(0, 1, size=(Ktrue, m * n)); bases_true /= np.linalg.norm(bases_true, axis=1, keepdims=True)
    alphas = rng.normal(0, 1, size=(n_exp, Ktrue))
    experts = {}
    for e in range(n_exp):
        W = (alphas[e] @ bases_true).reshape(m, n)
        Lr = rng.normal(0, 0.12, size=(m, 2)); Rr = rng.normal(0, 0.12, size=(2, n))
        experts[e] = (W + Lr @ Rr).astype(np.float32)
    sc_map = {e: float(np.linalg.norm(experts[e])) for e in experts}
    comp = SC.SCSLBFDelta("46.5gib")
    info = comp.comprimir(experts, scores=sc_map, r=4)
    assert info["ok"] is True and info["K_bases"] == 7 and info["slots_vivos"] == 896 and info["slots_896_vivos"] is True
    assert info["tail_mib"] < 3.5 and info["tier0"]["banda0_lossless"] is True and info["tier0"]["fwht_zero_mul"] is True
    assert info["tier0"]["total_estimado_gib"] == 26.39
    assert info["bytes"] < info["bytes_raw_bf16"]
    rec = comp.descomprimir()
    assert set(rec) == set(experts) and max(rec[e].shape for e in rec) == (m, n)
    # Gauge fixing remove 3r² parâmetros
    D = rng.normal(size=(16, 16))
    fac = SC.fatorar_residuo(D, 4, q=1, p=8)
    assert fac["gauge"]["parametros_redundantes_removidos"] == 3 * 4 * 4 and fac["rank"] == 4
    assert fac["erro_relativo"] < 1.0 and fac["codec"].startswith("MXFP4")
    # comparação sob orçamento idêntico de bytes
    cmp = SC.comparar_metodos(experts, profile="46.5gib", scores=sc_map, r=4)
    assert cmp["ok"] is True and cmp["venceu_reap_e_hc_smoe"] is True
    met = cmp["metodos"]
    assert met["sc_slbf_delta"]["bytes"] == met["reap_duro"]["bytes"] == met["hc_smoe"]["bytes"]
    assert met["sc_slbf_delta"]["erro_quadratico_relativo"] < met["reap_duro"]["erro_quadratico_relativo"]
    assert met["sc_slbf_delta"]["erro_quadratico_relativo"] < met["hc_smoe"]["erro_quadratico_relativo"]
    assert met["sc_slbf_delta"]["cosseno_saida"] > met["reap_duro"]["cosseno_saida"]
    assert met["sc_slbf_delta"]["cosseno_saida"] > met["hc_smoe"]["cosseno_saida"]
    # recalibração training-free em KL reduz KL
    L = rng.normal(0, 1, size=(128, 8)); tb = rng.normal(0, 0.8, size=8)
    ref = np.exp(L + tb); ref /= ref.sum(axis=1, keepdims=True)
    kl = SC.recalibrar_kl_training_free(L, np.zeros(8), ref)
    assert kl["kl_depois"] < kl["kl_antes"] and kl["training_free"] is True
    # Tier-0 3 bandas (72gib -> 30.30 GiB)
    t0 = T0.particionar_tier0({f"w{i}": experts[i] for i in range(4)}, profile="72gib")
    assert t0["ok"] is True and t0["banda0_lossless"] is True and t0["fwht_zero_mul"] is True
    assert t0["total_estimado_gib"] == 30.3 and len(t0["bandas"]) == 3
