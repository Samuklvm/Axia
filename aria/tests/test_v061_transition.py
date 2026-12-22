"""v0.6.1 — E2E da transição nativa: fixes Gen-6, DDC Stage1==Stage2, PolyΔ-WIT e axia up."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import requests

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
ARIA_DIR = REPO_ROOT / "aria"


def _iso_env(tmp_path: Path) -> dict:
    env = dict(os.environ)
    env.update({
        "PYTHONIOENCODING": "utf-8",
        "ARIA_DATA_DIR": str(tmp_path / ".aria"),
        "ARIA_DB_PATH": str(tmp_path / "aria_core_db.json"),
        "ARIA_CONFIG_PATH": str(tmp_path / "aria_settings.json"),
        "ARIA_TEST_ISOLATED": "1",
        "ARIA_WEB_OFFLINE": "1",
        "ARIA_LLM_DISABLED": "1",
    })
    return env


def test_v061_fixes_ieeb_intervalos_e_cegis_minimo():
    from axia_lang import cegis_lentes as C
    from axia_lang import tri_guarda as tg

    assert tg.ieeb_resolve("[1,5)")["valor"] == 4
    assert tg.ieeb_resolve("(1,5]")["valor"] == 4
    assert tg.ieeb_resolve("[1,5]")["valor"] == 5
    assert tg.ieeb_resolve("(1,5)")["valor"] == 3

    r7 = C.synthesize_shift_add(7)
    r255 = C.synthesize_shift_add(255)
    r37 = C.synthesize_shift_add(37)
    r100 = C.synthesize_shift_add(100)
    assert (r7["expression"], r7["shift_add_ops"]) == ("(x << 3) - x", 2)
    assert (r255["expression"], r255["shift_add_ops"]) == ("(x << 8) - x", 2)
    assert (r37["expression"], r37["shift_add_ops"]) == ("(x << 5) + (x << 2) + x", 3)
    assert (r100["expression"], r100["shift_add_ops"]) == ("(x << 6) + (x << 5) + (x << 2)", 3)
    for r in (r7, r255, r37, r100):
        assert r["ok"] and r["verified_exhaustive"] and r["mul_ops"] == 0

    # C-DAG: todas as restrições violadas saneadas em 1 reparo silencioso
    pedido = "Responda em JSON com no maximo 30 palavras. Inclua seguranca. Nao use senha."
    g = tg.cdag_extrair(pedido)
    a0 = tg.cdag_auditar(g, "## Resposta\nA seguranca usa senha e blah blah.")
    rep = tg.cdag_reparar(g, "## Resposta\nA seguranca usa senha e blah blah.", a0)
    a1 = tg.cdag_auditar(g, rep["texto"])
    assert a0["ok"] is False and a1["ok"] is True and len(a1["violacoes"]) == 0
    assert json.loads(rep["texto"])


def test_v061_stage1_eq_stage2_ddc_exp030(tmp_path):
    from axia_native.selfhost import ddc_report

    # artefatos versionados: hashes bit-a-bit idênticos
    exp_dir = REPO_ROOT / "experimentos" / "EXP-030-self-hosting-ddc" / "resultados" / "run_01"
    s1 = exp_dir / "stage1_output.c"
    s2 = exp_dir / "stage2_output.c"
    assert s1.exists() and s2.exists()
    h1 = hashlib.sha256(s1.read_bytes()).hexdigest()
    h2 = hashlib.sha256(s2.read_bytes()).hexdigest()
    assert h1 == h2
    data = json.loads((exp_dir / "resultado_exp030_run_01.json").read_text(encoding="utf-8"))
    sm = data["summary"]
    assert sm["ddc_fixed_point"] is True and sm["stage1_eq_stage2"] is True
    assert sm["stage1_output_sha256"] == sm["stage2_output_sha256"] == h1
    assert sm["compile_ram_ok"] is True and sm["compile_ram_mib"] < 32.0
    assert sm["cold_boot_ok"] is True and sm["cold_boot_ms"] < 20.0
    assert sm["programs_ok"] == sm["programs_total"] and sm["programs_without_python"] is True

    # execução real e fresca da cadeia DDC a partir das fontes atuais
    res = ddc_report(write_outputs=False, out_dir=tmp_path / "exp030", keep_artifacts=tmp_path / "art")
    s = res["summary"]
    assert s["all_gates_ok"] is True and s["ddc_fixed_point"] is True
    assert s["stage1_output_sha256"] == s["stage2_output_sha256"]
    assert s["stage1_exes_equal"] is True and s["compile_ram_mib"] < 32.0 and s["cold_boot_ms"] < 20.0


def test_v061_polydelta_q24_8_e_wit_8_de_8(tmp_path):
    from axia_lang.polydelta_layout import benchmark_incremental, incremental_update, layout_html
    from axia_lang.wit_bridge import parse_wit, supply_chain_attacks, validar_import_github

    demo = layout_html(
        '<div class="row" style="gap:8px;"><div class="box" style="width:120px;height:36px;"></div>'
        '<div class="box" style="flex-grow:1;height:36px;"></div></div>',
        ".box { height: 36px; margin-left: 4px; }", container_w=800,
    )
    assert demo["ok"] is True and demo["audit"]["zero_mul_div"] is True
    inc = incremental_update(
        '<div class="box" style="width:10px;"></div>', "", '<div class="box" style="width:10px;"></div>', ""
    )
    assert inc["recalc"] == 0 and inc["delta_zero"] is True

    bench = benchmark_incremental(10000)
    assert bench["n_nodes"] == 10000 and bench["first_total_nodes"] == 10000
    assert bench["mul_instructions_total"] == 0 and bench["div_instructions_total"] == 0
    assert bench["zero_mul"] is True and bench["zero_div"] is True and bench["zero_mul_div"] is True
    assert bench["delta_zero_recalc"] == 0 and bench["fastpath_ok"] is True
    assert bench["speedup_delta_zero"] > 10.0

    assert parse_wit("package demo:a@1.0.0; world w { import wasi:http/outgoing-handler@0.3.0; export run: func(); }")["ok"]
    assert parse_wit("world w { export run: func();")["ok"] is False
    sha = "a" * 40
    assert validar_import_github(f"Samuklvm/Axia@{sha}")["ok"] is True
    for bad in ("Samuklvm/Axia@main", "Samuklvm/Axia@latest", "Samuklvm/Axia@abc1234"):
        assert validar_import_github(bad)["ok"] is False
    sc = supply_chain_attacks(tmp_path)
    assert sc["total"] == 8 and sc["bloqueados"] == 8 and sc["bloqueados_pct"] == 100.0
    assert all(a["bloqueado"] for a in sc["ataques"])


def test_v061_axia_up_isolado_tmp_path_e_paineis_reais(tmp_path):
    env = _iso_env(tmp_path)
    r = subprocess.run(
        [sys.executable, "-m", "axia_lang", "up", "--check", "--workdir", str(tmp_path / "check")],
        cwd=str(REPO_ROOT), env=env, capture_output=True, text=True, encoding="utf-8",
        errors="replace", timeout=240,
    )
    assert r.returncode == 0, r.stdout + r.stderr
    assert "Stage2 Axia Nativo" in r.stdout and "runtime nativo" in r.stdout.lower()

    work = tmp_path / "run" / "work"
    work.mkdir(parents=True)
    url_file = work / "url.txt"
    stop_file = work / "stop.txt"
    env2 = dict(env)
    env2.update({
        "ARIA_STUDIO_URL_FILE": str(url_file),
        "ARIA_STUDIO_STOP_FILE": str(stop_file),
        "ARIA_HEADLESS": "1",
    })
    logf = (tmp_path / "axia_up.log").open("w", encoding="utf-8")
    proc = subprocess.Popen(
        [sys.executable, "-m", "axia_lang", "up", "--headless", "--no-llm", "--workdir", str(work)],
        cwd=str(REPO_ROOT), env=env2, stdout=logf, stderr=subprocess.STDOUT, text=True,
        encoding="utf-8", errors="replace",
    )
    try:
        url = None
        deadline = time.time() + 120
        while time.time() < deadline:
            if proc.poll() is not None:
                logf.flush()
                raise AssertionError("axia up encerrou antes da URL:\n" + (tmp_path / "axia_up.log").read_text(encoding="utf-8")[-2500:])
            if url_file.exists() and url_file.read_text(encoding="utf-8").strip():
                url = url_file.read_text(encoding="utf-8").strip()
                break
            time.sleep(0.1)
        assert url, "timeout aguardando URL do axia up"

        nat = requests.get(url + "/api/native/status", timeout=30).json()
        assert nat["ok"] is True and nat["stage2_nativo"] is True and nat["modo"] == "Stage2 Axia Nativo"
        assert nat["ddc_fixed_point"] is True and nat["poly_delta"]["zero_mul"] is True
        poly = requests.get(url + "/api/polydelta/status", timeout=15).json()
        assert poly["ok"] is True and poly["zero_mul"] is True and poly["zero_div"] is True
        forge = requests.get(url + "/api/forge/status", timeout=30).json()
        assert forge["ok"] is True and forge["portoes"] == {f"G{k}": True for k in range(1, 6)}
        assert forge["planner"]["total_layers"] == 93 and forge["planner"]["shards_total"] == 96
        assert forge["exp029d"]["id"] == "EXP-029d" and forge["exp029e"]["id"] == "EXP-029e"
        trig = requests.post(url + "/api/forge/trigger", json={}, timeout=30).json()
        assert trig["ok"] is True and trig["gatilho_local"]["id"] == "EXP-029d"
        assert trig["exp029e"]["id"] == "EXP-029e"
        gh = requests.post(url + "/api/github/import", json={"diretiva": "Samuklvm/Axia@main"}, timeout=15).json()
        assert gh["ok"] is False and gh["pinado"] is False
        gh_ok = requests.post(url + "/api/github/import", json={"diretiva": "Samuklvm/Axia@" + "b" * 40}, timeout=15).json()
        assert gh_ok["ok"] is True and gh_ok["pinado"] is True

        html = requests.get(url + "/", timeout=15).text
        js = requests.get(url + "/portal.js", timeout=15).text
        css = requests.get(url + "/portal.css", timeout=15).text
        for tok in ("projFilter", "exploreSeg", "exploreTabs", "sciTabs", "plugFilter", "btnSciActivate", "btnPlugAdd"):
            assert tok in html, tok
        for tok in ("Stage2 Axia Nativo", "Python Fallback", "PolyΔ-WIT", "EXP-029d", "EXP-029e",
                    "btnForgeTrigger", "btnNativeCheck", "0 MUL · 0 DIV", "renderScience"):
            assert tok in js, tok
        assert "transition: all" not in css and "backdrop-filter" not in css
        assert "--bg-app: #191919;" in css and "--accent: #6CB8C6;" in css
        # isolamento: dados do runtime dentro de tmp_path (workdir), nunca no repo real
        assert (work / ".aria").exists() or (tmp_path / ".aria").exists()
    finally:
        try:
            stop_file.write_text("stop", encoding="utf-8")
        except Exception:
            pass
        try:
            proc.communicate(timeout=40)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.communicate()
        logf.close()
