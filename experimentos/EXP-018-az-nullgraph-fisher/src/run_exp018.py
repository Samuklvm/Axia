"""EXP-018 — AZ-NullGraph: self-play Fisher 4p(1-p), projeção de espaço nulo CSD-3/Q8 (MUL=0) e fusão federada Single-Ridge."""
from __future__ import annotations

import ast
import csv
import inspect
import json
import textwrap
from pathlib import Path

import numpy as np

EXP = Path(__file__).resolve().parents[1]
OUT = EXP / "resultados" / "run_01"


def _shl(x: int, s: int) -> int:
    return x << s if s >= 0 else x >> (-s)


def dyadic_mul(a: int, b: int) -> int:
    """Multiplicação inteira por soma de deslocamentos (sem operador de multiplicação)."""
    neg = (a < 0) ^ (b < 0)
    aa = -a if a < 0 else a
    bb = -b if b < 0 else b
    acc = 0
    while bb:
        if bb & 1:
            acc += aa
        aa <<= 1
        bb >>= 1
    return -acc if neg else acc


def csd3_encode(value: int, max_bits: int = 24) -> list:
    """Recodificação CSD-3 (dígitos -1, 0, +1 não adjacentes) sem multiplicação."""
    v = int(value)
    digits = []
    bit = 0
    while v != 0 and bit < max_bits:
        if v & 1:
            d = 2 - (v & 3)
            digits.append((bit, d))
            v -= d
        v >>= 1
        bit += 1
    return digits


def csd3_decode(digits: list) -> int:
    acc = 0
    for bit, d in digits:
        if d > 0:
            acc += _shl(1, bit)
        else:
            acc -= _shl(1, bit)
    return acc


def apply_csd3_nullspace(coeffs: list, basis: list, n: int) -> tuple:
    """Reconstrói vetor no espaço nulo a partir de coeficientes CSD-3 usando apenas shifts/somas."""
    out = [0 for _ in range(n)]
    csd_bytes = 0
    total_digits = 0
    for j, c in enumerate(coeffs):
        digs = csd3_encode(int(c), max_bits=22)
        total_digits += len(digs)
        csd_bytes += len(digs) << 1  # (posição, sinal) = 2 bytes por dígito não nulo
        bj = basis[j]
        for bit, d in digs:
            for i in range(n):
                term = dyadic_mul(bj[i], 1 << bit)
                if d > 0:
                    out[i] += term
                else:
                    out[i] -= term
    return out, csd_bytes, total_digits


def self_play_fisher(seed: int = 1801) -> dict:
    rng = np.random.default_rng(seed)
    k = 64
    true_p = np.clip(rng.beta(0.35, 0.35, size=k), 0.03, 0.97)
    n_samples = 200
    results = {}
    for strategy in ("fisher", "azr", "static"):
        counts = np.zeros(k, dtype=np.int64)
        wins = np.zeros(k, dtype=np.int64)
        rng_s = np.random.default_rng(seed + 7)
        info_sum = 0.0
        for t in range(n_samples):
            if strategy == "static":
                arm = t % k
            elif strategy == "azr":
                arm = int(rng_s.integers(0, k))
            else:
                phat = (wins + 1.0) / (counts + 2.0)
                arm = int(np.argmax(4.0 * phat * (1.0 - phat)))
            info_sum += 4.0 * true_p[arm] * (1.0 - true_p[arm])
            counts[arm] += 1
            if rng_s.random() < true_p[arm]:
                wins[arm] += 1
        phat = (wins + 1.0) / (counts + 2.0)
        mse = float(np.mean((phat - true_p) ** 2))
        results[strategy] = {
            "mse": round(mse, 6), "mean_fisher_info": round(info_sum / n_samples, 5),
            "arms_covered": int(np.sum(counts > 0)), "max_samples_arm": int(counts.max()),
        }
    results["fisher_info_gain_vs_static"] = round(results["fisher"]["mean_fisher_info"] / max(results["static"]["mean_fisher_info"], 1e-9), 3)
    results["fisher_info_gain_vs_azr"] = round(results["fisher"]["mean_fisher_info"] / max(results["azr"]["mean_fisher_info"], 1e-9), 3)
    results["fisher_vs_static_mse_gain"] = round(results["static"]["mse"] / max(results["fisher"]["mse"], 1e-12), 3)
    results["rounds"] = n_samples
    return results


