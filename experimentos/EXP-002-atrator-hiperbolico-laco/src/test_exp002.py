"""Smoke tests obrigatorios do EXP-002 (Hyp-T3-Loop)."""

from __future__ import annotations

import math

import pytest
import torch

from .exp001_bridge import exp0, quantize_ternary
from .layers_loop import (
    HypT3LoopModel,
    audit_competitor_ops_and_memory,
    audit_loop_ops_and_memory,
    build_competitor,
)
from .layers_run02 import (
    HypT3AttractorModel,
    audit_attractor_ops_and_memory,
    audit_competitor_ops_and_memory_run02,
    build_competitor_run02,
    corrected_relative_delta_l1,
)

LAMBDA = 4.0


def test_loop_no_nan_forward_backward_r32_and_norm_bound_extreme_inputs():
    torch.manual_seed(42)
    model = HypT3LoopModel(in_dim=32, hidden_dim=16, c=0.5, n_iters=8, damping_p=2)
    x_extremo = torch.randn(24, 32) * 1e4
    x_extremo[0] = 1e4
    x_extremo[1] = -1e4
    x_extremo[2] = 0.0
    with torch.no_grad():
        for hard in (True, False):
            traj = model.forward_trajectory(
                x_extremo, hard=hard, n_iters=32, collect_states=True
            )
            states = traj["states"]
            assert len(states) == 33
            for h in states:
                assert torch.isfinite(h).all()
                assert h.abs().max().item() <= LAMBDA + 1e-5
            assert torch.isfinite(traj["h"]).all()
            y = exp0(traj["h"], model.c)
            assert torch.isfinite(y).all()
            assert torch.all(math.sqrt(model.c) * torch.linalg.norm(y, dim=-1) < 1.0)
            for dlt in traj["delta_l1"]:
                assert torch.isfinite(dlt).all()
            for nrm in traj["norm_inf"]:
                assert torch.isfinite(nrm).all()
                assert nrm.item() <= LAMBDA + 1e-5

    # Backward com gradiente atraves de R=32 iteracoes compartilhadas
    model.train()
    x_b = torch.randn(12, 32) * 0.2
    traj = model.forward_trajectory(x_b, hard=False, n_iters=32, collect_states=False)
    y = exp0(traj["h"], model.c)
    loss = (y * y).sum() + 0.1 * (traj["h"] * traj["h"]).sum()
    loss.backward()
    for p in model.parameters():
        assert p.grad is not None
        assert torch.isfinite(p.grad).all()


def test_loop_norm_bound_d32_c4_extreme():
    torch.manual_seed(137)
    model = HypT3LoopModel(in_dim=32, hidden_dim=32, c=4.0, n_iters=8, damping_p=2)
    with torch.no_grad():
        x = torch.sign(torch.randn(10, 32)) * 1e6
        traj = model.forward_trajectory(x, hard=True, n_iters=32, collect_states=True)
        assert all(torch.isfinite(h).all() for h in traj["states"])
        assert max(h.abs().max().item() for h in traj["states"]) <= LAMBDA + 1e-5
        assert traj["h"].abs().max().item() <= LAMBDA + 1e-5


def test_loop_strict_zero_mul_audit_and_iso_memory_vs_static():
    for d, kb_expected in ((16, 0.3011), (32, 0.7066)):
        loop = build_competitor("Hyp-T3-Loop-R8", hidden_dim=d, c=0.5)
        audit_loop = audit_loop_ops_and_memory(loop)
        assert audit_loop["matrix_muls"] == 0
        assert audit_loop["scalar_muls"] == 0
        assert audit_loop["total_layer_muls"] == 0
        assert audit_loop["shifts_projection"] == d
        assert audit_loop["shifts_core"] == 8 * d
        assert audit_loop["shifts_damping"] == 8 * d
        assert audit_loop["total_shifts"] == d * (1 + 2 * 8)
        assert audit_loop["stopping_l1_ops_per_step"]["multiplications"] == 0
        assert audit_loop["stopping_l1_ops_per_step"]["divisions"] == 1
        assert abs(audit_loop["effective_kb"] - kb_expected) < 1e-3

        static = build_competitor("Hyp-T3-Shift-Static", hidden_dim=d, c=0.5)
        audit_static = audit_competitor_ops_and_memory(static)
        assert audit_static["total_layer_muls"] == 0
        assert audit_loop["effective_bits"] == audit_static["effective_bits"]

        loop_r1 = HypT3LoopModel(in_dim=32, hidden_dim=d, c=0.5, n_iters=1)
        audit_r1 = audit_loop_ops_and_memory(loop_r1)
        assert audit_r1["effective_bits"] == audit_loop["effective_bits"]


