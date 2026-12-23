"""Testes do hotfix v0.6.6-turbo-fetch-ui.

Cobre (tudo isolado em tmp_path, sem internet):
- Multi-Range HTTP paralelo (206 + Content-Range + .part.meta + retomada + BLAKE3);
- pausa imediata `forge.pause_now` durante FETCH (download parcial preservado) e durante
  COMPRESS (camadas seladas + forge.state + BLAKE3 preservados, sem páginas parciais);
- telemetria real de Hot/Cold em MiB/GiB + ETA por bytes + log UTF-8/UTF-16LE;
- monitor editorial (helpers headless, `--smoke-test`, DPI awareness).
"""
from __future__ import annotations

import importlib.util
import json
import struct
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import blake3
import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

MONITOR = REPO_ROOT / "scripts" / "forge_monitor_ui.py"


def _b3(data: bytes) -> str:
    return blake3.blake3(data).hexdigest()


def _load_monitor():
    spec = importlib.util.spec_from_file_location("forge_monitor_ui_turbo", str(MONITOR))
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(autouse=True)
def _iso(tmp_path, monkeypatch):
    monkeypatch.setenv("AXIA_STORAGE_CONFIG", str(tmp_path / "storage_paths.json"))
    monkeypatch.setenv("AXIA_HOME", str(tmp_path / "app"))
    monkeypatch.setenv("AXIA_HOT_DIR", str(tmp_path / "hot"))
    monkeypatch.setenv("AXIA_COLD_DIR", str(tmp_path / "cold"))
    monkeypatch.setenv("AXIA_TEMP_DIR", str(tmp_path / "temp"))
    monkeypatch.setenv("AXIA_VAULT_PATH", str(tmp_path / "vault.dpapi"))
    monkeypatch.setenv("AXIA_FORGE_NO_HF_HUB", "1")
    monkeypatch.delenv("HF_TOKEN", raising=False)
    monkeypatch.delenv("HUGGING_FACE_HUB_TOKEN", raising=False)


# ---------------------------------------------------------------------------
# 1) Multi-Range HTTP paralelo (206 + Content-Range + .part.meta + retomada)
# ---------------------------------------------------------------------------
class _ParallelRangeHandler(BaseHTTPRequestHandler):
    payload = b""
    chunk_bytes = 2048
    fail_ranges: set = set()
    requests_log: list = []
    slow = False
    slow_step = 1024
    slow_delay = 0.01
    started = None

    def log_message(self, *a):
        pass

    def _ranges(self):
        total = len(self.payload)
        out = []
        pos = 0
        while pos < total:
            end = min(total - 1, pos + self.chunk_bytes - 1)
            out.append([pos, end])
            pos = end + 1
        return out

    def do_HEAD(self):
        self.send_response(200)
        self.send_header("Content-Length", str(len(self.payload)))
        self.send_header("Accept-Ranges", "bytes")
        self.end_headers()

    def do_GET(self):
        rng = self.headers.get("Range")
        _ParallelRangeHandler.requests_log.append(rng)
        data = self.payload
        if not rng or not rng.startswith("bytes="):
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            try:
                self.wfile.write(data)
            except Exception:
                pass
            return
        ini_s, fim_s = rng.split("=", 1)[1].split("-", 1)
        ini = int(ini_s)
        fim = int(fim_s) if fim_s else len(data) - 1
        if (ini, fim) in _ParallelRangeHandler.fail_ranges:
            self.send_response(500)
            self.end_headers()
            return
        part = data[ini:fim + 1]
        self.send_response(206)
        self.send_header("Content-Range", f"bytes {ini}-{fim}/{len(data)}")
        self.send_header("Content-Length", str(len(part)))
        self.send_header("Accept-Ranges", "bytes")
        self.end_headers()
        try:
            if _ParallelRangeHandler.slow:
                if _ParallelRangeHandler.started is not None:
                    _ParallelRangeHandler.started.set()
                off = 0
                while off < len(part):
                    step = part[off:off + _ParallelRangeHandler.slow_step]
                    self.wfile.write(step)
                    self.wfile.flush()
                    off += len(step)
                    time.sleep(_ParallelRangeHandler.slow_delay)
            else:
                self.wfile.write(part)
        except Exception:
            pass


def _start_server(handler_cls):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    return srv, th


