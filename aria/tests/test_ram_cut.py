"""Medições reais de RAM do runtime LLM da Aria (Bloco A).

Metas:
  - Modo Soneca (System 1, LLM descarregado): RAM total < 200 MB;
  - Modo Ativo com inferência real: RAM total < 1,80 GB (corte > 50% vs 3,74 GB
    da EXP-006 run_01);
  - zero processos llama-server órfãos após close().
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import psutil
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from aria.llm_runtime import AriaLLMRuntime, DEFAULT_MODEL  # noqa: E402

pytestmark = pytest.mark.skipif(
    not DEFAULT_MODEL.exists(),
    reason="GGUF ausente em .cache_models (teste de RAM real requer o modelo local)",
)


def _pid_alive(pid: int) -> bool:
    try:
        p = psutil.Process(pid)
        return p.is_running() and p.status() != psutil.STATUS_ZOMBIE
    except Exception:
        return False


def test_sleep_mode_total_ram_under_200_mb():
    rt = AriaLLMRuntime(auto_start=False, idle_timeout_s=180)
    try:
        assert rt.is_sleeping is True
        assert rt.proc is None
        time.sleep(0.3)
        stats = rt.ram_stats()
        print(
            "SONECA: total=%.1f MB (main=%.1f MB, server=%.1f MB)"
            % (stats["total_rss_mb"], stats["main_rss_mb"], stats["server_rss_mb"])
        )
        assert stats["server_rss_mb"] == 0.0
        assert stats["total_rss_mb"] < 200.0
        assert len(rt.model_sha256 or "") == 64
    finally:
        rt.close()


def test_active_inference_total_ram_under_1_8_gb_and_no_orphan():
    rt = AriaLLMRuntime(auto_start=False, idle_timeout_s=0)
    pid = None
    try:
        t0 = time.perf_counter()
        rt.wake()
        wake_s = time.perf_counter() - t0
        assert rt.is_awake is True
        assert rt.load_seconds is not None and rt.load_seconds < 30.0
        assert rt.threads <= 6

        rec = rt.chat(
            "Você é um assistente técnico local.",
            "Responda apenas: OK",
            max_tokens=8,
            timeout_s=60.0,
        )
        assert rec["ok"] is True, rec.get("error")
        assert int(rec["completion_tokens"]) > 0

        stats = rt.ram_stats()
        cut_pct = 100.0 * (1.0 - stats["total_rss_mb"] / 3742.3)
        print(
            "ATIVO: total=%.1f MB (main=%.1f MB, server=%.1f MB), "
            "pico_wset=%.1f MB, load=%.2fs, wake=%.2fs, corte=%.1f%% vs 3,74 GB"
            % (
                stats["total_rss_mb"], stats["main_rss_mb"], stats["server_rss_mb"],
                stats["total_peak_wset_mb"], rt.load_seconds, wake_s, cut_pct,
            )
        )
        # Meta forte: perfil no_repack + KV q8_0 + np=1 fica na faixa 1,2-1,5 GB.
        assert stats["total_rss_mb"] < 1500.0
        assert stats["total_peak_wset_mb"] < 1800.0
        assert cut_pct > 50.0
        pid = int(rt.proc.pid)
    finally:
        rt.close()

    if pid is not None:
        time.sleep(0.5)
        assert not _pid_alive(pid), f"llama-server orfao apos close(): pid={pid}"


def test_idle_timeout_sends_llm_to_sleep():
    rt = AriaLLMRuntime(auto_start=False, idle_timeout_s=2)
    try:
        rt.wake()
        assert rt.is_awake is True
        time.sleep(4.2)
        assert rt.is_sleeping is True
        stats = rt.ram_stats()
        assert stats["server_rss_mb"] == 0.0
        assert stats["total_rss_mb"] < 200.0
    finally:
        rt.close()
