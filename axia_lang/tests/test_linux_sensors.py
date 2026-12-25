"""Comportamento do daemon nativo, sem drivers nem ajustes na máquina."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from axia_native import selfhost

pytestmark = pytest.mark.skipif(
    sys.platform != "linux" or not Path("/proc/meminfo").is_file(),
    reason="Requer Linux e procfs",
)


def test_nexo_samples_and_pacing(tmp_path):
    source = (selfhost.REPO_ROOT / "examples/nexo_sensor_daemon.ax").read_text(encoding="utf-8")
    exe = tmp_path / "nexo"
    selfhost.compile_source_to_exe(source, exe, stage="stage2", build_dir=tmp_path)
    with subprocess.Popen([str(exe), "--cycles", "5", "--interval-ms", "30"],
                          stdout=subprocess.PIPE, text=True) as proc:
        try:
            lines, _ = proc.communicate(timeout=15)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
            raise
    assert proc.returncode == 0
    samples = [json.loads(line) for line in lines.splitlines()]
    assert [s["cycle"] for s in samples] == list(range(1, 6))
    assert samples[-1]["ts_ms"] - samples[0]["ts_ms"] >= 119
    for row in samples:
        assert row["pid"] == proc.pid
        assert row["cpu_cores"] == os.sysconf("SC_NPROCESSORS_ONLN")
        assert 0 <= row["cpu_pct"] <= 100
        assert row["ram_total_mb"] > 0 and 0 <= row["ram_pct"] <= 100
        assert 0 < row["daemon_rss_mb"] and row["daemon_private_mb"] >= 0
        assert row["cpu_temp_c"] is None and row["temp_status"].startswith("erro:")
        assert 1 <= len(row["top_procs"]) <= 5
        ram = [float(item.split(":")[2]) for item in row["top_procs"]]
        assert ram == sorted(ram, reverse=True)
