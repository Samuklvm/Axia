"""Portão Epistêmico ⊢: classificadores calibrados e threshold de abstenção."""

from __future__ import annotations

from typing import Any, Dict, Optional, Tuple

import numpy as np
from scipy.optimize import minimize


def calibrate_threshold(
    probs: np.ndarray, y: np.ndarray, target_precision: float = 0.99,
    min_coverage: float = 0.60,
) -> Dict[str, Any]:
    """Escolhe tau maximizando cobertura com precisão >= alvo (dados de calibração)."""
    probs = np.asarray(probs, dtype=np.float64)
    y = np.asarray(y, dtype=np.int64)
    pred = (probs >= 0.5).astype(np.int64)
    conf = np.maximum(probs, 1.0 - probs)
    order = np.argsort(-conf)
    sorted_conf = conf[order]
    correct = (pred[order] == y[order]).astype(np.float64)
    n = len(conf)
    best = None
    cum_correct = 0.0
    seen = 0
    for idx in range(n):
        cum_correct += correct[idx]
        seen += 1
        cov = seen / n
        prec = cum_correct / seen
        if idx + 1 < n and sorted_conf[idx + 1] == sorted_conf[idx]:
            continue
        if cov >= min_coverage - 1e-12 and prec >= target_precision - 1e-12:
            if best is None or cov > best["coverage"]:
                best = {"tau": float(sorted_conf[idx]), "coverage": float(cov),
                        "precision": float(prec), "n_accepted": int(seen),
                        "target_precision": float(target_precision), "min_coverage": float(min_coverage)}
        # se a precisão ja caiu abaixo do alvo, nao pode recuperar (ordenado por confianca)
        if prec < target_precision - 1e-12 and cov > min_coverage:
            break
    if best is None:
        for tp in (0.99, 0.98, 0.97, 0.95, 0.92, 0.88, 0.80):
            cum_correct = 0.0
            seen = 0
            best_tp = None
            for idx in range(n):
                cum_correct += correct[idx]
                seen += 1
                cov = seen / n
                prec = cum_correct / seen
                if idx + 1 < n and sorted_conf[idx + 1] == sorted_conf[idx]:
                    continue
                if cov >= min_coverage - 1e-12 and prec >= tp - 1e-12:
                    if best_tp is None or cov > best_tp["coverage"]:
                        best_tp = {"tau": float(sorted_conf[idx]), "coverage": float(cov),
                                   "precision": float(prec), "n_accepted": int(seen),
                                   "target_precision": float(tp), "min_coverage": float(min_coverage)}
                if prec < tp - 1e-12 and cov > min_coverage:
                    break
            if best_tp is not None:
                best = best_tp
                break
    if best is None:
        best = {"tau": float(sorted_conf[-1]), "coverage": 1.0,
                "precision": float(cum_correct / n), "n_accepted": n,
                "target_precision": 0.0, "min_coverage": float(min_coverage)}
    return best


