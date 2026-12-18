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
from .layers_run03 import (
    RADIAL_BITS,
    audit_banach_nl_ops_and_memory,
    build_competitor_run03,
    shift_leaky_relu,
)
from .train_run03 import normalized_equilibrium_loss
from .layers_run04 import (
    CSD2_BITS,
    CSD2RadialReadout,
    HypT3SparseBanachModel,
    SparseCSDBanachCore,
    audit_sparse_csd_ops_and_memory,
    build_competitor_run04,
    shift_sat,
)
from .train_run04 import (
    _geom_loss_from_y,
    build_train_strata,
    gromov_alignment_loss,
    sample_stratified_batch,
)
from .layers_run05 import (
    ISO_CSD_BITS,
    S5,
    S7,
    HypT3SparseBanachIsoCSDModel,
    IsoCSDScalarReadout,
    audit_isocsd_ops_and_memory,
    build_competitor_run05,
)
from .train_run05 import sample_stratified_batch_v5
from .layers_run06 import (
    ISO16_BITS,
    ISO16_TABLE,
    STATIC_V6,
    ISO16_REPR,
    HypT3FWHTBanachIso16Model,
    IsoCSD16Readout,
    audit_fwht_isocsd16_ops_and_memory,
    build_competitor_run06,
    fwht_permute_blocks,
    _fwht16_scaled,
)
from .train_run06 import sample_stratified_batch_v6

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


# ---------------------------------------------------------------------------
# Smoke tests obrigatorios da run_03 (Shift-LeakyReLU, Banach-NL, L_eq normalizada)
# ---------------------------------------------------------------------------


def test_shift_leaky_relu_lipschitz_exact_and_zero_mul():
    # Forward exato: z>=0 -> z; z<0 -> ldexp(z,-2) = 0.25*z
    z = torch.tensor([-4.0, -1e-6, -0.5, -0.01, 0.0, 0.3, 3.0, 1e6], dtype=torch.float64)
    out = shift_leaky_relu(z)
    ref = torch.where(z >= 0, z, torch.ldexp(z, torch.tensor(-2, dtype=torch.int32)))
    assert torch.equal(out, ref)
    assert torch.allclose(out[z < 0], 0.25 * z[z < 0])
    assert torch.allclose(out[z >= 0], z[z >= 0])

    # Lipschitz exatamente 1: 0 <= |sigma(x)-sigma(y)| <= |x-y|
    torch.manual_seed(11)
    x = torch.randn(4000, dtype=torch.float64) * 5.0
    y = torch.randn(4000, dtype=torch.float64) * 5.0
    din = (x - y).abs()
    dout = (shift_leaky_relu(x) - shift_leaky_relu(y)).abs()
    assert torch.all(dout <= din + 1e-12)
    # atinge 1 (ambos positivos): sigma(x)-sigma(y)=x-y
    xp = torch.tensor([1.0, 2.5], dtype=torch.float64)
    yp = torch.tensor([2.0, 0.5], dtype=torch.float64)
    assert torch.allclose((shift_leaky_relu(xp) - shift_leaky_relu(yp)).abs(), (xp - yp).abs())
    # no ramo negativo a inclinacao e exatamente 1/4
    xn = torch.tensor([-3.0, -1.0], dtype=torch.float64)
    yn = torch.tensor([-1.0, -0.2], dtype=torch.float64)
    ratio = ((shift_leaky_relu(xn) - shift_leaky_relu(yn)).abs() / (xn - yn).abs())
    assert torch.allclose(ratio, torch.full_like(ratio, 0.25))

    # Gradiente: 1 em z>0; 0.25 (via ldexp) em z<0; zero multiplicacoes no grafo
    zg = torch.tensor([-2.0, -0.5, 0.5, 2.0], requires_grad=True)
    shift_leaky_relu(zg).sum().backward()
    assert torch.allclose(zg.grad, torch.tensor([0.25, 0.25, 1.0, 1.0]))

    # Auditoria de operacoes/memoria: MUL=0 e iso-memoria exata em d=16/32
    for d, kb in ((16, 0.3011), (32, 0.7066)):
        nl = build_competitor_run03("Hyp-T3-Banach-NL-R8", hidden_dim=d, c=0.25)
        audit_nl = audit_banach_nl_ops_and_memory(nl)
        assert audit_nl["matrix_muls"] == 0
        assert audit_nl["scalar_muls"] == 0
        assert audit_nl["total_layer_muls"] == 0
        assert audit_nl["sigma_shift_cmps"] == d * 8
        assert audit_nl["shifts_activation"] == d * 8
        assert audit_nl["radial_bits"] == 0.0
        assert audit_nl["shifts_output_scale"] == 0
        assert audit_nl["effective_kb"] == pytest.approx(kb, abs=1e-3)
        assert audit_nl["banach_cert_ok"] is True

    nl32 = audit_banach_nl_ops_and_memory(build_competitor_run03("Hyp-T3-Banach-NL-R8", 32, 0.25))
    rad32_model = build_competitor_run03("Hyp-T3-Banach-NL-Rad-R8", 32, 0.25)
    rad32 = audit_banach_nl_ops_and_memory(rad32_model)
    assert rad32["matrix_muls"] == 0 and rad32["scalar_muls"] == 0
    assert rad32["radial_bits"] == RADIAL_BITS == 5.0
    assert rad32["shifts_output_scale"] == 1
    assert rad32["effective_bits"] == nl32["effective_bits"] + 5.0
    assert rad32["effective_kb"] < 0.03 * 24.5
    assert -2 <= rad32["radial_k_out"] <= 2


def test_banach_nl_contraction_preserved_to_r128_zero_nan_mul_zero():
    torch.manual_seed(7)
    d = 32
    model = build_competitor_run03("Hyp-T3-Banach-NL-R8", hidden_dim=d, c=0.25)
    # Mesma construcao do teste run_02: n_i=31 => k_max=-5, L_max=31/32,
    # rho=(1+L)/2=0.984375 (contracao lenta o suficiente para FP32 estrita ate R=128).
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
    assert abs(cert["rho_banach"] - 0.984375) < 1e-7
    audit = audit_banach_nl_ops_and_memory(model, n_iters=128)
    assert audit["total_layer_muls"] == 0

    # Prova de contracao estrita ate R=128 em FP64 (evita o piso de ULP de FP32,
    # que estagna a diferenca em ~7e-7 por volta de t=86, sem violar a contracao).
    import copy

    model64 = copy.deepcopy(model).double()
    with torch.no_grad():
        h0 = torch.clamp(torch.randn(2, d, dtype=torch.float64) * 0.5, -2.0, 2.0)
        hx = torch.clamp(torch.randn(2, d, dtype=torch.float64), -1.0, 1.0)
        hy = torch.clamp(hx + 0.35, -4.0, 4.0)
        d_prev = (hx - hy).abs().max().item()
        assert d_prev > 0.0
        for t in range(1, 129):
            nx = model64.step_from_state(hx, h0, hard=True)
            ny = model64.step_from_state(hy, h0, hard=True)
            assert torch.isfinite(nx).all() and torch.isfinite(ny).all()
            assert nx.abs().max().item() <= LAMBDA + 1e-5
            assert ny.abs().max().item() <= LAMBDA + 1e-5
            d_new = (nx - ny).abs().max().item()
            assert d_new < d_prev, f"Contracao NL falhou em t={t}: {d_new} >= {d_prev}"
            d_prev = d_new
            hx, hy = nx, ny
        assert d_prev < 0.02

    # 0 NaN e limite de norma em entradas extremas ate R=128 (hard e soft)
    torch.manual_seed(17)
    x_ext = torch.randn(10, 32) * 1e4
    x_ext[0] = 1e4
    x_ext[1] = -1e4
    x_ext[2] = 0.0
    with torch.no_grad():
        for hard in (True, False):
            traj = model.forward_trajectory(x_ext, hard=hard, n_iters=128, collect_states=False)
            assert torch.isfinite(traj["h"]).all()
            assert traj["h"].abs().max().item() <= LAMBDA + 1e-5
            for v in traj["delta_l1"]:
                assert torch.isfinite(v)
            y = model.decode(traj["h"], hard=hard)
            assert torch.isfinite(y).all()
    # gradiente atraves do laco NL (R=8) sem NaN
    model.train()
    x_b = torch.randn(12, 32) * 0.3
    y_b = model(x_b, hard=False)
    loss = (y_b * y_b).sum()
    loss.backward()
    for p in model.parameters():
        assert p.grad is not None
        assert torch.isfinite(p.grad).all()
    assert model.shift_core.log2_scale.grad is not None
    assert torch.all(model.shift_core.log2_scale.grad.abs() > 1e-12)

    # NL-Rad: mesmo certificado de Banach no estado h; saida radial finita e MUL=0
    torch.manual_seed(23)
    rad = build_competitor_run03("Hyp-T3-Banach-NL-Rad-R8", hidden_dim=16, c=0.5)
    with torch.no_grad():
        tr = rad.forward_trajectory(torch.randn(12, 32) * 3.0, hard=True, n_iters=128)
        assert torch.isfinite(tr["h"]).all()
        assert tr["h"].abs().max().item() <= LAMBDA + 1e-5
        yr = rad.decode(tr["h"], hard=True)
        assert torch.isfinite(yr).all()
        assert torch.all(math.sqrt(rad.c) * torch.linalg.norm(yr, dim=-1) < 1.0)


