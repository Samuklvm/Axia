import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_exp029 as r


def test_exp029_mx4_nullspace_shardstream_g1_a_g5():
    res = r.run_benchmark(write_outputs=False)
    s = res["summary"]
    g1 = res["g1_mx4"]
    assert g1["pair_count_4064"] == 4064 and g1["pair_errors_int"] == 0 and g1["pair_errors_fp64"] == 0
    assert g1["bf16_pairs_65536"] == 65536 and g1["bf16_errors"] == 0
    assert g1["scalar_products_1000_k3584"] == 1000 and g1["scalar_k"] == 3584 and g1["scalar_divergences"] == 0
    assert g1["kulisch_verified_200"] >= 200 and g1["kulisch_anchor_emax_menos_92"] is True
    assert g1["max_abs_S_b_teorico"] == 88080384 and 24.3 < g1["int32_headroom"] < 24.5
    assert g1["sentinel_ff_captured"] is True
    assert g1["mul_instructions_total"] == 0 and g1["zero_mul_assembly"] is True
    assert g1["wgsl"]["mul_ops"] == 0 and g1["wgsl"]["zero_mul_wgsl"] is True
    assert g1["wgsl"]["subgroup_shuffle"] is True and g1["wgsl"]["block32_entry"] is True
    ns = res["g2_g3_g4_nullspace"]
    n = ns["summary"]
    assert n["bilateral_recusa_ok"] is True and n["bilateral_recusa_restante_pct"] <= 0.5
    assert n["bilateral_router_flip_pct"] == 0.0
    assert n["bilateral_gate_ok"] is True and n["bilateral_gate_delta_max"] < 1e-11
    assert n["bilateral_gate_delta_all_max"] < 1e-11
    assert n["bilateral_cosine_ok"] is True and n["bilateral_epistemic_cosine_min"] >= 0.9999
    assert n["bilateral_norm_ok"] is True and n["bilateral_norm_ratio_max"] <= 0.15
    assert n["bilateral_experts_intact"] is True
    assert n["naive_rank1_falha"] is True and n["naive_rank1_recusa_restante_pct"] > 0.5
    assert n["naive_multidir_falha"] is True
    assert n["all_gates_ok"] is True
    g5 = res["g5_shardstream"]
    assert g5["rans"]["bit_exact"] is True and g5["rans"]["random_roundtrip_ok"] is True
    assert g5["rans"]["canonicalizou_neg_zero"] is True and g5["rans"]["kanonical_roundtrip_exact"] is True
    assert g5["rans"]["adaptive_bytes"] <= min(g5["rans"]["order0_bytes"], g5["rans"]["delta_bytes"]) + 5
    assert g5["pages"]["aligned"] is True and g5["pages"]["page_size"] == 256 * 1024
    assert g5["pages"]["seals_ok"] is True and g5["pages"]["unpacked_bit_exact"] is True
    assert g5["pages"]["tamper_detected"] is True
    assert g5["planner"]["peak_temp_gb"] <= 80.0 and g5["planner"]["within_budget"] is True
    assert g5["planner"]["within_small_budget"] is False
    assert g5["planner"]["total_layers"] == 93 and g5["planner"]["shards_total"] == 96
    assert g5["planner"]["resume_markers"] == 93
    assert abs(g5["planner"]["total_tb"] - 1.561) < 0.001
    assert g5["planner"]["kimi_k31"]["camadas"] == 93 and g5["planner"]["kimi_k31"]["shards"] == 96
    fr = g5["forge_resume"]
    assert fr["interrupted"] is True and fr["markers_after_interrupt"] == 2
    assert fr["resumed"] == 2 and fr["forged"] == 1 and fr["all_markers_valid"] is True
    assert fr["subprocess_ok"] is True and fr["axk_ok"] is True
    assert set(g5["profiles"].keys()) == {"A", "B", "C"}
    assert s["all_gates_ok"] is True
    out = r.OUT / "resultado_exp029_run_02.json"
    if out.exists():
        d = json.loads(out.read_text(encoding="utf-8"))
        assert d["summary"]["all_gates_ok"] is True
        assert d["summary"]["g5_planner_layers"] == 93 and d["summary"]["g5_planner_shards"] == 96
        assert (r.OUT / "resumo_exp029_run_02.csv").exists()
    assert (r.EXP / "conclusao.md").exists()
    assert (r.RUN01 / "resultado_exp029_run_01.json").exists()


def test_forge_k31_docs_e_perfis_existem():
    doc = r.REPO_ROOT / "docs" / "teoria" / "12_arquitetura_axia_forge_k31.md"
    assert doc.exists()
    txt = doc.read_text(encoding="utf-8")
    for tok in ("MX4-BitExact-NullAblate", "ShardStream-ExactForge", "Kimi-K3.1-Pro", "E_max - 92",
                "Nibble-LUT", "rANS", "256 KiB", "NullSpace", "80 GB", "88.080.384"):
        assert tok in txt, tok