def test_loop_core_zero_weight_gradients_nonzero_and_finite():
    torch.manual_seed(2026)
    model = HypT3LoopModel(in_dim=32, hidden_dim=16, c=0.5, n_iters=4, damping_p=2)
    with torch.no_grad():
        W = torch.zeros(16, 16)
        W[:, 0] = 5.0
        W[:, 1] = -5.0
        W[:, 2:] = 0.0
        model.shift_core.weight.copy_(W)
    W_hat, _ = quantize_ternary(model.shift_core.weight.detach())
    zero_mask = W_hat == 0.0
    assert int(zero_mask.sum().item()) == 16 * 14
    x = torch.randn(32, 32) * 0.3
    traj = model.forward_trajectory(x, hard=False, n_iters=4, collect_states=False)
    y = exp0(traj["h"], model.c)
    loss = (y * y).sum()
    loss.backward()
    assert model.shift_core.weight.grad is not None
    assert torch.isfinite(model.shift_core.weight.grad).all()
    zero_grads = model.shift_core.weight.grad[zero_mask]
    assert torch.all(zero_grads.abs() > 1e-8), (
        f"Zona morta no nucleo: min |grad|={zero_grads.abs().min().item()}"
    )
    assert model.shift_in.weight.grad is not None
    assert torch.isfinite(model.shift_in.weight.grad).all()
    for layer in (model.shift_in, model.shift_core):
        assert layer.log2_scale.grad is not None
        assert torch.isfinite(layer.log2_scale.grad).all()
        assert torch.all(layer.log2_scale.grad.abs() > 1e-10)


def test_loop_zero_delta_invariance_and_adaptive_stopping():
    torch.manual_seed(7)
    model = HypT3LoopModel(in_dim=32, hidden_dim=16, c=0.25, n_iters=8, damping_p=2)
    model.eval()
    x = torch.randn(20, 32) * 0.5
    with torch.no_grad():
        full = model.infer_adaptive(x, eps=0.0, max_steps=8)
        assert torch.isfinite(full["y"]).all()
        assert torch.all(full["steps"] == 8)
        assert full["core_ops"] > 0

        cache = {"x": x.clone(), "y": full["y"].clone(), "h": full["h"].clone()}
        zero = model.infer_adaptive(x.clone(), eps=0.05, max_steps=8, cache=cache)
        assert zero["delta_x_zero"] is True
        assert int(zero["steps"].sum().item()) == 0
        assert zero["mean_steps"] == 0.0
        assert zero["core_ops"] == 0
        assert zero["core_calls"] == 0
        assert torch.equal(zero["y"], cache["y"])

        changed = model.infer_adaptive(x + 1e-3, eps=0.05, max_steps=8, cache=cache)
        assert changed["delta_x_zero"] is False
        assert changed["core_ops"] > 0
        assert torch.isfinite(changed["y"]).all()

        adaptive = model.infer_adaptive(x, eps=0.05, max_steps=8)
        assert torch.isfinite(adaptive["y"]).all()
        assert adaptive["steps"].min().item() >= 1
        assert adaptive["steps"].max().item() <= 8
        assert 0.0 < adaptive["mean_steps"] <= 8.0


# ---------------------------------------------------------------------------
# Smoke tests obrigatorios da run_02 (Banach, Eq, parada corrigida, zero-delta)
# ---------------------------------------------------------------------------


def test_banach_certificate_extreme_and_random_matrices_strict_lt_1():
    for d in (16, 32):
        for seed in (0, 42, 137, 2026):
            torch.manual_seed(seed)
            model = build_competitor_run02(
                "Hyp-T3-Banach-R8", hidden_dim=d, c=0.5
            )
            # Forca trava ativa com s_i alto e pesos extremos (inclui linhas vazias/cheias).
            with torch.no_grad():
                w = torch.randn(d, d) * 10.0
                w[0] = 0.0
                w[1] = 1e4
                model.shift_core.weight.copy_(w)
                model.shift_core.log2_scale.uniform_(3.0, 8.0)
            cert = model.shift_core.banach_certificate()
            n = cert["n_i"]
            k_eff = cert["k_i_eff"]
            for ni, ki in zip(n, k_eff):
                prod = float(ni) * (2.0 ** float(ki))
                assert prod < 1.0
                assert 2.0 ** float(ki) * float(ni) < 1.0
            assert cert["all_strictly_lt_1"] is True
            assert cert["max_product"] < 1.0
            assert cert["rho_banach"] < 1.0
            audit = audit_competitor_ops_and_memory_run02(model)
            assert audit["total_layer_muls"] == 0
            assert audit["banach_cert_ok"] is True

        # Matriz com muitas linhas nao triviais: checa max_i (2^k_eff * n_i) < 1
        torch.manual_seed(1000 + d)
        model = build_competitor_run02("Hyp-T3-Banach-R8", hidden_dim=d, c=0.5)
        cert = model.shift_core.banach_certificate()
        assert max(cert["row_products"]) < 1.0
        assert all(p < 1.0 for p in cert["row_products"])