def test_normalized_eq_loss_scale_invariance_and_stopgrad():
    # 1) Invariante a escala para ||h||_1 >> 1 (encolher pela metade NAO
    #    reduz a penalidade pela metade, ao contrario da forma nao normalizada)
    h_R = torch.tensor([[100.0, 120.0, 80.0]], dtype=torch.float64)
    h_prev = h_R * 0.9
    L_full = normalized_equilibrium_loss(h_R, h_prev)
    L_half = normalized_equilibrium_loss(0.5 * h_R, 0.5 * h_prev)
    ratio = float((L_half / L_full).item())
    assert abs(ratio - 1.0) < 0.02, f"L_eq nao invariante a escala: ratio={ratio}"
    old_full = (h_R - h_prev).abs().sum(dim=-1).mean()
    old_half = (0.5 * h_R - 0.5 * h_prev).abs().sum(dim=-1).mean()
    assert abs(float((old_half / old_full).item()) - 0.5) < 1e-9

    # 2) gradiente analitico prova stopgrad no denominador:
    #    d/dh_R,j [ sum|h_R-h_prev| / (stopgrad(||h_R||_1)+1) ] = sign(diff_j)/den
    a = torch.tensor([[2.0, 3.0, 4.0, 5.0]], dtype=torch.float64, requires_grad=True)
    b = torch.tensor([[1.0, 2.0, 1.0, 4.0]], dtype=torch.float64)
    loss = normalized_equilibrium_loss(a, b)
    den_expected = float(a.detach().abs().sum().item()) + 1.0
    num_expected = float((a.detach() - b).abs().sum().item())
    assert abs(float(loss.item()) - num_expected / den_expected) < 1e-12
    loss.backward()
    expected_grad = torch.full_like(a, 1.0 / den_expected)
    assert torch.allclose(a.grad, expected_grad, atol=1e-12)
    # se o denominador nao fosse stopgrad, o gradiente incluiria -num*sum/den^2
    non_sg_grad_j = 1.0 / den_expected - num_expected * 1.0 / (den_expected ** 2)
    assert abs(float(a.grad[0, 0].item()) - non_sg_grad_j) > 1e-8

    # 3) encolher h pela metade nao reduz falsamente o gradiente (norma grande:
    #    |grad(0.5 h)| = 1/(0.5||h||+1) ~ 2x |grad(h)| > |grad(h)|)
    a1 = torch.tensor([[100.0, 120.0, 80.0]], requires_grad=True)
    normalized_equilibrium_loss(a1, a1.detach() * 0.9).backward()
    a2 = torch.tensor([[50.0, 60.0, 40.0]], requires_grad=True)
    normalized_equilibrium_loss(a2, a2.detach() * 0.9).backward()
    g1 = float(a1.grad.abs().mean().item())
    g2 = float(a2.grad.abs().mean().item())
    assert g2 >= 0.9 * g1, f"gradiente encolheu com a norma: g1={g1}, g2={g2}"
    assert normalized_equilibrium_loss(a1.detach(), a1.detach()).item() == 0.0

# ---------------------------------------------------------------------------
# Smoke tests obrigatorios da run_04 (Shift-Sat, Sparse-CSD-Banach, CSD-2, vazamento)
# ---------------------------------------------------------------------------


def test_shift_sat_odd_lipschitz_exact_zero_mul():
    # Valor de referencia exato: clip(z,-1,1) + 2^-2 (z - clip(z,-1,1))
    z = torch.tensor(
        [-4.0, -1.5, -1.0, -0.3, 0.0, 0.3, 1.0, 1.5, 4.0, 1e6], dtype=torch.float64
    )
    out = shift_sat(z)
    zc = torch.clamp(z, -1.0, 1.0)
    ref = zc + torch.ldexp(z - zc, torch.tensor(-2, dtype=torch.int32))
    assert torch.equal(out, ref)
    # Paridade estrita em todos os pontos, inclusive extremos
    assert torch.equal(shift_sat(-z), -out)
    assert float(out[4].item()) == 0.0

    # 1-Lipschitz exata: |sigma(x)-sigma(y)| <= |x-y|; atinge 1 dentro de [-1,1]
    torch.manual_seed(11)
    x = torch.randn(4000, dtype=torch.float64) * 4.0
    y = torch.randn(4000, dtype=torch.float64) * 4.0
    din = (x - y).abs()
    dout = (shift_sat(x) - shift_sat(y)).abs()
    assert torch.all(dout <= din + 1e-12)
    xp = torch.tensor([0.2, -0.7], dtype=torch.float64)
    yp = torch.tensor([0.9, -0.1], dtype=torch.float64)
    assert torch.allclose((shift_sat(xp) - shift_sat(yp)).abs(), (xp - yp).abs())
    # Ramo externo: inclinacao exata 1/4 (via bit-shift), por paridade
    xo = torch.tensor([2.0, 5.0], dtype=torch.float64)
    yo = torch.tensor([1.2, 1.0], dtype=torch.float64)
    ratio = (shift_sat(xo) - shift_sat(yo)).abs() / (xo - yo).abs()
    assert torch.allclose(ratio, torch.full_like(ratio, 0.25))

    # Gradiente: 1 em |z|<=1; 1/4 fora; zero multiplicacoes
    zg = torch.tensor([-2.0, -0.5, 0.5, 2.0], requires_grad=True)
    shift_sat(zg).sum().backward()
    assert torch.allclose(zg.grad, torch.tensor([0.25, 1.0, 1.0, 0.25]))

    # Auditoria: MUL=0 e operacoes da ativacao (clip+sub+ldexp+add) contabilizadas
    for model_name in (
        "Hyp-T3-SparseBanach3-Sat-CSD-R8",
        "Hyp-T3-SparseBanach7-Sat-CSD-R8",
    ):
        model = build_competitor_run04(model_name, hidden_dim=32, c=0.25)
        audit = audit_sparse_csd_ops_and_memory(model)
        assert audit["matrix_muls"] == 0
        assert audit["scalar_muls"] == 0
        assert audit["total_layer_muls"] == 0
        assert audit["shifts_input_sat"] == 32
        assert audit["shifts_core_sat"] == 32 * 8
        assert "sigma_sat_ops_note" in audit


