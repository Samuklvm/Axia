"""Testes do Bloco 3 v0.6.5 — pipeline axia forge-local-k31 (Split NVMe+SATA,
Full-NullAblate-CoT reversível, retomada pós-SIGKILL) e runtime `.axpkg-v6.5`
(leitor Hot+Cold paralelo, KDA double-buffer 6,00 MiB zero-on-recycle, DSA Top-2048,
DuoRate prefixo e RSS <= 200 MiB)."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import blake3
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _b3(data: bytes) -> str:
    return blake3.blake3(data).hexdigest()


def _b3_file(p: Path) -> str:
    return blake3.blake3(p.read_bytes()).hexdigest()


def _mk_index(root: Path, layers=(19, 20, 21), size: int = 240_000, shards_por_camada: int = 1) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    out_layers = []
    for L in layers:
        shards = []
        for j in range(shards_por_camada):
            raw = (f"layer-{L}-{j}-payload-".encode("utf-8") * (size // 12 + 64))[:size + j * 97]
            name = f"L{L}_{j}.bin"
            (root / name).write_bytes(raw)
            shards.append({"path": name, "bytes": len(raw), "blake3": _b3(raw)})
        out_layers.append({"layer": int(L), "shards": shards})
    idx = {"name": "demo65", "model": "synthetic-k31-demo", "layers": out_layers}
    p = root / "model.safetensors.index.json"
    p.write_text(json.dumps(idx), encoding="utf-8")
    return p


@pytest.fixture(autouse=True)
def _isolated_storage_cfg(tmp_path, monkeypatch):
    """Impede que a forja leia o storage_paths.json real do usuário."""
    monkeypatch.setenv("AXIA_STORAGE_CONFIG", str(tmp_path / "storage_paths_isolado.json"))
    monkeypatch.setenv("AXIA_HOME", str(tmp_path / "app_iso"))
    monkeypatch.setenv("AXIA_HOT_DIR", str(tmp_path / "hot_iso"))
    monkeypatch.setenv("AXIA_COLD_DIR", str(tmp_path / "cold_iso"))
    monkeypatch.setenv("AXIA_TEMP_DIR", str(tmp_path / "temp_iso"))


# ---------------------------------------------------------------------------
# 1. Plano + CLI
# ---------------------------------------------------------------------------
def test_plan_72gib_split_e_cli(tmp_path, monkeypatch):
    from axia_forge import local_forge_k31 as LF

    monkeypatch.setenv("AXIA_HOT_DIR", str(tmp_path / "nvme"))
    monkeypatch.setenv("AXIA_COLD_DIR", str(tmp_path / "sata"))
    monkeypatch.setenv("AXIA_TEMP_DIR", str(tmp_path / "temp"))
    plan = LF.montar_plano("72gib", "split", "all", hot_dir=str(tmp_path / "nvme"),
                           cold_dir=str(tmp_path / "sata"), temp_dir=str(tmp_path / "temp"),
                           bw_limit_mbps=50.0, schedule="00:00-07:00")
    assert plan["ok"] is True
    assert plan["perfil"]["id"] == "72gib" and plan["perfil"]["total_gib"] == pytest.approx(71.99, abs=0.02)
    for st in ("FETCH", "FORWARD", "ABLATE_KS", "COMPRESS", "APPEND_PAGES", "FSYNC_STATE", "UNLINK_SHARD"):
        assert st in plan["stage_loop"]
    assert "--layers 19-23" in plan["comando_canario_L19_L23"]
    assert "--layers all" in plan["comando_forja_completa_72gib_split"]
    assert "--storage-mode split" in plan["comando_forja_completa_72gib_split"]
    assert "--bw-limit-mbps 50.0" in plan["comando_forja_completa_72gib_split"]
    assert "00:00-07:00" in plan["comando_forja_completa_72gib_split"]
    assert plan["max_temp_gb"] == 48.0 and plan["max_threads"] <= 6 and plan["custo_local_usd"] == 0.0

    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    p = subprocess.run([sys.executable, "-m", "axia_lang", "forge-local-k31", "--plan"],
                       cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=60, env=env)
    assert p.returncode == 0, p.stderr
    out = json.loads(p.stdout)
    assert out["ok"] is True and "--layers 19-23" in out["comando_canario_L19_L23"]

    # sem --source-index e sem --plan: rc=2 com comandos prontos
    p2 = subprocess.run([sys.executable, "-m", "axia_lang", "forge-local-k31"],
                        cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=60, env=env)
    assert p2.returncode == 2
    out2 = json.loads(p2.stdout)
    assert out2["ok"] is False and "canario" in out2["comandos"] and "completo" in out2["comandos"]


# ---------------------------------------------------------------------------
# 2. Forja Split hot/cold, estágios, páginas seladas, Merkle, rANS
# ---------------------------------------------------------------------------
def test_forge_split_hot_cold_estagios_e_manifesto(tmp_path):
    from axia_forge import local_forge_k31 as LF

    idx = _mk_index(tmp_path / "src", layers=(19, 20, 21))
    out = tmp_path / "nvme_out"
    cold = tmp_path / "sata_cold"
    temp = tmp_path / "sata_temp"
    res = LF.forjar_local_k31(idx, out, profile="72gib", storage_mode="split", layers="all",
                              hot_dir=str(tmp_path / "nvme_hot"), cold_dir=str(cold),
                              temp_dir=str(temp), schedule="", resume=True, ablate="on")
    assert res["ok"] is True and res["n_layers"] == 3 and res["layers_done"] == [19, 20, 21]
    hot_path = Path(res["hot_path"]); cold_path = Path(res["cold_path"])
    assert hot_path == out / "demo65.axpkg.hot" and hot_path.exists()
    assert cold_path == cold / "demo65.axpkg.cold" and cold_path.exists()
    assert hot_path.parent != cold_path.parent  # Split físico NVMe Hot x SATA Cold
    assert hot_path.stat().st_size > 0 and cold_path.stat().st_size > 0
    # v0.6.6-turbo: telemetria forge_progress.json + forge.state (retomada de camadas seladas) permanecem no temp
    assert res["temps_final_bytes"] == 0 and not any(p.name not in ("forge_progress.json", "forge.state") for p in temp.iterdir())
    man = res["manifest"]
    assert man["magic"] == "AXPKG65SPLIT" and man["format"] == "axpkg-v6.5"
    assert man["storage_mode"] == "split" and man["profile"] == "72gib"
    assert man["hot"]["path"] == str(hot_path) and man["cold"]["path"] == str(cold_path)
    assert man["hot"]["page_hashes"] and man["cold"]["page_hashes"]
    assert man["cot_summary"]["ok"] is True
    assert man["cot_summary"]["router_flip_pct"] == 0.0
    assert man["cot_summary"]["cosseno_min_protegidos"] >= 0.9995
    assert man["cot_summary"]["ablate_off_max_diff"] == 0.0
    assert man["ablate_patch_bytes"] > 0 and len(man["ablate_patch_sha"]) == 64
    # páginas de 256 KiB seladas + BLAKE3 + Merkle
    assert hot_path.stat().st_size % LF.PAGE_SIZE == 0
    assert cold_path.stat().st_size % LF.PAGE_SIZE == 0
    vh = LF.verificar_paginas(hot_path.read_bytes(), man["hot"]["page_hashes"])
    vc = LF.verificar_paginas(cold_path.read_bytes(), man["cold"]["page_hashes"])
    assert vh["ok"] and vh["total"] == len(man["hot"]["page_hashes"])
    assert vc["ok"] and vc["total"] == len(man["cold"]["page_hashes"])
    assert man["hot"]["merkle"] == LF.merkle_root(man["hot"]["page_hashes"])
    assert man["cold"]["merkle"] == LF.merkle_root(man["cold"]["page_hashes"])
    assert man["merkle_root"] == LF.merkle_root(man["hot"]["page_hashes"] + man["cold"]["page_hashes"])
    # o arquivo termina em páginas seladas: truncar/corromper é detectado
    raw_hot = bytearray(hot_path.read_bytes())
    raw_hot[10] ^= 0xFF
    v_bad = LF.verificar_paginas(bytes(raw_hot), man["hot"]["page_hashes"])
    assert v_bad["ok"] is False and v_bad["invalidas"] == [0]
    # v0.6.6-turbo: forge.state é preservado ao finalizar para --resume reaproveitar camadas seladas
    info = json.loads((temp / "forge.state").read_text(encoding="utf-8")) if (temp / "forge.state").exists() else None
    assert info is not None and info["layers_done"] == [19, 20, 21]
    assert info["fonte_pipeline"] == "sintetico_legado"
    # caminho de saída padrão sem out_dir: hot em hot_dir, cold em cold_dir
    idx2 = _mk_index(tmp_path / "src2", layers=(19,), size=120_000)
    hot2 = tmp_path / "nvme_hot2"; cold2 = tmp_path / "sata_cold2"; temp2 = tmp_path / "sata_temp2"
    res2 = LF.forjar_local_k31(idx2, None, profile="72gib", storage_mode="split", layers="all",
                               hot_dir=str(hot2), cold_dir=str(cold2), temp_dir=str(temp2),
                               schedule="", resume=True, ablate="off")
    assert res2["ok"] is True
    assert Path(res2["hot_path"]).parent == hot2 and Path(res2["cold_path"]).parent == cold2
    assert res2["manifest"]["ablate"] == "off"
    # modo single: arquivo único, sem cold
    idx3 = _mk_index(tmp_path / "src3", layers=(19,), size=90_000)
    res3 = LF.forjar_local_k31(idx3, tmp_path / "single", profile="72gib", storage_mode="single",
                               layers="all", hot_dir=str(tmp_path / "h3"), cold_dir=str(tmp_path / "c3"),
                               temp_dir=str(tmp_path / "t3"), schedule="", resume=True, ablate="off")
    assert res3["ok"] is True and res3["cold_path"] is None
    assert res3["manifest"]["cold"] is None
    assert Path(res3["hot_path"]).name == "demo65.axpkg"
    assert not (tmp_path / "c3" / "demo65.axpkg.cold").exists()


def test_forge_rans_compacta_e_fusao_online_softmax(tmp_path):
    from axia_forge import local_forge_k31 as LF

    # Forward out-of-core: mmap 8 blocos + Online Softmax em micro-lotes de 2048 tokens
    raw = (b"layer-attnres-block" * 9000)[:200_000]
    r = LF.forward_block_attnres_online(tmp_path / "fwd", raw, n_blocks=8, micro_batch=2048)
    assert r["ok"] is True and r["n_blocos_attnres"] == 8
    assert r["micro_batch_tokens"] == 2048 and r["online_softmax"]["micro_lotes"] >= 1
    assert r["expoentes_rans_bytes"] > 0 and r["expoentes_shape"][0] > 0
    assert len(r["attnres_blake3"]) == 64 and len(r["expoentes_blake3"]) == 64
    assert r["rss_streaming_bytes"] <= 64 * 1024 and not (tmp_path / "fwd" / "attnres_8blocks.bin").exists()

    # rANS reduz um payload repetitivo durante COMPRESS
    idx = _mk_index(tmp_path / "src_rans", layers=(19,), size=200_000)
    res = LF.forjar_local_k31(idx, tmp_path / "out_rans", profile="72gib", storage_mode="split",
                              layers="all", hot_dir=str(tmp_path / "h_rans"),
                              cold_dir=str(tmp_path / "c_rans"), temp_dir=str(tmp_path / "t_rans"),
                              schedule="", resume=True, ablate="off")
    assert res["ok"] is True
    li = res["manifest"]["layers_info"]
    assert len(li) == 1
    assert li[0]["stages"] == list(LF.STAGES)
    assert li[0]["bytes_compactados"] < li[0]["bytes_entrada"]  # rANS em COMPRESS
    assert all(st in res["manifest"]["stage_loop"] for st in LF.STAGES)


# ---------------------------------------------------------------------------
# 3. Retomada transacional pós-SIGKILL com 0 bits divergentes
# ---------------------------------------------------------------------------
def test_resume_pos_sigkill_zero_bits_divergentes(tmp_path):
    from axia_forge import local_forge_k31 as LF

    idx = _mk_index(tmp_path / "src", layers=(19, 20, 21, 22), size=160_000)
    kw = dict(profile="72gib", storage_mode="split", layers="all", schedule="",
              resume=True, ablate="on")
    # referência sem interrupção
    ref = LF.forjar_local_k31(idx, tmp_path / "ref_out", hot_dir=str(tmp_path / "ref_h"),
                              cold_dir=str(tmp_path / "ref_c"), temp_dir=str(tmp_path / "ref_t"), **kw)
    assert ref["ok"] is True and ref["n_layers"] == 4
    ref_hot = _b3_file(Path(ref["hot_path"])); ref_cold = _b3_file(Path(ref["cold_path"]))

    # execução interrompida com SIGKILL (TerminateProcess) após >=1 camada persistida
    live_h = tmp_path / "live_h"; live_c = tmp_path / "live_c"; live_t = tmp_path / "live_t"; live_out = tmp_path / "live_out"
    script = (
        "import sys; sys.path.insert(0, r'%s');"
        "from axia_forge import local_forge_k31 as LF;"
        "r = LF.forjar_local_k31(r'%s', r'%s', profile='72gib', storage_mode='split', layers='all',"
        " hot_dir=r'%s', cold_dir=r'%s', temp_dir=r'%s', schedule='', resume=True, ablate='on');"
        "print(r.get('ok'))" % (REPO_ROOT, idx, live_out, live_h, live_c, live_t)
    )
    env = dict(os.environ)
    env["AXIA_FORGE_TEST_SLEEP_MS"] = "350"
    env["AXIA_STORAGE_CONFIG"] = str(tmp_path / "storage_paths_isolado.json")
    proc = subprocess.Popen([sys.executable, "-c", script], cwd=str(REPO_ROOT), env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    state_path = live_t / "forge.state"
    parcial = None
    deadline = time.time() + 25.0
    try:
        while time.time() < deadline:
            if proc.poll() is not None:
                break
            if state_path.exists():
                try:
                    d = json.loads(state_path.read_text(encoding="utf-8"))
                    if len(d.get("layers_done", [])) >= 1 and len(d.get("layers_done", [])) < 4:
                        parcial = d
                        proc.kill()  # SIGKILL/TerminateProcess abrupto
                        break
                except Exception:
                    pass
            time.sleep(0.01)
        proc.wait(timeout=15)
    finally:
        if proc.poll() is None:
            proc.kill(); proc.wait(timeout=10)
    assert parcial is not None, f"não capturou estado parcial (rc={proc.returncode})"
    assert len(parcial["layers_done"]) >= 1 and len(parcial["layers_done"]) < 4
    # forge.state íntegro (BLAKE3) após o kill
    st = LF.ForgeState(live_t)
    carregado = st.carregar(validar=True)
    assert carregado["layers_done"] == parcial["layers_done"]

    # retomada: trunca saídas ao último estado consistente e completa sem divergência
    res = LF.forjar_local_k31(idx, live_out, hot_dir=str(live_h), cold_dir=str(live_c),
                              temp_dir=str(live_t), **kw)
    assert res["ok"] is True and res["layers_done"] == [19, 20, 21, 22] and res["n_layers"] == 4
    assert _b3_file(Path(res["hot_path"])) == ref_hot
    assert _b3_file(Path(res["cold_path"])) == ref_cold
    assert res["merkle_root"] == ref["merkle_root"]
    assert res["temps_final_bytes"] == 0

    # estado adulterado é rejeitado
    st2 = LF.ForgeState(tmp_path / "corrupt")
    st2.salvar({"layers_done": [19], "hot_bytes": 10})
    d = json.loads(st2.path.read_text(encoding="utf-8")); d["hot_bytes"] = 999
    st2.path.write_text(json.dumps(d), encoding="utf-8")
    with pytest.raises(ValueError, match="BLAKE3"):
        st2.carregar()


def test_schedule_janela_horaria():
    from axia_forge import local_forge_k31 as LF

    assert LF.within_schedule("", datetime(2026, 1, 1, 12, 0)) is True
    assert LF.within_schedule("00:00-07:00", datetime(2026, 1, 1, 3, 15)) is True
    assert LF.within_schedule("00:00-07:00", datetime(2026, 1, 1, 12, 0)) is False
    assert LF.within_schedule("22:00-06:00", datetime(2026, 1, 1, 23, 30)) is True
    assert LF.within_schedule("22:00-06:00", datetime(2026, 1, 1, 5, 59)) is True
    assert LF.within_schedule("22:00-06:00", datetime(2026, 1, 1, 12, 0)) is False
    assert LF.within_schedule("formato-invalido", datetime(2026, 1, 1, 12, 0)) is True


# ---------------------------------------------------------------------------
# 4. AsyncShardFetcher: trava 48 GB, janela 2, token-bucket, HTTP Range, BLAKE3
# ---------------------------------------------------------------------------
class _RangeHandler(BaseHTTPRequestHandler):
    payload = b""
    requests_log = []

    def log_message(self, *a):  # silencia stderr
        pass

    def do_GET(self):
        rng = self.headers.get("Range")
        _RangeHandler.requests_log.append(rng)
        data = _RangeHandler.payload
        if rng and rng.startswith("bytes="):
            ini = int(rng.split("=", 1)[1].split("-", 1)[0])
            part = data[ini:]
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {ini}-{len(data) - 1}/{len(data)}")
            self.send_header("Content-Length", str(len(part)))
            self.end_headers()
            self.wfile.write(part)
        else:
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)


def test_fetcher_orcamento_janela_tokenbucket_http_range_e_blake3(tmp_path):
    from axia_forge import local_forge_k31 as LF

    src = tmp_path / "src"; src.mkdir()
    a = src / "a.bin"; b = src / "b.bin"
    a.write_bytes(b"A" * 3000); b.write_bytes(b"B" * 3000)
    # orçamento para apenas 1 shard: o 2º fica bloqueado até unlink_shard()
    fdir = tmp_path / "f1"
    f = LF.AsyncShardFetcher(fdir, max_temp_bytes=3500, window=2, low_priority=False)
    f.start()
    try:
        sid1 = f.enfileirar({"source": str(a), "bytes": 3000, "blake3": _b3(a.read_bytes()), "name": "a.bin"})
        sid2 = f.enfileirar({"source": str(b), "bytes": 3000, "blake3": _b3(b.read_bytes()), "name": "b.bin"})
        r1 = f.aguardar(sid1, timeout=10)
        assert r1["ok"] is True and r1["bytes"] == 3000 and r1["blake3"] == _b3(a.read_bytes())
        time.sleep(0.35)
        # sem unlink, o segundo não pode caber no orçamento
        assert f.stats["bloqueios_orcamento"] > 0
        assert Path(r1["path"]).exists()
        assert f.unlink_shard(sid1) is True
        r2 = f.aguardar(sid2, timeout=10)
        assert r2["ok"] is True and Path(r2["path"]).exists()
        assert f.stats["janela_max"] <= 2 and f.stats["baixados"] == 2
    finally:
        f.stop(); f.limpar_tudo()

    # BLAKE3 divergente é rejeitado e o .part é removido
    fdir2 = tmp_path / "f2"
    f2 = LF.AsyncShardFetcher(fdir2, low_priority=False); f2.start()
    try:
        sid = f2.enfileirar({"source": str(a), "bytes": 3000, "blake3": "0" * 64, "name": "a_bad.bin"})
        bad = f2.aguardar(sid, timeout=10)
        assert bad["ok"] is False and "BLAKE3 divergente" in bad["erro"]
        assert not (fdir2 / "a_bad.bin.part").exists()
    finally:
        f2.stop(); f2.limpar_tudo()

    # token-bucket limita taxa (0.8 Mbps = 100 kB/s)
    fdir3 = tmp_path / "f3"; big = src / "big.bin"; big.write_bytes(b"Z" * 40000)
    f3 = LF.AsyncShardFetcher(fdir3, bw_limit_mbps=0.8, low_priority=False); f3.start()
    try:
        t0 = time.perf_counter()
        sid = f3.enfileirar({"source": str(big), "bytes": 40000, "blake3": _b3(big.read_bytes()), "name": "big.bin"})
        r = f3.aguardar(sid, timeout=15)
        dt = time.perf_counter() - t0
        assert r["ok"] is True and dt >= 0.25 and f3.stats["bw_limit_mbps"] == 0.8
    finally:
        f3.stop(); f3.limpar_tudo()

    # HTTP Range resume (servidor local em 127.0.0.1, sem internet)
    _RangeHandler.payload = bytes(range(256)) * 40  # 10240 B
    _RangeHandler.requests_log = []
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _RangeHandler)
    th = threading.Thread(target=srv.serve_forever, daemon=True); th.start()
    fdir4 = tmp_path / "f4"; fdir4.mkdir()
    try:
        port = srv.server_address[1]
        dest = fdir4 / "http_data.bin"
        (fdir4 / "http_data.bin.part").write_bytes(_RangeHandler.payload[:4000])
        f4 = LF.AsyncShardFetcher(fdir4, low_priority=False); f4.start()
        try:
            sid = f4.enfileirar({"source": f"http://127.0.0.1:{port}/data.bin",
                                 "bytes": len(_RangeHandler.payload), "name": "http_data.bin",
                                 "blake3": _b3(_RangeHandler.payload), "resume": True})
            r = f4.aguardar(sid, timeout=15)
            assert r["ok"] is True and r["range_resume"] is True
            assert r["blake3"] == _b3(_RangeHandler.payload) and dest.read_bytes() == _RangeHandler.payload
            assert any(str(h).startswith("bytes=4000-") for h in _RangeHandler.requests_log)
            assert f4.stats["range_resumes"] >= 1
        finally:
            f4.stop(); f4.limpar_tudo()
    finally:
        srv.shutdown(); srv.server_close()


# ---------------------------------------------------------------------------
# 5. Runtime .axpkg-v6.5: leitor Hot+Cold, KDA, DSA Top-2048, DuoRate, RSS
# ---------------------------------------------------------------------------
def _mk_small_cartridge(tmp_path):
    from axia_forge import local_forge_k31 as LF

    idx = _mk_index(tmp_path / "rt_src", layers=(19, 20), size=140_000, shards_por_camada=2)
    res = LF.forjar_local_k31(idx, tmp_path / "rt_out", profile="72gib", storage_mode="split",
                              layers="all", hot_dir=str(tmp_path / "rt_hot"),
                              cold_dir=str(tmp_path / "rt_cold"), temp_dir=str(tmp_path / "rt_tmp"),
                              schedule="", resume=True, ablate="off")
    assert res["ok"] is True
    return res


def test_runtime_split_prefetch_kda_zero_on_recycle_dsa_duorate_rss(tmp_path):
    from axia_engine import axpkg_v65_runtime as RT

    res = _mk_small_cartridge(tmp_path)
    rt = RT.AxpkgV65Runtime(res["manifest_path"], tmp_path / "rt_work")
    assert rt.reader.cold_path is not None and rt.reader.cold_path.exists()
    demo = rt.executar_demo_split([b"tokA", b"tokB", b"tokC", b"tokD"])
    assert demo["ok"] is True
    assert demo["prefetch_paralelo"]["ok"] is True and demo["prefetch_paralelo"]["paralelo"] is True
    assert demo["prefetch_paralelo"]["hot"] >= 1 and demo["prefetch_paralelo"]["cold"] >= 1
    assert demo["paginas_blake3_validas_pct"] == 100.0
    k = demo["kda_paging"]
    assert k["ram_bytes"] == RT.KDA_DOUBLE_BUFFER_BYTES == 6 * 1024 * 1024
    assert k["naive_bytes"] == RT.KDA_NAIVE_BYTES == 207 * 1024 * 1024
    assert k["reducao_ram"] == pytest.approx(34.5, abs=0.01)
    assert k["zero_on_recycle_ok"] is True and k["reciclos"] >= 2 and k["double_buffer"] is True
    assert k["lidos_ok"] == 8 and k["corrupcao_ancora_bloqueada"] is True
    d = demo["gated_dsa"]
    assert d["top_k"] == 2048 and d["top_k_max"] == 2048 and d["janela_mib"] == pytest.approx(27.54, abs=0.01)
    assert d["nao_mascarados"] == 64 and d["masked_len"] == 64
    duo = demo["duorate"]
    assert duo["p1_completas"] == ["tier0"] and duo["p2_completas"] == ["tier0", "super", "bases", "tail"]
    assert duo["prefixo_limitado"] is True and duo["progresso_pct"] == 100.0
    assert demo["orcamento_total_mib"] == pytest.approx(179.54, abs=0.01)
    assert demo["orcamento_total_mib"] <= RT.RSS_TARGET_MIB <= RT.RSS_LIMIT_MIB
    assert demo["rss_pico_mb"] <= RT.RSS_LIMIT_MIB
    assert demo["rss_alvo_185mib_ok"] is True

    # reconstruir páginas (Hot+Cold) e detectar corrupção em qualquer volume
    rec = rt.reader.reconstruir_bytes()
    assert rec["ok"] is True and rec["paginas_hot"] >= 1 and rec["paginas_cold"] >= 1
    cold_p = rt.reader.cold_path
    orig = cold_p.read_bytes()
    bad = bytearray(orig); bad[5] ^= 0xAA
    cold_p.write_bytes(bytes(bad))
    try:
        pf = rt.reader.prefetch(cold_pages=[0], paralelo=False)
        assert pf["ok"] is False and rt.reader.stats["blake3_invalidas"] >= 1
        with pytest.raises(ValueError, match="BLAKE3"):
            rt.reader.reconstruir_bytes()
    finally:
        cold_p.write_bytes(orig)


def test_kda_double_buffer_zero_on_recycle_e_ancora(tmp_path):
    from axia_engine import axpkg_v65_runtime as RT

    kda = RT.KDAPagedState(tmp_path / "kda.state", n_states=4, state_bytes=4096)
    assert kda.ram_bytes == 2 * 4096
    r = kda.escrever(1, b"estado-kda-um" * 8, b"anchor-1")
    assert r["ok"] and r["reciclou"] is False and len(r["anchor_blake3"]) == 64
    lido = kda.ler(1, b"anchor-1")
    assert lido["ok"] is True and lido["dados"] == b"estado-kda-um" * 8
    assert lido["lido_no_double_buffer"] is True
    with pytest.raises(RT.KDACorruptionError):
        kda.ler(1, b"anchor-errada")
    # zero-on-recycle: reciclar zera o slot inteiro no arquivo (sem resíduo anterior)
    slot_off = 1 * 4096
    raw_before = (tmp_path / "kda.state").read_bytes()[slot_off:slot_off + 4096]
    assert any(raw_before)
    kda.reciclar(1)
    raw_after = (tmp_path / "kda.state").read_bytes()[slot_off:slot_off + 4096]
    assert raw_after == b"\x00" * 4096
    assert all(b == 0 for b in kda.buffers[0]) and all(b == 0 for b in kda.buffers[1])
    with pytest.raises(RT.KDACorruptionError):
        kda.ler(1, b"anchor-1")  # âncora removida no reciclo
    r2 = kda.escrever(1, b"novo-estado", b"anchor-2")
    assert r2["ok"] and r2["reciclou"] is True and kda.recycles >= 1
    # segunda escrita direta no mesmo slot sem reciclar também zera antes
    r3 = kda.escrever(1, b"x", b"anchor-3")
    assert r3["reciclou"] is True
    assert kda.ler(1, b"anchor-3")["dados"] == b"x"  # sem resíduo de "novo-estado"
    assert kda.ler(1, b"anchor-3")["dados"] != b"novo-estado"
    with pytest.raises(IndexError):
        kda.escrever(99, b"x", b"a")
    with pytest.raises(ValueError):
        kda.escrever(2, b"x", b"")  # token âncora obrigatório
    st = kda.stats()
    assert st["double_buffer"] is True and st["zero_on_recycle_ok"] is True and st["file_backed"] is True
    assert st["ram_mib"] == pytest.approx(0.01, abs=0.01)


def test_dsa_top2048_duorate_prefixo_e_bordas():
    from axia_engine import axpkg_v65_runtime as RT

    dsa = RT.GatedDSATop2048()
    scores = [float(i % 97) for i in range(4096)]
    gates = [1.0 if i % 2 == 0 else 0.1 for i in range(4096)]
    sel = dsa.selecionar(scores, gates)
    assert sel["ok"] and sel["top_k"] == 2048 and len(sel["indices"]) == 2048
    # seleção respeita gate*scores (Top-2048 exato)
    eff = [scores[i] * gates[i] for i in sel["indices"]]
    assert min(eff) >= min(sorted([scores[i] * gates[i] for i in range(4096)], reverse=True)[:2048]) - 1e-9
    masked = dsa.mascarar(scores[:100], gates[:100])
    assert int((masked > -1e8).sum()) == 100  # menos que top_k: todos ficam
    small = dsa.selecionar([5.0, 1.0, 9.0, 3.0])
    assert small["top_k"] == 4 and small["indices"][0] == 2

    blob = RT.DuoRatePrefixReader.construir({"a": b"A" * 50, "b": b"B" * 50, "c": b"C" * 10}, tamanho_prefixo=64)
    assert blob.startswith(RT.DUORATE_MAGIC)
    rd = RT.DuoRatePrefixReader(blob)
    p1 = rd.ler_prefixo(50)
    assert [s["nome"] for s in p1["secoes_completas"]] == ["a"] and p1["n_completas"] == 1
    assert rd.secao("b") == b"B" * 50 and rd.secao("a") == b"A" * 50
    p2 = rd.ler_prefixo(1000)
    assert p2["n_completas"] == 3 and p2["progresso_pct"] == 100.0
    with pytest.raises(ValueError, match="SEC_DUORATE_PREFIX_TOC"):
        RT.DuoRatePrefixReader(b"NAO-E-DUORATE")


# ---------------------------------------------------------------------------
# 6. CLI real ponta a ponta (subprocesso, 1 camada)
# ---------------------------------------------------------------------------
def test_cli_forge_local_k31_execucao_real(tmp_path):
    idx = _mk_index(tmp_path / "src", layers=(19,), size=80_000)
    out = tmp_path / "cli_out"; hot = tmp_path / "cli_hot"; cold = tmp_path / "cli_cold"; temp = tmp_path / "cli_temp"
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["AXIA_STORAGE_CONFIG"] = str(tmp_path / "storage_paths_isolado.json")
    cmd = [sys.executable, "-m", "axia_lang", "forge-local-k31", "--profile", "72gib",
           "--storage-mode", "split", "--source-index", str(idx), "--layers", "19",
           "--out-dir", str(out), "--hot-dir", str(hot), "--cold-dir", str(cold),
           "--temp-dir", str(temp), "--ablate", "on", "--quiet"]
    p = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=120, env=env)
    assert p.returncode == 0, p.stderr + p.stdout
    res = json.loads(p.stdout)
    assert res["ok"] is True and res["layers_done"] == [19] and res["n_layers"] == 1
    assert Path(res["hot_path"]).exists() and Path(res["cold_path"]).exists()
    assert Path(res["manifest_path"]).exists()
    assert res["temps_final_bytes"] == 0
    # retomada via CLI com --resume: nada a refazer, mesmo resultado
    p2 = subprocess.run(cmd + ["--resume"], cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=120, env=env)
    assert p2.returncode == 0, p2.stderr + p2.stdout
    res2 = json.loads(p2.stdout)
    assert res2["ok"] is True and res2["merkle_root"] == res["merkle_root"]
    assert res2["layers_done"] == [19]
