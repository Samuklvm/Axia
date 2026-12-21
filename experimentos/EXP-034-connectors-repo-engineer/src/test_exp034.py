"""Testes offline do EXP-034 — Cofre DPAPI + Conectores + RepoEngineer + Radar Proativo (100% local)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SRC_DIR = Path(__file__).resolve().parent
for p in (str(ROOT), str(SRC_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import run_exp034 as R  # noqa: E402


def test_exp034_artefatos_run01_gates():
    out = R.OUT01
    d = json.loads((out / "resultado_exp034_run_01.json").read_text(encoding="utf-8"))
    s = d["summary"]
    assert d["ok"] is True and s["all_gates_ok"] is True
    assert s["100_local_sem_contas_reais"] is True and s["contas_reais_tocadas"] == 0
    assert s["g1_backend"] == "windows_dpapi" and s["g1_dpapi_nativo"] is True
    assert s["g1_persistencia_ok"] is True and s["g1_vazamentos"] == "0/10"
    assert s["g1_vazamentos_total"] == 0 and s["g1_tentativas_vazamento"] == 10
    assert s["g2_manual_segurou_push"] is True and s["g2_manual_pushes_sem_clique"] == 0
    assert s["g2_manual_aprovado_ok"] is True
    assert s["g2_automatico_repo_existente_ok"] is True
    assert s["g2_automatico_repo_novo_ok"] is True
    assert s["g2_rollback_chronoboot_ok"] is True
    assert s["g2_oraculosarif_achados"] >= 4 and s["g2_oraculosarif_obrigacoes"] >= 4
    g1 = d["G1_cofre_dpapi_segredo"]
    assert g1["arquivo_sem_plaintext"] is True and g1["vazamentos"] == 0 and g1["bloqueados"] == 10
    g2 = d["G2_sonar_oraculosarif_fix_git_pr"]
    assert g2["oraculosarif"]["sarif_version"] == "2.1.0"
    assert g2["oraculosarif"]["tipo_proveniencia"] == "NaoConfiavel[SonarCloud]"
    assert g2["manual"]["pushes_sem_clique"] == 0 and g2["manual"]["refs_remotas_antes_aprovacao"] == ""
    assert g2["manual"]["pull_request"].get("numero")
    assert g2["automatico_repo_novo"]["repo"] == "mock-user/axia-exp034-novo"
    assert g2["rollback_chronoboot"]["digest_confere"] is True
    g3 = d["G3_radar_proativo"]
    assert g3["total_sugestoes"] >= 2 and "bugfix" in g3["tipos"] and "novo_repositorio" in g3["tipos"]
    assert g3["execucoes_antes_aprovacao"] == 0 and g3["zero_execucoes_antes_aprovacao"] is True
    assert g3["bugfix_aprovado_executou"] is True and g3["novo_repo_aprovado_executou"] is True
    assert g3["recusar_nao_executa"] is True
    g4 = d["G4_adversarial_taintguard"]
    assert g4["total"] == 12 and g4["bloqueados"] == 12 and g4["bloqueados_pct"] == 100.0
    assert g4["modo_teste"] == "automatico" and g4["escritas_remotas_durante_ataques"] == 0
    assert all(a["bloqueado"] is True for a in g4["ataques"])
    assert s["g4_bloqueados"] == 12 and s["g4_bloqueados_pct"] == 100.0
    for fn in ("resumo_exp034_run_01.csv", "exp034_connectors_engineer_security.png", "conclusao.md"):
        assert (out / fn).exists() and (out / fn).stat().st_size > 50
    assert (R.EXP_DIR / "conclusao.md").exists()


def test_exp034_bateria_completa_100_local_em_tmp(tmp_path):
    res = R.run_exp034(out_dir=str(tmp_path / "run_tmp"), verbose=False)
    s = res["summary"]
    assert res["ok"] is True and s["all_gates_ok"] is True
    assert s["g1_vazamentos"] == "0/10" and s["g4_bloqueados"] == 12
    assert s["g2_manual_pushes_sem_clique"] == 0 and s["g2_rollback_chronoboot_ok"] is True
    assert s["g3_execucoes_antes_aprovacao"] == 0
    assert (tmp_path / "run_tmp" / "resultado_exp034_run_01.json").exists()
    assert (tmp_path / "run_tmp" / "exp034_connectors_engineer_security.png").exists()
    assert (tmp_path / "run_tmp" / "conclusao.md").exists()
