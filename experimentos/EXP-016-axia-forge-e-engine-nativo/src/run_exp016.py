"""EXP-016 — Axia-Forge (.axpkg v1 + Abliteration + conversor streaming) e Axia Engine nativo C/AVX2 0-MUL."""
from __future__ import annotations

import csv
import json
import os
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Dict

import numpy as np

EXP = Path(__file__).resolve().parents[1]
REPO_ROOT = EXP.parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
OUT = EXP / "resultados" / "run_01"
BUILD = EXP / "build"


def _forge_tests(work: Path) -> Dict[str, Any]:
    from axia_forge.axpkg import AxpkgReader, AxpkgWriter, PAGE_SIZE, inspect_axpkg
    from axia_forge.converter import convert_safetensors_to_axpkg, write_safetensors
    from axia_forge.abliterate import abliterate_matrix, abliterate_safetensors_file

    rng = np.random.default_rng(1601)
    # 1) roundtrip de codecs (Q8_EMBED, T3_DYADIC_LUT, GHP_BANACH_V1, Q16_FIXED)
    codec_dir = work / "codecs"
    codec_dir.mkdir(parents=True, exist_ok=True)
    q8 = rng.integers(-127, 128, size=(32, 16), dtype=np.int8)
    t3 = rng.integers(-1, 2, size=(24, 16), dtype=np.int8)
    ghp = rng.integers(-127, 128, size=(40, 16), dtype=np.int8)
    q16 = rng.integers(-30000, 30000, size=(16,), dtype=np.int16)
    p_codecs = codec_dir / "codecs.axpkg"
    w = AxpkgWriter(p_codecs, model={"arch": "codec_test"}, tokenizer={"type": "byte_lut", "vocab": ["a", "b"]})
    w.add_tensor("t_q8", q8, codec="Q8_EMBED", shift=7)
    w.add_tensor("t_t3", t3, codec="T3_DYADIC_LUT")
    w.add_tensor("t_ghp", ghp, codec="GHP_BANACH_V1")
    w.add_tensor("t_q16", q16, codec="Q16_FIXED")
    w.finalize()
    with AxpkgReader(p_codecs, max_hot_mib=1.0) as r:
        codec_ok = {
            "Q8_EMBED": bool(np.array_equal(r.get_tensor("t_q8"), q8)),
            "T3_DYADIC_LUT": bool(np.array_equal(r.get_tensor("t_t3"), t3)),
            "GHP_BANACH_V1": bool(np.array_equal(r.get_tensor("t_ghp"), ghp)),
            "Q16_FIXED": bool(np.array_equal(r.get_tensor("t_q16"), q16)),
        }
        ins_c = inspect_axpkg(p_codecs)
    # 2) conversor streaming Safetensors (denso + MoE) em 2 shards
    shard_dir = work / "shards"
    shard_dir.mkdir(parents=True, exist_ok=True)
    s1 = shard_dir / "model-00001-of-00002.safetensors"
    s2 = shard_dir / "model-00002-of-00002.safetensors"
    write_safetensors(s1, {
        "model.embed_tokens.weight": (rng.integers(-127, 128, size=(128, 64), dtype=np.int8), "I8"),
        "model.layers.0.self_attn.q_proj.weight": (rng.standard_normal((64, 64)).astype(np.float32), "F32"),
        "model.layers.0.input_layernorm.weight": (np.ones(64, dtype=np.float32), "F32"),
    }, metadata={"shard": "1/2"})
    write_safetensors(s2, {
        "model.layers.0.mlp.experts.0.gate_proj.weight": (rng.integers(-127, 128, size=(128, 64), dtype=np.int8), "I8"),
        "model.layers.0.mlp.experts.1.gate_proj.weight": (rng.integers(-127, 128, size=(128, 64), dtype=np.int8), "I8"),
        "model.layers.0.mlp.router.weight": (rng.standard_normal((8, 64)).astype(np.float32), "F32"),
        "lm_head.weight": (rng.integers(-127, 128, size=(128, 64), dtype=np.int8), "I8"),
    }, metadata={"shard": "2/2"})
    out_axpkg = work / "converted_dense_moe.axpkg"
    conv = convert_safetensors_to_axpkg(
        [s1, s2], out_axpkg,
        model={"arch": "hf_stream_test", "layers": 1, "experts": 2},
        tokenizer={"type": "byte_lut", "vocab": ["a", "b", "c"]},
    )
    ins_conv = inspect_axpkg(out_axpkg)
    with AxpkgReader(out_axpkg, max_hot_mib=0.5) as r:
        rr = r.get_tensor("model.embed_tokens.weight")
        st1 = r.cache_stats()
        for e in r.entries:
            _ = r.get_tensor(e["name"])
        for e in r.entries:
            _ = r.get_tensor(e["name"])
        st2 = r.cache_stats()
    # 3) integridade: 1 byte alterado -> SHA-256 global detecta
    tampered = work / "tampered.axpkg"
    shutil.copyfile(out_axpkg, tampered)
    with open(tampered, "r+b") as f:
        f.seek(max(0, out_axpkg.stat().st_size - 64))
        b = f.read(1)
        f.seek(-1, 1)
        f.write(bytes([b[0] ^ 0xFF]))
    tamper_detected = False
    try:
        with AxpkgReader(tampered, max_hot_mib=1.0):
            pass
    except Exception as exc:
        tamper_detected = "SHA-256" in str(exc) or "diverge" in str(exc) or "hash" in str(exc).lower()
    # 4) abliteration cirúrgica + streaming
    W = rng.standard_normal((64, 72)).astype(np.float32)
    direction = rng.standard_normal(64).astype(np.float32)
    W2, stats = abliterate_matrix(W, direction, lam=1.0)
    st_path = work / "ablit_in.safetensors"
    st_out = work / "ablit_out.safetensors"
    write_safetensors(st_path, {
        "model.layers.0.self_attn.o_proj.weight": (W, "F32"),
        "model.layers.0.self_attn.q_proj.weight": (rng.standard_normal((64, 64)).astype(np.float32), "F32"),
        "model.layers.0.mlp.experts.0.down_proj.weight": (rng.standard_normal((64, 32)).astype(np.float32), "F32"),
    })
    rep = abliterate_safetensors_file(st_path, direction, out_path=st_out, lam=1.0)
    return {
        "codecs_roundtrip_ok": codec_ok,
        "codecs_all_ok": all(codec_ok.values()),
        "page_size": ins_c["page_size"],
        "page_alignment_ok": bool(ins_c["data_offset"] % ins_c["page_size"] == 0 and ins_c["data_offset"] > 0),
        "conversion": {
            "tensors": conv["tensors"], "moe_tensors": conv["moe_tensors"],
            "dense_tensors": conv["dense_tensors"], "layers_moe": conv["layers_moe"],
            "codecs": conv["codecs"], "total_size": conv["total_size"],
            "data_offset": conv["data_offset"], "page_size": conv["page_size"],
            "source_bytes": conv["source_bytes"], "sha256": conv["sha256"],
        },
        "lru_reader": {"max_hot_mib": 0.5, "stats_after_1pass": st1, "stats_after_2pass": st2,
                       "evictions_happened": bool(st2.get("evictions", 0) > 0),
                       "hits_happened": bool(st2.get("hits", 10**9) > 0)},
        "tamper_detected": bool(tamper_detected),
        "abliteration": {
            "matrix_shape": list(W.shape), **stats,
            "preserved_pct": stats["orthogonal_energy_preserved_pct"],
            "streaming_file_ok": bool(rep["all_ok"]),
            "streaming_modified": rep["tensors_modified"],
            "streaming_max_residual": rep["max_residual_ratio"],
            "streaming_min_orth_pct": rep["min_orthogonal_energy_preserved_pct"],
        },
    }