def test_sparse_csd_banach_popcount_le_k_banach_and_contraction_r128():
    import copy

    for K, model_name in (
        (3, "Hyp-T3-SparseBanach3-Sat-CSD-R8"),
        (7, "Hyp-T3-SparseBanach7-Sat-CSD-R8"),
    ):
        for d in (16, 32):
            for seed in (0, 42, 2026):
                torch.manual_seed(seed)
                model = build_competitor_run04(model_name, hidden_dim=d, c=0.5)
                # Pesos extremos/aleatorios + atenuacao fora da faixa: trava deve valer sempre.
                with torch.no_grad():
                    model.core.weight.copy_(torch.randn(d, d) * 10.0)
                    model.core.weight[0] = 0.0
                    model.core.weight[1] = 1e4
                    model.core.m_soft.uniform_(-5.0, 8.0)
                W_hat = model.core.hard_gates()[2]
                popcounts = (W_hat.abs() > 0.5).sum(dim=1)
                assert int(popcounts.max().item()) <= K
                cert = model.core.banach_certificate()
                assert cert["all_strictly_lt_1"] is True
                assert cert["max_product"] <= 15.0 / 16.0 + 1e-9
                assert cert["max_product"] < 1.0
                assert cert["rho_banach"] < 1.0
                assert all(p <= 15.0 / 16.0 + 1e-9 for p in cert["row_products"])
                audit = audit_sparse_csd_ops_and_memory(model, n_iters=128)
                assert audit["total_layer_muls"] == 0
                assert audit["banach_cert_ok"] is True
                assert audit["popcount_max"] <= K

        # Contracao estrita ate R=128 em FP64 com Shift-Sat + clip (nunca NaN)
        torch.manual_seed(7 + K)
        d = 32
        model = build_competitor_run04(model_name, hidden_dim=d, c=0.25)
        with torch.no_grad():
            model.core.m_soft.zero_()
            if K == 7:
                # Forca n_i=6 (L_i=15/16, rho=31/32) para contracao lenta e estrita
                # ate R=128 em FP64, acima do piso de ULP.
                W = torch.full((d, d), 5.0)
                W[:, 6:] = 0.0
                for i in range(d):
                    if i % 2 == 1:
                        W[i, 1] = -5.0
                model.core.weight.copy_(W)
        if K == 7:
            cert_test = model.core.banach_certificate()
            assert cert_test["max_product"] <= 15.0 / 16.0 + 1e-9
        model64 = copy.deepcopy(model).double()
        with torch.no_grad():
            h0 = torch.clamp(torch.randn(2, d, dtype=torch.float64) * 0.5, -2.0, 2.0)
            hx = torch.clamp(torch.randn(2, d, dtype=torch.float64), -1.0, 1.0)
            hy = torch.clamp(hx + 0.35, -4.0, 4.0)
            d_prev = (hx - hy).abs().max().item()
            assert d_prev > 0.0
            for t in range(1, 129):
                nx = model64.step_from_state(hx, h0, hard=True)
                ny = model64.step_from_state(hy, h0, hard=True)
                assert torch.isfinite(nx).all() and torch.isfinite(ny).all()
                assert nx.abs().max().item() <= LAMBDA + 1e-5
                assert ny.abs().max().item() <= LAMBDA + 1e-5
                d_new = (nx - ny).abs().max().item()
                assert d_new < d_prev, f"K={K} contracao falhou em t={t}: {d_new} >= {d_prev}"
                d_prev = d_new
                hx, hy = nx, ny
            assert d_prev < 0.02

        # 0 NaN e limite de norma com entradas extremas ate R=128; gradiente finito
        torch.manual_seed(17 + K)
        model32 = build_competitor_run04(model_name, hidden_dim=32, c=0.25)
        x_ext = torch.randn(10, 32) * 1e4
        x_ext[0] = 1e4
        x_ext[1] = -1e4
        x_ext[2] = 0.0
        with torch.no_grad():
            for hard in (True, False):
                traj = model32.forward_trajectory(x_ext, hard=hard, n_iters=128)
                assert torch.isfinite(traj["h"]).all()
                assert traj["h"].abs().max().item() <= LAMBDA + 1e-5
                for v in traj["delta_l1"]:
                    assert torch.isfinite(v)
                y = model32.decode(traj["h"], hard=hard)
                assert torch.isfinite(y).all()
        model32.train()
        model32.set_readout_quant_beta(0.5)
        x_b = torch.randn(12, 32) * 0.3
        y_b = model32(x_b, hard=False)
        loss = (y_b * y_b).sum()
        loss.backward()
        for p in model32.parameters():
            assert p.grad is not None
            assert torch.isfinite(p.grad).all()
        # STE: pesos fora do Top-K tambem recebem gradiente (fluxo vivo)
        W_hat = model32.core.hard_gates()[2]
        zero_mask = W_hat.abs() < 0.5
        if int(zero_mask.sum().item()) > 0:
            assert torch.all(model32.core.weight.grad[zero_mask].abs() > 1e-10)


def test_csd2_per_coordinate_two_shifts_one_add_mul0_and_memory_budget():
    for d, kb_expected in ((16, 0.3089), (32, 0.7222)):
        model = build_competitor_run04("Hyp-T3-SparseBanach3-Sat-CSD-R8", hidden_dim=d, c=0.25)
        audit = audit_sparse_csd_ops_and_memory(model)
        assert audit["matrix_muls"] == 0 and audit["scalar_muls"] == 0
        assert audit["total_layer_muls"] == 0
        assert audit["csd2_bits"] == CSD2_BITS * d == 7.0 * d
        assert audit["readout_csd2_ops"]["shifts"] == 2 * d
        assert audit["readout_csd2_ops"]["adds_subs"] == d
        assert audit["readout_csd2_ops"]["muls"] == 0
        assert audit["readout_csd2_ops"]["per_coordinate"] == {
            "shifts": 2, "adds_subs": 1, "muls": 0
        }

    model32 = build_competitor_run04("Hyp-T3-SparseBanach3-Sat-CSD-R8", hidden_dim=32, c=0.25)
    audit32 = audit_sparse_csd_ops_and_memory(model32)
    expected_bits = (
        2048 * 1.67 + 2 * 32 * 32.0 + 32 * 5.0 + 32 * 2.0 + 32 * 7.0
    )
    assert abs(audit32["effective_bits"] - expected_bits) < 1e-6
    assert abs(audit32["effective_bits"] - 5916.16) < 1e-6
    assert abs(audit32["effective_kb"] - 0.7222) < 1e-4
    assert audit32["bits_pct_vs_euc64"] < 3.2
    assert abs(audit32["bits_pct_vs_euc64"] - 2.9477) < 1e-2
    assert audit32["banach_cert_ok"] is True

    # Forward duro exato: alpha_j = 2^k1 + s * 2^(k1-dk) via ldexp (sem MUL)
    rd = CSD2RadialReadout(dim=4, c=0.25, k1_init=1.0, dk_init=2.0, s_init=1.0)
    h = torch.tensor([[0.5, -0.25, 1.0, 2.0]], dtype=torch.float64)
    expected = torch.ldexp(h, torch.tensor(1)) + torch.ldexp(
        h, torch.tensor(-1)
    )  # k1-dk = -1; s=+1
    assert torch.allclose(rd.scale_hard(h), expected, atol=1e-12)
    with torch.no_grad():
        rd.k1_soft.fill_(-2.0)
        rd.dk_soft.fill_(1.0)
        rd.s_soft.fill_(-1.0)
    # alpha = 2^-2 - 2^-3 = 1/8
    expected2 = torch.ldexp(h, torch.tensor(-2)) - torch.ldexp(h, torch.tensor(-3))
    assert torch.allclose(rd.scale_hard(h), expected2, atol=1e-12)


def test_stratified_sampling_and_gromov_zero_validation_leakage():
    from .exp001_bridge import generate_all_trees, build_pair_splits

    tree = generate_all_trees()["bal_b2_L8"]
    splits = build_pair_splits(tree, seed=42, val_ratio=0.20)
    # Prova de independencia do split de validacao: remove chaves de val e
    # as funcoes de amostragem/Gromov continuam funcionando.
    splits_train_only = {
        k: splits[k]
        for k in ("dist_train_pairs", "anc_pos_train", "anc_neg_train")
    }
    strata = build_train_strata(splits_train_only, tree)

    n_total = 2048
    n_local = int(round(0.30 * n_total))
    n_anc = int(round(0.30 * n_total))
    n_unif = n_total - n_local - n_anc
    assert (n_local, n_anc, n_unif) == (614, 614, 820)
    assert len(strata["local"]["u"]) > 0 and len(strata["anc"]["u"]) > 0
    assert len(strata["uniform"]["u"]) == len(splits["dist_train_pairs"])

    train_unordered = {tuple(sorted(map(int, p))) for p in splits["dist_train_pairs"]}
    train_anc = {(int(u), int(v)) for u, v in splits["anc_pos_train"]}
    val_unordered = {tuple(sorted(map(int, p))) for p in splits["dist_val_pairs"]}
    val_anc_dir = {(int(u), int(v)) for u, v in splits["anc_pos_val"]}
    val_anc_undir = {tuple(sorted(p)) for p in val_anc_dir}

    g = torch.Generator().manual_seed(7)
    for _ in range(5):
        batch = sample_stratified_batch(strata, n_total=n_total, generator=g)
        assert batch["u"].shape == (n_total,)
        assert batch["v"].shape == (n_total,)
        assert batch["dist"].shape == (n_total,)
        assert batch["lca"].shape == (n_total,)
        for i in range(n_total):
            u, v = int(batch["u"][i]), int(batch["v"][i])
            key_u = tuple(sorted((u, v)))
            assert (key_u in train_unordered) or ((u, v) in train_anc)
            assert key_u not in val_unordered
            assert (u, v) not in val_anc_dir
            assert key_u not in val_anc_undir
            assert u != v

    # Gromov: usa estritamente o lote de treino; gradiente finito e nao nulo
    torch.manual_seed(5)
    model = build_competitor_run04("Hyp-T3-SparseBanach3-Sat-CSD-R8", hidden_dim=16, c=0.25)
    model.eval()
    batch = sample_stratified_batch(strata, n_total=256, generator=g)
    y = model(tree.features, hard=True)
    glog = torch.nn.Parameter(torch.tensor(math.log(0.5)))
    loss_grom = gromov_alignment_loss(
        model, y, batch["u"], batch["v"], batch["lca"], strata["depths"], glog
    )
    assert torch.isfinite(loss_grom) and float(loss_grom.item()) >= 0.0
    loss_grom.backward()
    assert glog.grad is not None and torch.isfinite(glog.grad).all()
    assert float(glog.grad.abs().item()) > 1e-12

    # Termo _geom_loss_from_y com lote de treino nao depende de chaves de validacao
    labels = torch.cat([torch.ones(32), torch.zeros(32)]).float()
    b2 = sample_stratified_batch(strata, n_total=256, generator=g)
    loss_geom = _geom_loss_from_y(
        model, y, b2["u"], b2["v"], b2["dist"],
        b2["u"][:64], b2["v"][:64], labels,
    )
    assert torch.isfinite(loss_geom)

