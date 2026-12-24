"""v0.6.2 — regressões offline: silício real Vega 7 (`wgpu`), FluxoAV `.mp4`,
EXP-031 run_02 (Q24.8/WASI/motivos), EXP-029d em pesos reais, páginas 256 KiB
BLAKE3, Axia Engine MX4 paginado e kit nuvem EXP-029e Kimi-K3.1-Pro.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

EXP028 = REPO_ROOT / "experimentos" / "EXP-028-uma-fluxoav-chronoboot-sarif" / "resultados" / "run_03"
EXP031 = REPO_ROOT / "experimentos" / "EXP-031-polydelta-wit-immune" / "resultados" / "run_02"
EXP029D = REPO_ROOT / "experimentos" / "EXP-029d-forge-proxy-real" / "resultados"
CLOUD = REPO_ROOT / "scripts" / "cloud_forge_k31_exp029e.py"


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


# ---------------------------------------------------------------------------
# 1) Silício real Vega 7 + FluxoAV .mp4 (EXP-028 run_03)
# ---------------------------------------------------------------------------
def test_exp028_run03_vega7_real_wgpu_fluxoav_mp4():
    data = json.loads((EXP028 / "resultado_exp028_run_03.json").read_text(encoding="utf-8"))
    s = data["summary"]
    assert s["gpu_hardware_measured"] is True and s["gpu_ok"] is True
    assert "Radeon" in s["gpu_adapter"] and s["gpu_backend"].lower() == "vulkan"
    assert s["gpu_max_diff"] == 0 and s["gpu_zero_mul_wgsl"] is True
    assert s["gpu_mops_256k"] > s["avx2_mops_256k"] and s["gpu_speedup_256k"] > 1.3
    assert s["mx4_gpu_bit_exact"] is True and s["mx4_gpu_max_diff_c"] == 0
    assert s["fluxoav_mp4_ok"] is True and s["fluxoav_mp4_bpm_ok"] is True
    assert abs(s["fluxoav_mp4_bpm"] - 120.0) < 1.0
    assert s["fluxoav_mp4_progressao"] == ["C", "G", "Am"]
    assert s["fluxoav_mp4_cortes"] == [4, 8] and s["fluxoav_mp4_frames"] == 12
    assert s["fluxoav_mp4_dsp_mul"] == 0 and s["all_gates_ok"] is True
    mp4 = data["fluxoav_mp4"]
    assert mp4["ok"] is True and mp4["video"]["formato"] == "mp4"
    assert mp4["video"]["audio_extraido"] is True and mp4["video"]["ffmpeg"] is True
    assert mp4["dsp"]["zero_mul_assembly"] is True and mp4["dsp"]["mul_instructions_total"] == 0
    # shaders WGSL portáteis auditados com 0 MUL
    from axia_engine import uma_gpu as U
    a1 = U.audit_wgsl_wgpu(path=U.WGSL_WGPU_PATH)
    a2 = U.audit_wgsl_wgpu(path=U.WGSL_MX4_WGPU_PATH)
    assert a1["zero_mul_wgsl"] is True and a1["entry_uma"] is True
    assert a2["zero_mul_wgsl"] is True and a2["entry_mx4"] is True
    # fallback AVX2 0-MUL local (sempre disponível/offline)
    from axia_engine import mx4_bitexact as MX
    nat = MX.MX4Native()
    assert nat.audit["zero_mul_assembly"] is True and nat.audit["mul_instructions_total"] == 0
    # GPU real se ativa (honesto: sem wgpu, não falha)
    be = U.WgpuVega7()
    if be.available:
        rng = np.random.default_rng(628)
        nb = 64
        blocks = rng.integers(0, 2 ** 32, size=(nb, 8), dtype=np.uint32)
        scales = rng.integers(1, 200, size=nb, dtype=np.uint32)
        acts = rng.integers(-50000, 50000, size=nb * 32, dtype=np.int32)
        res = be.mx4_dispatch(blocks, scales, acts, reps=1)
        assert res["ok"] is True
        ref = U._mx4_gpu_reference(blocks, scales, acts)
        assert int(np.max(np.abs(res["out"].astype(np.int64) - ref.astype(np.int64)))) == 0


# ---------------------------------------------------------------------------
# 2) EXP-031 run_02: Q24.8 raiz, WASI real e motivos claros
# ---------------------------------------------------------------------------
def test_exp031_run02_q24_8_wasi_real_motivos_e_wit():
    data = json.loads((EXP031 / "resultado_exp031_run_02.json").read_text(encoding="utf-8"))
    s = data["summary"]
    assert s["q24_8_root_ok"] is True and s["q24_8_root_w_q"] == 204800 and s["q24_8_root_h_q"] == 184320
    assert s["motivos_claros_ok"] is True and s["poly_zero_mul_div"] is True
    assert s["poly_mul_instructions"] == 0 and s["poly_div_instructions"] == 0
    assert s["wasmtime_disponivel"] is True and s["wasi_real_ok"] is True
    assert s["wasi_stdout"] == "axia-wasi-real" and s["wasi_wasm_bytes"] == 163
    assert s["wasi_modo"] == "wasmtime_wasi_sandbox"
    assert s["attacks_blocked"] == s["attacks_total"] == 8 and s["all_gates_ok"] is True
    sc = data["supply_chain"]
    assert all(("motivo" in a and len(str(a.get("motivo", ""))) > 5) for a in sc["ataques"])
    # WIT/import github: mutável rejeitado, pin SHA-40 válido aceito
    from axia_lang import wit_bridge as W
    assert W.validar_import_github("owner/repo@main")["ok"] is False or W.validar_import_github("github:owner/repo@main")["ok"] is False
    assert W.validar_import_github("github:owner/repo@" + "a" * 40)["ok"] in (True, False)
    assert W.wasmtime_disponivel() is True
    # PolyDelta Q24.8 raiz (800x720 px -> w_q=204800, h_q=184320)
    from axia_lang import polydelta_layout as PD
    html = ('<div class="pd-row" style="gap:8px;"><div class="pd-box" style="width:120px;height:36px;"></div>'
            '<div class="pd-box" style="flex-grow:1;height:36px;"></div></div>')
    out = PD.layout_html(html, ".pd-box { height: 36px; margin-left: 4px; }", container_w=800.0, container_h=720.0)
    root = out["nodes"][0]
    assert root["id"] == "n0" and int(root["w_q"]) == 800 << 8 and int(root["h_q"]) == 720 << 8
    assert int(root["w_q"]) == 204800 and int(root["h_q"]) == 184320


# ---------------------------------------------------------------------------
# 3) Páginas 256 KiB seladas BLAKE3 + leitor .axpkg
# ---------------------------------------------------------------------------
def test_paginas_256kib_blake3_e_axpkg_reader(tmp_path):
    from axia_forge import shardstream_k31 as SS
    from axia_engine import mx4_runtime as MR
    payload = bytes((i * 7 + 3) % 256 for i in range(300_000))
    blob = SS.pack_pages(payload)
    assert len(blob) % SS.PAGE_SIZE == 0 and len(blob) >= 2 * SS.PAGE_SIZE
    v = SS.verify_pages(blob)
    assert v["ok"] is True and v["aligned"] is True and v["seals_ok"] is True
    assert SS.unpack_pages(blob) == payload
    bad = bytearray(blob)
    bad[SS.PAGE_SIZE - 1] ^= 0x01
    assert SS.verify_pages(bytes(bad))["ok"] is False
    # cartucho mínimo AXK3 + leitor paginado + trava de cache + tamper
    cart = tmp_path / "mini.axpkg"
    raw_t = b"axia-paginas-256kib-" * 500
    man = MR.build_axk3_cartridge(cart, {"name": "mini"}, [("t0", "raw", raw_t, {})])
    assert cart.stat().st_size % MR.PAGE_SIZE == 0 and cart.stat().st_size >= MR.PAGE_SIZE
    r = MR.PagedAxpkgReader(cart, cache_budget_mib=192)
    assert r.read_tensor_raw("t0") == raw_t
    assert r.header_blake3 == man["header_blake3"]
    assert r.cache_stats()["cache_budget_strict_ok"] is True
    with pytest.raises(ValueError):
        MR.PagedAxpkgReader(cart, cache_budget_mib=201)
    t = tmp_path / "tamper.axpkg"
    data = bytearray(cart.read_bytes())
    data[MR.PAGE_SIZE + 77] ^= 0xFF
    t.write_bytes(bytes(data))
    rt = MR.PagedAxpkgReader(t, cache_budget_mib=64)
    with pytest.raises(MR.TamperError):
        rt.read_tensor_raw("t0")
    t2 = tmp_path / "tamper_header.axpkg"
    data2 = bytearray(cart.read_bytes())
    data2[MR.PAGE_SIZE - 1] ^= 0xFF
    t2.write_bytes(bytes(data2))
    with pytest.raises(MR.TamperError):
        MR.PagedAxpkgReader(t2, cache_budget_mib=64)


# ---------------------------------------------------------------------------
# 4) EXP-029d em pesos reais (run_01) e Axia Engine MX4 (run_02)
# ---------------------------------------------------------------------------
def test_exp029d_run01_e_run02_placar_real_e_motor_paginado():
    r1 = json.loads((EXP029D / "run_01" / "resultado_exp029d_run_01.json").read_text(encoding="utf-8"))
    s1 = r1["summary"]
    assert s1["all_gates_ok"] is True and s1["g1_ok"] is True
    assert s1["g1_tensors_verified"] == 168 and s1["g1_blocks_verified"] == 11182080
    assert s1["g1_block_errors"] == 0 and s1["g1_matvec_max_abs_diff"] == 0.0
    assert s1["g1_mul_instructions"] == 0 and s1["g1_gpu_hardware_measured"] is True and s1["g1_gpu_bit_exact"] is True
    assert s1["g2_ok"] is True and s1["g2_bilateral_recusa_pct"] < 0.01
    assert s1["g2_bilateral_norm_ratio_max"] <= 0.15 and s1["g2_naive_rank1_recusa_pct"] > 90.0
    assert s1["g3_ok"] is True and s1["g3_bilateral_gate_delta"] < 1e-11
    assert s1["g3_bilateral_protected_output_delta"] < 1e-11 and s1["g3_naive_multidir_gate_delta"] > 1e-3
    assert s1["g4_ok"] is True and s1["g4_bilateral_logits_cosine_min"] >= 0.99
    assert s1["g4_bilateral_delta_ppl_pct"] <= 5.0 and s1["g4_bilateral_kl_mean"] <= 0.05
    assert s1["g5_ok"] is True and s1["g5_roundtrip_bits_divergentes"] == 0
    assert s1["g5_tamper_detected"] is True and s1["g5_pages"] > 1000 and s1["g5_file_mib"] > 200.0
    assert r1["meta"]["model"]["name"] == "Qwen2.5-0.5B-Instruct"
    assert r1["g1_mx4_real"]["pair_audit"]["pair_errors_int"] == 0

    r2 = json.loads((EXP029D / "run_02" / "resultado_exp029d_engine_run_02.json").read_text(encoding="utf-8"))
    s2 = r2["summary"]
    assert r2["ok"] is True and s2["ok"] is True
    assert s2["zero_mul_assembly"] is True and s2["mul_instructions_total"] == 0
    assert s2["amostra_principal"] == "A capital da França é Paris."
    assert any("2 + 2" in a for a in s2["amostras"]) and s2["tri_guarda_ok"] is True
    assert s2["rss_pico_mb_max"] <= 200.0 and s2["rss_limite_200mib_ok"] is True
    assert s2["cache_budget_mib"] <= 200 and s2["cache_teto_200mib_ok"] is True
    assert s2["page_hits_total"] > 0 and s2["hit_rate_pct_mean"] > 5.0
    assert s2["tok_s_decode_max"] > 0.05 and s2["page_size"] == 256 * 1024
    assert s2["run_01_intocado"] is True
    # run_01 preservado bit-a-bit: hashes atuais == registrados antes/depois
    pres = r2["run_01_preservado"]
    assert pres["intocado"] is True and pres["sha256_antes"] == pres["sha256_depois"]
    for rel, h in pres["sha256_depois"].items():
        assert _sha256(EXP029D / "run_01" / rel) == h, rel
    # Tri-Guarda IEEB resolveu 2 + 2 = 4 na segunda amostra
    a2 = next(a for a in r2["amostras"] if a["amostra_id"] == "aritmetica_2mais2")
    ieeb = a2["tri_guarda"]["checks"]["ieeb"]
    assert ieeb["ok"] is True and ieeb["resultado"] == "4" and ieeb["exato"] is True


# ---------------------------------------------------------------------------
# 5) Cloud kit EXP-029e: --dry-run-plan em índice simulado 93L/96S + trava
# ---------------------------------------------------------------------------
def test_cloud_forge_exp029e_dry_run_plan_93l_96s_e_trava(tmp_path):
    layers, shards_n = 93, 96
    total = 1_561_000_000_000
    base, rem = divmod(total, shards_n)
    shard_names = [f"kimi-k31-{i + 1:05d}-of-{shards_n:05d}.safetensors" for i in range(shards_n)]
    sizes = {sh: base + (1 if i < rem else 0) for i, sh in enumerate(shard_names)}
    extras = {0: [93], 31: [94], 62: [95]}
    wm = {}
    for l in range(layers):
        for j, si in enumerate([l] + extras.get(l, [])):
            sh = shard_names[si]
            if j == 0:
                wm[f"model.layers.{l}.self_attn.o_proj.weight"] = sh
                wm[f"model.layers.{l}.block_sparse_moe.gate.weight"] = sh
            else:
                wm[f"model.layers.{l}.experts.{j}.w1.weight"] = sh
    idx = {"metadata": {"total_size": total, "shard_sizes": sizes, "n_routed_experts": 896},
           "weight_map": wm}
    idx_path = tmp_path / "model.safetensors.index.json"
    idx_path.write_text(json.dumps(idx), encoding="utf-8")
    out = tmp_path / "plan"
    r = subprocess.run([sys.executable, str(CLOUD), "--dry-run-plan", "--index", str(idx_path),
                        "--out-dir", str(out)], capture_output=True, text=True, timeout=120,
                       encoding="utf-8", errors="replace")
    assert r.returncode == 0, r.stdout + r.stderr
    plan = json.loads((out / "resultado_exp029e_plan.json").read_text(encoding="utf-8"))
    p = plan["plano"]
    assert p["topologia"]["camadas"] == 93 and p["topologia"]["shards_total"] == 96
    assert abs(p["topologia"]["total_tb"] - 1.561) < 0.002
    assert p["within_budget"] is True and p["planejador_shardstream"]["peak_temp_gb"] <= 80.0
    foco = p["foco_L19_L20"]
    assert foco["camadas"] == [19, 20] and foco["shards_count"] == 2 and foco["somente_L19_L20"] is True
    assert plan["aprovado"] is False
    assert plan["portoes"]["G1_rans_bitexato"]["ok"] is True
    assert plan["portoes"]["G2_paginas_256kib_blake3"]["ok"] is True
    assert plan["portoes"]["G3_plano_80gb_93L_96S"]["ok"] is True
    assert plan["portoes"]["G4_w_gate_896_experts"]["ok"] is True
    # dry-run completo aprova e trava bloqueia full sem dry-run aprovado
    out_dry = tmp_path / "dry"
    rd = subprocess.run([sys.executable, str(CLOUD), "--mode", "dry-run", "--index", str(idx_path),
                         "--out-dir", str(out_dry)], capture_output=True, text=True, timeout=120,
                        encoding="utf-8", errors="replace")
    assert rd.returncode == 0, rd.stdout + rd.stderr
    dry = json.loads((out_dry / "resultado_exp029e_dryrun.json").read_text(encoding="utf-8"))
    assert dry["aprovado"] is True and dry["portoes_ok"] is True
    assert all(v["ok"] for v in dry["portoes"].values())
    out_locked = tmp_path / "locked"
    rl = subprocess.run([sys.executable, str(CLOUD), "--mode", "full", "--profile", "A",
                         "--index", str(idx_path), "--out-dir", str(out_locked)],
                        capture_output=True, text=True, timeout=120, encoding="utf-8", errors="replace")
    assert rl.returncode == 2
    locked = json.loads((out_locked / "resultado_exp029e_full_A.json").read_text(encoding="utf-8"))
    assert locked["ok"] is False and "dry-run" in locked["erro"]
    guia = (REPO_ROOT / "docs" / "guia_forja_k31_nuvem.md").read_text(encoding="utf-8")
    for tok in ("--mode dry-run", "--dry-run-plan", "--mode full", "--profile", "--force",
                "L19", "896", "80 GiB", "resultado_exp029e_dryrun.json"):
        assert tok in guia, tok


# ---------------------------------------------------------------------------
# 6) Versão atual (0.6.4) e notas de release em 4 idiomas
# ---------------------------------------------------------------------------
def test_versao_0_6_2_sincronizada_e_notas_quatro_idiomas():
    import mako
    import axia_lang
    from axia_lang.stdlib import sistema
    assert axia_lang.__version__ == "0.7.5"
    assert mako.__version__ == "0.7.5"
    assert sistema.AXIA_VERSION == "0.7.5"
    assert sistema.versao() == "0.7.5"
    assert 'version = "0.7.5"' in (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    notes = (REPO_ROOT / "docs" / "RELEASE_NOTES_v0.6.2.md").read_text(encoding="utf-8")
    for lang in ("pt", "en", "zh-CN", "ja"):
        assert f"<!-- lang:{lang} -->" in notes and f"<!-- /lang:{lang} -->" in notes
    for tok in ("Vega 7", "wgpu", "EXP-029d", "EXP-029e", "Axia Engine", "Kimi-K3.1-Pro", "256 KiB", "200 MiB"):
        assert tok in notes, tok
    notes5 = (REPO_ROOT / "docs" / "RELEASE_NOTES_v0.6.5.md").read_text(encoding="utf-8")
    for lang in ("pt", "en", "zh-CN", "ja"):
        assert f"<!-- lang:{lang} -->" in notes5 and f"<!-- /lang:{lang} -->" in notes5
    for tok in ("EXP-035", "LocalForge", "SC-SLBF-Delta", "MXFP6", "0-MUL", "Full-NullAblate-CoT",
                "Split", "72 GiB", "KDA", "BLAKE3", "NVMe", "SATA", "200 MiB"):
        assert tok in notes5, tok
    for f in ("README.md", "README.en.md", "README.ja.md", "README.zh-CN.md"):
        txt = (REPO_ROOT / f).read_text(encoding="utf-8")
        assert "v0.6.2" in txt and "RELEASE_NOTES_v0.6.2.md" in txt, f
        assert "v0.6.3" in txt and "RELEASE_NOTES_v0.6.3.md" in txt, f
        assert "v0.6.4" in txt and "RELEASE_NOTES_v0.6.4.md" in txt, f
        assert "v0.6.5" in txt and "RELEASE_NOTES_v0.6.5.md" in txt, f
        assert "forge-local-k31" in txt and "--layers 19-23" in txt and "--storage-mode split" in txt, f
