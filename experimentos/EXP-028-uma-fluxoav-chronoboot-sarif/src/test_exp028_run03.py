import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_exp028_run03 as r


def test_exp028_run03_vega7_real_e_fluxoav_mp4():
    res = r.run_benchmark(write_outputs=False)
    s = res["summary"]
    assert s["fluxoav_mp4_ok"] is True and s["fluxoav_mp4_bpm_ok"] is True
    assert s["fluxoav_mp4_cortes"] == [4, 8]
    assert s["fluxoav_mp4_dsp_mul"] == 0
    if s["gpu_hardware_measured"]:
        assert s["gpu_ok"] is True and s["gpu_max_diff"] == 0
        assert "radeon" in s["gpu_adapter"].lower()
        assert "vulkan" in s["gpu_backend"].lower()
        assert s["gpu_batches"] == 3 and s["mx4_gpu_bit_exact"] is True
        assert s["gpu_zero_mul_wgsl"] is True
    else:
        assert s["gpu_error"]
    assert s["all_gates_ok"] is True
    out = r.OUT / "resultado_exp028_run_03.json"
    if out.exists():
        d = json.loads(out.read_text(encoding="utf-8"))
        assert d["summary"]["all_gates_ok"] is True
        assert (r.OUT / "resumo_exp028_run_03.csv").exists()
        assert (r.OUT / "conclusao.md").exists()
        assert (r.OUT / "exp028_vega7_real_vs_avx2.png").exists()
    assert (r.RUN01 / "resultado_exp028_run_01.json").exists()
    assert (r.RUN02 / "resultado_exp028_run_02.json").exists()
