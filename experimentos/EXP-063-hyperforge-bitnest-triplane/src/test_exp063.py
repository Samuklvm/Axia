import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_exp063 as R


def test_exp063_bitnest_triplane_bijective():
    res = R.run_exp063(write_outputs=False)
    assert res["ok"] is True, res
    assert res["cos_plane0_plus_plane1"] >= 0.980
    assert res["plane012_zero_divergent_bits"] is True
    assert res["max_ulp_diff"] == 0.0
    assert res["negzero_literal_preserved"] is True
