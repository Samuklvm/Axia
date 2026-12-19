import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_exp021 as r


def test_exp021_cic_hankel_rg_10m_tokens_48mib_zero_mul():
    res = r.run_benchmark(write_outputs=False)
    assert res["build"]["zero_mul_assembly"] is True and res["build"]["mul_instructions_total"] == 0
    assert res["build"]["avx2_ymm_lines"] > 0
    assert res["cic3"]["exact_match"] is True
    st = res["stream"]
    assert st["processed_tokens"] == 10_000_000 and st["noise_tokens"] == 100_000
    assert st["cells"] == 4 * 65536 and st["sketch_bytes"] == 4 * 65536 * 4
    assert st["within_48_mib"] is True and st["peak_final_mib"] <= 48.0 and st["rss_final_mib"] <= 48.0
    assert st["tokens_per_s"] > 100000
    drill = res["verifym_delta_drilldown"]
    assert drill["drilldown_ok"] is True and drill["max_rel_error_pct"] < 1.0
    assert all(d["verbatim_exact"] > 300000 for d in drill["candidates"])
    fl = res["flood_attack_100k"]
    assert fl["heavy_hitters_preserved"] is True
    out = r.EXP / "resultados" / "run_01" / "resultado_exp021_run_01.json"
    if out.exists():
        d = json.loads(out.read_text(encoding="utf-8"))
        assert d["stream"]["processed_tokens"] == 10_000_000 and d["build"]["mul_instructions_total"] == 0
