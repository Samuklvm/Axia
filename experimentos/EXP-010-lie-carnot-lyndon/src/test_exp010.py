import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_exp010 as r

def test_exp010_cls_lie_zero_mul_saturacao_det1_reversao_bpw():
    b = r.zig_build(); assert b["zero_mul_assembly"] and b["mul_instructions_total"] == 0, b
    res = r.run_codec(r.load_dll())
    assert res["sl32_saturation_pct"] >= 90.0, res["sl32_saturation_pct"]
    assert res["reversion_error_q16"] == 0
    assert res["determinant_exact"] == 1
    assert res["lyndon_gain_vs_v1only"] >= 1.8
    assert 0.064 <= res["bpw"] <= 0.189, res["bpw"]
    assert res["dictionary_bytes"] <= 1536
