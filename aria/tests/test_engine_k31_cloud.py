"""Testes offline do Bloco 3 (v0.6.2): Axia Engine MX4 paginado 256 KiB,
seletor de modelos com `.axpkg` proxy e kit nuvem EXP-029e Kimi-K3.1-Pro.
"""
from __future__ import annotations

import json
import math
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from axia_engine import mx4_runtime as MR  # noqa: E402
from axia_engine import real_forge_proxy as FP  # noqa: E402
from axia_engine.mx4_bitexact import MX4Native  # noqa: E402
CLOUD = REPO_ROOT / "scripts" / "cloud_forge_k31_exp029e.py"


# ---------------------------------------------------------------------------
# Helpers: modelo Qwen2 sintético pequeno
# ---------------------------------------------------------------------------
def _bf16_bytes(arr: np.ndarray) -> bytes:
    u32 = np.ascontiguousarray(arr, dtype="<f4").view("<u4")
    return ((u32 + np.uint32(0x8000)) >> np.uint32(16)).astype("<u2").tobytes()


def _tiny_model(dirpath: Path, seed: int = 31337, hidden: int = 64, inter: int = 128,
                layers: int = 2, heads: int = 4, kv: int = 2, vocab: int = 128) -> Path:
    dirpath.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    cfg = {"architectures": ["Qwen2ForCausalLM"], "model_type": "qwen2",
           "hidden_size": hidden, "intermediate_size": inter, "num_hidden_layers": layers,
           "num_attention_heads": heads, "num_key_value_heads": kv, "vocab_size": vocab,
           "rms_norm_eps": 1e-6, "rope_theta": 1000000.0, "tie_word_embeddings": True,
           "torch_dtype": "bfloat16"}
    (dirpath / "config.json").write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    hd = hidden // heads
    kv_dim = kv * hd
    tensors = {}

    def add(name, shape, scale=0.08, offset=0.0):
        tensors[name] = (rng.normal(size=shape) * scale + offset).astype(np.float32)

    add("model.embed_tokens.weight", (vocab, hidden), scale=0.2)
    for i in range(layers):
        p = f"model.layers.{i}."
        add(p + "input_layernorm.weight", (hidden,), 0.05, 1.0)
        add(p + "post_attention_layernorm.weight", (hidden,), 0.05, 1.0)
        add(p + "self_attn.q_proj.weight", (hidden, hidden))
        add(p + "self_attn.k_proj.weight", (kv_dim, hidden))
        add(p + "self_attn.v_proj.weight", (kv_dim, hidden))
        add(p + "self_attn.o_proj.weight", (hidden, hidden))
        add(p + "self_attn.q_proj.bias", (hidden,), 0.01)
        add(p + "self_attn.k_proj.bias", (kv_dim,), 0.01)
        add(p + "self_attn.v_proj.bias", (kv_dim,), 0.01)
        add(p + "mlp.gate_proj.weight", (inter, hidden))
        add(p + "mlp.up_proj.weight", (inter, hidden))
        add(p + "mlp.down_proj.weight", (hidden, inter))
    add("model.norm.weight", (hidden,), 0.05, 1.0)
    header = {"__metadata__": {"format": "pt"}}
    blobs = []
    off = 0
    for name, arr in tensors.items():
        data = _bf16_bytes(arr)
        header[name] = {"dtype": "BF16", "shape": list(arr.shape), "data_offsets": [off, off + len(data)]}
        blobs.append(data)
        off += len(data)
    hb = json.dumps(header, separators=(",", ":")).encode("utf-8")
    hb += b" " * ((8 - len(hb) % 8) % 8)
    with (dirpath / "model.safetensors").open("wb") as f:
        f.write(struct.pack("<Q", len(hb)))
        f.write(hb)
        for b in blobs:
            f.write(b)
    return dirpath


def _write_u8_safetensors(path: Path, specs: dict) -> None:
    header = {}
    blobs = []
    off = 0
    for name, (shape, seed) in specs.items():
        n = 1
        for d in shape:
            n *= int(d)
        data = bytes((i * 37 + seed * 11) % 251 for i in range(n))
        header[name] = {"dtype": "U8", "shape": list(shape), "data_offsets": [off, off + n]}
        blobs.append(data)
        off += n
    hb = json.dumps(header, separators=(",", ":")).encode("utf-8")
    hb += b" " * ((8 - len(hb) % 8) % 8)
    with path.open("wb") as f:
        f.write(struct.pack("<Q", len(hb)))
        f.write(hb)
        for b in blobs:
            f.write(b)


