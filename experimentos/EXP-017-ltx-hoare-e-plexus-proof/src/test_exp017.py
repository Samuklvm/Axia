import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_exp017 as r


def test_exp017_ltx_hoare_plexus_zero_mul_e_metricas():
    res = r.run_benchmark(write_outputs=False)
    assert res["build"]["zero_mul_assembly"] is True and res["build"]["mul_instructions_total"] == 0
    p = res["puct_dyadic"]
    assert p["lut_entries"] == 16 and p["calls"] > 100000 and p["ns_per_call"] > 0
    assert p["corr_vs_float_puct"] > 0.85
    c = res["cusum"]
    assert c["trajectories"] == 200 and c["steps"] == 200
    assert c["false_alarms"] == 0 and c["mean_detection_delay_steps"] < 15
    b = res["bloom4_copyaware"]
    assert b["bloom_filter_bytes"] == 2048 and b["bloom_bits"] == 16384 and b["bloom_probes"] == 4
    assert b["bloom_latency_ms"] < 2.0
    assert b["copycats_total"] == 6 and b["copycats_detected"] == 6
    assert b["benign_false_positives"] == 0
    assert b["logodds_trajectories"] == 200 and b["logodds_steps"] == 200 and b["logodds_copy_events"] > 0
    s = res["swarm_200mib"]
    assert s["budget_mib"] == 200.0 and s["allocated_mib"] == 200.0 and s["peak_used_mib"] <= 200.0 and s["within_budget"] is True
    out = r.EXP / "resultados" / "run_01" / "resultado_exp017_run_01.json"
    if out.exists():
        d = json.loads(out.read_text(encoding="utf-8"))
        assert d["build"]["mul_instructions_total"] == 0 and d["swarm_200mib"]["within_budget"] is True
