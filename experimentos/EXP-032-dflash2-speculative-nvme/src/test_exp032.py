"""Testes offline do EXP-032 — DFlash2 especulação lossless sobre MX4Engine paginado 256 KiB."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
SRC_DIR = Path(__file__).resolve().parent
for p in (str(ROOT), str(SRC_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import run_exp032 as R  # noqa: E402


def test_exp032_artefatos_run01_lossless_e_gates():
    out = R.OUT01
    d = json.loads((out / "resultado_exp032_run_01.json").read_text(encoding="utf-8"))
    s = d["summary"]
    assert d["ok"] is True and s["all_gates_ok"] is True
    assert s["prompts_total"] == 3 and s["configs_depths"] == [4, 8, 16]
    assert s["zero_divergencias_greedy"] is True and s["divergencias_total"] == 0
    assert s["sampling_rejection_exato"] is True
    ex = s["sampling_exactness"]
    assert ex["ok"] is True and ex["max_abs_err"] < 0.03 and ex["target_probs_top_p_ok"] is True
    for k in ("tau_medio_K4", "tau_medio_K8", "tau_medio_K16"):
        assert s[k] > 1.0
    for k in ("speedup_tok_s_K4", "speedup_tok_s_K8", "speedup_tok_s_K16"):
        assert s[k] > 1.0
    for k in ("reducao_paginas_K4", "reducao_paginas_K8", "reducao_paginas_K16"):
        assert s[k] > 1.0
    assert s["melhor_K"] in (4, 8, 16)
    assert s["rss_limite_200mib_ok"] is True and s["rss_pico_mb_max"] <= 200.0
    assert s["zero_mul_assembly"] is True
    assert s["projecao_perfil_c"]["fator_reducao_paginas_por_token_K16"] > 1.0
    for row in d["prompts"]:
        assert row["divergencias_por_K"] == {"4": 0, "8": 0, "16": 0}
        for k in ("4", "8", "16"):
            rec = row["dflash2"][k]
            assert rec["divergencias_greedy"] == 0
            assert rec["zero_mul_assembly"] is True
            assert rec["tok_s_decode"] > 0 and rec["reducao_paginas_por_token"] > 1.0
            assert rec["rss_pico_mb"] <= 200.0
        assert row["baseline_1a1"]["zero_mul_assembly"] is True
    for fn in ("resumo_exp032_run_01.csv", "exp032_dflash2_speculative.png", "conclusao.md"):
        assert (out / fn).exists() and (out / fn).stat().st_size > 50
    assert (R.EXP_DIR / "conclusao.md").exists()


def test_exp032_drafter_e_rejection_sampling_unitarios():
    from axia_engine import dflash2_speculative as DF
    dr = DF.NGramDrafter(max_order=4)
    seq = [1, 2, 3, 4, 1, 2, 3, 4, 1]
    drafts = dr.draft(seq, 3, mode="greedy")
    assert len(drafts) == 3 and [t for t, _ in drafts][:2] == [2, 3]
    q = dr.next_distribution(seq)
    assert abs(sum(q.values()) - 1.0) < 1e-9 and 2 in q
    # top-p e rejection sampling exato (Leviathan et al.)
    logits = np.log(np.array([0.2, 0.3, 0.5]))
    p = DF.target_probs_from_logits(logits, temperature=1.0, top_p=1.0)
    assert abs(float(p.sum()) - 1.0) < 1e-9
    rng = np.random.default_rng(32032)
    qd = {0: 0.15, 1: 0.35, 2: 0.50}
    counts = np.zeros(3)
    for _ in range(3000):
        d = int(rng.choice(3, p=[qd[0], qd[1], qd[2]]))
        ok, corr = DF.rejection_sample_check(p, d, qd, rng)
        counts[d if ok else int(corr)] += 1
    assert float(np.max(np.abs(counts / 3000.0 - p))) < 0.045
