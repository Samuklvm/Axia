import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_exp064 as R


def test_exp064_orthogonal_perm_and_cross_expert():
    res = R.run_exp064(write_outputs=False)
    assert res["ok"] is True, res
    assert res["is_orthogonal_PTP_eq_I"] is True
    assert res["divergent_experts"] == 0
    assert res["bpw_lossless"] <= 3.55
    assert res["router_flips_top16"] == 0
