"""Testes offline do EXP-035 — LocalForge-K3.1 Split, MXFP6 0-MUL, SC-SLBF-Delta,
Full-NullAblate-CoT, runtime KDA <=200 MiB e Storage Livre (8 portões G1..G8)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SRC_DIR = Path(__file__).resolve().parent
for p in (str(ROOT), str(SRC_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import run_exp035 as R  # noqa: E402


def test_exp035_artefatos_run01_oito_portoes():
    out = R.OUT01
    d = json.loads((out / R.JSON_NAME).read_text(encoding="utf-8"))
    s = d["summary"]
    assert d["ok"] is True and s["all_gates_ok"] is True and s["gates_ok"] == "8/8"
    assert s["gates_pass"] == ["G1", "G2", "G3", "G4", "G5", "G6", "G7", "G8"]
    assert s["gates_fail"] == [] and s["100_local"] is True and s["custo_local_usd"] == 0.0
    # G1 Split 72 GiB
    g1 = d["G1_split_72gib"]
    assert g1["ok"] is True and g1["split_72gib"]["total_gib"] == 71.99
    assert g1["split_72gib"]["hot_gib"] == 58.54 and g1["split_72gib"]["cold_gib"] == 13.48
    assert g1["split_72gib"]["slots"] == 896 and g1["split_72gib"]["H_super"] == 8 and g1["split_72gib"]["K_bases"] == 14
    assert g1["validacao_espaco"]["ok"] is True and g1["validacao_espaco"]["margem_pct"] == 10.0
    assert g1["forja_split_sintetica"]["volumes_distintos"] is True
    assert "--layers 19-23" in g1["comandos"]["canario_L19_L23"]
    assert "--layers all" in g1["comandos"]["forja_completa_72gib_split"]
    assert "--storage-mode split" in g1["comandos"]["forja_completa_72gib_split"]
    # G2/G4/G5 compressão + kernels 0-MUL
    g2 = d["G2_kernels_compressao"]; g4 = d["G4_kernels_0mul"]; g5 = d["G5_3tier_gauge_kl"]
    assert g2["ok"] is True and g4["ok"] is True and g5["ok"] is True
    assert g4["assembly"]["zero_mul_assembly"] is True and g4["assembly"]["mul_instructions_total"] == 0
    assert g4["wgsl"]["zero_mul_wgsl"] is True and g4["wgsl"]["mul_ops"] == 0
    assert g4["pares_8192"]["pares_testados"] == 8192 and g4["pares_8192"]["max_abs_diff"] == 0.0
    assert g4["gemm_tiled"]["max_abs_diff_zero"] is True and g4["gemm_tiled"]["csr_invert_ok"] is True
    sc = g2["sc_slbf_delta"]
    assert sc["venceu_reap_e_hc_smoe"] is True
    assert sc["erro_quadratico_relativo"] < sc["reap_erro_quadratico_relativo"]
    assert sc["erro_quadratico_relativo"] < sc["hc_smoe_erro_quadratico_relativo"]
    assert sc["cosseno_saida"] > sc["reap_cosseno_saida"] and sc["cosseno_saida"] > sc["hc_smoe_cosseno_saida"]
    assert sc["slots_vivos"] == 896 and sc["slots_896_vivos"] is True
    assert g2["tier0_72gib"]["total_estimado_gib"] == 30.3 and g2["tier0_72gib"]["banda0_lossless"] is True
    assert g2["gauge_fixing"]["parametros_redundantes_removidos"] == 48
    assert g2["kl_recalibracao"]["kl_depois"] < g2["kl_recalibracao"]["kl_antes"]
    assert g2["patch_kimi_r8_estimado_mib"] == 16.58 and g2["patch_limite_mib"] == 64.0
    # G3 retomada pós-SIGKILL
    g3 = d["G3_resume_split"]
    assert g3["ok"] is True and g3["zero_bits_divergentes"] is True
    assert g3["retomada"]["layers_done"] == [19, 20, 21]
    assert g3["retomada"]["hot_bits_iguais"] is True and g3["retomada"]["cold_bits_iguais"] is True
    assert g3["retomada"]["merkle_ref"] == g3["retomada"]["merkle_resumed"]
    assert g3["retomada"]["temps_final_bytes"] == 0
    assert g3["estagios_completos_todas_camadas"] is True
    assert g3["manifesto"]["paginas_256kib_validas_pct"] == 100.0
    # G6 Full-NullAblate-CoT reversível
    g6 = d["G6_full_nullablate_cot"]; m = g6["metricas"]
    assert g6["ok"] is True and m["router_flip_pct"] <= 0.05 and m["attnres_drift_max"] <= 0.01
    assert m["cosseno_min_protegidos"] >= 0.9995 and m["kl_benign"] <= 0.005
    assert m["G_sem_Q_r_max"] < 1e-9 and m["reducao_recusa_qr_pct"] >= 50.0
    assert g6["reversivel"]["ablate_off_max_abs_diff"] == 0.0 and g6["reversivel"]["zero_bits_off"] is True
    assert g6["reversivel"]["ablate_on_matrizes"] == 279 and g6["reversivel"]["ablate_off_matrizes"] == 279
    assert g6["patch"]["mib"] <= 64.0 and g6["baselines"]["venceu_baselines"] is True
    assert g6["kill_switches_disparados"] == ["KS-5"]
    # G7 runtime Split
    g7 = d["G7_runtime_split"]
    assert g7["ok"] is True and g7["kda_paging"]["ram_mib"] == 6.0 and g7["kda_paging"]["naive_mib"] == 207.0
    assert g7["kda_paging"]["reducao_ram"] == 34.5 and g7["kda_paging"]["zero_on_recycle_ok"] is True
    assert g7["gated_dsa"]["top_k"] == 2048 and g7["gated_dsa"]["janela_mib"] == 27.54
    assert g7["duorate"]["p1_completas"] == ["tier0"]
    assert g7["prefetch_paralelo"]["paralelo"] is True and g7["corrupcao_cold_detectada"] is True
    assert g7["orcamento_total_mib"] <= 185.0 and g7["rss_pico_mb"] <= 185.0 and g7["rss_limite_200mib_ok"] is True
    # G8 storage livre + migração BLAKE3
    g8 = d["G8_storage_livre"]
    assert g8["ok"] is True
    assert g8["api_storage"]["status_ok"] is True and g8["api_storage"]["config_ok"] is True
    assert g8["migracao_blake3"]["sucesso_remove_origem"] is True
    assert g8["migracao_blake3"]["falha_preserva_origem"] is True
    assert g8["cli"]["install_ok"] is True and g8["cli"]["plan_ok"] is True
    assert g8["instalador"]["parametros_hot_cold_temp_mode"] is True
    assert g8["ui"]["storageCard_api_cli_v065"] is True
    for fn in (R.JSON_NAME, R.CSV_NAME, R.PNG_NAME, "conclusao.md"):
        assert (out / fn).exists() and (out / fn).stat().st_size > 50
    assert (R.EXP_DIR / "conclusao.md").exists()


def test_exp035_bateria_completa_8_portoes_em_tmp(tmp_path):
    res = R.run_exp035(out_dir=str(tmp_path / "run_tmp"), verbose=False)
    s = res["summary"]
    assert res["ok"] is True and s["all_gates_ok"] is True and s["gates_ok"] == "8/8"
    assert s["g3_zero_bits_divergentes"] is True and s["g4_0mul_asm"] == 0 and s["g4_0mul_wgsl"] == 0
    assert s["g7_rss_pico_mb"] <= 200.0 and s["g8_migracao_blake3_sucesso"] is True
    for fn in (R.JSON_NAME, R.CSV_NAME, R.PNG_NAME, "conclusao.md"):
        assert (tmp_path / "run_tmp" / fn).exists() and (tmp_path / "run_tmp" / fn).stat().st_size > 50
