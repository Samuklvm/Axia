import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_exp052 as R


def test_exp052_mako_overdrive_g1_g2():
    res = R.run_exp052(write_outputs=False)
    assert res["ok"] is True, res
    assert res["pqlut16_vega7"]["max_diff"] == 0
    assert res["pqlut16_vega7"]["wgsl_audit"]["zero_mul_wgsl"] is True
    assert res["overdrive_step_avx2_0mul"]["zero_mul_assembly"] is True
    assert res["overdrive_step_avx2_0mul"]["pqlut16_avx2_max_diff"] == 0
    assert res["sheaf_h1_avx2"]["sub_microsecond"] is True
    assert res["kda_dag_wy"]["fp32"]["max_abs_err"] < 1e-6
    assert res["kda_dag_wy"]["fp64"]["max_abs_err"] < 1e-13
    assert res["dcpv3"]["false_certifications"] == 0
    assert res["dice_tev_dag"]["kl_divergence"] == 0.0
    assert res["ram_budget"]["within_1536_mib"] is True