# ---------------------------------------------------------------------------
# 1) Kernel Q-fix 0-MUL + MX4Engine paginado + cache com pinos
# ---------------------------------------------------------------------------
def test_qfix_matvec_0mul_exato_contra_referencia_fp64():
    rng = np.random.default_rng(11)
    W = rng.normal(0.0, 0.5, size=(16, 128)).astype(np.float32)
    b16, sc, _ = FP.quantize_mxfp4(W, compute_stats=False)
    x = rng.normal(0.0, 3.0, size=128).astype(np.float64)
    m = float(np.max(np.abs(x)))
    e = int(math.floor(math.log2(m))) - 22
    s = math.ldexp(1.0, e)
    q = np.rint(x / s).astype(np.int32)
    nat = MX4Native()
    assert nat.audit["zero_mul_assembly"] is True and nat.audit["mul_instructions_total"] == 0
    y = nat.matvec_qfix_f64(b16, sc, q, 16, 4, e)
    ref = FP.dequantize_mxfp4(b16, sc, shape=W.shape) @ (q.astype(np.float64) * s)
    assert float(np.max(np.abs(y - ref))) < 1e-10
    # caso inteiro exato pequeno: erro 0.0 literal
    Ws = W[:2, :32]
    bs, ss, _ = FP.quantize_mxfp4(Ws, compute_stats=False)
    qs = q[:32].astype(np.int32)
    es = -7
    ys = nat.matvec_qfix_f64(bs, ss, qs, 2, 1, es)
    codes = np.empty((2, 32), dtype=np.int64)
    codes[:, 0::2] = (bs & 15).reshape(2, 16)
    codes[:, 1::2] = ((bs >> 4) & 15).reshape(2, 16)
    S = np.sum(FP.E2M1_X2_TABLE[codes] * qs.reshape(1, 32).astype(np.int64), axis=1)
    exact = np.array([math.ldexp(float(S[r]), int(ss[r]) - 128 + es) for r in range(2)])
    assert list(ys) == list(exact)


def test_mx4_engine_tiny_paginado_cache_pinos_e_geracao(tmp_path):
    mdir = _tiny_model(tmp_path / "tiny")
    rd = FP.SafetensorsReader(mdir / "model.safetensors")
    cfg = json.loads((mdir / "config.json").read_text(encoding="utf-8"))
    cart = tmp_path / "tiny.axpkg"
    man = FP.build_proxy_cartridge(rd, cfg, cart, {"name": "tiny-engine", "proxy": True},
                                   cache_budget_mib=192, verbose=False)
    pc = man["summary"]["pages"]
    pins, pinfo = MR.plan_engine_pins(man, pc, cache_budget_mib=1)
    assert pinfo["pinned_pages"] == len(pins) >= 1
    assert pinfo["pinned_mib"] <= 1.0 + 1e-6
    # leitor com pinos: páginas fixadas nunca são evictadas
    axr = MR.PagedAxpkgReader(cart, cache_budget_mib=1, pin_pages=pins)
    for name in axr.tensors:
        axr.read_tensor_raw(name)
    st = axr.cache_stats()
    assert st["cache_bytes"] <= 1 * 1024 * 1024
    assert all(p in axr._cache for p in pins)
    assert st["pinned_pages"] == len(pins)
    with pytest.raises(ValueError):
        MR.PagedAxpkgReader(cart, cache_budget_mib=1, pin_pages=[pc + 5])
    # plano de pinos que excede o orçamento é rejeitado
    with pytest.raises(ValueError):
        MR.PagedAxpkgReader(cart, cache_budget_mib=1, pin_pages=range(1, pc))
    # motor real no cartucho sintético
    eng = MR.MX4Engine(cart, cache_budget_mib=2)
    assert eng.native.audit["zero_mul_assembly"] is True
    assert "im_start" in MR.build_qwen_chat_prompt("oi")
    ids = [4, 5, 6, 7]
    r1 = eng.generate(ids, max_new_tokens=4, temperature=0.0)
    assert r1["motor"]["zero_mul_assembly"] is True
    assert r1["motor"]["multiplas_instrucoes_mul"] == 0
    assert 1 <= len(r1["generated_ids"]) <= 4
    assert r1["rss"]["pico_mb"] > 0 and r1["cache"]["depois"]["cache_budget_strict_ok"] is True
    assert r1["tok_s_total"] > 0
    assert eng.reader.stats["page_hits"] > 0 or eng.reader.stats["page_misses"] > 0
    r2 = eng.generate(ids, max_new_tokens=2, temperature=0.0, prompt_text="Teste")
    assert eng.reader.stats["page_hits"] > 0  # pinos garantem reuso real
    assert r2["cache"]["durante"]["page_hits"] > 0
    assert r2["tempos"]["step_forward_mediano_ms"] is not None
    r3 = eng.generate(ids, max_new_tokens=3, temperature=0.8, seed=7)
    assert len(r3["generated_ids"]) >= 1


