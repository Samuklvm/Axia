"""Testes do Axia Engine nativo C/AVX2 0-MUL e integração (EXP-016)."""
from __future__ import annotations

import json
import subprocess
import sys
import threading
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from axia_engine.runtime import (  # noqa: E402
    AxiaEngine, audit_assembly, build_native_kernel, build_toy_transformer_axpkg,
)


def test_kernel_nativo_assembly_zero_mul_e_avx2():
    audit = build_native_kernel()
    assert audit["zero_mul_assembly"] is True
    assert audit["mul_instructions_total"] == 0
    assert audit["mul_in_matvec_functions"] == 0 and audit["zero_mul_matvec"] is True
    assert audit["asm_lines"] > 1000
    assert audit["avx2_ymm_lines"] > 0
    # auditoria independente do .s
    again = audit_assembly(audit["asm_path"])
    assert again["mul_instructions_total"] == 0


def test_engine_forward_equivalente_referencia_streaming_cancelamento_e_antiloop(tmp_path):
    p = tmp_path / "toy.axpkg"
    info = build_toy_transformer_axpkg(p, seed=123)
    with AxiaEngine(p, max_hot_mib=1.0) as eng:
        assert eng.V == 64 and eng.D == 64 and eng.L == 2 and eng.H == 4 and eng.KVH == 2 and eng.F == 128
        toks = eng.encode("axia")
        assert eng.decode(toks) == "axia"
        for pos, tok in enumerate(toks):
            logits = eng.forward(tok, pos)
            ref = eng.reference_forward(tok, pos)
            assert logits.shape == (64,) and logits.dtype == np.int32
            assert np.array_equal(logits, ref), f"divergência na posição {pos}"
        # LRU respeita o limite
        st = eng.reader.cache_stats()
        assert st["hot_bytes"] <= st["max_hot_pages"] * st["page_size"]
        # geração determinística/anti-loop
        g1 = eng.generate("axia", max_new_tokens=6, seed=9)
        g2 = eng.generate("axia", max_new_tokens=6, seed=9)
        assert g1["tokens"] == g2["tokens"] and len(g1["tokens"]) == 6
        assert g1["tokens_per_s"] > 0 and g1["elapsed_ms"] > 0
        assert eng._detect_loop([4, 7, 4, 7, 4, 7]) is True
        assert eng._detect_loop([1, 2, 3, 4, 5, 6]) is False
        # streaming + cancelamento reais
        ev = threading.Event()
        pieces = []
        last = None
        for item in eng.generate("axia", max_new_tokens=20, seed=9, stream=True, cancel_event=ev):
            if item.get("type") == "token":
                pieces.append(item["piece"])
                if len(pieces) == 2:
                    ev.set()
            else:
                last = item
        assert last is not None and last["cancelled"] is True
        assert len(pieces) >= 2 and last["text"] == "".join(str(x) for x in last["text"])
        # pulo de contexto além de max_seq é bloqueado
        try:
            eng.forward(0, 9999)
            raised = False
        except ValueError:
            raised = True
        assert raised is True
    assert info["tensors"] == 21


def test_cli_forge_inspect_e_engine_benchego(tmp_path):
    p = tmp_path / "toy.axpkg"
    build_toy_transformer_axpkg(p, seed=5)
    r = subprocess.run([sys.executable, "-m", "axia_lang", "forge", "inspect", str(p)],
                       cwd=str(REPO_ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    assert r.returncode == 0, r.stderr
    data = json.loads(r.stdout)
    assert data["magic"] == "AXPK\\x01" and data["tensors"] == 21 and data["page_size"] == 262144
    r2 = subprocess.run([sys.executable, "-m", "axia_lang", "engine", "bench", str(p), "--tokens", "2", "--repeats", "1"],
                        cwd=str(REPO_ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    assert r2.returncode == 0, r2.stderr
    b = json.loads(r2.stdout)
    assert b["native_audit"]["mul_instructions_total"] == 0 and b["median_tokens_per_s"] > 0
    # registro.ax anuncia o motor nativo
    reg = (REPO_ROOT / "aria" / "core" / "registro.ax").read_text(encoding="utf-8")
    assert "engine=axia_engine_native" in reg and "axpkg=v1" in reg and "EXP-016" in reg