def test_multirange_paralelo_206_retoma_do_meta_e_valida_blake3(tmp_path):
    from axia_forge import local_forge_k31 as LF

    payload = bytes((i * 37 + 11) % 251 for i in range(10000))
    h = _ParallelRangeHandler
    h.payload = payload
    h.chunk_bytes = 2048  # 5 faixas: 4x2048 + 1808
    h.fail_ranges = set()
    h.requests_log = []
    h.slow = False
    srv, _ = _start_server(h)
    try:
        fdir = tmp_path / "f"; fdir.mkdir()
        name = "shard_multi.bin"
        url = f"http://127.0.0.1:{srv.server_address[1]}/{name}"
        # estado parcial: 2 primeiras faixas completas (4096 B), demais pendentes
        ranges = [[0, 2047], [2048, 4095], [4096, 6143], [6144, 8191], [8192, 9999]]
        with (fdir / (name + ".part")).open("wb") as f:
            f.write(payload[:4096])
            f.truncate(len(payload))
        (fdir / (name + ".part.meta")).write_text(json.dumps({
            "url": url, "source": url, "total": len(payload), "chunk_bytes": 2048,
            "ranges": ranges, "completed": [True, True, False, False, False], "legacy_prefix": 0,
        }), encoding="utf-8")
        f = LF.AsyncShardFetcher(fdir, low_priority=False, range_workers=3, range_max_workers=3,
                                 auto_escalate=False, range_chunk_bytes=2048,
                                 range_buffer_bytes=1024)
        f.start()
        try:
            sid = f.enfileirar({"source": url, "bytes": len(payload), "name": name,
                                "blake3": _b3(payload), "resume": True})
            r = f.aguardar(sid, timeout=15)
            assert r["ok"] is True and r["download_mode"] == "multi_range"
            assert r["range_resume"] is True and r["blake3"] == _b3(payload)
            assert (fdir / name).read_bytes() == payload
            assert f.stats["multi_range_used"] == 1
            assert f.stats["range_chunks_resumed"] == 2
            # apenas as 3 faixas pendentes foram baixadas; faixas completas do .meta não voltaram
            gets = [g for g in h.requests_log if g and g != "bytes=0-0"]
            assert sorted(gets) == ["bytes=4096-6143", "bytes=6144-8191", "bytes=8192-9999"]
            assert not (fdir / (name + ".part")).exists()
            assert not (fdir / (name + ".part.meta")).exists()
        finally:
            f.stop(); f.limpar_tudo()
    finally:
        srv.shutdown(); srv.server_close()


# ---------------------------------------------------------------------------
# 2) Pausa imediata durante FETCH: aborta rápido e preserva .part + .part.meta
# ---------------------------------------------------------------------------
def test_pause_now_durante_fetch_aborta_rapido_e_preserva_part_meta(tmp_path):
    from axia_forge import local_forge_k31 as LF

    payload = bytes((i * 13 + 7) % 253 for i in range(65536))
    h = _ParallelRangeHandler
    h.payload = payload
    h.chunk_bytes = 4096  # 16 faixas de 4 KiB
    h.fail_ranges = set()
    h.requests_log = []
    h.slow = True
    h.slow_step = 1024
    h.slow_delay = 0.05  # ~0.2s por faixa de 4 KiB
    h.started = threading.Event()
    srv, _ = _start_server(h)
    try:
        fdir = tmp_path / "f"; fdir.mkdir()
        name = "slow_fetch.bin"
        url = f"http://127.0.0.1:{srv.server_address[1]}/{name}"
        f = LF.AsyncShardFetcher(fdir, low_priority=False, range_workers=2, range_max_workers=2,
                                 auto_escalate=False, range_chunk_bytes=4096,
                                 range_buffer_bytes=1024)
        f.start()
        try:
            sid = f.enfileirar({"source": url, "bytes": len(payload), "name": name,
                                "blake3": _b3(payload), "resume": True})
            assert h.started.wait(10.0), "servidor não recebeu GET Range"
            time.sleep(0.55)  # deixa algumas faixas de 4 KiB completarem (retomada real)
            t_pause = time.perf_counter()
            (fdir / "forge.pause_now").write_text("pausar agora", encoding="utf-8")
            r = f.aguardar(sid, timeout=15)
            dt = time.perf_counter() - t_pause
            assert r["ok"] is False and r["paused"] is True
            assert dt < 2.0, f"pausa imediata demorou {dt:.2f}s"
            assert (fdir / (name + ".part")).exists()
            assert (fdir / (name + ".part.meta")).exists()
            assert not (fdir / name).exists()
            meta = json.loads((fdir / (name + ".part.meta")).read_text(encoding="utf-8"))
            assert meta["total"] == len(payload) and len(meta["completed"]) == 16
            assert any(meta["completed"]), "nenhuma faixa completou antes da pausa"
            assert f.stats["pause_now"] == 1
        finally:
            f.stop()
        # retomada: remove forge.pause_now e conclui reaproveitando o .part/.part.meta
        (fdir / "forge.pause_now").unlink()
        h.slow = False
        h.requests_log = []
        f2 = LF.AsyncShardFetcher(fdir, low_priority=False, range_workers=4, range_max_workers=4,
                                  auto_escalate=False, range_chunk_bytes=4096,
                                  range_buffer_bytes=1024)
        f2.start()
        try:
            sid2 = f2.enfileirar({"source": url, "bytes": len(payload), "name": name,
                                  "blake3": _b3(payload), "resume": True})
            r2 = f2.aguardar(sid2, timeout=15)
            assert r2["ok"] is True and r2["blake3"] == _b3(payload)
            assert (fdir / name).read_bytes() == payload
            assert r2["range_resume"] is True and f2.stats["range_chunks_resumed"] >= 1
        finally:
            f2.stop(); f2.limpar_tudo()
    finally:
        srv.shutdown(); srv.server_close()