def test_banach_contraction_strict_to_r128_with_same_h0_and_mul_zero():
    torch.manual_seed(7)
    d = 32
    model = build_competitor_run02("Hyp-T3-Banach-R8", hidden_dim=d, c=0.25)
    # Cada linha com 31 pesos nao nulos => n_i=31, k_max=-5, L_max=31/32=0.96875,
    # rho=(1+L)/2=0.984375: contracao lenta o suficiente para permanecer estrita em FP32 ate R=128.
    W = torch.full((d, d), 5.0)
    for i in range(d):
        W[i, i] = 0.0
        if i % 2 == 1:
            W[i, (i + 1) % d] = -5.0
    with torch.no_grad():
        model.shift_core.weight.copy_(W)
        model.shift_core.log2_scale.fill_(2.0)
    cert = model.shift_core.banach_certificate()
    assert abs(cert["L_max"] - 31.0 / 32.0) < 1e-7
    assert abs(cert["rho_banach"] - (1.0 + 31.0 / 32.0) / 2.0) < 1e-7
    audit = audit_attractor_ops_and_memory(model, n_iters=128)
    assert audit["total_layer_muls"] == 0

    with torch.no_grad():
        h0 = torch.clamp(torch.randn(2, d) * 0.5, -2.0, 2.0)
        hx = torch.clamp(torch.randn(2, d), -1.0, 1.0)
        hy = torch.clamp(hx + 0.35, -4.0, 4.0)
        d_prev = (hx - hy).abs().max().item()
        assert d_prev > 0.0
        for t in range(1, 129):
            nx = model.step_from_state(hx, h0, hard=True)
            ny = model.step_from_state(hy, h0, hard=True)
            assert torch.isfinite(nx).all() and torch.isfinite(ny).all()
            assert nx.abs().max().item() <= LAMBDA + 1e-5
            assert ny.abs().max().item() <= LAMBDA + 1e-5
            d_new = (nx - ny).abs().max().item()
            assert d_new < d_prev, f"Contracao falhou em t={t}: {d_new} >= {d_prev}"
            d_prev = d_new
            hx, hy = nx, ny
        assert d_prev < 0.02


def test_corrected_delta_nonsingular_at_origin_tau0_1():
    h_prev = torch.zeros(4)
    h_prev[0] = 1e-5
    assert abs(float(h_prev.abs().sum().item()) - 1e-5) < 1e-12
    h_new = h_prev.clone()
    h_new[0] += 1e-4
    delta = float(corrected_relative_delta_l1(h_prev, h_new, tau0=1.0).item())
    # Numerador = 1e-4; denominador = max(1e-5, 1.0) = 1.0 => delta = 1e-4.
    assert delta <= 1e-4 + 1e-8
    assert delta >= 0.0
    assert delta < 0.01
    # A formula antiga explodiria (~9.09e0):
    delta_old = 1e-4 / (1e-5 + 1e-6)
    assert delta_old > 1.0

    # Na trajetoria real, no proximo da origem nao gera delta artificial explosivo.
    torch.manual_seed(11)
    model = build_competitor_run02("Hyp-T3-Banach-R8", hidden_dim=16, c=0.25)
    model.eval()
    with torch.no_grad():
        out = model.infer_adaptive_corrected(
            torch.zeros(3, 32), eps=0.05, max_steps=8, return_details=True
        )
        # Sempre ha pelo menos 1 delta por no; valores finitos e limitados.
        for dlt in out["deltas"]:
            assert torch.isfinite(dlt).all()
            assert dlt.max().item() < 2.0 * LAMBDA * model.hidden_dim


