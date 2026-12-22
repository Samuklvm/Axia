"""v0.6.0-alpha — E2E sem mock: Aria Studio definitiva 100% conectada aos motores
Gen-6 / Forge-K3.1 (Chat + Tri-Guarda, FluxoAV/Mimi-T3, OraculoSARIF, Threads
assíncronas, Aria Duet HITL + Camada 3, ChronoBoot voltar_tempo, @excelencia,
wallpaper local, Axia-Mesh e auditoria estática do HTML/CSS/JS servido).
"""
from __future__ import annotations

import base64
import json
import math
import os
import struct
import subprocess
import sys
import time
import wave
from pathlib import Path

import numpy as np
import pytest
import requests

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
ARIA_DIR = REPO_ROOT / "aria"

PNG_1X1_B64 = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
PNG_1X1_DATA_URL = "data:image/png;base64," + PNG_1X1_B64


def _wav_c_g_am_120bpm(work: Path) -> bytes:
    sr = 22050
    dur = 3.0
    n = int(sr * dur)
    t = np.arange(n) / float(sr)

    def tone(freq: float, a: float, b: float) -> np.ndarray:
        x = np.zeros(n)
        seg = (t >= a) & (t < b)
        x[seg] = np.sin(2.0 * math.pi * freq * t[seg])
        return x

    sig = tone(261.63, 0, 1) + tone(329.63, 0, 1) + tone(392.0, 0, 1)
    sig += tone(392.0, 1, 2) + tone(493.88, 1, 2) + tone(587.33, 1, 2)
    sig += tone(220.0, 2, 3) + tone(261.63, 2, 3) + tone(329.63, 2, 3)
    for k in range(6):
        a = k * 0.5
        seg = (t >= a) & (t < a + 0.035)
        sig[seg] += 2.2 * np.sin(2.0 * math.pi * 1600.0 * t[seg])
    sig = sig / np.max(np.abs(sig)) * 30000.0
    pcm = sig.astype(np.int16)
    p = work / "e2e_audio.wav"
    with wave.open(str(p), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())
    return p.read_bytes()


@pytest.fixture(scope="module")
def app_v06(tmp_path_factory):
    work = tmp_path_factory.mktemp("aria_v06_e2e")
    data_dir = work / ".aria"
    url_file = work / "url.txt"
    stop_file = work / "stop.txt"
    env = dict(os.environ)
    env.update({
        "PYTHONIOENCODING": "utf-8",
        "ARIA_HEADLESS": "1",
        "ARIA_HEADLESS_TIMEOUT": "300",
        "ARIA_STUDIO_URL_FILE": str(url_file),
        "ARIA_STUDIO_STOP_FILE": str(stop_file),
        "ARIA_WEB_OFFLINE": "1",
        "ARIA_LLM_DISABLED": "1",
        "ARIA_DATA_DIR": str(data_dir),
        "ARIA_DB_PATH": str(work / "aria_core_db.json"),
        "ARIA_CONFIG_PATH": str(work / "aria_settings.json"),
        "ARIA_TEST_ISOLATED": "1",
    })
    env.pop("GITHUB_TOKEN", None)
    env.pop("GH_TOKEN", None)
    proc = subprocess.Popen(
        [sys.executable, "-m", "axia_lang", "run", str(ARIA_DIR / "app" / "aria_desktop.ax"),
         "--workdir", str(work)],
        cwd=str(REPO_ROOT), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace",
    )
    url = None
    deadline = time.time() + 90
    try:
        while time.time() < deadline:
            if proc.poll() is not None:
                out = proc.stdout.read() if proc.stdout else ""
                raise AssertionError(f"aria_desktop.ax encerrou antes da URL (rc={proc.returncode}):\n{out[-2500:]}")
            if url_file.exists():
                u = url_file.read_text(encoding="utf-8").strip()
                if u:
                    url = u
                    break
            time.sleep(0.1)
        if not url:
            raise AssertionError("timeout aguardando URL do app v0.6 em headless")
        yield {"url": url, "work": work, "data_dir": data_dir, "proc": proc}
    finally:
        try:
            stop_file.write_text("stop", encoding="utf-8")
        except Exception:
            pass
        try:
            proc.communicate(timeout=30)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.communicate()


