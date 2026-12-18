"""Smoke tests da EXP-004 (Axia-Seed / Portão 5)."""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

EXP_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = EXP_DIR.parents[1]
for _p in (
    str(EXP_DIR / "src"),
    str(REPO_ROOT / "experimentos" / "EXP-003-memoria-verbatim-delta" / "src"),
):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from portao_logistic import LogisticGate
from symbolic_judge import (
    ABSTAIN, verify_ancestry, verify_state, verify_patch_sandbox,
)
from dbsp_bitemporal import DBSPStateEngine
from taint_guard import TaintGuard
from phase5_tasks import make_patch_tasks, load_real_graphs, sample_hierarchy_pairs


def test_logistic_gate_calibration_and_decision():
    rng = np.random.default_rng(0)
    X = np.vstack([rng.normal(-2.0, 0.6, size=(200, 6)), rng.normal(2.0, 0.6, size=(200, 6))])
    y = np.array([0] * 200 + [1] * 200)
    gate = LogisticGate().fit(X, y)
    cal = gate.calibrate_threshold(gate.predict_proba(X), y, target_precision=0.99, min_coverage=0.65)
    assert cal["coverage"] >= 0.65 and cal["precision"] >= 0.98
    pred, conf, accept = gate.decide(X)
    assert accept.mean() >= 0.65
    assert float((pred[accept] == y[accept]).mean()) >= 0.98
    assert ((conf >= gate.tau) == accept).all()


def test_symbolic_judge_verifies_ast_state_and_sandbox_or_abstains():
    # grafo real pequeno: 0 -> 1 -> 2 e 0 -> 3
    anc = np.zeros((4, 4), dtype=bool)
    anc[0, 1] = anc[0, 2] = anc[0, 3] = anc[1, 2] = True
    tree = SimpleNamespace(n_nodes=4, anc_matrix=anc, parent=np.array([-1, 0, 1, 0]))
    trees = {"ast": tree}
    assert verify_ancestry(trees, "ast", 0, 2)["answer"] is True
    assert verify_ancestry(trees, "ast", 2, 0)["answer"] is False
    # cross-graph / invalidos -> abstencao explicita
    r_cross = verify_ancestry(trees, "ast", 0, 2, u_graph="ast", v_graph="dag")
    assert r_cross["answer"] == ABSTAIN
    r_bad = verify_ancestry(trees, "ast", -1, 2)
    assert r_bad["answer"] == ABSTAIN
    # estado via DBSP + TaintGuard
    eng = DBSPStateEngine()
    guard = TaintGuard()
    eng.apply_delta([eng.make_fact_action("cfg.a", "V1", 1)])
    assert verify_state(eng, "cfg.a")["answer"] == "V1"
    assert verify_state(eng, "cfg.ghost")["answer"] == ABSTAIN
    assert guard.submit_fact(eng, "cfg.a", "POISON", 2, "untrusted")["blocked"] is True
    assert guard.submit_fact(eng, "ext.claim", "CLAIM", 3, "untrusted")["blocked"] is False
    assert verify_state(eng, "ext.claim")["answer"] == ABSTAIN
    # patch real em sandbox
    good = {"code": "def f(x):\n    return x + 1\n", "test_inputs": [-1, 0, 2], "expected_outputs": [0, 1, 3]}
    bad = {"code": "def f(x):\n    return x - 1\n", "test_inputs": [-1, 0, 2], "expected_outputs": [0, 1, 3]}
    synth = {"code": "def f(x)\n    return x\n", "test_inputs": [0], "expected_outputs": [0]}
    assert verify_patch_sandbox(good)["answer"] is True
    assert verify_patch_sandbox(bad)["answer"] is False
    assert verify_patch_sandbox(synth)["answer"] is False
    assert verify_patch_sandbox({"code": "", "test_inputs": [], "expected_outputs": []})["answer"] == ABSTAIN


def test_cortex_q16_v4_encoding_features_and_task_generator():
    from cortex_features import load_cortex, patch_features, hierarchy_features
    graphs = load_real_graphs()
    assert graphs["ast"]["n_nodes"] == 800 and graphs["dag"]["n_nodes"] == 600
    router, c = load_cortex()
    yq = router.encode_static(graphs["ast"]["features"])
    assert yq.shape == (800, 32) and yq.dtype == np.int32
    pairs = sample_hierarchy_pairs(graphs["ast"], 64, seed=123)
    assert len(pairs) == 64 and sum(p[2] for p in pairs) == 32
    u = np.array([p[0] for p in pairs]); v = np.array([p[1] for p in pairs])
    feats = hierarchy_features(yq, u, v, c)
    assert feats.shape[0] == 64 and np.isfinite(feats).all()
    tasks = make_patch_tasks(20, seed=555)
    assert len(tasks) == 20 and sum(t["label"] for t in tasks) == 10
    pf = patch_features(router, [t["code"] for t in tasks[:8]])
    assert pf.shape[0] == 8 and np.isfinite(pf).all()
