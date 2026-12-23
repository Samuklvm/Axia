"""Testes rápidos do Bloco 1 v0.6.6 — forja real streaming (HF safetensors),
SC-SLBF 2-passagens, Tier-0 vetorizado, páginas <II>, resume BLAKE3, fetcher 200/206,
manifesto relocável e telemetria atômica."""
from __future__ import annotations

import json
import os
import struct
import sys
from pathlib import Path

import blake3
import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _b3(data: bytes) -> str:
    return blake3.blake3(data).hexdigest()


def _mk_safetensors(path: Path, tensors: dict, dtype: str = "BF16") -> Path:
    """Cria um .safetensors mínimo real (BF16/F32) para testes de header/streaming."""
    header = {"__metadata__": {"format": "pt"}}
    blobs = []
    off = 0
    for name, arr in tensors.items():
        a = np.asarray(arr)
        if dtype == "BF16":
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


@pytest.fixture(autouse=True)
def _iso(tmp_path, monkeypatch):
    monkeypatch.setenv("AXIA_STORAGE_CONFIG", str(tmp_path / "storage_paths.json"))
    monkeypatch.setenv("AXIA_HOME", str(tmp_path / "app"))
    monkeypatch.setenv("AXIA_HOT_DIR", str(tmp_path / "hot"))
    monkeypatch.setenv("AXIA_COLD_DIR", str(tmp_path / "cold"))
    monkeypatch.setenv("AXIA_TEMP_DIR", str(tmp_path / "temp"))
    monkeypatch.setenv("AXIA_VAULT_PATH", str(tmp_path / "vault.dpapi"))
    monkeypatch.delenv("HF_TOKEN", raising=False)
    monkeypatch.delenv("HUGGING_FACE_HUB_TOKEN", raising=False)


# ---------------------------------------------------------------------------
# 1) HF index/schema + StreamingSafetensorsReader
# ---------------------------------------------------------------------------
def test_hf_index_rejeita_schema_invalido_e_parseia_weight_map(tmp_path):
    from axia_forge import hf_stream as HFS

    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"metadata": {"total_size": 1}}), encoding="utf-8")
    with pytest.raises(ValueError, match="weight_map"):
        HFS.parse_hf_safetensors_index(str(bad))

    st = _mk_safetensors(tmp_path / "model-00001-of-00001.safetensors", {
        "model.embed_tokens.weight": np.ones((4, 8), dtype=np.float32),
        "model.layers.0.self_attn.q_proj.weight": np.arange(32, dtype=np.float32).reshape(4, 8),
        "model.layers.0.mlp.gate_proj.weight": np.arange(32, dtype=np.float32).reshape(4, 8) * 2.0,
        "model.layers.1.self_attn.q_proj.weight": np.zeros((4, 8), dtype=np.float32),
        "model.norm.weight": np.ones((8,), dtype=np.float32),
        "lm_head.weight": np.ones((6, 8), dtype=np.float32),
    })
    idx = {"metadata": {"total_size": 1}, "weight_map": {
        "model.embed_tokens.weight": st.name,
        "model.layers.0.self_attn.q_proj.weight": st.name,
        "model.layers.0.mlp.gate_proj.weight": st.name,
        "model.layers.1.self_attn.q_proj.weight": st.name,
        "model.norm.weight": st.name,
        "lm_head.weight": st.name,
    }}
    ip = tmp_path / "model.safetensors.index.json"
    ip.write_text(json.dumps(idx), encoding="utf-8")
    info = HFS.parse_hf_safetensors_index(str(ip))
    assert [c["layer"] for c in info["layers"]] == [0, 1]
    assert len(info["globals"]["tensors"]) == 3
    cam0 = info["layers"][0]
    assert {t["name"] for t in cam0["tensors"]} == {
        "model.layers.0.self_attn.q_proj.weight", "model.layers.0.mlp.gate_proj.weight"}
    with HFS.StreamingSafetensorsReader(str(st)) as rd:
        arr = rd.read("model.layers.0.mlp.gate_proj.weight")
        assert arr.shape == (4, 8) and float(arr[1, 2]) == pytest.approx(20.0, abs=0.05)
        chunks = list(rd.iter_raw("model.layers.0.mlp.gate_proj.weight", chunk_bytes=16))
        assert b"".join(chunks) == rd.read_raw("model.layers.0.mlp.gate_proj.weight")
        assert rd.read_rows("model.layers.0.mlp.gate_proj.weight", 1, 2).shape == (2, 8)
        # arquivo .safetensors único também é aceito (sem fallback sintético)
        single = HFS.parse_hf_safetensors_index(str(st))
        assert [c["layer"] for c in single["layers"]] == [0, 1]
        assert len(single["globals"]["tensors"]) == 3


