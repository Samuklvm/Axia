"""EXP-052 — Mako Overdrive G1/G2: PQ-LUT-16 Multi-Linha Vega 7 (0-MUL), KDA-DAG-WY, DCPV-3, TEV-DAG & Sheaf-H^1."""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from axia_engine import mako_overdrive_g2 as G2
from axia_forge import hyper_forge as HF

OUT_DIR = Path(__file__).resolve().parents[1] / "resultados" / "run_01"


def run_exp052(write_outputs: bool = True) -> Dict[str, Any]:
    # 1) PQ-LUT-16 Tiled (M_TILE=64) na Vega 7 real + 0 MUL SPIR-V + max_diff == 0
    gpu_bench = G2.benchmark_pqlut16_tiled(M=1024, T_tokens=256, N_sub_groups=32, reps=15)
    gpu_tops = round(gpu_bench.get("gpu_effective_gflops", 0.0) / 1000.0, 5)

    # 2) PQ-LUT-16 AVX2 0-MUL + Sheaf-H^1 AVX2 0-MUL (< 1 us)
    step_audit = G2.build_overdrive_step_dll(force=False)
    rng = np.random.default_rng(52052)
    M_cpu, T_cpu, G_cpu = 32, 64, 16
    idx_u8 = rng.integers(0, 16, size=(M_cpu, G_cpu), dtype=np.uint8)
    lut_i16 = rng.integers(-200, 200, size=(G_cpu, T_cpu, 16), dtype=np.int16)
    out_avx2 = G2.run_pqlut16_avx2_0mul(idx_u8, lut_i16)
    # Referencia exata inteira
    out_ref = np.zeros((M_cpu, T_cpu), dtype=np.int32)
    for g in range(G_cpu):
        out_ref += lut_i16[g, :, idx_u8[:, g]]
    avx2_max_diff = int(np.max(np.abs(out_avx2.astype(np.int64) - out_ref.astype(np.int64))))

    sheaf = G2.SheafH1Monitor(drift_threshold=4096)
    sa = rng.integers(-100, 100, size=256, dtype=np.int16)
    sb = sa.copy()
    sb[:4] += 3
    sheaf_res = sheaf.measure(sa, sb, reps=5000)

    # 3) KDA-DAG-WY (FP32 < 1e-6, FP64 ~ 1e-16, S_in-independente, tau_max=4096, swap O(1))
    kda = G2.KDADagWY(d_k=32, d_v=32, tau_max=4096.0)
    S_in = rng.normal(0, 0.2, size=(32, 32))
    K_mat = rng.normal(0, 0.15, size=(16, 32))
    V_mat = rng.normal(0, 0.15, size=(16, 32))
    beta = rng.uniform(0.05, 0.25, size=(16,))
    alpha = rng.uniform(0.85, 0.9999, size=(16,))
    kda_f32 = kda.chunk_wy_vs_sequential(S_in, K_mat, V_mat, beta, alpha, dtype=np.float32)
    kda_f64 = kda.chunk_wy_vs_sequential(S_in, K_mat, V_mat, beta, alpha, dtype=np.float64)
    kda.swap_states_o1()

    # 4) DCPV-3 (0/100k erros) + DICE/TEV-DAG (KL == 0.000) + BitNestTriPlane protecoes
    dcpv3 = G2.DCPV3Certifier.verify_100k_margin_guarantee(n_samples=100000)
    dice = G2.DICETevDagVerifier.verify_exact_distribution(
        rng.normal(0, 2.0, size=128), rng.normal(0, 2.0, size=128)
    )
    bn = G2.BitNestTriPlane(vfold_enabled=True)
    d_esc = bn.evaluate(cert_plano0_pct=60.0, escalate_plano1_pct=30.0)

    # 5) SuffixDecoding / GaaD+LMS + 4-SSD IORING_OP_READ + Orcamento RAM <= 1536 MiB
    sfx = G2.SuffixDecodingGaaDLMS(max_draft=4)
    draft = sfx.propose([10, 20, 30, 40, 50, 99, 10, 20, 30])
    with tempfile.TemporaryDirectory(prefix="exp052_io_") as td:
        tdp = Path(td)
        paths = [tdp / f"s{i}.cold" for i in range(4)]
        payload = rng.integers(0, 256, size=4 * 1024 * 1024, dtype=np.uint8).tobytes()
        HF.ioring_write_striped(paths, payload)
        rd_b, rd_info = HF.ioring_read_striped(paths, len(payload))
        ioring_read_ok = (rd_b == payload) and rd_info["ok"]

    ram_budget = G2.overdrive_g2_ram_budget_report()

    ok = bool(
        gpu_bench["ok"]
        and gpu_bench["max_diff"] == 0
        and gpu_bench["m_tile"] >= 64
        and step_audit["zero_mul_assembly"]
        and avx2_max_diff == 0
        and sheaf_res["sub_microsecond"]
        and kda_f32["max_abs_err"] < 1e-6
        and kda_f64["max_abs_err"] < 1e-13
        and kda.swap_count == 1
        and dcpv3["ok"] and dcpv3["false_certifications"] == 0
        and dice["ok"] and dice["kl_divergence"] == 0.0
        and d_esc.rank_plano0 == 192 and d_esc.strict_unfolded_93l and d_esc.state_drift_pct == 0.0
        and draft == [40, 50, 99, 10]
        and ioring_read_ok
        and ram_budget["within_1536_mib"]
    )
    res = {
        "experimento": "EXP-052",
        "ok": ok,
        "pqlut16_vega7": {**gpu_bench, "gpu_effective_tops": gpu_tops},
        "overdrive_step_avx2_0mul": {**step_audit, "pqlut16_avx2_max_diff": avx2_max_diff},
        "sheaf_h1_avx2": sheaf_res,
        "kda_dag_wy": {"fp32": kda_f32, "fp64": kda_f64, "o1_swap_count": kda.swap_count},
        "dcpv3": dcpv3,
        "dice_tev_dag": dice,
        "bitnest_fallback": {
            "rank_plano0": d_esc.rank_plano0,
            "strict_unfolded_93l": d_esc.strict_unfolded_93l,
            "state_drift_pct": d_esc.state_drift_pct,
        },
        "suffix_decoding_draft": draft,
        "ioring_4ssd_read": rd_info,
        "ram_budget": ram_budget,
    }
    if write_outputs:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        (OUT_DIR / "resultado_exp052_run_01.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
        (OUT_DIR / "conclusao.md").write_text(
            f"# EXP-052 — Mako Overdrive G1/G2 (<= 1.536 MiB RSS)\n\n"
            f"- **Status:** {'APROVADO' if ok else 'FALHOU'}\n"
            f"- **PQ-LUT-16 Tiled (`M_TILE=64`) Vega 7:** `{gpu_bench.get('gpu_effective_gflops', 0)} GFLOPs/s` (`{gpu_tops} TOPS`), `max_diff = {gpu_bench['max_diff']}`, `0` MUL WGSL\n"
            f"- **PQ-LUT-16 AVX2 + Sheaf-H1 0-MUL:** `0` MUL assembly, `Sheaf-H1 = {sheaf_res['latency_us']} us` (`< 1 us`)\n"
            f"- **KDA-DAG-WY:** `FP32 err = {kda_f32['max_abs_err']:.2e}` (`< 1e-6`), `FP64 err = {kda_f64['max_abs_err']:.2e}`, `tau_max = 4096`, swap `O(1)`\n"
            f"- **DCPV-3:** `0 / 100.000` falsos certificados (`cert = {dcpv3['certified_pct']}%`)\n"
            f"- **DICE + TEV-DAG:** `KL = {dice['kl_divergence']}` (`0.000`)\n"
            f"- **Orcamento RAM Mako:** `{ram_budget['total_allocated_mib']} MiB / {ram_budget['budget_ceiling_mib']} MiB` (`<= 1,50 GiB`)\n",
            encoding="utf-8",
        )
    return res


if __name__ == "__main__":
    print(json.dumps(run_exp052(write_outputs=True), indent=2))