# ---------------------------------------------------------------------------
# Smoke tests obrigatorios da run_05 (IsoCSD global, K=5/7, bits < 3%)
# ---------------------------------------------------------------------------


def test_isocsd_global_strictly_isotropic_shifts_adds_mul0_and_bits():
    import torch.nn.functional as F

    torch.manual_seed(3)
    u = torch.randn(8, 32, dtype=torch.float64)
    v = torch.randn(8, 32, dtype=torch.float64)
    rd = IsoCSDScalarReadout(dim=32, c=0.25)
    assert abs(rd.hard_alpha_value() - 1.0) < 1e-12  # init neutra alpha=1.0
    combos = [
        (0, 1, 0, 0), (-2, 1, -1, -1), (2, 2, 1, 1),
        (-1, 2, 1, -1), (0, 1, -1, 1), (1, 2, -1, 0),
    ]
    for k1, d1, s1, s2 in combos:
        with torch.no_grad():
            rd.k1_soft.fill_(float(k1))
            rd.d1_soft.fill_(float(d1))
            rd.s1_soft.fill_(float(s1))
            rd.s2_soft.fill_(float(s2))
        alpha = rd.hard_alpha_value()
        assert alpha > 0.0
        su = rd.scale_hard(u)
        sv = rd.scale_hard(v)
        # alpha_iso = 2^k1 + s1 2^(k1-d1) + s2 2^(k1-d1-2) exato via ldexp
        d2 = d1 + 2
        exp_alpha = 2.0 ** k1 + s1 * 2.0 ** (k1 - d1) + s2 * 2.0 ** (k1 - d2)
        assert abs(alpha - exp_alpha) < 1e-12
        assert torch.allclose(su, alpha * u, atol=1e-12)
        assert torch.allclose(sv, alpha * v, atol=1e-12)
        # Isotropical exata: cosseno preservado bit-a-bit (ate tolerancia numerica)
        cos_in = F.cosine_similarity(u, v, dim=-1)
        cos_out = F.cosine_similarity(su, sv, dim=-1)
        assert torch.allclose(cos_out, cos_in, atol=1e-12)
        # Todos os ortantes preservados (sinal de cada coordenada inalterado)
        assert torch.equal(torch.sign(su), torch.sign(u))
        assert torch.equal(torch.sign(sv), torch.sign(v))

    # Ops e memoria: 3 shifts + 2 add/sub por coordenada, MUL=0, <=12 bits totais
    assert ISO_CSD_BITS <= 12.0
    for d in (16, 32):
        model = build_competitor_run05(S5, hidden_dim=d, c=0.25)
        audit = audit_isocsd_ops_and_memory(model)
        assert audit["matrix_muls"] == 0
        assert audit["scalar_muls"] == 0
        assert audit["total_layer_muls"] == 0
        assert audit["iso_bits"] == ISO_CSD_BITS
        assert audit["csd2_bits"] == 0.0
        assert audit["shifts_output_scale"] == 3 * d
        ops = audit["readout_isocsd_ops"]
        assert ops["shifts"] == 3 * d
        assert ops["adds_subs"] == 2 * d
        assert ops["muls"] == 0
        assert ops["per_coordinate"] == {"shifts": 3, "adds_subs": 2, "muls": 0}
        assert ops["bits_total"] <= 12.0
        assert ops["isotropic"] is True


def test_sparse_banach_k5_k7_popcount_banach_and_contraction_r128():
    import copy

    for K, model_name in ((5, S5), (7, S7)):
        for d in (16, 32):
            for seed in (0, 42, 2026):
                torch.manual_seed(seed)
                model = build_competitor_run05(model_name, hidden_dim=d, c=0.5)
                with torch.no_grad():
                    model.core.weight.copy_(torch.randn(d, d) * 10.0)
                    model.core.weight[0] = 0.0
                    model.core.weight[1] = 1e4
                    model.core.m_soft.uniform_(-5.0, 8.0)
                W_hat = model.core.hard_gates()[2]
                popcounts = (W_hat.abs() > 0.5).sum(dim=1)
                assert int(popcounts.max().item()) <= K
                cert = model.core.banach_certificate()
                assert cert["all_strictly_lt_1"] is True
                assert cert["max_product"] <= 15.0 / 16.0 + 1e-9
                assert cert["max_product"] < 1.0
                assert cert["rho_banach"] < 1.0
                assert all(p <= 15.0 / 16.0 + 1e-9 for p in cert["row_products"])
                audit = audit_isocsd_ops_and_memory(model, n_iters=128)
                assert audit["total_layer_muls"] == 0
                assert audit["banach_cert_ok"] is True
                assert audit["popcount_max"] <= K

        # Contracao estrita ate R=128 em FP64 (n_i=K para K=5; n_i=6 para K=7)
        torch.manual_seed(11 + K)
        d = 32
        model = build_competitor_run05(model_name, hidden_dim=d, c=0.25)
        with torch.no_grad():
            model.core.m_soft.zero_()
            n_nonzero = 5 if K == 5 else 6
            W = torch.full((d, d), 5.0)
            W[:, n_nonzero:] = 0.0
            for i in range(d):
                if i % 2 == 1:
                    W[i, 1] = -5.0
            model.core.weight.copy_(W)
        cert_test = model.core.banach_certificate()
        assert abs(cert_test["max_product"] - 15.0 / 16.0) < 1e-9
        model64 = copy.deepcopy(model).double()
        with torch.no_grad():
            h0 = torch.clamp(torch.randn(2, d, dtype=torch.float64) * 0.5, -2.0, 2.0)
            hx = torch.clamp(torch.randn(2, d, dtype=torch.float64), -1.0, 1.0)
            hy = torch.clamp(hx + 0.35, -4.0, 4.0)
            d_prev = (hx - hy).abs().max().item()
            assert d_prev > 0.0
            for t in range(1, 129):
                nx = model64.step_from_state(hx, h0, hard=True)
                ny = model64.step_from_state(hy, h0, hard=True)
                assert torch.isfinite(nx).all() and torch.isfinite(ny).all()
                assert nx.abs().max().item() <= LAMBDA + 1e-5
                assert ny.abs().max().item() <= LAMBDA + 1e-5
                d_new = (nx - ny).abs().max().item()
                assert d_new < d_prev, f"K={K} contracao falhou em t={t}: {d_new} >= {d_prev}"
                d_prev = d_new
                hx, hy = nx, ny
            assert d_prev < 0.02

        # 0 NaN com entradas extremas ate R=128; gradiente finito e STE vivo
        torch.manual_seed(19 + K)
        model32 = build_competitor_run05(model_name, hidden_dim=32, c=0.25)
        x_ext = torch.randn(10, 32) * 1e4
        x_ext[0] = 1e4
        x_ext[1] = -1e4
        x_ext[2] = 0.0
        with torch.no_grad():
            for hard in (True, False):
                traj = model32.forward_trajectory(x_ext, hard=hard, n_iters=128)
                assert torch.isfinite(traj["h"]).all()
                assert traj["h"].abs().max().item() <= LAMBDA + 1e-5
                for v in traj["delta_l1"]:
                    assert torch.isfinite(v)
                y = model32.decode(traj["h"], hard=hard)
                assert torch.isfinite(y).all()
        model32.train()
        model32.set_readout_quant_beta(0.5)
        x_b = torch.randn(12, 32) * 0.3
        y_b = model32(x_b, hard=False)
        (y_b * y_b).sum().backward()
        for p in model32.parameters():
            assert p.grad is not None
            assert torch.isfinite(p.grad).all()
        for p in (model32.readout.k1_soft, model32.readout.d1_soft, model32.readout.s1_soft, model32.readout.s2_soft):
            assert p.grad is not None and torch.isfinite(p.grad).all()
        W_hat = model32.core.hard_gates()[2]
        zero_mask = W_hat.abs() < 0.5
        if int(zero_mask.sum().item()) > 0:
            assert torch.all(model32.core.weight.grad[zero_mask].abs() > 1e-10)


