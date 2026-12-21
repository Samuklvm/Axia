"""Testes do Bloco 3 v0.6.3 — Axia-Mesh MLS-Diode: transporte real AEAD anti-PromptEcho (EXP-033)."""
from __future__ import annotations

import base64
import json
import os
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest
import requests

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
ARIA_DIR = REPO_ROOT / "aria"


class _PassiveProxy(threading.Thread):
    def __init__(self, server_port: int) -> None:
        super().__init__(daemon=True)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.settimeout(0.2)
        self.port = int(self.sock.getsockname()[1])
        self.server = ("127.0.0.1", int(server_port))
        self.client = None
        self.running = True
        self.records = []
        self._lock = threading.Lock()

    def run(self) -> None:
        while self.running:
            try:
                data, addr = self.sock.recvfrom(65535)
            except socket.timeout:
                continue
            except OSError:
                break
            if addr == self.server:
                direction, dst = "s2c", self.client
            else:
                direction, dst = "c2s", self.server
                self.client = addr
            with self._lock:
                self.records.append({"dir": direction, "len": len(data), "raw": bytes(data)})
            if dst is not None:
                try:
                    self.sock.sendto(data, dst)
                except OSError:
                    pass

    def stop(self) -> None:
        self.running = False
        try:
            self.sock.close()
        except Exception:
            pass
        if self.is_alive():
            self.join(timeout=2.0)


def test_mesh_transporte_real_handshake_ecoado_rotacao_e_ataques():
    from axia_mesh.mls_diode_transport import FRAME_SIZE, MeshNode

    srv = MeshNode(name="srv", host="127.0.0.1", port=0, cadence_ms=2.0, diode=True, echo=True)
    cli = MeshNode(name="cli", host="127.0.0.1", port=0, cadence_ms=2.0, diode=True, echo=True)
    st = srv.start(generate_code=True)
    code = st["pairing_code"]
    cli.start(generate_code=False)
    proxy = _PassiveProxy(srv.port)
    proxy.start()
    try:
        assert code and len(code) == 6 and code.isdigit()
        conn = cli.connect("127.0.0.1", proxy.port, code, expected_fingerprint=srv.fingerprint, timeout=5.0)
        assert conn["ok"] is True and conn["protocolo"] == "MLS-Diode-v1"
        assert cli.peer_fingerprint == srv.fingerprint and srv.peer_fingerprint == cli.fingerprint
        # código errado não estabelece sessão (AEAD do handshake falha)
        bad = MeshNode(name="bad", host="127.0.0.1", port=0, cadence_ms=2.0, diode=True)
        bad.start(generate_code=False)
        try:
            wrong = bad.connect("127.0.0.1", srv.port, "000000" if code != "000000" else "111111",
                                expected_fingerprint=srv.fingerprint, timeout=1.2)
            assert wrong["ok"] is False
        finally:
            bad.stop()
        # 30 mensagens de 1 B a 4 KiB com eco exato
        sizes = [1, 16, 64, 228, 229, 512, 1024, 2048, 3000, 4096]
        for i in range(30):
            sz = sizes[i % len(sizes)]
            payload = bytes(((j * 31 + i * 7 + sz) % 251) for j in range(sz))
            assert cli.send_message(payload, timeout=10.0) == payload
        deleg = cli.delegate(consulta="Qual a capital do Brasil?",
                             delta={"chave": "cfg.porta_api", "de": "8443", "para": "9090"}, timeout=10.0)
        assert deleg["ok"] is True and deleg["tipo_proveniencia"] == "NaoConfiavel[MeshMsg]"
        assert deleg["taintguard"]["pode_gravar_dbsp_trusted"] is False
        # rotação de época nos dois sentidos (fresh X25519 + HKDF-BLAKE3)
        r1 = cli.rotate_epoch(timeout=5.0)
        assert r1["ok"] is True and r1["epoch"] == cli.epoch == srv.epoch == 1
        assert cli.ping(b"pos-rot1", timeout=5.0)["echo_ok"] is True
        r2 = srv.rotate_epoch(timeout=5.0)
        assert r2["ok"] is True and r2["epoch"] == cli.epoch == srv.epoch == 2
        assert cli.ping(b"pos-rot2", timeout=5.0)["echo_ok"] is True
        # replay (frames c2s capturados pelo observador) + adulteração AEAD (10 cada) => 100% rejeitados
        with proxy._lock:
            c2s = [r["raw"] for r in proxy.records if r["dir"] == "c2s" and r["len"] == FRAME_SIZE]
        replay = c2s[-10:]
        assert len(replay) == 10
        b0 = dict(srv.stats)
        for fr in replay:
            cli.inject_raw(fr)
            time.sleep(0.02)
        time.sleep(0.2)
        assert srv.stats["rx_rejected_replay"] - b0["rx_rejected_replay"] == 10
        b1 = dict(srv.stats)
        for _ in range(10):
            assert cli.forge_next_tampered_frame(True) is not None
            time.sleep(0.02)
        time.sleep(0.2)
        assert srv.stats["rx_rejected_aead"] - b1["rx_rejected_aead"] == 10
        assert cli.send_message(b"apos-ataques", timeout=10.0) == b"apos-ataques"
        # auditoria passiva: todo datagrama UDP é exatamente 256 B (0 bits de vazamento de tamanho)
        with proxy._lock:
            lens = [r["len"] for r in proxy.records]
        assert lens and set(lens) == {FRAME_SIZE}
        assert srv.stats["tx_chaff"] + cli.stats["tx_chaff"] > 0
        assert {str(k) for k in srv._tx_sizes} == {"256"} and {str(k) for k in cli._rx_sizes} == {"256"}
    finally:
        cli.stop()
        srv.stop()
        proxy.stop()


