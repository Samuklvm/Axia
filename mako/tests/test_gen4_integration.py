"""Axia Geração 4 integrada ao registro.ax e à Mako (EXP-017..EXP-022)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
MAKO_DIR = REPO_ROOT / "mako"


def test_registro_ax_integra_geracao4_com_5_slots_e_catalogo():
    from axia_lang.parser import parse_file
    from axia_lang.runtime import run_program

    prog = parse_file(MAKO_DIR / "core" / "registro.ax")
    val, rt = run_program(prog, workdir=REPO_ROOT, entry="verificar_integracao_gen4")
    rt.close()
    out = str(val)
    assert "INTEGRACAO_GEN4=OK" in out
    # 5 slots preservados
    for slot in ("[cortex] axia_q16_v6", "[reasoner] llama_server_lazy", "[memoria] verbatim_delta_dbsp",
                 "[codec] ghp_banach_v1", "[ferramentas] busca_web_untrusted"):
        assert slot in out, slot
    # módulos Gen-4 registrados nos contratos
    for token in (
        "gen4=bloom_int8_web_lt2ms,logodds_td_copyaware,az_nullgraph_v1",
        "gen4=ltx_hoare_v1,plexus_proof_v1,az_nullgraph_v1,kan_efe_v1,cic_hankel_v1,fovea_rvq_v1,mls_diode_v1,axia_vcode_zero",
        "gen4=hive_crdt_immuno_v1,kan_efe_dialectic_v1,cic_hankel_rg_10m_v1,bt_profile_132b",
        "gen4=axia_vcode_zero,mls_diode_cell64b20ms,fovea_wcag_lut_1536b,bt_profile_132b",
        "gen4=plexus_proof_v1,hive_crdt_immuno_v1,kan_efe_dialectic_v1",
    ):
        assert token in out, token
    # catálogo das 8 arquiteturas + enablers
    for token in ("LTX-Hoare + Plexus-proof", "Bloom-4-gram INT8", "bloom_int8_web_lt2ms", "Copy-Aware LogOdds-TD",
                  "AZ-NullGraph", "Hive-CRDT-Immuno", "Kan-EFE-Dialectic", "Bradley-Terry ortogonal 132 B",
                  "CIC-Hankel-RG", "MLS-Diode-QUIC", "Fovea-RVQ-Aegis + Axia-VCode-Zero", "200.0 MiB",
                  "EXP-017", "EXP-018", "EXP-019", "EXP-020", "EXP-021", "EXP-022"):
        assert token in out, token


def test_theory_gen4_e_experimentos_017_a_022_presentes():
    doc = (REPO_ROOT / "docs" / "teoria" / "09_arquitetura_axia_geracao4.md").read_text(encoding="utf-8")
    for token in ("200,0 MiB", "LTX-Hoare", "Plexus-⊢", "AZ-NullGraph", "Hive-CRDT-Immuno",
                  "Kan-EFE-Dialectic", "CIC-Hankel-RG", "MLS-Diode-QUIC", "Fovea-RVQ-Aegis", "Axia-VCode-Zero",
                  "EXP-017", "EXP-018", "EXP-019", "EXP-020", "EXP-021", "EXP-022", "64 B", "20 ms", "132 B", "1,5 KiB"):
        assert token in doc, token
    for name in ("EXP-017-ltx-hoare-e-plexus-proof", "EXP-018-az-nullgraph-fisher", "EXP-019-hive-crdt-immuno",
                 "EXP-020-kan-efe-dialectic", "EXP-021-cic-hankel-rg", "EXP-022-mls-diode-fovea-vcode-zero"):
        d = REPO_ROOT / "experimentos" / name
        assert d.is_dir() and (d / "conclusao.md").is_file()
        assert list((d / "resultados" / "run_01").glob("*.json")), name
        assert list((d / "resultados" / "run_01").glob("*.csv")), name
        assert list((d / "resultados" / "run_01").glob("*.png")), name
        assert list((d / "src").glob("test_exp*.py")), name
    # registro estático do contrato do reasoner também menciona o motor nativo
    reg = (MAKO_DIR / "core" / "registro.ax").read_text(encoding="utf-8")
    assert "engine=axia_engine_native" in reg and "gen4=ltx_hoare_v1" in reg