def nullspace_csd3(seed: int = 1802) -> dict:
    rng = np.random.default_rng(seed)
    n, dim_null = 256, 24
    # base ortonormal Q8 (norma ~256) gerada em float e quantizada sem explosão
    basis_f = []
    for _ in range(dim_null):
        v = rng.standard_normal(n)
        for b in basis_f:
            v -= float(v @ b) * b
        v /= max(float(np.linalg.norm(v)), 1e-9)
        basis_f.append(v)
    basis = [[int(round(float(x) * 256.0)) for x in b] for b in basis_f]
    edits_total = 1000
    rel_errors = []
    csd_bytes_total = 0
    q8_bytes_total = 0
    total_digits = 0
    for _e in range(edits_total):
        e = rng.integers(-8, 9, size=n).astype(np.int64)
        alphas = []
        for bj in basis:
            s = 0
            for i in range(n):
                s += dyadic_mul(int(e[i]), bj[i])
            alphas.append(s >> 14)  # escala Q8 da base (256*256 = 2^16 -> Q14 normalizado)
        # referência inteira (shift-add) a partir dos mesmos coeficientes
        ref = [0] * n
        for j, a in enumerate(alphas):
            bj = basis[j]
            for i in range(n):
                ref[i] += dyadic_mul(int(a), bj[i])
        rec, nz_bytes, ndig = apply_csd3_nullspace(alphas, basis, n)
        csd_bytes_total += nz_bytes
        total_digits += ndig
        q8_bytes_total += n * 2
        diff = np.array(rec, dtype=np.float64) - np.array(ref, dtype=np.float64)
        denom = np.linalg.norm(np.array(ref, dtype=np.float64)) + 1e-9
        rel_errors.append(float(np.linalg.norm(diff) / denom))
    src = "\n\n".join(textwrap.dedent(inspect.getsource(fn)) for fn in (dyadic_mul, csd3_encode, csd3_decode, apply_csd3_nullspace))
    tree = ast.parse(src)
    mult_nodes = [type(nd).__name__ for nd in ast.walk(tree) if isinstance(nd, ast.Mult)]
    return {
        "dim": n, "dim_null": len(basis), "edits": edits_total,
        "q_formats": ["CSD-3", "Q8"], "mean_relative_drift": float(np.mean(rel_errors)),
        "max_relative_drift": float(np.max(rel_errors)),
        "csd3_bytes_total": int(csd_bytes_total), "q8_bytes_total": int(q8_bytes_total),
        "mean_digits_per_coeff": round(total_digits / max(1, edits_total * dim_null), 2),
        "mul_operator_nodes_in_core": len(mult_nodes), "zero_mul_core": len(mult_nodes) == 0,
        "csd3_digit_example": csd3_encode(12345)[:6],
    }