def test_mesh_api_endpoints_reais_e_wrappers_ax(tmp_path):
    from axia_lang.parser import parse_file, parse_source
    from axia_lang.runtime import Runtime
    from axia_lang.typechecker import check_program
    from axia_mesh.mls_diode_transport import FRAME_SIZE, MeshNode, mesh_api, stop_all_nodes

    wd = str(tmp_path / "wd")
    Path(wd).mkdir(parents=True, exist_ok=True)

    def call(method, path, body=None):
        raw = json.dumps(body or {}, ensure_ascii=False)
        return json.loads(mesh_api(method, path, raw, workdir=wd))

    # rotas antigas de conta/máquinas não são capturadas pelo transporte
    assert mesh_api("GET", "/api/mesh/machines", "{}", workdir=wd) == ""
    assert mesh_api("GET", "/api/settings", "{}", workdir=wd) == ""
    st0 = call("GET", "/api/mesh/transport/status")
    assert st0["ok"] is True and st0["rodando"] is False and st0["frame_size"] == FRAME_SIZE
    assert st0["transporte"] == "MLS-Diode-v1" and st0["zero_leak_tamanho"] is True
    assert set(st0["primitivas"]) == {"X25519", "HKDF-BLAKE3", "ChaCha20-Poly1305"}

    started = call("POST", "/api/mesh/node/start", {"nome": "aria-mesh-test", "diode": True, "cadence_ms": 2.0})
    assert started["ok"] is True and started["rodando"] is True and started["porta"] > 0
    code = call("GET", "/api/mesh/pair/code")
    assert code["ok"] is True and len(code["pairing_code"]) == 6 and code["pairing_code_6_digitos"] == code["pairing_code"]

    cli = MeshNode(name="ext-cli", host="127.0.0.1", port=0, cadence_ms=2.0, diode=True, echo=True)
    cli.start(generate_code=False)
    try:
        conn = cli.connect("127.0.0.1", code["porta"], code["pairing_code"],
                           expected_fingerprint=code["fingerprint"], timeout=5.0)
        assert conn["ok"] is True
        ping = call("POST", "/api/mesh/ping", {"payload": "ping-endpoint"})
        assert ping["ok"] is True and ping["echo_ok"] is True
        assert ping["tipo_proveniencia"] == "NaoConfiavel[MeshMsg]"
        assert ping["taintguard"]["pode_gravar_dbsp_trusted"] is False
        deleg = call("POST", "/api/mesh/delegate", {"consulta": "Qual a capital do Brasil?"})
        assert deleg["ok"] is True and deleg["tipo_proveniencia"] == "NaoConfiavel[MeshMsg]"
        assert deleg["taintguard"]["quarentena"] is True and deleg["bytes_resposta"] > 0
        sent = call("POST", "/api/mesh/send", {"payload_b64": base64.b64encode(b"abc-123").decode("ascii")})
        assert sent["ok"] is True and sent["bytes"] == 7
        assert base64.b64decode(sent["resposta_b64"]) == b"abc-123"
        rot = call("POST", "/api/mesh/epoch/rotate", {})
        assert rot["ok"] is True and rot["epoch"] == 1 and rot["status"]["epoch"] == 1
        assert cli.epoch == 1
        cli_d = call("POST", "/api/mesh/diode", {"enabled": False})
        assert cli_d["ok"] is True and cli_d["diode"] is False
        st1 = call("GET", "/api/mesh/transport/status")
        assert st1["rodando"] is True and st1["sessao_ativa"] is True and st1["epoch"] == 1
        assert st1["stats"]["epochs_rotated"] == 1
    finally:
        stopped = call("POST", "/api/mesh/node/stop", {})
        assert stopped["ok"] is True and stopped["rodando"] is False
        cli.stop()
        stop_all_nodes()

    # wrappers .ax: parse + typecheck + execução real via Runtime/namespace gen6.mesh_api
    axm = ARIA_DIR / "core" / "axia_mesh.ax"
    src = axm.read_text(encoding="utf-8")
    assert "gen6.mesh_api" in src and "/api/mesh/transport/status" in src
    p = parse_file(axm)
    assert check_program(p)["ok"] is True
    rt = Runtime(p, workdir=Path(wd))
    out = json.loads(rt.call_ax_handler("am_transporte_status", [], {}))
    assert out["ok"] is True and out["transporte"] == "MLS-Diode-v1" and out["rodando"] is False
    assert json.loads(rt.call_ax_handler("am_node_parar", [], {}))["ok"] is True
    assert rt.call_ax_handler("am_manipular_api", ["GET", "/api/mesh/machines", "{}"], {}) == ""
    assert rt._gen6_mesh_api("GET", "/api/mesh/machines", "{}") == ""
    names = {f.name for f in p.functions}
    for fn in ("am_manipular_api", "am_transporte_status", "am_node_iniciar", "am_node_parar",
               "am_pair_code", "am_pair_connect", "am_rotate_epoch", "am_diode", "am_ping",
               "am_delegate", "am_enviar"):
        assert fn in names, fn
    ag = (ARIA_DIR / "core" / "agente_aria.ax").read_text(encoding="utf-8")
    assert "importar aria.core.axia_mesh;" in ag and "am_manipular_api(metodo, rota, corpo)" in ag