def _get(base, path):
    return requests.get(base + path, timeout=30)


def _post(base, path, payload=None):
    return requests.post(base + path, json=payload if payload is not None else {}, timeout=60)


def _patch(base, path, payload=None):
    return requests.patch(base + path, json=payload if payload is not None else {}, timeout=60)


# ---------------------------------------------------------------------------
# 1) Chat real + Tri-Guarda @cirurgico (IEEB + C-DAG + Portão ⊢) + SSE endpoint
# ---------------------------------------------------------------------------
def test_chat_real_triguarda_cirurgico_ieeb_cdag_e_portao(app_v06):
    base = app_v06["url"]
    prompt = "Calcule 2 + 3 * 4, responda em no máximo 40 palavras. Inclua o resultado."
    r = _post(base, "/api/chat", {"mensagem": prompt, "web": False, "depth": "baixo"}).json()
    assert r["ok"] is True and r["resposta"]
    tg = r.get("tri_guarda")
    assert isinstance(tg, dict) and tg.get("checks")
    chk = tg["checks"]
    # IEEB resolveu 2 + 3 * 4 = 14 exatamente
    assert chk["ieeb"]["ok"] is True and chk["ieeb"]["exato"] is True
    assert chk["ieeb"]["resultado"] == "14"
    # C-DAG extraiu limite + obrigatoriedade e a resposta final adere (reparo silencioso se preciso)
    assert chk["cdag"]["ok"] is True and chk["cdag"]["total"] >= 1
    assert chk["cdag"]["cumpridas"] == chk["cdag"]["total"]
    # Portão Atômico ⊢ com ECE <= 0,015 via LUT Q8.8 (0 MUL)
    assert chk["portao"]["ok"] is True and chk["portao"]["ece"] <= 0.015
    assert chk["roles_ok"] is True
    assert "resultado" in r["resposta"].lower()
    assert "Auditoria Sheaf" not in r["resposta"] and "Tri-Guarda @cirurgico:" not in r["resposta"]
    assert any("Tri-Guarda" in (p.get("nome") or "") or "Tri-Guarda" in (p.get("detalhe") or "")
               for p in r.get("passos", []))
    # SSE real também passa pelo Tri-Guarda no done payload
    events = []
    done = None
    with requests.post(base + "/api/chat/stream",
                       json={"mensagem": "Quanto é 5 + 5? Inclua o número.", "web": False, "depth": "baixo"},
                       stream=True, timeout=90) as resp:
        assert resp.status_code == 200 and "text/event-stream" in resp.headers.get("Content-Type", "")
        cur = None
        for line in resp.iter_lines(decode_unicode=True):
            if not line:
                continue
            if line.startswith("event:"):
                cur = line.split(":", 1)[1].strip()
                events.append(cur)
            elif line.startswith("data:") and cur == "done":
                done = json.loads(line.split(":", 1)[1].strip())
    assert "stage" in events and "delta" in events and events[-1] == "done"
    assert done and done["ok"] is True
    tg_sse = done["resposta"].get("tri_guarda") or {}
    assert tg_sse.get("checks", {}).get("ieeb", {}).get("resultado") == "10"
    # sessões/conversas reais
    conv = _get(base, "/api/conversations").json()
    assert conv["ok"] is True and conv["total"] >= 1


