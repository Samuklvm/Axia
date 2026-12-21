"""Testes do Bloco 4 v0.6.5 — E2E LocalForge-K3.1 Split, MXFP6 0-MUL, SC-SLBF-Delta,
Full-NullAblate-CoT, runtime KDA ≤ 200 MiB, Storage Livre e release 0.6.5."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


@pytest.fixture(autouse=True)
def _iso_storage(tmp_path, monkeypatch):
    monkeypatch.setenv("AXIA_STORAGE_CONFIG", str(tmp_path / "storage_paths.json"))
    monkeypatch.setenv("AXIA_HOME", str(tmp_path / "app"))
    monkeypatch.setenv("AXIA_HOT_DIR", str(tmp_path / "hot"))
    monkeypatch.setenv("AXIA_COLD_DIR", str(tmp_path / "cold"))
    monkeypatch.setenv("AXIA_TEMP_DIR", str(tmp_path / "temp"))


def _mk_index(root: Path, layers=(19, 20), size: int = 80_000) -> Path:
    import blake3
    root.mkdir(parents=True, exist_ok=True)
    out = []
    for L in layers:
        raw = (f"layer-{L}-e2e-v065-".encode() * (size // 8 + 32))[:size]
        name = f"L{L}.bin"
        (root / name).write_bytes(raw)
        out.append({"layer": int(L), "shards": [{"path": name, "bytes": len(raw), "blake3": blake3.blake3(raw).hexdigest()}]})
    p = root / "model.safetensors.index.json"
    p.write_text(json.dumps({"name": "e2e65", "model": "synthetic-e2e", "layers": out}), encoding="utf-8")
    return p


# ---------------------------------------------------------------------------
# 1) Versão 0.6.5, notas em 4 idiomas, READMEs, diário e relatório de auditoria
# ---------------------------------------------------------------------------
def test_v065_versao_sincronizada_notas_readmes_auditoria():
    import aria
    import axia_lang
    from axia_lang.stdlib import sistema
    assert axia_lang.__version__ == "0.6.5" and aria.__version__ == "0.6.5"
    assert sistema.AXIA_VERSION == "0.6.5" and sistema.versao() == "0.6.5"
    assert 'version = "0.6.5"' in (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    notes = (REPO_ROOT / "docs" / "RELEASE_NOTES_v0.6.5.md").read_text(encoding="utf-8")
    for lang in ("pt", "en", "zh-CN", "ja"):
        assert f"<!-- lang:{lang} -->" in notes and f"<!-- /lang:{lang} -->" in notes
        i0 = notes.index(f"<!-- lang:{lang} -->"); i1 = notes.index(f"<!-- /lang:{lang} -->", i0)
        sec = notes[i0:i1]
        assert "LocalForge" in sec and "EXP-035" in sec and "v0.6.5" in sec, lang
    for tok in ("LocalForge", "SC-SLBF-Delta", "MXFP6", "0-MUL", "Full-NullAblate-CoT", "Split", "72 GiB",
                "KDA", "BLAKE3", "NVMe", "SATA", "200 MiB", "forge-local-k31", "--layers 19-23",
                "--storage-mode split", "v0.6.4...v0.6.5"):
        assert tok in notes, tok
    for f in ("README.md", "README.en.md", "README.zh-CN.md", "README.ja.md"):
        txt = (REPO_ROOT / f).read_text(encoding="utf-8")
        for tok in ("v0.6.5", "RELEASE_NOTES_v0.6.5.md", "forge-local-k31", "--layers 19-23", "--storage-mode split"):
            assert tok in txt, (f, tok)
    ui = (REPO_ROOT / "aria" / "ui" / "aria_studio.ax").read_text(encoding="utf-8")
    assert "Axia v0.6.5 · Local" in ui and "storageCard" in ui and "/api/storage/status" in ui
    ref = (REPO_ROOT / "aria" / "ui" / "aria_studio_reference.html").read_text(encoding="utf-8")
    assert "Axia v0.6.5" in ref
    diario = (REPO_ROOT / "docs" / "diario_pesquisa.md").read_text(encoding="utf-8")
    assert "Sessão #33" in diario and "EXP-035" in diario and "v0.6.5" in diario
    rel = (REPO_ROOT / "docs" / "relatorio_auditoria_completa_axia.md").read_text(encoding="utf-8")
    assert "24." in rel and "v0.6.5" in rel and "EXP-035" in rel


# ---------------------------------------------------------------------------
# 2) Storage Livre: API, CLI real, instalador/UI e migração BLAKE3
# ---------------------------------------------------------------------------
def test_v065_storage_livre_api_cli_e_migracao(tmp_path):
    from axia_engine import storage_layout as SL
    st = json.loads(SL.storage_api("GET", "/api/storage/status", "{}"))
    assert st["ok"] is True and st["profile_default"] == "72gib" and len(st["profiles"]) == 5
    profs = {p["id"]: p for p in st["profiles"]}
    assert set(profs) == {"46.5gib", "64gib", "72gib", "ultra-161", "ultra-165"}
    cim = json.dumps([
        {"letter": "C", "bus": "NVMe", "size_bytes": 950 * SL.GIB, "free_bytes": 400 * SL.GIB},
        {"letter": "D", "bus": "SATA", "size_bytes": 2000 * SL.GIB, "free_bytes": 800 * SL.GIB},
    ])
    drives = SL.detect_windows_drives(cim_text=cim)
    assert [d["tipo"] for d in drives] == ["NVMe", "SATA"]
    sug = json.loads(SL.storage_api("POST", "/api/storage/suggest",
                                    json.dumps({"drives": drives, "storage_mode": "split", "profile": "72gib"})))
    assert sug["ok"] is True and sug["layout"]["hot_dir"].upper().startswith("C:")
    assert sug["layout"]["cold_dir"].upper().startswith("D:") and sug["layout"]["temp_dir"].upper().startswith("D:")
    single = SL.suggest_layout(drives, storage_mode="single")
    assert single["ok"] is True and single["layout"]["cold_dir"] == single["layout"]["hot_dir"]
    # espaço insuficiente bloqueado pela margem 10%
    lay = SL.StorageLayout(app_dir="C:\\Axia\\app", hot_dir="C:\\Axia\\models", cold_dir="D:\\Axia\\cold",
                           temp_dir="D:\\Axia\\temp", storage_mode="split", profile="72gib")
    val_bad = SL.validate_space(lay, profile="72gib", drives=[
        {"letter": "C:", "tipo": "NVMe", "total_gib": 950, "free_gib": 60.0},
        {"letter": "D:", "tipo": "SATA", "total_gib": 2000, "free_gib": 10.0}])
    assert val_bad["ok"] is False

    # CLI real em subprocesso: --detect e --suggest --save (dry-run)
    env = dict(os.environ); env["PYTHONIOENCODING"] = "utf-8"
    env["AXIA_STORAGE_CONFIG"] = str(tmp_path / "storage_paths.json")
    p = subprocess.run([sys.executable, "-m", "axia_lang", "install", "--detect"],
                       cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=60, env=env)
    assert p.returncode == 0, p.stderr
    det = json.loads(p.stdout)
    assert det["ok"] is True and isinstance(det.get("drives"), list) and len(det["drives"]) >= 1
    p2 = subprocess.run([sys.executable, "-m", "axia_lang", "install", "--dry-run", "--save",
                         "--install-dir", str(tmp_path / "app2"), "--hot-dir", str(tmp_path / "hot_nvme"),
                         "--cold-dir", str(tmp_path / "cold_sata"), "--temp-dir", str(tmp_path / "temp_sata"),
                         "--storage-mode", "split", "--profile", "72gib"],
                        cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=60, env=env)
    assert p2.returncode == 0, p2.stderr
    inst = json.loads(p2.stdout)
    assert inst["ok"] is True and inst["modo"] == "split" and inst["layout"]["hot_dir"] == str(tmp_path / "hot_nvme")
    assert inst["layout"]["cold_dir"] == str(tmp_path / "cold_sata") and inst["saved"] is True
    cfg = json.loads((tmp_path / "storage_paths.json").read_text(encoding="utf-8"))
    assert cfg["storage_mode"] == "split" and cfg["profile"] == "72gib"
    assert "forge-local-k31" in inst["exemplo_forja"] and "--storage-mode split" in inst["exemplo_forja"]

    # migração BLAKE3 transacional (sucesso + falha preserva origem)
    src = tmp_path / "mig_src" / "m.axpkg.hot"; src.parent.mkdir(parents=True)
    payload = os.urandom(64 * 1024) + b"axia-v065-migracao" * 16
    src.write_bytes(payload)
    import blake3
    h0 = blake3.blake3(payload).hexdigest()
    mv = json.loads(SL.storage_api("POST", "/api/storage/move", json.dumps({
        "src": str(src), "dst": str(tmp_path / "mig_dst" / "m.axpkg.hot"), "verify": True})))
    assert mv["ok"] is True and mv["verificado"] is True and not src.exists()
    assert blake3.blake3((tmp_path / "mig_dst" / "m.axpkg.hot").read_bytes()).hexdigest() == h0
    src2 = tmp_path / "mig_fail_src" / "m2.axpkg.hot"; src2.parent.mkdir(parents=True); src2.write_bytes(payload)
    real = SL._blake3_file
    SL._blake3_file = lambda pth: "0" * 64 if ".tmp-" in Path(pth).name else real(pth)
    try:
        bad = SL.move_cartridge_verified(src2, tmp_path / "mig_fail_dst" / "m2.axpkg.hot")
    finally:
        SL._blake3_file = real
    assert bad["ok"] is False and src2.exists() and not (tmp_path / "mig_fail_dst" / "m2.axpkg.hot").exists()
    assert blake3.blake3(src2.read_bytes()).hexdigest() == h0
    # instalador + UI com storage livre
    bps = (REPO_ROOT / "scripts" / "build_installer.ps1").read_text(encoding="utf-8")
    ips = (REPO_ROOT / "scripts" / "installer_install.ps1").read_text(encoding="utf-8")
    for tok in ("$HotDir", "$ColdDir", "$TempDir", "$StorageMode"):
        assert tok in bps and tok.strip("$") in ips
    assert "storage_paths.json" in ips
    assert "0.6.5" in bps and "0.6.5" in ips


# ---------------------------------------------------------------------------
# 3) CLI forge-local-k31 (plan + execução real Split) e EXP-035
# ---------------------------------------------------------------------------
def test_v065_forge_local_k31_cli_split_e_exp035_8_gates(tmp_path):
    env = dict(os.environ); env["PYTHONIOENCODING"] = "utf-8"
    env["AXIA_STORAGE_CONFIG"] = str(tmp_path / "storage_paths.json")
    p = subprocess.run([sys.executable, "-m", "axia_lang", "forge-local-k31", "--plan",
                        "--profile", "72gib", "--storage-mode", "split"],
                       cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=60, env=env)
    assert p.returncode == 0, p.stderr
    plan = json.loads(p.stdout)
    assert plan["ok"] is True and "--layers 19-23" in plan["comando_canario_L19_L23"]
    assert "--layers all" in plan["comando_forja_completa_72gib_split"]
    assert "--storage-mode split" in plan["comando_forja_completa_72gib_split"]
    assert "--profile 72gib" in plan["comando_forja_completa_72gib_split"]
    # execução real do CLI em 1 camada Split
    idx = _mk_index(tmp_path / "src", layers=(19,), size=60_000)
    hot = tmp_path / "nvme"; cold = tmp_path / "sata"; temp = tmp_path / "tmpstage"
    p2 = subprocess.run([sys.executable, "-m", "axia_lang", "forge-local-k31", "--profile", "72gib",
                         "--storage-mode", "split", "--source-index", str(idx), "--layers", "19",
                         "--hot-dir", str(hot), "--cold-dir", str(cold), "--temp-dir", str(temp),
                         "--schedule", "", "--ablate", "off", "--quiet"],
                        cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=120, env=env)
    assert p2.returncode == 0, p2.stderr + p2.stdout
    res = json.loads(p2.stdout)
    assert res["ok"] is True and res["layers_done"] == [19]
    assert Path(res["hot_path"]).parent == hot and Path(res["cold_path"]).parent == cold
    assert res["temps_final_bytes"] == 0
    # EXP-035: artefatos run_01 com 8/8 portões
    exp = REPO_ROOT / "experimentos" / "EXP-035-localforge-k31-split"
    d = json.loads((exp / "resultados" / "run_01" / "resultado_exp035_run_01.json").read_text(encoding="utf-8"))
    s = d["summary"]
    assert d["ok"] is True and s["all_gates_ok"] is True and s["gates_ok"] == "8/8"
    assert s["gates_pass"] == ["G1", "G2", "G3", "G4", "G5", "G6", "G7", "G8"]
    assert s["g3_zero_bits_divergentes"] is True and s["g4_0mul_asm"] == 0 and s["g4_0mul_wgsl"] == 0
    assert s["g7_rss_pico_mb"] <= 200.0 and s["g7_rss_alvo_185mib_ok"] is True
    assert s["g8_migracao_blake3_sucesso"] is True and s["g8_migracao_falha_preserva_origem"] is True
    for fn in ("resultado_exp035_run_01.json", "resumo_exp035_run_01.csv",
               "exp035_localforge_k31_split.png", "conclusao.md"):
        assert (exp / "resultados" / "run_01" / fn).exists() and (exp / "resultados" / "run_01" / fn).stat().st_size > 50
    assert (exp / "conclusao.md").exists()


# ---------------------------------------------------------------------------
# 4) Integração viva: Full-NullAblate-CoT + runtime Split (.axpkg-v6.5)
# ---------------------------------------------------------------------------
def test_v065_full_nullablate_reversivel_e_runtime_split_vivo(tmp_path):
    from axia_engine import axpkg_v65_runtime as RT
    from axia_forge import full_nullablate_cot as FN
    from axia_forge import local_forge_k31 as LF

    cot = FN.executar_full_nullablate()
    assert cot["ok"] is True
    m = cot["metricas"]
    assert m["router_flip_pct"] <= 0.05 and m["attnres_drift_max"] <= 0.01
    assert m["cosseno_min_protegidos"] >= 0.9995 and m["kl_benign"] <= 0.005
    assert cot["ablate_off"]["max_abs_diff_off"] == 0.0
    assert cot["patch"]["mib"] <= 64.0 and "KS-5" in cot["kill_switches_disparados"]
    assert cot["baselines"]["venceu_baselines"] is True

    idx = _mk_index(tmp_path / "src_rt", layers=(19, 20), size=70_000)
    res = LF.forjar_local_k31(idx, tmp_path / "out", profile="72gib", storage_mode="split", layers="all",
                              hot_dir=str(tmp_path / "hot"), cold_dir=str(tmp_path / "cold"),
                              temp_dir=str(tmp_path / "temp"), schedule="", resume=True, ablate="off")
    assert res["ok"] is True and res["layers_done"] == [19, 20]
    rt = RT.AxpkgV65Runtime(res["manifest_path"], tmp_path / "rtwork")
    demo = rt.executar_demo_split([b"tok1", b"tok2", b"tok3", b"tok4"])
    assert demo["ok"] is True
    assert demo["kda_paging"]["ram_mib"] == 6.0 and demo["kda_paging"]["naive_mib"] == 207.0
    assert demo["kda_paging"]["zero_on_recycle_ok"] is True
    assert demo["gated_dsa"]["top_k"] == 2048 and demo["duorate"]["p2_completas"] == ["tier0", "super", "bases", "tail"]
    assert demo["orcamento_total_mib"] <= 185.0 and demo["rss_pico_mb"] <= 200.0