def test_run05_bits_pct_below_3_percent_and_sampling_zero_leakage():
    for d, kb_expected, bits_expected in (
        (16, 0.2965, 2428.56),
        (32, 0.6961, 5702.16),
    ):
        model = build_competitor_run05(S7, hidden_dim=d, c=0.25)
        audit = audit_isocsd_ops_and_memory(model)
        assert abs(audit["effective_bits"] - bits_expected) < 1e-6
        assert abs(audit["effective_kb"] - kb_expected) < 1e-4
        assert audit["bits_pct_vs_euc64"] < 3.0
        if d == 32:
            assert abs(audit["bits_pct_vs_euc64"] - 2.8408) < 1e-2
            assert audit["effective_kb"] < 0.03 * 24.5

    # Amostragem v5: 70% uniformes + 15% locais + 15% ancestrais, so treino
    from .exp001_bridge import generate_all_trees, build_pair_splits

    tree = generate_all_trees()["bal_b2_L8"]
    splits = build_pair_splits(tree, seed=42, val_ratio=0.20)
    splits_train_only = {
        k: splits[k] for k in ("dist_train_pairs", "anc_pos_train", "anc_neg_train")
    }
    strata = build_train_strata(splits_train_only, tree)
    n_total = 2048
    assert int(round(0.15 * n_total)) == 307
    assert n_total - 2 * 307 == 1434
    train_unordered = {tuple(sorted(map(int, p))) for p in splits["dist_train_pairs"]}
    train_anc = {(int(u), int(v)) for u, v in splits["anc_pos_train"]}
    val_unordered = {tuple(sorted(map(int, p))) for p in splits["dist_val_pairs"]}
    val_anc_undir = {tuple(sorted(map(int, p))) for p in splits["anc_pos_val"]}
    g = torch.Generator().manual_seed(11)
    for _ in range(3):
        batch = sample_stratified_batch_v5(strata, n_total=n_total, generator=g)
        assert batch["u"].shape == (n_total,)
        for i in range(n_total):
            u, v = int(batch["u"][i]), int(batch["v"][i])
            key_u = tuple(sorted((u, v)))
            assert (key_u in train_unordered) or ((u, v) in train_anc)
            assert key_u not in val_unordered and key_u not in val_anc_undir
            assert u != v

# ---------------------------------------------------------------------------
# Smoke tests obrigatorios da run_06 (FWHT-16, Banach l2, IsoCSD-16, CoordFreeze)
# ---------------------------------------------------------------------------


def test_fwht16_orthogonal_exact_and_zero_mul():
    torch.manual_seed(5)
    x = torch.randn(8, 32, dtype=torch.float64)
    y = torch.randn(8, 32, dtype=torch.float64)
    for permute in (False, True):
        fx = fwht_permute_blocks(x.float(), 2, permute=permute).double()
        fy = fwht_permute_blocks(y.float(), 2, permute=permute).double()
        assert torch.allclose(fx.norm(dim=-1), x.norm(dim=-1), atol=1e-5)
        assert torch.allclose((fx * fy).sum(dim=-1), (x * y).sum(dim=-1), atol=1e-4)
    # Isometria l2 e ortogonalidade em 1 bloco: H_hat^T H_hat = I
    x1 = torch.randn(16, dtype=torch.float64)
    h = _fwht16_scaled(x1.float()).double()
    assert torch.allclose(h.norm(), x1.norm(), atol=1e-5)
    # Auditoria: MUL=0, 4 estagios de soma/sub e 1 shift por bloco
    for model_name in ("Hyp-T3-FWHT-SparseBanach5-Iso16-R8", "Hyp-T3-FWHT-SparseBanach7-Iso16-R8"):
        model = build_competitor_run06(model_name, hidden_dim=32, c=0.25)
        audit = audit_fwht_isocsd16_ops_and_memory(model)
        assert audit["matrix_muls"] == 0 and audit["scalar_muls"] == 0
        assert audit["total_layer_muls"] == 0
        assert audit["fwht_ops"]["muls"] == 0
        assert audit["fwht_ops"]["stages"] == 4
        assert audit["fwht_ops"]["orthogonal_l2"] is True
        assert audit["fwht_ops"]["adds_subs_per_application"] == 4 * 32
        assert audit["fwht_ops"]["shifts_per_application"] == 32


def test_fwht_banach_l2_certificate_and_contraction_r128_zero_nan_mul_zero():
    import copy

    for K, model_name in ((5, "Hyp-T3-FWHT-SparseBanach5-Iso16-R8"), (7, "Hyp-T3-FWHT-SparseBanach7-Iso16-R8")):
        torch.manual_seed(20 + K)
        model = build_competitor_run06(model_name, hidden_dim=32, c=0.25)
        with torch.no_grad():
            model.core.m_soft.zero_()
            # W circulante com K uns consecutivos por linha => sigma_max = K*gamma = 0.9375 (K=5) / 0.875 (K=7)
            W = torch.zeros(32, 32)
            for i in range(32):
                for j in range(K):
                    W[i, (i + j) % 32] = 5.0
            model.core.weight.copy_(W)
        cert_l2 = model.l2_certificate()
        expected_sigma = 0.9375 if K == 5 else 0.875
        # K=5: gamma=3/16 => 5*3/16=0.9375; K=7: gamma=1/8 => 7/8=0.875
        assert abs(cert_l2["sigma_max_l2"] - expected_sigma) < 1e-6
        assert cert_l2["g_spec"] == 0
        assert cert_l2["sigma_scaled_l2"] <= 0.9375 + 1e-9
        assert cert_l2["banach_rho_l2"] <= 0.96875 + 1e-9 < 1.0
        assert cert_l2["banach_cert_ok_l2"] is True
        audit = audit_fwht_isocsd16_ops_and_memory(model, n_iters=128)
        assert audit["total_layer_muls"] == 0
        assert audit["banach_cert_ok"] is True
        assert audit["g_spec"] == 0
        assert audit["banach_sigma_max_l2"] <= 0.9375 + 1e-9

        # Contracao estrita ate R=128 em FP64 com alternancia de permutacao
        model64 = copy.deepcopy(model).double()
        with torch.no_grad():
            h0 = torch.clamp(torch.randn(2, 32, dtype=torch.float64) * 0.5, -2.0, 2.0)
            hx = torch.clamp(torch.randn(2, 32, dtype=torch.float64), -1.0, 1.0)
            hy = torch.clamp(hx + 0.35, -4.0, 4.0)
            d_prev = (hx - hy).abs().max().item()
            for t in range(1, 129):
                nx = model64.step_from_state(hx, h0, hard=True, t=t)
                ny = model64.step_from_state(hy, h0, hard=True, t=t)
                assert torch.isfinite(nx).all() and torch.isfinite(ny).all()
                assert nx.abs().max().item() <= LAMBDA + 1e-5
                assert ny.abs().max().item() <= LAMBDA + 1e-5
                d_new = (nx - ny).abs().max().item()
                # Ate o piso de ULP de FP64 (~2e-16), a contracao deve ser estrita;
                # no piso numerico a diferenca apenas nao pode aumentar.
                if d_prev > 1e-12:
                    assert d_new < d_prev, f"K={K} contracao l2 falhou em t={t}: {d_new} >= {d_prev}"
                else:
                    assert d_new <= d_prev + 1e-15
                d_prev = d_new
                hx, hy = nx, ny
            assert d_prev < 0.02

        # Forca g_spec > 0 com W de posto 1 (todos os K pesos na mesma coluna)
        extreme = build_competitor_run06(model_name, hidden_dim=32, c=0.25)
        with torch.no_grad():
            extreme.core.m_soft.zero_()
            W1 = torch.zeros(32, 32)
            W1[:, :K] = 5.0
            extreme.core.weight.copy_(W1)
        ce = extreme.l2_certificate()
        assert ce["g_spec"] >= 1
        assert ce["sigma_scaled_l2"] <= 0.9375 + 1e-9
        assert ce["banach_cert_ok_l2"] is True
        assert audit_fwht_isocsd16_ops_and_memory(extreme)["shifts_g_spec"] == 32 * 8

        # 0 NaN entradas extremas ate R=128; gradiente finito; STE vivo
        model32 = build_competitor_run06(model_name, hidden_dim=32, c=0.25)
        x_ext = torch.randn(10, 32) * 1e4
        x_ext[0] = 1e4
        x_ext[1] = -1e4
        x_ext[2] = 0.0
        with torch.no_grad():
            for hard in (True, False):
                traj = model32.forward_trajectory(x_ext, hard=hard, n_iters=128)
                assert torch.isfinite(traj["h"]).all()
                assert traj["h"].abs().max().item() <= LAMBDA + 1e-5
                assert torch.isfinite(model32.decode(traj["h"], hard=hard)).all()
        model32.train()
        model32.set_readout_quantized(True)
        y_b = model32(torch.randn(12, 32) * 0.3, hard=False)
        (y_b * y_b).sum().backward()
        for p in model32.parameters():
            assert p.grad is not None and torch.isfinite(p.grad).all()
        W_hat = model32.core.hard_gates()[2]
        zm = W_hat.abs() < 0.5
        if int(zm.sum().item()) > 0:
            assert torch.all(model32.core.weight.grad[zm].abs() > 1e-10)


