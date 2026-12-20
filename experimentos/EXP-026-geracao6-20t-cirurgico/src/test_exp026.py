import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_exp026 as r


def test_exp026_hermtt_orbit_triguarda_cirurgico():
    res = r.run_benchmark(write_outputs=False)
    s = res["summary"]
    h = res["hermtt_orbit"]
    assert h["native"]["zero_mul_assembly"] is True and h["native"]["mul_instructions_total"] == 0
    assert h["native"]["sq_lut_bytes"] == 512 and h["native"]["orbit_group_order"] == 384
    assert h["sizes_bytes"] == {"h2_16": 32, "h2_64": 128, "h2_256": 512, "sq_lut": 512}
    assert h["orbit"]["n_blocks"] >= 100 and h["orbit"]["orbit_reduction_pct"] > 10.0
    assert h["h2"]["16"]["quant_mse"] > h["h2"]["64"]["quant_mse"] > h["h2"]["256"]["quant_mse"]
    assert h["h2"]["16"]["table_bytes"] == 32 and h["h2"]["64"]["table_bytes"] == 128
    assert h["h2"]["256"]["table_bytes"] == 512
    assert h["tucker_tt"]["compression_ratio"] > 1.0 and h["tucker_tt"]["rel_error_dyadic"] < 0.05
    assert h["tucker_tt"]["mse_fp"] < 1e-12
    assert h["tt_matvec_q8"]["max_diff_vs_exact"] == 0 and h["tt_matvec_q8"]["zero_mul"] is True
    tri = res["tri_guarda_cirurgico"]
    assert tri["ieeb"]["erro_pct"] == 0.0 and tri["ieeb"]["exatos"] == tri["ieeb"]["total"]
    assert tri["ieeb"]["dentro_do_limite"] is True and tri["ieeb"]["latency_us_p95"] < 20.0
    assert tri["ece_ok"] is True and tri["ece_lut_q8"] <= 0.015
    assert "formato" in tri["cdag_nodes"] and "limite" in tri["cdag_nodes"]
    assert "obrigatorio" in tri["cdag_nodes"] and "proibicao" in tri["cdag_nodes"]
    assert tri["cdag_reparo_silencioso"] is True and tri["cdag_proibicao_removida"] is True
    assert tri["cdag_violacoes_depois_reparo"] == 0
    assert tri["ieeb_intervalos"] == {"[1,5)": 4, "(1,5]": 4, "[1,5]": 5, "(1,5)": 3}
    assert tri["ieeb_intervalos_ok"] is True
    assert tri["roles_isolados"] is True and tri["vazamento_filtrado"] is True
    assert tri["pipeline"]["ok"] is True
    assert s["all_gates_ok"] is True
    out = r.OUT / "resultado_exp026_run_02.json"
    if out.exists():
        d = json.loads(out.read_text(encoding="utf-8"))
        assert d["summary"]["mul_instructions_total"] == 0
        assert d["summary"]["all_gates_ok"] is True
        assert d["summary"]["ieeb_intervalos_ok"] is True
        assert d["summary"]["cdag_violacoes_depois_reparo"] == 0
        assert (r.OUT / "resumo_exp026_run_02.csv").exists()
    # run_01 histórico permanece presente e intacto
    assert (r.RUN01 / "resultado_exp026_run_01.json").exists()
