import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_exp062 as R


def test_exp062_zerotemp_ioring_4ssd():
    res = R.run_exp062(write_outputs=False)
    assert res["ok"] is True, res
    assert res["stream_result"]["temp_bytes_created"] == 0
    assert res["stream_result"]["xet_concurrency_env"] == "4"
    assert res["readback_sha256_exact"] is True
    assert res["edge_worker_merkle_identical"] is True
    assert res["stream_result"]["rss_peak_gib"] <= 4.0
