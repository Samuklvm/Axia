"""Testes do fix cirúrgico v0.6.6-fix-moe-budget.

- Tier-0 nunca é mesclado por shape: cada matriz densa é comprimida individualmente
  com cos >= 0.992 (SurgicalTier0: MXFP4/MXFP6 ou lossless);
- Especialistas MoE U8 MXFP4 (weight_packed + weight_scale) entram no 3-Tier
  SC-SLBF-Delta com H=8 super bit-exatos, K=14 bases, M=578 deltas T-CSD (r=64) e
  296 cauda; compressão >= 10x sobre o MXFP4 original em matrizes realistas;
- Índice de reconstrução completo (axia-recon-v1) por camada + manifesto;
- Trava dura de orçamento 72gib (hot<=0.95, cold<=0.30, total<=1.20 GiB) aborta camada.
"""
from __future__ import annotations

import json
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


def _bf16_bytes(a: np.ndarray) -> bytes:
    u = np.ascontiguousarray(a, dtype="<f4").view("<u4")
    return (((u + np.uint32(0x8000)) >> np.uint32(16)).astype("<u2")).tobytes()


def _write_layer_safetensors(root: Path, tensors: dict) -> Path:
    """tensors: {name: (array, dtype_str)} com dtype BF16/F32/U8."""
    root.mkdir(parents=True, exist_ok=True)
    st = root / "model-00001-of-00001.safetensors"
    hdr = {"__metadata__": {"format": "pt"}}
    blobs = []
    off = 0
    for name, (arr, dt) in tensors.items():
        a = np.asarray(arr)
        if dt == "BF16":
            raw = _bf16_bytes(a)
        elif dt == "U8":
            raw = np.ascontiguousarray(a, dtype=np.uint8).tobytes()
        else:
            raw = np.ascontiguousarray(a, dtype="<f4").tobytes()
        hdr[name] = {"dtype": dt, "shape": list(a.shape), "data_offsets": [off, off + len(raw)]}
        blobs.append(raw)
        off += len(raw)
    hb = json.dumps(hdr, separators=(",", ":")).encode("utf-8")
    st.write_bytes(struct.pack("<Q", len(hb)) + hb + b"".join(blobs))
    idx = root / "model.safetensors.index.json"
    wm = {name: st.name for name in tensors}
    idx.write_text(json.dumps({"metadata": {"total_size": off}, "weight_map": wm}), encoding="utf-8")
    return idx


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
# 1) Codecs base: decodificação U8 MXFP4 (LUT) e T-CSD ternário 0-MUL + rANS
# ---------------------------------------------------------------------------
def test_mxfp4_u8_lut_e_tcsd_ternario_roundtrip_bpw():
    from axia_forge import surgical_tier0 as T0

    rng = np.random.default_rng(7)
    W = rng.normal(0, 0.05, (32, 128)).astype(np.float32)
    sec = T0.quantizar_mxfp4_e2m1(W)
    # packed/scales do T0 têm o mesmo layout U8 (2 nibbles/byte, E8M0 por bloco de 32)
    packed = np.frombuffer(sec["packed"], dtype=np.uint8).reshape(32, 64)
    scales = np.frombuffer(sec["scales"], dtype=np.uint8).reshape(32, 4)
    W_lut = T0.decodificar_mxfp4_packed_u8(packed, scales, (32, 64), (32, 4))
    W_ref = T0.decodificar_mxfp4_e2m1(sec)
    assert np.array_equal(W_lut, W_ref) and W_lut.shape == (32, 128)

    # T-CSD ternário 0-MUL (~1,6-1,8 bpw) com escala potência de 2 e rANS
    F = rng.normal(0, 0.1, (256, 64)).astype(np.float32)
    tsec = T0.quantizar_tcsd_ternario(F, block=64)
    Frec = T0.decodificar_tcsd_ternario(tsec)
    cos = float(np.dot(F.ravel().astype(np.float64), Frec.ravel().astype(np.float64)) /
                (np.linalg.norm(F) * np.linalg.norm(Frec)))
    assert tsec["zero_mul"] is True and tsec["codec"] == "T-CSD-0MUL-ternary-rANS"
    assert 1.3 <= tsec["bpw"] <= 1.9 and cos >= 0.85
    assert tsec["bytes"] < F.size * 2 // 8  # << BF16 (2 B/elem), ~1,7 bits/elem


