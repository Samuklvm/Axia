"""Testes do Bloco 1 v0.6.5 — seletor livre de instalação/storage multi-SSD + migração BLAKE3."""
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


def test_storage_layout_persistente_env_e_dirs(tmp_path, monkeypatch):
    from axia_engine import storage_layout as SL
    cfg = tmp_path / "storage_paths.json"
    monkeypatch.setenv("AXIA_STORAGE_CONFIG", str(cfg))
    monkeypatch.setenv("AXIA_HOME", str(tmp_path / "app"))
    monkeypatch.setenv("AXIA_HOT_DIR", str(tmp_path / "nvme_hot"))
    monkeypatch.setenv("AXIA_COLD_DIR", str(tmp_path / "sata_cold"))
    monkeypatch.setenv("AXIA_TEMP_DIR", str(tmp_path / "sata_temp"))
    lay = SL.StorageLayout.load()
    assert lay.app_dir == str(tmp_path / "app")
    assert lay.hot_dir == str(tmp_path / "nvme_hot")
    assert lay.cold_dir == str(tmp_path / "sata_cold")
    assert lay.temp_dir == str(tmp_path / "sata_temp")
    assert lay.storage_mode in ("single", "split") and lay.profile == "72gib"
    lay.storage_mode = "split"; lay.profile = "72gib"
    lay.save()
    assert cfg.exists()
    raw = json.loads(cfg.read_text(encoding="utf-8"))
    assert raw["hot_dir"] == str(tmp_path / "nvme_hot") and raw["storage_mode"] == "split"
    # sem env, load lê o arquivo persistido
    for e in ("AXIA_HOME", "AXIA_HOT_DIR", "AXIA_COLD_DIR", "AXIA_TEMP_DIR"):
        monkeypatch.delenv(e, raising=False)
    lay2 = SL.StorageLayout.load()
    assert lay2.app_dir == str(tmp_path / "app") and lay2.hot_dir == str(tmp_path / "nvme_hot")
    assert lay2.storage_mode == "split" and lay2.profile == "72gib"
    assert all(lay2.ensure_dirs().values())
    for p in (lay2.app_dir, lay2.hot_dir, lay2.cold_dir, lay2.temp_dir):
        assert Path(p).is_dir()


def test_deteccao_discos_cim_sugestao_split_e_single(tmp_path, monkeypatch):
    from axia_engine import storage_layout as SL
    cim = json.dumps([
        {"letter": "C", "bus": "NVMe", "media": "SSD", "model": "NVMe C", "size_bytes": 950 * SL.GIB, "free_bytes": 420 * SL.GIB},
        {"letter": "D", "bus": "SATA", "media": "SSD", "model": "SATA D", "size_bytes": 2000 * SL.GIB, "free_bytes": 850 * SL.GIB},
        {"letter": "E", "bus": "SATA", "media": "HDD", "model": "SATA E", "size_bytes": 500 * SL.GIB, "free_bytes": 300 * SL.GIB},
        {"letter": "F", "bus": "SATA", "media": "SSD", "model": "SATA F", "size_bytes": 256 * SL.GIB, "free_bytes": 90 * SL.GIB},
    ])
    drives = SL.detect_windows_drives(cim_text=cim)
    assert len(drives) == 4
    by = {d["letter"]: d for d in drives}
    assert by["C:"]["tipo"] == "NVMe" and by["D:"]["tipo"] == "SATA" and by["E:"]["tipo"] == "SATA"
    assert by["D:"]["free_gib"] == 850.0 and by["C:"]["total_gib"] == 950.0
    sug = SL.suggest_layout(drives, storage_mode="split", profile="72gib")
    assert sug["ok"] is True and sug["storage_mode"] == "split"
    lay = sug["layout"]
    assert lay["hot_dir"].upper().startswith("C:")
    assert lay["cold_dir"].upper().startswith("D:")
    assert lay["temp_dir"].upper().startswith("D:")
    assert lay["profile"] == "72gib"
    assert "72gib" in lay["cold_dir"] or "cold" in lay["cold_dir"].lower()
    # modo single: tudo na pasta única do drive com mais espaço livre (D:)
    sug2 = SL.suggest_layout(drives, storage_mode="single")
    assert sug2["ok"] is True and sug2["layout"]["storage_mode"] == "single"
    lay2 = sug2["layout"]
    assert lay2["hot_dir"].upper().startswith("D:") and lay2["cold_dir"] == lay2["hot_dir"]
    assert lay2["temp_dir"].lower().startswith(lay2["hot_dir"].lower())
    # detector real no host (fallback gracioso permitido) retorna estrutura válida
    real = SL.detect_windows_drives()
    assert isinstance(real, list) and len(real) >= 1
    assert all("letter" in d and "free_gib" in d and "tipo" in d for d in real)