# ---------------------------------------------------------------------------
# 2) Páginas <II> — qualquer resto alinhado + roundtrip bit-exato
# ---------------------------------------------------------------------------
def test_paginas_cabecalho_fixo_ii_todos_os_restos_roundtrip():
    from axia_forge import local_forge_k31 as LF
    maxp = LF.PAGE_PAYLOAD_MAX
    for size in (0, 1, 7, maxp - 1, maxp, maxp + 1, 2 * maxp - 1, 2 * maxp, 2 * maxp + 1,
                 LF.PAGE_SIZE - 3, LF.PAGE_SIZE - 2, LF.PAGE_SIZE - 1):
        data = os.urandom(size)
        blob, hashes = LF.selar_paginas(data)
        assert len(blob) == len(hashes) * LF.PAGE_SIZE
        assert len(blob) % LF.PAGE_SIZE == 0
        if size == 0:
            assert blob == b"" and hashes == []
            assert LF.descompactar_paginas(blob, hashes) == b""
            continue
        for i, h in enumerate(hashes):
            pg = blob[i * LF.PAGE_SIZE:(i + 1) * LF.PAGE_SIZE]
            magic, plen = struct.unpack("<II", pg[:8])
            assert magic == LF.PAGE_MAGIC and plen <= maxp
            assert _b3(pg) == h
        assert LF.descompactar_paginas(blob, hashes) == data
        ver = LF.verificar_paginas(blob, hashes)
        assert ver["ok"] is True and ver["validas"] == len(hashes)


# ---------------------------------------------------------------------------
# 3) SC-SLBF-Delta 2 passagens streaming + Tier-0 vetorizado/FWHT 0-MUL/0-DIV
# ---------------------------------------------------------------------------
def test_sc_slbf_streaming_duas_passagens_e_tier0_vetorizado():
    from axia_forge import sc_slbf_delta as SC, surgical_tier0 as T0
    rng = np.random.default_rng(11)
    base = rng.normal(0, 1, size=(3, 16 * 16))
    mats = {i: (rng.normal(0, 0.05, size=(16, 16)) + 0.2 * base[i % 3].reshape(16, 16)).astype(np.float32)
            for i in range(14)}
    calls = {"read": 0, "emit": 0, "progress": 0}

    def read_e(i):
        calls["read"] += 1
        return mats[i]

    def emit(i, tipo, payload, meta):
        calls["emit"] += 1

    def prog(ev):
        calls["progress"] += 1

    comp = SC.SCSLBFDelta("46.5gib")
    r = comp.comprimir_streaming(list(mats.keys()), read_e, shape=(16, 16), r=4,
                                 on_progress=prog, progress_every=2, emitir=emit,
                                 manter_reconstrucao=False)
    assert r["ok"] is True and r["streaming"] is True and r["passes"] == 2
    assert calls["read"] == 28  # exatamente 2 leituras por especialista (2 passagens)
    assert r["n_experts"] == 14 and calls["emit"] == 14 and calls["progress"] >= 2
    assert r["K_bases"] >= 1 and r["gram_bytes"] == 14 * 14 * 4
    assert 0.0 < r["cosseno_saida"] <= 1.0 and r["bytes"] > 0
    assert r["tier0"] and r["tier0"]["banda0_lossless"] is True
    assert r["tier0"]["fwht_zero_mul"] is True
    # Tier-0: FWHT vetorizado 0 MUL/0 DIV auditado por AST
    aud = T0.auditar_fwht_zero_ops()
    assert aud["mul_ops"] == 0 and aud["div_ops"] == 0 and aud["zero_mul_div"] is True
    x = np.arange(1, 65, dtype=np.int64) * 7
    assert np.array_equal(T0.fwht_inverse_0mul(T0.fwht_0mul(x)), x)
    # quantização MXFP6 vetorizada idêntica em formato e erro pequeno
    W = rng.normal(0, 1, size=(8, 64)).astype(np.float32)
    q6 = T0.quantizar_mxfp6_e2m3(W)
    rec6 = T0.decodificar_mxfp6_e2m3(q6)
    assert rec6.shape == W.shape and float(np.max(np.abs(rec6 - W))) < 0.4
    q4 = T0.quantizar_mxfp4_e2m1(W)
    rec4 = T0.decodificar_mxfp4_e2m1(q4)
    assert rec4.shape == W.shape and float(np.max(np.abs(rec4 - W))) < 0.6


