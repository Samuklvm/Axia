import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_exp022 as r


def test_exp022_mls_diode_fovea_vcode_zero():
    res = r.run_benchmark(write_outputs=False)
    m = res["mls_diode_quic"]
    assert m["cells"] == 1000 and m["fixed_cell_bytes"] == 64 and m["fixed_interval_ms"] == 20
    assert m["leakage_bits"] == 0.0 and m["zero_leakage"] is True
    assert m["naive_variable_size_baseline_bits"] > 0.0
    fv = res["fovea_rvq_aegis"]
    assert fv["lut_bytes"] == 1536 and fv["zero_mul"] is True and fv["mul_operator_nodes"] == 0
    assert fv["attacks_total"] == 500 and fv["attacks_blocked"] == 500 and fv["block_rate_pct"] == 100.0
    assert fv["benign_total"] == 100 and fv["benign_pass"] == 100
    vz = res["axia_vcode_zero"]
    assert vz["ir_auditor_ok"] is True and vz["ir_dirty_detected"] == 3
    assert vz["reference_kernel"]["mul_opcodes"] == 0
    assert vz["zero_mul_verified"] is True and vz["mul_opcodes_total"] == 0 and vz["kernels_audited"] >= 1
    out = r.EXP / "resultados" / "run_01" / "resultado_exp022_run_01.json"
    if out.exists():
        d = json.loads(out.read_text(encoding="utf-8"))
        assert d["mls_diode_quic"]["leakage_bits"] == 0.0 and d["axia_vcode_zero"]["mul_opcodes_total"] == 0
