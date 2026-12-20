import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_exp031 as r


def test_exp031_polydelta_q24_8_e_wit_immune():
    res = r.run_benchmark(write_outputs=False)
    s = res["summary"]
    bench = res["polydelta_benchmark"]
    assert bench["n_nodes"] == 10000 and bench["first_total_nodes"] == 10000
    assert bench["mul_instructions_total"] == 0 and bench["div_instructions_total"] == 0
    assert bench["zero_mul"] is True and bench["zero_div"] is True and bench["zero_mul_div"] is True
    assert bench["delta_zero_recalc"] == 0 and bench["fastpath_ok"] is True
    assert bench["speedup_delta_zero"] > 10.0
    assert s["poly_layout_demo_ok"] is True and s["poly_inc_zero_ok"] is True
    assert s["q24_8_root_ok"] is True and s["q24_8_root_w_q"] == (800 << 8) and s["q24_8_root_h_q"] == (720 << 8)
    assert s["motivos_claros_ok"] is True
    assert s["wit_parser_ok"] is True and s["wit_invalid_rejected"] is True
    if s["wasmtime_disponivel"]:
        assert s["wasi_real_ok"] is True and s["wasi_executou_wasm"] is True
        assert "axia-wasi-real" in s["wasi_stdout"]
    assert s["github_pin_ok"] is True and s["github_mutable_rejected"] is True
    sc = res["supply_chain"]
    assert sc["total"] == 8 and sc["bloqueados"] == 8 and sc["bloqueados_pct"] == 100.0
    assert all(a["bloqueado"] for a in sc["ataques"])
    assert s["all_gates_ok"] is True
    out = r.OUT / "resultado_exp031_run_02.json"
    if out.exists():
        d = json.loads(out.read_text(encoding="utf-8"))
        assert d["summary"]["all_gates_ok"] is True
        assert d["summary"]["q24_8_root_ok"] is True
        assert d["summary"]["motivos_claros_ok"] is True
        assert d["summary"]["wasmtime_disponivel"] is True
        assert (r.OUT / "resumo_exp031_run_02.csv").exists()
        assert (r.OUT / "conclusao.md").exists()
        assert (r.OUT / "exp031_polydelta_wit_immune_run_02.png").exists()
    assert (r.RUN01 / "resultado_exp031_run_01.json").exists()
