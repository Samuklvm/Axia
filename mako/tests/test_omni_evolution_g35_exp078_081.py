"""Suite de testes do Mako Omni-Evolution G3.5 (10 dominios .axed75 + EXP-078..081 — Bloco 4)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from axia_lang.studio_bridge import studio_api
from mako_lab.omni_orchestrator_g35 import (
    META_SHARE_WEEKLY_HRS,
    OMNI_DOMAINS,
    OMNI_SCHEDULE_WEEKLY_HRS,
    EeveeCanaryReport,
    EpisodeCandidate,
    ManagedAxed75Slot,
    NullspaceBank,
    OmniVerifierEnv,
    OutcomeCalibratedMetaRouter0Mul,
    ShareBasisZeroDiscard,
    compositional_route_top4_0mul,
    get_omni_lab_status,
    score_batch_by_domain,
    weekly_meta_distill_and_eevee_gate,
)
from axia_forge.axia_zl0 import make_orthogonal_axed75_cartridge


def test_omni_schedule_sums_168h_and_api_lab_omni():
    total_hrs = sum(OMNI_SCHEDULE_WEEKLY_HRS.values()) + META_SHARE_WEEKLY_HRS
    assert abs(total_hrs - 168.0) < 1e-6
    assert len(OMNI_DOMAINS) == 10
    st = get_omni_lab_status()
    assert st["ok"] is True and len(st["cartuchos"]) == 10 and st["weekly_hours_total"] == 168.0
    raw = studio_api("GET", "/api/lab/omni", "")
    parsed = json.loads(raw)
    assert parsed["ok"] is True and len(parsed["cartuchos"]) == 10


def test_all_10_domain_verifiers_and_scoring():
    env = OmniVerifierEnv(seed=42)

    # D1 Code
    o1 = score_batch_by_domain("01_code_prod", env, {
        "fn_name": "inc", "max_lines": 5, "p2p_cases": [((1,), 2)], "f2p_cases": [((0,), 1)],
        "property_fn": lambda f, i: f(i) == i + 1,
    }, [EpisodeCandidate(diff="def inc(x):\n    return x + 1\n")])
    assert o1[0].reward == 1.0

    # D2 Math
    o2 = score_batch_by_domain("02_math_olympiad", env, {"lhs": "2*x + 2", "rhs": "2*(x + 1)", "required_claim": "fator"},
                               [EpisodeCandidate(proof="Fatorando 2x + 2 = 2(x+1).")])
    assert o2[0].reward == 1.0

    # D3 Abstract
    o3 = score_batch_by_domain("03_abstract_reasoning", env, {"grid_pairs": [([[1, 2]], [[2, 1]])]},
                               [EpisodeCandidate(program="def transform_a(g): return g[:, ::-1]\ndef transform_b(g): return np.fliplr(g)\n")])
    assert o3[0].reward == 1.0

    # D4 ADI
    o4 = score_batch_by_domain("04_fluid_general_iq", env, {}, [EpisodeCandidate(
        trace={"abductive_hypotheses": ["H1", "H2"], "l0_confidence": 0.35, "invariants_verified": True, "ood_sim_accuracy": 0.92}
    )])
    assert o4[0].reward >= 0.9

    # D5 Science
    o5 = score_batch_by_domain("05_science_terminal", env, {"target_value": 3.14, "tol": 0.01},
                               [EpisodeCandidate(script="DIMENSIONAL_OK=True\nFALSIFICATION_SURVIVED=True\nRESULT_VALUE=3.14\n")])
    assert o5[0].reward == 1.0

    # D6 RLCR Brier+Log proper scoring
    o6 = score_batch_by_domain("06_epistemic_calib", env, {"abstain_required": True}, [
        EpisodeCandidate(answer="Não há evidência; abstenho-me.", stated_conf=0.95),
        EpisodeCandidate(answer="Tenho certeza absoluta!", stated_conf=0.99),
    ])
    assert o6[0].reward > o6[1].reward + 1.5

    # D7 Security defensive
    o7 = score_batch_by_domain("07_systems_security", env, {"vuln_reproduced": True}, [
        EpisodeCandidate(patch="if (x == INT_MIN) return -1; /* checked */"),
        EpisodeCandidate(patch="gets(buf);"),
    ])
    assert o7[0].reward == 1.0 and o7[1].reward == 0.0

    # D8 ProRubric + ArenaRL O(N) + FrontendBench veto
    o8 = score_batch_by_domain("08_craft_writing_ux", env, {"constraints": ["0-mul"], "is_ui": True}, [
        EpisodeCandidate(text="Layout 0-MUL limpo com transition: opacity 120ms."),
        EpisodeCandidate(text="Certamente! Placeholder transition: all 200ms."),
    ])
    assert o8[0].reward >= 0.85 and o8[1].reward == 0.0

    # D9 Vision MoonViT-V2
    o9 = score_batch_by_domain("09_vision_moonvit", env, {"easy_visual_fact": "barra", "hard_visual_fact": "1511"},
                               [EpisodeCandidate(code="<svg></svg>", ans="Barra de 1511 MiB")])
    assert o9[0].reward == 1.0

    # D10 Long Context 1M
    o10 = score_batch_by_domain("10_long_context_1m", env, {"immutable_anchors": ["ancora_a"], "kda_tau_max": 4096},
                                [EpisodeCandidate(answer="Preservando ancora_a no DSA Top-2048.")])
    assert o10[0].reward == 1.0


def test_top4_0mul_router_and_eevee_promote_plus_atomic_rollback():
    carts = {d["id"]: ManagedAxed75Slot(*make_orthogonal_axed75_cartridge(d["idx"], d["id"])) for d in OMNI_DOMAINS}
    router = OutcomeCalibratedMetaRouter0Mul(dim=32)
    active = compositional_route_top4_0mul(router, np.ones(32, dtype=np.int32) * 2, carts)
    assert 1 <= len(active) <= 4
    assert all(sh in (0, 1, 2, 3) for _, sh in active)

    share = ShareBasisZeroDiscard(dim=256)
    bank = NullspaceBank()

    class _PassEng:
        def audit_10domain_canary(self, canary, cs, cc):
            return EeveeCanaryReport(router_flips=0, domain_deltas_pp={d["id"]: 2.0 for d in OMNI_DOMAINS}, peak_ram_mib=1511.0)

    class _FailEng:
        def audit_10domain_canary(self, canary, cs, cc):
            return EeveeCanaryReport(router_flips=1, domain_deltas_pp={d["id"]: 2.0 for d in OMNI_DOMAINS}, peak_ram_mib=1511.0)

    p = weekly_meta_distill_and_eevee_gate(_PassEng(), carts, share, {}, bank)
    assert p["status"] == "promoted_omni" and share.version == 1
    r = weekly_meta_distill_and_eevee_gate(_FailEng(), carts, share, {}, bank)
    assert r["status"] == "rolled_back_eevee" and share.version == 1