def test_run02_nan_iso_memory_gradients_and_zero_delta():
    for variant_name in ("Hyp-T3-Banach-R4", "Hyp-T3-Banach-R8", "Hyp-T3-Eq-R4", "Hyp-T3-Eq-R8"):
        for d, kb_expected in ((16, 0.3011), (32, 0.7066)):
            torch.manual_seed(2026)
            model = build_competitor_run02(variant_name, hidden_dim=d, c=0.5)
            audit = audit_competitor_ops_and_memory_run02(model)
            assert audit["total_layer_muls"] == 0
            assert audit["matrix_muls"] == 0 and audit["scalar_muls"] == 0
            assert audit["effective_kb"] == pytest.approx(kb_expected, abs=1e-3)
            static = build_competitor("Hyp-T3-Shift-Static", hidden_dim=d, c=0.5)
            audit_static = audit_competitor_ops_and_memory(static)
            assert audit["effective_bits"] == audit_static["effective_bits"]
            assert audit["stopping_l1_ops_per_step"]["multiplications"] == 0
            if variant_name.startswith("Hyp-T3-Banach"):
                assert audit["banach_cert_ok"] is True

            # 0 NaN em forward/backward com entradas extremas e R=128
            x_ext = torch.randn(8, 32) * 1e4
            x_ext[0] = 1e4
            x_ext[1] = -1e4
            x_ext[2] = 0.0
            with torch.no_grad():
                traj = model.forward_trajectory(
                    x_ext, hard=True, n_iters=128, collect_states=False
                )
                assert torch.isfinite(traj["h"]).all()
                assert traj["h"].abs().max().item() <= LAMBDA + 1e-5
                for v in traj["delta_l1"]:
                    assert torch.isfinite(v)
                y_ext = exp0(traj["h"], model.c)
                assert torch.isfinite(y_ext).all()
            model.train()
            x_b = torch.randn(16, 32) * 0.3
            y_b = model(x_b, hard=False, n_iters=min(model.n_iters, 4))
            loss = (y_b * y_b).sum()
            loss.backward()
            for p in model.parameters():
                assert p.grad is not None
                assert torch.isfinite(p.grad).all()

            # Gradiente vivo para pesos em 0 e para k_i (inclusive com trava ativa).
            model2 = build_competitor_run02(variant_name, hidden_dim=d, c=0.5)
            with torch.no_grad():
                W = torch.zeros(d, d)
                W[:, 0] = 5.0
                W[:, 1] = -5.0
                model2.shift_core.weight.copy_(W)
            W_hat, _ = quantize_ternary(model2.shift_core.weight.detach())
            zero_mask = W_hat == 0.0
            assert int(zero_mask.sum().item()) == d * (d - 2)
            model2.train()
            traj2 = model2.forward_trajectory(
                x_b, hard=False, n_iters=model2.n_iters, collect_states=False
            )
            loss2 = (exp0(traj2["h"], model2.c) ** 2).sum()
            loss2.backward()
            assert model2.shift_core.weight.grad is not None
            assert torch.isfinite(model2.shift_core.weight.grad).all()
            zero_grads = model2.shift_core.weight.grad[zero_mask]
            assert torch.all(zero_grads.abs() > 1e-8)
            assert model2.shift_core.log2_scale.grad is not None
            assert torch.isfinite(model2.shift_core.log2_scale.grad).all()
            assert torch.all(model2.shift_core.log2_scale.grad.abs() > 1e-10)

            # Zero-delta: cache hit -> 0 ops de nucleo e saida identica.
            model.eval()
            with torch.no_grad():
                xg = torch.randn(12, 32) * 0.5
                full = model.infer_adaptive_corrected(xg, eps=0.0, max_steps=8)
                assert full["core_ops"] > 0
                cache = {"x": xg.clone(), "y": full["y"].clone(), "h": full["h"].clone()}
                zero = model.infer_adaptive_corrected(
                    xg.clone(), eps=0.05, max_steps=8, cache=cache
                )
                assert zero["delta_x_zero"] is True
                assert int(zero["steps"].sum().item()) == 0
                assert zero["core_ops"] == 0 and zero["core_calls"] == 0
                assert torch.equal(zero["y"], cache["y"])
                changed = model.infer_adaptive_corrected(
                    xg + 1e-3, eps=0.05, max_steps=8, cache=cache
                )
                assert changed["delta_x_zero"] is False
                assert changed["core_ops"] > 0
                ad = model.infer_adaptive_corrected(xg, eps=0.05, max_steps=8)
                assert torch.isfinite(ad["y"]).all()
                assert ad["steps"].min().item() >= 1
                assert ad["steps"].max().item() <= 8