def _engine_tests(work: Path) -> Dict[str, Any]:
    from axia_engine.runtime import AxiaEngine, build_toy_transformer_axpkg
    from axia_forge.axpkg import inspect_axpkg, PAGE_SIZE

    model_path = work / "toy_transformer.axpkg"
    build = build_toy_transformer_axpkg(model_path, seed=4004)
    ins = inspect_axpkg(model_path, verify=True, max_hot_mib=4.0)
    eng = AxiaEngine(model_path, max_hot_mib=4.0)
    audit = eng.native.audit
    # equivalência bit-a-bit com referência numpy int64 (prompt "axia")
    prompt = "axia"
    toks = eng.encode(prompt)
    assert eng.decode(toks) == prompt
    eq = True
    max_diff = 0
    per_pos = []
    for pos, tok in enumerate(toks):
        logits = eng.forward(tok, pos)
        ref = eng.reference_forward(tok, pos)
        d = int(np.max(np.abs(logits.astype(np.int64) - ref.astype(np.int64))))
        max_diff = max(max_diff, d)
        eq = eq and d == 0
        per_pos.append({"pos": pos, "token": int(tok), "max_abs_diff": d, "logits_head": [int(v) for v in logits[:4]]})
    cache_after_equiv = eng.reader.cache_stats()
    # geração determinística
    g1 = eng.generate(prompt, max_new_tokens=12, seed=7)
    g2 = eng.generate(prompt, max_new_tokens=12, seed=7)
    deterministic = g1["tokens"] == g2["tokens"]
    # streaming + cancelamento
    ev = threading.Event()
    seen_tokens = 0
    cancelled = False
    for item in eng.generate(prompt, max_new_tokens=32, seed=7, stream=True, cancel_event=ev):
        if item.get("type") == "token":
            seen_tokens += 1
            if seen_tokens >= 3:
                ev.set()
        elif item.get("type") == "done":
            cancelled = bool(item.get("cancelled"))
    # anti-loop: detector de n-gramas repetidos
    anti_loop_detector_ok = bool(eng._detect_loop([5, 9, 5, 9, 5, 9]) and not eng._detect_loop([5, 9, 7, 5, 9, 8]))
    # benchmark
    bench = eng.benchmark(new_tokens=16, repeats=3, seed=11)
    cache_final = eng.reader.cache_stats()
    # modelo aberto real em .cache_models (se houver safetensors) — nunca commitar pesos
    real_shards = sorted(str(p.relative_to(REPO_ROOT)) for p in (REPO_ROOT / ".cache_models").glob("*.safetensors")) if (REPO_ROOT / ".cache_models").exists() else []
    gguf_local = sorted(p.name for p in (REPO_ROOT / ".cache_models").glob("*.gguf")) if (REPO_ROOT / ".cache_models").exists() else []
    eng.close()
    return {
        "axpkg": {"path_name": model_path.name, "total_size": build["total_size"], "tensors": build["tensors"],
                  "data_pages": ins["data_pages"], "page_size": ins["page_size"],
                  "data_offset": ins["data_offset"], "page_alignment_ok": ins["data_offset"] % PAGE_SIZE == 0,
                  "global_sha256": ins["global_sha256"]},
        "native_audit": {k: audit[k] for k in ("asm_lines", "mul_instructions_total", "mul_in_matvec_functions",
                                               "zero_mul_assembly", "zero_mul_matvec", "avx2_ymm_lines",
                                               "vpaddd_mentions", "vpmovsxbd_mentions", "matvec_functions")},
        "equivalence": {"prompt": prompt, "tokens": [int(t) for t in toks], "exact_all": bool(eq),
                        "max_abs_diff": int(max_diff), "positions": per_pos,
                        "cache_after_equiv": cache_after_equiv},
        "generation": {"tokens": g1["tokens"], "text": g1["text"], "deterministic_same_seed": bool(deterministic),
                       "cancelled_after_tokens": int(seen_tokens), "cancelled": bool(cancelled),
                       "anti_loop_detector_ok": anti_loop_detector_ok},
        "benchmark": {"median_ms": bench["median_ms"], "median_tokens_per_s": bench["median_tokens_per_s"],
                      "median_ms_per_token": bench["median_ms_per_token"],
                      "matvec_calls_per_token": bench["matvec_calls_per_token"],
                      "runs": bench["runs"]},
        "lru_final": cache_final,
        "real_open_model": {"safetensors_in_cache_models": real_shards, "gguf_in_cache_models": gguf_local,
                            "note": "GGUF nao e convertido pelo conversor Safetensors; nenhum peso e commitado."},
    }


