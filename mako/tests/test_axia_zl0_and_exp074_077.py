"""Testes unitarios & validacao EXP-074..EXP-077 do Codec Zero-Descarte Axia-ZL0,
Orcamento Corrigido 1.511 MiB (KDA 100% RAM) e Cartuchos .axed75 (Bloco 3).
"""
from __future__ import annotations

import ctypes
import hashlib
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from axia_engine.g35_memory_budget import (
    audit_shannonic_wgsl,
    simulate_isomoe_cpu_igpu_shannonic_replay,
    verify_g35_memory_budget,
)
from axia_forge.axia_zl0 import (
    AXED75_MAGIC,
    brevis_2d_grammar_compress,
    brevis_2d_grammar_decompress,
    build_default_luts,
    build_zl0_dll,
    chained_nncp_0mul_predict_e2m1,
    classify_zl0_regime,
    load_zl0_dll,
    make_orthogonal_axed75_cartridge,
    mdm_oc_merge_and_unmerge_exact,
    wreath_mdl_align_blocks32,
    wreath_mdl_unalign_blocks32,
    zl0_compress_bf16,
    zl0_compress_e2m1,
    zl0_decompress_bf16,
    zl0_decompress_e2m1,
    Axed75Cartridge,
)


def test_zl0_c99_dll_zero_mul_and_all_exact_bijections():
    """EXP-074: 0 MUL no assembly + 16/16 E2M1 + 65.536/65.536 BF16 + RWH4 + Givens + Wavelet 5/3."""
    info = build_zl0_dll(force=True)
    assert info["zero_mul_assembly"] is True and info["mul_div_instructions_total"] == 0
    lib = load_zl0_dll(force=True)
    assert int(lib.axzl0_axed75_header_size()) == 128

    # 1. 16/16 codigos E2M1 (incl. +0 e -0)
    nibs = np.arange(16, dtype=np.uint8)
    q = np.zeros(16, dtype=np.int32)
    rec = np.zeros(16, dtype=np.uint8)
    lib.axzl0_phi4_batch_fwd(
        nibs.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
        q.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
        ctypes.c_size_t(16),
    )
    lib.axzl0_phi4_batch_inv(
        q.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
        rec.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
        ctypes.c_size_t(16),
    )
    assert np.array_equal(nibs, rec)

    # 2. Exaustivo 65.536/65.536 padroes BF16 (incl. subnormais, NaN, -0)
    all_bf16 = np.arange(65536, dtype=np.uint16)
    keys = np.zeros(65536, dtype=np.uint16)
    bf_rec = np.zeros(65536, dtype=np.uint16)
    lib.axzl0_ulpack_phi16_batch_fwd(
        all_bf16.ctypes.data_as(ctypes.POINTER(ctypes.c_uint16)),
        keys.ctypes.data_as(ctypes.POINTER(ctypes.c_uint16)),
        ctypes.c_size_t(65536),
    )
    lib.axzl0_ulpack_phi16_batch_inv(
        keys.ctypes.data_as(ctypes.POINTER(ctypes.c_uint16)),
        bf_rec.ctypes.data_as(ctypes.POINTER(ctypes.c_uint16)),
        ctypes.c_size_t(65536),
    )
    assert np.array_equal(all_bf16, bf_rec)

    # 3. [RWH]_4 em 10.000 quartetas (SHA-256 exato)
    rng = np.random.default_rng(74)
    q_orig = rng.integers(-10000, 10000, size=40000, dtype=np.int32)
    q_buf = q_orig.copy()
    lib.axzl0_rwh4_batch_fwd(q_buf.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)), ctypes.c_size_t(10000))
    lib.axzl0_rwh4_batch_inv(q_buf.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)), ctypes.c_size_t(10000))
    assert hashlib.sha256(q_buf.tobytes()).hexdigest() == hashlib.sha256(q_orig.tobytes()).hexdigest()

    # 4. Par completo Givens lifting fwd + inv em 100.000 pares
    u_orig = rng.integers(-50000, 50000, size=100000, dtype=np.int32)
    v_orig = rng.integers(-50000, 50000, size=100000, dtype=np.int32)
    u, v = u_orig.copy(), v_orig.copy()
    lib.axzl0_givens_batch_fwd(u.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
                               v.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
                               ctypes.c_size_t(100000), ctypes.c_uint8(3), ctypes.c_uint8(2))
    lib.axzl0_givens_batch_inv(u.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
                               v.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
                               ctypes.c_size_t(100000), ctypes.c_uint8(3), ctypes.c_uint8(2))
    assert np.array_equal(u, u_orig) and np.array_equal(v, v_orig)

    # 5. Wavelet 5/3 inteiro reversivel 0-MUL
    w_orig = rng.integers(-5000, 5000, size=2048, dtype=np.int32)
    w_buf = w_orig.copy()
    lib.axzl0_wavelet53_fwd(w_buf.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)), ctypes.c_size_t(2048))
    lib.axzl0_wavelet53_inv(w_buf.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)), ctypes.c_size_t(2048))
    assert np.array_equal(w_buf, w_orig)


