import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_exp061 as R


def test_exp061_hyperforge_zerodequant_60x():
    res = R.run_exp061(write_outputs=False)
    assert res["ok"] is True, res
    assert res["asm_0mul"]["zero_mul_assembly"] is True
    assert res["wgsl_audit"]["zero_mul_wgsl"] is True
    assert res["hybrid_benchmark"]["zero_divergent_bits"] is True
    assert res["hybrid_benchmark"]["gpu_vs_cpu_sketch_max_diff"] == 0.0
    assert res["hybrid_benchmark"]["speedup_vs_150s"] >= 60.0
    assert res["dfloat11_bf16"]["exact"] is True
    assert res["dfloat11_bf16"]["bpw"] <= 10.65