# ---------------------------------------------------------------------------
# 2) Tier-0 individual (mesmo shape, 4 projeções distintas) — nunca mescla; cos >= 0.992
# ---------------------------------------------------------------------------
def test_tier0_individual_nao_mescla_projecoes_mesmo_shape(tmp_path):
    from axia_forge import local_forge_k31 as LF

    rng = np.random.default_rng(11)
    tensors = {}
    for nm in ("q_proj", "k_proj", "v_proj", "o_proj"):
        # 4 projeções DISTINTAS com o MESMO shape (o bug antigo as esmagava em K=1)
        tensors[f"model.layers.0.self_attn.{nm}.weight"] = (
            rng.normal(0, 0.03, (64, 128)).astype(np.float32), "BF16")
    tensors["model.layers.0.input_layernorm.weight"] = (rng.normal(0, 1.0, (128,)).astype(np.float32), "BF16")
    idx = _write_layer_safetensors(tmp_path / "src", tensors)
    kw = dict(profile="72gib", storage_mode="split", hot_dir=str(tmp_path / "hot"),
              cold_dir=str(tmp_path / "cold"), temp_dir=str(tmp_path / "tmp"),
              schedule="", ablate="off", resume=True, progress_enabled=False)
    r = LF.forjar_local_k31(idx, tmp_path / "out", layers="0", model="demo/tier0", **kw)
    assert r["ok"] is True and r["layers_done"] == [0]
    st = LF.ForgeState(tmp_path / "tmp").carregar()
    li = st["layers_info"][0]
    t0 = li["tier0"]
    assert t0["n_tensores"] == 5 and t0["min_cosseno"] >= 0.992
    assert li["grupos"] == []  # Tier-0 NÃO entra em agrupamento SC-SLBF
    # índice de reconstrução: 4 projeções como registros INDIVIDUAIS (nada mesclado)
    rec = json.loads((tmp_path / "out" / li["reconstruction_file"]).read_text(encoding="utf-8"))
    assert rec["format"] == "axia-recon-v1" and len(rec["entries"]) == 5
    proj_entries = [e for e in rec["entries"] if "self_attn." in e["tensor_name"]]
    assert len(proj_entries) == 4 and len({e["tensor_name"] for e in proj_entries}) == 4
    for e in proj_entries:
        assert e["shape"] == [64, 128] and e["orig_dtype"] == "BF16"
        assert e["tier"] in ("tier0_band2", "tier0_band0") and e["storage"] == "hot"
        assert e["cosseno"] >= 0.992 and e["codec"] in ("MXFP4-E2M1", "MXFP6-E2M3")
        assert e["byte_len"] > 0 and e["page_start"] == e["byte_offset"] // LF.PAGE_SIZE
    hot_sz = Path(r["hot_path"]).stat().st_size
    assert all(e["byte_offset"] + e["byte_len"] <= hot_sz for e in rec["entries"])
    # cos real >= 0.992 em todas as matrizes densas (inclusive as 4 de mesmo shape)
    assert all(c["cosseno"] >= 0.992 for c in t0["cossenos"])


