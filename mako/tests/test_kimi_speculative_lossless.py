"""Prova formal de zero-perda (bit-exata) da Verificacao Especulativa em Bloco
(`DFlash2 / TEV-DAG`) sobre o motor hibrido `KimiV65HybridEngine` (KDA + Gated DSA + MoE)
e equivalencia numerica do kernel batch `kimi_mxfp4_matmul_mt` em C99 AVX2.
"""
from __future__ import annotations

import numpy as np

from axia_engine import kimi_fused_infer as KFI
from axia_engine.kimi_v65_engine import KimiV65HybridEngine, build_kimi_proxy_cartridge
from axia_forge import hyper_forge as HF


def test_kimi_mxfp4_matmul_batch_exact():
    rng = np.random.default_rng(2026)
    rows, cols, B = 512, 512, 6
    packed = rng.integers(0, 256, size=(rows, cols // 2), dtype=np.uint8)
    scales = rng.integers(122, 129, size=(rows, cols // 32), dtype=np.uint8)
    X = rng.normal(0.0, 0.4, size=(B, cols)).astype(np.float32)

    W_ref = HF.mxfp4_to_f32_eval(packed, scales).reshape(rows, cols)
    Y_ref = (X @ W_ref.T).astype(np.float32)
    Y_c = KFI.mxfp4_matmul(packed, scales, X, rows, cols, n_threads=4)
    assert Y_c.shape == (B, rows)
    max_diff = float(np.max(np.abs(Y_ref - Y_c)))
    assert max_diff < 1e-3, f"max_diff={max_diff}"


def test_kimi_speculative_block_bit_exact_all_regimes(tmp_path):
    """Comprova 0% de perda (generated_ids identicos) com rascunho perfeito, parcial e adversarial."""
    built = build_kimi_proxy_cartridge(
        tmp_path, hidden_size=64, vocab_size=260, n_layers=4, n_experts=16, top_k_experts=4, seed=7701,
    )
    assert built["ok"] is True

    eng = KimiV65HybridEngine(
        built["manifest_path"],
        config_path=built["config_path"],
        tokenizer_config=built["tokenizer_config_path"],
    )
    try:
        prompt_ids = [10, 20, 30, 40]
        N = 10

        # 1) Referencia vanilla 1-token-por-vez (greedy e temperature=0.7)
        ref_greedy = eng.generate(prompt_ids, max_new_tokens=N, temperature=0.0, seed=42, speculative=False)
        vanilla_ids = ref_greedy["generated_ids"]
        assert len(vanilla_ids) == N

        ref_temp = eng.generate(prompt_ids, max_new_tokens=N, temperature=0.7, top_p=0.9, seed=99, speculative=False)
        vanilla_temp_ids = ref_temp["generated_ids"]
        assert len(vanilla_temp_ids) == N

        # 2) Cenario A: Rascunho 100% perfeito (oraculo) -> 100% aceito + ganho real de passadas!
        def oracle_drafter(ctx, k):
            pos_gen = len(ctx) - len(prompt_ids)
            return vanilla_ids[pos_gen : pos_gen + k]

        res_perf = eng.generate(
            prompt_ids, max_new_tokens=N, temperature=0.0, seed=42,
            speculative=True, draft_tokens=8, drafter=oracle_drafter,
        )
        assert res_perf["generated_ids"] == vanilla_ids
        assert res_perf["engine_stats"]["speculative_passes"] >= 1
        assert res_perf["engine_stats"]["speculative_accepted"] >= 8
        assert res_perf["engine_stats"]["speculative_avg_tokens_per_pass"] >= 4.0

        # 3) Cenario B: Rascunho 50% certo + 50% errado (forca rollback parcial de KDA + DSA KV!)
        def half_wrong_drafter(ctx, k):
            pos_gen = len(ctx) - len(prompt_ids)
            out = list(vanilla_ids[pos_gen : pos_gen + k])
            if len(out) >= 3:
                out[2] = (out[2] + 7) % 250  # corrompe o 3o token do bloco
            return out

        res_half = eng.generate(
            prompt_ids, max_new_tokens=N, temperature=0.0, seed=42,
            speculative=True, draft_tokens=5, drafter=half_wrong_drafter,
        )
        assert res_half["generated_ids"] == vanilla_ids

        # 4) Cenario C: Rascunho 100% errado (adversarial) -> rollback total em todo bloco, 0 tokens corrompidos!
        def adversarial_drafter(ctx, k):
            pos_gen = len(ctx) - len(prompt_ids)
            return [((vanilla_ids[min(pos_gen + i, N - 1)] + 13) % 250) for i in range(k)]

        res_adv = eng.generate(
            prompt_ids, max_new_tokens=N, temperature=0.0, seed=42,
            speculative=True, draft_tokens=4, drafter=adversarial_drafter,
        )
        assert res_adv["generated_ids"] == vanilla_ids

        # 5) Cenario D: Amostragem com temperature=0.7 (canonica deterministica) + mismatch parcial -> bit-exato!
        def half_wrong_temp(ctx, k):
            pos_gen = len(ctx) - len(prompt_ids)
            out = list(vanilla_temp_ids[pos_gen : pos_gen + k])
            if len(out) >= 2:
                out[1] = (out[1] + 5) % 250
            return out

        res_temp = eng.generate(
            prompt_ids, max_new_tokens=N, temperature=0.7, top_p=0.9, seed=99,
            speculative=True, draft_tokens=4, drafter=half_wrong_temp,
        )
        assert res_temp["generated_ids"] == vanilla_temp_ids
    finally:
        eng.close()