def run_benchmark(write_outputs: bool = True) -> Dict[str, Any]:
    BUILD.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="exp016_", dir=str(BUILD)))
    try:
        forge = _forge_tests(work)
        engine = _engine_tests(work)
        res = {
            "exp": "EXP-016", "run": "run_01", "forge_engine": "Axia-Forge .axpkg v1 + Axia Engine C/AVX2 0-MUL",
            "forge": forge, "engine": engine,
            "summary": {
                "mul_instructions_total": engine["native_audit"]["mul_instructions_total"],
                "mul_in_matvec_functions": engine["native_audit"]["mul_in_matvec_functions"],
                "zero_mul_assembly": engine["native_audit"]["zero_mul_assembly"],
                "codecs_all_ok": forge["codecs_all_ok"],
                "page_alignment_ok": forge["page_alignment_ok"] and engine["axpkg"]["page_alignment_ok"],
                "abliteration_residual": forge["abliteration"]["residual_ratio"],
                "abliteration_orth_pct": forge["abliteration"]["orthogonal_energy_preserved_pct"],
                "lru_hits": forge["lru_reader"]["stats_after_2pass"].get("hits", 0),
                "lru_evictions": forge["lru_reader"]["stats_after_2pass"].get("evictions", 0),
                "engine_equivalent_exact": engine["equivalence"]["exact_all"],
                "engine_median_tokens_per_s": engine["benchmark"]["median_tokens_per_s"],
                "engine_median_ms_per_token": engine["benchmark"]["median_ms_per_token"],
            },
        }
        if write_outputs:
            write_outputs_files(res)
        return res
    finally:
        shutil.rmtree(work, ignore_errors=True)