def test_isocsd16_4_bits_isotropic_and_bits_below_3pct():
    assert ISO16_BITS == 4.0
    assert len(ISO16_TABLE) == 16 and len(ISO16_REPR) == 16
    assert all(ISO16_TABLE[i] < ISO16_TABLE[i + 1] for i in range(15))
    torch.manual_seed(7)
    u = torch.randn(6, 32, dtype=torch.float64)
    v = torch.randn(6, 32, dtype=torch.float64)
    rd = IsoCSD16Readout(dim=32, c=0.25, alpha_init=1.0)
    assert rd.hard_index() == 10 and rd.hard_alpha_value() == 1.0
    for idx, (val, (e1, s2, e2)) in enumerate(zip(ISO16_TABLE, ISO16_REPR)):
        with torch.no_grad():
            rd.alpha_soft.fill_(float(val))
        assert rd.hard_index() == idx
        assert abs(rd.hard_alpha_value() - val) < 1e-12
        su = rd.scale_hard(u)
        sv = rd.scale_hard(v)
        assert torch.allclose(su, val * u, atol=1e-12)
        assert torch.allclose(sv, val * v, atol=1e-12)
        cos_in = (u * v).sum(dim=-1) / (u.norm(dim=-1) * v.norm(dim=-1))
        cos_out = (su * sv).sum(dim=-1) / (su.norm(dim=-1) * sv.norm(dim=-1))
        assert torch.allclose(cos_in, cos_out, atol=1e-12)
    for d, bits_expected, kb_expected in ((32, 5696.16, 0.6953),):
        for model_name in ("Hyp-T3-FWHT-SparseBanach5-Iso16-R8", "Hyp-T3-FWHT-SparseBanach7-Iso16-R8"):
            model = build_competitor_run06(model_name, hidden_dim=d, c=0.25)
            audit = audit_fwht_isocsd16_ops_and_memory(model)
            assert abs(audit["effective_bits"] - bits_expected) < 1e-6
            assert abs(audit["effective_kb"] - kb_expected) < 1e-4
            assert audit["bits_pct_vs_euc64"] < 3.0
            assert abs(audit["bits_pct_vs_euc64"] - 2.8381) < 1e-2
            assert audit["iso16_bits"] == 4.0
            assert audit["total_layer_muls"] == 0
            ops = audit["readout_iso16_ops"]
            assert ops["bits_total"] == 4.0
            assert ops["per_coordinate_max"] == {"shifts": 2, "adds_subs": 1, "muls": 0}
            assert ops["isotropic"] is True
            assert audit["shifts_output_scale"] == 2 * d


def test_coordfreeze_deterministic_reduces_ops_and_zero_delta():
    torch.manual_seed(13)
    model = build_competitor_run06("Hyp-T3-FWHT-SparseBanach5-Iso16-R8", hidden_dim=32, c=0.25)
    model.eval()
    x = torch.randn(20, 32) * 0.5
    with torch.no_grad():
        out1 = model.infer_adaptive_coord_freeze(x, eps=0.10, eta=0.05, max_steps=8)
        out2 = model.infer_adaptive_coord_freeze(x, eps=0.10, eta=0.05, max_steps=8)
        base = model.infer_adaptive_corrected(x, eps=0.10, max_steps=8)
        assert torch.equal(out1["y"], out2["y"])
        assert torch.equal(out1["steps"], out2["steps"])
        assert torch.isfinite(out1["y"]).all()
        assert int(out1["steps"].min()) >= 1 and int(out1["steps"].max()) <= 8
        assert 0.0 <= out1["mean_frozen_fraction_final"] <= 1.0
        assert 0.0 <= out1["frozen_fraction_steps_mean"] <= 1.0
        assert out1["core_rows_effective"] <= out1["core_rows_full"]
        assert out1["core_rows_union_computed"] <= out1["core_rows_full"]
        assert out1["core_rows_saved_fraction"] >= 0.0
        assert int(out1["steps_sum"]) <= int(base["steps_sum"])
        # Com eps=0 (sem parada global) o congelamento por coordenada deve poupar linhas
        cf0 = model.infer_adaptive_coord_freeze(x, eps=0.0, eta=0.05, max_steps=8)
        assert torch.isfinite(cf0["y"]).all()
        assert cf0["core_rows_effective"] <= cf0["core_rows_full"]
        assert cf0["mean_frozen_fraction_final"] > 0.0
        assert cf0["core_rows_effective"] < cf0["core_rows_full"]
        # Zero-delta com cache
        cache = {"x": x.clone(), "y": out1["y"].clone(), "h": out1["h"].clone()}
        z = model.infer_adaptive_coord_freeze(x.clone(), eps=0.10, eta=0.05, max_steps=8, cache=cache)
        assert z["delta_x_zero"] is True and int(z["steps_sum"]) == 0 and z["core_ops"] == 0
        assert torch.equal(z["y"], cache["y"])


# ---------------------------------------------------------------------------
# Testes da run_07 (atrator autonomo no tempo, IsoCSD-16 v7, convergencia 16x)
# ---------------------------------------------------------------------------


def test_run07_autonomous_converges_to_1e6_without_period2_cycle():
    from .exp001_bridge import generate_all_trees
    from .layers_run07 import (
        S5 as R07_S5,
        S7 as R07_S7,
        STATIC_V7,
        audit_sparsebanach_iso16_ops_and_memory,
        build_competitor_run07,
    )

    torch.manual_seed(21)
    x = torch.randn(64, 32) * 0.5
    tree = generate_all_trees()["bal_b2_L8"]
    for model_name in (R07_S5, R07_S7):
        model = build_competitor_run07(model_name, hidden_dim=32, c=0.25)
        model.eval()
        with torch.no_grad():
            for inp in (x, tree.features):
                traj = model.forward_trajectory(inp, hard=True, n_iters=128)
                assert torch.isfinite(traj["h"]).all()
                assert traj["h"].abs().max().item() <= 4.0 + 1e-5
                delta = [float(v) for v in traj["delta_l1"]]
                # Sem ciclo de periodo 2: ||Dh_128||_1 < 1e-6 (decaimento real)
                assert delta[-1] < 1e-6, f"{model_name} nao convergiu: {delta[-1]}"
                assert traj["norm_inf"][-1] <= 4.0 + 1e-5
            # Invariância temporal: mesmo estado -> mesmo passo (sem alternância t)
            ctx = model._prepare_context(hard=True)
            xt = model._apply_input(x, ctx)
            h0 = model._clip_lambda(xt)
            h1 = model._step_with_context(h0, xt, ctx)
            h2 = model._step_with_context(h0, xt, ctx)
            assert torch.equal(h1, h2)
        # Auditoria: sem FWHT/g_spec, MUL=0, <3% bits, ~1024 adds a menos que run_06
        audit = audit_sparsebanach_iso16_ops_and_memory(model)
        assert audit["fwht_used"] is False and audit["g_spec"] is None
        assert audit["total_layer_muls"] == 0
        assert audit["bits_pct_vs_euc64"] < 3.0
        assert abs(audit["effective_bits"] - 5696.16) < 1e-6
        assert audit["banach_cert_ok"] is True
        assert audit["banach_L_max"] <= 0.9375 + 1e-9
        # run_06 tinha 4828 (S5) / 5340 (S7) adds_subs_R8; run_07 remove >= 700
        assert audit["adds_subs_R8"] < (4700 if model_name == R07_S5 else 5200)
    static = build_competitor_run07(STATIC_V7, hidden_dim=32, c=0.25)
    a_static = audit_sparsebanach_iso16_ops_and_memory(static)
    assert a_static["total_layer_muls"] == 0
    assert a_static["model"] == STATIC_V7


