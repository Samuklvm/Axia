import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_exp019 as r


def test_exp019_hive_crdt_immuno_45pct_bizantinos_e_zero_mul():
    res = r.run_benchmark(write_outputs=False)
    assert res["ville_savi_zero_mul"] is True and res["ville_savi_mul_operator_nodes"] == 0
    for s in res["byzantine_sweep"]:
        assert s["n_nodes"] == 128 and s["churn"] == 0.30
        sec = s["bpc_lattice_sec"]
        assert sec["roots_equal_one"] is True and sec["roots_honest_unique"] == 1
        assert sec["forged_accepted"] == 0 and sec["forged_attempts"] > 0
        pl = s["plumtree_peer_scoring"]
        assert pl["rmr_le_0_60"] is True and pl["rmr_mean"] <= 0.60
        v = s["ville_savi"]
        assert v["detection_pct"] >= 95.0 and v["false_quarantine_honest"] == 0
        assert s["zero_leak_barrier"]["zero_leak"] is True and s["zero_leak_barrier"]["leaked"] == 0
    main = res["main_45pct_byzantine"]
    assert main["byzantine_fraction"] == 0.45 and main["n_byzantine"] >= 50
    out = r.EXP / "resultados" / "run_01" / "resultado_exp019_run_01.json"
    if out.exists():
        d = json.loads(out.read_text(encoding="utf-8"))
        assert d["main_45pct_byzantine"]["zero_leak_barrier"]["zero_leak"] is True