# ---------------------------------------------------------------------------
# 2) FluxoAV / Mimi-T3: upload .wav real no /api/media/audio (DSP MUL=0)
# ---------------------------------------------------------------------------
def test_audio_fluxoav_upload_real_bpm_acordes_mul0(app_v06):
    base = app_v06["url"]
    wav = _wav_c_g_am_120bpm(app_v06["work"])
    b64 = base64.b64encode(wav).decode("ascii")
    r = _post(base, "/api/media/audio", {"nome": "c_g_am.wav", "audio_base64": b64}).json()
    assert r["ok"] is True and r["tipo"] == "audio"
    assert abs(float(r["bpm"]) - 120.0) <= 2.0
    assert r["progressao"] == ["C", "G", "Am"]
    assert r["dsp"]["zero_mul_assembly"] is True and r["dsp"]["mul_instructions_total"] == 0
    assert r["proveniencia"] == "untrusted" and r["tipo_proveniencia"] == "NaoConfiavel[FluxoAV]"
    assert r["cic3_dualpath"]["saida"] > 0
    # vídeo/YouTube sem yt-dlp/ffmpeg => diagnóstico honesto (nunca sucesso falso)
    yt = _post(base, "/api/media/fluxoav", {"fonte": "https://www.youtube.com/watch?v=abc12345"}).json()
    assert yt["ok"] is False and yt["honesto"] is True
    assert yt["dependencia"] in ("yt-dlp", "ffmpeg")
    # imagem real via upload data URL + Aegis
    img = _post(base, "/api/media/image", {"nome": "tela.png", "imagem_base64": PNG_1X1_DATA_URL}).json()
    assert img["ok"] is True and img["formato"] == "png" and img["largura"] == 1 and img["altura"] == 1
    assert img["proveniencia"] == "untrusted" and img["aegis"]["sanitizado"] is True
    bad_img = _post(base, "/api/media/image", {"imagem_base64": "data:image/png;base64,AAAA"}).json()
    assert bad_img["ok"] is False and "invalida" in bad_img["erro"].lower()


# ---------------------------------------------------------------------------
# 3) OraculoSARIF 2.1.0 + ingestão real + ancoragem BLAKE3 + LTX-Hoare
# ---------------------------------------------------------------------------
def test_sarif_ingest_real_ancoragem_blake3_e_ltx_hoare(app_v06):
    base = app_v06["url"]
    work = app_v06["work"]
    alvo = work / "sample_target.py"
    alvo.write_text("print('ok')\n", encoding="utf-8")
    sarif = {
        "version": "2.1.0",
        "$schema": "https://docs.oasis-open.org/sarif/sarif/v2.1.0/errata01/os/schemas/sarif-schema-2.1.0.json",
        "runs": [
            {"tool": {"driver": {"name": "SonarCloud"}}, "results": [
                {"ruleId": "S1", "level": "error", "message": {"text": "falha 1"},
                 "locations": [{"physicalLocation": {"artifactLocation": {"uri": "sample_target.py"},
                                                      "region": {"startLine": 1}}}],
                 "partialFingerprints": {"primaryLocationLineHash": "h_dup"}},
                {"ruleId": "S1", "level": "error", "message": {"text": "falha 1 dup"},
                 "locations": [{"physicalLocation": {"artifactLocation": {"uri": "sample_target.py"},
                                                      "region": {"startLine": 1}}}],
                 "partialFingerprints": {"primaryLocationLineHash": "h_dup"}},
            ]},
            {"tool": {"driver": {"name": "GitHub CodeQL"}}, "results": [
                {"ruleId": "py/x", "level": "warning", "message": {"text": "codeql"},
                 "locations": [{"physicalLocation": {"artifactLocation": {"uri": "sample_target.py"},
                                                      "region": {"startLine": 1}}}]},
            ]},
        ],
    }
    r = _post(base, "/api/sarif/ingest", {"sarif": sarif, "base_dir": str(work)}).json()
    assert r["ok"] is True and r["version"] == "2.1.0"
    assert r["achados_brutos"] == 3 and r["achados_unicos"] == 2 and r["deduplicados"] == 1
    assert set(r["ferramentas"]) == {"SonarCloud", "GitHub CodeQL"}
    assert r["obrigacoes_total"] == 2 and r["ancoragem_blake3"]["ancorados_em_arquivo"] == 2
    assert all(o["tipo"] == "LTX-Hoare" and o["pre"] and o["post"] for o in r["obrigacoes_ltx_hoare"])
    invalido = _post(base, "/api/sarif/ingest", {"sarif": {"version": "1.0", "runs": []}}).json()
    assert invalido["ok"] is False and "schema" in invalido["erro"].lower()