# ---------------------------------------------------------------------------
# 3) Pausa imediata durante COMPRESS no caminho real safetensors (--resume)
# ---------------------------------------------------------------------------
def _mk_safetensors(path: Path, tensors: dict, dtype: str = "BF16") -> Path:
    header = {"__metadata__": {"format": "pt"}}
    blobs = []
    off = 0
    for name, val in tensors.items():
        dt = dtype
        arr = val
        if isinstance(val, tuple) and len(val) == 2 and isinstance(val[1], str):
            arr, dt = val
        a = np.asarray(arr)
        if dt == "U8":
            raw = np.ascontiguousarray(a, dtype=np.uint8).tobytes()
            dt = "U8"
        elif dt == "BF16":
            u = np.ascontiguousarray(a, dtype="<f4").view("<u4")
            raw = (((u + np.uint32(0x8000)) >> np.uint32(16)).astype("<u2")).tobytes()
            dt = "BF16"
        else:
            raw = np.ascontiguousarray(a, dtype="<f4").tobytes()
            dt = "F32"
        header[name] = {"dtype": dt, "shape": list(a.shape), "data_offsets": [off, off + len(raw)]}
        blobs.append(raw)
        off += len(raw)
    hb = json.dumps(header, separators=(",", ":")).encode("utf-8")
    path.write_bytes(struct.pack("<Q", len(hb)) + hb + b"".join(blobs))
    return path