# ---------------------------------------------------------------------------
# 3) Especialistas U8 MXFP4 no 3-Tier SC-SLBF: H=8, K=14, M=578, tail=296 e >=10x
# ---------------------------------------------------------------------------
def test_moe_u8_mxfp4_scslbf_contagem_72gib_ratio_10x():
    from axia_forge import moe_tier0_routing as MTR
    from axia_forge import sc_slbf_delta as SC
    from axia_forge import surgical_tier0 as T0

    rng = np.random.default_rng(123)
    n_exp = 896
    rows, cols = 384, 768
    packed_list = [rng.integers(0, 256, size=(rows, cols // 2), dtype=np.uint8).tobytes() for _ in range(n_exp)]
    scal = bytes([124]) * (rows * cols // 32)
    nb_blocks = rows * cols // 32

    def raw_sec(eid: int):
        return {"codec": "MXFP4-E2M1-original", "packed": packed_list[eid], "scales": scal,
                "n": rows * cols, "nb": nb_blocks, "shape": [rows, cols],
                "bytes": len(packed_list[eid]) + len(scal)}

    def read_e(eid: int):
        return T0.decodificar_mxfp4_e2m1(raw_sec(eid))

    comp = SC.SCSLBFDelta("72gib")
    rec_bytes: dict = {"n": 0}
    tiers: dict = {}
    descs = [{"expert": i, "proj": "w1", "packed_name": f"language_model.model.layers.1.block_sparse_moe.experts.{i}.w1.weight_packed",
              "scale_name": f"language_model.model.layers.1.block_sparse_moe.experts.{i}.w1.weight_scale",
              "shape": [rows, cols], "packed_shape": [rows, cols // 2], "scale_shape": [rows, cols // 32],
              "bytes_source_mxfp4": len(packed_list[0]) + len(scal)} for i in range(n_exp)]

    def emit(local_id, tipo, payload, meta):
        rec, _nb = MTR.serialize_moe_record(1, "moe:w1", descs[local_id], tipo, payload, meta)
        hlen = struct.unpack("<I", rec[:4])[0]
        hdr = json.loads(rec[4:4 + hlen].decode("utf-8"))
        rec_bytes["n"] += 1
        rec_bytes[tipo] = rec_bytes.get(tipo, 0) + len(rec)
        tiers[hdr["tier"]] = tiers.get(hdr["tier"], 0) + 1
        assert hdr["storage"] == ("hot" if tipo in ("super", "base") else "cold")

    raw_by_id = {i: len(packed_list[0]) + len(scal) for i in range(n_exp)}
    r = comp.comprimir_streaming_moe(list(range(n_exp)), read_e, raw_sec, (rows, cols),
                                     raw_bytes_by_id=raw_by_id, progress_every=128, emitir=emit)
    assert r["n_experts"] == 896 and r["n_super"] == 8 and r["K_bases"] == 14
    assert r["M_residual"] == 578 and r["tail"] == 296 and r["rank"] == 64
    assert tiers == {"se_mxfp4": 8, "slbf_base": 14, "slbf_delta_tcsd": 578, "slbf_tail_alpha": 296}
    total_rec = sum(rec_bytes[k] for k in ("super", "base", "factor", "tail"))
    ratio = r["bytes_raw_mxfp4"] / max(1, total_rec)
    assert r["bytes_raw_mxfp4"] == n_exp * (len(packed_list[0]) + len(scal))
    assert ratio >= 10.0, f"compressao {ratio:.2f}x < 10x (raw={r['bytes_raw_mxfp4']} rec={total_rec})"
    assert 1.0 <= r["bpw_fatores_medio"] <= 2.0 and r["codec_fatores"] == "T-CSD-0MUL-ternary-rANS"
    # métrica real (reconstrução T-CSD + bases) sobre ruído aleatório; não é inflada
    assert 0.2 < r["cosseno_saida"] < 0.999


# ---------------------------------------------------------------------------
# 4) Pipeline completo: 896 experts U8 + Tier-0 no mesmo shape -> índice completo
# ---------------------------------------------------------------------------
def test_pipeline_moe_896_tiers_indice_reconstrucao_completo(tmp_path):
    from axia_forge import local_forge_k31 as LF

    rng = np.random.default_rng(21)
    tensors = {}
    for nm in ("q_proj", "k_proj", "v_proj", "o_proj"):
        tensors[f"model.layers.0.self_attn.{nm}.weight"] = (
            rng.normal(0, 0.03, (64, 128)).astype(np.float32), "BF16")
    # 896 especialistas MoE empacotados em U8 MXFP4 (packed + scale E8M0), shape lógico 8x32 (1 bloco)
    for e in range(896):
        tensors[f"model.layers.0.block_sparse_moe.experts.{e}.w1.weight_packed"] = (
            rng.integers(0, 256, (8, 16), dtype=np.uint8), "U8")
        tensors[f"model.layers.0.block_sparse_moe.experts.{e}.w1.weight_scale"] = (
            np.full((8, 1), 124, dtype=np.uint8), "U8")
    tensors["model.layers.0.input_layernorm.weight"] = (rng.normal(0, 1.0, (128,)).astype(np.float32), "BF16")
    idx = _write_layer_safetensors(tmp_path / "src", tensors)
    kw = dict(profile="72gib", storage_mode="split", hot_dir=str(tmp_path / "hot"),
              cold_dir=str(tmp_path / "cold"), temp_dir=str(tmp_path / "tmp"),
              schedule="", ablate="off", resume=True, progress_enabled=False)
    r = LF.forjar_local_k31(idx, tmp_path / "out", layers="0", model="demo/moe896", **kw)
    assert r["ok"] is True and r["layers_done"] == [0]
    st = LF.ForgeState(tmp_path / "tmp").carregar()
    li = st["layers_info"][0]
    assert li["tier0"]["n_tensores"] == 5 and li["tier0"]["min_cosseno"] >= 0.992
    assert len(li["grupos"]) == 1
    g = li["grupos"][0]
    assert g["grupo"] == "moe:w1" and g["tipo"] == "moe_mxfp4_slbf" and g["n_matrizes"] == 896
    assert g["n_super"] == 8 and g["K_bases"] == 14 and g["M_residual"] == 578 and g["tail"] == 296
    assert g["bytes_raw_mxfp4"] == 896 * (128 + 8)
    # orçamento 72gib ok
    assert li["orcamento"]["ok"] is True
    assert li["hot_layer_bytes"] <= int(0.95 * 1024 ** 3) and li["cold_layer_bytes"] <= int(0.30 * 1024 ** 3)
    assert li["total_layer_bytes"] <= int(1.20 * 1024 ** 3)
    # índice de reconstrução estruturado completo
    man = json.loads(Path(r["manifest_path"]).read_text(encoding="utf-8"))
    assert man["reconstruction"]["format"] == "axia-recon-v1"
    assert man["reconstruction"]["files"]["0"] == li["reconstruction_file"]
    rec = json.loads((tmp_path / "out" / li["reconstruction_file"]).read_text(encoding="utf-8"))
    entries = rec["entries"]
    assert len(entries) == li["reconstruction_entries"] == man["reconstruction"]["entries_total"]
    counts = {}
    for e in entries:
        counts[e["tier"]] = counts.get(e["tier"], 0) + 1
    assert counts == {"tier0_band2": 4, "tier0_band0": 1, "se_mxfp4": 8, "slbf_base": 14,
                      "slbf_delta_tcsd": 578, "slbf_tail_alpha": 296}
    req = {"tensor_name", "shape", "orig_dtype", "tier", "storage", "page_start", "byte_offset",
           "byte_len", "codec", "params"}
    hot_sz = Path(r["hot_path"]).stat().st_size
    cold_sz = Path(r["cold_path"]).stat().st_size
    moe_entries = [e for e in entries if e["tier"] in ("se_mxfp4", "slbf_base", "slbf_delta_tcsd", "slbf_tail_alpha")]
    assert len(moe_entries) == 896 and len({e["expert_id"] for e in moe_entries}) == 896
    assert all("experts." in e["tensor_name"] and e["orig_dtype"] == "U8_MXFP4_E8M0" for e in moe_entries)
    for e in entries:
        assert req.issubset(e.keys()), e.keys()
        assert e["storage"] == ("hot" if e["tier"] in ("tier0_band0", "tier0_band1", "tier0_band2",
                                                       "se_mxfp4", "slbf_base") else "cold")
        sz = hot_sz if e["storage"] == "hot" else cold_sz
        assert e["byte_len"] > 0 and e["byte_offset"] + e["byte_len"] <= sz
        assert e["page_start"] == e["byte_offset"] // LF.PAGE_SIZE
        assert e["codec"]
    # nenhum tensor de especialista vazou bruto: 896 seções MoE para 896 experts (packed+scale)
    f_types = {e["tier"] for e in moe_entries}
    assert f_types == {"se_mxfp4", "slbf_base", "slbf_delta_tcsd", "slbf_tail_alpha"}


# ---------------------------------------------------------------------------
# 5) Trava dura de orçamento: rejeita camada inchada e aborta a forja
# ---------------------------------------------------------------------------
def test_orcamento_72gib_rejeita_camada_inchada_e_aborta(tmp_path, monkeypatch):
    from axia_forge import local_forge_k31 as LF
    from axia_forge import moe_tier0_routing as MTR

    G = 1024 ** 3
    # dentro do limite: alvo ~0.62 hot + 0.15 cold
    ok = MTR.verificar_orcamento_camada(5, int(0.62 * G), int(0.15 * G), "72gib")
    assert ok["ok"] is True and ok["total_gib"] <= 1.20
    with pytest.raises(MTR.LayerBudgetError, match="ORCAMENTO 72gib VIOLADO"):
        MTR.verificar_orcamento_camada(23, int(0.96 * G), int(0.10 * G), "72gib")  # hot > 0.95
    with pytest.raises(MTR.LayerBudgetError):
        MTR.verificar_orcamento_camada(23, int(0.50 * G), int(0.31 * G), "72gib")  # cold > 0.30
    with pytest.raises(MTR.LayerBudgetError):
        MTR.verificar_orcamento_camada(23, int(0.93 * G), int(0.28 * G), "72gib")  # total 1.21 > 1.20
    # perfil não-72gib não aplica a trava específica
    assert MTR.verificar_orcamento_camada(1, int(5 * G), 0, "outro")["ok"] is True

    # integração: com teto minúsculo, a forja aborta ANTES de selar a camada e não deixa estado
    rng = np.random.default_rng(3)
    tensors = {f"model.layers.0.self_attn.{nm}.weight": (rng.normal(0, 0.03, (64, 128)).astype(np.float32), "BF16")
               for nm in ("q_proj", "k_proj", "v_proj", "o_proj")}
    idx = _write_layer_safetensors(tmp_path / "src", tensors)
    monkeypatch.setitem(MTR.LAYER_BUDGET_72GIB, "hot_gib", 0.000001)
    monkeypatch.setitem(MTR.LAYER_BUDGET_72GIB, "total_gib", 0.000001)
    kw = dict(profile="72gib", storage_mode="split", hot_dir=str(tmp_path / "hot"),
              cold_dir=str(tmp_path / "cold"), temp_dir=str(tmp_path / "tmp"),
              schedule="", ablate="off", resume=True, progress_enabled=False)
    with pytest.raises(MTR.LayerBudgetError, match="ORCAMENTO 72gib VIOLADO"):
        LF.forjar_local_k31(idx, tmp_path / "out", layers="0", model="demo/budget", **kw)
    # camada recusada foi truncada de volta e não foi selada no forge.state
    assert not (tmp_path / "tmp" / "forge.state").exists()
    hp = tmp_path / "out" / "budget.axpkg.hot"
    assert (not hp.exists()) or hp.stat().st_size == 0