# ---------------------------------------------------------------------------
# 4) Orquestrador de Threads: Sub-Aria real assíncrona + via_orchestrator + contexto
# ---------------------------------------------------------------------------
def _esperar_thread(base, tid, cond, timeout=6.0):
    t0 = time.time()
    last = None
    while time.time() - t0 < timeout:
        last = _get(base, f"/api/threads/{tid}/messages").json()
        if last.get("ok") and cond(last):
            return last
        time.sleep(0.12)
    raise AssertionError(f"thread {tid} não convergiu; último={last}")


def test_threads_subaria_worker_orchestrator_e_contexto_reais(app_v06):
    base = app_v06["url"]
    cri = _post(base, "/api/projects/proj_axia/threads", {"titulo": "Sub-Aria E2E v0.6", "resumo": "Executar worker real"}).json()
    assert cri["ok"] is True
    tid = cri["thread"]["id"]
    run = _post(base, f"/api/threads/{tid}/run", {}).json()
    assert run["ok"] is True and run["assincrono"] is True and run["workers_ativos"] <= 6
    msgs = _esperar_thread(base, tid, lambda d: any(m["papel"] == "orchestrator" for m in d.get("mensagens", []))
                           and any(m["papel"] == "sub_aria" for m in d.get("mensagens", [])))
    orch = [m for m in msgs["mensagens"] if m["papel"] == "orchestrator"][0]
    assert orch["via_orchestrator"] is True and orch["de"] == "orchestrator" and orch["para"] == "sub_aria"
    assert "Sub-Aria E2E v0.6" in orch["conteudo"]
    assert any(c["status"] == "concluido" for c in msgs["thread"]["checklist"])
    # mensagem explícita via_orchestrator
    sent = _post(base, f"/api/threads/{tid}/messages", {"conteudo": "Validar checklist completo.", "via_orchestrator": True}).json()
    assert sent["ok"] is True and sent["mensagem"]["papel"] == "orchestrator"
    # contexto do projeto: instruções persistidas via PATCH
    ctx0 = _get(base, "/api/projects/proj_axia/context").json()
    assert ctx0["ok"] is True and isinstance(ctx0["pastas"], list) and "aria/ui" in ctx0["pastas"]
    novo = "Responder em pt-BR; Tri-Guarda @cirurgico ativo; 0 MUL; E2E v0.6."
    up = _patch(base, "/api/projects/proj_axia/context", {"instrucoes": novo}).json()
    assert up["ok"] is True and up["instrucoes"] == novo
    ctx1 = _get(base, "/api/projects/proj_axia/context").json()
    assert ctx1["instrucoes"] == novo
    # worker status respeita teto <= 6
    ws = _get(base, "/api/workers/status").json()
    assert ws["ok"] is True and ws["limite"] == 6