# ---------------------------------------------------------------------------
# 2) Seletor de modelos da Aria Studio expõe o .axpkg proxy
# ---------------------------------------------------------------------------
def test_seletor_modelos_expoe_proxy_axpkg(tmp_path):
    from axia_lang.parser import parse_file
    from axia_lang.runtime import Runtime
    prog = parse_file(REPO_ROOT / "aria" / "core" / "mesh_maquinas.ax")
    wd = tmp_path / "wd"
    (wd / ".cache_models").mkdir(parents=True)
    (wd / ".cache_models" / "proxy_k31_exp029d.axpkg").write_bytes(b"dummy")
    rt = Runtime(prog, workdir=wd)
    lst = json.loads(rt.call_ax_handler("mesh_modelos_json", [], {}))
    nomes = [m["nome"] for m in lst]
    assert nomes[0].startswith("Aria Compacta · Llama.cpp CPU") and lst[0]["motor"] == "llama_gguf"
    assert len(lst) == 2 and all("Axia 20T" not in n for n in nomes)
    m5 = lst[1]
    assert "proxy_k31_exp029d.axpkg" in m5["nome"] and m5["axpkg"] == "proxy_k31_exp029d.axpkg"
    assert m5["formato"] == "axk3_axpkg_v1" and m5["disponivel"] is True
    assert m5["motor"] == "axia_mx4_0mul" and "256 KiB" in m5["motor_label"] and "0-MUL" in m5["descricao"]


# ---------------------------------------------------------------------------
# 3) Cloud kit EXP-029e: --dry-run-plan 93L/96S, dry-run aprovado, trava, full L19-L20
# ---------------------------------------------------------------------------
def _cloud(args, timeout=180):
    return subprocess.run([sys.executable, str(CLOUD)] + args, capture_output=True, text=True,
                          timeout=timeout, encoding="utf-8", errors="replace")


def test_cloud_forge_exp029e_dry_run_plan_topologia_93l_96s(tmp_path):
    sim = tmp_path / "kimi_idx.json"
    # índice simulado por introspecção do próprio gerador do kit
    sys.path.insert(0, str(CLOUD.parent))
    import cloud_forge_k31_exp029e as CK
    idx = CK.simulated_kimi_index()
    sim.write_text(json.dumps(idx, ensure_ascii=False), encoding="utf-8")
    out = tmp_path / "plan"
    r = _cloud(["--dry-run-plan", "--index", str(sim), "--out-dir", str(out)])
    assert r.returncode == 0, r.stdout + r.stderr
    plan = json.loads((out / "resultado_exp029e_plan.json").read_text(encoding="utf-8"))
    assert plan["modo"] == "dry_run_plan" and plan["aprovado"] is False
    p = plan["plano"]
    assert p["topologia"]["camadas"] == 93 and p["topologia"]["shards_total"] == 96
    assert abs(p["topologia"]["total_tb"] - 1.561) < 0.002
    assert p["planejador_shardstream"]["peak_temp_gb"] <= 80.0
    assert p["within_budget"] is True
    f = p["foco_L19_L20"]
    assert f["camadas"] == [19, 20] and f["shards_count"] == 2 and f["somente_L19_L20"] is True
    assert plan["portoes"]["G3_plano_80gb_93L_96S"]["ok"] is True
    assert plan["portoes"]["G1_rans_bitexato"]["ok"] is True
    assert plan["portoes"]["G2_paginas_256kib_blake3"]["ok"] is True
    assert plan["portoes"]["G4_w_gate_896_experts"]["ok"] is True
    assert (out / "resultado_exp029e_plan.md").exists()
    # dry-run completo aprova 5 portões
    out2 = tmp_path / "dry"
    r2 = _cloud(["--mode", "dry-run", "--index", str(sim), "--out-dir", str(out2)])
    assert r2.returncode == 0, r2.stdout + r2.stderr
    d = json.loads((out2 / "resultado_exp029e_dryrun.json").read_text(encoding="utf-8"))
    assert d["aprovado"] is True and d["portoes_ok"] is True and d["modo"] == "dry_run"
    assert all(v["ok"] for v in d["portoes"].values())


