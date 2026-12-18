"""Camadas/modelos da EXP-002 run_04.

Implementa:
  - Shift-Sat impar 1-Lipschitz zero-MUL:
      sigma_sat(z) = clip(z,-1,1) + 2^-2 (z - clip(z,-1,1))
  - Sparse-CSD-Banach (K em {3,7}):
      Top-K por linha no nucleo ternario (STE), tabela CSD de 2 termos por
      popcount com L_i <= 15/16 < 1 e atenuacao inteira m_i in {0,1,2,3}
      por linha (2 bits/linha, subtrai m_i dos dois expoentes -> MUL=0).
  - Injecao nao-linear x_tilde = sigma_sat(HypT3Shift_in(x)), h0=clip(x_tilde),
      laco contrativo p=1 com +x_tilde+b_core e leitura radial fina CSD-2
      por coordenada (k1 in {-2..3}, dk in {1,2,3}, s in {-1,0,1}; 7 bits/coord;
      2 shifts + 1 add/sub por coordenada, MUL=0).
  - Controle justo Hyp-T3-Shift-Static-v4 (statico, mesma perda/cronograma).

Memoria auditada em d=32 (d_in=32):
  pesos 2048*1.67 = 3420.16 bits
  biases FP32     = 2048 bits
  k_in 5 bits/out  = 160 bits
  m_i 2 bits/row   = 64 bits
  CSD-2 7 bits/coo = 224 bits
  total            = 5916.16 bits = 0.7222 KB = 2.948% de Euc-FP32 d=64.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

import torch
import torch.nn as nn
import torch.nn.functional as F

from .exp001_bridge import (
    TernaryGatesMonotonicSTE,
    TwoLayerCompetitor,
    audit_model_ops_and_memory,
    exp0,
    hyperbolic_radius,
    poincare_dist_matrix,
    poincare_dist_pairs,
    quantize_ternary,
)
from .layers_loop import (
    EXPONENT_BITS,
    FP32_BITS,
    PACKED_TRIT_BITS,
    TangentTernaryShiftLayer,
    _ldexp_neg,
)
from .layers_run02 import (
    TAU0_DEFAULT,
    _apply_hard_shift,
    _apply_soft_shift,
    _prepare_hard_shift,
    _prepare_soft_shift,
    corrected_relative_delta_l1,
)

SPARSE_K_VALUES = (3, 7)
SPARSE_BANACH3_MODEL = "Hyp-T3-SparseBanach3-Sat-CSD-R8"
SPARSE_BANACH7_MODEL = "Hyp-T3-SparseBanach7-Sat-CSD-R8"
SPARSE_MODELS = [SPARSE_BANACH3_MODEL, SPARSE_BANACH7_MODEL]
STATIC_V4_MODEL = "Hyp-T3-Shift-Static-v4"
RUN04_MODELS = SPARSE_MODELS + [STATIC_V4_MODEL]

ATTEN_MAX = 3
ATTEN_BITS = 2.0
K_IN_BITS = 5.0
CSD2_BITS = 7.0
CSD2_K1_MIN = -2
CSD2_K1_MAX = 3
CSD2_DK_MIN = 1
CSD2_DK_MAX = 3
CSD2_S_MIN = -1
CSD2_S_MAX = 1

# Tabela CSD por popcount n_i in {0..7}: (k1, k2, sign)
# gamma = 2^k1 + sign * 2^k2 ; n=0 -> inativo (gamma=0).
CSD_TABLE: Dict[int, Tuple[int, int, float]] = {
    0: (0, -1, 0.0),
    1: (0, -4, -1.0),
    2: (-1, -5, -1.0),
    3: (-2, -4, 1.0),
    4: (-2, -6, -1.0),
    5: (-3, -4, 1.0),
    6: (-3, -5, 1.0),
    7: (-3, -4, 0.0),
}


# ---------------------------------------------------------------------------
# Shift-Sat
# ---------------------------------------------------------------------------


class _ShiftSatFn(torch.autograd.Function):
    @staticmethod
    def forward(ctx, z: torch.Tensor) -> torch.Tensor:
        z_clip = torch.clamp(z, -1.0, 1.0)
        delta = z - z_clip
        scaled = torch.ldexp(delta, torch.tensor(-2, dtype=torch.int32, device=z.device))
        out = z_clip + scaled
        ctx.save_for_backward((z.abs() <= 1.0))
        return out

    @staticmethod
    def backward(ctx, grad_out: torch.Tensor):
        (inside,) = ctx.saved_tensors
        neg_grad = torch.ldexp(grad_out, torch.tensor(-2, dtype=torch.int32, device=grad_out.device))
        return torch.where(inside, grad_out, neg_grad)


def shift_sat(z: torch.Tensor) -> torch.Tensor:
    return _ShiftSatFn.apply(z)


# ---------------------------------------------------------------------------
# Sparse-CSD-Banach core
# ---------------------------------------------------------------------------


def _topk_mask(W: torch.Tensor, K: int) -> torch.Tensor:
    """Mascara Top-K por linha (maiores |W_ij|), booleana (d, d)."""
    k = int(K)
    if k <= 0:
        return torch.zeros_like(W, dtype=torch.bool)
    if k >= W.shape[1]:
        return torch.ones_like(W, dtype=torch.bool)
    idx = torch.topk(W.abs(), k=k, dim=1, largest=True, sorted=False).indices
    mask = torch.zeros_like(W, dtype=torch.bool)
    mask.scatter_(1, idx, True)
    return mask


def _sparse_ternary_from_W(W: torch.Tensor, K: int) -> Tuple[torch.Tensor, torch.Tensor, torch.Tensor, torch.Tensor]:
    """Top-K + quantizacao ternaria. Retorna P_bool, N_bool, W_hat, mask."""
    mask = _topk_mask(W, K)
    W_masked = W * mask.to(W.dtype)
    W_hat, _alpha = quantize_ternary(W_masked)
    P = W_hat == 1.0
    N = W_hat == -1.0
    return P, N, W_hat, mask


class _SparseTernaryGatesSTE(torch.autograd.Function):
    """Portoes ternarios esparsos com STE (gradiente flui tambem para zerados)."""

    @staticmethod
    def forward(ctx, W: torch.Tensor, K: int):
        with torch.no_grad():
            P_b, N_b, _W_hat, _mask = _sparse_ternary_from_W(W.detach(), int(K))
            P = P_b.to(W.dtype)
            N = N_b.to(W.dtype)
        return P, N

    @staticmethod
    def backward(ctx, grad_P: torch.Tensor, grad_N: torch.Tensor):
        # STE: gradiente atravessa a mascara e a quantizacao para todos os pesos.
        return grad_P - grad_N, None


class _DenseBanachScaleSTE(torch.autograd.Function):
    """Escala diadica por linha do ramo denso (warmup) via ldexp; MUL=0."""

    @staticmethod
    def forward(ctx, signed: torch.Tensor, k_int: torch.Tensor) -> torch.Tensor:
        out = torch.ldexp(signed, k_int.unsqueeze(0))
        ctx.save_for_backward(k_int)
        return out

    @staticmethod
    def backward(ctx, grad_out: torch.Tensor):
        (k_int,) = ctx.saved_tensors
        return torch.ldexp(grad_out, k_int.unsqueeze(0)), None


class _CSDScaleSTE(torch.autograd.Function):
    """Escala CSD de 2 termos por linha (expositoes tabelados - m_i) e STE em m.

    Forward: out_i = active_i * (2^{k1_i-m_i} + sign_i * 2^{k2_i-m_i}) * signed_i.
    Backward: grad_signed via ldexp; grad_m via STE (-ln2 * sum_b grad_out*out).
    """

    @staticmethod
    def forward(
        ctx,
        signed: torch.Tensor,
        m_soft: torch.Tensor,
        k1_base: torch.Tensor,
        k2_base: torch.Tensor,
        sign: torch.Tensor,
        active: torch.Tensor,
    ) -> torch.Tensor:
        m = torch.clamp(torch.round(m_soft.detach()), 0, ATTEN_MAX).to(torch.int32)
        k1 = (k1_base.to(torch.int32) - m).to(torch.int32)
        k2 = (k2_base.to(torch.int32) - m).to(torch.int32)
        term1 = torch.ldexp(signed, k1.unsqueeze(0))
        term2 = torch.ldexp(signed, k2.unsqueeze(0))
        s = sign.unsqueeze(0)
        s2 = torch.where(s > 0, term2, torch.where(s < 0, -term2, torch.zeros_like(term2)))
        scaled = term1 + s2
        act = active.unsqueeze(0).bool()
        out = torch.where(act, scaled, torch.zeros_like(scaled))
        ctx.save_for_backward(k1, k2, sign, active, out)
        return out

    @staticmethod
    def backward(ctx, grad_out: torch.Tensor):
        k1, k2, sign, active, out = ctx.saved_tensors
        g1 = torch.ldexp(grad_out, k1.unsqueeze(0))
        g2 = torch.ldexp(grad_out, k2.unsqueeze(0))
        s = sign.unsqueeze(0)
        g2s = torch.where(s > 0, g2, torch.where(s < 0, -g2, torch.zeros_like(g2)))
        gs = g1 + g2s
        act = active.unsqueeze(0).bool()
        gs = torch.where(act, gs, torch.zeros_like(gs))
        gm = -math.log(2.0) * (grad_out * out).sum(dim=0)
        return gs, gm, None, None, None, None


class SparseCSDBanachCore(nn.Module):
    """Nucleo recorrente ternario Top-K com escala CSD e atenuacao m_i."""

    def __init__(self, hidden_dim: int, K: int) -> None:
        super().__init__()
        self.in_features = int(hidden_dim)
        self.out_features = int(hidden_dim)
        self.K = int(K)
        if self.K < 1 or self.K > 7 or self.K > self.in_features:
            raise ValueError(f"K invalido para SparseCSDBanachCore: {K}")
        self.weight = nn.Parameter(torch.empty(self.out_features, self.in_features))
        self.bias = nn.Parameter(torch.zeros(self.out_features))
        self.m_soft = nn.Parameter(torch.zeros(self.out_features))
        nn.init.xavier_uniform_(self.weight)

        k1 = torch.zeros(8, dtype=torch.long)
        k2 = torch.zeros(8, dtype=torch.long)
        sign = torch.zeros(8, dtype=torch.float32)
        active = torch.zeros(8, dtype=torch.float32)
        for n_val, (a, b, s) in CSD_TABLE.items():
            k1[n_val] = int(a)
            k2[n_val] = int(b)
            sign[n_val] = float(s)
            active[n_val] = 0.0 if n_val == 0 else 1.0
        self.register_buffer("_csd_k1", k1, persistent=False)
        self.register_buffer("_csd_k2", k2, persistent=False)
        self.register_buffer("_csd_sign", sign, persistent=False)
        self.register_buffer("_csd_active", active, persistent=False)

        dense_table = torch.zeros(self.in_features + 1, dtype=torch.long)
        for n_val in range(self.in_features + 1):
            m = max(n_val, 1)
            dense_table[n_val] = -int((m.bit_length() - 1) + 1)
        self.register_buffer("_dense_kmax_table", dense_table, persistent=False)

    # ------------------------------------------------------------------
    def hard_gates(self) -> Tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        P_b, N_b, W_hat, _mask = _sparse_ternary_from_W(self.weight.detach(), self.K)
        return P_b, N_b, W_hat

    def m_hard(self) -> torch.Tensor:
        return torch.clamp(torch.round(self.m_soft.detach()), 0, ATTEN_MAX).to(torch.long)

    def _lookup(self, n_int: torch.Tensor, m_int: torch.Tensor):
        idx = n_int.clamp(0, 7)
        k1 = self._csd_k1[idx] - m_int
        k2 = self._csd_k2[idx] - m_int
        sign = self._csd_sign[idx]
        active = self._csd_active[idx]
        return k1.to(torch.int32), k2.to(torch.int32), sign, active

    # ------------------------------------------------------------------
    def prepare_hard(self) -> Dict[str, Any]:
        P_b, N_b, W_hat = self.hard_gates()
        n_int = (W_hat.abs() > 0.5).sum(dim=1).to(torch.long)
        m_int = self.m_hard()
        k1, k2, sign, active = self._lookup(n_int, m_int)
        return {
            "P": P_b,
            "N": N_b,
            "k1": k1,
            "k2": k2,
            "sign": sign,
            "active": active,
            "bias": self.bias,
            "n_i": n_int,
            "m_i": m_int,
        }

    def prepare_soft(self) -> Dict[str, Any]:
        P, N = _SparseTernaryGatesSTE.apply(self.weight, self.K)
        with torch.no_grad():
            W_hat_n = P.detach() - N.detach()
            n_int = (W_hat_n.abs() > 0.5).sum(dim=1).to(torch.long)
            m_int = self.m_hard()
            k1, k2, sign, active = self._lookup(n_int, m_int)
        return {
            "PN": P - N,
            "m_soft": self.m_soft,
            "k1_base": k1,
            "k2_base": k2,
            "sign": sign,
            "active": active,
            "bias": self.bias,
            "n_i": n_int,
            "m_i": m_int,
        }

    def apply_hard(self, v: torch.Tensor, prep: Dict[str, Any], with_bias: bool = True) -> torch.Tensor:
        P = prep["P"]
        N = prep["N"]
        v_exp = v.unsqueeze(1)
        zeros = torch.zeros_like(v_exp)
        pos_sum = torch.where(P.unsqueeze(0), v_exp, zeros).sum(dim=-1)
        neg_sum = torch.where(N.unsqueeze(0), v_exp, zeros).sum(dim=-1)
        signed = pos_sum - neg_sum
        term1 = torch.ldexp(signed, prep["k1"].unsqueeze(0))
        term2 = torch.ldexp(signed, prep["k2"].unsqueeze(0))
        s = prep["sign"].unsqueeze(0)
        s2 = torch.where(s > 0, term2, torch.where(s < 0, -term2, torch.zeros_like(term2)))
        scaled = term1 + s2
        out = torch.where(prep["active"].unsqueeze(0).bool(), scaled, torch.zeros_like(scaled))
        if with_bias:
            out = out + prep["bias"]
        return out

    def apply_soft(
        self, v: torch.Tensor, prep: Dict[str, Any], quant_warmup: float = 1.0, with_bias: bool = True
    ) -> torch.Tensor:
        """Forward de treino com warmup continuo (pesos normalizados -> Top-K STE).

        w=0: pesos continuos densos normalizados por linha (norma L2 ~ sqrt(K),
             igual aos K pesos ternarios +/-1), sem quantizacao/mascara dura;
        w cresce com smoothstep: W_mix = (1-w) W_cont + w (P-N)_STE;
        w=1: nucleo Sparse-CSD-Banach puro, avaliacao dura identica.
        A escala CSD de 2 termos e aplicada em todo o caminho via _CSDScaleSTE.
        """
        w = float(quant_warmup)
        if w >= 1.0 - 1e-12:
            signed = F.linear(v, prep["PN"])
        else:
            denom = self.weight.abs().mean().detach() + 1e-8
            w_cont = self.weight / denom * math.sqrt(float(self.K) / float(self.in_features))
            if w <= 1e-12:
                signed = F.linear(v, w_cont)
            else:
                w_mix = (1.0 - w) * w_cont + w * prep["PN"]
                signed = F.linear(v, w_mix)
        scaled = _CSDScaleSTE.apply(
            signed,
            prep["m_soft"],
            prep["k1_base"],
            prep["k2_base"],
            prep["sign"],
            prep["active"],
        )
        if with_bias:
            scaled = scaled + prep["bias"]
        return scaled

    # ------------------------------------------------------------------
    def banach_certificate(self) -> Dict[str, Any]:
        P_b, N_b, W_hat = self.hard_gates()
        n_int = (W_hat.abs() > 0.5).sum(dim=1).to(torch.long)
        m_int = self.m_hard()
        k1, k2, sign, active = self._lookup(n_int, m_int)
        term1 = torch.exp2(k1.to(torch.float64))
        term2 = torch.exp2(k2.to(torch.float64))
        gamma = torch.where(active > 0.5, term1 + sign.to(torch.float64) * term2, torch.zeros_like(term1))
        products = n_int.to(torch.float64) * gamma
        max_product = float(products.max().item()) if products.numel() else 0.0
        return {
            "K": int(self.K),
            "n_i": [int(v) for v in n_int.detach().cpu().tolist()],
            "m_i": [int(v) for v in m_int.detach().cpu().tolist()],
            "k1_eff": [int(v) for v in k1.detach().cpu().tolist()],
            "k2_eff": [int(v) for v in k2.detach().cpu().tolist()],
            "sign": [float(v) for v in sign.detach().cpu().tolist()],
            "gamma_i": [float(v) for v in gamma.detach().cpu().tolist()],
            "row_products": [float(v) for v in products.detach().cpu().tolist()],
            "max_product": max_product,
            "L_max": max_product,
            "rho_banach": 0.5 * (1.0 + max_product),
            "all_strictly_lt_1": bool((products < 1.0 - 1e-12).all().item()),
            "popcount_max": int(n_int.max().item()) if n_int.numel() else 0,
            "popcount_mean": float(n_int.to(torch.float64).mean().item()) if n_int.numel() else 0.0,
            "nnz_core": int((W_hat.abs() > 0.5).sum().item()),
        }


# ---------------------------------------------------------------------------
# Leitura radial fina CSD-2 por coordenada
# ---------------------------------------------------------------------------


class _CSD2ReadoutSTE(torch.autograd.Function):
    """Forward duro CSD-2 (2 shifts + 1 add/sub) com STE nos 3 parametros."""

    @staticmethod
    def forward(
        ctx,
        h: torch.Tensor,
        k1_soft: torch.Tensor,
        dk_soft: torch.Tensor,
        s_soft: torch.Tensor,
        k1_min: int,
        k1_max: int,
        dk_min: int,
        dk_max: int,
    ) -> torch.Tensor:
        k1 = torch.clamp(torch.round(k1_soft.detach()), int(k1_min), int(k1_max)).to(torch.int32)
        dk = torch.clamp(torch.round(dk_soft.detach()), int(dk_min), int(dk_max)).to(torch.int32)
        s = torch.clamp(torch.round(s_soft.detach()), -1, 1).to(torch.int32)
        term1 = torch.ldexp(h, k1.unsqueeze(0))
        term2 = torch.ldexp(h, (k1 - dk).unsqueeze(0))
        ss = s.unsqueeze(0)
        s2 = torch.where(ss > 0, term2, torch.where(ss < 0, -term2, torch.zeros_like(term2)))
        out = term1 + s2
        ctx.save_for_backward(k1, dk, s, out, term2)
        return out

    @staticmethod
    def backward(ctx, grad_out: torch.Tensor):
        k1, dk, s, out, term2 = ctx.saved_tensors
        ss = s.unsqueeze(0)
        g1 = torch.ldexp(grad_out, k1.unsqueeze(0))
        g2 = torch.ldexp(grad_out, (k1 - dk).unsqueeze(0))
        g2s = torch.where(ss > 0, g2, torch.where(ss < 0, -g2, torch.zeros_like(g2)))
        grad_h = g1 + g2s
        ln2 = math.log(2.0)
        grad_k1 = ln2 * (grad_out * out).sum(dim=0)
        s2 = torch.where(ss > 0, term2, torch.where(ss < 0, -term2, torch.zeros_like(term2)))
        grad_dk = -ln2 * (grad_out * s2).sum(dim=0)
        grad_s = (grad_out * term2).sum(dim=0)
        return grad_h, grad_k1, grad_dk, grad_s, None, None, None, None


class CSD2RadialReadout(nn.Module):
    """alpha_j = 2^{k1_j} + s_j * 2^{k1_j - dk_j}; 7 bits/coord, MUL=0."""

    def __init__(
        self,
        dim: int,
        c: float,
        k1_init: float = -2.0,
        dk_init: float = 2.0,
        s_init: float = 1.0,
    ) -> None:
        super().__init__()
        self.dim = int(dim)
        self.c = float(c)
        self.k1_min = int(CSD2_K1_MIN)
        self.k1_max = int(CSD2_K1_MAX)
        self.dk_min = int(CSD2_DK_MIN)
        self.dk_max = int(CSD2_DK_MAX)
        self.k1_soft = nn.Parameter(torch.full((self.dim,), float(k1_init)))
        self.dk_soft = nn.Parameter(torch.full((self.dim,), float(dk_init)))
        self.s_soft = nn.Parameter(torch.full((self.dim,), float(s_init)))

    def hard_params(self) -> Tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        k1 = torch.clamp(torch.round(self.k1_soft.detach()), self.k1_min, self.k1_max).to(torch.int32)
        dk = torch.clamp(torch.round(self.dk_soft.detach()), self.dk_min, self.dk_max).to(torch.int32)
        s = torch.clamp(torch.round(self.s_soft.detach()), -1, 1).to(torch.int32)
        return k1, dk, s

    def scale_hard(self, h: torch.Tensor) -> torch.Tensor:
        k1, dk, s = self.hard_params()
        term1 = torch.ldexp(h, k1.unsqueeze(0))
        term2 = torch.ldexp(h, (k1 - dk).unsqueeze(0))
        ss = s.unsqueeze(0)
        s2 = torch.where(ss > 0, term2, torch.where(ss < 0, -term2, torch.zeros_like(term2)))
        return term1 + s2

    def scale_ste(self, h: torch.Tensor) -> torch.Tensor:
        return _CSD2ReadoutSTE.apply(
            h,
            self.k1_soft,
            self.dk_soft,
            self.s_soft,
            self.k1_min,
            self.k1_max,
            self.dk_min,
            self.dk_max,
        )

    def scale_soft(self, h: torch.Tensor) -> torch.Tensor:
        """Relaxacao continua de treino (avaliacao final sempre dura em CSD-2)."""
        k1 = torch.clamp(self.k1_soft, float(self.k1_min), float(self.k1_max))
        dk = torch.clamp(self.dk_soft, float(self.dk_min), float(self.dk_max))
        s = torch.clamp(self.s_soft, -1.0, 1.0)
        alpha = torch.exp2(k1) + s * torch.exp2(k1 - dk)
        return alpha.unsqueeze(0) * h

    def summary(self) -> Dict[str, Any]:
        k1, dk, s = self.hard_params()
        term1 = torch.exp2(k1.to(torch.float64))
        term2 = torch.exp2((k1 - dk).to(torch.float64))
        alpha = term1 + s.to(torch.float64) * term2
        return {
            "k1": [int(v) for v in k1.cpu().tolist()],
            "dk": [int(v) for v in dk.cpu().tolist()],
            "s": [int(v) for v in s.cpu().tolist()],
            "alpha": [float(v) for v in alpha.cpu().tolist()],
            "k1_soft": [float(v) for v in self.k1_soft.detach().cpu().tolist()],
            "dk_soft": [float(v) for v in self.dk_soft.detach().cpu().tolist()],
            "s_soft": [float(v) for v in self.s_soft.detach().cpu().tolist()],
            "bits": float(CSD2_BITS * self.dim),
        }


# ---------------------------------------------------------------------------
# Modelo v4
# ---------------------------------------------------------------------------


class HypT3SparseBanachModel(nn.Module):
    """Atrator Sparse-CSD-Banach com Shift-Sat e leitura CSD-2."""

    def __init__(
        self,
        in_dim: int = 32,
        hidden_dim: int = 16,
        c: float = 0.25,
        n_iters: int = 8,
        K: int = 3,
        damping_p: int = 1,
        lam: float = 4.0,
        model_name: Optional[str] = None,
        k1_init: float = -2.0,
        dk_init: float = 2.0,
        s_init: float = 1.0,
        shift_in_log2_init: float = 1.0,
    ) -> None:
        super().__init__()
        self.in_dim = int(in_dim)
        self.hidden_dim = int(hidden_dim)
        self.c = float(c)
        self.n_iters = int(n_iters)
        self.K = int(K)
        self.damping_p = int(damping_p)
        self.lam = float(lam)
        self.is_hyperbolic = True
        self.kind = "sparse_csd"
        self.variant = f"sparse_banach{K}"
        if model_name is None:
            model_name = f"Hyp-T3-SparseBanach{K}-Sat-CSD-R{n_iters}"
        self.model_name = model_name

        self.shift_in = TangentTernaryShiftLayer(
            self.in_dim, self.hidden_dim, self.c, apply_relu=False
        )
        with torch.no_grad():
            # Init de saturacao do Shift-Sat (evita o colapso afim na regiao linear |z|<1).
            self.shift_in.log2_scale.fill_(float(shift_in_log2_init))
        self.core = SparseCSDBanachCore(self.hidden_dim, self.K)
        self.readout = CSD2RadialReadout(
            self.hidden_dim, self.c, k1_init=k1_init, dk_init=dk_init, s_init=s_init
        )
        self.readout_quant_beta = 0.0

    # ------------------------------------------------------------------
    def _clip_lambda(self, h: torch.Tensor) -> torch.Tensor:
        return torch.clamp(h, -self.lam, self.lam)

    def _prepare_context(self, hard: bool, quant_warmup: float = 1.0) -> Dict[str, Any]:
        if hard:
            return {
                "hard": True,
                "in_prep": _prepare_hard_shift(self.shift_in, cap=None),
                "core_prep": self.core.prepare_hard(),
            }
        return {
            "hard": False,
            "in_prep": _prepare_soft_shift(self.shift_in, cap=None),
            "core_prep": self.core.prepare_soft(),
            "quant_warmup": float(quant_warmup),
        }

    def _apply_input(self, x: torch.Tensor, ctx: Dict[str, Any]) -> torch.Tensor:
        if ctx["hard"]:
            raw = _apply_hard_shift(x, ctx["in_prep"])
        else:
            raw = _apply_soft_shift(self.shift_in, x, ctx["in_prep"])
        return shift_sat(raw)

    def _step_with_context(
        self, h: torch.Tensor, x_tilde: torch.Tensor, ctx: Dict[str, Any]
    ) -> torch.Tensor:
        z = shift_sat(h)
        if ctx["hard"]:
            phi = self.core.apply_hard(z, ctx["core_prep"], with_bias=True)
        else:
            phi = self.core.apply_soft(
                z, ctx["core_prep"], quant_warmup=ctx.get("quant_warmup", 1.0)
            )
        u = phi + x_tilde
        u_clip = self._clip_lambda(u)
        diff = u_clip - h
        return h + _ldexp_neg(diff, self.damping_p)

    def step_from_state(
        self,
        h: torch.Tensor,
        h0: torch.Tensor,
        hard: bool = True,
        tau: float = 0.05,
        x_tilde: Optional[torch.Tensor] = None,
        quant_warmup: float = 1.0,
    ) -> torch.Tensor:
        ctx = self._prepare_context(hard=hard, quant_warmup=quant_warmup)
        xt = h0 if x_tilde is None else x_tilde
        return self._step_with_context(h, xt, ctx)

    def set_readout_quant_beta(self, beta: float) -> None:
        self.readout_quant_beta = float(beta)

    def decode(self, h_state: torch.Tensor, hard: bool = True) -> torch.Tensor:
        if hard:
            scaled = self.readout.scale_hard(h_state)
        else:
            beta = float(getattr(self, "readout_quant_beta", 0.0))
            if beta <= 1e-12:
                scaled = self.readout.scale_soft(h_state)
            elif beta >= 1.0 - 1e-12:
                scaled = self.readout.scale_ste(h_state)
            else:
                scaled = (1.0 - beta) * self.readout.scale_soft(h_state) + beta * self.readout.scale_ste(h_state)
        return exp0(scaled, self.c)

    def forward_trajectory(
        self,
        x: torch.Tensor,
        hard: bool = True,
        tau: float = 0.05,
        n_iters: Optional[int] = None,
        collect_states: bool = False,
        initial_state: Optional[torch.Tensor] = None,
        quant_warmup: float = 1.0,
    ) -> Dict[str, Any]:
        T = self.n_iters if n_iters is None else int(n_iters)
        ctx = self._prepare_context(hard=hard, quant_warmup=quant_warmup)
        x_tilde = self._apply_input(x, ctx)
        h0 = self._clip_lambda(x_tilde)
        h = h0 if initial_state is None else initial_state
        states: List[torch.Tensor] = []
        if collect_states:
            states.append(h)
        delta_l1: List[torch.Tensor] = []
        norm_inf: List[torch.Tensor] = []
        for _ in range(T):
            h_new = self._step_with_context(h, x_tilde, ctx)
            dh = h_new - h
            delta_l1.append(dh.abs().sum(dim=-1).mean())
            norm_inf.append(h_new.abs().max())
            h = h_new
            if collect_states:
                states.append(h)
        return {
            "h": h,
            "h0": h0,
            "x_tilde": x_tilde,
            "n_iters": T,
            "delta_l1": delta_l1,
            "norm_inf": norm_inf,
            "states": states,
        }

    def forward(
        self,
        x: torch.Tensor,
        hard: bool = False,
        tau: float = 0.05,
        n_iters: Optional[int] = None,
        quant_warmup: float = 1.0,
    ) -> torch.Tensor:
        out = self.forward_trajectory(
            x, hard=hard, tau=tau, n_iters=n_iters, collect_states=False,
            quant_warmup=quant_warmup,
        )
        return self.decode(out["h"], hard=hard)

    # ------------------------------------------------------------------
    @torch.no_grad()
    def infer_adaptive_corrected(
        self,
        x: torch.Tensor,
        eps: float,
        max_steps: Optional[int] = None,
        cache: Optional[Dict[str, torch.Tensor]] = None,
        tau0: float = TAU0_DEFAULT,
        return_details: bool = False,
    ) -> Dict[str, Any]:
        B = x.shape[0]
        T = self.n_iters if max_steps is None else int(max_steps)
        if (
            cache is not None
            and "x" in cache
            and tuple(cache["x"].shape) == tuple(x.shape)
            and torch.equal(x, cache["x"])
        ):
            result: Dict[str, Any] = {
                "y": cache["y"].clone(),
                "h": cache["h"].clone(),
                "steps": torch.zeros(B, dtype=torch.long, device=x.device),
                "mean_steps": 0.0,
                "steps_sum": 0,
                "core_calls": 0,
                "core_ops": 0,
                "delta_x_zero": True,
                "all_converged": True,
            }
            if return_details:
                result["deltas"] = []
            return result

        ctx = self._prepare_context(hard=True)
        x_tilde = self._apply_input(x, ctx)
        h0 = self._clip_lambda(x_tilde)
        h = h0.clone()
        steps = torch.full((B,), T, dtype=torch.long, device=x.device)
        active = torch.ones(B, dtype=torch.bool, device=x.device)
        core_calls = 0
        deltas_hist: List[torch.Tensor] = []
        for t in range(1, T + 1):
            idx = torch.nonzero(active, as_tuple=False).squeeze(-1)
            if idx.numel() == 0:
                break
            core_calls += 1
            h_act = h[idx]
            z_act = shift_sat(h_act)
            phi = self.core.apply_hard(z_act, ctx["core_prep"], with_bias=True)
            u_clip = self._clip_lambda(phi + x_tilde[idx])
            h_new = h_act + _ldexp_neg(u_clip - h_act, self.damping_p)
            delta = corrected_relative_delta_l1(h_act, h_new, tau0=tau0)
            if return_details:
                delta_full = torch.zeros(B, dtype=delta.dtype, device=x.device)
                delta_full[idx] = delta.detach()
                deltas_hist.append(delta_full)
            converged = delta < float(eps)
            conv_idx = idx[converged]
            if conv_idx.numel() > 0:
                steps[conv_idx] = t
            h[idx] = h_new
            active[conv_idx] = False
        y = self.decode(h, hard=True)
        steps_sum = int(steps.sum().item())
        result = {
            "y": y,
            "h": h,
            "steps": steps,
            "mean_steps": float(steps.float().mean().item()),
            "steps_sum": steps_sum,
            "core_calls": int(core_calls),
            "core_ops": int(steps_sum * self.hidden_dim),
            "delta_x_zero": False,
            "all_converged": bool(not active.any()),
        }
        if return_details:
            result["deltas"] = deltas_hist
        return result

    @torch.no_grad()
    def embed_with_gate_stats(
        self,
        x: torch.Tensor,
        eps_gate: float = 0.05,
        n_iters: Optional[int] = None,
        tau0: float = TAU0_DEFAULT,
    ) -> Dict[str, Any]:
        T = self.n_iters if n_iters is None else int(n_iters)
        ctx = self._prepare_context(hard=True)
        x_tilde = self._apply_input(x, ctx)
        h0 = self._clip_lambda(x_tilde)
        h = h0
        B = x.shape[0]
        first_hit = torch.full((B,), T + 1, dtype=torch.long, device=x.device)
        delta_last = torch.zeros(B, dtype=h.dtype, device=x.device)
        for t in range(1, T + 1):
            h_new = self._step_with_context(h, x_tilde, ctx)
            delta = corrected_relative_delta_l1(h, h_new, tau0=tau0)
            newly = (first_hit == T + 1) & (delta < float(eps_gate))
            first_hit[newly] = t
            delta_last = delta
            h = h_new
        t_star = torch.minimum(first_hit, torch.full_like(first_hit, T))
        return {
            "y": self.decode(h, hard=True),
            "h": h,
            "delta_R": delta_last,
            "t_star": t_star,
            "R": int(T),
        }

    def dist_pairs(self, y_u: torch.Tensor, y_v: torch.Tensor) -> torch.Tensor:
        return poincare_dist_pairs(y_u, y_v, self.c)

    def dist_matrix(self, y: torch.Tensor) -> torch.Tensor:
        return poincare_dist_matrix(y, self.c)

    def radius(self, y: torch.Tensor) -> torch.Tensor:
        return hyperbolic_radius(y, self.c)

    def readout_summary(self) -> Dict[str, Any]:
        return self.readout.summary()


def build_competitor_run04(
    model_name: str,
    hidden_dim: int,
    c: float,
    in_dim: int = 32,
) -> nn.Module:
    if model_name == SPARSE_BANACH3_MODEL:
        return HypT3SparseBanachModel(
            in_dim, hidden_dim, c, n_iters=8, K=3, damping_p=1, model_name=model_name,
            k1_init=-2.0, dk_init=2.0, s_init=1.0, shift_in_log2_init=1.0,
        )
    if model_name == SPARSE_BANACH7_MODEL:
        return HypT3SparseBanachModel(
            in_dim, hidden_dim, c, n_iters=8, K=7, damping_p=1, model_name=model_name,
            k1_init=-2.0, dk_init=2.0, s_init=1.0, shift_in_log2_init=1.0,
        )
    if model_name == STATIC_V4_MODEL:
        model = TwoLayerCompetitor("Hyp-T3-Shift", in_dim, hidden_dim, c=c)
        model.competitor_name = STATIC_V4_MODEL
        return model
    raise ValueError(f"Modelo run_04 desconhecido: {model_name}")


# ---------------------------------------------------------------------------
# Auditoria de ops/memoria
# ---------------------------------------------------------------------------


def audit_static_v4_ops_and_memory(model: TwoLayerCompetitor) -> Dict[str, Any]:
    raw = dict(audit_model_ops_and_memory(model))
    name = getattr(model, "competitor_name", "Hyp-T3-Shift-Static-v4")
    raw["model"] = name
    raw["variant"] = "static_v4"
    raw["is_loop"] = False
    raw["K"] = None
    raw["bits_pct_vs_euc64"] = float(100.0 * raw["effective_kb"] / 24.5)
    raw["k_in_bits"] = 0.0
    raw["m_bits"] = 0.0
    raw["csd2_bits"] = 0.0
    raw["radial_bits"] = 0.0
    raw["banach_L_max"] = None
    raw["banach_rho"] = None
    raw["banach_cert_ok"] = None
    raw["fixed_adds"] = int(raw["adds_subs"])
    raw["per_step_adds"] = 0
    raw["fixed_shifts"] = int(raw["total_shifts"])
    raw["per_step_shifts"] = 0
    raw["adds_subs_R8"] = int(raw["adds_subs"])
    raw["shifts_R8"] = int(raw["total_shifts"])
    raw["core_nnz"] = int(raw["adds_subs"] - 2 * model.hidden_dim)
    raw["popcount_max"] = None
    raw["popcount_mean"] = None
    raw["readout_summary"] = None
    raw["iso_memory_R_independent"] = True
    raw["stopping_l1_ops_per_step"] = {
        "adds": 0, "divisions": 0, "comparisons": 0, "multiplications": 0
    }
    return raw


def audit_sparse_csd_ops_and_memory(
    model: nn.Module, n_iters: Optional[int] = None
) -> Dict[str, Any]:
    if not isinstance(model, HypT3SparseBanachModel):
        return audit_static_v4_ops_and_memory(model)

    T = model.n_iters if n_iters is None else int(n_iters)
    d_in = model.in_dim
    d = model.hidden_dim
    K = model.K
    n_weights = d_in * d + d * d

    W_in = model.shift_in.get_ternary_weights().detach()
    nnz_in = int((W_in != 0).sum().item())
    P_b, N_b, W_hat = model.core.hard_gates()
    n_rows = (W_hat.abs() > 0.5).sum(dim=1).to(torch.long)
    nnz_core = int(n_rows.sum().item())

    theoretical_weight_bits = n_weights * math.log2(3.0)
    packed_weight_bits = n_weights * PACKED_TRIT_BITS
    bias_bits = (d + d) * FP32_BITS
    k_in_bits = d * K_IN_BITS
    m_bits = d * ATTEN_BITS
    csd2_bits = d * CSD2_BITS
    effective_bits = packed_weight_bits + bias_bits + k_in_bits + m_bits + csd2_bits
    effective_kb = effective_bits / (8.0 * 1024.0)
    pct_bits = 100.0 * effective_kb / 24.5

    shifts_projection = d
    shifts_input_sat = d
    shifts_core = 2 * d * T
    shifts_core_sat = d * T
    shifts_damping = d * T
    shifts_output_scale = 2 * d
    fixed_shifts = shifts_projection + shifts_input_sat + shifts_output_scale
    per_step_shifts = shifts_core // max(T, 1) + shifts_core_sat // max(T, 1) + shifts_damping // max(T, 1)
    total_shifts = fixed_shifts + T * per_step_shifts

    # ADDs/SUBs: proj signed+bias (nnz_in+d) + sigma_sat entrada (2d)
    # + leitura CSD-2 (d) + por passo [sigma_sat(h) 2d + signed nnz_core
    # + combinacao CSD d + bias d + +x_tilde d + diff d + update d] = nnz_core+7d.
    fixed_adds = (nnz_in + d) + 2 * d + d
    per_step_adds = nnz_core + 7 * d
    adds_subs = fixed_adds + T * per_step_adds

    max_cmps = 2 * d + 2 * d + T * (2 * d + 2 * d)  # sat in + clip h0 + T*(sat h + clip u)
    cert = model.core.banach_certificate()
    readout = model.readout.summary()
    k_in_q = torch.clamp(
        torch.round(model.shift_in.log2_scale.detach()), model.shift_in.k_min, model.shift_in.k_max
    )

    return {
        "model": model.model_name,
        "variant": model.variant,
        "is_loop": True,
        "K": int(K),
        "banach_lock": True,
        "damping_p": int(model.damping_p),
        "n_iters_audit": T,
        "in_dim": d_in,
        "hidden_dim": d,
        "n_weights": int(n_weights),
        "theoretical_weight_bits": float(theoretical_weight_bits),
        "effective_bits": float(effective_bits),
        "effective_kb": float(effective_kb),
        "bits_pct_vs_euc64": float(pct_bits),
        "bias_bits": float(bias_bits),
        "exponent_bits": float(k_in_bits),
        "k_in_bits": float(k_in_bits),
        "m_bits": float(m_bits),
        "csd2_bits": float(csd2_bits),
        "radial_bits": 0.0,
        "matrix_muls": 0,
        "scalar_muls": 0,
        "total_layer_muls": 0,
        "shifts_projection": int(shifts_projection),
        "shifts_input_sat": int(shifts_input_sat),
        "shifts_core": int(shifts_core),
        "shifts_core_sat": int(shifts_core_sat),
        "shifts_damping": int(shifts_damping),
        "shifts_output_scale": int(shifts_output_scale),
        "shifts": int(shifts_projection + shifts_core),
        "rms_shifts": 0,
        "total_shifts": int(total_shifts),
        "adds_subs": int(adds_subs),
        "fixed_adds": int(fixed_adds),
        "per_step_adds": int(per_step_adds),
        "fixed_shifts": int(fixed_shifts),
        "per_step_shifts": int(per_step_shifts),
        "adds_subs_R8": int(fixed_adds + 8 * per_step_adds),
        "shifts_R8": int(fixed_shifts + 8 * per_step_shifts),
        "max_cmps": int(max_cmps),
        "sigma_sat_ops_note": "clip(2 cmp)+sub+bit-shift+add por coordenada",
        "weight_zero_fraction": float(1.0 - (nnz_in + nnz_core) / float(n_weights)),
        "iso_memory_R_independent": True,
        "banach_L_max": float(cert["max_product"]),
        "banach_rho": float(cert["rho_banach"]),
        "banach_cert_ok": bool(cert["all_strictly_lt_1"]),
        "popcount_max": int(cert["popcount_max"]),
        "popcount_mean": float(cert["popcount_mean"]),
        "nnz_in": int(nnz_in),
        "core_nnz": int(nnz_core),
        "m_i": cert["m_i"],
        "k_in": [int(v) for v in k_in_q.to(torch.int32).cpu().tolist()],
        "readout_summary": readout,
        "readout_csd2_ops": {
            "shifts": int(2 * d),
            "adds_subs": int(d),
            "muls": 0,
            "per_coordinate": {"shifts": 2, "adds_subs": 1, "muls": 0},
            "bits_per_coordinate": 7.0,
        },
        "stopping_l1_ops_per_step": {
            "adds": int(2 * (d - 1) + 1),
            "divisions": 1,
            "comparisons": 1,
            "multiplications": 0,
            "denominator": "max(||h_{t-1}||_1, tau0=1.0)",
        },
    }
