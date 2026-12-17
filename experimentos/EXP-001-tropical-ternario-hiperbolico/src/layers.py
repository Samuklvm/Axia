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
        "adds_subs": int(adds_subs),
        "max_cmps": int(max_cmps),
        "weight_zero_fraction": float(sparsity_zero),
    }