def test_validacao_espaco_margem_10_porcento():
    from axia_engine import storage_layout as SL
    lay = SL.StorageLayout(app_dir="C:\\Axia\\app", hot_dir="C:\\Axia\\models",
                           cold_dir="D:\\Axia\\cold", temp_dir="D:\\Axia\\temp",
                           storage_mode="split", profile="72gib")
    drives = [
        {"letter": "C:", "tipo": "NVMe", "total_gib": 950, "free_gib": 80.0},
        {"letter": "D:", "tipo": "SATA", "total_gib": 2000, "free_gib": 400.0},
    ]
    v = SL.validate_space(lay, profile="72gib", drives=drives)
    assert v["ok"] is True and v["margem_seguranca_pct"] == 10.0
    # 72gib split exige hot ~58.54 GiB + 10% = 64.39 GiB > 80 GiB? 58.54*1.1=64.39 <= 80 ok
    # reduz folga para forçar bloqueio
    drives2 = [
        {"letter": "C:", "tipo": "NVMe", "total_gib": 950, "free_gib": 60.0},
        {"letter": "D:", "tipo": "SATA", "total_gib": 2000, "free_gib": 10.0},
    ]
    v2 = SL.validate_space(lay, profile="72gib", drives=drives2)
    assert v2["ok"] is False and v2["checks"]["hot_dir"]["ok"] is False and v2["checks"]["cold_dir"]["ok"] is False
    # margem customizada
    v3 = SL.validate_space(lay, profile="72gib", drives=drives, required_bytes={"hot_dir": 60 * SL.GIB}, margin=0.10)
    assert v3["ok"] is True  # 60*1.1 = 66 <= 80
    v4 = SL.validate_space(lay, profile="72gib", drives=drives, required_bytes={"hot_dir": 75 * SL.GIB}, margin=0.10)
    assert v4["ok"] is False  # 75*1.1 = 82.5 > 80


def test_move_cartridge_verified_blake3_transacional(tmp_path, monkeypatch):
    from axia_engine import storage_layout as SL
    src = tmp_path / "hot" / "model.axpkg.hot"
    src.parent.mkdir(parents=True)
    payload = os.urandom(256 * 1024) + b"axia-cartucho-v65" * 100
    src.write_bytes(payload)
    import blake3
    h0 = blake3.blake3(payload).hexdigest()
    dst = tmp_path / "cold" / "model.axpkg.hot"
    res = SL.move_cartridge_verified(src, dst)
    assert res["ok"] is True and res["verificado"] is True and res["origem_removida"] is True
    assert not src.exists() and dst.exists() and blake3.blake3(dst.read_bytes()).hexdigest() == h0
    assert not list(dst.parent.glob("*.tmp-*"))
    # origem ausente
    r2 = SL.move_cartridge_verified(src, dst)
    assert r2["ok"] is False and r2["origem_intacta"] is False
    # destino já idêntico → remove origem sem corromper
    src.write_bytes(payload)
    r3 = SL.move_cartridge_verified(src, dst)
    assert r3["ok"] is True and r3["destino_ja_identico"] is True and not src.exists()
    assert blake3.blake3(dst.read_bytes()).hexdigest() == h0
    # falha de verificação BLAKE3 (simulada): origem preservada, sem temporário residual
    src.write_bytes(payload)
    dst2 = tmp_path / "cold2" / "copiar.axpkg.cold"
    calls = {"n": 0}
    real_fn = SL._blake3_file
    def fake_hash(p):
        calls["n"] += 1
        if ".tmp-" in Path(p).name:
            return "0" * 64
        return real_fn(p)
    monkeypatch.setattr(SL, "_blake3_file", fake_hash)
    r4 = SL.move_cartridge_verified(src, dst2)
    assert r4["ok"] is False and "BLAKE3" in r4["erro"] and src.exists() and not dst2.exists()
    assert not list(dst2.parent.glob("*.tmp-*"))
    monkeypatch.setattr(SL, "_blake3_file", real_fn)
    # diretório (pasta de cartucho) com verificação de árvore
    dsrc = tmp_path / "d_src"; dsrc.mkdir(); (dsrc / "a.bin").write_bytes(b"AAA"); (dsrc / "sub").mkdir(); (dsrc / "sub" / "b.bin").write_bytes(b"BBB")
    ddst = tmp_path / "d_dst"
    r5 = SL.move_cartridge_verified(dsrc, ddst)
    assert r5["ok"] is True and r5["origem_removida"] is True and (ddst / "sub" / "b.bin").read_bytes() == b"BBB"