@pytest.fixture(scope="module")
def app_v063_mesh(tmp_path_factory):
    work = tmp_path_factory.mktemp("aria_v063_mesh")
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
    proc = subprocess.Popen(
        [sys.executable, "-m", "axia_lang", "run", str(ARIA_DIR / "app" / "aria_desktop.ax"),
         "--workdir", str(work)],
        cwd=str(REPO_ROOT), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace",
    )
    url = None
    deadline = time.time() + 120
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
            raise AssertionError("timeout aguardando URL do app v0.6.3 em headless")
        yield {"url": url, "work": work, "proc": proc}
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


def test_http_api_mesh_transport_e_ui_rede(app_v063_mesh):
    from axia_mesh.mls_diode_transport import MeshNode

    base = app_v063_mesh["url"]
    st0 = requests.get(base + "/api/mesh/transport/status", timeout=20).json()
    assert st0["ok"] is True and st0["rodando"] is False and st0["transporte"] == "MLS-Diode-v1"
    assert st0["frame_size"] == 256 and st0["zero_leak_tamanho"] is True
    started = requests.post(base + "/api/mesh/node/start", json={"nome": "aria-e2e", "diode": True, "cadence_ms": 2.0}, timeout=20).json()
    assert started["ok"] is True and started["rodando"] is True and started["porta"] > 0
    code = requests.get(base + "/api/mesh/pair/code", timeout=20).json()
    assert code["ok"] is True and len(code["pairing_code"]) == 6
    cli = MeshNode(name="e2e-cli", host="127.0.0.1", port=0, cadence_ms=2.0, diode=True, echo=True)
    cli.start(generate_code=False)
    try:
        conn = cli.connect("127.0.0.1", code["porta"], code["pairing_code"],
                           expected_fingerprint=code["fingerprint"], timeout=5.0)
        assert conn["ok"] is True
        ping = requests.post(base + "/api/mesh/ping", json={"payload": "ping-http"}, timeout=20).json()
        assert ping["ok"] is True and ping["echo_ok"] is True and ping["tipo_proveniencia"] == "NaoConfiavel[MeshMsg]"
        deleg = requests.post(base + "/api/mesh/delegate", json={"consulta": "Qual é a capital do Brasil?"}, timeout=20).json()
        assert deleg["ok"] is True and deleg["taintguard"]["pode_gravar_dbsp_trusted"] is False
        assert deleg["tipo_proveniencia"] == "NaoConfiavel[MeshMsg]"
        rot = requests.post(base + "/api/mesh/epoch/rotate", json={}, timeout=20).json()
        assert rot["ok"] is True and rot["epoch"] == 1 and cli.epoch == 1
        dio = requests.post(base + "/api/mesh/diode", json={"enabled": False}, timeout=20).json()
        assert dio["ok"] is True and dio["diode"] is False
        st1 = requests.get(base + "/api/mesh/transport/status", timeout=20).json()
        assert st1["rodando"] is True and st1["sessao_ativa"] is True and st1["epoch"] == 1
        assert st1["stats"]["epochs_rotated"] == 1
    finally:
        cli.stop()
        stopped = requests.post(base + "/api/mesh/node/stop", json={}, timeout=20).json()
        assert stopped["ok"] is True and stopped["rodando"] is False
    # rotas antigas de conta/máquinas preservadas
    assert requests.get(base + "/api/mesh", timeout=20).json()["ok"] is True
    # UI compilada: seção "Rede / Axia-Mesh" conectada aos endpoints reais
    js = requests.get(base + "/portal.js", timeout=20).text
    for tok in ("Rede / Axia-Mesh", "/api/mesh/transport/status", "/api/mesh/node/start", "/api/mesh/node/stop",
                "/api/mesh/pair/code", "/api/mesh/pair/connect", "/api/mesh/epoch/rotate", "/api/mesh/diode",
                "/api/mesh/ping", "/api/mesh/delegate", "btnMeshStart", "btnMeshRotate", "btnMeshPing",
                "btnMeshDelegate", "NaoConfiavel[MeshMsg]"):
        assert tok in js, tok
    assert "backdrop-filter" not in js and "transition: all" not in js


