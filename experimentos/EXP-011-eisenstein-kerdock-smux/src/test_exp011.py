import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_exp011 as r

def test_exp011_ek_smux_zero_mul_safe_zone_collapse_auroc():
    b = r.zig_build(); assert b["zero_mul_assembly"] and b["mul_instructions_total"] == 0, b
    res = r.run_all(r.load_dll())
    assert res["kpw_z_omega_mu6"]["eisenstein_gain_db"] > 0.0
    cs = res["safe_zone_L_le_0_16"]
    assert cs["cosine_ge_0_95"] is True and cs["min_cosine"] >= 0.95, cs
    assert res["collapse_L_ge_0_32"]["collapsed"] is True
    assert abs(res["collapse_L_ge_0_32"]["load_L"] - 0.32) < 1e-6
    assert res["auroc_xtalk_alarm"] >= 0.92 and res["auroc_ge_0_92"] is True
    assert res["iht_curve"]["8"]["cosine_kerdock_smux"] >= res["iht_curve"]["8"]["cosine_psp_bipolar"]
    assert all(m["coherence_theoretical"] > 0 and m["coherence_measured_max"] > 0 for m in res["kerdock_mub"])
