import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_exp016 as r


def test_exp016_axia_forge_e_engine_nativo_zero_mul():
    res = r.run_benchmark(write_outputs=False)
    f = res["forge"]
    e = res["engine"]
    assert f["codecs_all_ok"] is True and f["page_alignment_ok"] is True
    assert f["conversion"]["tensors"] >= 6 and f["conversion"]["moe_tensors"] >= 3
    assert f["conversion"]["layers_moe"] == [0]
    assert f["page_size"] == 262144 and f["conversion"]["data_offset"] % 262144 == 0
    assert f["tamper_detected"] is True
    assert f["lru_reader"]["evictions_happened"] is True
    a = f["abliteration"]
    assert a["residual_ok"] is True and a["residual_ratio"] < 1e-5
    assert a["orthogonal_ok"] is True and a["preserved_pct"] >= 99.0
    assert a["streaming_file_ok"] is True and a["streaming_modified"] >= 1
    na = e["native_audit"]
    assert na["zero_mul_assembly"] is True and na["mul_instructions_total"] == 0
    assert na["mul_in_matvec_functions"] == 0 and na["zero_mul_matvec"] is True
    assert e["axpkg"]["page_alignment_ok"] is True and e["axpkg"]["tensors"] == 21
    assert e["equivalence"]["exact_all"] is True and e["equivalence"]["max_abs_diff"] == 0
    assert e["generation"]["deterministic_same_seed"] is True
    assert e["generation"]["cancelled"] is True and e["generation"]["cancelled_after_tokens"] >= 3
    assert e["generation"]["anti_loop_detector_ok"] is True
    assert e["benchmark"]["median_tokens_per_s"] > 1.0
    assert e["benchmark"]["median_ms_per_token"] > 0
    out = r.EXP / "resultados" / "run_01" / "resultado_exp016_run_01.json"
    if out.exists():
        d = json.loads(out.read_text(encoding="utf-8"))
        assert d["summary"]["mul_instructions_total"] == 0 and d["summary"]["engine_equivalent_exact"] is True
