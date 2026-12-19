import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_exp013 as r


def test_exp013_qcm_morph_sfo_j3_zero_mul_e_metricas():
    res = r.run_benchmark()
    assert res["build"]["zero_mul_assembly"] is True and res["build"]["mul_instructions_total"] == 0, res["build"]
    assert res["ammann_beenker"]["bytes"] == 32 and res["ammann_beenker"]["mul_used_in_projection"] is False
    m = res["qcm_morph"]
    assert m["rank"] == 128 and m["rank_full"] is True and m["coupling_c_exact"] is True
    assert m["mse_drop_pct"] >= 90.0 and m["steps_to_90pct"] is not None and m["steps_to_90pct"] <= 16
    assert [x["noise_pct"] for x in m["red_team_noise"]] == [5, 20, 40]
    sfo = res["sfo_j3"]
    assert sfo["singer_pg2_32"]["exact_AtA_eq_qI_plus_J"] is True
    assert sfo["singer_pg2_32"]["v"] == 1057 and sfo["singer_pg2_32"]["k_len_D"] == 33
    assert sfo["singer_pg2_32"]["packed_bytes"] == 45.4
    assert abs(sfo["singer_pg2_32"]["effective_bpw"] - 0.000325) < 1e-5
    assert all(s["exact_AtA_eq_qI_plus_J"] for s in res["singer"])
    assert sfo["singer_latency_ns"] > 0
    assert sfo["fano_incidence_exact"] is True and sfo["coxeter_240_exact"] is True
    assert sfo["catalan_5_of_5_separated_no_pos"] is True
    assert sfo["j3_octonion_jordan_exact"] is True
    out = r.EXP / "resultados" / "run_01" / "resultado_exp013_run_01.json"
    if out.exists():
        d = json.loads(out.read_text(encoding="utf-8"))
        assert d["build"]["mul_instructions_total"] == 0
