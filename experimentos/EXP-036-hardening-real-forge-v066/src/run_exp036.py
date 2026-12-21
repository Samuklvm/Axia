"""EXP-036 — Hardening Total v0.6.6: forja streaming real, MX4Engine integrado <=200 MiB,
concorrência/DBSP persistente/Mesh rate-limit/CIM real (G1..G3, 100% local).

Uso:
  python experimentos/EXP-036-hardening-real-forge-v066/src/run_exp036.py
  python experimentos/EXP-036-hardening-real-forge-v066/src/run_exp036.py --out-dir <tmp>
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import platform
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[3]
SRC_DIR = Path(__file__).resolve().parent
for _p in (str(ROOT), str(SRC_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

EXP_DIR = ROOT / "experimentos" / "EXP-036-hardening-real-forge-v066"
OUT01 = EXP_DIR / "resultados" / "run_01"
JSON_NAME = "resultado_exp036_run_01.json"
CSV_NAME = "resumo_exp036_run_01.csv"
PNG_NAME = "exp036_hardening_real_forge_v066.png"
QWEN_ST = ROOT / ".cache_models" / "Qwen2.5-0.5B-Instruct" / "model.safetensors"
PROXY_AXPKG = ROOT / ".cache_models" / "proxy_k31_exp029d.axpkg"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _rss_mb() -> float:
    try:
        import psutil
        return round(float(psutil.Process().memory_info().rss) / (1024 * 1024), 2)
    except Exception:
        return 0.0


def _peak_rss_mb() -> float:
    try:
        import psutil
        mi = psutil.Process().memory_info()
        v = getattr(mi, "peak_wset", None) or mi.rss
        return round(float(v) / (1024 * 1024), 2)
    except Exception:
        return _rss_mb()


# ---------------------------------------------------------------------------
# G1 — Forja real streaming safetensors (Qwen2.5-0.5B local) + resume BLAKE3
# ---------------------------------------------------------------------------
def _mk_synth_idx(root: Path, layers=(19, 20), size: int = 40000) -> Path:
    import blake3
    root.mkdir(parents=True, exist_ok=True)
    out = []
    for L in layers:
        raw = (f"layer-{L}-exp036-".encode() * (size // 12 + 32))[:size]
        (root / f"L{L}.bin").write_bytes(raw)
        out.append({"layer": L, "shards": [{"path": f"L{L}.bin", "bytes": len(raw),
                                            "blake3": blake3.blake3(raw).hexdigest()}]})
    ip = root / "model.safetensors.index.json"
    ip.write_text(json.dumps({"name": "exp036synth", "model": "synthetic-explicit", "layers": out}), encoding="utf-8")
    return ip


def run_g1(work: Path) -> Dict[str, Any]:
    from axia_forge import hf_stream as HFS, local_forge_k31 as LF
    out: Dict[str, Any] = {"ok": False, "fonte": "safetensors_real_local", "modelo": "Qwen/Qwen2.5-0.5B-Instruct"}
    # 1) schema inválido -> erro explícito, zero fallback sintético
    bad = work / "bad_index.json"
    bad.write_text(json.dumps({"metadata": {"total_size": 1}}), encoding="utf-8")
    try:
        HFS.parse_hf_safetensors_index(str(bad))
        out["schema_invalido_rejeitado"] = False
        out["erro_schema"] = "não levantou ValueError"
    except ValueError as exc:
        out["schema_invalido_rejeitado"] = True
        out["erro_schema"] = str(exc)[:180]
    # 2) bordas de página <II>
    maxp = LF.PAGE_PAYLOAD_MAX
    edges_ok = True
    for size in (0, 1, maxp - 1, maxp, maxp + 1, LF.PAGE_SIZE - 3, LF.PAGE_SIZE - 2, LF.PAGE_SIZE - 1, LF.PAGE_SIZE):
        data = os.urandom(size) if size else b""
        blob, hs = LF.selar_paginas(data)
        if len(blob) != len(hs) * LF.PAGE_SIZE or LF.descompactar_paginas(blob, hs) != data:
            edges_ok = False
            break
    out["paginas_bordas_ok"] = edges_ok
    # 3) forja real com pausa após camada 0 + corrupção injetada + resume
    g = work / "g1"; g.mkdir(parents=True, exist_ok=True)
    hot, cold, tmp, outd = g / "hot", g / "cold", g / "tmp", g / "out"
    tmp.mkdir(parents=True, exist_ok=True)
    (tmp / "forge.pause").write_text("pausa g1\n", encoding="utf-8")
    rss0 = _rss_mb(); rss_peak = rss0
    env = dict(os.environ)
    env["AXIA_STORAGE_CONFIG"] = str(g / "storage_paths.json")
    env["AXIA_HOT_DIR"] = str(hot); env["AXIA_COLD_DIR"] = str(cold); env["AXIA_TEMP_DIR"] = str(tmp)
    old_env = dict(os.environ)
    os.environ.update({k: env[k] for k in ("AXIA_STORAGE_CONFIG", "AXIA_HOT_DIR", "AXIA_COLD_DIR", "AXIA_TEMP_DIR")})
    try:
        t0 = time.perf_counter()
        r1 = LF.forjar_local_k31(QWEN_ST, outd, profile="72gib", storage_mode="split", layers="0..1",
                                 hot_dir=str(hot), cold_dir=str(cold), temp_dir=str(tmp), schedule="",
                                 ablate="off", resume=True, force=True, model="Qwen/Qwen2.5-0.5B-Instruct")
        rss_peak = max(rss_peak, _peak_rss_mb(), _rss_mb())
        paused_ok = bool(r1.get("ok") and r1.get("paused") and r1.get("layers_done") == [0])
        out["pausa_camada0"] = paused_ok
        hot_p = Path(r1.get("hot_path") or (outd / "model.axpkg.hot"))
        # corrompe 1 byte da primeira página hot (abaixo do corte)
        raw = bytearray(hot_p.read_bytes())
        raw[32] ^= 0xFF
        hot_p.write_bytes(bytes(raw))
        try:
            (tmp / "forge.pause").unlink()
        except Exception:
            pass
        r2 = LF.forjar_local_k31(QWEN_ST, outd, profile="72gib", storage_mode="split", layers="0..1",
                                 hot_dir=str(hot), cold_dir=str(cold), temp_dir=str(tmp), schedule="",
                                 ablate="off", resume=True, force=False, model="Qwen/Qwen2.5-0.5B-Instruct")
        rss_peak = max(rss_peak, _peak_rss_mb(), _rss_mb())
        out["segundos_forja"] = round(time.perf_counter() - t0, 2)
        man = r2.get("manifest") or {}
        hot_p = Path(r2.get("hot_path") or hot_p)
        cold_p = Path(r2.get("cold_path") or (cold / "model.axpkg.cold"))
        vh = LF.verificar_paginas(hot_p.read_bytes(), man.get("hot", {}).get("page_hashes", [])) if hot_p.exists() else {"ok": False}
        vc = LF.verificar_paginas(cold_p.read_bytes(), man.get("cold", {}).get("page_hashes", [])) if cold_p.exists() else {"ok": False}
        li = (man.get("layers_info") or [{}])[0]
        groups = li.get("grupos") or []
        out.update({
            "ok": bool(r2.get("ok") and paused_ok and out["schema_invalido_rejeitado"] and edges_ok and vh.get("ok") and vc.get("ok")),
            "layers_done": r2.get("layers_done"),
            "fonte_pipeline": man.get("fonte_pipeline"),
            "resume_info": r2.get("resume_info"),
            "resume_detectou_corrupcao": bool((r2.get("resume_info") or {}).get("corrupt")),
            "resume_paginas_corrompidas": int((r2.get("resume_info") or {}).get("paginas_corrompidas", 0)),
            "zero_fallback_sintetico": bool(man.get("fonte_pipeline") == "safetensors_real"
                                            and out["schema_invalido_rejeitado"]
                                            and all(g.get("streaming") for g in groups)),
            "ram_pico_mb": round(rss_peak, 2),
            "ram_limite_6gib_ok": bool(rss_peak <= 6.0 * 1024.0),
            "hot_bytes": hot_p.stat().st_size if hot_p.exists() else 0,
            "cold_bytes": cold_p.stat().st_size if cold_p.exists() else 0,
            "hot_paginas": len(man.get("hot", {}).get("page_hashes", [])),
            "cold_paginas": len(man.get("cold", {}).get("page_hashes", [])),
            "paginas_hot_validas_pct": vh.get("validas_pct"),
            "paginas_cold_validas_pct": vc.get("validas_pct"),
            "tensores_camada0": li.get("tensores"),
            "grupos": [{"grupo": gg.get("grupo"), "n_matrizes": gg.get("n_matrizes"),
                        "K_bases": gg.get("K_bases"), "passes": gg.get("passes"),
                        "cosseno": round(float(gg.get("cosseno_saida") or 0.0), 5),
                        "bytes_raw_bf16": gg.get("bytes_raw_bf16"), "bytes": gg.get("bytes")}
                       for gg in groups],
            "temps_final_bytes": r2.get("temps_final_bytes"),
            "ablate": man.get("ablate"),
            "manifest_blake3": r2.get("manifest_blake3"),
            "bytes_escritos_total": int(out.get("hot_bytes", 0)) + int(out.get("cold_bytes", 0)),
            "segundos_rss": _rss_mb(),
        })
    except Exception as exc:
        out["erro"] = f"{type(exc).__name__}: {exc}"
    finally:
        os.environ.clear(); os.environ.update(old_env)
        shutil.rmtree(g, ignore_errors=True)
    return out


# ---------------------------------------------------------------------------
# G2 — MX4Engine integrado via LLMBridgeRuntime (<=200 MiB) + GatedDSA/KDA/HotCold
# ---------------------------------------------------------------------------
_G2_HELPER = r"""
import json, sys, time
from pathlib import Path
sys.path.insert(0, r"__ROOT__")
import psutil
from axia_lang.runtime import LLMBridgeRuntime

