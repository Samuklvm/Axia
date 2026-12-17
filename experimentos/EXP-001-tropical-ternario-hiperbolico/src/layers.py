"""Camadas e modelos competidores para o EXP-001 (incluindo T3-Hn sem multiplicacoes)."""

from __future__ import annotations

import math
from typing import Dict, Tuple

import torch
import torch.nn as nn
import torch.nn.functional as F

from .poincare import exp0, hyperbolic_radius, log0, poincare_dist_matrix, poincare_dist_pairs

THEORETICAL_TRIT_BITS: float = math.log2(3.0)  # ~1.5849625 bits/peso
PACKED_TRIT_BITS: float = 1.67  # Empacotamento fisico conservador (5 trits/byte + alinhamento)
FP32_BITS: float = 32.0


def quantize_ternary(W: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
    """Quantizacao ternaria por escala media absoluta: W_hat in {-1, 0, +1}."""
    alpha = W.abs().mean() + 1e-8
    W_hat = torch.clamp(torch.round(W / alpha), -1.0, 1.0)
    return W_hat, alpha


class TernaryWeightSTE(torch.autograd.Function):
    """STE padrao para quantizacao ternaria com passagem direta de gradiente para W."""

    @staticmethod
    def forward(ctx, W: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        W_hat, alpha = quantize_ternary(W)
        return W_hat, alpha

    @staticmethod
    def backward(ctx, grad_W_hat: torch.Tensor, grad_alpha: torch.Tensor):
        # STE sobre W_hat (mantem gradiente vivo para pesos em 0)
        return grad_W_hat


class TernaryGatesMonotonicSTE(torch.autograd.Function):
    """Portoes binarios P, N com STE Monotonico sem Zona Morta: dL/dW = dL/dP - dL/dN."""

    @staticmethod
    def forward(ctx, W: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        W_hat, _ = quantize_ternary(W)
        P = (W_hat == 1.0).to(W.dtype)
        N = (W_hat == -1.0).to(W.dtype)
        return P, N

    @staticmethod
    def backward(ctx, grad_P: torch.Tensor, grad_N: torch.Tensor):
        return grad_P - grad_N


class SoftTropicalMaxFn(torch.autograd.Function):
    """
    Avalia g_i = tau * ln(1 + sum_j G_{ij} * exp(z_j / tau)) com shift pelo maximo,
    usando caminho rapido 2D-BLAS em FP64 quando a faixa dinamica e segura (sem underflow/overflow)
    e fallback 3D por-neuronio em regimes extremos — 100% exato e livre de NaN.
    """

    @staticmethod
    def forward(ctx, z: torch.Tensor, G: torch.Tensor, tau: float) -> torch.Tensor:
        z_max = torch.clamp(z.max(dim=-1, keepdim=True).values, min=0.0)
        z_min = z.min(dim=-1, keepdim=True).values
        inv_tau = 1.0 / max(tau, 1e-8)
        max_spread = float(((z_max - z_min).max().item()) * inv_tau)
        # O shift usa exp(-M/tau) para representar o termo neutro ReLU(0).
        # Se M/tau for grande e algum neuronio tiver suporte vazio, exp(-M/tau)
        # pode underflowar para 0 e log(S) virar -inf (NaN/Inf no backward).
        # Por isso o caminho rapido exige tambem M/tau <= 25; caso contrario o
        # fallback por neuronio calcula o suporte vazio com M = 0 (valor exato 0).
        max_scaled_zero = float((z_max * inv_tau).max().item())

        # Caminho rapido 2D BLAS (margem segura para todas as exponenciais em FP64)
        if max_spread <= 25.0 and max_scaled_zero <= 25.0:
            z64 = z.double()
            G64 = G.double()
            M = torch.clamp(z64.max(dim=-1, keepdim=True).values, min=0.0)  # (B, 1)
            inv_tau64 = 1.0 / tau
            E = torch.exp((z64 - M) * inv_tau64)  # (B, d) em (0, 1]
            exp_zero = torch.exp(-M * inv_tau64)  # (B, 1) em [e^-25, 1]
            S = exp_zero + E @ G64.T  # (B, m), sempre >= e^-25 > 0
            g64 = M + tau * torch.log(S)
            has_support = (G64.sum(dim=1) > 0.0).unsqueeze(0)
            g64 = torch.where(has_support, g64, torch.zeros_like(g64))
            g = g64.to(z.dtype)
            ctx.fast_path = True
            ctx.tau = tau
            ctx.save_for_backward(G64, E, S)
            return g

        # Fallback 3D por-neuronio/amostra para temperaturas muito baixas ou vetores extremos
        B, d = z.shape
        m = G.shape[0]
        mask = G > 0.5
        z_exp = z.unsqueeze(1).expand(B, m, d)
        masked_z = torch.where(mask.unsqueeze(0), z_exp, torch.full_like(z_exp, -1e9))
        max_active = masked_z.max(dim=-1).values
        M = torch.clamp(max_active, min=0.0)

        inv_tau = 1.0 / tau
        exp_zero = torch.exp(-M * inv_tau)
        diff_active = torch.where(
            mask.unsqueeze(0), (z_exp - M.unsqueeze(-1)) * inv_tau, torch.full_like(z_exp, -1e9)
        )
        exp_active = torch.where(mask.unsqueeze(0), torch.exp(diff_active), torch.zeros_like(z_exp))
        A = exp_zero + exp_active.sum(dim=-1)
        g = M + tau * torch.log(A)

        ctx.fast_path = False
        ctx.tau = tau
        ctx.save_for_backward(z, G, g, exp_active, A)
        return g

    @staticmethod
    def backward(ctx, grad_out: torch.Tensor):
        tau = ctx.tau
        if ctx.fast_path:
            G64, E, S = ctx.saved_tensors
            w = grad_out.double() / S  # (B, m)
            grad_z = ((w @ G64) * E).to(grad_out.dtype)
            grad_G = (tau * (w.T @ E)).to(grad_out.dtype)
            return grad_z, grad_G, None

        z, G, g, exp_active, A = ctx.saved_tensors
        inv_tau = 1.0 / tau
        dg_dz = exp_active / A.unsqueeze(-1)
        grad_z = torch.einsum("bm,bmd->bd", grad_out, dg_dz)

        exponent = ((z.unsqueeze(1) - g.unsqueeze(-1)) * inv_tau).clamp(min=-60.0, max=25.0)
        dg_dG = tau * torch.exp(exponent)
        grad_G = torch.einsum("bm,bmd->md", grad_out, dg_dG)
        return grad_z, grad_G, None


def soft_tropical_max(z: torch.Tensor, G: torch.Tensor, tau: float) -> torch.Tensor:
    return SoftTropicalMaxFn.apply(z, G, tau)


def hard_tropical_max(z: torch.Tensor, G_bool: torch.Tensor) -> torch.Tensor:
    """
    Inferencia dura exata com ZERO multiplicacoes:
    ReLU(max_{j in S_i} z_j) = max({0} U {z_j | j in S_i}), valendo 0 se S_i vazio.
    """
    B, d = z.shape
    m = G_bool.shape[0]
    z_exp = z.unsqueeze(1).expand(B, m, d)
    neg_inf = torch.full_like(z_exp, float("-inf"))
    masked = torch.where(G_bool.unsqueeze(0), z_exp, neg_inf)
    max_val = masked.max(dim=-1).values
    # Se S_i vazio, max_val = -inf -> clamp(min=0.0) retorna exatamente 0.0
    return torch.clamp(max_val, min=0.0)


class EuclideanTernaryLinear(nn.Module):
    """Camada linear euclidiana ternaria (baseline Euc-T3) com STE."""

    def __init__(self, in_features: int, out_features: int):
        super().__init__()
        self.in_features = in_features
        self.out_features = out_features
        self.weight = nn.Parameter(torch.empty(out_features, in_features))
        self.bias = nn.Parameter(torch.zeros(out_features))
        nn.init.kaiming_uniform_(self.weight, a=math.sqrt(5))

    def forward(self, x: torch.Tensor, hard: bool = False) -> torch.Tensor:
        if hard:
            W_hat, alpha = quantize_ternary(self.weight)
            return F.linear(x, W_hat) * alpha + self.bias
        W_hat, alpha = TernaryWeightSTE.apply(self.weight)
        return F.linear(x, W_hat) * alpha + self.bias


class HyperbolicFP32Layer(nn.Module):
    """Camada hiperbolica no espaco tangente na origem (FP32)."""

    def __init__(self, in_features: int, out_features: int, c: float, apply_relu: bool = False):
        super().__init__()
        self.in_features = in_features
        self.out_features = out_features
        self.c = c
        self.apply_relu = apply_relu
        self.linear = nn.Linear(in_features, out_features)

    def forward(self, x: torch.Tensor, hard: bool = False, tau: float = 0.05) -> torch.Tensor:
        v = log0(x, self.c)
        u = self.linear(v)
        if self.apply_relu:
            u = F.relu(u)
        return exp0(u, self.c)


class AdditiveTernaryHyperbolicLayer(nn.Module):
    """
    Camada hiperbolica com operador aditivo ternario (Hyp-T3-Lin):
    u_i = sum_{j in S_i^+} v_j - sum_{j in S_i^-} v_j + b_i,  y = exp_0^c(u).
    ZERO multiplicacoes matriciais ou escalares na inferencia dura.
    """

    def __init__(self, in_features: int, out_features: int, c: float, apply_relu: bool = False):
        super().__init__()
        self.in_features = in_features
        self.out_features = out_features
        self.c = c
        self.apply_relu = apply_relu
        self.weight = nn.Parameter(torch.empty(out_features, in_features))
        self.bias = nn.Parameter(torch.zeros(out_features))
        nn.init.xavier_uniform_(self.weight)

    def get_ternary_weights(self) -> torch.Tensor:
        W_hat, _ = quantize_ternary(self.weight)
        return W_hat

    def forward(self, x: torch.Tensor, hard: bool = False, tau: float = 0.05) -> torch.Tensor:
        v = log0(x, self.c)
        if hard:
            W_hat, _ = quantize_ternary(self.weight)
            # Implementacao estritamente aditiva/subtrativa sobre S_i^+ e S_i^- (zero MUL)
            P = W_hat == 1.0  # (m, d)
            N = W_hat == -1.0  # (m, d)
            v_exp = v.unsqueeze(1)  # (B, 1, d)
            pos_sum = torch.where(P.unsqueeze(0), v_exp, torch.zeros_like(v_exp)).sum(dim=-1)
            neg_sum = torch.where(N.unsqueeze(0), v_exp, torch.zeros_like(v_exp)).sum(dim=-1)
            u = pos_sum - neg_sum + self.bias
        else:
            W_hat, _ = TernaryWeightSTE.apply(self.weight)
            u = F.linear(v, W_hat, self.bias)
        if self.apply_relu:
            u = F.relu(u)
        return exp0(u, self.c)


class TropicalTernaryHyperbolicLayer(nn.Module):
    """
    Camada Tropical-Ternaria Bipolar Hiperbolica (T3-Hn / Hyp-T3-Trop):
    - Inferencia dura (ZERO MUL):
      u_i = ReLU(max_{j in S_i^+}(v_j + theta_j)) - ReLU(max_{j in S_i^-}(v_j + theta_j)) + b_i
      y = exp_0^c(u)
    - Treinamento diferenciavel:
      LogSumExp suavizado com temperatura tau (1.0 -> 0.05) e STE monotonico sem zona morta.
    """

    def __init__(self, in_features: int, out_features: int, c: float):
        super().__init__()
        self.in_features = in_features
        self.out_features = out_features
        self.c = c
        self.weight = nn.Parameter(torch.empty(out_features, in_features))
        self.theta = nn.Parameter(torch.zeros(in_features))
        self.bias = nn.Parameter(torch.zeros(out_features))
        nn.init.xavier_uniform_(self.weight)

    def get_ternary_weights(self) -> torch.Tensor:
        W_hat, _ = quantize_ternary(self.weight)
        return W_hat

    def forward(self, x: torch.Tensor, hard: bool = False, tau: float = 0.05) -> torch.Tensor:
        v = log0(x, self.c)
        z = v + self.theta  # (B, d)
        if hard:
            W_hat, _ = quantize_ternary(self.weight)
            P_bool = W_hat == 1.0
            N_bool = W_hat == -1.0
            pos_part = hard_tropical_max(z, P_bool)
            neg_part = hard_tropical_max(z, N_bool)
            u = pos_part - neg_part + self.bias
        else:
            P, N = TernaryGatesMonotonicSTE.apply(self.weight)
            pos_part = soft_tropical_max(z, P, tau)
            neg_part = soft_tropical_max(z, N, tau)
            u = pos_part - neg_part + self.bias
        return exp0(u, self.c)


class DyadicShiftSTE(torch.autograd.Function):
    """
    Bit-shift exato 2^k * x com k = clip(round(s), k_min, k_max).
    Forward usa torch.ldexp (ZERO multiplicacoes). Backward:
      dL/dx = 2^k * dL/dout (via ldexp)
      dL/ds = ln(2) * sum_b dL/dout_b * out_b  (STE continuo em s)
    """

    @staticmethod
    def forward(ctx, x: torch.Tensor, s: torch.Tensor, k_min: int, k_max: int) -> torch.Tensor:
        k = torch.clamp(torch.round(s), k_min, k_max)
        k_int = k.to(torch.int32)
        out = torch.ldexp(x, k_int.unsqueeze(0))
        ctx.save_for_backward(out)
        ctx.k_int = k_int
        return out

    @staticmethod
    def backward(ctx, grad_out: torch.Tensor):
        (out,) = ctx.saved_tensors
        k_int = ctx.k_int
        grad_x = torch.ldexp(grad_out, k_int.unsqueeze(0))
        grad_s = math.log(2.0) * (grad_out * out).sum(dim=0)
        return grad_x, grad_s, None, None


def _hard_dyadic_shift(x: torch.Tensor, s: torch.Tensor, k_min: int, k_max: int) -> torch.Tensor:
    """Shift duro por 2^k usando ldexp (nenhuma multiplicacao por escala escalar)."""
    k = torch.clamp(torch.round(s.detach()), k_min, k_max).to(torch.int32)
    return torch.ldexp(x, k.unsqueeze(0))


def power2_rms_normalize(u: torch.Tensor, norm_eps: float = 1e-7) -> torch.Tensor:
    """
    Normalizacao tangente por potencia de 2 baseada no log2 da norma RMS por amostra:
        rms = sqrt(mean_j u_j^2),  e = round(log2(max(rms, eps))),
        u_norm = ldexp(u, -e) = u / 2^e.
    Usa apenas shift de expoente (sem multiplicacao por escala continua) na projecao.
    """
    rms = torch.sqrt((u * u).mean(dim=-1, keepdim=True).clamp(min=norm_eps * norm_eps))
    e = torch.clamp(torch.round(torch.log2(rms.detach())), -60, 60).to(torch.int32)
    return torch.ldexp(u, -e)


class HyperbolicTernaryShiftLayer(nn.Module):
    """
    Camada Hiperbolica Ternaria com escala diadica aprendivel por neuronio (Hyp-T3-Shift):
      k_i = clip(round(s_i), -12, 4),  s_i init = -0.5 * log2(in_features)
      u_i = 2^{k_i} * (sum_{j in S_i^+} v_j - sum_{j in S_i^-} v_j) + b_i
      y = exp_0^c(u)  [opcionalmente com ReLU e normalizacao RMS pot-de-2 antes de exp_0]
    Inferencia dura: ZERO multiplicacoes; exatamente 1 shift por neuronio de saida.
    Treinamento: portoes ternarios com STE monotonico sem zona morta + DyadicShiftSTE.
    """

    def __init__(
        self,
        in_features: int,
        out_features: int,
        c: float,
        apply_relu: bool = False,
        rms_norm: bool = False,
    ):
        super().__init__()
        self.in_features = in_features
        self.out_features = out_features
        self.c = c
        self.apply_relu = apply_relu
        self.rms_norm = rms_norm
        self.k_min = -12
        self.k_max = 4
        self.weight = nn.Parameter(torch.empty(out_features, in_features))
        self.bias = nn.Parameter(torch.zeros(out_features))
        self.log2_scale = nn.Parameter(
            torch.full((out_features,), -0.5 * math.log2(float(max(in_features, 1))))
        )
        nn.init.xavier_uniform_(self.weight)

    def get_ternary_weights(self) -> torch.Tensor:
        W_hat, _ = quantize_ternary(self.weight)
        return W_hat

    def get_quantized_exponents(self) -> torch.Tensor:
        return torch.clamp(torch.round(self.log2_scale.detach()), self.k_min, self.k_max)

    def forward(self, x: torch.Tensor, hard: bool = False, tau: float = 0.05) -> torch.Tensor:
        v = log0(x, self.c)
        if hard:
            W_hat, _ = quantize_ternary(self.weight)
            P_bool = W_hat == 1.0
            N_bool = W_hat == -1.0
            v_exp = v.unsqueeze(1)  # (B, 1, d)
            pos_sum = torch.where(P_bool.unsqueeze(0), v_exp, torch.zeros_like(v_exp)).sum(dim=-1)
            neg_sum = torch.where(N_bool.unsqueeze(0), v_exp, torch.zeros_like(v_exp)).sum(dim=-1)
            signed = pos_sum - neg_sum
            u = _hard_dyadic_shift(signed, self.log2_scale, self.k_min, self.k_max) + self.bias
        else:
            P, N = TernaryGatesMonotonicSTE.apply(self.weight)
            signed = F.linear(v, P - N)  # soma sobre S^+ menos soma sobre S^- (modo treino)
            u = DyadicShiftSTE.apply(signed, self.log2_scale, self.k_min, self.k_max) + self.bias

        if self.apply_relu:
            u = F.relu(u)
        if self.rms_norm:
            u = power2_rms_normalize(u)
        return exp0(u, self.c)


class HyperbolicTernaryShiftRMSLayer(HyperbolicTernaryShiftLayer):
    """Hyp-T3-Shift com normalizacao tangente RMS por potencia de 2 antes de exp_0^c."""

    def __init__(
        self,
        in_features: int,
        out_features: int,
        c: float,
        apply_relu: bool = False,
    ):
        super().__init__(
            in_features, out_features, c, apply_relu=apply_relu, rms_norm=True
        )


def _soft_max_pool_2(u0: torch.Tensor, u1: torch.Tensor, tau: float) -> torch.Tensor:
    """Max-pooling suave e estavel entre 2 blocos; converge para max quando tau -> 0."""
    tau_eff = max(float(tau), 1e-8)
    m = torch.maximum(u0, u1).detach()
    return m + tau_eff * torch.log(
        torch.exp((u0 - m) / tau_eff) + torch.exp((u1 - m) / tau_eff)
    )


class HyperbolicTernaryMaxBlockLayer(nn.Module):
    """
    Camada Hiperbolica Ternaria com 2 grupos/blocos ternarios escalados por bit-shift
    e max-pooling entre blocos (Hyp-T3-MaxBlock):
      z = v + theta
      para g in {0,1}:
        u_{i,g} = 2^{k_{i,g}} * [ReLU(max_{j in S_{i,g}^+} z_j)
                                 - ReLU(max_{j in S_{i,g}^-} z_j)]
      u_i = max_g u_{i,g} + b_i,  y = exp_0^c(u)
    Inferencia dura: ZERO multiplicacoes (2 shifts por neuronio/camada + comparacoes).
    """

    def __init__(self, in_features: int, out_features: int, c: float):
        super().__init__()
        self.in_features = in_features
        self.out_features = out_features
        self.c = c
        self.k_min = -12
        self.k_max = 4
        self.weight = nn.Parameter(torch.empty(out_features, in_features))
        self.theta = nn.Parameter(torch.zeros(in_features))
        self.bias = nn.Parameter(torch.zeros(out_features))
        self.log2_scale = nn.Parameter(
            torch.full(
                (out_features, 2),
                -0.5 * math.log2(float(max(in_features // 2, 1))),
            )
        )
        nn.init.xavier_uniform_(self.weight)

        half = (in_features + 1) // 2
        g0 = torch.zeros(in_features, dtype=torch.bool)
        g0[:half] = True
        g1 = ~g0
        self.register_buffer("group_masks", torch.stack([g0, g1]), persistent=False)

    def get_ternary_weights(self) -> torch.Tensor:
        W_hat, _ = quantize_ternary(self.weight)
        return W_hat

    def get_quantized_exponents(self) -> torch.Tensor:
        return torch.clamp(torch.round(self.log2_scale.detach()), self.k_min, self.k_max)

    def forward(self, x: torch.Tensor, hard: bool = False, tau: float = 0.05) -> torch.Tensor:
        v = log0(x, self.c)
        z = v + self.theta
        if hard:
            W_hat, _ = quantize_ternary(self.weight)
            P_bool_all = W_hat == 1.0
            N_bool_all = W_hat == -1.0
            block_outputs = []
            for g in range(2):
                mask = self.group_masks[g].unsqueeze(0)
                P_bool_g = P_bool_all & mask
                N_bool_g = N_bool_all & mask
                pos_g = hard_tropical_max(z, P_bool_g)
                neg_g = hard_tropical_max(z, N_bool_g)
                pre_g = pos_g - neg_g
                k_int = (
                    torch.clamp(torch.round(self.log2_scale[:, g].detach()), self.k_min, self.k_max)
                    .to(torch.int32)
                    .unsqueeze(0)
                )
                block_outputs.append(torch.ldexp(pre_g, k_int))
            u = torch.maximum(block_outputs[0], block_outputs[1]) + self.bias
        else:
            P_all, N_all = TernaryGatesMonotonicSTE.apply(self.weight)
            block_outputs = []
            for g in range(2):
                mask = self.group_masks[g].unsqueeze(0)
                P_g = torch.where(mask, P_all, torch.zeros_like(P_all))
                N_g = torch.where(mask, N_all, torch.zeros_like(N_all))
                pos_g = soft_tropical_max(z, P_g, tau)
                neg_g = soft_tropical_max(z, N_g, tau)
                pre_g = pos_g - neg_g
                block_outputs.append(
                    DyadicShiftSTE.apply(pre_g, self.log2_scale[:, g], self.k_min, self.k_max)
                )
            u = _soft_max_pool_2(block_outputs[0], block_outputs[1], tau) + self.bias
        return exp0(u, self.c)


class TwoLayerCompetitor(nn.Module):
    """Arquitetura padronizada de 2 camadas (d_in -> d -> d) para todos os 5 competidores."""

    def __init__(self, model_name: str, in_dim: int, hidden_dim: int, c: float = 0.0):
        super().__init__()
        self.model_name = model_name
        self.in_dim = in_dim
        self.hidden_dim = hidden_dim
        self.c = c
        self.is_hyperbolic = model_name.startswith("Hyp-")

        if model_name == "Euc-FP32":
            self.layer1 = nn.Linear(in_dim, hidden_dim)
            self.layer2 = nn.Linear(hidden_dim, hidden_dim)
        elif model_name == "Euc-T3":
            self.layer1 = EuclideanTernaryLinear(in_dim, hidden_dim)
            self.layer2 = EuclideanTernaryLinear(hidden_dim, hidden_dim)
        elif model_name == "Hyp-FP32":
            self.layer1 = HyperbolicFP32Layer(in_dim, hidden_dim, c=c, apply_relu=True)
            self.layer2 = HyperbolicFP32Layer(hidden_dim, hidden_dim, c=c, apply_relu=False)
        elif model_name == "Hyp-T3-Lin":
            self.layer1 = AdditiveTernaryHyperbolicLayer(in_dim, hidden_dim, c=c, apply_relu=True)
            self.layer2 = AdditiveTernaryHyperbolicLayer(hidden_dim, hidden_dim, c=c, apply_relu=False)
        elif model_name == "Hyp-T3-Trop":
            self.layer1 = TropicalTernaryHyperbolicLayer(in_dim, hidden_dim, c=c)
            self.layer2 = TropicalTernaryHyperbolicLayer(hidden_dim, hidden_dim, c=c)
        elif model_name == "Hyp-T3-Shift":
            self.layer1 = HyperbolicTernaryShiftLayer(
                in_dim, hidden_dim, c=c, apply_relu=True, rms_norm=False
            )
            self.layer2 = HyperbolicTernaryShiftLayer(
                hidden_dim, hidden_dim, c=c, apply_relu=False, rms_norm=False
            )
        elif model_name == "Hyp-T3-Shift-RMS":
            self.layer1 = HyperbolicTernaryShiftRMSLayer(
                in_dim, hidden_dim, c=c, apply_relu=True
            )
            self.layer2 = HyperbolicTernaryShiftRMSLayer(
                hidden_dim, hidden_dim, c=c, apply_relu=False
            )
        elif model_name == "Hyp-T3-MaxBlock":
            self.layer1 = HyperbolicTernaryMaxBlockLayer(in_dim, hidden_dim, c=c)
            self.layer2 = HyperbolicTernaryMaxBlockLayer(hidden_dim, hidden_dim, c=c)
        else:
            raise ValueError(f"Modelo desconhecido: {model_name}")

    def forward(self, x: torch.Tensor, hard: bool = False, tau: float = 0.05) -> torch.Tensor:
        if self.model_name == "Euc-FP32":
            h = F.relu(self.layer1(x))
            return self.layer2(h)
        if self.model_name == "Euc-T3":
            h = F.relu(self.layer1(x, hard=hard))
            return self.layer2(h, hard=hard)
        # Entrada euclidiana congelada projetada canonicamente na Bola de Poincare via exp_0^c (0 params)
        x_ball = exp0(x, self.c)
        h = self.layer1(x_ball, hard=hard, tau=tau)
        return self.layer2(h, hard=hard, tau=tau)

    def dist_pairs(self, y_u: torch.Tensor, y_v: torch.Tensor) -> torch.Tensor:
        if self.is_hyperbolic:
            return poincare_dist_pairs(y_u, y_v, self.c)
        diff_sq = ((y_u - y_v) ** 2).sum(dim=-1)
        return torch.sqrt(diff_sq.clamp(min=1e-12))

    def dist_matrix(self, y: torch.Tensor) -> torch.Tensor:
        if self.is_hyperbolic:
            return poincare_dist_matrix(y, self.c)
        dmat = torch.cdist(y, y, p=2.0)
        dmat.fill_diagonal_(0.0)
        return dmat

    def radius(self, y: torch.Tensor) -> torch.Tensor:
        if self.is_hyperbolic:
            return hyperbolic_radius(y, self.c)
        sq_norm = (y * y).sum(dim=-1)
        return torch.sqrt(sq_norm.clamp(min=1e-12))


def audit_model_ops_and_memory(model: TwoLayerCompetitor) -> Dict[str, float]:
    """
    Auditoria rigorosa de memoria (bits teoricos e efetivos empacotados) e contagem
    explicita de operacoes (MULs, ADDs/SUBs, MAX/CMPs) nas 2 camadas de transformacao
    por no em inferencia dura real.
    """
    d_in = model.in_dim
    d = model.hidden_dim
    n_weights = d_in * d + d * d
    name = model.model_name
    shifts = 0
    rms_shifts = 0
    exponent_bits = 0.0

    if name in ("Euc-FP32", "Hyp-FP32"):
        theoretical_weight_bits = n_weights * FP32_BITS
        bias_bits = (d + d) * FP32_BITS
        aux_bits = 0.0
        effective_bits = theoretical_weight_bits + bias_bits + aux_bits

        matrix_muls = n_weights
        scalar_muls = 0
        adds_subs = n_weights + (d + d)
        max_cmps = d  # ReLU apos camada 1
        sparsity_zero = 0.0

    elif name == "Euc-T3":
        theoretical_weight_bits = n_weights * THEORETICAL_TRIT_BITS
        packed_weight_bits = n_weights * PACKED_TRIT_BITS
        bias_bits = (d + d) * FP32_BITS
        scale_bits = 2.0 * FP32_BITS  # alpha1, alpha2 em FP32
        effective_bits = packed_weight_bits + bias_bits + scale_bits

        W1_hat, _ = quantize_ternary(model.layer1.weight.detach())
        W2_hat, _ = quantize_ternary(model.layer2.weight.detach())
        nnz = int((W1_hat != 0).sum().item() + (W2_hat != 0).sum().item())
        sparsity_zero = 1.0 - (nnz / n_weights)

        matrix_muls = 0
        scalar_muls = d + d  # multiplicacao por alpha por coordenada de saida
        adds_subs = nnz + (d + d)
        max_cmps = d  # ReLU apos camada 1

    elif name == "Hyp-T3-Lin":
        theoretical_weight_bits = n_weights * THEORETICAL_TRIT_BITS
        packed_weight_bits = n_weights * PACKED_TRIT_BITS
        bias_bits = (d + d) * FP32_BITS
        effective_bits = packed_weight_bits + bias_bits

        W1_hat = model.layer1.get_ternary_weights().detach()
        W2_hat = model.layer2.get_ternary_weights().detach()
        nnz = int((W1_hat != 0).sum().item() + (W2_hat != 0).sum().item())
        sparsity_zero = 1.0 - (nnz / n_weights)

        matrix_muls = 0
        scalar_muls = 0
        adds_subs = nnz + (d + d)  # somas/subtracoes sobre S^+ e S^- + bias
        max_cmps = d  # ReLU apos camada 1

    elif name == "Hyp-T3-Trop":
        theoretical_weight_bits = n_weights * THEORETICAL_TRIT_BITS
        packed_weight_bits = n_weights * PACKED_TRIT_BITS
        theta_bits = (d_in + d) * FP32_BITS
        bias_bits = (d + d) * FP32_BITS
        effective_bits = packed_weight_bits + theta_bits + bias_bits

        W1_hat = model.layer1.get_ternary_weights().detach()
        W2_hat = model.layer2.get_ternary_weights().detach()
        nnz = int((W1_hat != 0).sum().item() + (W2_hat != 0).sum().item())
        sparsity_zero = 1.0 - (nnz / n_weights)

        matrix_muls = 0
        scalar_muls = 0
        # v + theta (d_in + d), pos - neg (d + d), + bias (d + d)
        adds_subs = (d_in + d) + 2 * (d + d)
        # Comparacoes sobre elementos ativos S_i^+ e S_i^- (incl. comparacao com 0/ReLU)
        max_cmps = nnz + 2 * (d + d)

    elif name in ("Hyp-T3-Shift", "Hyp-T3-Shift-RMS"):
        theoretical_weight_bits = n_weights * THEORETICAL_TRIT_BITS
        packed_weight_bits = n_weights * PACKED_TRIT_BITS
        bias_bits = (d + d) * FP32_BITS
        # 5 bits por neuronio de saida para o expoente inteiro k_i em [-12, 4]
        exponent_bits = (d + d) * 5.0
        effective_bits = packed_weight_bits + bias_bits + exponent_bits

        W1_hat = model.layer1.get_ternary_weights().detach()
        W2_hat = model.layer2.get_ternary_weights().detach()
        nnz = int((W1_hat != 0).sum().item() + (W2_hat != 0).sum().item())
        sparsity_zero = 1.0 - (nnz / n_weights)

        matrix_muls = 0
        scalar_muls = 0
        shifts = d + d  # exatamente m=d shifts por camada (2 camadas)
        rms_shifts = 2 if name == "Hyp-T3-Shift-RMS" else 0  # 1 expoente RMS por camada/sample
        adds_subs = nnz + (d + d)
        max_cmps = d  # ReLU apos camada 1

    elif name == "Hyp-T3-MaxBlock":
        theoretical_weight_bits = n_weights * THEORETICAL_TRIT_BITS
        packed_weight_bits = n_weights * PACKED_TRIT_BITS
        theta_bits = (d_in + d) * FP32_BITS
        bias_bits = (d + d) * FP32_BITS
        # 2 grupos por neuronio de saida -> 2 expoentes de 5 bits por neuronio/camada
        exponent_bits = 2.0 * (d + d) * 5.0
        effective_bits = packed_weight_bits + theta_bits + bias_bits + exponent_bits

        W1_hat = model.layer1.get_ternary_weights().detach()
        W2_hat = model.layer2.get_ternary_weights().detach()
        nnz = int((W1_hat != 0).sum().item() + (W2_hat != 0).sum().item())
        sparsity_zero = 1.0 - (nnz / n_weights)

        matrix_muls = 0
        scalar_muls = 0
        shifts = 2 * (d + d)  # 2 shifts (um por grupo) por neuronio/camada
        adds_subs = (d_in + d) + 2 * (d + d) + (d + d)
        max_cmps = nnz + 2 * (d + d) + (d + d)

    else:
        raise ValueError(f"Modelo desconhecido: {name}")

    return {
        "n_weights": int(n_weights),
        "theoretical_weight_bits": float(theoretical_weight_bits),
        "effective_bits": float(effective_bits),
        "effective_kb": float(effective_bits / (8.0 * 1024.0)),
        "matrix_muls": int(matrix_muls),
        "scalar_muls": int(scalar_muls),
        "total_layer_muls": int(matrix_muls + scalar_muls),
        "shifts": int(shifts),
        "rms_shifts": int(rms_shifts),
        "total_shifts": int(shifts + rms_shifts),
        "exponent_bits": float(exponent_bits),
        "adds_subs": int(adds_subs),
        "max_cmps": int(max_cmps),
        "weight_zero_fraction": float(sparsity_zero),
    }