# ---------------------------------------------------------------------------
# 5) Aria Duet: HITL pendente->aprovado + Camada 2 + Camada 3 bloqueada + rotinas + agendador
# ---------------------------------------------------------------------------
def test_duet_hitl_camada2_camada3_bloqueada_rotinas_e_daemon(app_v06):
    base = app_v06["url"]
    feed0 = _get(base, "/api/duet/feed").json()
    assert feed0["ok"] is True and feed0["account"]["nome"] == "Samuel"
    appr = next(a for a in feed0["approvals"] if a["id"] == "appr_01")
    assert appr["status"] == "pendente" and appr["camada"] == 2
    # Aprovação HITL real
    ap = _post(base, "/api/duet/approvals/appr_01/approve", {}).json()
    assert ap["ok"] is True and ap["status"] == "aprovado"
    again = _post(base, "/api/duet/approvals/appr_01/approve", {}).json()
    assert again["ok"] is False and "já decidida" in again["erro"].lower()
    # Camada 2: git push gera aprovação pendente e tarefa aguardando
    d2 = _post(base, "/api/duet/delegate", {"instrucao": "git push origin feat/e2e && abrir PR"}).json()
    assert d2["ok"] is True and d2["camada"] == 2 and d2["aprovacao"]["status"] == "pendente"
    aid = d2["approval_id"]
    # Camada 3: PIX/senha/SMS bloqueada automaticamente sem criar tarefa nem aprovação
    antes = _get(base, "/api/duet/feed").json()
    blk = _post(base, "/api/duet/delegate", {"instrucao": "fazer transferência bancária via PIX de R$ 500"}).json()
    assert blk["ok"] is False and blk["bloqueado"] is True and blk["camada"] == 3
    assert "TaintGuard" in blk["erro"] and "Segredo<T>" in blk["erro"]
    depois = _get(base, "/api/duet/feed").json()
    assert len(depois["tasks"]) == len(antes["tasks"]) and len(depois["approvals"]) == len(antes["approvals"])
    assert depois["summary"]["bloqueios_camada3"] > antes["summary"]["bloqueios_camada3"]
    # rotina criar + toggle reais
    cr = _post(base, "/api/duet/routines", {"nome": "Rotina E2E v0.6", "descricao": "teste", "intervalo_min": 30}).json()
    assert cr["ok"] is True
    rid = cr["routine"]["id"]
    tg = _post(base, f"/api/duet/routines/{rid}/toggle", {}).json()
    assert tg["ok"] is True and tg["routine"]["habilitada"] is False
    # tick real + agendador daemon
    tick = _post(base, "/api/duet/tick", {}).json()
    assert tick["ok"] is True and tick["rotinas_verificadas"] >= 1
    sched = _get(base, "/api/duet/scheduler").json()
    assert sched["ok"] is True and sched["daemon"] is True and sched["ativo"] is True
    assert sched["thread"] == "aria-duet-scheduler"
    # segurança 3 camadas real
    sec = _get(base, "/api/duet/security").json()
    assert sec["ok"] is True and [c["numero"] for c in sec["camadas"]] == [1, 2, 3]
    assert sec["camadas"][2]["status"] == "bloqueado" and sec["taintguard"] is True