def test_zl0_arith_split1_fix_pq_zero_and_defensive_clamp():
    """Valida o fix critico split1 >= 1 em pq == 0 e clamp defensivo [0..4095] nas LUTs."""
    lib = load_zl0_dll()
    luts = build_default_luts()
    # Forcar propositalmente split_lut_16[rq][0] = 0 para provar que o clamp C99 impede degeneracao!
    for rq in range(32):
        luts.split_lut_16[rq][0] = 0
        luts.split_lut_16[rq][63] = 65535

    rng = np.random.default_rng(999)
    n = 4096
    bits = rng.integers(0, 2, size=n, dtype=np.uint8)
    # Incluir extremos p12=0 (pq=0), p12=4095 (pq=63) e valor fora da faixa 60000 (clamp defensivo!)
    probs = rng.choice(np.array([0, 1, 63, 2048, 4095, 60000], dtype=np.uint16), size=n)
    buf = np.zeros(n * 2 + 256, dtype=np.uint8)
    nbits = int(lib.axzl0_arith_encode_bits_0mul(
        ctypes.byref(luts),
        bits.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
        probs.ctypes.data_as(ctypes.POINTER(ctypes.c_uint16)),
        ctypes.c_size_t(n),
        buf.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
        ctypes.c_size_t(buf.size),
    ))
    assert nbits > 0 and nbits != ctypes.c_size_t(-1).value
    dec = np.zeros(n, dtype=np.uint8)
    rc = int(lib.axzl0_arith_decode_bits_0mul(
        ctypes.byref(luts),
        buf.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
        ctypes.c_size_t(nbits),
        probs.ctypes.data_as(ctypes.POINTER(ctypes.c_uint16)),
        ctypes.c_size_t(n),
        dec.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
    ))
    assert rc == 0 and np.array_equal(bits, dec)


def test_zl0_wreath_mdl_brevis_and_e2m1_bf16_roundtrip():
    """EXP-074/075: Wreath Product MDL (96x32), Brevis 2D, Chained-NNCP e SHA-256 bit-exato."""
    rng = np.random.default_rng(75)
    # Wreath Product W_neu (96 blocos x 32)
    ref = rng.integers(0, 16, size=(96, 32), dtype=np.uint8)
    perm = rng.permutation(96)
    tgt = ref[perm].copy()
    tgt[:, ::2] ^= 0x08  # flip sinais
    al = wreath_mdl_align_blocks32(tgt, ref)
    unaligned = wreath_mdl_unalign_blocks32(al["aligned_nibs"], al["perm_groups"], al["perm_inner"], al["sign_flips"])
    assert hashlib.sha256(unaligned.tobytes()).hexdigest() == hashlib.sha256(tgt.tobytes()).hexdigest()

    # Brevis 2D grammar roundtrip
    mat = np.tile(rng.integers(0, 16, size=(4, 8), dtype=np.uint8), (8, 8))
    mat[3, 5] ^= 1
    gr = brevis_2d_grammar_compress(mat)
    assert gr["dict_size"] == 2
    assert np.array_equal(brevis_2d_grammar_decompress(gr), mat)

    # E2M1 + Chained-NNCP bit-exato SHA-256
    base = rng.integers(0, 16, size=(1, 1024), dtype=np.uint8)
    experts = np.repeat(base, 16, axis=0)
    # 5% de divergencias reais
    mask = rng.random(experts.shape) < 0.05
    experts[mask] = (experts[mask] + 1) & 0x0F
    pred = chained_nncp_0mul_predict_e2m1(experts)
    enc = zl0_compress_e2m1(experts, pred)
    dec = zl0_decompress_e2m1(enc["payload"], enc["total_bits"], pred)
    assert hashlib.sha256(dec.tobytes()).hexdigest() == enc["orig_sha256"]
    assert enc["bpw"] < 0.85

    # BF16 ULPack bit-exato SHA-256
    bf_pred = rng.integers(0x3C00, 0x4200, size=4096, dtype=np.uint16)
    bf_orig = (bf_pred.astype(np.int32) + rng.integers(-2, 3, size=4096)).astype(np.uint16)
    benc = zl0_compress_bf16(bf_orig, bf_pred)
    bdec = zl0_decompress_bf16(benc["payload"], benc["total_bits"], bf_pred)
    assert hashlib.sha256(bdec.tobytes()).hexdigest() == benc["orig_sha256"]
    assert benc["bpw"] < 4.5
    reg = classify_zl0_regime(enc["bpw"], benc["bpw"])
    assert reg["beats_g2_rans_1213_gib"] is True