class _Work:
    def __init__(self, wd):
        self.workdir = Path(wd)
        self.audit = {}

work = _Work(r"__WORK__")
llm = LLMBridgeRuntime(work, temperatura=0.0, top_p=1.0, seed=42, max_tokens=4)
rss0 = psutil.Process().memory_info().rss / (1024*1024)
t0 = time.perf_counter()
resp = llm.chat("Você é a Aria. Responda em português, curto.", "Responda apenas: 2+2=4", temperatura=0.0, max_tokens=4)
dt = time.perf_counter() - t0
backend = getattr(llm, "_runtime", None)
mi = psutil.Process().memory_info()
peak = float(getattr(mi, "peak_wset", None) or mi.rss) / (1024*1024)
rss_now = float(mi.rss) / (1024*1024)
info = {}
try:
    info = json.loads(llm.motor_info_json())
except Exception as exc:
    info = {"erro": str(exc)}
calls = list(getattr(backend, "calls", []) or [])
eng_stats = {}
cache_stats = {}
try:
    eng_stats = dict(backend.engine.stats)
except Exception:
    pass
try:
    cache_stats = backend.engine.reader.cache_stats()
except Exception:
    pass
print(json.dumps({
    "ok": bool(resp) and len(resp) > 0, "resposta": resp[:160], "segundos": round(dt, 2),
    "rss0_mb": round(rss0, 2),
    "rss_now_mb": round(rss_now, 2), "rss_pico_mb": round(peak, 2),
    "motor": info, "calls": calls[-1:] if calls else [],
    "engine_stats": eng_stats, "cache": cache_stats,
}, ensure_ascii=False))
"""


def run_g2(work: Path) -> Dict[str, Any]:
    from axia_forge import local_forge_k31 as LF
    from axia_engine import axpkg_v65_runtime as RT
    out: Dict[str, Any] = {"ok": False}
    if not PROXY_AXPKG.exists():
        out["erro"] = "cartucho proxy_k31_exp029d.axpkg ausente"
        return out
    g = work / "g2"; g.mkdir(parents=True, exist_ok=True)
    cfg = g / "aria_settings.json"
    cfg.write_text(json.dumps({"motor_ativo": "axia_mx4_0mul",
                               "cerebro_local_ativo": "proxy_k31_exp029d.axpkg",
                               "modelo_ativo": "Axia Engine MX4 · Qwen2.5-0.5B proxy"}), encoding="utf-8")
    helper = g / "helper_g2.py"
    helper.write_text(_G2_HELPER.replace("__ROOT__", str(ROOT)).replace("__WORK__", str(g)), encoding="utf-8")
    env = dict(os.environ)
    env.update({"PYTHONIOENCODING": "utf-8", "ARIA_CONFIG_PATH": str(cfg),
                "ARIA_DATA_DIR": str(g / ".aria"), "ARIA_DB_PATH": str(g / "aria_core_db.json"),
                "ARIA_TEST_ISOLATED": "1", "AXIA_STORAGE_CONFIG": str(g / "storage_paths.json"),
                "AXIA_VAULT_PATH": str(g / "vault.dpapi"), "ARIA_WEB_OFFLINE": "1"})
    env.pop("ARIA_LLM_DISABLED", None)
    try:
        proc = subprocess.run([sys.executable, str(helper)], cwd=str(ROOT), env=env,
                              capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
        if proc.returncode != 0:
            out["erro"] = (proc.stderr or proc.stdout)[-600:]
            return out
        d = json.loads(proc.stdout.strip().splitlines()[-1])
        motor = d.get("motor") or {}
        eng = d.get("engine_stats") or {}
        out.update({
            "chat_ok": bool(d.get("ok")), "resposta": d.get("resposta"),
            "segundos_chat": d.get("segundos"), "rss_pico_mb": d.get("rss_pico_mb"),
            "rss_limite_200mib_ok": bool(float(d.get("rss_pico_mb") or 999) <= 200.0),
            "motor": motor,
            "motor_axia_mx4_0mul": bool(motor.get("motor") == "axia_mx4_0mul"),
            "pool_threads": int(eng.get("prefetch_threads", -1)),
            "pool_threads_le_2": bool(int(eng.get("prefetch_threads", 99)) <= 2),
            "prefetch_tasks": int(eng.get("prefetch_tasks", 0)),
            "cache_mib": float((d.get("cache") or {}).get("cache_mib", 0.0)),
            "zero_mul_kernel_apenas": bool("kernels MX4Native" in str(motor.get("nota_honesta", ""))),
        })
        # Gated DSA: 0-MUL por shift-add exato + auditoria AST
        from axia_engine.axpkg_v65_runtime import auditar_gated_dsa_zero_mul
        aud = auditar_gated_dsa_zero_mul()
        dsa = RT.GatedDSATop2048()
        scores = [float((i * 37) % 1000) for i in range(512)]
        gates = [1.0 if i % 2 == 0 else 0.1 for i in range(512)]
        sel = dsa.selecionar(scores, gates)
        eff_ref = sorted([scores[i] * gates[i] for i in range(512)], reverse=True)[:512]
        sel_eff = [scores[i] * gates[i] for i in sel["indices"]]
        out["gated_dsa"] = {"audit": aud, "zero_mul_gate_verdadeiro": bool(aud.get("zero_mul") and sel.get("zero_mul_gate")),
                            "precisao_max_diff": round(max(abs(a - b) for a, b in zip(sorted(sel_eff, reverse=True), eff_ref)), 12)}
        # KDA binário preserva 0x00 finais
        kda = RT.KDAPagedState(g / "kda.bin", n_states=4, state_bytes=4096)
        payload = b"\x01\x02\x00\x00\xff\x00"
        kda.escrever(1, payload, b"anchor-g2")
        lido = kda.ler(1, b"anchor-g2")
        out["kda_binario"] = {"ok": bool(lido.get("dados") == payload), "len": len(lido.get("dados") or b""),
                              "esperado_len": len(payload)}
        # DuoRate absoluto
        blob = RT.DuoRatePrefixReader.construir({"a": b"A" * 50, "b": b"B" * 50, "c": b"C" * 10})
        rd = RT.DuoRatePrefixReader(blob)
        p1 = rd.ler_prefixo(50); p2 = rd.ler_prefixo(1000); p_back = rd.ler_prefixo(50)
        out["duorate_absoluto"] = {"p1": p1["lido_bytes"], "p2": p2["lido_bytes"], "p_back": p_back["lido_bytes"],
                                   "modo": p1.get("modo")}
        # HotColdSplitReader: pool persistente + medição real sequencial vs paralela
        idx = _mk_synth_idx(g / "src", layers=(19, 20))
        r = LF.forjar_local_k31(idx, g / "out", profile="72gib", storage_mode="split", layers="all",
                                hot_dir=str(g / "hot"), cold_dir=str(g / "cold"), temp_dir=str(g / "tmp"),
                                schedule="", resume=True, ablate="off")
        reader = RT.HotColdSplitReader(r["manifest_path"], max_workers=2)
        nh = min(2, len(reader.hot_hashes)); nc = min(2, len(reader.cold_hashes))
        pf = reader.prefetch(list(range(nh)), list(range(nc)), paralelo=True)
        out["hotcold"] = {"ok": bool(pf.get("ok") and r.get("ok")), "paralelo": bool(pf.get("paralelo")),
                          "tempo_paralelo_ms": pf.get("tempo_ms"),
                          "tempo_sequencial_real_ms": reader.stats.get("tempo_sequencial_real_ms"),
                          "medicao_real": bool((reader.stats.get("tempo_sequencial_real_ms") or 0) > 0),
                          "workers": reader.stats.get("workers"),
                          "pool_persistente": bool(getattr(reader, "_pool", None) is not None)}
        try:
            reader.close()
        except Exception:
            pass
        out["ok"] = bool(out.get("chat_ok") and out.get("rss_limite_200mib_ok") and out.get("motor_axia_mx4_0mul")
                         and out.get("pool_threads_le_2") and out["gated_dsa"]["zero_mul_gate_verdadeiro"]
                         and out["gated_dsa"]["precisao_max_diff"] <= 1e-9
                         and out["kda_binario"]["ok"] and out["hotcold"]["ok"]
                         and out["hotcold"]["medicao_real"] and out["duorate_absoluto"]["modo"] == "absoluto")
    except Exception as exc:
        out["erro"] = f"{type(exc).__name__}: {exc}"
    finally:
        shutil.rmtree(g, ignore_errors=True)
    return out


# ---------------------------------------------------------------------------
# G3 — Concorrência/DBSP/Mesh/CIM
# ---------------------------------------------------------------------------
def _spawn_app(work: Path, extra_env: Optional[Dict[str, str]] = None):
    url_file = work / "url.txt"; stop_file = work / "stop.txt"
    env = dict(os.environ)
    env.update({
        "PYTHONIOENCODING": "utf-8", "ARIA_HEADLESS": "1", "ARIA_HEADLESS_TIMEOUT": "240",
        "ARIA_STUDIO_URL_FILE": str(url_file), "ARIA_STUDIO_STOP_FILE": str(stop_file),
        "ARIA_WEB_OFFLINE": "1", "ARIA_DATA_DIR": str(work / ".aria"),
        "ARIA_DB_PATH": str(work / "aria_core_db.json"), "ARIA_CONFIG_PATH": str(work / "aria_settings.json"),
        "ARIA_TEST_ISOLATED": "1", "AXIA_STORAGE_CONFIG": str(work / "storage_paths.json"),
        "AXIA_VAULT_PATH": str(work / "vault.dpapi"),
    })
    env.pop("ARIA_LLM_DISABLED", None)
    if extra_env:
        env.update(extra_env)
    proc = subprocess.Popen([sys.executable, "-m", "axia_lang", "run",
                             str(ROOT / "aria" / "app" / "aria_desktop.ax"), "--workdir", str(work)],
                            cwd=str(ROOT), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="replace")
    url = None; deadline = time.time() + 90
    while time.time() < deadline:
        if proc.poll() is not None:
            break
        if url_file.exists():
            u = url_file.read_text(encoding="utf-8").strip()
            if u:
                url = u; break
        time.sleep(0.1)
    return proc, url, stop_file


def _stop_app(proc, stop_file: Path) -> None:
    try:
        stop_file.write_text("stop", encoding="utf-8")
    except Exception:
        pass
    try:
        proc.communicate(timeout=20)
    except Exception:
        try:
            proc.kill(); proc.communicate(timeout=10)
        except Exception:
            pass


def run_g3(work: Path) -> Dict[str, Any]:
    import requests
    from axia_engine import storage_layout as SL
    out: Dict[str, Any] = {"ok": False}
    g = work / "g3"; g.mkdir(parents=True, exist_ok=True)
    # 1) CIM real (host Windows)
    try:
        drives = SL.detect_windows_drives()
        by = {d["letter"]: d for d in drives}
        out["cim_real"] = {
            "ok": bool(drives) and all(str(d.get("model", "")).lower() != "fallback" for d in drives),
            "drives": [{"letter": d["letter"], "tipo": d["tipo"], "model": d["model"],
                        "free_gib": d["free_gib"]} for d in drives],
            "c_nvme": (by.get("C:") or {}).get("tipo") == "NVMe",
            "def_sata": all((by.get(k) or {}).get("tipo") == "SATA" for k in ("D:", "E:", "F:") if k in by),
            "fallback_usado": any(str(d.get("model", "")).lower() == "fallback" for d in drives),
        }
    except Exception as exc:
        out["cim_real"] = {"ok": False, "erro": f"{type(exc).__name__}: {exc}"}
    # 2) DBSP persistente (sobrevive a restart real de Runtime/EstadoDBSPRuntime)
    try:
        from axia_lang import runtime as RT
        from axia_lang.parser import parse_file
        prog_path = g / "mini.ax"; prog_path.write_text("fn principais() -> Unit { retorne; }\n", encoding="utf-8")
        wdir = g / "dbsp_wd"; wdir.mkdir()
        old_env = dict(os.environ)
        os.environ.update({"ARIA_DATA_DIR": str(wdir / ".aria"), "ARIA_CONFIG_PATH": str(wdir / "aria_settings.json"),
                           "ARIA_DB_PATH": str(wdir / "aria_core_db.json"), "ARIA_TEST_ISOLATED": "1"})
        try:
            prog = parse_file(prog_path)
            rt1 = RT.Runtime(prog, workdir=wdir)
            e1 = RT.EstadoDBSPRuntime(rt1, bitemporal=True)
            d1 = RT.DeltaRuntime(assignments=[("mem.linguagem", "Axia"), ("proj.versao", "0.6.6")],
                                 trust="trusted", turn_id=10, provenance={"fonte": "exp036"})
            e1.aplicar(d1, RT.ProofRuntime())
            h1 = e1.hash_estado()
            ops_path = wdir / ".aria" / "desktop" / "dbsp_ops.jsonl"
            persisted = ops_path.exists() and ops_path.stat().st_size > 0
            rt1.close()
            # restart real: nova instância do zero
            rt2 = RT.Runtime(parse_file(prog_path), workdir=wdir)
            e2 = RT.EstadoDBSPRuntime(rt2, bitemporal=True)
            ok_val = e2.atual("mem.linguagem").valor == "Axia" and e2.atual("proj.versao").valor == "0.6.6"
            h2 = e2.hash_estado()
            # rewind para hash anterior não existe -> rejeitado honestamente; restaurar hash atual -> ok
            rr = e2.restaurar_por_hash(h1)
            rt2.close()
            out["dbsp_persistente"] = {"ok": bool(persisted and ok_val and h1 == h2 and rr.get("ok")),
                                       "ops_file": str(ops_path), "ops_bytes": ops_path.stat().st_size if ops_path.exists() else 0,
                                       "hash_igual_apos_restart": h1 == h2, "valores": ok_val,
                                       "restaurar_por_hash_ok": bool(rr.get("ok"))}
        finally:
            os.environ.clear(); os.environ.update(old_env)
    except Exception as exc:
        out["dbsp_persistente"] = {"ok": False, "erro": f"{type(exc).__name__}: {exc}"}
    # 3) Axia-Mesh rate-limit/lockout + fingerprint persistente (DPAPI isolado)
    try:
        from axia_mesh import mls_diode_transport as MESH
        wd = g / "mesh_wd"; wd.mkdir()
        old_env = dict(os.environ)
        os.environ["AXIA_VAULT_PATH"] = str(g / "vault_mesh.dpapi")
        try:
            n1 = MESH.MeshNode(name="exp036-node", workdir=wd)
            fp1 = n1.fingerprint
            n2 = MESH.MeshNode(name="exp036-node", workdir=wd)
            fp2 = n2.fingerprint
            srv = MESH.MeshNode(name="exp036-srv", host="127.0.0.1", workdir=wd)
            st = srv.start(generate_code=True)
            code = st.get("pairing_code") or st.get("codigo")
            wrong = "000000" if str(code) != "000000" else "111111"
            attempts = []
            for i in range(6):
                cli = MESH.MeshNode(name=f"exp036-cli-{i}", host="127.0.0.1", workdir=wd)
                cli.start(generate_code=False)
                r = cli.connect("127.0.0.1", int(srv.port), wrong, timeout=0.25)
                attempts.append(bool(r.get("ok")))
                try:
                    cli.stop()
                except Exception:
                    pass
            locked = int(srv.stats.get("rx_locked_out", 0))
            lockouts = int(srv.stats.get("handshake_lockouts", 0))
            out["mesh_hardening"] = {
                "ok": bool(fp1 == fp2 and not any(attempts) and lockouts >= 1 and locked >= 1),
                "fingerprint_persistente": fp1 == fp2, "fingerprint": fp1[:24],
                "tentativas_aceitas": sum(1 for a in attempts if a), "lockouts": lockouts,
                "bloqueios_apos_lockout": locked, "max_falhas": MESH.HS_MAX_FAILURES,
                "stats": {k: srv.stats.get(k) for k in ("handshakes_failed", "rx_rejected_aead", "rx_locked_out",
                                                        "handshake_lockouts")},
            }
            srv.stop()
        finally:
            os.environ.clear(); os.environ.update(old_env)
    except Exception as exc:
        out["mesh_hardening"] = {"ok": False, "erro": f"{type(exc).__name__}: {exc}"}
    # 4) Concorrência/streaming/cancelamento no app real (llama GGUF local)
    try:
        appw = g / "app_wd"; appw.mkdir(parents=True, exist_ok=True)
        proc, url, stop_file = _spawn_app(appw)
        try:
            if not url:
                raise RuntimeError("app não subiu")
            # warm-up status
            for _ in range(3):
                requests.get(url + "/api/status", timeout=10).json()
            samples: List[float] = []
            stream_state = {"done": False, "deltas": 0, "erro": None}
            def _chat():
                try:
                    with requests.post(url + "/api/chat/stream", stream=True, timeout=90,
                                       json={"mensagem": "Explique em uma frase o que é uma lista em Python.",
                                             "web": False, "profundidade": "baixo", "anexos": []}) as r:
                        for line in r.iter_lines(decode_unicode=True):
                            if line and line.startswith("event:"):
                                pass
                            if line and line.startswith("data:"):
                                try:
                                    d = json.loads(line.split(":", 1)[1].strip())
                                    if "delta" in d or "resposta" in d:
                                        stream_state["deltas"] += 1
                                except Exception:
                                    pass
                            if stream_state["done"]:
                                break
                except Exception as exc:
                    stream_state["erro"] = f"{type(exc).__name__}: {exc}"
                finally:
                    stream_state["done"] = True
            th = threading.Thread(target=_chat, daemon=True); th.start()
            t_start = time.time()
            while time.time() - t_start < 0.9 and not stream_state["done"]:
                time.sleep(0.05)
            for _ in range(12):
                t0 = time.perf_counter()
                rr = requests.get(url + "/api/status", timeout=3)
                dt_ms = (time.perf_counter() - t0) * 1000.0
                if rr.status_code == 200:
                    samples.append(round(dt_ms, 2))
                if stream_state["done"]:
                    break
                time.sleep(0.03)
            out["concorrencia"] = {
                "ok": bool(samples and max(samples) < 50.0),
                "amostras_status_ms": samples,
                "max_ms": max(samples) if samples else None,
                "mediana_ms": sorted(samples)[len(samples)//2] if samples else None,
                "status_limite_50ms_ok": bool(samples and max(samples) < 50.0),
                "stream_ativo_durante_medicao": not stream_state["done"],
            }
            # força desconexão do cliente para exercitar cancelamento
            try:
                requests.post(url + "/api/chat/cancel", json={}, timeout=5)
            except Exception:
                pass
            time.sleep(0.4)
            t0 = time.perf_counter()
            pos = requests.get(url + "/api/status", timeout=3)
            out["concorrencia"]["status_pos_cancel_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
            out["concorrencia"]["api_responsiva_pos_cancel"] = bool(pos.status_code == 200)
        finally:
            _stop_app(proc, stop_file)
            shutil.rmtree(appw, ignore_errors=True)
    except Exception as exc:
        out["concorrencia"] = {"ok": False, "erro": f"{type(exc).__name__}: {exc}"}
    out["ok"] = bool(out.get("cim_real", {}).get("ok") and out.get("dbsp_persistente", {}).get("ok")
                     and out.get("mesh_hardening", {}).get("ok") and out.get("concorrencia", {}).get("ok"))
    return out


def _plot(res: Dict[str, Any], path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.2), facecolor="#0f1115")
    for ax in axes:
        ax.set_facecolor("#151a22")
        ax.tick_params(colors="#d7dce2")
        for sp in ax.spines.values():
            sp.set_color("#333b48")
        ax.title.set_color("#e8edf2")
    g1 = res.get("G1_forja_real_streaming", {}); g2 = res.get("G2_mx4_integrado", {}); g3 = res.get("G3_hardening", {})
    axes[0].bar(["hot", "cold"], [g1.get("hot_bytes", 0) / 1e6, g1.get("cold_bytes", 0) / 1e6], color="#6CB8C6")
    axes[0].set_title("G1: forja real Qwen 0..1 (MB)"); axes[0].set_ylabel("MB", color="#d7dce2")
    axes[1].bar(["RSS pico", "limite"], [g2.get("rss_pico_mb", 0), 200.0], color=["#5FD38A", "#E06C75"])
    axes[1].set_title("G2: MX4Engine integrado (MiB)"); axes[1].set_ylabel("MiB", color="#d7dce2")
    conc = (g3.get("concorrencia") or {}).get("amostras_status_ms") or [0]
    axes[2].plot(range(len(conc)), conc, marker="o", color="#E5C07B")
    axes[2].axhline(50.0, color="#E06C75", ls="--", label="limite 50 ms")
    axes[2].set_title("G3: /api/status durante inferência (ms)"); axes[2].legend(facecolor="#151a22", labelcolor="#d7dce2", edgecolor="#333b48")
    fig.suptitle("EXP-036 — Hardening Total v0.6.6 (G1/G2/G3)", color="#e8edf2")
    fig.tight_layout()
    fig.savefig(path, dpi=130, facecolor=fig.get_facecolor())
    plt.close(fig)


def run_exp036(out_dir: Optional[str] = None, verbose: bool = False) -> Dict[str, Any]:
    out = Path(out_dir) if out_dir else OUT01
    out.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="exp036_"))
    t_all = time.perf_counter()
    try:
        g1 = run_g1(work)
        if verbose: print("[EXP-036] G1", g1.get("ok"), flush=True)
        g2 = run_g2(work)
        if verbose: print("[EXP-036] G2", g2.get("ok"), flush=True)
        g3 = run_g3(work)
        if verbose: print("[EXP-036] G3", g3.get("ok"), flush=True)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    gates = {"G1": bool(g1.get("ok")), "G2": bool(g2.get("ok")), "G3": bool(g3.get("ok"))}
    passed = [k for k, v in gates.items() if v]
    failed = [k for k, v in gates.items() if not v]
    res = {
        "experimento": "EXP-036", "versao": "0.6.6",
        "titulo": "Hardening Total: Forja Streaming Safetensors Real, MX4Engine Integrado <=200MiB e Zero Stubs",
        "timestamp_utc": _now_iso(), "ok": len(failed) == 0,
        "host": {"platform": platform.platform(), "python": platform.python_version(),
                 "cpu": platform.processor(), "rss_processo_mb": _rss_mb()},
        "G1_forja_real_streaming": g1,
        "G2_mx4_integrado": g2,
        "G3_hardening": g3,
        "summary": {
            "ok": len(failed) == 0, "all_gates_ok": len(failed) == 0,
            "gates_ok": f"{len(passed)}/{len(gates)}", "gates_pass": passed, "gates_fail": failed,
            "g1_zero_fallback_sintetico": g1.get("zero_fallback_sintetico"),
            "g1_resume_detectou_corrupcao": g1.get("resume_detectou_corrupcao"),
            "g1_ram_pico_mb": g1.get("ram_pico_mb"),
            "g1_hot_bytes": g1.get("hot_bytes"), "g1_cold_bytes": g1.get("cold_bytes"),
            "g1_paginas_validas_pct": g1.get("paginas_hot_validas_pct"),
            "g2_chat_ok": g2.get("chat_ok"), "g2_rss_pico_mb": g2.get("rss_pico_mb"),
            "g2_rss_limite_200mib_ok": g2.get("rss_limite_200mib_ok"),
            "g2_motor_axia_mx4_0mul": g2.get("motor_axia_mx4_0mul"),
            "g2_pool_threads": g2.get("pool_threads"),
            "g2_gated_dsa_zero_mul": (g2.get("gated_dsa") or {}).get("zero_mul_gate_verdadeiro"),
            "g2_gated_dsa_precisao_max_diff": (g2.get("gated_dsa") or {}).get("precisao_max_diff"),
            "g2_kda_binario_ok": (g2.get("kda_binario") or {}).get("ok"),
            "g2_hotcold_medicao_real": (g2.get("hotcold") or {}).get("medicao_real"),
            "g3_cim_real_ok": (g3.get("cim_real") or {}).get("ok"),
            "g3_cim_fallback_usado": (g3.get("cim_real") or {}).get("fallback_usado"),
            "g3_dbsp_persistente": (g3.get("dbsp_persistente") or {}).get("ok"),
            "g3_mesh_lockout_fingerprint": (g3.get("mesh_hardening") or {}).get("ok"),
            "g3_status_max_ms": (g3.get("concorrencia") or {}).get("max_ms"),
            "g3_status_limite_50ms_ok": (g3.get("concorrencia") or {}).get("status_limite_50ms_ok"),
            "segundos_total": round(time.perf_counter() - t_all, 2), "custo_local_usd": 0.0, "100_local": True,
        },
    }
    (out / JSON_NAME).write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    with (out / CSV_NAME).open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["gate", "ok", "metrica", "valor"])
        for k, v in res["summary"].items():
            if isinstance(v, (str, int, float, bool)) or v is None:
                w.writerow(["EXP-036", res["ok"], k, v])
    try:
        _plot(res, out / PNG_NAME)
    except Exception as exc:
        res["plot_erro"] = f"{type(exc).__name__}: {exc}"
    concl = [
        "# EXP-036 — Hardening Total v0.6.6 (G1/G2/G3)", "",
        f"- **Gate G1 (forja real streaming safetensors):** {'PASS' if gates['G1'] else 'FAIL'} — "
        f"Qwen2.5-0.5B `model.safetensors` local, `fonte_pipeline={g1.get('fonte_pipeline')}`, "
        f"zero fallback sintético={g1.get('zero_fallback_sintetico')}, resume detectou corrupção={g1.get('resume_detectou_corrupcao')} "
        f"({g1.get('resume_paginas_corrompidas')} páginas), RAM pico `{g1.get('ram_pico_mb')} MiB`, "
        f"hot `{g1.get('hot_bytes')} B` / cold `{g1.get('cold_bytes')} B`, páginas válidas `{g1.get('paginas_hot_validas_pct')}%`.",
        f"- **Gate G2 (MX4Engine integrado + GatedDSA 0-MUL + KDA binário):** {'PASS' if gates['G2'] else 'FAIL'} — "
        f"chat via LLMBridgeRuntime motor `{(g2.get('motor') or {}).get('motor')}`, RSS pico `{g2.get('rss_pico_mb')} MiB` "
        f"(≤200: {g2.get('rss_limite_200mib_ok')}), pool threads `{g2.get('pool_threads')}`, "
        f"GatedDSA 0-MUL={((g2.get('gated_dsa') or {}).get('zero_mul_gate_verdadeiro'))}, "
        f"KDA binário={((g2.get('kda_binario') or {}).get('ok'))}, HotCold medição real={((g2.get('hotcold') or {}).get('medicao_real'))}.",
        f"- **Gate G3 (concorrência/DBSP/Mesh/CIM):** {'PASS' if gates['G3'] else 'FAIL'} — "
        f"CIM real={((g3.get('cim_real') or {}).get('ok'))} (fallback={((g3.get('cim_real') or {}).get('fallback_usado'))}), "
        f"DBSP persistente={((g3.get('dbsp_persistente') or {}).get('ok'))}, "
        f"Mesh lockout/fingerprint={((g3.get('mesh_hardening') or {}).get('ok'))}, "
        f"`/api/status` máx `{((g3.get('concorrencia') or {}).get('max_ms'))} ms` durante inferência.",
        "", f"**Resultado:** {res['summary']['gates_ok']} portões · 100% local · US$ 0,00 · {res['summary']['segundos_total']}s.",
        "", "**Escopo honesto 0-MUL:** kernels MX4Native/MX6/T-CSD/etc. são 0 MUL/0 DIV; o chat `llama_gguf` não é 0-MUL; "
        "o motor `axia_mx4_0mul` é 0-MUL nos kernels, com atenção/RMSNorm/RoPE/amostragem em NumPy host.",
    ]
    (out / "conclusao.md").write_text("\n".join(concl) + "\n", encoding="utf-8")
    return res


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args(argv)
    res = run_exp036(out_dir=args.out_dir, verbose=args.verbose)
    print(json.dumps({"ok": res["ok"], "gates": res["summary"]["gates_ok"],
                      "summary": res["summary"]}, ensure_ascii=False, indent=2))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
