"""Sessões persistentes da Mako: barra lateral mantém conversas e permite voltar.

- Cada conversa nova ganha id próprio; a anterior NÃO some da barra lateral.
- Clicar/abrir sessão (`POST /api/session`) restaura mensagens e histórico.
- Fechar e reabrir o app restaura a lista de conversas e a sessão ativa do disco
  (`.mako/desktop/sessoes/` dentro do workdir, ignorado pelo git).
"""

from __future__ import annotations

import json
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

MAKO_DIR = REPO_ROOT / "mako"


def _start(work: Path):
    url_file = work / "url.txt"
    stop_file = work / "stop.txt"
    for p in (url_file, stop_file):
        try:
            p.unlink()
        except FileNotFoundError:
            pass
    env = dict(os.environ)
    env.update({
        "PYTHONIOENCODING": "utf-8",
        "MAKO_HEADLESS": "1",
        "MAKO_STUDIO_URL_FILE": str(url_file),
        "MAKO_STUDIO_STOP_FILE": str(stop_file),
        "MAKO_WEB_OFFLINE": "1",
        "MAKO_LLM_DISABLED": "1",
    })
    proc = subprocess.Popen(
        [sys.executable, "-m", "axia_lang", "run", str(MAKO_DIR / "app" / "mako_desktop.ax"),
         "--workdir", str(work)],
        cwd=str(REPO_ROOT), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace",
    )
    url = None
    deadline = time.time() + 45
    while time.time() < deadline:
        if proc.poll() is not None:
            out = proc.stdout.read() if proc.stdout else ""
            raise AssertionError(f"app encerrou cedo rc={proc.returncode}:\n{out[-2000:]}")
        if url_file.exists():
            u = url_file.read_text(encoding="utf-8").strip()
            if u:
                url = u
                break
        time.sleep(0.1)
    if not url:
        proc.kill()
        raise AssertionError("timeout aguardando URL do app headless")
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


def _chat(base: str, msg: str):
    r = requests.post(base + "/api/chat", json={"mensagem": msg, "web": False}, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()


def test_sessoes_ficam_na_barra_lateral_reabrem_e_sobrevivem_ao_restart(tmp_path):
    # ---- app #1: duas conversas, alterna entre elas ----
    proc, base, stop = _start(tmp_path)
    try:
        st0 = requests.get(base + "/api/state", timeout=10).json()["ui"]
        assert st0["sessoes"] == [] and st0["sessao_ativa"] == "" and st0["mensagens"] == []

        d1 = _chat(base, "e ai mako, como ta?")
        sid1 = d1["ui"]["sessao_ativa"]
        assert sid1 and len(d1["ui"]["sessoes"]) == 1
        assert "e ai mako" in d1["ui"]["sessoes"][0]["titulo"].lower()
        assert d1["ui"]["sessoes"][0]["id"] == sid1
        assert len(d1["ui"]["mensagens"]) == 2
        assert d1["ui"]["mensagens"][-1]["conteudo"] == d1["resposta"]

        d2 = _chat(base, "me explica rapidinho como funciona a arquitetura da Axia")
        assert d2["ui"]["sessao_ativa"] == sid1
        assert len(d2["ui"]["sessoes"]) == 1  # mesma conversa, não duplica
        assert len(d2["ui"]["mensagens"]) == 4
        assert "0-MUL" in d2["resposta"]

        # "Nova conversa": limpa a tela mas NÃO apaga a conversa anterior da barra
        ns = requests.post(base + "/api/new_session", json={}, timeout=15).json()
        assert ns["ok"] is True
        assert ns["ui"]["sessao_ativa"] == "" and ns["ui"]["mensagens"] == []
        assert len(ns["ui"]["sessoes"]) == 1
        assert ns["ui"]["sessoes"][0]["id"] == sid1

        # primeira mensagem da nova conversa cria a segunda sessão (mais recente no topo)
        d3 = _chat(base, "voce consegue conversar?")
        sid2 = d3["ui"]["sessao_ativa"]
        assert sid2 and sid2 != sid1
        assert len(d3["ui"]["sessoes"]) == 2
        assert d3["ui"]["sessoes"][0]["id"] == sid2
        assert d3["ui"]["sessoes"][1]["id"] == sid1
        assert "consegue conversar" in d3["ui"]["sessoes"][0]["titulo"].lower()
        assert len(d3["ui"]["mensagens"]) == 2

        # volta para a primeira conversa: histórico completo restaurado
        back = requests.post(base + "/api/session", json={"sessao_id": sid1}, timeout=15).json()
        assert back["ok"] is True and back["sessao_id"] == sid1
        assert back["ui"]["sessao_ativa"] == sid1
        msgs = back["ui"]["mensagens"]
        assert len(msgs) == 4
        assert msgs[0]["papel"] == "usuario" and "e ai mako" in msgs[0]["conteudo"].lower()
        assert msgs[-1]["papel"] == "mako" and "0-MUL" in msgs[-1]["conteudo"]
        assert len(back["ui"]["sessoes"]) == 2

        # id inexistente ou tentativa de path traversal é rejeitado sem quebrar
        bad = requests.post(base + "/api/session", json={"sessao_id": "s999999999"}, timeout=15).json()
        assert bad["ok"] is False
        evil = requests.post(base + "/api/session", json={"sessao_id": "../fora"}, timeout=15).json()
        assert evil["ok"] is False

        # sessão reaberta continua a conversa (anexa na mesma sessão)
        d4 = _chat(base, "obrigado!")
        assert d4["ui"]["sessao_ativa"] == sid1
        assert len(d4["ui"]["sessoes"]) == 2
        assert len(d4["ui"]["mensagens"]) == 6
    finally:
        _stop(proc, stop)

    # arquivos persistidos dentro do workdir (fora do git)
    sess_dir = tmp_path / ".mako" / "desktop" / "sessoes"
    idx = sess_dir / "index.jsonl"
    assert idx.exists()
    metas = [json.loads(ln) for ln in idx.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert [m["id"] for m in metas] == [sid2, sid1]
    assert (sess_dir / f"m_{sid1}.jsonl").exists()
    assert (sess_dir / f"m_{sid2}.jsonl").exists()

    # ---- app #2 (mesmo workdir): conversas e sessão ativa sobrevivem ao restart ----
    proc2, base2, stop2 = _start(tmp_path)
    try:
        st = requests.get(base2 + "/api/state", timeout=10).json()["ui"]
        assert [s["id"] for s in st["sessoes"]] == [sid2, sid1]
        assert st["sessao_ativa"] == sid1
        assert len(st["mensagens"]) == 6
        assert "e ai mako" in st["mensagens"][0]["conteudo"].lower()

        # alternar para a segunda conversa restaurada também funciona após restart
        sel2 = requests.post(base2 + "/api/session", json={"sessao_id": sid2}, timeout=15).json()
        assert sel2["ok"] is True
        assert sel2["ui"]["sessao_ativa"] == sid2
        assert len(sel2["ui"]["mensagens"]) == 2
        assert any("consigo" in m["conteudo"].lower() or "claro" in m["conteudo"].lower()
                   for m in sel2["ui"]["mensagens"] if m["papel"] == "mako")

        # app #2 continua na sessão escolhida e persiste again
        d5 = _chat(base2, "valeu!")
        assert d5["ui"]["sessao_ativa"] == sid2
        assert len(d5["ui"]["mensagens"]) == 4
        assert len(d5["ui"]["sessoes"]) == 2
    finally:
        _stop(proc2, stop2)