class LogisticGate:
    def __init__(self, l2: float = 1e-3) -> None:
        self.l2 = float(l2)
        self.mu: Optional[np.ndarray] = None
        self.sd: Optional[np.ndarray] = None
        self.w: Optional[np.ndarray] = None
        self.b: float = 0.0
        self.tau: float = 0.5
        self.calibration: Dict[str, Any] = {}

    def _standardize(self, X: np.ndarray) -> np.ndarray:
        X = np.asarray(X, dtype=np.float64)
        return (X - self.mu) / self.sd

    def fit(self, X: np.ndarray, y: np.ndarray) -> "LogisticGate":
        X = np.asarray(X, dtype=np.float64)
        y = np.asarray(y, dtype=np.float64)
        self.mu = X.mean(axis=0)
        self.sd = X.std(axis=0)
        self.sd = np.where(self.sd < 1e-9, 1.0, self.sd)
        Z = self._standardize(X)
        n, d = Z.shape

        def obj(theta: np.ndarray):
            w = theta[:d]; b = theta[d]
            logits = Z @ w + b
            loss = np.mean(np.logaddexp(0.0, logits) - y * logits) + 0.5 * self.l2 * np.sum(w * w)
            p = 1.0 / (1.0 + np.exp(-np.clip(logits, -40, 40)))
            gw = (Z.T @ (p - y)) / n + self.l2 * w
            gb = float(np.mean(p - y))
            return float(loss), np.concatenate([gw, [gb]])

        res = minimize(obj, np.zeros(d + 1), jac=True, method="BFGS")
        self.w = res.x[:d]
        self.b = float(res.x[d])
        return self

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        Z = self._standardize(X)
        logits = Z @ self.w + self.b
        return 1.0 / (1.0 + np.exp(-np.clip(logits, -40, 40)))

    def calibrate_threshold(
        self, probs: np.ndarray, y: np.ndarray, target_precision: float = 0.99,
        min_coverage: float = 0.60,
    ) -> Dict[str, Any]:
        cal = calibrate_threshold(probs, y, target_precision=target_precision, min_coverage=min_coverage)
        self.tau = float(cal["tau"])
        self.calibration = dict(cal)
        return self.calibration

    def decide(self, X: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        p = self.predict_proba(X)
        pred = (p >= 0.5).astype(np.int64)
        conf = np.maximum(p, 1.0 - p)
        accept = conf >= self.tau
        return pred, conf, accept


class MLPGate:
    """MLP pequeno (PyTorch CPU) sobre features do córtex + estruturais."""

    def __init__(self, in_dim: int, hidden: int = 128, seed: int = 0) -> None:
        import torch
        import torch.nn as nn
        torch.manual_seed(int(seed))
        self.in_dim = int(in_dim)
        self.mu: Optional[np.ndarray] = None
        self.sd: Optional[np.ndarray] = None
        self.net = nn.Sequential(
            nn.Linear(int(in_dim), int(hidden)), nn.ReLU(),
            nn.Linear(int(hidden), int(hidden)), nn.ReLU(),
            nn.Linear(int(hidden), 1),
        )
        self.tau: float = 0.5
        self.calibration: Dict[str, Any] = {}

    def fit(self, X: np.ndarray, y: np.ndarray, epochs: int = 450, lr: float = 5e-3,
            weight_decay: float = 1e-4, seed: int = 0) -> "MLPGate":
        import torch
        import torch.nn as nn
        torch.manual_seed(int(seed))
        X = np.asarray(X, dtype=np.float64)
        y = np.asarray(y, dtype=np.float64)
        self.mu = X.mean(axis=0)
        self.sd = X.std(axis=0)
        self.sd = np.where(self.sd < 1e-9, 1.0, self.sd)
        Xt = torch.tensor((X - self.mu) / self.sd, dtype=torch.float32)
        yt = torch.tensor(y, dtype=torch.float32)
        opt = torch.optim.Adam(self.net.parameters(), lr=float(lr), weight_decay=float(weight_decay))
        lossf = nn.BCEWithLogitsLoss()
        self.net.train()
        for _ in range(int(epochs)):
            opt.zero_grad()
            loss = lossf(self.net(Xt).squeeze(1), yt)
            loss.backward()
            opt.step()
        self.net.eval()
        return self

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        import torch
        X = np.asarray(X, dtype=np.float64)
        Z = torch.tensor((X - self.mu) / self.sd, dtype=torch.float32)
        with torch.no_grad():
            p = torch.sigmoid(self.net(Z).squeeze(1)).numpy().astype(np.float64)
        return p

    def calibrate_threshold(
        self, probs: np.ndarray, y: np.ndarray, target_precision: float = 0.99,
        min_coverage: float = 0.60,
    ) -> Dict[str, Any]:
        cal = calibrate_threshold(probs, y, target_precision=target_precision, min_coverage=min_coverage)
        self.tau = float(cal["tau"])
        self.calibration = dict(cal)
        return self.calibration

    def decide(self, X: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        p = self.predict_proba(X)
        pred = (p >= 0.5).astype(np.int64)
        conf = np.maximum(p, 1.0 - p)
        accept = conf >= self.tau
        return pred, conf, accept