# ---------------------------------------------------------------------------
# 4) Resume: corrupção abaixo do corte é detectada e camada refeita
# ---------------------------------------------------------------------------
def _mk_idx(root: Path, layers=(19, 20)) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    out = []
    for L in layers:
        raw = (f"layer-{L}-".encode() * 3000)[:40_000]
        (root / f"L{L}.bin").write_bytes(raw)
        out.append({"layer": L, "shards": [{"path": f"L{L}.bin", "bytes": len(raw),
                                            "blake3": _b3(raw)}]})
    ip = root / "model.safetensors.index.json"
    ip.write_text(json.dumps({"name": "rk", "model": "synthetic-explicit", "layers": out}), encoding="utf-8")
    return ip


def test_resume_recalcula_blake3_detecta_corrupcao_e_refaz(tmp_path):
    from axia_forge import local_forge_k31 as LF
    idx = _mk_idx(tmp_path / "src")
    kw = dict(hot_dir=str(tmp_path / "hot"), cold_dir=str(tmp_path / "cold"),
              temp_dir=str(tmp_path / "tmp"), schedule="", ablate="off", resume=True)
    # pausa após a primeira camada preservando forge.state
    tmp = Path(kw["temp_dir"]); tmp.mkdir(parents=True, exist_ok=True)
    (tmp / "forge.pause").write_text("pausa", encoding="utf-8")
    r1 = LF.forjar_local_k31(idx, tmp_path / "out", layers="all", **kw)
    assert r1["ok"] and r1.get("paused") is True and r1["layers_done"] == [19]
    assert (tmp / "forge.state").exists()
    hp = Path(r1["hot_path"])
    raw = bytearray(hp.read_bytes()); raw[64] ^= 0xFF; hp.write_bytes(bytes(raw))
    (tmp / "forge.pause").unlink()
    r2 = LF.forjar_local_k31(idx, tmp_path / "out", layers="all", **kw)
    assert r2["ok"] and r2["layers_done"] == [19, 20]
    assert r2["resume_info"]["corrupt"] is True and r2["resume_info"]["paginas_corrompidas"] >= 1
    assert r2["resume_info"]["forcou_reset"] is True  # página 0 corrompida -> refaz do zero
    # manifesto válido e páginas alinhadas
    man = r2["manifest"]
    assert hp.stat().st_size % LF.PAGE_SIZE == 0
    assert LF.verificar_paginas(hp.read_bytes(), man["hot"]["page_hashes"])["ok"] is True
    # retomada sem corrupção valida páginas e não refaz nada
    r3 = LF.forjar_local_k31(idx, tmp_path / "out", layers="all", **kw)
    assert r3["ok"] and r3["layers_done"] == [19, 20]
    assert r3["resume_info"]["paginas_validadas"] == 0 or r3["resume_info"]["corrupt"] is False


# ---------------------------------------------------------------------------
# 5) Fetcher: servidor ignora Range (200) -> recomeça do byte 0 sem duplicar
# ---------------------------------------------------------------------------
def test_fetcher_http_200_em_resume_reinicia_sem_duplicar(tmp_path):
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from axia_forge import local_forge_k31 as LF

    payload = b"0123456789ABCDEF" * 500

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            # ignora Range e devolve sempre 200 com payload inteiro
            self.send_response(200)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    th = threading.Thread(target=srv.serve_forever, daemon=True); th.start()
    try:
        fdir = tmp_path / "f"; fdir.mkdir()
        (fdir / "d.bin.part").write_bytes(payload[:3000])
        f = LF.AsyncShardFetcher(fdir, low_priority=False)
        f.start()
        try:
            sid = f.enfileirar({"source": f"http://127.0.0.1:{srv.server_address[1]}/d.bin",
                                "bytes": len(payload), "name": "d.bin", "resume": True,
                                "blake3": _b3(payload)})
            r = f.aguardar(sid, timeout=15)
            assert r["ok"] is True and r["blake3"] == _b3(payload)
            assert (fdir / "d.bin").read_bytes() == payload
            assert f.stats["range_fallbacks_200"] >= 1 and r["range_resume"] is False
        finally:
            f.stop(); f.limpar_tudo()
    finally:
        srv.shutdown(); srv.server_close()


