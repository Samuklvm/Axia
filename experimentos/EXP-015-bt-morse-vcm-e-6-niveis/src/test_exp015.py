import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_exp015 as r


def test_exp015_bt_morse_vcm_zero_mul_topologia_b8_paginacao_e_6_niveis():
    res = r.run_benchmark()
    assert res["build"]["zero_mul_assembly"] is True and res["build"]["mul_instructions_total"] == 0, res["build"]
    bt = res["bruhat_tits_t2"]
    assert bt["views"] == 4 and bt["triples_checked"] == 200000
    assert bt["ultrametric_violations"] == 0 and bt["strong_inequality_zero_violations"] is True
    assert bt["latency_ns_per_v2"] > 0
    mo = res["morse_torus"]
    assert mo["simplices"] == 2400 and mo["critical_cells"] == 4
    assert mo["critical_by_dim"] == {"dim0": 1, "dim1": 2, "dim2": 1}
    assert mo["reduction_factor"] == 600.0 and mo["acyclic"] is True
    assert mo["betti"] == [1, 2, 1] and mo["euler_characteristic"] == 0 and mo["topology_ok"] is True
    b8 = res["b8_bundle"]
    assert b8["graph_bytes"] == 128 and b8["bytes_per_edge"] == 4 and b8["edges"] == 32
    assert b8["cycles_tested"] >= 100 and b8["consistent_zero_holonomy"] is True
    assert b8["injected_contradictions"] >= 100 and b8["detection_pct"] == 100.0
    assert b8["group_b8_ok"] is True and b8["non_abelian"] is True
    pag = res["pagination_256kib"]
    assert pag["block_kib"] == 256 and pag["reads"] >= 500
    assert pag["page_latency_p50_ms"] > 0 and pag["page_latency_p95_ms"] >= pag["page_latency_p50_ms"]
    assert pag["stall_pct"] <= 5.0 and pag["tmp_removed"] is True
    lv = res["six_levels"]
    assert lv["queries"] == 1000 and len(lv["levels"]) == 6 and sum(lv["levels"].values()) == 1000
    assert lv["monotonic"] is True and lv["safety_violations"] == 0 and lv["safe"] is True
    out = r.EXP / "resultados" / "run_01" / "resultado_exp015_run_01.json"
    if out.exists():
        d = json.loads(out.read_text(encoding="utf-8"))
        assert d["build"]["mul_instructions_total"] == 0 and d["morse_torus"]["critical_cells"] == 4