# ---------------------------------------------------------------------------
# 6) ChronoBoot voltar_tempo + @excelencia + arquivos/pasta + GitHub honesto + Forge status
# ---------------------------------------------------------------------------
def test_chronoboot_rewind_excelencia_arquivos_pasta_github_e_forge(app_v06):
    base = app_v06["url"]
    # snapshots foram criados pelos turnos reais de chat no teste 1
    snaps = _get(base, "/api/chronoboot/snapshots").json()
    assert snaps["ok"] is True and len(snaps["snapshots"]) >= 1
    first = snaps["snapshots"][0]
    rw = _post(base, "/api/chronoboot/rewind", {"turno": first["turno"]}).json()
    assert rw["ok"] is True and rw["digest_confere"] is True
    assert isinstance(rw["estado_restaurado"], dict) and "resposta" in rw["estado_restaurado"]
    ver = _get(base, "/api/chronoboot/verify").json()
    assert ver["ok"] is True and ver["chain"]["ok"] is True and ver["chain"]["eventos"] >= 2
    # @excelencia: rejeita contraste insuficiente/TODO/transition:all/backdrop-filter em área rolável
    bad = _post(base, "/api/excelencia/audit", {"texto": ".chat-feed { overflow-y: auto; backdrop-filter: blur(4px); } .x { color:#777777; background-color:#888888; transition: all 1s; } TODO: Lorem ipsum"}).json()
    assert bad["ok"] is False and bad["total"] >= 3
    tipos = {p["tipo"] for p in bad["problemas"]}
    assert "TODO" in tipos and "transition: all" in tipos and "contraste_insuficiente" in tipos
    assert any("backdrop-filter" in t for t in tipos)
    clean = _post(base, "/api/excelencia/audit", {"texto": ".chat-feed { overflow-y: auto; color: #ECECE8; background-color: #141413; }"}).json()
    assert clean["ok"] is True and clean["total"] == 0
    # artifacts reais + save auditado
    arts = _get(base, "/api/artifacts").json()
    assert arts["ok"] is True and arts["total"] >= 3
    ok_save = _post(base, "/api/artifacts/save", {"titulo": "E2E limpo", "tipo": "HTML", "codigo": "<div style=\"color:#ECECE8;background:#141413;padding:8px;\">Axia OK</div>"}).json()
    assert ok_save["ok"] is True and ok_save["artifact"]["auditado_excelencia"] is True
    bad_save = _post(base, "/api/artifacts/save", {"titulo": "E2E sujo", "tipo": "HTML", "codigo": "<div>TODO: lorem ipsum</div>"}).json()
    assert bad_save["ok"] is False and "@excelencia" in bad_save["erro"]
    # arquivos/Verbatim-Δ
    txt = "Documento de teste E2E com BLAKE3 e Verbatim-Delta."
    ing = _post(base, "/api/files/ingest", {"nome": "e2e_doc.txt", "tipo": "text/plain",
                                            "conteudo_base64": base64.b64encode(txt.encode()).decode()}).json()
    assert ing["ok"] is True and ing["extraido"] is True and ing["caracteres"] == len(txt)
    assert ing["verbatim_delta"] is True and len(ing["blake3"]) == 64
    assert (app_v06["data_dir"] / "verbatim_files" / (ing["id"] + ".json")).exists()
    fl = _get(base, "/api/files/list").json()
    assert fl["ok"] is True and any(f["id"] == ing["id"] for f in fl["arquivos"])
    # pasta local real + BLAKE3 + índice persistido (caminho absoluto do repo)
    idx = _post(base, "/api/folder/index", {"caminho": str(REPO_ROOT / "aria" / "core")}).json()
    assert idx["ok"] is True and idx["total_arquivos"] >= 5 and len(idx["blake3_agregado"]) == 64
    assert idx["verbatim_delta"] is True
    assert (app_v06["data_dir"] / "folder_indexes" / (idx["id"] + ".json")).exists()
    falha_pasta = _post(base, "/api/folder/index", {"caminho": "pasta_que_nao_existe_xyz"}).json()
    assert falha_pasta["ok"] is False and falha_pasta["honesto"] is True
    # GitHub sem gh/token => diagnóstico honesto (zero sucesso falso)
    gh = _post(base, "/api/github/inspect", {"repo": "Samuklvm/Axia"}).json()
    assert gh["ok"] is False and gh["honesto"] is True and gh["token_exposto"] is False
    assert "gh" in gh["erro"] or "token" in gh["erro"].lower()
    # Axia-Forge-K3.1 status real (0 MUL / MX4 / Exp-029 / perfis)
    forge = _get(base, "/api/forge/status").json()
    assert forge["ok"] is True
    mx = forge["mx4"]
    assert mx["zero_mul_assembly"] is True and mx["mul_instructions_total"] == 0
    assert mx["max_S_b"] == 88080384 and abs(float(mx["int32_headroom"]) - 24.38) < 0.02
    assert mx["sentinel_ff"] == "QNaN" and mx["bf16_nibble_lut"] == 16 and mx["wgsl"]["mul_ops"] == 0
    assert forge["exp029"]["all_gates_ok"] is True
    assert set(forge["perfis"].keys()) == {"A", "B", "C"}


