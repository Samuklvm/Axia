"""Smoke tests obrigatorios do EXP-002 (Hyp-T3-Loop)."""

from __future__ import annotations

import math

import torch

from .exp001_bridge import exp0, quantize_ternary
from .layers_loop import (
    HypT3LoopModel,
    audit_competitor_ops_and_memory,
    audit_loop_ops_and_memory,
    build_competitor,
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
