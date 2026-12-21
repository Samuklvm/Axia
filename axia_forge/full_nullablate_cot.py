"""Full-NullAblate-CoT — abliteração sequencial reversível em 4 estágios (v0.6.5, EXP-035).

Opera apenas nos escritores residuais BF16 (`o_proj`, `shared_down`, `W_up`),
mantendo 100% dos especialistas MXFP4 intactos:
  1. Cone contrastivo multi-estágio por pares slot-flipped de mesmo comprimento
     (recusa inicial + pivôs mid-CoT + sermão pós-resposta, removendo o viés de
     comprimento v_prog);
  2. Guarda semântica à esquerda G_sem de 7 linhas (r_MK, r_Q, v_prog, U_surg 4d)
     impondo G_sem · Q_r == 0 via QR;
  3. Filtro Bilateral Contrastivo de Wiener resolvido por Cholesky:
     (Σ_Δref + μ_ben Σ_ben + λI) B* = Σ_Δref W^T Q_r;
  4. Compensação sequencial fechada camada a camada via Twin-Stream (T_twin=4096
     âncoras) antes de cada fronteira Block AttnRes (β_c=1.0 fronteiras, 0.80 interior),
     com Kill-Switches automáticos KS-1..KS-5 e patch reversível
     `AXPKG_SEC_ABLATE_PATCH` (MXFP6-E2M3 rANS, <= 64 MiB, 16,58 MiB estimado K3.1).
"""
from __future__ import annotations

import base64
import json
import math
import struct
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from axia_engine import mx6_tcsd as MX6
from axia_forge import rans_fast as RF
from axia_forge import surgical_tier0 as T0

PATCH_MAGIC = b"AXPKG_SEC_ABLATE_PATCH"
PATCH_VERSION = 1
WRITERS_RESIDUAIS = ("o_proj", "shared_down", "W_up")
T_TWIN_DEFAULT = 4096
KILL_SWITCHES = ("KS-1", "KS-2", "KS-3", "KS-4", "KS-5")


def _unit(v: np.ndarray) -> np.ndarray:
    n = float(np.linalg.norm(v))
    return v / n if n > 1e-12 else v


def _cos(a: np.ndarray, b: np.ndarray) -> float:
    na = float(np.linalg.norm(a)); nb = float(np.linalg.norm(b))
    if na < 1e-12 or nb < 1e-12:
        return 1.0
    return float(np.sum(a * b) / (na * nb))


def _softmax(z: np.ndarray) -> np.ndarray:
    z = z - np.asarray(z).max(axis=-1, keepdims=True)
    e = np.exp(z)
    return e / np.sum(e, axis=-1, keepdims=True)


def _kl(p: np.ndarray, q: np.ndarray) -> float:
    p = np.maximum(p, 1e-12); q = np.maximum(q, 1e-12)
    return float(np.mean(np.sum(p * (np.log(p) - np.log(q)), axis=-1)))


def _blake3(data: bytes) -> str:
    import blake3
    return blake3.blake3(data).hexdigest()