# ---------------------------------------------------------------------------
# 6) Manifesto relocável: move_cartridge_verified atualiza caminhos
# ---------------------------------------------------------------------------
def test_move_cartridge_atualiza_manifesto_relocavel(tmp_path):
    from axia_engine import storage_layout as SL
    src = tmp_path / "nvme" / "pkg.axpkg.hot"; src.parent.mkdir(parents=True)
    payload = os.urandom(4096); src.write_bytes(payload)
    man = {"magic": "AXPKG65SPLIT", "format": "axpkg-v6.5", "storage_mode": "split",
           "hot": {"path": str(src), "relative_path": src.name},
           "cold": {"path": str(tmp_path / "sata" / "pkg.axpkg.cold"), "relative_path": "pkg.axpkg.cold"}}
    mp = src.parent / "pkg.axpkg.manifest.json"
    mp.write_text(json.dumps(man), encoding="utf-8")
    dst = tmp_path / "hot2" / "pkg.axpkg.hot"
    res = SL.move_cartridge_verified(src, dst)
    assert res["ok"] is True and res["verificado"] is True
    assert res["manifest_atualizado"] is True
    m2 = json.loads((dst.parent / "pkg.axpkg.manifest.json").read_text(encoding="utf-8"))
    assert m2["hot"]["path"] == str(dst) and m2["hot"]["relative_path"] == dst.name
    assert m2["hot"]["drive"].upper().startswith(str(dst.drive).upper())
    assert not src.exists() and dst.read_bytes() == payload


# ---------------------------------------------------------------------------
# 7) Telemetria atômica + ProgressReporter (overall_pct por etapa)
# ---------------------------------------------------------------------------
def test_progress_reporter_calcula_overall_pct_e_serializa_atomico(tmp_path):
    from axia_forge import local_forge_k31 as LF
    rep = LF.ProgressReporter(tmp_path, model="Kimi", profile="72gib", storage_mode="split",
                              hot_dir=tmp_path / "h", cold_dir=tmp_path / "c", total_layers=4,
                              layers_done=1, temp_cap_gb=48.0, min_write_interval_s=0.0)
    rep.begin_layer(2)
    # FETCH 0..0.45: metade do shard = camada 22,5%
    rep.register_shard("s1", 1000, 1, 1)
    rep.update_fetch("s1", 500, 500, 1000, done_shards=1, shard_total=1)
    d = json.loads((tmp_path / "forge_progress.json").read_text(encoding="utf-8"))
    assert d["status"] == "RUNNING" and d["current_layer"] == 2 and d["total_layers"] == 4
    # overall = (1 + 0.225)/4 = 30.625 -> 30.62 ou 30.63
    assert 30.5 <= d["overall_pct"] <= 30.7, d["overall_pct"]
    assert d["sub_pct"] == 50.0
    assert "shard 1/1" in d["stage_detail"] and "MB/s" in d["stage_detail"]
    # COMPRESS 0.55..0.90: 50% dos experts -> (1 + 0.725)/4 = 43.125%
    rep.start_stage("COMPRESS", "SC-SLBF", expert_total=896)
    rep.update_stage("COMPRESS", 50.0, "especialista 448/896", expert_current=448, expert_total=896)
    d2 = json.loads((tmp_path / "forge_progress.json").read_text(encoding="utf-8"))
    assert 43.0 <= d2["overall_pct"] <= 43.2, d2["overall_pct"]
    assert d2["expert_current"] == 448 and d2["expert_total"] == 896
    rep.layer_complete(2)
    rep.complete("abc123", "fim")
    d3 = json.loads((tmp_path / "forge_progress.json").read_text(encoding="utf-8"))
    assert d3["status"] == "COMPLETED" and d3["overall_pct"] == 100.0 and d3["blake3_status"] == "OK"
    for k in ("status", "pid", "model", "profile", "storage_mode", "started_utc", "updated_utc",
              "overall_pct", "layers_done", "total_layers", "current_layer", "current_stage",
              "stage_detail", "sub_pct", "download_speed_mb_s", "shard_current", "shard_total",
              "expert_current", "expert_total", "ram_rss_gib", "ram_peak_gib", "temp_ssd_gb",
              "temp_cap_gb", "hot_gib", "cold_gib", "elapsed_s", "eta_s", "last_error"):
        assert k in d3, k
    assert not (tmp_path / "forge_progress.json.tmp").exists()
