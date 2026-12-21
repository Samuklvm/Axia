"""E2E v0.6.6 — Operação Endurecimento Total (G1/G2/G3 do EXP-036 + regressões críticas).

Cobre: versão/notas/READMEs/EXP-036, forja streaming real (artefato G1 + páginas/resume no
test_forge_v066_block1), MX4Engine integrado/GatedDSA/KDA/DuoRate/HotCold, DBSP persistente,
ChronoBoot/rewind, anexos, threads/Duet/forge job, Mesh rate-limit/identidade e CIM real.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def test_v066_versao_notas_readmes_radiografia_e_exp036_3_de_3():
    import aria
    import axia_lang
    from axia_lang.stdlib import sistema
    assert axia_lang.__version__ == "0.6.6" and aria.__version__ == "0.6.6"
    assert sistema.AXIA_VERSION == "0.6.6" and sistema.versao() == "0.6.6"
    assert 'version = "0.6.6"' in (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    notes = (REPO_ROOT / "docs" / "RELEASE_NOTES_v0.6.6.md").read_text(encoding="utf-8")
    for lang in ("pt", "en", "zh-CN", "ja"):
        assert f"<!-- lang:{lang} -->" in notes and f"<!-- /lang:{lang} -->" in notes
        i0 = notes.index(f"<!-- lang:{lang} -->"); i1 = notes.index(f"<!-- /lang:{lang} -->", i0)
        sec = notes[i0:i1]
        assert "v0.6.6" in sec and "EXP-036" in sec, lang
    for tok in ("EXP-036", "SC-SLBF-Delta", "MXFP6", "0-MUL", "Split", "72 GiB", "KDA", "BLAKE3",
                "NVMe", "SATA", "200 MiB", "forge-local-k31", "resume", "Hugging Face"):
        assert tok in notes, tok
    for f in ("README.md", "README.en.md", "README.zh-CN.md", "README.ja.md"):
        txt = (REPO_ROOT / f).read_text(encoding="utf-8")
        for tok in ("v0.6.6", "RELEASE_NOTES_v0.6.6.md", "EXP-036", "forge-local-k31", "--layers 19-23", "--storage-mode split"):
            assert tok in txt, (f, tok)
    assert (REPO_ROOT / "docs" / "radiografia_auditoria_v065.md").stat().st_size > 50000
    diario = (REPO_ROOT / "docs" / "diario_pesquisa.md").read_text(encoding="utf-8")
    assert "Sessão #34" in diario and "EXP-036" in diario and "v0.6.6" in diario
    rel = (REPO_ROOT / "docs" / "relatorio_auditoria_completa_axia.md").read_text(encoding="utf-8")
    assert "25." in rel and "EXP-036" in rel and "v0.6.6" in rel
    # EXP-036 run_01: 3/3 e métricas críticas medidas
    exp = REPO_ROOT / "experimentos" / "EXP-036-hardening-real-forge-v066" / "resultados" / "run_01"
    d = json.loads((exp / "resultado_exp036_run_01.json").read_text(encoding="utf-8"))
    s = d["summary"]
    assert d["ok"] is True and s["all_gates_ok"] is True and s["gates_ok"] == "3/3"
    assert s["gates_pass"] == ["G1", "G2", "G3"]
    assert s["g1_zero_fallback_sintetico"] is True and s["g1_resume_detectou_corrupcao"] is True
    assert s["g1_ram_pico_mb"] <= 6.0 * 1024.0 and s["g1_paginas_validas_pct"] == 100.0
    assert s["g2_chat_ok"] is True and s["g2_motor_axia_mx4_0mul"] is True
    assert s["g2_rss_limite_200mib_ok"] is True and s["g2_rss_pico_mb"] <= 200.0 and s["g2_pool_threads"] <= 2
    assert s["g2_gated_dsa_zero_mul"] is True and s["g2_gated_dsa_precisao_max_diff"] <= 1e-9
    assert s["g2_kda_binario_ok"] is True and s["g2_hotcold_medicao_real"] is True
    assert s["g3_cim_real_ok"] is True and s["g3_cim_fallback_usado"] is False
    assert s["g3_dbsp_persistente"] is True and s["g3_mesh_lockout_fingerprint"] is True
    assert s["g3_status_limite_50ms_ok"] is True and s["g3_status_max_ms"] < 50.0
    for fn in ("resultado_exp036_run_01.json", "resumo_exp036_run_01.csv",
               "exp036_hardening_real_forge_v066.png", "conclusao.md"):
        assert (exp / fn).exists() and (exp / fn).stat().st_size > 50
    # conclusões raiz vazias preenchidas (B-01) sem tocar resultados
    for e in ("EXP-007", "EXP-009", "EXP-010", "EXP-011", "EXP-012", "EXP-013", "EXP-014", "EXP-015", "EXP-030", "EXP-031"):
        c = next((REPO_ROOT / "experimentos").glob(e + "*")) / "conclusao.md"
        assert c.exists() and c.stat().st_size > 200, e
    # .gitignore cobre artefatos Split/estado
    gi = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    for pat in ("*.axpkg.hot", "*.axpkg.cold", "forge.state", "*.dll", "*.bin", "*.incomplete"):
        assert pat in gi, pat


def test_v066_runtime_gateddsa_kda_duorate_hotcold_e_auditoria_mul_div(tmp_path, monkeypatch):
    from axia_forge import local_forge_k31 as LF
    from axia_engine import axpkg_v65_runtime as RT, assembly_audit as AA
    monkeypatch.setenv("AXIA_STORAGE_CONFIG", str(tmp_path / "storage.json"))
    # GatedDSA 0-MUL por shift-add (AST) + precisão exata
    aud = RT.auditar_gated_dsa_zero_mul()
    assert aud["mul_ops"] == 0 and aud["div_ops"] == 0 and aud["zero_mul"] is True
    dsa = RT.GatedDSATop2048()
    scores = [float(i % 97) for i in range(4096)]
    gates = [1.0 if i % 2 == 0 else 0.1 for i in range(4096)]
    sel = dsa.selecionar(scores, gates)
    ref = sorted([scores[i] * gates[i] for i in range(4096)], reverse=True)[:2048]
    got = sorted([scores[i] * gates[i] for i in sel["indices"]], reverse=True)
    assert sel["zero_mul_gate"] is True and abs(got[-1] - ref[-1]) <= 1e-9
    # KDA binário preserva zeros finais
    kda = RT.KDAPagedState(tmp_path / "kda.bin", n_states=4, state_bytes=4096)
    payload = b"\x01\x02\x00\x00\xff\x00"
    kda.escrever(1, payload, b"anchor")
    assert kda.ler(1, b"anchor")["dados"] == payload
    # DuoRate absoluto
    blob = RT.DuoRatePrefixReader.construir({"a": b"A" * 50, "b": b"B" * 50, "c": b"C" * 10})
    rd = RT.DuoRatePrefixReader(blob)
    assert rd.ler_prefixo(50)["lido_bytes"] == 50 and rd.ler_prefixo(1000)["lido_bytes"] == 110
    assert rd.ler_prefixo(50)["lido_bytes"] == 50 and rd.ler_prefixo(50)["modo"] == "absoluto"
    # HotColdSplitReader: pool persistente + medição real sequencial vs paralela
    src = tmp_path / "src"; src.mkdir()
    out = []
    import blake3
    for L in (19, 20):
        raw = (f"layer-{L}-hc-".encode() * 2000)[:30000]
        (src / f"L{L}.bin").write_bytes(raw)
        out.append({"layer": L, "shards": [{"path": f"L{L}.bin", "bytes": len(raw), "blake3": blake3.blake3(raw).hexdigest()}]})
    ip = src / "idx.json"; ip.write_text(json.dumps({"name": "hc", "model": "synthetic", "layers": out}), encoding="utf-8")
    r = LF.forjar_local_k31(ip, tmp_path / "cart", hot_dir=str(tmp_path / "h"), cold_dir=str(tmp_path / "c"),
                            temp_dir=str(tmp_path / "t"), schedule="", ablate="off")
    reader = RT.HotColdSplitReader(r["manifest_path"], max_workers=2)
    pf = reader.prefetch([0], [0], paralelo=True)
    assert pf["ok"] and pf["paralelo"] is True
    assert reader.stats["tempo_sequencial_real_ms"] > 0 and reader.stats["medicoes_sequenciais"] >= 1
    assert reader.stats["workers"] == 2 and getattr(reader, "_pool", None) is not None
    reader.close()
    # auditores MUL+DIV honestos: kernels atuais 0/0; legados com DIV explícito
    au = AA.auditar_kernels_axia(REPO_ROOT)
    assert au["ok"] is True and au["kernels_todos_zero_mul_div"] is True and au["wgsl_todos_zero_mul_div"] is True
    for k in ("mx4", "mx6_tcsd", "fluxoav", "qtpda", "uma", "polydelta_q24_8"):
        assert au["kernels_0mul_0div"][k]["mul_instructions_total"] == 0
        assert au["kernels_0mul_0div"][k]["div_instructions_total"] == 0
    assert au["legado_q16_v6_mul"] == 0 and au["legado_q16_v6_div"] >= 20
    assert au["legado_exp016_mul"] == 0 and au["legado_exp016_div"] >= 8


def test_v066_dbsp_persistente_chronoboot_anexos_e_paleta(tmp_path, monkeypatch):
    from axia_lang import runtime as RT
    from axia_lang.parser import parse_file
    from axia_engine import chronoboot as CB
    monkeypatch.setenv("ARIA_DATA_DIR", str(tmp_path / ".aria"))
    monkeypatch.setenv("ARIA_CONFIG_PATH", str(tmp_path / "aria_settings.json"))
    mini = tmp_path / "mini.ax"; mini.write_text("fn principais() -> Unit { retorne; }\n", encoding="utf-8")
    rt1 = RT.Runtime(parse_file(mini), workdir=tmp_path)
    e1 = RT.EstadoDBSPRuntime(rt1, bitemporal=True)
    delta = RT.DeltaRuntime(assignments=[("mem.linguagem", "Axia")], trust="trusted", turn_id=9, provenance={"fonte": "teste"})
    e1.aplicar(delta, RT.ProofRuntime())
    h1 = e1.hash_estado()
    ops = e1.ops_path
    assert ops.exists() and ops.stat().st_size > 0
    rt1.close()
    # restart real: reidrata do log BLAKE3
    rt2 = RT.Runtime(parse_file(mini), workdir=tmp_path)
    e2 = RT.EstadoDBSPRuntime(rt2, bitemporal=True)
    assert e2.atual("mem.linguagem").valor == "Axia" and e2.hash_estado() == h1
    # anexos persistidos
    res_an = json.loads(rt2._gen6_anexos_incorporar(json.dumps(["conteudo do anexo de teste"])))
    assert res_an["ok"] and res_an["total"] == 1 and "conteudo do anexo" in res_an["resumo"]
    adir = tmp_path / ".aria" / "desktop" / "anexos"
    assert adir.exists() and any(adir.glob("anexo_*.txt"))
    # ChronoBoot: registrar com extras de sessão, validar snapshot_digest e rewind restaura DBSP/sessão
    sess_dir = tmp_path / ".aria" / "desktop" / "sessoes"; sess_dir.mkdir(parents=True, exist_ok=True)
    sf = sess_dir / "s_test.jsonl"; sf.write_text('{"m":1}\n{"m":2}\n', encoding="utf-8")
    reg = json.loads(CB.chronoboot_registrar("resposta final", h1, extras={"sessao_id": "s_test", "sessao_linhas": 1}, workdir=str(tmp_path)))
    assert reg["ok"] is True
    cb = CB.ChronoBoot(storage_dir=tmp_path / ".aria" / "chronoboot")
    chain = cb.verificar_cadeia()
    assert chain["ok"] is True and chain["snapshots_verificados"] >= 1 and chain["snapshots_invalidos"] == []
    rew = json.loads(CB.chronoboot_api("POST", "/api/chronoboot/rewind", json.dumps({"turno": reg["turno"]}),
                                       estado=e2, workdir=str(tmp_path)))
    assert rew["ok"] is True and rew["dbsp"]["ok"] is True and rew["sessao"]["restaurada"] is True
    assert sf.read_text(encoding="utf-8").count("\n") == 1
    # anexos/paleta no .ax: contrato query + acao profundidade
    ag = (REPO_ROOT / "aria" / "core" / "agente_aria.ax").read_text(encoding="utf-8")
    assert 'json_campo(corpo, "query")' in ag and '"acao", "profundidade", "valor"' in ag
    assert "gen6.anexos_incorporar(anexos_raw)" in ag


def test_v066_threads_duet_verificador_real_forge_job_e_repoengineer(tmp_path, monkeypatch):
    from axia_lang import runtime as RT, studio_bridge as SB
    from axia_lang.parser import parse_file
    from axia_forge import job_manager as JM
    monkeypatch.setenv("ARIA_DATA_DIR", str(tmp_path / ".aria"))
    monkeypatch.setenv("ARIA_DB_PATH", str(tmp_path / "aria_core_db.json"))
    monkeypatch.setenv("ARIA_CONFIG_PATH", str(tmp_path / "aria_settings.json"))
    mr = RT.Runtime(parse_file(REPO_ROOT / "aria" / "core" / "mesh_maquinas.ax"), workdir=tmp_path)
    mr.call_ax_handler("mesh_db_carregar", [], {})
    mr.close()
    db = SB._db_load(tmp_path)
    db.setdefault("threads", []).append({"id": "th_e2e", "projeto_id": "proj_axia", "titulo": "Thread E2E real",
                                         "resumo": "verificar", "status": "active",
                                         "checklist": [{"id": "c1", "texto": "verificar", "status": "pendente"}]})
    SB._db_save(db, tmp_path)
    SB._run_thread_job("th_e2e", tmp_path)
    db = SB._db_load(tmp_path)
    msgs = [m for m in db["messages"] if m.get("thread_id") == "th_e2e"]
    assert len(msgs) == 2 and "Thread E2E real" in msgs[0]["conteudo"]
    assert "verificação local real" in msgs[1]["conteudo"] and "worker real" not in msgs[1]["conteudo"].lower()
    tick = SB.duet_tick(tmp_path)
    assert tick["ok"] is True and tick["tarefas_executadas"] >= 1
    ap = SB.duet_aprovar("appr_01", "approve", workdir=tmp_path)
    assert ap["ok"] is True and ap["status"] == "aprovado"
    assert "sandbox" not in ap["aprovacao"]["motivo"].lower() and "verificação local real" in ap["aprovacao"]["motivo"]
    assert SB.duet_aprovar("appr_01", "approve", workdir=tmp_path)["ok"] is False
    # /api/forge/trigger sem source_index não finge execução
    r = json.loads(RT.Runtime._gen6_poliglota_api(mr, "POST", "/api/forge/trigger", "{}", workdir=str(tmp_path))
                   if False else __import__("axia_lang.wit_bridge", fromlist=["poliglota_api"]).poliglota_api(
                       "POST", "/api/forge/trigger", "{}", workdir=str(tmp_path)))
    assert r["gatilho_local"]["id"] == "EXP-029d" and r["exp029e"]["id"] == "EXP-029e"
    assert r["job"]["started"] is False and r["gatilho_local"]["executado"] is False
    assert r["job"]["status"] == "aguardando_source_index"
    # RepoEngineer LLM opt-in desligado por env responde honesto e não bloqueia
    monkeypatch.setenv("ARIA_LLM_DISABLED", "1")
    from aria.core.repo_engineer import RepoEngineer
    eng = RepoEngineer(workdir=tmp_path)
    ger = eng._gerar_fixes_via_llm("corrigir algo", tmp_path)
    assert ger["ok"] is False and ger.get("honesto") is True


def test_v066_mesh_rate_limit_fingerprint_e_cim_real(tmp_path, monkeypatch):
    import platform
    from axia_mesh import mls_diode_transport as MESH
    monkeypatch.setenv("AXIA_VAULT_PATH", str(tmp_path / "vault.dpapi"))
    n1 = MESH.MeshNode(name="e2e-node", workdir=tmp_path)
    n2 = MESH.MeshNode(name="e2e-node", workdir=tmp_path)
    assert n1.fingerprint == n2.fingerprint and n1.identidade_persistida is True
    srv = MESH.MeshNode(name="e2e-srv", host="127.0.0.1", workdir=tmp_path)
    st = srv.start(generate_code=True)
    code = st["pairing_code"]
    wrong = "000000" if code != "000000" else "111111"
    assert MESH.HS_MAX_FAILURES == 5 and MESH.HS_LOCKOUT_S > 0
    for i in range(6):
        cli = MESH.MeshNode(name=f"e2e-cli-{i}", host="127.0.0.1", workdir=tmp_path)
        cli.start(generate_code=False)
        r = cli.connect("127.0.0.1", int(srv.port), wrong, timeout=0.25)
        assert r["ok"] is False
        cli.stop()
    assert srv.stats["handshake_lockouts"] >= 1 and srv.stats["rx_locked_out"] >= 1
    srv.stop()
    if platform.system() == "Windows":
        from axia_engine import storage_layout as SL
        drives = SL.detect_windows_drives()
        by = {d["letter"]: d for d in drives}
        assert drives and all(str(d.get("model", "")).lower() != "fallback" for d in drives)
        assert by["C:"]["tipo"] == "NVMe"
        for k in ("D:", "E:", "F:"):
            if k in by:
                assert by[k]["tipo"] == "SATA"