def _mk_hf_index(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(123)
    l0 = _mk_safetensors(root / "model-00001-of-00002.safetensors", {
        "model.layers.0.self_attn.q_proj.weight": rng.normal(0, 0.2, (6, 12)).astype(np.float32),
        "model.layers.0.self_attn.k_proj.weight": rng.normal(0, 0.2, (6, 12)).astype(np.float32),
    })
    l1 = _mk_safetensors(root / "model-00002-of-00002.safetensors", {
        "model.layers.1.self_attn.q_proj.weight": rng.normal(0, 0.2, (6, 12)).astype(np.float32),
        "model.layers.1.mlp.experts.0.w1.weight_packed": (rng.integers(0, 256, (8, 16), dtype=np.uint8), "U8"),
        "model.layers.1.mlp.experts.0.w1.weight_scale": (np.full((8, 1), 124, dtype=np.uint8), "U8"),
        "model.layers.1.mlp.experts.1.w1.weight_packed": (rng.integers(0, 256, (8, 16), dtype=np.uint8), "U8"),
        "model.layers.1.mlp.experts.1.w1.weight_scale": (np.full((8, 1), 124, dtype=np.uint8), "U8"),
        "model.layers.1.input_layernorm.weight": rng.normal(0, 1.0, (12,)).astype(np.float32),
    })
    weight_map = {
        "model.layers.0.self_attn.q_proj.weight": l0.name,
        "model.layers.0.self_attn.k_proj.weight": l0.name,
        "model.layers.1.self_attn.q_proj.weight": l1.name,
        "model.layers.1.mlp.experts.0.w1.weight_packed": l1.name,
        "model.layers.1.mlp.experts.0.w1.weight_scale": l1.name,
        "model.layers.1.mlp.experts.1.w1.weight_packed": l1.name,
        "model.layers.1.mlp.experts.1.w1.weight_scale": l1.name,
        "model.layers.1.input_layernorm.weight": l1.name,
    }
    ip = root / "model.safetensors.index.json"
    ip.write_text(json.dumps({"metadata": {"total_size": 0}, "weight_map": weight_map}), encoding="utf-8")
    return ip


def test_pause_now_durante_compress_preserva_camadas_seladas_e_retoma_sem_rebaixar(tmp_path, monkeypatch):
    from axia_forge import local_forge_k31 as LF
    from axia_forge import sc_slbf_delta as SC

    idx = _mk_hf_index(tmp_path / "hf_src")
    kw = dict(profile="72gib", storage_mode="split", hot_dir=str(tmp_path / "hot"),
              cold_dir=str(tmp_path / "cold"), temp_dir=str(tmp_path / "tmp"),
              schedule="", ablate="off", resume=True, progress_enabled=True)
    # 1) sela a camada 0
    r0 = LF.forjar_local_k31(idx, tmp_path / "out", layers="0", model="demo/turbo", **kw)
    assert r0["ok"] is True and r0["layers_done"] == [0]
    temp = tmp_path / "tmp"
    hot_path = Path(r0["hot_path"]); cold_path = Path(r0["cold_path"])
    size_l0 = (hot_path.stat().st_size, cold_path.stat().st_size)

    # 2) camada 1: ao iniciar COMPRESS dos especialistas MoE, cria forge.pause_now e lê o 1º expert
    orig = SC.SCSLBFDelta.comprimir_streaming_moe
    chamadas = {"n": 0}

    def _wrap(self, expert_ids, read_expert, read_raw_section, shape, **kwargs2):
        chamadas["n"] += 1
        (temp / "forge.pause_now").write_text("pausar no meio da compressão", encoding="utf-8")
        read_expert(sorted(int(i) for i in expert_ids)[0])  # _read_group detecta forge.pause_now
        return orig(self, expert_ids, read_expert, read_raw_section, shape, **kwargs2)

    monkeypatch.setattr(SC.SCSLBFDelta, "comprimir_streaming_moe", _wrap)
    r1 = LF.forjar_local_k31(idx, tmp_path / "out", layers="0..1", model="demo/turbo", **kw)
    assert chamadas["n"] == 1
    assert r1["ok"] is True and r1["paused"] is True and r1["pause_now"] is True
    assert r1["layers_done"] == [0]
    # nenhuma página nova foi acrescentada à camada atual; L0 continua íntegra (BLAKE3)
    assert (hot_path.stat().st_size, cold_path.stat().st_size) == size_l0
    st = LF.ForgeState(temp).carregar()
    assert st is not None and st["layers_done"] == [0]
    assert LF.verificar_paginas(hot_path.read_bytes(), st["hot_page_hashes"])["ok"] is True
    assert LF.verificar_paginas(cold_path.read_bytes(), st["cold_page_hashes"])["ok"] is True
    # sem spool/attnres parciais; shard da L1 preservado para retomada sem re-download
    assert not (temp / "spool_L1.bin").exists()
    assert not (temp / "attnres_8blocks_real.bin").exists()
    assert (temp / "model-00002-of-00002.safetensors").exists()
    assert not (temp / "model-00002-of-00002.safetensors.part").exists()
    prog = json.loads((temp / "forge_progress.json").read_text(encoding="utf-8"))
    assert prog["status"] == "PAUSED" and "Pausado pelo usuário" in prog["stage_detail"]
    assert prog["overall_pct"] == 50.0

    # 3) retomada: remove flag, reusa shard já baixado e conclui L1 com BLAKE3 válido
    monkeypatch.setattr(SC.SCSLBFDelta, "comprimir_streaming_moe", orig)
    (temp / "forge.pause_now").unlink()
    r2 = LF.forjar_local_k31(idx, tmp_path / "out", layers="0..1", model="demo/turbo", **kw)
    assert r2["ok"] is True and r2["paused"] is False and r2["layers_done"] == [0, 1]
    assert r2["resume_info"]["corrupt"] is False and r2["resume_info"]["paginas_validadas"] > 0
    man = r2["manifest"]
    assert man["layers"] == [0, 1]
    assert LF.verificar_paginas(hot_path.read_bytes(), man["hot"]["page_hashes"])["ok"] is True
    assert LF.verificar_paginas(cold_path.read_bytes(), man["cold"]["page_hashes"])["ok"] is True
    assert man["hot"]["merkle"] == LF.merkle_root(man["hot"]["page_hashes"])
    assert man["merkle_root"] == LF.merkle_root(man["hot"]["page_hashes"] + man["cold"]["page_hashes"])
    st2 = LF.ForgeState(temp).carregar()
    assert st2 is not None and st2["layers_done"] == [0, 1]
    assert st2["fetcher"].get("reused_existing", 0) >= 1  # shard L1 não foi rebaixado
    assert not (temp / "model-00002-of-00002.safetensors").exists()  # limpo no UNLINK_SHARD
    assert not (temp / "spool_L1.bin").exists()


# ---------------------------------------------------------------------------
# 4) Pausa imediata durante FETCH no loop da forja (legado explícito, L19 selada)
# ---------------------------------------------------------------------------
def test_pause_now_durante_fetch_na_forja_preserva_camada_selada_e_retoma(tmp_path):
    from axia_forge import local_forge_k31 as LF

    payload = bytes((i * 29 + 3) % 251 for i in range(49152))
    h = _ParallelRangeHandler
    h.payload = payload
    h.chunk_bytes = 16384
    h.fail_ranges = set()
    h.requests_log = []
    h.slow = True
    h.slow_step = 1024
    h.slow_delay = 0.05  # ~0.8s por faixa
    h.started = threading.Event()
    srv, _ = _start_server(h)
    try:
        src = tmp_path / "src"; src.mkdir()
        raw0 = (b"layer-19-" * 3000)[:40_000]
        (src / "L19.bin").write_bytes(raw0)
        url = f"http://127.0.0.1:{srv.server_address[1]}/slow_L20.bin"
        out = []
        out.append({"layer": 19, "shards": [{"path": "L19.bin", "bytes": len(raw0), "blake3": _b3(raw0)}]})
        out.append({"layer": 20, "shards": [{"source": url, "bytes": len(payload), "blake3": _b3(payload)}]})
        ip = src / "model.safetensors.index.json"
        ip.write_text(json.dumps({"name": "turbo_fetch_pause", "model": "synthetic-explicit", "layers": out}),
                      encoding="utf-8")
        temp = tmp_path / "tmp"; temp.mkdir(parents=True, exist_ok=True)
        kw = dict(profile="72gib", storage_mode="split", hot_dir=str(tmp_path / "hot"),
                  cold_dir=str(tmp_path / "cold"), temp_dir=str(temp), schedule="", ablate="off",
                  resume=True, progress_enabled=True)
        box = {}

        def _run():
            box["r"] = LF.forjar_local_k31(ip, tmp_path / "out", layers="all", **kw)

        th = threading.Thread(target=_run, daemon=True)
        th.start()
        assert h.started.wait(15.0), "forja não iniciou o FETCH HTTP da L20"
        time.sleep(0.15)
        t_pause = time.perf_counter()
        (temp / "forge.pause_now").write_text("pausar agora", encoding="utf-8")
        th.join(timeout=20.0)
        dt = time.perf_counter() - t_pause
        assert not th.is_alive(), "forja não encerrou após forge.pause_now"
        r1 = box["r"]
        assert r1["ok"] is True and r1["paused"] is True and r1["pause_now"] is True
        assert r1["layers_done"] == [19]
        assert dt < 3.0, f"pausa durante FETCH demorou {dt:.2f}s"
        st = LF.ForgeState(temp).carregar()
        assert st is not None and st["layers_done"] == [19]
        assert LF.verificar_paginas(Path(r1["hot_path"]).read_bytes(), st["hot_page_hashes"])["ok"] is True
        assert (temp / "slow_L20.bin.part").exists() and (temp / "slow_L20.bin.part.meta").exists()
        prog = json.loads((temp / "forge_progress.json").read_text(encoding="utf-8"))
        assert prog["status"] == "PAUSED" and "Pausado pelo usuário" in prog["stage_detail"]

        # retomada: completa L20 reaproveitando o .part/.part.meta
        (temp / "forge.pause_now").unlink()
        h.slow = False
        r2 = LF.forjar_local_k31(ip, tmp_path / "out", layers="all", **kw)
        assert r2["ok"] is True and r2["paused"] is False and r2["layers_done"] == [19, 20]
        assert r2["resume_info"]["corrupt"] is False
        man = r2["manifest"]
        assert LF.verificar_paginas(Path(r2["hot_path"]).read_bytes(), man["hot"]["page_hashes"])["ok"] is True
        assert not (temp / "slow_L20.bin.part").exists()
    finally:
        srv.shutdown(); srv.server_close()


# ---------------------------------------------------------------------------
# 5) Hot/Cold reais (MiB/GiB), ETA por bytes e telemetria
# ---------------------------------------------------------------------------
def test_hot_cold_reais_em_mib_e_gib_e_reporter(tmp_path):
    from axia_forge import local_forge_k31 as LF

    hot = tmp_path / "hot"; cold = tmp_path / "cold"
    (hot / "sub").mkdir(parents=True); cold.mkdir()
    (hot / "Kimi.axpkg.hot").write_bytes(b"h" * 175_636_480)   # 167.50 MiB
    (hot / "sub" / "outro.axpkg.hot").write_bytes(b"x" * 100)
    (cold / "Kimi.axpkg.cold").write_bytes(b"c" * 786_432)     # 0.75 MiB
    (hot / "ignorar.bin").write_bytes(b"z" * 1_000_000)        # não conta
    assert LF._somar_cartuchos(hot, ".axpkg.hot") == 175_636_580
    assert LF._somar_cartuchos(cold, ".axpkg.cold") == 786_432
    rep = LF.ProgressReporter(tmp_path / "tmp", model="Kimi", profile="72gib", storage_mode="split",
                              hot_dir=hot, cold_dir=cold, total_layers=4, layers_done=1,
                              temp_cap_gb=48.0, min_write_interval_s=0.0)
    snap = rep.snapshot()
    assert snap["hot_bytes"] == 175_636_580 and snap["cold_bytes"] == 786_432
    assert snap["hot_gib"] == pytest.approx(175_636_580 / (1024 ** 3), abs=1e-4)
    assert snap["cold_gib"] == pytest.approx(786_432 / (1024 ** 3), abs=1e-4)

    # formatação binária editorial do monitor
    mod = _load_monitor()
    assert mod.formatar_bytes_binario(786_432) == "768,0 KiB"
    assert mod.formatar_bytes_binario(176_422_912) == "168,2 MiB"
    assert mod.formatar_bytes_binario(int(1.5 * 1024 ** 3)) == "1,50 GiB"
    assert mod.formatar_bytes_binario(int(2.25 * 1024 ** 4)) == "2,25 TiB"
    # 168,2 MiB é exatamente o total Hot+Cold após a L0 (175.636.480 + 786.432 B)
    cont = mod.contar_cartuchos(hot, cold)
    assert cont["hot_bytes"] == 175_636_580 and cont["cold_bytes"] == 786_432
    assert cont["total_bytes"] == 176_423_012


def test_eta_por_bytes_camada_e_monitor(tmp_path):
    from axia_forge import local_forge_k31 as LF

    # ETA = (restante do shard / velocidade) + proporcional das camadas futuras
    assert LF.calcular_eta_por_bytes(10_000_000, 2.0, 2, 5_000_000) == 10.0
    assert LF.calcular_eta_por_bytes(5_000_000, 0.0, 1, 5_000_000) is None
    assert LF.calcular_eta_por_bytes(16_990_911_504, 70.0, 0, 0) == pytest.approx(242.7, abs=0.2)

    rep = LF.ProgressReporter(tmp_path / "t", model="Kimi", profile="72gib", storage_mode="split",
                              hot_dir=tmp_path / "h", cold_dir=tmp_path / "c", total_layers=4,
                              layers_done=1, temp_cap_gb=48.0, min_write_interval_s=0.0,
                              avg_layer_source_bytes=1_000_000)
    rep.begin_layer(2)
    rep.register_shard("s1", 1_000_000, 1, 1)
    time.sleep(0.12)
    rep.update_fetch("s1", 500_000, 500_000, 1_000_000, done_shards=0, shard_total=1)
    speed = rep.download_speed_mb_s
    assert speed > 0.5
    # restante do shard (500 kB) + 2 camadas futuras x 1 MB (média) = 2,5 MB
    esperado = 2_500_000.0 / (speed * 1_000_000.0)
    assert rep.eta_s == pytest.approx(esperado, rel=0.15)
    d = rep.snapshot()
    assert d["eta_s"] is not None and d["download_speed_mb_s"] == round(speed, 3)
    assert d["overall_pct"] < 50.0

    mod = _load_monitor()
    assert mod.formatar_eta_humano(5400) == "~1h 30m"
    assert mod.formatar_eta_humano(90061) == "~1d 1h"
    assert mod.formatar_eta_humano(42) == "~42s"
    assert mod.formatar_eta_humano(None) == "--"
    assert mod.formatar_eta_humano(0) == "0s"


# ---------------------------------------------------------------------------
# 6) Console UTF-8 / UTF-16LE + --log-file UTF-8 + textos humanos do monitor
# ---------------------------------------------------------------------------
def test_ritmo_da_etapa_e_eta_em_compress_e_texto_monitor(tmp_path):
    from axia_forge import local_forge_k31 as LF

    rep = LF.ProgressReporter(tmp_path / "t", model="Kimi", profile="72gib", storage_mode="split",
                              hot_dir=tmp_path / "h", cold_dir=tmp_path / "c", total_layers=3,
                              layers_done=0, temp_cap_gb=48.0, min_write_interval_s=0.0,
                              avg_layer_source_bytes=10_000_000)
    rep.begin_layer(0)
    rep.start_stage("FETCH", "preparando", 0)
    rep.register_shard("s", 10_000_000, 1, 1)
    rep.update_fetch("s", 5_000_000, 10_000_000, 10_000_000, done_shards=1, shard_total=1)
    assert rep.stage_speed_mb_s is not None and rep.stage_speed_mb_s > 0
    rep.start_stage("COMPRESS", "SC-SLBF", expert_total=100)
    assert rep.stage_speed_mb_s is None and rep.download_speed_mb_s == 0.0
    time.sleep(0.4)
    rep.update_stage("COMPRESS", 50.0, "meio", expert_current=50, expert_total=100)
    snap = rep.snapshot()
    assert snap["download_speed_mb_s"] == 0.0
    assert snap["stage_speed_mb_s"] is not None and snap["stage_speed_mb_s"] > 0.0
    assert snap["eta_s"] is not None and snap["eta_s"] > 0.0
    # o cartão do monitor mostra o ritmo da etapa (nunca "0,0 MB/s" durante COMPRESS) e ETA
    mod = _load_monitor()
    assert mod.texto_velocidade_etapa({"current_stage": "FETCH", "download_speed_mb_s": 72.5}) == "72,5 MB/s · 580 Mbps"
    assert mod.texto_velocidade_etapa({"current_stage": "COMPRESS", "stage_speed_mb_s": 42.34,
                                       "download_speed_mb_s": 0.0}) == "Etapa 42,3 MB/s"
    assert mod.texto_velocidade_etapa({"current_stage": "COMPRESS", "stage_speed_mb_s": None}) == "Etapa em andamento"
    assert mod.texto_velocidade_etapa({"current_stage": "COMPLETED"}) == "—"
    card = tempfile_card = None
    import argparse
    args = argparse.Namespace(temp_dir=str(tmp_path), hot_dir=str(tmp_path / "h"), cold_dir=str(tmp_path / "c"),
                              log_file=None, resume_script=None, interval_ms=1000)
    # smoke headless com etapa COMPRESS (sem download): usa stage_speed_mb_s e eta_s
    prog = {"status": "RUNNING", "pid": 999999, "model": "Kimi", "profile": "72gib", "storage_mode": "split",
            "overall_pct": 33.3, "layers_done": 0, "total_layers": 3, "current_layer": 0,
            "current_stage": "COMPRESS", "stage_detail": "Camada 0/3 · SC-SLBF Passagem 2",
            "sub_pct": 50.0, "download_speed_mb_s": 0.0, "stage_speed_mb_s": 42.34,
            "shard_current": 0, "shard_total": 1, "expert_current": 50, "expert_total": 100,
            "ram_rss_gib": 1.0, "ram_peak_gib": 4.6, "temp_ssd_gb": 17.0, "temp_cap_gb": 48.0,
            "hot_bytes": 0, "cold_bytes": 0, "elapsed_s": 575, "eta_s": 300.0, "last_error": ""}
    (tmp_path / "forge_progress.json").write_text(json.dumps(prog), encoding="utf-8")
    import contextlib, io
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = mod.smoke_test(str(tmp_path))
    out = json.loads(buf.getvalue())
    assert rc == 0 and out["velocidade"] == "Etapa 42,3 MB/s" and out["eta_humana"] == "~5m"


def test_console_utf8_utf16le_e_log_file_utf8(tmp_path):
    from axia_forge import local_forge_k31 as LF

    mod = _load_monitor()
    linhas = ["[forge-real] Camada 0 concluída · 168,2 MiB · BLAKE3 OK", "Ação: pausa imediata — usuário"]
    # UTF-8 com acentos
    p8 = tmp_path / "log_utf8.log"
    p8.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    assert mod.ler_ultimas_linhas(p8, 10) == linhas
    # UTF-16LE com BOM (PowerShell 5.1)
    p16 = tmp_path / "log_utf16.log"
    p16.write_bytes(b"\xff\xfe" + ("\r\n".join(linhas) + "\r\n").encode("utf-16-le"))
    got16 = mod.ler_ultimas_linhas(p16, 10)
    assert got16 == linhas and not any("\x00" in x or "\ufffd" in x for x in got16)
    # UTF-16LE sem BOM (detecção por densidade de NUL)
    p16n = tmp_path / "log_utf16_nobom.log"
    p16n.write_bytes(("\n".join(linhas) + "\n").encode("utf-16-le"))
    got16n = mod.ler_ultimas_linhas(p16n, 10)
    assert got16n == linhas and not any("\x00" in x for x in got16n)
    # UTF-8 com BOM
    p8b = tmp_path / "log_utf8_bom.log"
    p8b.write_bytes(b"\xef\xbb\xbf" + ("\n".join(linhas) + "\n").encode("utf-8"))
    assert mod.ler_ultimas_linhas(p8b, 10) == linhas

    # --log-file sempre UTF-8 append (mesmo com console cp1252)
    logf = tmp_path / "forge.log"
    with LF._TeeLog(str(logf)):
        print("linha 1 · acentuação çãé → OK")
        sys.stderr.write("erro simulado — âmbar\n")
    raw = logf.read_bytes()
    assert b"\x00" not in raw
    txt = raw.decode("utf-8")
    assert "linha 1 · acentuação çãé → OK" in txt and "erro simulado — âmbar" in txt
    with LF._TeeLog(str(logf)):
        print("linha 2")
    assert "linha 1" in logf.read_text(encoding="utf-8") and "linha 2" in logf.read_text(encoding="utf-8")

    # textos humanos das etapas
    assert mod.titulo_etapa_humano("FETCH") == "Baixando arquivo da camada"
    assert mod.titulo_etapa_humano("COMPRESS") == "Comprimindo camada para formato Axia"
    assert mod.titulo_etapa_humano("APPEND_PAGES") == "Salvando e selando no SSD"
    assert mod.titulo_etapa_humano("FSYNC_STATE") == "Confirmando gravação no SSD"
    assert mod.titulo_etapa_humano("PAUSED") == "Forja pausada"
    assert "camada" in mod.titulo_etapa_humano("QUALQUER")


# ---------------------------------------------------------------------------
# 7) Monitor editorial: smoke-test headless com Hot/Cold reais + DPI awareness
# ---------------------------------------------------------------------------
def test_monitor_editorial_smoke_headless_dpi_e_hot_cold_reais(tmp_path, capsys):
    mod = _load_monitor()
    hot = tmp_path / "hot"; cold = tmp_path / "cold"
    hot.mkdir(); cold.mkdir()
    (hot / "Kimi.axpkg.hot").write_bytes(b"h" * (2 * 1024 * 1024))
    (cold / "Kimi.axpkg.cold").write_bytes(b"c" * (1024 * 1024))
    prog = {
        "status": "RUNNING", "pid": 999999, "model": "OBLITERATUS/Kimi-K3.1-Pro-OBLITERATED",
        "profile": "72gib", "storage_mode": "split", "overall_pct": 52.57, "layers_done": 1,
        "total_layers": 2, "current_layer": 1, "current_stage": "FETCH",
        "stage_detail": "Camada 1/2 · Baixando shard 1/1 (1200.00 / 16990.91 MB · 72.50 MB/s)",
        "sub_pct": 7.06, "download_speed_mb_s": 72.5, "shard_current": 1, "shard_total": 1,
        "expert_current": 0, "expert_total": 0, "ram_rss_gib": 0.52, "ram_peak_gib": 5.93,
        "temp_ssd_gb": 2.31, "temp_cap_gb": 48.0, "elapsed_s": 3725, "eta_s": 222.0,
        "hot_bytes": 111, "cold_bytes": 222, "last_error": "",
    }
    (tmp_path / "forge_progress.json").write_text(json.dumps(prog), encoding="utf-8")
    rc = mod.smoke_test(str(tmp_path), hot_dir=str(hot), cold_dir=str(cold))
    out = json.loads(capsys.readouterr().out)
    assert rc == 0 and out["ok"] is True and out["smoke_test"] is True
    assert out["status"] == "RUNNING" and out["overall_pct"] == 52.57
    assert out["etapa_humana"] == "Baixando arquivo da camada"
    assert out["hot_formatado"] == "2,0 MiB" and out["cold_formatado"] == "1,0 MiB"
    assert out["total_pronto_formatado"] == "3,0 MiB"
    assert out["eta_humana"] == "~3m 42s"
    # sem hot/cold_dir usa fallback da telemetria (bytes -> MiB)
    prog["hot_bytes"] = 176_422_912; prog["cold_bytes"] = 0
    (tmp_path / "forge_progress.json").write_text(json.dumps(prog), encoding="utf-8")
    rc2 = mod.smoke_test(str(tmp_path))
    out2 = json.loads(capsys.readouterr().out)
    assert rc2 == 0 and out2["hot_formatado"] == "168,2 MiB" and out2["cold_formatado"] == "0 B"
    # CLI --smoke-test continua funcionando sem abrir tkinter
    import subprocess
    p = subprocess.run([sys.executable, str(MONITOR), "--temp-dir", str(tmp_path),
                        "--hot-dir", str(hot), "--cold-dir", str(cold), "--smoke-test"],
                       cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=30)
    assert p.returncode == 0, p.stderr
    cli_out = json.loads(p.stdout)
    assert cli_out["ok"] is True and cli_out["hot_formatado"] == "2,0 MiB"
    # DPI awareness: chamada idempotente não levanta exceção (Per-Monitor V2 -> fallback user32)
    assert isinstance(mod.ativar_dpi_awareness(), bool)
    # helpers de UI headless (sem instanciar tk.Tk)
    assert mod.texto_em_mb_ou_gib(72.5) == "72,5 MB/s · 580 Mbps"
    assert mod.metricas_cartao_velocidade(72.5, 3725, 222.0)["velocidade"] == "72,5 MB/s · 580 Mbps"
    assert "1h 30m" in mod.metricas_cartao_velocidade(0.0, 10, 5400)["restante"]


def test_monitor_pausa_imediata_helpers_e_forcar_pausa_segura(tmp_path):
    import subprocess
    mod = _load_monitor()
    prog = {"status": "RUNNING", "pid": 123, "overall_pct": 55.0, "hot_bytes": 100,
            "cold_bytes": 0, "stage_detail": "x", "current_stage": "FETCH", "sub_pct": 50.0}
    (tmp_path / "forge_progress.json").write_text(json.dumps(prog), encoding="utf-8")
    flag = mod.pausar_agora_arquivos(tmp_path)
    assert flag.exists() and flag.name == "forge.pause_now"
    assert mod.gravar_status_pausado(tmp_path) is True
    d = json.loads((tmp_path / "forge_progress.json").read_text(encoding="utf-8"))
    assert d["status"] == "PAUSED" and d["current_stage"] == "PAUSED" and d["sub_pct"] == 0.0
    assert "Pausado pelo usuário" in d["stage_detail"]
    assert d["overall_pct"] == 55.0 and d["hot_bytes"] == 100  # preserva o restante da telemetria
    # fallback da UI: encerra árvore de processo real (simula chamada nativa bloqueada) e grava PAUSED
    proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    try:
        assert mod.pid_vivo(proc.pid)
        res = mod.forcar_pausa_segura(tmp_path, pids=[proc.pid])
        proc.wait(timeout=10)
        assert res["ok"] is True and proc.pid in res["terminate"]
        assert not mod.pid_vivo(proc.pid)
        d2 = json.loads((tmp_path / "forge_progress.json").read_text(encoding="utf-8"))
        assert d2["status"] == "PAUSED"
    finally:
        try:
            proc.kill()
        except Exception:
            pass
    # encontrar_pids_forja não retorna processos aleatórios
    assert isinstance(mod.encontrar_pids_forja(tmp_path), list)
    # limpar_tudo(keep_telemetry=True) preserva scripts/status operacionais e estado
    from axia_forge import local_forge_k31 as LF
    d = tmp_path / "fclean"; d.mkdir()
    (d / "run_forge_kimi_obliterated.ps1").write_text("Write-Host ok\n", encoding="utf-8")
    (d / "status_kimi_obliterated.json").write_text("{}", encoding="utf-8")
    (d / "forge.state").write_text("{}", encoding="utf-8")
    (d / "forge_progress.json").write_text("{}", encoding="utf-8")
    (d / "shard.safetensors.part").write_bytes(b"x" * 10)
    (d / ".cache" / "huggingface").mkdir(parents=True)
    f = LF.AsyncShardFetcher(d, low_priority=False)
    f.limpar_tudo(keep_telemetry=True)
    restantes = sorted(x.name for x in d.iterdir())
    assert restantes == ["forge.state", "forge_progress.json", "run_forge_kimi_obliterated.ps1",
                         "status_kimi_obliterated.json"]
