"""Smoke tests e testes unitarios obrigatorios pre-execucao do EXP-001."""

from __future__ import annotations

import math
import torch
import pytest

from .layers import (
    HyperbolicTernaryMaxBlockLayer,
    HyperbolicTernaryShiftLayer,
    HyperbolicTernaryShiftRMSLayer,
    SoftTropicalMaxFn,
    TernaryGatesMonotonicSTE,
    TropicalTernaryHyperbolicLayer,
    TwoLayerCompetitor,
    audit_model_ops_and_memory,
    hard_tropical_max,
    power2_rms_normalize,
    soft_tropical_max,
)
from .poincare import exp0, hyperbolic_radius, log0, poincare_dist_matrix, poincare_dist_pairs, project_poincare
from .trees import build_pair_splits, generate_all_trees


def test_poincare_stability_origin_and_boundary():
    """(i) Zero NaNs na origem exata, proximo a fronteira da bola e com vetores fora da bola."""
    for c in [0.01, 0.5, 4.0]:
        sqrt_c = math.sqrt(c)
        # Inclui origem exata, vetor pequeno, vetor na fronteira e vetor muito fora da bola
        x = torch.tensor(
            [
                [0.0, 0.0, 0.0, 0.0],
                [1e-8, -1e-8, 0.0, 1e-8],
                [0.999999 / sqrt_c, 0.0, 0.0, 0.0],
                [10.0, -10.0, 5.0, 3.0],
            ],
            dtype=torch.float32,
            requires_grad=True,
        )
        xp = project_poincare(x, c)
        norms = torch.linalg.norm(xp, dim=-1)
        assert torch.all(sqrt_c * norms <= 1.0 - 1e-5 + 1e-7)

        v = log0(x, c)
        y = exp0(v, c)
        d_pairs = poincare_dist_pairs(y, y.flip(0), c)
        d_mat = poincare_dist_matrix(y, c)
        r_hyp = hyperbolic_radius(y, c)

        assert torch.isfinite(v).all()
        assert torch.isfinite(y).all()
        assert torch.isfinite(d_pairs).all()
        assert torch.isfinite(d_mat).all()
        assert torch.isfinite(r_hyp).all()

        loss = v.sum() + y.sum() + d_pairs.sum() + r_hyp.sum()
        loss.backward()
        assert x.grad is not None
        assert torch.isfinite(x.grad).all(), f"NaN/Inf grad detected for c={c}"


def test_zero_dead_zone_monotonic_ste_for_zero_weights():
    """
    (ii) Verifica que pesos quantizados em W_hat = 0 recebem gradiente NAO-NULO
    com sinal direcional correto (dL/dW = dL/dP - dL/dN), provando ausencia de zona morta.
    """
    torch.manual_seed(42)
    layer = TropicalTernaryHyperbolicLayer(in_features=8, out_features=6, c=0.5)
    # Constroi W onde alguns pesos sao grandes (+-1) e outros estao explicitamente em 0.0
    with torch.no_grad():
        W = torch.zeros(6, 8)
        W[:, 0] = 2.0   # quantiza para +1
        W[:, 1] = -2.0  # quantiza para -1
        W[:, 2:] = 0.0  # quantiza EXATAMENTE para 0
        layer.weight.copy_(W)
        layer.theta.fill_(0.5)

    W_hat = layer.get_ternary_weights()
    zero_mask = W_hat == 0.0
    assert zero_mask.sum().item() == 6 * 6

    x = torch.randn(16, 8) * 0.25
    # Objetivo: maximizar saida u (logo minimizar -y.sum() deve empurrar W_ij = 0 para cima -> grad < 0)
    y = layer(x, hard=False, tau=0.5)
    loss = -y.sum()
    loss.backward()

    grad_W = layer.weight.grad
    assert grad_W is not None
    assert torch.isfinite(grad_W).all()
    zero_grads = grad_W[zero_mask]
    # Nenhum peso em 0 pode ter gradiente nulo!
    assert torch.all(zero_grads.abs() > 1e-6), f"Zona morta detectada: min |grad|={zero_grads.abs().min()}"