def test_cloud_forge_exp029e_trava_gate_e_full_offline_l19_l20(tmp_path):
    sys.path.insert(0, str(CLOUD.parent))
    import cloud_forge_k31_exp029e as CK
    idx = CK.simulated_kimi_index()
    # remove a metadata de experts para forçar o G4 via header real do shard
    idx["metadata"].pop("n_routed_experts", None)
    idx_path = tmp_path / "model.safetensors.index.json"
    idx_path.write_text(json.dumps(idx, ensure_ascii=False), encoding="utf-8")
    cfg_path = tmp_path / "config.json"
    cfg_path.write_text(json.dumps({"num_hidden_layers": 93, "n_routed_experts": 896}), encoding="utf-8")
    # G4 com experts errado falha; com header [896, d] passa
    bad_cfg = tmp_path / "bad.json"
    bad_cfg.write_text(json.dumps({"n_routed_experts": 512}), encoding="utf-8")
    g4_bad = CK.verify_w_gate_896(idx, config_path=bad_cfg, shards_dirs=[])
    assert g4_bad["ok"] is False
    wm = idx["weight_map"]
    shdir = tmp_path / "shards"
    shdir.mkdir()
    for layer, sh in ((19, wm["model.layers.19.block_sparse_moe.gate.weight"]),
                      (20, wm["model.layers.20.block_sparse_moe.gate.weight"])):
        specs = {}
        for t, s in wm.items():
            if s == sh and f"layers.{layer}." in t:
                specs[t] = ([896, 4] if t.endswith("gate.weight") else [4, 4], layer)
        _write_u8_safetensors(shdir / sh, specs)
    g4_hdr = CK.verify_w_gate_896(idx, config_path=None, shards_dirs=[shdir])
    assert g4_hdr["ok"] is True and g4_hdr["experts"] == 896 and g4_hdr["fonte"].startswith("shard_header:")
    # dry-run aprovado (config válido) + trava
    out = tmp_path / "run"
    r = _cloud(["--mode", "dry-run", "--index", str(idx_path), "--config", str(cfg_path), "--out-dir", str(out)])
    assert r.returncode == 0, r.stdout + r.stderr
    fp = CK.index_fingerprint(idx, CK.DEFAULT_MODEL)
    assert CK.verificar_trava(out, fp, force=False)["permitido"] is True
    assert CK.verificar_trava(out, "fingerprint_errado", force=False)["permitido"] is False
    assert CK.verificar_trava(out, "fingerprint_errado", force=True)["permitido"] is True
    # full sem dry-run em outro diretório é bloqueado
    out_locked = tmp_path / "locked"
    r_lock = _cloud(["--mode", "full", "--profile", "A", "--index", str(idx_path),
                     "--config", str(cfg_path), "--shards-dir", str(shdir), "--out-dir", str(out_locked)])
    assert r_lock.returncode == 2
    dl = json.loads((out_locked / "resultado_exp029e_full_A.json").read_text(encoding="utf-8"))
    assert dl["ok"] is False and "dry-run" in dl["erro"]
    # full offline: adquire SOMENTE shards de L19-L20 em subprocesso e forja as 2 camadas
    r_full = _cloud(["--mode", "full", "--profile", "A", "--index", str(idx_path),
                     "--config", str(cfg_path), "--shards-dir", str(shdir), "--out-dir", str(out)])
    assert r_full.returncode == 0, r_full.stdout + r_full.stderr
    full = json.loads((out / "resultado_exp029e_full_A.json").read_text(encoding="utf-8"))
    assert full["ok"] is True and full["perfil"] == "A"
    g5 = full["portoes"]["G5_trava_logica_e_forja_full"]
    assert g5["ok"] is True and g5["aquisicao_subprocesso"]["somente_L19_L20"] is True
    assert g5["aquisicao_subprocesso"]["pid"] != 0
    assert len(g5["aquisicao_subprocesso"]["shards_adquiridos"]) == 2
    assert [f["layer"] for f in g5["forja_L19_L20"]] == [19, 20]
    assert all(f["ok"] and f["pages"] >= 1 for f in g5["forja_L19_L20"])
    assert g5["forcado"] is False
    assert (out / "full_A_work" / "forged" / "layer_19.blake3.done").exists()
    assert (out / "full_A_work" / "forged" / "layer_20.blake3.done").exists()