# ---------------------------------------------------------------------------
# 7) Wallpaper local persistente + Axia-Mesh + projetos + HTML/CSS/JS servidos sem regressão
# ---------------------------------------------------------------------------
def test_wallpaper_local_mesh_projetos_e_auditoria_estatica_html_servido(app_v06):
    base = app_v06["url"]
    # wallpaper real salvo em ARIA_DATA_DIR/wallpapers
    wp = _post(base, "/api/settings/wallpaper", {"data_url": PNG_1X1_DATA_URL, "nome": "e2e_wall.png"}).json()
    assert wp["ok"] is True and wp["wallpaper_origem"] == "usuario" and wp["wallpaper_nome"] == "e2e_wall.png"
    assert wp["wallpaper_arquivo"]["ok"] is True
    wpdir = app_v06["data_dir"] / "wallpapers"
    assert (wpdir / "wallpaper.png").exists() and (wpdir / "current.json").exists()
    st = _get(base, "/api/settings").json()
    assert st["settings"]["wallpaper_origem"] == "usuario" and st["settings"]["wallpaper_data_url"] == PNG_1X1_DATA_URL
    rm = _post(base, "/api/settings/wallpaper", {"remover": True}).json()
    assert rm["ok"] is True and rm["removido"] is True and rm["wallpaper_origem"] == "none"
    assert not (wpdir / "wallpaper.png").exists()
    # Axia-Mesh: troca de máquina alvo real + conta
    sel = _post(base, "/api/mesh/machines/maq_build/select", {}).json()
    assert sel["maquina_alvo_id"] == "maq_build"
    assert _get(base, "/api/settings").json()["settings"]["maquina_alvo_id"] == "maq_build"
    _post(base, "/api/mesh/machines/pc_local/select", {})
    acc = _post(base, "/api/mesh/account", {"acao": "conectar_google", "email": "e2e@gmail.com"}).json()
    assert acc["ok"] is False and acc.get("honesto") is True and acc["account"]["google_conectada"] is False
    assert "Google" in acc["erro"]
    loc = _post(base, "/api/mesh/account", {"acao": "desconectar"}).json()
    assert loc["ok"] is True and loc["account"]["google_conectada"] is False and loc["account"]["tipo"] == "local"
    # projetos: criar e listar
    pc = _post(base, "/api/projects", {"nome": "Projeto E2E", "descricao": "teste"}).json()
    assert pc["ok"] is True and any(p["nome"] == "Projeto E2E" for p in pc["projects"])
    # Configurações em página inteira /settings/<secao> (SPA fallback) e HTML servido
    rset = _get(base, "/settings/general")
    assert rset.status_code == 200 and "<title>Aria Studio — Axia Gen-6</title>" in rset.text
    html = _get(base, "/").text
    css = _get(base, "/portal.css").text
    js = _get(base, "/portal.js").text
    # auditoria estática: 0 transition: all, 0 backdrop-filter, #6CB8C6 padrão e fontes do Claude
    assert "transition: all" not in html and "transition: all" not in css and "transition: all" not in js
    assert "backdrop-filter" not in html and "backdrop-filter" not in css and "backdrop-filter" not in js
    assert "--bg-app: #141413;" in css and "--accent: #6CB8C6;" in css
    assert "Anthropic Serif" in css and "Source Serif 4" in css and "Anthropic Sans" in css
    assert "Source Sans 3" in css and "Atkinson Hyperlegible Next" in css and "JetBrains Mono" in css
    assert "--sidebar-w: 286px;" in css and "--sidebar-rail: 56px;" in css
    assert ".duet-tasks-drawer.is-open {" in css and "width: 419px;" in css
    assert 'href="/portal.css"' in html and 'src="/portal.js"' in html
    assert 'id="portal-root" data-app="AriaStudio"' in html and 'id="view-settings"' in html
    assert 'id="sbName"' in html and "Axia v0.6.7 · Local" in html
    import re as _re
    body_rule = _re.search(r"html, body \{([^}]*)\}", css, _re.S)
    assert body_rule and "background-color: var(--bg-app);" in body_rule.group(1)
    assert "gradient" not in body_rule.group(1)
    assert "/api/chat/stream" in js and "/api/duet/feed" in js and "/api/settings/wallpaper" in js
