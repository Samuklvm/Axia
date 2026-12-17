"""Operacoes numericamente estaveis na Bola de Poincare B_c^d (curvatura kappa = -c)."""

from __future__ import annotations

import math
import torch

PROJ_EPS: float = 1e-5
NORM_EPS: float = 1e-7
ACOSH_EPS: float = 1e-7


def _safe_norm(x: torch.Tensor, dim: int = -1, keepdim: bool = True) -> torch.Tensor:
    """Calcula ||x||_2 com gradiente finito na origem (norma >= 1e-7)."""
    sq_norm = (x * x).sum(dim=dim, keepdim=keepdim)
    return torch.sqrt(sq_norm.clamp(min=NORM_EPS * NORM_EPS))


def project_poincare(x: torch.Tensor, c: float, eps: float = PROJ_EPS) -> torch.Tensor:
    """Projeta vetores na Bola de Poincare garantindo sqrt(c) * ||x||_2 <= 1 - eps."""
    sqrt_c = math.sqrt(c)
    # Margem de 1e-6 absorve arredondamento FP32 garantindo sqrt(c)||x|| <= 1 - eps estritamente
    max_norm = (1.0 - eps - 1e-6) / sqrt_c
    norm = _safe_norm(x, dim=-1, keepdim=True)
    cond = norm > max_norm
    projected = x * (max_norm / norm)
    return torch.where(cond, projected, x)


def log0(x: torch.Tensor, c: float, eps: float = PROJ_EPS) -> torch.Tensor:
    """Mapa logaritmico na origem: log_0^c(x) = (artanh(sqrt(c)||x||) / (sqrt(c)||x||)) * x."""
    x_proj = project_poincare(x, c, eps=eps)
    sqrt_c = math.sqrt(c)
    norm = _safe_norm(x_proj, dim=-1, keepdim=True)
    scaled = (sqrt_c * norm).clamp(min=NORM_EPS, max=1.0 - eps)
    factor = torch.atanh(scaled) / scaled
    return factor * x_proj


def exp0(v: torch.Tensor, c: float, eps: float = PROJ_EPS) -> torch.Tensor:
    """Mapa exponencial na origem: exp_0^c(v) = (tanh(sqrt(c)||v||) / (sqrt(c)||v||)) * v."""
    sqrt_c = math.sqrt(c)
    norm = _safe_norm(v, dim=-1, keepdim=True)
    scaled = (sqrt_c * norm).clamp(min=NORM_EPS)
    factor = torch.tanh(scaled) / scaled
    y = factor * v
    return project_poincare(y, c, eps=eps)


def poincare_dist_pairs(
    x: torch.Tensor, y: torch.Tensor, c: float, eps: float = PROJ_EPS
) -> torch.Tensor:
    """Distancia geodesica d_c(x_i, y_i) para pares alinhados (B, d) -> (B,)."""
    x_p = project_poincare(x, c, eps=eps)
    y_p = project_poincare(y, c, eps=eps)
    diff_sq = ((x_p - y_p) ** 2).sum(dim=-1)
    x_sq = (x_p * x_p).sum(dim=-1)
    y_sq = (y_p * y_p).sum(dim=-1)
    denom = ((1.0 - c * x_sq) * (1.0 - c * y_sq)).clamp(min=1e-12)
    arg = (1.0 + 2.0 * c * diff_sq / denom).clamp(min=1.0 + ACOSH_EPS)
    return torch.acosh(arg) / math.sqrt(c)


def poincare_dist_matrix(x: torch.Tensor, c: float, eps: float = PROJ_EPS) -> torch.Tensor:
    """Matriz completa de distancias geodesicas d_c(x_i, x_j) de forma (N, N)."""
    x_p = project_poincare(x, c, eps=eps)
    x_sq = (x_p * x_p).sum(dim=-1, keepdim=True)  # (N, 1)
    # ||x_i - x_j||^2 numericamente preciso via diferenca direta em blocos ou cdist^2
    diff_sq = torch.cdist(x_p, x_p, p=2.0).pow(2)
    one_minus = (1.0 - c * x_sq).clamp(min=1e-6)
    denom = (one_minus @ one_minus.T).clamp(min=1e-12)
    arg = (1.0 + 2.0 * c * diff_sq / denom).clamp(min=1.0 + ACOSH_EPS)
    dist = torch.acosh(arg) / math.sqrt(c)
    dist.fill_diagonal_(0.0)
    return dist


def hyperbolic_radius(x: torch.Tensor, c: float, eps: float = PROJ_EPS) -> torch.Tensor:
    """Raio hiperbolico geodesico d_c(0, x) = (2 / sqrt(c)) * artanh(sqrt(c) * ||x||_2)."""
    x_p = project_poincare(x, c, eps=eps)
    sqrt_c = math.sqrt(c)
    norm = _safe_norm(x_p, dim=-1, keepdim=False)
    scaled = (sqrt_c * norm).clamp(max=1.0 - eps)
    return (2.0 / sqrt_c) * torch.atanh(scaled)
