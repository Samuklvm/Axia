import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_exp014 as r


def test_exp014_dems_trs_zero_mul_recall_sobol_e_speculacao():
    res = r.run_benchmark()
    assert res["build"]["zero_mul_assembly"] is True and res["build"]["mul_instructions_total"] == 0, res["build"]
    d = res["dems"]
    assert d["patterns_M"] == 16384 and d["bits_N"] == 64 and d["memory_bytes"] == 131072
    assert d["recall_pct"] >= 99.5 and d["recall_ge_99_5"] is True
    assert d["bucket_keys"] == 1024 and d["bucket_bits"] == 256
    assert d["bucket_latency_us"] <= 2.0 and d["bucket_le_2us"] is True
    s = res["sobol"]
    assert [x["L"] for x in s["results"]] == [32, 64, 128, 256, 512]
    assert s["sobol_rmse_L256"] <= 0.011 and s["rmse_le_0_011_L256"] is True
    assert s["gain_L256"] > 2.0
    assert s["avx2_accumulate_ok"] is True
    t = res["trs"]
    assert t["queries"] == 1000 and t["error_rate_pct"] == 0.0
    assert t["combined_speedup"] > 1.0
    out = r.EXP / "resultados" / "run_01" / "resultado_exp014_run_01.json"
    if out.exists():
        assert json.loads(out.read_text(encoding="utf-8"))["build"]["mul_instructions_total"] == 0