def test_storage_api_cli_e_scripts_instalador(tmp_path, monkeypatch):
    from axia_engine.storage_layout import storage_api
    cfg = tmp_path / "storage_paths.json"
    monkeypatch.setenv("AXIA_STORAGE_CONFIG", str(cfg))
    for e in ("AXIA_HOME", "AXIA_HOT_DIR", "AXIA_COLD_DIR", "AXIA_TEMP_DIR"):
        monkeypatch.delenv(e, raising=False)
    assert storage_api("GET", "/api/mesh/transport/status", "{}") == ""
    st = json.loads(storage_api("GET", "/api/storage/status", "{}"))
    assert st["ok"] is True and st["profile_default"] == "72gib" and len(st["profiles"]) == 6
    assert st["paths_independentes"] == 4 and st["safety_margin_pct"] == 10.0
    profs = {p["id"]: p for p in st["profiles"]}
    assert set(profs) == {"46.5gib", "64gib", "72gib", "ultra-161", "ultra-165", "ultra214"}
    assert "30,30 GiB" in profs["72gib"]["descricao"] or "58,54" in profs["72gib"]["descricao"]
    cfg_res = json.loads(storage_api("POST", "/api/storage/config", json.dumps({
        "app_dir": str(tmp_path / "app"), "hot_dir": str(tmp_path / "hot"),
        "cold_dir": str(tmp_path / "cold"), "temp_dir": str(tmp_path / "temp"),
        "storage_mode": "split", "profile": "72gib"})))
    assert cfg_res["ok"] is True and cfg_res["layout"]["storage_mode"] == "split"
    assert (tmp_path / "hot").is_dir() and cfg.exists()
    # move via API
    fsrc = tmp_path / "hot" / "x.axpkg.hot"; fsrc.write_bytes(b"cartucho" * 1000)
    mv = json.loads(storage_api("POST", "/api/storage/move", json.dumps({"src": str(fsrc), "dst": str(tmp_path / "cold" / "x.axpkg.hot")})))
    assert mv["ok"] is True and mv["verificado"] is True and not fsrc.exists()
    # valida espaço
    val = json.loads(storage_api("POST", "/api/storage/validate", json.dumps({"profile": "72gib"})))
    assert val["ok"] in (True, False) and "checks" in val
    bad = json.loads(storage_api("GET", "/api/storage/rota-inexistente", "{}"))
    assert bad["ok"] is False
    # CLI axia install (dry-run, com config isolada)
    env = dict(os.environ); env["PYTHONIOENCODING"] = "utf-8"; env["AXIA_STORAGE_CONFIG"] = str(cfg)
    for e in ("AXIA_HOME", "AXIA_HOT_DIR", "AXIA_COLD_DIR", "AXIA_TEMP_DIR"):
        env.pop(e, None)
    r = subprocess.run([sys.executable, "-m", "axia_lang", "install", "--install-dir", str(tmp_path / "app"),
                        "--hot-dir", str(tmp_path / "hot"), "--cold-dir", str(tmp_path / "cold"),
                        "--temp-dir", str(tmp_path / "temp"), "--storage-mode", "split", "--profile", "72gib",
                        "--save", "--dry-run"], cwd=str(REPO_ROOT), env=env, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout)
    assert out["ok"] is True and out["saved"] is True and out["layout"]["storage_mode"] == "split"
    assert "forge-local-k31" in out["exemplo_forja"]
    # scripts do instalador aceitam os caminhos e gravam storage_paths.json
    inst = (REPO_ROOT / "scripts" / "installer_install.ps1").read_text(encoding="utf-8", errors="ignore")
    for tok in ("$HotDir", "$ColdDir", "$TempDir", "$StorageMode", "storage_paths.json", "--hot-dir", "--storage-mode"):
        assert tok in inst, tok
    bld = (REPO_ROOT / "scripts" / "build_installer.ps1").read_text(encoding="utf-8", errors="ignore")
    for tok in ("$InstallDir", "$HotDir", "$ColdDir", "$TempDir", "$StorageMode", "StorageMode"):
        assert tok in bld, tok