def test_isocsd16_v7_table_calibrated_csd23_isotropic_4_bits():
    from .layers_run07 import (
        ISO16_TABLE as T7,
        ISO16_TERMS as TERMS7,
        ISO16_V7_MAX_ADDS,
        ISO16_V7_MAX_SHIFTS,
        IsoCSD16ReadoutV7,
        S7 as R07_S7,
        audit_sparsebanach_iso16_ops_and_memory,
        build_competitor_run07,
    )

    expected = [0.25, 0.28125, 0.3125, 0.34375, 0.375, 0.40625, 0.4375, 0.5,
                0.5625, 0.625, 0.75, 0.875, 1.0, 1.125, 1.25, 1.5]
    assert T7 == expected
    assert len(TERMS7) == 16
    for val, terms in zip(T7, TERMS7):
        assert 1 <= len(terms) <= 3
        assert abs(sum(s * 2.0 ** e for s, e in terms) - val) < 1e-12
    assert ISO16_V7_MAX_SHIFTS == 3 and ISO16_V7_MAX_ADDS == 2
    torch.manual_seed(7)
    u = torch.randn(6, 32, dtype=torch.float64)
    v = torch.randn(6, 32, dtype=torch.float64)
    rd = IsoCSD16ReadoutV7(dim=32, c=0.25, alpha_init=0.50)
    assert rd.hard_index() == 7 and abs(rd.hard_alpha_value() - 0.5) < 1e-12
    for idx, val in enumerate(T7):
        with torch.no_grad():
            rd.k1_soft.fill_(math.log2(val))
            rd.d1_soft.fill_(1.0)
            rd.s1_soft.zero_()
            rd.s2_soft.zero_()
            assert rd.hard_index() == idx
            su = rd.scale_hard(u)
            sv = rd.scale_hard(v)
        assert torch.allclose(su, val * u, atol=1e-12)
        assert torch.allclose(sv, val * v, atol=1e-12)
        cos_in = (u * v).sum(-1) / (u.norm(dim=-1) * v.norm(dim=-1))
        cos_out = (su * sv).sum(-1) / (su.norm(dim=-1) * sv.norm(dim=-1))
        assert torch.allclose(cos_in, cos_out, atol=1e-12)
    model = build_competitor_run07(R07_S7, hidden_dim=32, c=0.25)
    audit = audit_sparsebanach_iso16_ops_and_memory(model)
    assert audit["iso16_bits"] == 4.0 and audit["total_layer_muls"] == 0
    assert abs(audit["effective_kb"] - 0.6953) < 1e-4
    assert abs(audit["bits_pct_vs_euc64"] - 2.8381) < 1e-2
    ops = audit["readout_iso16_ops"]
    assert ops["bits_total"] == 4.0 and ops["isotropic"] is True
    assert ops["per_coordinate_max"] == {"shifts": 3, "adds_subs": 2, "muls": 0}


def test_run07_coordfreeze_zero_delta_and_steps():
    from .layers_run07 import S7 as R07_S7, build_competitor_run07

    torch.manual_seed(17)
    model = build_competitor_run07(R07_S7, hidden_dim=32, c=0.25)
    model.eval()
    x = torch.randn(24, 32) * 0.5
    with torch.no_grad():
        c1 = model.infer_adaptive_coord_freeze(x, eps=0.10, eta=0.05, max_steps=8)
        c2 = model.infer_adaptive_coord_freeze(x, eps=0.10, eta=0.05, max_steps=8)
        base = model.infer_adaptive_corrected(x, eps=0.10, max_steps=8)
        assert torch.equal(c1["y"], c2["y"]) and torch.equal(c1["steps"], c2["steps"])
        assert torch.isfinite(c1["y"]).all()
        assert int(c1["steps"].min()) >= 1 and int(c1["steps"].max()) <= 8
        assert c1["core_rows_effective"] <= c1["core_rows_full"]
        assert int(c1["steps_sum"]) <= int(base["steps_sum"])
        cf0 = model.infer_adaptive_coord_freeze(x, eps=0.0, eta=0.05, max_steps=8)
        assert cf0["mean_frozen_fraction_final"] > 0.0
        assert cf0["core_rows_effective"] < cf0["core_rows_full"]
        cache = {"x": x.clone(), "y": c1["y"].clone(), "h": c1["h"].clone()}
        z = model.infer_adaptive_coord_freeze(x.clone(), eps=0.10, eta=0.05, max_steps=8, cache=cache)
        assert z["delta_x_zero"] is True and int(z["steps_sum"]) == 0 and z["core_ops"] == 0
        assert torch.equal(z["y"], cache["y"])


# ---------------------------------------------------------------------------
# run_08: DualSparse + IsoCSD-16 v8 + amortecimento p_i + tau0=4.0
# ---------------------------------------------------------------------------


def test_run08_iso16v8_table_quant_bound_and_dualsparse_memory():
    from .layers_run08 import (
        ISO16_TABLE, ISO16_TERMS, S5D10, S5D12, S7D12,
        audit_dualsparse_iso16_ops_and_memory, build_competitor_run08,
    )

    assert len(ISO16_TABLE) == 16 and len(ISO16_TERMS) == 16
    gaps = [ISO16_TABLE[i + 1] - ISO16_TABLE[i] for i in range(15)]
    assert max(gaps) <= 0.125 + 1e-12
    for val, terms in zip(ISO16_TABLE, ISO16_TERMS):
        assert 1 <= len(terms) <= 3
        assert abs(sum(s * 2.0 ** e for s, e in terms) - val) < 1e-12

    torch.manual_seed(21)
    spec = {S5D10: (10, 5), S5D12: (12, 5), S7D12: (12, 7)}
    for mn, (k_in, k_core) in spec.items():
        model = build_competitor_run08(mn, hidden_dim=32, c=0.25)
        assert abs(float(model.readout.alpha_soft.detach()) - 0.50) < 1e-6
        assert model.readout.hard_alpha_value() == 0.50
        # varredura continua de alpha_soft em [0.25, 1.5]: erro quantico <= 0.0625
        with torch.no_grad():
            for k in range(1, 500):
                a = 0.25 + 1.25 * (k / 500.0)
                p = (a - 0.25) / 1.25
                model.readout.u.fill_(math.log(p / (1.0 - p)))
                a_soft = float(model.readout.alpha_soft)
                a_hard = model.readout.hard_alpha_value()
                assert abs(a_hard - a_soft) <= 0.0625 + 1e-6
                assert abs(a_hard - a_soft) == model.readout.summary()["abs_quant_err"]
        W_in = model.shift_in.get_ternary_weights()
        assert set((W_in.abs() > 0.5).sum(dim=1).tolist()) == {k_in}
        _P, _N, W_hat = model.core.hard_gates()
        assert set((W_hat.abs() > 0.5).sum(dim=1).tolist()) == {k_core}
        assert set(model.p_hard_int().tolist()) == {1}
        audit = audit_dualsparse_iso16_ops_and_memory(model)
        assert audit["total_layer_muls"] == 0 and audit["matrix_muls"] == 0
        assert abs(audit["effective_bits"] - 5728.16) < 1e-6
        assert abs(audit["effective_kb"] - 0.69923828125) < 1e-9
        assert audit["bits_pct_vs_euc64"] < 3.0
        assert audit["p_bits"] == 32.0 and audit["iso16_bits"] == 4.0
        assert audit["nnz_in"] == 32 * k_in and audit["core_nnz"] == 32 * k_core
        assert audit["readout_iso16_ops"]["per_coordinate_max"] == {"shifts": 3, "adds_subs": 2, "muls": 0}


def test_run08_p_i_damping_ldexp_and_dualsparse_gradient_path():
    from .layers_run08 import S7D12, _TopKGatesExactSTE, build_competitor_run08

    torch.manual_seed(33)
    model = build_competitor_run08(S7D12, hidden_dim=32, c=0.25)
    model.eval()
    with torch.no_grad():
        model.p_logits.fill_(5.0)
    assert set(model.p_hard_int().tolist()) == {2}
    ctx = model._prepare_context(hard=True)
    x = torch.randn(12, 32)
    with torch.no_grad():
        xt = model._apply_input(x, ctx)
        h0 = model._clip_lambda(xt)
        h1 = model._step_with_context(h0, xt, ctx)
        phi = model.core.apply_hard(shift_sat(h0), ctx["core_prep"], with_bias=True)
        u = model._clip_lambda(phi + xt)
        manual = h0 + torch.ldexp(u - h0, -ctx["p_hard"].unsqueeze(0))
        assert torch.allclose(h1, manual, atol=1e-6)
        assert torch.allclose(h1, h0 + 0.25 * (u - h0), atol=1e-6)
    # STE Top-K exato: backward flui para todos os pesos com sinal +/-
    W = torch.randn(8, 16, requires_grad=True)
    P, N = _TopKGatesExactSTE.apply(W, 5)
    assert torch.equal((P - N).abs().sum(dim=1), torch.full((8,), 5.0))
    ((P - N) * torch.arange(1.0, 17.0).unsqueeze(0)).sum().backward()
    assert W.grad is not None and torch.isfinite(W.grad).all()