def test_g35_memory_budget_shannonic_wgsl_and_axed75_exp076_077():
    """EXP-076 + EXP-077: Orcamento 1.511 MiB (KDA 207 MiB 100% RAM), Vega7 WGSL 0-MUL e 10 .axed75."""
    mem = verify_g35_memory_budget()
    assert mem["ok"] is True
    assert mem["total_mib"] == 1511.0
    assert mem["headroom_mib"] == 25.0
    assert mem["kda"]["total_kda_mib"] == 207.0 and mem["kda"]["ssd_swap_bytes"] == 0

    wgsl = audit_shannonic_wgsl()
    assert wgsl["zero_mul_wgsl"] is True and wgsl["zero_div_wgsl"] is True and wgsl["workgroup_size_64"] is True

    iso = simulate_isomoe_cpu_igpu_shannonic_replay(n_tiles=16)
    assert iso["ok"] is True and iso["cpu_igpu_divergences"] == 0 and iso["router_flips"] == 0
    assert iso["p0p1_mcts_k32_tok_s"] >= 1000.0
    assert iso["roofline"]["R5"]["vega7_hybrid_gibs"] >= 20.0

    # EXP-077: 10 cartuchos ortogonais .axed75 <= 160 KiB, SHA-256 bit-exato + MDM-OC unmerge diff == 0
    sizes_kib = []
    carts = []
    for i in range(1, 11):
        c, packed = make_orthogonal_axed75_cartridge(i, f"domain_{i:02d}")
        kib = len(packed) / 1024.0
        sizes_kib.append(kib)
        assert kib <= 160.0, f"Cartucho {i} excedeu 160 KiB: {kib:.2f} KiB"
        unpacked = Axed75Cartridge.unpack_axed75(packed, domain_name=c.domain_name)
        assert hashlib.sha256(unpacked.raw_canonical_bytes()).hexdigest() == hashlib.sha256(c.raw_canonical_bytes()).hexdigest()
        assert unpacked.null_leakage_norm <= 1e-4
        carts.append(unpacked)

    # Ortogonalidade exata entre pares de cartuchos
    for i in range(10):
        for j in range(i + 1, 10):
            dot = int(np.dot(carts[i].ortho_tcsd_ternary[:10000].astype(np.int32),
                             carts[j].ortho_tcsd_ternary[:10000].astype(np.int32)))
            assert dot == 0

    # MDM-OC unmerge reversivel exato (diff == 0)
    base_w = np.arange(4096, dtype=np.int32)
    deltas = [c.ortho_tcsd_ternary[:4096].astype(np.int32) * 16 for c in carts[:4]]
    mdm = mdm_oc_merge_and_unmerge_exact(base_w, deltas, [0, 1, 2, 3])
    assert mdm["ok"] is True and mdm["max_diff"] == 0
    assert mdm["sha256_before"] == mdm["sha256_after_unmerge"]