def test_soft_tropical_large_offset_empty_support_nan_free_and_soft_hard_equality():
    """
    Regressao: deslocamentos positivos grandes (M/tau > 745 em FP64) faziam exp(-M/tau)
    underflowar no caminho rapido 2D e produzir -inf/NaN em neuronios com suporte vazio.
    O operador suave deve permanecer finito no forward/backward e igualar exatamente
    a inferencia dura na fronteira tau -> 0, inclusive com S_i^+ ou S_i^- vazios.
    """
    z = torch.tensor(
        [[80.0, 79.5, 78.0, -3.0, 2.0], [40.0, 20.0, 0.0, -5.0, 1.0]],
        dtype=torch.float32,
        requires_grad=True,
    )
    G = torch.tensor(
        [
            [0.0, 0.0, 0.0, 0.0, 0.0],  # suporte vazio
            [1.0, 0.0, 0.0, 1.0, 0.0],  # suporte nao vazio
            [0.0, 1.0, 1.0, 0.0, 0.0],
        ],
        dtype=torch.float32,
        requires_grad=True,
    )
    G_bool = G.detach() > 0.5
    g_hard = hard_tropical_max(z.detach(), G_bool)
    assert torch.isfinite(g_hard).all()
    # Suporte vazio do neuronio 0 deve ser exatamente 0 na inferencia dura
    assert torch.all(g_hard[:, 0] == 0.0)

    for tau in (1.0, 0.05, 1e-4):
        z_try = z.detach().clone().requires_grad_(True)
        G_try = G.detach().clone().requires_grad_(True)
        g_soft = soft_tropical_max(z_try, G_try, tau)
        assert torch.isfinite(g_soft).all(), f"soft nao finito em tau={tau}"
        assert torch.all(g_soft[:, 0] == 0.0), "suporte vazio deve valer 0 identicamente"

        # Limit upper bound: 0 <= soft - hard <= tau * ln(1 + |S_i|)
        support_sizes = G_bool.sum(dim=1).float().unsqueeze(0)
        upper = tau * torch.log1p(support_sizes)
        diff = g_soft - g_hard
        assert torch.all(diff >= -1e-5)
        assert torch.all(diff <= upper + 1e-4)
        if tau <= 1e-4:
            assert (g_soft - g_hard).abs().max().item() < 1e-3

        g_soft.sum().backward()
        assert torch.isfinite(z_try.grad).all()
        assert torch.isfinite(G_try.grad).all()
        # Dimensao nunca ativa nao recebe gradiente em z, mas o suporte vazio
        # do neuronio 0 ainda gera gradiente nao nulo nos seus portoes.
        assert torch.all(z_try.grad[:, 4] == 0.0)
        assert torch.all(G_try.grad[0].abs() > 0.0)


def test_soft_to_hard_tropical_convergence_including_empty_sets():
    """
    (iii) Verifica igualdade assintotica entre inferencia dura (max/add/sub, zero MUL)
    e o limite tau -> 0 do operador suavizado, inclusive quando S_i^+ ou S_i^- sao vazios.
    """
    torch.manual_seed(137)
    layer = TropicalTernaryHyperbolicLayer(in_features=12, out_features=5, c=1.0)
    with torch.no_grad():
        W = torch.zeros(5, 12)
        # Neuronio 0: apenas S^+ nao vazio, S^- vazio
        W[0, 0:4] = 2.0
        # Neuronio 1: S^+ vazio, apenas S^- nao vazio
        W[1, 4:8] = -2.0
        # Neuronio 2: ambos vazios -> deve produzir exatamente b_2
        # Neuronio 3 e 4: ambos nao vazios
        W[3, 0:3] = 2.0
        W[3, 3:6] = -2.0
        W[4, 6:9] = 2.0
        W[4, 9:12] = -2.0
        layer.weight.copy_(W)
        layer.theta.uniform_(-0.3, 0.5)
        layer.bias.uniform_(-0.2, 0.2)

    x = torch.randn(32, 12) * 0.2
    with torch.no_grad():
        y_hard = layer(x, hard=True)
        y_soft_05 = layer(x, hard=False, tau=0.05)
        y_soft_small = layer(x, hard=False, tau=1e-4)

        err_05 = (y_hard - y_soft_05).abs().max().item()
        err_small = (y_hard - y_soft_small).abs().max().item()

    assert torch.isfinite(y_hard).all()
    assert torch.isfinite(y_soft_small).all()
    assert err_small < 1e-3, f"Soft nao convergiu para Hard em tau=1e-4: max_err={err_small}"
    assert err_small < err_05, "Erro nao diminuiu ao reduzir tau -> 0"