def test_run08_smoke_training_convergence_and_coordfreeze_tau0_4():
    from .exp001_bridge import generate_all_trees
    from .layers_run08 import S5D10
    from .train_run08 import train_and_evaluate_single_run08

    torch.manual_seed(0)
    tree = generate_all_trees()["bal_b2_L8"]
    row, model = train_and_evaluate_single_run08(
        S5D10, tree, hidden_dim=32, c=0.25, seed=42, steps=3, return_model=True,
    )
    assert row["nan_detected"] is False
    assert row["total_layer_muls"] == 0
    assert row["bits_pct_vs_euc64"] < 3.0
    assert math.isfinite(float(row["final_loss"]))
    model.eval()
    with torch.no_grad():
        traj = model.forward_trajectory(tree.features, hard=True, n_iters=128, collect_states=True)
        assert float(traj["delta_l1"][-1]) < 1e-6
        assert float(traj["h"].abs().max()) <= 4.0 + 1e-6
        cf = model.infer_adaptive_coord_freeze(tree.features[:24], eps=0.15, eta=0.05, max_steps=8, tau0=4.0)
        assert cf["core_rows_effective"] <= cf["core_rows_full"]
        assert int(cf["steps"].min()) >= 1 and int(cf["steps"].max()) <= 8
        assert torch.isfinite(cf["y"]).all()
        cache = {"x": tree.features[:24].clone(), "y": cf["y"].clone(), "h": cf["h"].clone()}
        zd = model.infer_adaptive_coord_freeze(
            tree.features[:24].clone(), eps=0.15, eta=0.05, max_steps=8, cache=cache, tau0=4.0
        )
        assert zd["delta_x_zero"] is True and int(zd["steps_sum"]) == 0
        assert torch.equal(zd["y"], cache["y"])


# ---------------------------------------------------------------------------
# run_09: AnisoCSD2-16 / AnisoShift-8 (readout anisotrópico, MUL=0, <3% bits)
# ---------------------------------------------------------------------------


def test_run09_aniso_csd2_table_bounds_bits_and_shift():
    from .layers_run09 import (
        ANISO_CSD2_TABLE, ANISO_CSD2_TERMS, ANISO_SHIFT_TABLE, ANISO_SHIFT_EXPS,
        S5D10_A2, S5D12_AS, S7D12_A2,
        audit_dualsparse_aniso_ops_and_memory, build_competitor_run09,
    )

    assert len(ANISO_CSD2_TABLE) == 16 and len(ANISO_CSD2_TERMS) == 16
    for val, terms in zip(ANISO_CSD2_TABLE, ANISO_CSD2_TERMS):
        assert 1 <= len(terms) <= 2, f"termos > 2 em {val}"
        assert terms[0][0] == 1
        assert abs(sum(s * 2.0 ** e for s, e in terms) - val) < 1e-12
    for val, e in zip(ANISO_SHIFT_TABLE, ANISO_SHIFT_EXPS):
        assert abs(2.0 ** e - val) < 1e-12

    # varredura contínua: alpha_soft em [0.125,1.5), erro relativo <= 11.12%
    torch.manual_seed(19)
    m = build_competitor_run09(S5D10_A2, 32, 0.25)
    assert abs(float(m.readout.alpha_soft.detach().mean()) - 0.50) < 1e-5
    with torch.no_grad():
        for k in range(1, 400):
            a_target = 0.125 + 1.375 * (k / 400.0)
            p = (a_target - 0.125) / 1.375
            m.readout.u.fill_(math.log(p / (1.0 - p)))
            a_soft = m.readout.alpha_soft.detach()
            assert float(a_soft.min()) >= 0.125 and float(a_soft.max()) <= 1.5
            idx = m.readout.hard_indices()
            assert len(ANISO_CSD2_TERMS[int(idx[0])]) <= 2
            a_hard = m.readout.table[idx]
            rel = ((a_hard - a_soft).abs() / a_soft).max()
            assert float(rel) <= 0.1112

    expected = {
        S5D10_A2: (5852.16, 128.0, 448, 3520, 1),
        S5D12_AS: (5820.16, 96.0, 480, 3552, 0),
        S7D12_A2: (5852.16, 128.0, 512, 4096, 1),
    }
    spec = {S5D10_A2: (10, 5), S5D12_AS: (12, 5), S7D12_A2: (12, 7)}
    for mn, (bits, rd_bits, fixed_adds, adds_r8, rd_adds_max) in expected.items():
        model = build_competitor_run09(mn, 32, 0.25)
        audit = audit_dualsparse_aniso_ops_and_memory(model)
        assert audit["total_layer_muls"] == 0 and audit["matrix_muls"] == 0
        assert abs(audit["effective_bits"] - bits) < 1e-6
        assert audit["bits_pct_vs_euc64"] < 3.0
        assert abs(audit["readout_bits"] - rd_bits) < 1e-9
        assert audit["fixed_adds"] == fixed_adds
        assert audit["adds_subs_R8"] == adds_r8
        assert audit["readout_iso16_ops"]["per_coordinate_max"]["adds_subs"] == rd_adds_max
        assert audit["readout_iso16_ops"]["muls"] == 0
        k_in, k_core = spec[mn]
        W_in = model.shift_in.get_ternary_weights()
        assert set((W_in.abs() > 0.5).sum(dim=1).tolist()) == {k_in}
        _P, _N, W_hat = model.core.hard_gates()
        assert set((W_hat.abs() > 0.5).sum(dim=1).tolist()) == {k_core}
        if rd_adds_max == 0:
            assert model.readout.summary()["total_adds_subs"] == 0
            assert model.readout.summary()["max_terms"] == 1


def test_run09_aniso_ste_gradients_and_p_i_forward():
    from .layers_run09 import S5D10_A2, S5D12_AS, build_competitor_run09

    torch.manual_seed(31)
    for mn in (S5D10_A2, S5D12_AS):
        model = build_competitor_run09(mn, 32, 0.25)
        model.set_readout_quantized(True)
        h = torch.randn(7, 32)
        with torch.no_grad():
            y_ste = model.readout.scale_ste(h)
            y_hard = model.readout.scale_hard(h)
            assert torch.allclose(y_ste, y_hard, atol=1e-6)
        loss = model.readout.scale_ste(h).pow(2).sum()
        loss.backward()
        assert model.readout.u.grad is not None and torch.isfinite(model.readout.u.grad).all()
        assert float(model.readout.u.grad.abs().sum()) > 0.0
    model = build_competitor_run09(S5D10_A2, 32, 0.25)
    model.eval()
    with torch.no_grad():
        model.p_logits.fill_(5.0)
    assert set(model.p_hard_int().tolist()) == {2}
    ctx = model._prepare_context(hard=True)
    x = torch.randn(9, 32)
    with torch.no_grad():
        xt = model._apply_input(x, ctx)
        h0 = model._clip_lambda(xt)
        h1 = model._step_with_context(h0, xt, ctx)
        phi = model.core.apply_hard(shift_sat(h0), ctx["core_prep"], with_bias=True)
        u = model._clip_lambda(phi + xt)
        manual = h0 + torch.ldexp(u - h0, -ctx["p_hard"].unsqueeze(0))
        assert torch.allclose(h1, manual, atol=1e-6)


def test_run09_smoke_training_convergence_and_coordfreeze():
    from .exp001_bridge import generate_all_trees
    from .layers_run09 import S5D10_A2, audit_dualsparse_aniso_ops_and_memory
    from .train_run09 import train_and_evaluate_single_run09

    torch.manual_seed(0)
    tree = generate_all_trees()["bal_b2_L8"]
    row, model = train_and_evaluate_single_run09(
        S5D10_A2, tree, hidden_dim=32, c=0.25, seed=42, steps=3, return_model=True,
    )
    assert row["nan_detected"] is False
    assert row["total_layer_muls"] == 0
    assert row["bits_pct_vs_euc64"] < 3.0
    assert abs(row["effective_bits"] - 5852.16) < 1e-6
    assert math.isfinite(float(row["final_loss"]))
    model.eval()
    with torch.no_grad():
        traj = model.forward_trajectory(tree.features, hard=True, n_iters=128, collect_states=True)
        assert float(traj["delta_l1"][-1]) < 1e-6
        assert float(traj["h"].abs().max()) <= 4.0 + 1e-6
        cf = model.infer_adaptive_coord_freeze(tree.features[:24], eps=0.15, eta=0.05, max_steps=8, tau0=4.0)
        assert cf["core_rows_effective"] <= cf["core_rows_full"]
        assert int(cf["steps"].min()) >= 1 and int(cf["steps"].max()) <= 8
        assert torch.isfinite(cf["y"]).all()
        cache = {"x": tree.features[:24].clone(), "y": cf["y"].clone(), "h": cf["h"].clone()}
        zd = model.infer_adaptive_coord_freeze(
            tree.features[:24].clone(), eps=0.15, eta=0.05, max_steps=8, cache=cache, tau0=4.0
        )
        assert zd["delta_x_zero"] is True and int(zd["steps_sum"]) == 0
        assert torch.equal(zd["y"], cache["y"])
    audit = audit_dualsparse_aniso_ops_and_memory(model)
    assert audit["readout_summary"]["max_terms"] <= 2