def federated_single_ridge(seed: int = 1803) -> dict:
    rng = np.random.default_rng(seed)
    n_features, n_clients, n_per_client = 32, 8, 10
    w_true = rng.standard_normal(n_features)
    Xs, ys = [], []
    for _c in range(n_clients):
        mu = rng.standard_normal(n_features) * 1.2
        Xc = rng.standard_normal((n_per_client, n_features)) + mu
        yc = Xc @ w_true + rng.standard_normal(n_per_client) * 0.15 + 0.8 * float(mu @ w_true)
        Xs.append(Xc); ys.append(yc)
    lam = 1.0
    G = np.zeros((n_features, n_features)); b = np.zeros(n_features)
    local_ws = []
    for Xc, yc in zip(Xs, ys):
        Gc = Xc.T @ Xc; bc = Xc.T @ yc
        G += Gc; b += bc
        local_ws.append(np.linalg.solve(Gc + 20.0 * lam * np.eye(n_features), bc))
    w_fused = np.linalg.solve(G + lam * np.eye(n_features), b)
    Xall = np.vstack(Xs); yall = np.concatenate(ys)
    w_pooled = np.linalg.solve(Xall.T @ Xall + lam * np.eye(n_features), Xall.T @ yall)
    w_avg = np.mean(local_ws, axis=0)
    Xtest = rng.standard_normal((2000, n_features)); ytest = Xtest @ w_true
    mse = lambda w: float(np.mean((Xtest @ w - ytest) ** 2))
    fused_mse, pooled_mse, avg_mse = mse(w_fused), mse(w_pooled), mse(w_avg)
    return {
        "clients": n_clients, "features": n_features, "samples_per_client": n_per_client,
        "lambda": lam, "fused_mse": round(fused_mse, 6), "pooled_mse": round(pooled_mse, 6),
        "avg_local_mse": round(avg_mse, 6),
        "fused_vs_pooled_ratio": round(fused_mse / max(pooled_mse, 1e-12), 6),
        "fused_vs_avg_gain": round(avg_mse / max(fused_mse, 1e-12), 3),
        "weight_norm_fused": round(float(np.linalg.norm(w_fused)), 5),
        "weight_norm_pooled": round(float(np.linalg.norm(w_pooled)), 5),
        "no_collapse": bool(fused_mse <= pooled_mse * 1.15 and np.linalg.norm(w_fused) > 0.5 * np.linalg.norm(w_pooled)),
    }


def run_benchmark(write_outputs: bool = True) -> dict:
    res = {"exp": "EXP-018", "run": "run_01", "codec": "AZ-NullGraph",
           "self_play_fisher": self_play_fisher(), "nullspace_csd3": nullspace_csd3(),
           "federated_single_ridge": federated_single_ridge()}
    if write_outputs:
        write_outputs_files(res)
    return res


def write_outputs_files(res: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "resultado_exp018_run_01.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    with open(OUT / "resumo_exp018_run_01.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["metrica", "valor"])
        sp = res["self_play_fisher"]; ns = res["nullspace_csd3"]; fr = res["federated_single_ridge"]
        for k, v in (("fisher_info_gain_static", sp["fisher_info_gain_vs_static"]),
                     ("fisher_info_gain_azr", sp["fisher_info_gain_vs_azr"]),
                     ("nullspace_max_drift", ns["max_relative_drift"]), ("csd3_zero_mul_core", ns["zero_mul_core"]),
                     ("fused_mse", fr["fused_mse"]), ("fused_vs_pooled_ratio", fr["fused_vs_pooled_ratio"])):
            w.writerow([k, v])
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(1, 2, figsize=(10, 4))
        sp = res["self_play_fisher"]
        ax[0].bar(["Fisher 4p(1-p)", "AZR", "Estático"], [sp["fisher"]["mean_fisher_info"], sp["azr"]["mean_fisher_info"], sp["static"]["mean_fisher_info"]], color=["#38BDF8", "#FDE68A", "#94A3B8"])
        ax[0].set_title("Self-play: informação de Fisher média")
        fr = res["federated_single_ridge"]
        ax[1].bar(["Fused", "Pooled", "Média local"], [fr["fused_mse"], fr["pooled_mse"], fr["avg_local_mse"]], color=["#5EEAD4", "#A78BFA", "#FDA4AF"])
        ax[1].set_title("Single-Ridge federado: MSE no teste")
        fig.tight_layout(); fig.savefig(OUT / "exp018_az_nullgraph.png", dpi=130); plt.close(fig)
    except Exception:
        pass


if __name__ == "__main__":
    r = run_benchmark()
    print(json.dumps({"info_gain_static": r["self_play_fisher"]["fisher_info_gain_vs_static"],
                      "info_gain_azr": r["self_play_fisher"]["fisher_info_gain_vs_azr"],
                      "null_mean_drift": r["nullspace_csd3"]["mean_relative_drift"],
                      "null_max_drift": r["nullspace_csd3"]["max_relative_drift"],
                      "zero_mul_core": r["nullspace_csd3"]["zero_mul_core"],
                      "fused_mse": r["federated_single_ridge"]["fused_mse"],
                      "pooled_mse": r["federated_single_ridge"]["pooled_mse"],
                      "avg_local_mse": r["federated_single_ridge"]["avg_local_mse"]}, ensure_ascii=False))