def write_outputs_files(res: Dict[str, Any]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "resultado_exp016_run_01.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    s = res["summary"]
    with open(OUT / "resumo_exp016_run_01.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["metrica", "valor"])
        for k in ("mul_instructions_total", "mul_in_matvec_functions", "zero_mul_assembly", "codecs_all_ok",
                  "page_alignment_ok", "abliteration_residual", "abliteration_orth_pct", "lru_hits",
                  "lru_evictions", "engine_equivalent_exact", "engine_median_tokens_per_s",
                  "engine_median_ms_per_token"):
            w.writerow([k, s[k]])
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(1, 2, figsize=(10, 4))
        runs = res["engine"]["benchmark"]["runs"]
        ax[0].bar([f"run {i+1}" for i in range(len(runs))], [r["ms"] for r in runs], color="#38BDF8")
        ax[0].set_title("Axia Engine nativo 0-MUL: latência (16 tokens)")
        ax[0].set_ylabel("ms")
        ax[0].grid(alpha=0.3, axis="y")
        labels = ["hits", "misses", "evictions", "pages"]
        st = res["forge"]["lru_reader"]["stats_after_2pass"]
        vals = [st.get("hits", 0), st.get("misses", 0), st.get("evictions", 0), st.get("pages_loaded", 0)]
        ax[1].bar(labels, vals, color="#5EEAD4")
        ax[1].set_title("AxpkgReader LRU (max_hot_mib=0.5)")
        ax[1].grid(alpha=0.3, axis="y")
        fig.tight_layout()
        fig.savefig(OUT / "exp016_engine_axpkg_lru.png", dpi=130)
        plt.close(fig)
    except Exception:
        pass


if __name__ == "__main__":
    import os
    r = run_benchmark()
    print(json.dumps(r["summary"], ensure_ascii=False))
