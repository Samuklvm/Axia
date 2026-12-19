import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_exp018 as r


def test_exp018_az_nullgraph_fisher_nullspace_csd3_federado():
    res = r.run_benchmark(write_outputs=False)
    sp = res["self_play_fisher"]
    assert sp["rounds"] == 200 and sp["fisher"]["mean_fisher_info"] > 0
    assert sp["fisher_info_gain_vs_static"] > 1.05 and sp["fisher_info_gain_vs_azr"] > 1.02
    ns = res["nullspace_csd3"]
    assert ns["dim"] == 256 and ns["edits"] == 1000 and 500 <= ns["edits"] <= 2000
    assert ns["zero_mul_core"] is True and ns["mul_operator_nodes_in_core"] == 0
    assert ns["max_relative_drift"] < 1e-9
    assert ns["csd3_bytes_total"] > 0 and ns["q8_bytes_total"] == ns["edits"] * ns["dim"] * 2
    fr = res["federated_single_ridge"]
    assert fr["clients"] == 8 and fr["no_collapse"] is True
    assert fr["fused_mse"] <= fr["pooled_mse"] * 1.15
    assert fr["fused_vs_avg_gain"] >= 1.0
    out = r.EXP / "resultados" / "run_01" / "resultado_exp018_run_01.json"
    if out.exists():
        d = json.loads(out.read_text(encoding="utf-8"))
        assert d["nullspace_csd3"]["zero_mul_core"] is True and d["federated_single_ridge"]["no_collapse"] is True
