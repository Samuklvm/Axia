import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_exp020 as r


def test_exp020_kan_efe_dialectic_bitsets_lut256_bt132():
    res = r.run_benchmark(write_outputs=False)
    sg = res["subgraph_bitset"]
    assert sg["graph_nodes"] == 48 and sg["pattern_nodes"] == 4 and sg["counts_consistent"] is True
    assert sg["matches_found"] >= 0 and sg["latency_us"] > 0
    kn = res["kan_extension"]
    assert kn["universal_property_ok"] is True and kn["preserves_on_A"] is True and kn["naturality_monotone"] is True
    ef = res["do_efe_lut256"]
    assert ef["lut_bytes"] == 256 and ef["lut_entries"] == 256 and ef["zero_mul"] is True and ef["mul_operator_nodes"] == 0
    assert ef["queries"] == 500 and ef["latency_us_per_query"] > 0
    db = res["debate_aspic"]
    assert db["debates"] == 100 and db["accuracy_pct"] >= 80.0
    bt = res["bradley_terry_132b"]
    assert bt["items"] == 12 and bt["pairs"] == 66 and bt["profile_bytes"] == 132 and bt["profile_bytes_original"] == 132
    assert bt["zero_factual_drift"] is True and bt["factual_drift"] == 0.0
    assert bt["ranking_concordance_pct"] >= 80.0
    out = r.EXP / "resultados" / "run_01" / "resultado_exp020_run_01.json"
    if out.exists():
        d = json.loads(out.read_text(encoding="utf-8"))
        assert d["bradley_terry_132b"]["profile_bytes"] == 132 and d["do_efe_lut256"]["zero_mul"] is True