def test_exp033_artefatos_e_gates():
    p = REPO_ROOT / "experimentos" / "EXP-033-axia-mesh-mls-diode" / "resultados" / "run_01"
    d = json.loads((p / "resultado_exp033_run_01.json").read_text(encoding="utf-8"))
    s = d["summary"]
    assert d["ok"] is True and s["all_gates_ok"] is True
    assert s["handshake_ok"] is True and s["fingerprint_ok"] is True
    assert s["mensagens_enviadas"] == 50 and s["mensagens_eco_exato"] == 50
    assert s["tamanhos_msg_min_bytes"] == 1 and s["tamanhos_msg_max_bytes"] == 4096
    assert s["replay_rejeicao_pct"] == 100.0 and s["adulteracao_rejeicao_pct"] == 100.0
    assert s["rejeicao_total_pct"] == 100.0 and s["sessao_integra_pos_ataques"] is True
    assert s["mi_prompt_echo_bits"] == 0.0 and s["variancia_tamanho"] == 0.0
    assert s["tamanho_frame_unico"] == [256] and s["bits_vazamento_tamanho"] == 0.0
    assert s["epochs_rotacionadas"] >= 2 and s["epoch_sincronizado"] is True
    assert s["delegacao_untrusted_ok"] is True
    assert d["auditoria_trafego"]["tamanho_constante_256b"] is True
    for fn in ("resumo_exp033_run_01.csv", "exp033_axia_mesh_mls_diode.png", "conclusao.md"):
        assert (p / fn).exists() and (p / fn).stat().st_size > 50
