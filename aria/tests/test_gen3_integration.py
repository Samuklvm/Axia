"""Axia Gen-3 integrada à Aria — registro modular (5 slots), auditor B8 e controlador Padrão dos 6 níveis."""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import pytest
import requests

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

ARIA_DIR = REPO_ROOT / "aria"


def test_registro_ax_integra_gen3_e_auditor_b8():
    from axia_lang.parser import parse_file
    from axia_lang.runtime import run_program

    prog = parse_file(ARIA_DIR / "core" / "registro.ax")
    val, rt = run_program(prog, workdir=REPO_ROOT, entry="verificar_integracao_gen3")
    rt.close()
    out = str(val)
    assert "INTEGRACAO_GEN3=OK" in out, out[:500]
    assert "b8_ciclo_ok=ok:identidade" in out
    assert "b8_ciclo_contraditorio=contradicao:-1" in out
    # 5 slots preservados com os módulos Gen-3 e auditor de holonomia nos contratos
    for slot in ("[cortex] axia_q16_v6", "[reasoner] llama_server_lazy", "[memoria] verbatim_delta_dbsp",
                 "[codec] ghp_banach_v1", "[ferramentas] busca_web_untrusted"):
        assert slot in out, slot
    for token in ("gen3=qcm_morph_v1", "gen3=dems_trs_v1", "gen3=bt_morse_vcm_v1", "auditor=b8_holonomy_guard",
                  "QCM-Morph EP-Delta", "DEMS 2^Delta", "Bruhat-Tits T2", "b8_holonomy_guard"):
        assert token in out, token


def _start(work: Path):
    url_file = work / "url.txt"
    stop_file = work / "stop.txt"
    env = dict(os.environ)
    env.update({
        "PYTHONIOENCODING": "utf-8",
        "ARIA_HEADLESS": "1",
        "ARIA_STUDIO_URL_FILE": str(url_file),
        "ARIA_STUDIO_STOP_FILE": str(stop_file),
        "ARIA_WEB_OFFLINE": "1",
        "ARIA_LLM_DISABLED": "1",
    })
    proc = subprocess.Popen(
        [sys.executable, "-m", "axia_lang", "run", str(ARIA_DIR / "app" / "aria_desktop.ax"),
         "--workdir", str(work)],
        cwd=str(REPO_ROOT), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace",
    )
    url = None
    deadline = time.time() + 45
    while time.time() < deadline:
        if proc.poll() is not None:
            out = proc.stdout.read() if proc.stdout else ""
            raise AssertionError(f"app encerrou cedo rc={proc.returncode}:\n{out[-2500:]}")
        if url_file.exists():
            u = url_file.read_text(encoding="utf-8").strip()
            if u:
                url = u
                break
        time.sleep(0.1)
    if not url:
        proc.kill()
        raise AssertionError("timeout aguardando URL")
    return proc, url, stop_file


def _stop(proc, stop_file: Path):
    try:
        stop_file.write_text("stop", encoding="utf-8")
    except Exception:
        pass
    try:
        proc.communicate(timeout=30)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.communicate()


@pytest.fixture(scope="module")
def app_gen3(tmp_path_factory):
    work = tmp_path_factory.mktemp("aria_gen3")
    proc, url, stop_file = _start(work)
    yield {"url": url, "work": work}
    _stop(proc, stop_file)


def _chat(base, msg, *, depth="padrao"):
    r = requests.post(base + "/api/chat", json={"mensagem": msg, "depth": depth, "web": False}, timeout=60)
    assert r.status_code == 200, r.text
    return r.json()


def _depth_detail(d):
    for p in d["passos"]:
        if p.get("nome") == "Profundidade":
            return p.get("detalhe", "")
    return ""


def test_api_modules_mantem_5_slots_com_gen3_nos_contratos(app_gen3):
    base = app_gen3["url"]
    mods = requests.get(base + "/api/modules", timeout=10).json()
    assert mods["ok"] is True and mods["total"] == 5
    por_slot = {m["slot"]: m for m in mods["modulos"]}
    assert set(por_slot) == {"cortex", "reasoner", "memoria", "codec", "ferramentas"}
    assert "gen3=qcm_morph_v1" in por_slot["cortex"]["contrato"]
    assert "gen3=dems_trs_v1" in por_slot["memoria"]["contrato"]
    assert "gen3=bt_morse_vcm_v1" in por_slot["codec"]["contrato"]
    assert "auditor=b8_holonomy_guard" in por_slot["codec"]["contrato"]


def test_controlador_padrao_6_niveis_com_sinais_gen3_e_b8(app_gen3):
    base = app_gen3["url"]
    requests.post(base + "/api/depth", json={"depth": "padrao"}, timeout=10)
    d_simple = _chat(base, "me conta uma piada")
    assert d_simple["profundidade_efetiva"] == "baixo"
    det_s = _depth_detail(d_simple)
    assert "→ Baixo" in det_s and "Gen-3 QCM=128/128" in det_s and "DEMS=" in det_s and "B8=ok" in det_s

    d_med = _chat(base, "o que e uma lista em python?")
    assert d_med["profundidade_efetiva"] == "medio"
    assert "→ Médio" in _depth_detail(d_med)

    d_high = _chat(base, "me explica passo a passo como funciona a arquitetura do compilador da Axia e o Sheaf-⊢?")
    assert d_high["profundidade_efetiva"] == "alto"
    assert "→ Alto" in _depth_detail(d_high)

    # B8 detecta contradição lógica e o controlador Padrão escala para Alto
    d_b8 = _chat(base, "o que e python com certeza sempre nunca?")
    assert d_b8["profundidade_efetiva"] == "alto"
    det_b8 = _depth_detail(d_b8)
    assert "B8=contradicao" in det_b8 and "→ Alto" in det_b8

    # lei dos 6 níveis: marcadores explícitos escalam para Extremamente Alto / Máximo
    d_ext = _chat(base, "faça uma revisão completa da arquitetura da Axia")
    assert d_ext["profundidade_efetiva"] == "extremo"
    assert "→ Extremamente Alto" in _depth_detail(d_ext)
    d_max = _chat(base, "análise de fronteira com verificação completa final da arquitetura da Axia")
    assert d_max["profundidade_efetiva"] == "maximo"
    assert "→ Máximo" in _depth_detail(d_max)