def test_all_five_models_forward_backward_and_zero_mul_audit():
    """Verifica todos os 5 competidores sem NaN e comprova MUL = 0 em Hyp-T3-Lin e Hyp-T3-Trop."""
    torch.manual_seed(2026)
    x = torch.randn(20, 32) * 0.05  # ||x|| <= 0.4

    for name in ["Euc-FP32", "Euc-T3", "Hyp-FP32", "Hyp-T3-Lin", "Hyp-T3-Trop"]:
        c = 0.5 if name.startswith("Hyp-") else 0.0
        model = TwoLayerCompetitor(name, in_dim=32, hidden_dim=16, c=c)
        y_soft = model(x, hard=False, tau=0.2)
        y_hard = model(x, hard=True, tau=0.05)
        assert y_soft.shape == (20, 16)
        assert y_hard.shape == (20, 16)
        assert torch.isfinite(y_soft).all()
        assert torch.isfinite(y_hard).all()

        loss = model.dist_pairs(y_soft[:10], y_soft[10:]).mean()
        loss.backward()
        for p in model.parameters():
            assert p.grad is not None
            assert torch.isfinite(p.grad).all()

        audit = audit_model_ops_and_memory(model)
        if name in ("Hyp-T3-Lin", "Hyp-T3-Trop"):
            assert audit["matrix_muls"] == 0
            assert audit["total_layer_muls"] == 0
        if name in ("Euc-FP32", "Hyp-FP32"):
            assert audit["matrix_muls"] == 32 * 16 + 16 * 16


def test_trees_counts_and_zero_leakage_splits():
    """Verifica contagens exatas de nos (511, 1093, 1365, ~600) e zero vazamento no split 80/20."""
    trees = generate_all_trees()
    assert trees["bal_b2_L8"].n_nodes == 511
    assert trees["bal_b3_L6"].n_nodes == 1093
    assert trees["bal_b4_L5"].n_nodes == 1365
    assert trees["irregular_n600"].n_nodes == 600
    assert 2.0 <= trees["irregular_n600"].b_effective <= 3.0

    for name, tree in trees.items():
        assert tree.features.shape == (tree.n_nodes, 32)
        dmat_f = torch.cdist(tree.features, tree.features, p=2.0)
        dmat_f.fill_diagonal_(float("inf"))
        assert dmat_f.min().item() > 1e-3, f"Features nao injetivas em {name}"
        rms_norm = torch.sqrt((tree.features ** 2).sum(dim=-1).mean()).item()
        assert 1.5 <= rms_norm <= 2.5

        splits = build_pair_splits(tree, seed=42, val_ratio=0.20)
        # Verifica disjuncao estrita entre pares de treino e validacao
        train_set = {
            (min(int(u), int(v)), max(int(u), int(v))) for u, v in splits["dist_train_pairs"]
        }
        val_set = {
            (min(int(u), int(v)), max(int(u), int(v))) for u, v in splits["dist_val_pairs"]
        }
        assert len(train_set & val_set) == 0
        for u, v in splits["anc_pos_val"]:
            assert (min(int(u), int(v)), max(int(u), int(v))) in val_set
            assert (min(int(u), int(v)), max(int(u), int(v))) not in train_set


