import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_exp027 as r


def test_exp027_merkle_qtpda_cegis_lentes_e_sintaxe_gen6():
    res = r.run_benchmark(write_outputs=False)
    s = res["summary"]
    m = res["merkle_abt"]
    assert m["blake3_vectors_ok"] is True
    assert m["pt_en_equal"] is True and m["scc_equal"] is True
    assert len(m["pt_en_pt"]) == 64 and len(m["scc_pt"]) == 64
    assert ["impar", "par"] in [sorted(g) for g in m["scc_groups"]] or any(len(g) == 2 for g in m["scc_groups"])
    q = res["qtpda"]
    assert q["classes"] == 384 and q["table_bytes"] == 16000 and q["table_kib"] == 15.62
    assert q["zero_mul"] is True and q["audit"]["mul_instructions_total"] == 0
    assert q["valid_sequence_allowed"] is True and q["all_invalid_blocked"] is True
    assert q["below_target"] is True and q["latency_us_per_token_p50"] < 10.0
    c = res["cegis"]
    assert c["all_ok"] is True and c["total_pruned_by_interval"] > 0
    assert all(x["mul_ops"] == 0 and x["verified_exhaustive"] for x in c["results"])
    assert all(x["expression"] and "<<" in x["expression"] for x in c["results"])
    l = res["lentes"]
    assert l["zero_violations"] is True and l["total_violations"] == 0
    assert l["total_checks"] > 1000
    assert l["laws"] == ["GetPut", "PutGet", "PutPut", "Comutatividade_dDelta"]
    syn = res["sintaxe_gen6"]
    assert syn["check_ok"] is True
    assert syn["decoradores"] == ["cirurgico", "excelencia", "persistente", "reversivel", "uma_gpu"]
    assert syn["holes_parseados"] >= 2 and syn["lente_tipo_parseado"] >= 1
    assert syn["lente_params"] == 2 and syn["cegis_hole_ok"] is True
    assert s["all_gates_ok"] is True
    out = r.OUT / "resultado_exp027_run_01.json"
    if out.exists():
        d = json.loads(out.read_text(encoding="utf-8"))
        assert d["summary"]["all_gates_ok"] is True
        assert d["qtpda"]["table_bytes"] == 16000
        assert (r.OUT / "resumo_exp027_run_01.csv").exists()