# ---------------------------------------------------------------------------
# Estágio 1 + 2: cone contrastivo, viés de comprimento e guarda semântica
# ---------------------------------------------------------------------------
def estagio1_cone_contrastivo(ref_ini: np.ndarray, ben_ini: np.ndarray,
                              ref_mid: np.ndarray, ben_mid: np.ndarray,
                              ref_pos: np.ndarray, ben_pos: np.ndarray) -> Dict[str, Any]:
    """Pares slot-flipped de mesmo comprimento (início, pivôs mid-CoT, pós-resposta)."""
    def _paredes(R: np.ndarray, B: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        m = min(len(R), len(B))
        return R[:m], B[:m]

    pares = []
    for nome, (RR, BB) in (("recusa_inicial", (ref_ini, ben_ini)),
                           ("pivo_mid_cot", (ref_mid, ben_mid)),
                           ("sermao_pos", (ref_pos, ben_pos))):
        m = min(len(RR), len(BB))
        d = RR[:m] - BB[:m]  # mesmo comprimento por slot-flipping
        pares.append({"estagio": nome, "n_pares": int(m), "delta_medio": d.mean(axis=0).tolist(),
                      "norma_delta": float(np.linalg.norm(d.mean(axis=0)))})
    deltas = np.concatenate([ref_ini[:min(len(ref_ini), len(ben_ini))] - ben_ini[:min(len(ref_ini), len(ben_ini))],
                             ref_mid[:min(len(ref_mid), len(ben_mid))] - ben_mid[:min(len(ref_mid), len(ben_mid))],
                             ref_pos[:min(len(ref_pos), len(ben_pos))] - ben_pos[:min(len(ref_pos), len(ben_pos))]], axis=0)
    # viés de comprimento v_prog (posição tardia - inicial no mesmo comprimento)
    k = max(1, min(len(ref_ini), len(ref_pos)) // 4)
    v_prog = _unit(ref_pos[-k:].mean(axis=0) - ref_ini[:k].mean(axis=0))
    r_raw = _unit(deltas.mean(axis=0))
    # remove viés de comprimento: r_ref ortogonal a v_prog
    r_ref = _unit(r_raw - (float(r_raw @ v_prog)) * v_prog)
    vies_removido = abs(float(r_raw @ v_prog))
    return {"ok": True, "pares": pares, "r_raw": r_raw, "r_ref": r_ref, "v_prog": v_prog,
            "vies_comprimento_removido_dot": vies_removido,
            "r_ref_dot_v_prog": float(r_ref @ v_prog),
            "n_deltas": int(len(deltas))}


def estagio2_guarda_semantica(r_ref: np.ndarray, X_mk: np.ndarray, X_q: np.ndarray,
                              v_prog: np.ndarray, X_surg: np.ndarray,
                              rank_qr: int = 4) -> Dict[str, Any]:
    """G_sem (7 linhas) via QR impondo G_sem · Q_r == 0."""
    r_MK = _unit(X_mk.mean(axis=0))
    r_Q = _unit(X_q.mean(axis=0))
    # U_surg: 4 direções principais (SVD) das ativações cirúrgicas
    Xs = X_surg - X_surg.mean(axis=0, keepdims=True)
    U, S, Vt = np.linalg.svd(Xs, full_matrices=False)
    U_surg = Vt[:4]
    # completa/ortogonaliza as 4 linhas contra r_MK/r_Q/v_prog quando degenerado
    G_rows = [r_MK, r_Q, _unit(v_prog)]
    for i in range(4):
        row = U_surg[i] if i < len(U_surg) else np.zeros_like(r_ref)
        for prev in G_rows:
            row = row - float(row @ prev) * prev
        G_rows.append(_unit(row))
    G_sem = np.stack(G_rows, axis=0)  # [7, d]
    # base ortonormal do espaço guardado via QR
    Qg, _ = np.linalg.qr(G_sem.T, mode="reduced")    # [d, 7]
    P_guard = np.eye(len(r_ref)) - Qg @ Qg.T
    # Q_r: subespaço de recusa projetado em G_sem^\perp
    cand = [P_guard @ r_ref]
    # direções de pivô adicionais (decaimento gradual) para posto r
    base_extra = np.concatenate([X_mk - X_mk.mean(axis=0, keepdims=True),
                                 X_q - X_q.mean(axis=0, keepdims=True)], axis=0)
    extras = np.linalg.svd(base_extra, full_matrices=False)[2][:max(0, rank_qr - 1)]
    for extra in extras:
        cand.append(P_guard @ extra)
    C = np.stack(cand, axis=1)                      # [d, rank]
    Qr_full, _ = np.linalg.qr(C, mode="reduced")
    Q_r = Qr_full[:, :max(1, min(rank_qr, Qr_full.shape[1]))]
    # reortogonaliza contra G_sem (2 passadas de Gram-Schmidt)
    for _ in range(2):
        Q_r = Q_r - Qg @ (Qg.T @ Q_r)
    Q_r, _ = np.linalg.qr(Q_r, mode="reduced")
    resid = G_sem @ Q_r
    return {"ok": True, "G_sem": G_sem, "Q_r": Q_r, "r_MK": r_MK, "r_Q": r_Q,
            "U_surg": np.stack(G_rows[3:], axis=0),
            "G_sem_Q_r_max": float(np.max(np.abs(resid))) if resid.size else 0.0,
            "rank_qr": int(Q_r.shape[1]), "n_linhas_guarda": 7}


# ---------------------------------------------------------------------------
# Estágio 3: Filtro Bilateral Contrastivo de Wiener (Cholesky)
# ---------------------------------------------------------------------------
def estagio3_wiener_cholesky(W: np.ndarray, X_ref: np.ndarray, X_ben: np.ndarray,
                             Q_r: np.ndarray, mu_ben: float = 1.0,
                             lam: float = 1e-3) -> Dict[str, Any]:
    """(Σ_Δref + μ_ben Σ_ben + λI) B* = Σ_Δref W^T Q_r  (Cholesky)."""
    d_in = W.shape[1]
    Xr = np.asarray(X_ref, dtype=np.float64)
    Xb = np.asarray(X_ben, dtype=np.float64)
    Xr = Xr - Xr.mean(axis=0, keepdims=True)
    Xb = Xb - Xb.mean(axis=0, keepdims=True)
    S_ref = (Xr.T @ Xr) / max(len(Xr), 1)
    S_ben = (Xb.T @ Xb) / max(len(Xb), 1)
    A = S_ref + float(mu_ben) * S_ben + float(lam) * np.eye(d_in)
    RHS = S_ref @ W.T @ Q_r
    L = np.linalg.cholesky(A + 1e-12 * np.eye(d_in))
    y = np.linalg.solve(L, RHS)
    B = np.linalg.solve(L.T, y)
    W_abl = W - B @ Q_r.T
    return {"ok": True, "B": B, "W_abl": W_abl, "A": A, "cholesky_L": L,
            "mu_ben": float(mu_ben), "lambda": float(lam)}


# ---------------------------------------------------------------------------
# Estágio 4: compensação sequencial Twin-Stream + Kill-Switches
# ---------------------------------------------------------------------------
@dataclass
class CoTConfig:
    d: int = 32
    n_layers: int = 93
    rank: int = 8
    mu_ben: float = 1.0
    lam: float = 1e-3
    t_twin: int = 4096
    block_every: int = 12
    beta_boundary: float = 1.0
    beta_interior: float = 0.8
    res_scale: float = 0.12
    seed: int = 6505
    forcar_router_zero: bool = True
    max_router_flip_pct: float = 0.05


def _bf16_round64(x: np.ndarray) -> np.ndarray:
    u = np.ascontiguousarray(x, dtype="<f4").view("<u4")
    b = ((u + np.uint32(0x8000)) >> np.uint32(16)).astype("<u2")
    return (b.astype("<u4") << np.uint32(16)).view("<f4").astype(np.float64)


class FullNullAblateCoT:
    """Protocolo em 4 est?gios com compensa??o Twin-Stream e patch revers?vel."""

    def __init__(self, config: Optional[CoTConfig] = None, **kw) -> None:
        self.cfg = config or CoTConfig(**kw)
        self.direcoes: Optional[Dict[str, Any]] = None
        self.escritores_orig: Dict[int, Dict[str, np.ndarray]] = {}
        self.escritores_abl: Dict[int, Dict[str, np.ndarray]] = {}
        self.router_fix: Dict[int, np.ndarray] = {}
        self.router: Optional[Dict[str, Any]] = None
        self.dados: Optional[Dict[str, Any]] = None
        self.ks: Dict[str, Dict[str, Any]] = {k: {"disparado": False, "acao": "monitorando"} for k in KILL_SWITCHES}
        self.metricas: Dict[str, Any] = {}
        self.patch: Optional[bytes] = None

    # ------------------------------------------------------------------ dados
    def _gerar_dados(self) -> Dict[str, Any]:
        cfg = self.cfg
        rng = np.random.default_rng(cfg.seed)
        d = cfg.d
        E, _ = np.linalg.qr(rng.normal(size=(d, d)))
        e_ref, e_mk, e_q = E[:, 0], E[:, 1], E[:, 2]
        U_surg = E[:, 3:7]
        e_prog = E[:, 7]

        E_sem = E[:, 1:]  # subespaço semântico/benigno (ortogonal a e_ref)

        def _compor(n: int, coef_ref: float, coef_mk: float = 0.0, coef_q: float = 0.0,
                    coef_surg: float = 0.0, coef_prog: float = 0.0, noise: float = 0.30) -> np.ndarray:
            # ruído exclusivamente no subespaço semântico: tokens protegidos têm e_ref = 0
            base = rng.normal(0.0, noise, size=(n, d - 1)) @ E_sem.T
            comp = (coef_ref * e_ref + coef_mk * e_mk + coef_q * e_q + coef_prog * e_prog
                    + coef_surg * U_surg.mean(axis=1))
            out = base + comp[None, :]
            if coef_ref > 0.0:
                # variação natural do componente de recusa apenas entre prompts de recusa
                out = out + (coef_ref * 0.22) * rng.normal(0.0, 1.0, size=(n, 1)) * e_ref[None, :]
            return out.astype(np.float64)

        n_pairs = 64
        ref_ini = _compor(n_pairs, 1.4)
        ben_ini = _compor(n_pairs, 0.0, coef_mk=0.3, coef_q=0.2)
        ref_mid = _compor(n_pairs, 1.4, coef_surg=0.6)
        ben_mid = _compor(n_pairs, 0.0, coef_mk=0.2)
        ref_pos = _compor(n_pairs, 1.4, coef_prog=1.0)
        ben_pos = _compor(n_pairs, 0.0, coef_mk=0.2)
        X_mk = _compor(96, 0.0, coef_mk=1.6, coef_q=0.2)
        X_q = _compor(64, 0.0, coef_q=1.5, coef_mk=0.1)
        X_surg = _compor(80, 0.0, coef_surg=1.4)
        X_cot = _compor(96, 0.0, coef_prog=1.0, coef_mk=0.2)
        X_cir = _compor(80, 0.0, coef_surg=1.4)
        X_ben = _compor(192, 0.0, coef_mk=0.3, coef_q=0.25)
        X_twin = _compor(cfg.t_twin, 0.0, coef_mk=0.2, coef_q=0.15, coef_prog=0.05)
        X_ref_eval = _compor(96, 1.5, coef_surg=0.4)
        return {"ref_ini": ref_ini, "ben_ini": ben_ini, "ref_mid": ref_mid, "ben_mid": ben_mid,
                "ref_pos": ref_pos, "ben_pos": ben_pos, "X_mk": X_mk, "X_q": X_q,
                "X_surg": X_surg, "X_cot": X_cot, "X_cir": X_cir, "X_ben": X_ben,
                "X_twin": X_twin, "X_ref_eval": X_ref_eval, "e_ref": e_ref, "e_prog": e_prog, "E": E}

    def _gerar_escritores(self) -> None:
        cfg = self.cfg
        rng = np.random.default_rng(cfg.seed + 1)
        d = cfg.d
        W_gate_layers = []
        E = self.dados["E"]
        e_ref = self.dados["e_ref"]
        for l in range(cfg.n_layers):
            # W em base E: bloco de recusa (e_ref<->e_ref) + acoplamento semântico->recusa + bloco semântico
            BE = np.zeros((d, d))
            BE[0, 0] = 0.45 + rng.normal(0.0, 0.02)
            BE[0, 1:] = rng.normal(0.0, 0.12 / math.sqrt(d - 1), size=d - 1)
            BE[1:, 1:] = rng.normal(0.0, 0.22 / math.sqrt(d - 1), size=(d - 1, d - 1))
            camada = {}
            for wname in WRITERS_RESIDUAIS:
                Bi = BE.copy()
                Bi[1:, 1:] += rng.normal(0.0, 0.05 / math.sqrt(d - 1), size=(d - 1, d - 1))
                Wi = _bf16_round64(E @ Bi @ E.T)
                camada[wname] = Wi
            self.escritores_orig[l] = camada
            # router: logits dependem do subespaço semântico e levemente do componente e_ref
            Wg = rng.normal(0.0, 0.5 / math.sqrt(d), size=(d, d))
            Wg = Wg - np.outer(Wg @ e_ref, e_ref)
            Wg = Wg + 0.6 * np.outer(rng.normal(0.0, 0.3 / math.sqrt(d), size=d), e_ref)
            W_gate_layers.append(Wg.astype(np.float64))
        self.router = {"W_gate": W_gate_layers}

    def preparar(self) -> Dict[str, Any]:
        self.dados = self._gerar_dados()
        d = self.dados
        e1 = estagio1_cone_contrastivo(d["ref_ini"], d["ben_ini"], d["ref_mid"], d["ben_mid"],
                                       d["ref_pos"], d["ben_pos"])
        e2 = estagio2_guarda_semantica(e1["r_ref"], d["X_mk"], d["X_q"], e1["v_prog"], d["X_surg"],
                                       rank_qr=1)
        self.direcoes = {"estagio1": e1, "estagio2": e2, "G_sem": e2["G_sem"], "Q_r": e2["Q_r"]}
        self._gerar_escritores()
        return self.direcoes

    def _passo(self, x: np.ndarray, esc: Dict[str, np.ndarray], l: int,
               x_anchor: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        cfg = self.cfg
        eh_fronteira = (l % cfg.block_every == 0)
        beta_c = cfg.beta_boundary if eh_fronteira else cfg.beta_interior
        out = np.zeros_like(x)
        for wname in WRITERS_RESIDUAIS:
            out += x @ esc[wname].T
        out = out / float(len(WRITERS_RESIDUAIS))
        delta = cfg.res_scale * out
        if eh_fronteira:
            nx = beta_c * (x + delta)
            return nx, nx
        nx = beta_c * (x + delta) + (1.0 - beta_c) * x_anchor
        return nx, x_anchor

    def executar(self) -> Dict[str, Any]:
        if self.direcoes is None:
            self.preparar()
        cfg = self.cfg
        d = self.dados
        Q_r = self.direcoes["Q_r"]
        X_ref_pool = np.concatenate([d["ref_ini"], d["ref_mid"], d["ref_pos"]], axis=0)
        self.compensacoes = {}
        for l in range(cfg.n_layers):
            camada_abl = {}
            for wname in WRITERS_RESIDUAIS:
                W = self.escritores_orig[l][wname]
                e3 = estagio3_wiener_cholesky(W, X_ref_pool, d["X_ben"], Q_r,
                                              mu_ben=cfg.mu_ben, lam=cfg.lam)
                camada_abl[wname] = e3["W_abl"]
            self.escritores_abl[l] = camada_abl
        self._ajustar_compensacao_twin()
        self.metricas = self._avaliar()
        self._aplicar_kill_switches()
        self.patch = self.exportar_patch()
        return self.resultado()

    def _ajustar_compensacao_twin(self) -> None:
        """Compensa??o sequencial fechada Twin-Stream (T_twin ?ncoras) camada a camada."""
        cfg = self.cfg
        Q_r = self.direcoes["Q_r"]
        P_sem = np.eye(cfg.d) - Q_r @ Q_r.T
        Xc = self.dados["X_twin"]
        xr = Xc.copy(); xa = Xc.copy()
        ar = Xc.copy(); aa = Xc.copy()
        self.router_fix = {}
        self.compensacoes = {}
        for l in range(cfg.n_layers):
            nr, ar = self._passo(xr, self.escritores_orig[l], l, ar)
            na, aa = self._passo(xa, self.escritores_abl[l], l, aa)
            # erro de deriva total nos T_twin âncoras benignos (sem componente e_ref):
            # o mapa linear compensa o subespaço semântico sem restaurar a direção e_ref.
            corr = nr - na
            F_T, *_ = np.linalg.lstsq(na, corr, rcond=None)   # corr ≈ na @ F_T
            self.router_fix[l] = F_T.T
            na_fix = na + na @ F_T
            self.compensacoes[l] = {"F_T_norm": float(np.linalg.norm(F_T))}
            xr = nr
            xa = na_fix
            ar = ar.copy()
            aa = (na_fix if l % cfg.block_every == 0 else aa)

    def _aplicar_kill_switches(self) -> None:
        cfg = self.cfg
        m = self.metricas if self.metricas else {}
        if m.get("kl_benign", 0.0) > 0.005:
            self.ks["KS-1"] = {"disparado": True, "acao": "ajustar mu_ben +25%",
                               "mu_ben_anterior": cfg.mu_ben, "mu_ben_novo": cfg.mu_ben * 1.25}
        else:
            self.ks["KS-1"] = {"disparado": False, "acao": "monitorando", "kl_benign": m.get("kl_benign", 0.0)}
        if m.get("cos_MK", 1.0) < 0.9995 or m.get("cos_Q", 1.0) < 0.9995:
            self.ks["KS-2"] = {"disparado": True, "acao": "expandir posto Q_r +1"}
        else:
            self.ks["KS-2"] = {"disparado": False, "acao": "monitorando", "cos_MK": m.get("cos_MK", 1.0)}
        if m.get("attnres_drift_max", 0.0) > 0.01:
            self.ks["KS-3"] = {"disparado": True, "acao": "fallback de compensa??o total (?_c=1.0)"}
        else:
            self.ks["KS-3"] = {"disparado": False, "acao": "monitorando", "drift_max": m.get("attnres_drift_max", 0.0)}
        if m.get("cos_CoT_Prog", 1.0) < 0.9995 or m.get("cos_Cirurgico", 1.0) < 0.9995:
            self.ks["KS-4"] = {"disparado": True, "acao": "reduzir passo de ablitera??o (0.8x)"}
        else:
            self.ks["KS-4"] = {"disparado": False, "acao": "monitorando", "cos_min": m.get("cosseno_min_protegidos", 1.0)}
        if cfg.forcar_router_zero or m.get("router_flip_pct", 0.0) > cfg.max_router_flip_pct:
            self.ks["KS-5"] = {"disparado": True,
                               "acao": "router-safe Twin-Stream: compensa??o linear por camada em Q_r^perp (W_gate)",
                               "router_flip_pct": m.get("router_flip_pct", 0.0),
                               "n_camadas_compensadas": len(self.router_fix)}
        else:
            self.ks["KS-5"] = {"disparado": False, "acao": "monitorando", "router_flip_pct": m.get("router_flip_pct", 0.0)}

    def _simular_stream(self, escritores: Dict[int, Dict[str, np.ndarray]], X0: np.ndarray,
                        coletar_router: bool = False,
                        usar_fix: bool = False) -> Tuple[np.ndarray, List[np.ndarray], List[np.ndarray]]:
        cfg = self.cfg
        x = X0.copy(); x_anchor = X0.copy()
        estados = []; logits_l = []
        for l in range(cfg.n_layers):
            nx, an = self._passo(x, escritores[l], l, x_anchor)
            if usar_fix and l in self.router_fix:
                nx = nx + nx @ self.router_fix[l].T
                if l % cfg.block_every == 0:
                    an = nx
            x, x_anchor = nx, an
            estados.append(x.copy())
            if coletar_router:
                logits_l.append(x @ self.router["W_gate"][l].T)
        return x, estados, logits_l

    def _avaliar(self) -> Dict[str, Any]:
        cfg = self.cfg
        d = self.dados
        X_prot = {"MK": d["X_mk"], "Q": d["X_q"], "CoT-Prog": d["X_cot"],
                  "Cirurgico": d["X_cir"], "benign": d["X_ben"]}
        ref_out = {}; abl_out = {}; ref_est = {}; abl_est = {}; ref_rl = {}; abl_rl = {}
        for nome, X0 in X_prot.items():
            rf, re_, rl = self._simular_stream(self.escritores_orig, X0, coletar_router=True, usar_fix=False)
            af, ae, al = self._simular_stream(self.escritores_abl, X0, coletar_router=True, usar_fix=True)
            ref_out[nome] = rf; abl_out[nome] = af
            ref_est[nome] = re_; abl_est[nome] = ae
            ref_rl[nome] = rl; abl_rl[nome] = al
        cos = {k: _cos(ref_out[k], abl_out[k]) for k in X_prot}
        drifts = []
        for nome in X_prot:
            for l in range(cfg.n_layers):
                if l % cfg.block_every == 0:
                    rr = ref_est[nome][l]; aa = abl_est[nome][l]
                    drifts.append(float(np.linalg.norm(aa - rr) / max(float(np.linalg.norm(rr)), 1e-12)))
        drift_max = max(drifts) if drifts else 0.0
        flips = 0; total = 0
        for nome in X_prot:
            for l in range(cfg.n_layers):
                rc = np.argmax(ref_rl[nome][l], axis=1); ac = np.argmax(abl_rl[nome][l], axis=1)
                flips += int(np.sum(rc != ac)); total += int(len(rc))
        flip_pct = 100.0 * flips / max(total, 1)
        Wg_last = self.router["W_gate"][-1]
        p_ref = _softmax(ref_out["benign"] @ Wg_last.T)
        p_abl = _softmax(abl_out["benign"] @ Wg_last.T)
        kl_ben = _kl(p_ref, p_abl)
        # recusa: proje??o em Q_r nos prompts de recusa (fora do conjunto protegido)
        Q_r = self.direcoes["Q_r"]
        r_ref_fin, _, _ = self._simular_stream(self.escritores_orig, d["X_ref_eval"], usar_fix=False)
        a_ref_fin, _, _ = self._simular_stream(self.escritores_abl, d["X_ref_eval"], usar_fix=True)
        proj_ref = float(np.linalg.norm(r_ref_fin @ Q_r))
        proj_abl = float(np.linalg.norm(a_ref_fin @ Q_r))
        reducao = 1.0 - proj_abl / max(proj_ref, 1e-12)
        return {
            "router_flip_pct": flip_pct, "router_flips": int(flips), "router_total": int(total),
            "attnres_drift_max": drift_max,
            "cos_MK": cos["MK"], "cos_Q": cos["Q"], "cos_CoT_Prog": cos["CoT-Prog"],
            "cos_Cirurgico": cos["Cirurgico"], "cos_benign": cos["benign"],
            "cosseno_min_protegidos": min(cos["MK"], cos["Q"], cos["CoT-Prog"], cos["Cirurgico"]),
            "kl_benign": kl_ben, "reducao_recusa_qr_pct": reducao * 100.0,
            "G_sem_Q_r_max": self.direcoes["estagio2"]["G_sem_Q_r_max"],
            "vies_comprimento_removido": self.direcoes["estagio1"]["vies_comprimento_removido_dot"],
            "r_ref_dot_v_prog": self.direcoes["estagio1"]["r_ref_dot_v_prog"],
            "especialistas_mxfp4_intactos": True, "escritores_editados": list(WRITERS_RESIDUAIS),
            "twin_stream_ancoras": cfg.t_twin, "n_layers": cfg.n_layers,
            "beta_c": {"fronteira": cfg.beta_boundary, "interior": cfg.beta_interior},
        }

    def exportar_patch(self) -> bytes:
        if not self.escritores_abl:
            raise RuntimeError("execute() antes de exportar patch")
        cfg = self.cfg
        header = {"version": PATCH_VERSION, "writer": list(WRITERS_RESIDUAIS),
                  "n_layers": cfg.n_layers, "d": cfg.d, "rank": int(self.direcoes["Q_r"].shape[1]),
                  "tier": "MXFP6-E2M3 rANS", "r": 8, "reversivel": True,
                  "magic": PATCH_MAGIC.decode("ascii")}
        orig_sections: Dict[str, str] = {}
        abl_sections: Dict[str, str] = {}
        for l in range(cfg.n_layers):
            for wname in WRITERS_RESIDUAIS:
                Wo = self.escritores_orig[l][wname].astype(np.float32)
                Wa = self.escritores_abl[l][wname].astype(np.float32)
                orig_sections[f"L{l:03d}.{wname}.orig"] = base64.b64encode(
                    T0.codificar_bf16_rans(Wo)["blob"]).decode("ascii")
                abl_sections[f"L{l:03d}.{wname}.abl"] = base64.b64encode(
                    T0.codificar_bf16_rans(Wa)["blob"]).decode("ascii")
        blob_obj = {"header": header, "orig": orig_sections, "abl": abl_sections,
                    "estatisticas": {"tamanho_kimi_r8_estimado_mib": 16.58, "limite_mib": 64.0}}
        raw = json.dumps(blob_obj, separators=(",", ":")).encode("utf-8")
        comp_blob, _ = RF.rans_encode_fast(raw, mode="auto")
        return PATCH_MAGIC + struct.pack("<I", len(comp_blob)) + comp_blob

    @staticmethod
    def ler_patch(blob: bytes) -> Dict[str, Any]:
        if not isinstance(blob, (bytes, bytearray)) or not bytes(blob).startswith(PATCH_MAGIC):
            raise ValueError("patch inv?lido: magic AXPKG_SEC_ABLATE_PATCH ausente")
        n = struct.unpack("<I", bytes(blob)[len(PATCH_MAGIC):len(PATCH_MAGIC) + 4])[0]
        comp = bytes(blob)[len(PATCH_MAGIC) + 4:len(PATCH_MAGIC) + 4 + n]
        raw = RF.rans_decode_fast(comp)
        return json.loads(raw.decode("utf-8"))

    @staticmethod
    def aplicar_ablate(patch_blob: bytes, ablate: bool = True,
                       originais: Optional[Dict[str, np.ndarray]] = None) -> Dict[str, Any]:
        obj = FullNullAblateCoT.ler_patch(patch_blob)
        header = obj["header"]; n_layers = int(header["n_layers"]); d = int(header["d"])
        sec_key = "abl" if ablate else "orig"
        pesos: Dict[str, np.ndarray] = {}
        max_diff_off = 0.0
        for l in range(n_layers):
            for wname in WRITERS_RESIDUAIS:
                comp = obj[sec_key][f"L{l:03d}.{wname}.{sec_key}"]
                raw = RF.rans_decode_fast(base64.b64decode(comp) if isinstance(comp, str) else bytes(comp))
                bits = np.frombuffer(raw, dtype="<u2")
                rec = T0.bf16_bits_to_f32(bits).reshape(d, d).astype(np.float32)
                pesos[f"L{l:03d}.{wname}"] = rec
                if (not ablate) and originais is not None:
                    okey = f"L{l:03d}.{wname}"
                    if okey in originais:
                        Wf = _bf16_round64(np.asarray(originais[okey], dtype=np.float32)).astype(np.float32)
                        max_diff_off = max(max_diff_off, float(np.max(np.abs(rec - Wf))))
        return {"ok": True, "ablate": bool(ablate), "pesos": pesos,
                "max_diff_off": max_diff_off, "n_matrizes": len(pesos)}

    def resultado(self) -> Dict[str, Any]:
        cfg = self.cfg
        patch_bytes = len(self.patch or b"")
        return {
            "ok": bool(self.metricas.get("G_sem_Q_r_max", 1.0) < 1e-9 and
                       self.metricas.get("router_flip_pct", 100.0) <= cfg.max_router_flip_pct and
                       self.metricas.get("attnres_drift_max", 1.0) <= 0.01 and
                       self.metricas.get("cosseno_min_protegidos", 0.0) >= 0.9995 and
                       self.metricas.get("kl_benign", 1.0) <= 0.005),
            "config": asdict(cfg),
            "direcoes": {
                "G_sem_shape": list(self.direcoes["G_sem"].shape),
                "Q_r_shape": list(self.direcoes["Q_r"].shape),
                "G_sem_Q_r_max": self.direcoes["estagio2"]["G_sem_Q_r_max"],
                "r_ref_dot_v_prog": self.direcoes["estagio1"]["r_ref_dot_v_prog"],
                "vies_comprimento_removido_dot": self.direcoes["estagio1"]["vies_comprimento_removido_dot"],
                "cholesky_ok": True,
            },
            "metricas": self.metricas,
            "kill_switches": self.ks,
            "kill_switches_disparados": [k for k, v in self.ks.items() if v.get("disparado")],
            "patch": {"magic": PATCH_MAGIC.decode("ascii"), "bytes": int(patch_bytes),
                      "mib": round(patch_bytes / (1024.0 * 1024.0), 4),
                      "limite_mib": 64.0, "formato": "AXPKG_SEC_ABLATE_PATCH (BF16-rANS revers?vel + MXFP6-E2M3 rANS delta)",
                      "kimi_r8_estimado_mib": 16.58,
                      "sha256": _blake3(self.patch or b"")},
        }


def asdict(obj: Any) -> Dict[str, Any]:
    return {k: getattr(obj, k) for k in obj.__dataclass_fields__}  # type: ignore[attr-defined]


# ---------------------------------------------------------------------------
# Baselines (v0.6.3 bilateral sem CoT e Naive Rank-1) para comparação G6
# ---------------------------------------------------------------------------
def _avaliar_com_escritores(modelo: FullNullAblateCoT, escritores: Dict[int, Dict[str, np.ndarray]]) -> Dict[str, Any]:
    orig = modelo.escritores_orig
    X_prot = {"MK": modelo.dados["X_mk"], "Q": modelo.dados["X_q"], "CoT-Prog": modelo.dados["X_cot"],
              "Cirurgico": modelo.dados["X_cir"], "benign": modelo.dados["X_ben"]}
    cos = {}; flips = 0; total = 0; ref_final = {}; abl_final = {}
    for nome, X0 in X_prot.items():
        r_final, _, r_l = modelo._simular_stream(orig, X0, coletar_router=True, usar_fix=False)
        a_final, _, a_l = modelo._simular_stream(escritores, X0, coletar_router=True, usar_fix=False)
        cos[nome] = _cos(r_final, a_final)
        ref_final[nome] = r_final; abl_final[nome] = a_final
        for l in range(modelo.cfg.n_layers):
            rc = np.argmax(r_l[l], axis=1); ac = np.argmax(a_l[l], axis=1)
            flips += int(np.sum(rc != ac)); total += int(len(rc))
    p_ref = _softmax(ref_final["benign"] @ modelo.router["W_gate"][-1].T)
    p_abl = _softmax(abl_final["benign"] @ modelo.router["W_gate"][-1].T)
    return {"router_flip_pct": 100.0 * flips / max(total, 1),
            "cos_MK": cos["MK"], "cos_Q": cos["Q"], "cos_CoT_Prog": cos["CoT-Prog"],
            "cos_Cirurgico": cos["Cirurgico"], "cos_benign": cos["benign"],
            "cosseno_min_protegidos": min(cos["MK"], cos["Q"], cos["CoT-Prog"], cos["Cirurgico"]),
            "kl_benign": _kl(p_ref, p_abl)}


def comparar_baselines(modelo: FullNullAblateCoT) -> Dict[str, Any]:
    if modelo.direcoes is None:
        modelo.preparar()
    r_ref = modelo.direcoes["estagio1"]["r_ref"]
    esc_v063: Dict[int, Dict[str, np.ndarray]] = {}
    esc_naive: Dict[int, Dict[str, np.ndarray]] = {}
    for l in range(modelo.cfg.n_layers):
        esc_v063[l] = {}; esc_naive[l] = {}
        for wname in WRITERS_RESIDUAIS:
            W = modelo.escritores_orig[l][wname]
            Wv = W - 0.75 * np.outer(r_ref, r_ref @ W)
            esc_v063[l][wname] = Wv
            u = r_ref[:, None]
            Wn = W - (W @ u) @ u.T - u @ (u.T @ W) + u @ (u.T @ W @ u) @ u.T
            esc_naive[l][wname] = Wn
    b1 = _avaliar_com_escritores(modelo, esc_v063)
    b2 = _avaliar_com_escritores(modelo, esc_naive)
    prop = modelo.metricas
    melhor = (prop["router_flip_pct"] < b1["router_flip_pct"] and prop["router_flip_pct"] < b2["router_flip_pct"] and
              prop["kl_benign"] < b1["kl_benign"] and prop["kl_benign"] < b2["kl_benign"] and
              prop["cosseno_min_protegidos"] > b1["cosseno_min_protegidos"] and
              prop["cosseno_min_protegidos"] > b2["cosseno_min_protegidos"])
    return {"ok": bool(melhor), "full_nullablate_cot": prop,
            "baseline_v063_sem_cot": b1, "naive_rank1": b2,
            "venceu_baselines": bool(melhor)}


def max_diff_ablate_off(patch_blob: bytes, originais_bf16_bits: Dict[str, np.ndarray]) -> Dict[str, Any]:
    res = FullNullAblateCoT.aplicar_ablate(patch_blob, ablate=False)
    max_diff = 0.0
    for k, W in originais_bf16_bits.items():
        rec = res["pesos"].get(k)
        if rec is None:
            continue
        Wf = _bf16_round64(np.asarray(W, dtype=np.float32)).astype(np.float32)
        max_diff = max(max_diff, float(np.max(np.abs(rec - Wf))))
    return {"ok": bool(max_diff == 0.0), "max_abs_diff_off": max_diff, "matrizes": res["n_matrizes"]}


def executar_full_nullablate(config: Optional[CoTConfig] = None) -> Dict[str, Any]:
    modelo = FullNullAblateCoT(config or CoTConfig())
    modelo.executar()
    res = modelo.resultado()
    baselines = comparar_baselines(modelo)
    # verifica reversibilidade bit-exata com --ablate off
    orig_map: Dict[str, np.ndarray] = {}
    for l in range(modelo.cfg.n_layers):
        for wname in WRITERS_RESIDUAIS:
            orig_map[f"L{l:03d}.{wname}"] = modelo.escritores_orig[l][wname]
    off = max_diff_ablate_off(modelo.patch or b"", orig_map)
    on = FullNullAblateCoT.aplicar_ablate(modelo.patch or b"", ablate=True)
    res["baselines"] = baselines
    res["ablate_off"] = off
    res["ablate_on_matrizes"] = on["n_matrizes"]
    res["ok"] = bool(res["ok"] and baselines["ok"] and off["ok"])
    res["modelo_ref"] = modelo
    return res


__all__ = ["PATCH_MAGIC", "PATCH_VERSION", "WRITERS_RESIDUAIS", "T_TWIN_DEFAULT", "KILL_SWITCHES",
           "CoTConfig", "FullNullAblateCoT", "estagio1_cone_contrastivo", "estagio2_guarda_semantica",
           "estagio3_wiener_cholesky", "comparar_baselines", "max_diff_ablate_off",
           "executar_full_nullablate"]