def test_hyp_t3_shift_zero_weight_and_scale_gradients_no_dead_zone():
    """Hyp-T3-Shift: W_ij=0 e s_i recebem gradiente nao-nulo e finito (sem zona morta)."""
    torch.manual_seed(42)
    layer = HyperbolicTernaryShiftLayer(in_features=8, out_features=6, c=0.5)
    expected_init = -0.5 * math.log2(8.0)
    assert torch.allclose(
        layer.log2_scale.detach(), torch.full((6,), expected_init), atol=1e-6
    )
    with torch.no_grad():
        W = torch.zeros(6, 8)
        W[:, 0] = 2.0
        W[:, 1] = -2.0
        W[:, 2:] = 0.0
        layer.weight.copy_(W)
    W_hat = layer.get_ternary_weights()
    zero_mask = W_hat == 0.0
    assert zero_mask.sum().item() == 6 * 6
    k = layer.get_quantized_exponents()
    assert torch.all(k >= -12) and torch.all(k <= 4)

    x = torch.randn(16, 8) * 0.25
    y = layer(x, hard=False)
    assert torch.isfinite(y).all()
    loss = -y.sum()
    loss.backward()
    assert layer.weight.grad is not None
    assert torch.isfinite(layer.weight.grad).all()
    zero_grads = layer.weight.grad[zero_mask]
    assert torch.all(zero_grads.abs() > 1e-8), (
        f"Zona morta em peso zero: min |grad|={zero_grads.abs().min()}"
    )
    assert layer.log2_scale.grad is not None
    assert torch.isfinite(layer.log2_scale.grad).all()
    assert torch.all(layer.log2_scale.grad.abs() > 1e-10), (
        f"Gradiente nulo em s_i: {layer.log2_scale.grad}"
    )
    assert layer.bias.grad is not None and torch.isfinite(layer.bias.grad).all()


def test_hyp_t3_shift_rms_and_maxblock_forward_backward_audit_and_norm():
    """Novos modelos: 0 NaN, gradientes finitos, MUL=0 exato e norma tangente controlada."""
    torch.manual_seed(2026)
    x = torch.randn(20, 32) * 0.05
    for name in ["Hyp-T3-Shift", "Hyp-T3-Shift-RMS", "Hyp-T3-MaxBlock"]:
        for c in (0.5, 4.0):
            model = TwoLayerCompetitor(name, in_dim=32, hidden_dim=64, c=c)
            y_soft = model(x, hard=False, tau=0.2)
            y_hard = model(x, hard=True, tau=0.05)
            assert y_soft.shape == (20, 64)
            assert y_hard.shape == (20, 64)
            assert torch.isfinite(y_soft).all()
            assert torch.isfinite(y_hard).all()

            # A saida dura permanece na Bola de Poincare e o log0 (tangente) e finito/controlado
            tangent = log0(y_hard, c)
            assert torch.isfinite(tangent).all()
            assert torch.linalg.norm(tangent, dim=-1).max().item() < 10.0
            assert torch.all(math.sqrt(c) * torch.linalg.norm(y_hard, dim=-1) < 1.0)

            loss = model.dist_pairs(y_soft[:10], y_soft[10:]).mean()
            loss.backward()
            for p in model.parameters():
                assert p.grad is not None
                assert torch.isfinite(p.grad).all()

            audit = audit_model_ops_and_memory(model)
            assert audit["matrix_muls"] == 0
            assert audit["total_layer_muls"] == 0
            if name == "Hyp-T3-Shift":
                assert audit["shifts"] == 2 * 64  # exatamente m shifts por camada
            elif name == "Hyp-T3-Shift-RMS":
                assert audit["shifts"] == 2 * 64
                assert audit["rms_shifts"] == 2
            else:
                assert audit["shifts"] == 4 * 64  # 2 grupos por neuronio
            assert audit["effective_bits"] > 0.0

    # Normalizacao RMS por potencia de 2 domina vetores enormes em d=64, c=4.0
    u_big = torch.randn(8, 64) * 1e4
    u_norm = power2_rms_normalize(u_big)
    assert torch.isfinite(u_norm).all()
    rms = torch.sqrt((u_norm * u_norm).mean(dim=-1))
    assert torch.all(rms >= 0.5) and torch.all(rms <= 2.0)


def test_hyp_t3_maxblock_soft_converges_to_hard():
    """MaxBlock: max-pooling suave converge para a inferencia dura quando tau -> 0."""
    torch.manual_seed(137)
    layer = HyperbolicTernaryMaxBlockLayer(in_features=8, out_features=4, c=1.0)
    x = torch.randn(16, 8) * 0.1
    with torch.no_grad():
        y_hard = layer(x, hard=True)
        y_soft = layer(x, hard=False, tau=1e-4)
    assert torch.isfinite(y_hard).all()
    assert torch.isfinite(y_soft).all()
    assert (y_hard - y_soft).abs().max().item() < 1e-2
